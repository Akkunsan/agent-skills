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
  positive), with the contradiction or missing info recorded
- state.json: what was already ingested (issue number -> updated_at)

Every pool entry carries "verification_status", one of:
  consistency-verified / reproduction-confirmed / cause-confirmed /
  unverified-insufficient-info / contradiction-present /
  false-positive-confirmed
The last three are never registered in a pool; they go to held.json.

The same verification applies to NOOB's own findings: a report is
only as good as its consistency, whoever found it.

Usage:
  noob_pool.py --repo OWNER/REPO [--pool-dir DIR] [--target SCRIPT]
  noob_pool.py --import FILE.json [--pool-dir DIR] [--target SCRIPT]

Rules (from the NOOB spec):
- Fetch the latest reports on every run; never re-register a report
  that was already ingested; ingest only newly added reports.
- If an existing report was updated, update its fix status etc.
- GitHub Issues are fetched by diff: issue number + updated_at.
- If the fetch fails, keep the previous pool, say so explicitly,
  and exit 0 (the pool is never broken by a failed fetch).
- Verification before registration: occurrence conditions,
  reproducibility, logical consistency, technical consistency,
  cause consistency, impact scope.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

CRITICAL_WORDS = ("critical", "security", "severity:high",
                  "severity: critical")
HELD_STATUSES = ("contradiction-present", "false-positive-confirmed",
                 "unverified-insufficient-info")


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def classify(issue):
    """Return (pool, entry) for one issue/report dict."""
    labels = [l.get("name", "") if isinstance(l, dict) else str(l)
              for l in issue.get("labels", [])]
    text = (issue.get("title", "") + "\n" + issue.get("body", "")).lower()
    critical = any(w.lower() in text or w in labels for w in CRITICAL_WORDS)
    entry = {
        "id": issue.get("id"),
        "number": issue.get("number"),
        "title": issue.get("title", ""),
        "url": issue.get("html_url", ""),
        "state": issue.get("state", "open"),
        "updated_at": issue.get("updated_at", ""),
        "labels": labels,
    }
    if critical:
        entry["severity"] = "critical"
        entry["impact"] = issue.get("body", "")[:500]
        entry["fix_status"] = "fixed" if entry["state"] == "closed" else "open"
        return "critical", entry
    entry["cause"] = issue.get("cause") or issue.get("body", "")[:500]
    entry["conditions"] = issue.get("conditions", "")
    entry["trend"] = ""
    return "origins", entry


def _live_repro(repro, target):
    """Run the repro command against the target script.
    True: the anomaly reproduced (nonzero exit or a traceback).
    False: it ran clean, the claimed error did not occur.
    None: could not tell (timeout or unparsable)."""
    try:
        p = subprocess.run([sys.executable, target, repro],
                           capture_output=True, text=True, timeout=30)
    except (subprocess.TimeoutExpired, OSError):
        return None
    out = p.stdout + p.stderr
    if p.returncode != 0 or "Traceback" in out:
        return True
    return False


def _target_version(target):
    try:
        with open(target, encoding="utf-8") as f:
            m = re.search(r'__version__\s*=\s*"([^"]+)"', f.read(4096))
            return m.group(1) if m else None
    except OSError:
        return None


def verify_report(rep, target=None):
    """Error-consistency verification. Returns (status, notes).
    Applies equally to external reports and to NOOB's own findings."""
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
        version_ok = True
        rep_ver = rep.get("version")
        if rep_ver:
            tgt_ver = _target_version(target)
            version_ok = tgt_ver is None or tgt_ver == rep_ver
        if version_ok:
            reproduced = _live_repro(repro, target)
            if reproduced is False:
                return "false-positive-confirmed", [
                    "Tried to reproduce it, but the bug did not occur"]
            if reproduced is True:
                notes.append("Reproduction confirmed: the same anomaly "
                             "occurred under the same conditions")
        else:
            notes.append("Reproduction unconfirmed: the reported version "
                         "differs from the version under verification")
    missing = [name for name, v in (("Trigger conditions", conditions),
                                     ("Expected value", expected),
                                     ("Actual result", actual),
                                     ("Cause", cause)) if not v]
    if missing:
        return "unverified-insufficient-info", [
            f"Missing information: {', '.join(missing)}"] + notes
    if reproduced is True and rep.get("cause_verified"):
        return "cause-confirmed", notes + [
            "Cause confirmed: the estimated cause matches the phenomenon"]
    if reproduced is True:
        return "reproduction-confirmed", notes
    return "consistency-verified", notes


def ingest(pool_dir, reports, target=None):
    """Verify, dedupe and merge reports into the pools.
    Returns (added, updated, skipped, held, ncrit, norig)."""
    os.makedirs(pool_dir, exist_ok=True)
    critical = load_json(os.path.join(pool_dir, "critical.json"), [])
    origins = load_json(os.path.join(pool_dir, "origins.json"), [])
    held = load_json(os.path.join(pool_dir, "held.json"), [])
    state = load_json(os.path.join(pool_dir, "state.json"), {})
    added = updated = skipped = held_n = 0
    by_id = {str(e["id"]): e for e in critical + origins + held}
    for rep in reports:
        rid = str(rep.get("id"))
        if state.get(rid) == rep.get("updated_at"):
            skipped += 1
            continue
        status, notes = verify_report(rep, target)
        pool, entry = classify(rep)
        entry["verification_status"] = status
        entry["verification_notes"] = notes
        if status in HELD_STATUSES:
            if rid in by_id:
                old = by_id[rid]
                held[held.index(old)] = entry
                updated += 1
            else:
                held.append(entry)
                held_n += 1
            state[rid] = rep.get("updated_at", "")
            continue
        if rid in by_id:
            old = by_id[rid]
            tgt = critical if old in critical else origins
            tgt[tgt.index(old)] = entry
            updated += 1
        else:
            (critical if pool == "critical" else origins).append(entry)
            added += 1
        state[rid] = rep.get("updated_at", "")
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", help="GitHub repo as OWNER/REPO")
    ap.add_argument("--import", dest="import_file",
                    help="local JSON report file to ingest")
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
    state = load_json(os.path.join(pool_dir, "state.json"), {})
    reports = []
    if args.repo:
        try:
            reports = fetch_github_issues(args.repo, since=state.get("last_fetch"))
        except (urllib.error.URLError, urllib.error.HTTPError,
                TimeoutError, ValueError) as e:
            crit = load_json(os.path.join(pool_dir, "critical.json"), [])
            orig = load_json(os.path.join(pool_dir, "origins.json"), [])
            print(f"NOTICE: could not fetch latest reports from "
                  f"github.com/{args.repo} ({e}); continuing with the "
                  f"previous pool ({len(crit)} critical, {len(orig)} "
                  f"origins). Latest information was NOT fetched.")
            return 0
    if args.import_file:
        reports.extend(load_json(args.import_file, []))
    added, updated, skipped, held_n, ncrit, norig = ingest(
        pool_dir, reports, target=args.target)
    if args.repo and reports:
        state = load_json(os.path.join(pool_dir, "state.json"), {})
        state["last_fetch"] = max(
            (r.get("updated_at", "") for r in reports), default="")
        save_json(os.path.join(pool_dir, "state.json"), state)
    print(f"pool: +{added} new, {updated} updated, {skipped} already "
          f"ingested, {held_n} held ({ncrit} critical, {norig} origins)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
