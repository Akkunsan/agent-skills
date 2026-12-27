#!/usr/bin/env python3
"""NOOB shared bug-report pool: fetch bug reports from a designated
storage (GitHub Issues of a target repo, or a local JSON report file),
verify each report's error consistency, dedupe against already-ingested
reports, classify into two pools, and keep the pools usable when the
fetch fails.

Pools (JSON files under the pool dir):
- critical.json: critical defects (severity, impact, fix status)
- origins.json: bug origins (cause, conditions, trends)
- held.json: reports held back (contradiction / confirmed false
  positive / insufficient info), with the contradiction or missing
  info recorded
- state.json: what was already ingested (report id -> dedupe key:
  the report's updated_at, or "content:<hash>" for reports without one)

Every pool entry carries "verification_status", one of:
  consistency-verified / reproduction-confirmed / cause-confirmed /
  unverified-insufficient-info / contradiction-present /
  false-positive-confirmed
The last three are never registered in a pool; they go to held.json.

The same verification applies to NOOB's own findings: a report is
only as good as its consistency, whoever found it.

Report format: a report is a JSON object (see docs/issue-template.md
for the GitHub Issue form of the same fields):
  id, title, body, expected, actual, conditions, cause, repro,
  severity, version, updated_at
GitHub Issue bodies written with the template's "## Expected" /
"## Actual" / "## Reproduction" / "## Conditions" / "## Cause" /
"## Severity" / "## Target version" sections are parsed into those
fields. A report without an id gets one from a content hash; a report
without updated_at is deduped by that content hash, never silently
dropped. A local file may also be JSONL (one report per line), e.g.
scripts/findings.jsonl.

Live reproduction compares the EXPECTED value against the ACTUAL
value the target really produces: a wrong value that exits normally
is a reproduction (not a false positive), and a correct `error:`
exit is not a reproduction. Without an expected value there is no
comparison, so the verdict is unverified-insufficient-info, never
false-positive-confirmed.

Usage:
  noob_pool.py --repo OWNER/REPO [--pool-dir DIR] [--target SCRIPT]
  noob_pool.py --import FILE.json [--pool-dir DIR] [--target SCRIPT]
  noob_pool.py --import FILE.jsonl [--pool-dir DIR] [--target SCRIPT]

Rules (from the NOOB spec):
- Fetch the latest reports on every run; never re-register a report
  that was already ingested; ingest only newly added reports.
- If an existing report was updated, update its fix status etc.
- GitHub Issues are fetched by diff: issue number + updated_at.
- If the fetch fails, keep the previous pool, say so explicitly,
  and exit 0 (the pool is never broken by a failed fetch).
- A pool file that is present but corrupt is never silently treated
  as empty: it is backed up and the run refuses with an error.
- Verification before registration: occurrence conditions,
  reproducibility, logical consistency, technical consistency,
  cause consistency. Impact scope is assessed after reproduction,
  not before it.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

CRITICAL_WORDS = ("critical", "security", "severity:high",
                  "severity: critical")
HELD_STATUSES = ("contradiction-present", "false-positive-confirmed",
                 "unverified-insufficient-info")
SEVERITIES = ("critical", "high", "medium", "low")
MAX_REPRO_CHARS = 10000
MEMORY_LIMIT_BYTES = 4 * 1024 ** 3

# GitHub Issue template sections (see docs/issue-template.md).
SECTION_ALIASES = {
    "expected": "expected", "expected value": "expected",
    "actual": "actual", "actual result": "actual",
    "reproduction": "repro", "reproduction steps": "repro",
    "steps to reproduce": "repro", "steps": "repro",
    "conditions": "conditions", "trigger conditions": "conditions",
    "cause": "cause", "estimated cause": "cause",
    "severity": "severity",
    "version": "version", "target version": "version",
}


def load_json(path, default):
    """Load a JSON file. A missing file returns the default.
    A present but corrupt file is backed up and raises ValueError
    instead of silently returning the default (which would let a
    later save overwrite the damaged pool)."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as e:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = f"{path}.corrupt-{stamp}"
        try:
            shutil.copyfile(path, backup)
        except OSError:
            backup = None
        raise ValueError(
            f"corrupt JSON in {path}"
            + (f" (backed up to {backup})" if backup else " (backup failed)")
            + "; refusing to overwrite it") from e


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def parse_issue_body(body):
    """Parse a GitHub Issue body written with the NOOB Issue template
    (``## Expected`` / ``## Actual`` / ... sections, or ``Label:``
    lines) into report fields. Returns a dict, possibly empty."""
    fields = {}
    if not body:
        return fields
    current = None
    buf = []

    def flush():
        if current is not None:
            text = "\n".join(buf).strip()
            if text and current not in fields:
                fields[current] = text

    for line in body.splitlines():
        m = re.match(r"^#{1,3}\s+(.+?)\s*$", line)
        if m:
            key = SECTION_ALIASES.get(m.group(1).strip().lower())
            flush()
            current = key
            buf = []
            continue
        m2 = re.match(
            r"^(Expected|Actual|Reproduction|Conditions|Cause|Severity|"
            r"Target version|Version)\s*:\s*(.*)$", line, re.IGNORECASE)
        if m2:
            key = SECTION_ALIASES.get(m2.group(1).strip().lower())
            flush()
            current = key
            buf = [m2.group(2)] if m2.group(2) else []
            continue
        if current is not None:
            buf.append(line)
    flush()
    return fields


def _content_digest(rep):
    """Stable hash of a report's content (id and updated_at excluded),
    used to identify reports that carry neither."""
    slim = {k: v for k, v in rep.items()
            if k not in ("id", "updated_at", "_dedupe_key")}
    raw = json.dumps(slim, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _normalize_report(rep):
    """Return a copy of a report with template fields parsed out of
    its body, a guaranteed id, and a dedupe key. A missing id is
    assigned from the content hash; a missing updated_at is deduped
    by that same content hash, never silently skipped."""
    rep = dict(rep)
    if rep.get("title") is None:
        rep["title"] = ""
    if rep.get("body") is None:
        rep["body"] = ""
    for key, value in parse_issue_body(rep["body"]).items():
        if not (rep.get(key) or ""):
            rep[key] = value
    digest = _content_digest(rep)
    if rep.get("id") in (None, ""):
        rep["id"] = "import-" + digest
    rep["_dedupe_key"] = (rep.get("updated_at") or "") or ("content:" + digest)
    return rep


def classify(issue):
    """Return (pool, entry) for one issue/report dict."""
    labels = [l.get("name", "") if isinstance(l, dict) else str(l)
              for l in (issue.get("labels") or [])]
    title = issue.get("title") or ""
    body = issue.get("body") or ""
    text = (title + "\n" + body).lower()
    severity = (issue.get("severity") or "").strip().lower()
    if severity not in SEVERITIES:
        severity = ""
    critical = (severity == "critical"
                or any(w.lower() in text or w in labels
                       for w in CRITICAL_WORDS))
    entry = {
        "id": issue.get("id"),
        "number": issue.get("number"),
        "title": title,
        "url": issue.get("html_url", ""),
        "state": issue.get("state", "open"),
        "updated_at": issue.get("updated_at", ""),
        "labels": labels,
        "severity": severity or ("critical" if critical else ""),
        "expected": issue.get("expected", ""),
        "actual": issue.get("actual", ""),
        "repro": issue.get("repro", ""),
        "version": issue.get("version", ""),
    }
    if critical:
        entry["impact"] = body[:500]
        entry["fix_status"] = "fixed" if entry["state"] == "closed" else "open"
        return "critical", entry
    entry["cause"] = issue.get("cause") or body[:500]
    entry["conditions"] = issue.get("conditions", "")
    entry["trend"] = ""
    return "origins", entry


def _value_of(out):
    for line in out.splitlines():
        if line.startswith("  value:"):
            return line.split(":", 1)[1].strip()
    return None


def _limit_preexec():
    """preexec_fn limiting the child to MEMORY_LIMIT_BYTES of virtual
    memory (POSIX only). Returns None where unsupported."""
    if os.name != "posix":
        return None
    try:
        import resource
    except ImportError:
        return None

    def _pre():
        try:
            resource.setrlimit(resource.RLIMIT_AS,
                               (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        except (ValueError, OSError):
            pass

    return _pre


def _live_repro(repro, target):
    """Run the repro argument against the target script.
    Returns {"rc", "output", "value"} or None when the run itself was
    inconclusive (timeout or an OS error such as an oversized
    argument). A nonzero exit or a traceback alone says nothing
    here; the caller compares expected against actual."""
    try:
        p = subprocess.run([sys.executable, target, repro],
                           capture_output=True, text=True, timeout=30,
                           preexec_fn=_limit_preexec())
    except (subprocess.TimeoutExpired, OSError):
        return None
    out = p.stdout + p.stderr
    return {"rc": p.returncode, "output": out, "value": _value_of(out)}


def _target_version(target):
    try:
        with open(target, encoding="utf-8") as f:
            m = re.search(r'__version__\s*=\s*"([^"]+)"', f.read(4096))
            return m.group(1) if m else None
    except OSError:
        return None


def _anomaly_kind(expected, actual):
    """What kind of anomaly does the report describe?"""
    low_actual = actual.lower()
    low_expected = expected.lower()
    if "traceback" in low_actual or "traceback" in low_expected:
        return "crash"
    if low_actual.startswith("error:"):
        return "error-actual"
    if low_expected.startswith("error:"):
        return "error-expected"
    if expected and actual and expected != actual:
        return "value"
    return "unknown"


def _compare_live(rep, live):
    """Compare a live reproduction against the report.
    Returns (status, note). A definitive comparison yields
    reproduction-confirmed or false-positive-confirmed; anything
    else yields unverified-insufficient-info (never a false
    positive without an expected value to compare against)."""
    expected = (rep.get("expected") or "").strip()
    actual = (rep.get("actual") or "").strip()
    out = live["output"]
    value = live["value"]
    crashed = "Traceback" in out
    kind = _anomaly_kind(expected, actual)
    if kind == "crash":
        if crashed:
            return ("reproduction-confirmed",
                    "Live run raised the reported traceback")
        if not expected:
            return ("unverified-insufficient-info",
                    "Live run did not crash, but there is no expected "
                    "value to compare against")
        return ("false-positive-confirmed",
                "Live run did not crash; the reported crash does not occur")
    if kind == "error-actual":
        if crashed:
            return ("unverified-insufficient-info",
                    "Live run crashed instead of producing the described error")
        if actual in out:
            return ("reproduction-confirmed",
                    "Live run produced the reported error")
        if expected and value is not None and value == expected:
            return ("false-positive-confirmed",
                    "Live run produced the expected value; the bug does not occur")
        if expected and expected in out:
            return ("false-positive-confirmed",
                    "Live run behaves as expected; the bug does not occur")
        return ("unverified-insufficient-info",
                "Live run produced neither the reported error nor the expected value")
    if kind == "error-expected":
        if crashed:
            return ("unverified-insufficient-info",
                    "Live run crashed instead of producing the reported value")
        if value is not None and value == actual:
            return ("reproduction-confirmed",
                    f"Live run produced the reported value {value!r} instead of erroring")
        if expected in out:
            return ("false-positive-confirmed",
                    "Live run produced the expected error; the bug does not occur")
        return ("unverified-insufficient-info",
                "Live run produced neither the reported value nor the expected error")
    if kind == "value":
        if crashed:
            return ("unverified-insufficient-info",
                    "Live run crashed instead of producing a value")
        if value is None:
            return ("unverified-insufficient-info",
                    "Live run produced no 'value:' line; cannot compare "
                    "against the expected value")
        if value == actual:
            return ("reproduction-confirmed",
                    f"Live run produced the reported wrong value {value!r}")
        if value == expected:
            return ("false-positive-confirmed",
                    f"Live run produced the expected value {expected!r}; "
                    "the bug does not occur")
        return ("unverified-insufficient-info",
                f"Live run produced a third value {value!r} (expected "
                f"{expected!r}, reported actual {actual!r})")
    return ("unverified-insufficient-info",
            "No comparable expected/actual value in the report; the live "
            "result cannot confirm or refute it")


def verify_report(rep, target=None):
    """Error-consistency verification. Returns (status, notes).
    Applies equally to external reports and to NOOB's own findings.
    Live reproduction compares expected against actual: a wrong value
    that exits normally is a reproduction, a correct `error:` exit is
    not, and without an expected value the verdict is
    unverified-insufficient-info, never false-positive-confirmed."""
    rep = _normalize_report(rep)
    notes = []
    expected = (rep.get("expected") or "").strip()
    actual = (rep.get("actual") or "").strip()
    conditions = (rep.get("conditions") or "").strip()
    cause = (rep.get("cause") or "").strip()
    repro = (rep.get("repro") or "").strip()
    if expected and actual and expected == actual:
        return "contradiction-present", [
            "Expected and actual results are the same, "
            "which is a contradiction"]
    reproduced = None
    if repro and target:
        if len(repro) > MAX_REPRO_CHARS:
            notes.append("Reproduction step rejected: over "
                         f"{MAX_REPRO_CHARS} characters; not executed")
        else:
            version_ok = True
            rep_ver = rep.get("version")
            if rep_ver:
                tgt_ver = _target_version(target)
                version_ok = tgt_ver is None or tgt_ver == rep_ver
            if version_ok:
                live = _live_repro(repro, target)
                if live is not None:
                    status, note = _compare_live(rep, live)
                    notes.append(note)
                    if status == "reproduction-confirmed":
                        reproduced = True
                    elif status == "false-positive-confirmed":
                        return "false-positive-confirmed", notes
            else:
                notes.append("Reproduction unconfirmed: the reported version "
                             "differs from the version under verification")
    missing = [name for name, v in (("Trigger conditions", conditions),
                                     ("Expected value", expected),
                                     ("Actual result", actual),
                                     ("Cause", cause)) if not v]
    if missing:
        notes = [f"Missing information: {', '.join(missing)}"] + notes
    # A live run that showed the described anomaly confirms the bug
    # even when some descriptive fields are missing: execution beats
    # paperwork. (A live run can never *refute* a report without an
    # expected value to compare against; that case stays unverified.)
    if reproduced is True and rep.get("cause_verified"):
        return "cause-confirmed", notes + [
            "Cause confirmed: the estimated cause matches the phenomenon"]
    if reproduced is True:
        return "reproduction-confirmed", notes
    if missing:
        return "unverified-insufficient-info", notes
    return "consistency-verified", notes


def _remove_from_lists(rid, *lists):
    """Remove every entry with this id from the given lists."""
    for lst in lists:
        for i in range(len(lst) - 1, -1, -1):
            if str(lst[i].get("id")) == rid:
                del lst[i]


def ingest(pool_dir, reports, target=None):
    """Verify, dedupe and merge reports into the pools.
    Returns (added, updated, skipped, held, ncrit, norig).
    A report is skipped only when its dedupe key (updated_at, or a
    content hash when there is none) matches the stored one; a
    report without updated_at is ingested, never silently dropped.
    An entry can move between a pool and the held list in either
    direction."""
    os.makedirs(pool_dir, exist_ok=True)
    critical = load_json(os.path.join(pool_dir, "critical.json"), [])
    origins = load_json(os.path.join(pool_dir, "origins.json"), [])
    held = load_json(os.path.join(pool_dir, "held.json"), [])
    state = load_json(os.path.join(pool_dir, "state.json"), {})
    added = updated = skipped = held_n = 0
    known = {str(e.get("id")) for e in critical + origins + held}
    for raw in reports:
        rep = _normalize_report(raw)
        rid = str(rep["id"])
        key = rep["_dedupe_key"]
        if state.get(rid) == key:
            skipped += 1
            continue
        status, notes = verify_report(rep, target)
        pool_name, entry = classify(rep)
        entry["verification_status"] = status
        entry["verification_notes"] = notes
        entry["ingested_at"] = datetime.now(timezone.utc).isoformat()
        _remove_from_lists(rid, critical, origins, held)
        if status in HELD_STATUSES:
            held.append(entry)
            if rid in known:
                updated += 1
            else:
                held_n += 1
        else:
            (critical if pool_name == "critical" else origins).append(entry)
            if rid in known:
                updated += 1
            else:
                added += 1
        known.add(rid)
        state[rid] = key
    save_json(os.path.join(pool_dir, "critical.json"), critical)
    save_json(os.path.join(pool_dir, "origins.json"), origins)
    save_json(os.path.join(pool_dir, "held.json"), held)
    save_json(os.path.join(pool_dir, "state.json"), state)
    return added, updated, skipped, held_n, len(critical), len(origins)


def fetch_github_issues(repo, since=None):
    """Fetch issues (state=all) from a public GitHub repo, paginated.
    Raises on network/HTTP failure; the caller keeps the old pool."""
    issues = []
    url = (f"https://api.github.com/repos/{repo}/issues"
           f"?state=all&per_page=100"
           + (f"&since={since}" if since else ""))
    while url:
        req = urllib.request.Request(
            url, headers={"User-Agent": "noob-pool",
                          "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            page = json.load(r)
            issues.extend(page)
            link = r.headers.get("Link", "")
            url = None
            for part in link.split(","):
                if 'rel="next"' in part:
                    url = part.split(";")[0].strip().strip("<>")
    # Pull requests also appear in the issues API; keep real issues only.
    return [i for i in issues if "pull_request" not in i]


def _map_finding(entry):
    """Map a NOOB runner finding (scripts/findings.jsonl shape:
    kind / severity / input / detail / cause / fix) onto the report
    schema, so findings can be ingested: the abnormal input becomes
    the reproduction step, the recorded detail becomes the actual
    result, and a title is built from kind + input. Proper report
    fields already present in the entry always win."""
    if not isinstance(entry, dict):
        return entry
    if "input" not in entry and "repro" not in entry:
        return entry
    mapped = dict(entry)
    mapped.setdefault("repro", entry.get("input", ""))
    mapped.setdefault("actual", entry.get("detail", ""))
    mapped.setdefault("cause", entry.get("cause", ""))
    mapped.setdefault("severity", entry.get("severity", ""))
    if not mapped.get("title"):
        kind = entry.get("kind", "finding")
        mapped["title"] = f"{kind}: {str(entry.get('input', ''))[:80]}"
    return mapped


def load_reports_file(path):
    """Load reports from a JSON file (an array, or a single object)
    or a JSONL file (one report object per line, e.g.
    scripts/findings.jsonl). Raises ValueError on bad content
    instead of silently returning nothing."""
    if path.endswith(".jsonl"):
        reports = []
        with open(path, encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError as e:
                    raise ValueError(
                        f"bad JSON on line {lineno} of {path}: {e}") from e
                reports.append(_map_finding(entry))
        return reports
    data = load_json(path, [])
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return data
    raise ValueError(f"{path} does not contain a JSON array or object")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", help="GitHub repo as OWNER/REPO")
    ap.add_argument("--import", dest="import_file",
                    help="local JSON or JSONL report file to ingest")
    ap.add_argument("--target",
                    help="script to live-reproduce reports against")
    ap.add_argument("--pool-dir", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "pool"))
    args = ap.parse_args()
    if not args.repo and not args.import_file:
        print("error: --repo OWNER/REPO or --import FILE.json is required",
              file=sys.stderr)
        return 2
    pool_dir = args.pool_dir
    try:
        state = load_json(os.path.join(pool_dir, "state.json"), {})
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    reports = []
    if args.repo:
        try:
            reports = fetch_github_issues(args.repo, since=state.get("last_fetch"))
        except (urllib.error.URLError, urllib.error.HTTPError,
                TimeoutError, ValueError) as e:
            try:
                crit = load_json(os.path.join(pool_dir, "critical.json"), [])
                orig = load_json(os.path.join(pool_dir, "origins.json"), [])
            except ValueError as ve:
                print(f"error: {ve}", file=sys.stderr)
                return 1
            print(f"NOTICE: could not fetch latest reports from "
                  f"github.com/{args.repo} ({e}); continuing with the "
                  f"previous pool ({len(crit)} critical, {len(orig)} "
                  f"origins). Latest information was NOT fetched.")
            return 0
    if args.import_file:
        try:
            reports.extend(load_reports_file(args.import_file))
        except (OSError, ValueError) as e:
            print(f"error: cannot load {args.import_file}: {e}",
                  file=sys.stderr)
            return 1
    try:
        added, updated, skipped, held_n, ncrit, norig = ingest(
            pool_dir, reports, target=args.target)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.repo and reports:
        try:
            state = load_json(os.path.join(pool_dir, "state.json"), {})
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        state["last_fetch"] = max(
            (r.get("updated_at") or "" for r in reports), default="")
        save_json(os.path.join(pool_dir, "state.json"), state)
    print(f"pool: +{added} new, {updated} updated, {skipped} already "
          f"ingested, {held_n} held ({ncrit} critical, {norig} origins)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
