#!/usr/bin/env python3
"""Regression tests for the noob implementation fixes (Claude's
implementation check of noob_pool.py / noob_run.py).

Covers all six bugs plus the template parsing, the corrupt-pool
guard, pool replay, and the seed/replay corrections:
  1. wrong-value verdict: expected vs actual comparison (not exit code)
  2. empty-body Issue (body: null) must not crash
  3. pool <-> held transitions in both directions
  4. reports without updated_at are ingested (content-hash id), and
     --import of findings.jsonl records every entry
  5. seed 3 must not kill the run (Argument list too long)
  6. a target with no `value:` line is UNDETERMINED, never a pass
  + Issue template parsing, corrupt pool JSON backup+refuse,
    runner pool replay, newest-first replay, seed determinism.

Usage: python3 tests/verify_noob_impl.py
Exits 0 when every check passes, 1 otherwise. All state lives in
temp dirs; the real scripts/findings.jsonl is never touched (the
runner is copied to a temp dir, since it derives its log path from
its own location).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
POOL_PY = os.path.join(SCRIPTS, "noob_pool.py")
RUN_PY = os.path.join(SCRIPTS, "noob_run.py")

PASS = 0
FAIL = 0


def check(label, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok: {label}")
    else:
        FAIL += 1
        print(f"  FAIL: {label} {detail}")


def load_pool():
    spec = importlib.util.spec_from_file_location("noob_pool", POOL_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_run():
    spec = importlib.util.spec_from_file_location("noob_run", RUN_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_target(directory, name, code):
    path = os.path.join(directory, name)
    with open(path, "w") as f:
        f.write(code)
    return path


def run_copy(tmp, name="noob_run.py"):
    """Copy the runner into a temp dir so its findings.jsonl stays there."""
    d = os.path.join(tmp, name.replace(".py", ""))
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, "noob_run.py")
    shutil.copy(RUN_PY, dst)
    return dst


def main():
    pool = load_pool()
    tmp = tempfile.mkdtemp(prefix="noob-verify-")
    try:
        print("== 1. wrong-value verdict (expected vs actual) ==")
        wrong = make_target(tmp, "wrong.py", "print('  value: 5')\n")
        st, _ = pool.verify_report(
            {"id": "R1", "expected": "4", "actual": "5",
             "conditions": "run 2+2", "cause": "addition wrong",
             "repro": "2+2"}, target=wrong)
        check("wrong value exiting 0 is reproduction-confirmed",
              st == "reproduction-confirmed", f"got {st}")
        err = make_target(tmp, "err.py",
                          "import sys\n"
                          "print('error: division by zero', file=sys.stderr)\n"
                          "sys.exit(1)\n")
        st, _ = pool.verify_report(
            {"id": "R2", "expected": "error: division by zero",
             "actual": "Traceback (most recent call last): ZeroDivisionError",
             "conditions": "run 1//0", "cause": "no zero check",
             "repro": "1//0"}, target=err)
        check("correct error: exit is false-positive-confirmed",
              st == "false-positive-confirmed", f"got {st}")
        crash = make_target(tmp, "crash.py",
                            "raise ZeroDivisionError('boom')\n")
        st, _ = pool.verify_report(
            {"id": "R3", "expected": "error: division by zero",
             "actual": "Traceback (most recent call last): ZeroDivisionError",
             "conditions": "run 1//0", "cause": "no zero check",
             "repro": "1//0"}, target=crash)
        check("reported crash that really crashes is reproduction-confirmed",
              st == "reproduction-confirmed", f"got {st}")
        st, _ = pool.verify_report(
            {"id": "R4", "actual": "Traceback (most recent call last): X",
             "conditions": "run 1//0", "cause": "no zero check",
             "repro": "1//0"}, target=err)
        check("no expected value: never false-positive-confirmed",
              st == "unverified-insufficient-info", f"got {st}")
        boom = make_target(tmp, "boom.py",
                            "import sys\n"
                            "print('error: boom', file=sys.stderr)\n"
                            "sys.exit(1)\n")
        st, _ = pool.verify_report(
            {"id": "R5", "expected": "5", "actual": "error: boom",
             "conditions": "run it", "cause": "bad error path",
             "repro": "x"}, target=boom)
        check("reported error: reproduced when the live run shows it",
              st == "reproduction-confirmed", f"got {st}")

        print("== 2. empty-body Issue ==")
        try:
            pool.classify({"id": 1, "number": 1, "title": None, "body": None,
                           "labels": None, "state": "open"})
            check("classify tolerates body None and title None", True)
        except TypeError as e:
            check("classify tolerates body None and title None", False, str(e))

        print("== 3. pool <-> held transitions ==")
        d3 = os.path.join(tmp, "pool3")
        base = {"id": "R3", "number": 3, "title": "t", "body": "b",
                "expected": "1", "actual": "2", "conditions": "c",
                "cause": "x", "updated_at": "2026-12-27T00:00:00Z"}
        pool.ingest(d3, [base])
        pool.ingest(d3, [dict(base, expected="2", actual="2",
                              updated_at="2026-12-27T01:00:00Z")])
        held = pool.load_json(os.path.join(d3, "held.json"), [])
        orig = pool.load_json(os.path.join(d3, "origins.json"), [])
        check("pool -> held moves without ValueError",
              any(e.get("id") == "R3" for e in held)
              and not any(e.get("id") == "R3" for e in orig),
              f"held={len(held)} origins={len(orig)}")
        pool.ingest(d3, [dict(base, updated_at="2026-12-27T02:00:00Z")])
        held = pool.load_json(os.path.join(d3, "held.json"), [])
        orig = pool.load_json(os.path.join(d3, "origins.json"), [])
        check("held -> pool moves without ValueError",
              any(e.get("id") == "R3" for e in orig)
              and not any(e.get("id") == "R3" for e in held),
              f"held={len(held)} origins={len(orig)}")

        print("== 4. missing updated_at / findings.jsonl import ==")
        d4 = os.path.join(tmp, "pool4")
        rep4 = {"id": "R5", "title": "t", "body": "b", "expected": "1",
                "actual": "2", "conditions": "c", "cause": "x"}
        added, updated, skipped, held_n, _, _ = pool.ingest(d4, [rep4])
        check("report without updated_at is ingested, not skipped",
              added == 1 and skipped == 0,
              f"added={added} skipped={skipped}")
        added, updated, skipped, held_n, _, _ = pool.ingest(d4, [rep4])
        check("re-import of identical content is skipped (idempotent)",
              skipped == 1 and added == 0,
              f"added={added} skipped={skipped}")
        jsonl = os.path.join(tmp, "findings.jsonl")
        with open(jsonl, "w") as f:
            f.write(json.dumps({"kind": "crash", "severity": "high",
                                "input": "legendre(13, 0, 7)",
                                "detail": "Traceback (most recent call last): boom",
                                "cause": "uncaught exception",
                                "fix": "catch it"}) + "\n")
            f.write(json.dumps({"kind": "wrong-answer", "severity": "high",
                                "input": "2+2",
                                "detail": "got '5', oracle '4'",
                                "cause": "addition wrong",
                                "fix": "fix addition"}) + "\n")
        d4b = os.path.join(tmp, "pool4b")
        p = subprocess.run([sys.executable, POOL_PY, "--import", jsonl,
                            "--pool-dir", d4b], capture_output=True, text=True)
        held = pool.load_json(os.path.join(d4b, "held.json"), [])
        state = pool.load_json(os.path.join(d4b, "state.json"), {})
        check("--import findings.jsonl records every entry (held, not dropped)",
              p.returncode == 0 and len(held) == 2
              and all(e.get("id", "").startswith("import-") for e in held)
              and all(e.get("ingested_at") for e in held),
              f"rc={p.returncode} held={len(held)} out={p.stdout.strip()}")
        check("findings entries keep repro/actual for later replay",
              all(e.get("repro") for e in held),
              str([e.get("repro") for e in held]))

        print("== template parsing ==")
        fields = pool.parse_issue_body(
            "## Expected\n55\n## Actual\n54\n## Reproduction\nfib(10)\n"
            "## Conditions\nrun fib(10)\n## Cause\nfib base case\n"
            "## Severity\nhigh\n## Target version\n1.2.7\n")
        check("template sections parse into report fields",
              fields.get("expected") == "55" and fields.get("actual") == "54"
              and fields.get("repro") == "fib(10)"
              and fields.get("conditions") == "run fib(10)"
              and fields.get("cause") == "fib base case"
              and fields.get("severity") == "high"
              and fields.get("version") == "1.2.7", str(fields))
        fib = make_target(tmp, "fib.py", "print('  value: 54')\n")
        st, _ = pool.verify_report(
            {"id": 102, "number": 8, "title": "fib wrong",
             "body": "## Expected\n55\n## Actual\n54\n## Reproduction\nfib(10)\n"
                     "## Conditions\nrun fib(10)\n## Cause\nfib base case\n",
             "updated_at": "2026-12-27T00:00:00Z"}, target=fib)
        check("template-body issue verifies against the live target",
              st == "reproduction-confirmed", f"got {st}")

        print("== corrupt pool JSON ==")
        d5 = os.path.join(tmp, "pool5")
        os.makedirs(d5)
        bad = os.path.join(d5, "critical.json")
        with open(bad, "w") as f:
            f.write("{not json")
        try:
            pool.ingest(d5, [rep4])
            check("corrupt pool JSON is refused, not treated as empty", False)
        except ValueError as e:
            backups = [n for n in os.listdir(d5) if n.startswith("critical.json.corrupt-")]
            check("corrupt pool JSON is refused, not treated as empty",
                  len(backups) == 1 and open(bad).read() == "{not json",
                  str(e))
        p = subprocess.run([sys.executable, POOL_PY, "--import", jsonl,
                            "--pool-dir", d5], capture_output=True, text=True)
        check("corrupt pool JSON fails the CLI loudly (no traceback, rc 1)",
              p.returncode == 1 and "corrupt JSON" in p.stderr
              and "Traceback" not in p.stderr,
              f"rc={p.returncode} err={p.stderr[:200]}")

        print("== 5. runner seed 3 survives ==")
        runner = run_copy(tmp, "r5")
        dummy = make_target(tmp, "dummy.py", "print('  value: 0')\n")
        p = subprocess.run([sys.executable, runner, dummy, "--seed", "3",
                            "--rounds", "60", "--timeout", "5"],
                           capture_output=True, text=True, timeout=300)
        check("seed 3 completes (rc 0, no OSError)",
              p.returncode == 0 and "OSError" not in p.stderr
              and "Argument list too long" not in p.stderr
              and "== NOOB report ==" in p.stdout,
              f"rc={p.returncode} err={p.stderr.strip()[-200:]}")

        print("== 6. no value: line is UNDETERMINED ==")
        runner2 = run_copy(tmp, "r6")
        ok_target = make_target(tmp, "ok.py", "print('ok')\n")
        p = subprocess.run([sys.executable, runner2, ok_target, "--seed", "1",
                            "--rounds", "10", "--timeout", "5"],
                           capture_output=True, text=True, timeout=300)
        check("ok-only target reports UNDETERMINED, not a 0-bug pass",
              p.returncode == 0 and "UNDETERMINED" in p.stdout
              and "bugs found: 0" in p.stdout,
              f"rc={p.returncode}")

        print("== pool replay + newest-first replay ==")
        runner3 = run_copy(tmp, "r7")
        pool_dir = os.path.join(tmp, "pool7")
        os.makedirs(pool_dir)
        with open(os.path.join(pool_dir, "origins.json"), "w") as f:
            json.dump([{"id": "P1", "repro": "2+2", "expected": "4",
                        "actual": "5", "verification_status": "reproduction-confirmed"},
                       {"id": "P2", "repro": "3+3", "expected": "6",
                        "actual": "6", "verification_status": "reproduction-confirmed"}],
                      f)
        with open(os.path.join(pool_dir, "critical.json"), "w") as f:
            json.dump([], f)
        p = subprocess.run([sys.executable, runner3, dummy, "--seed", "1",
                            "--rounds", "0", "--timeout", "5",
                            "--pool-dir", pool_dir],
                           capture_output=True, text=True, timeout=300)
        check("runner replays the pool: still-wrong entry is flagged",
              "pool-still-wrong" in p.stdout and "P1" in p.stdout,
              p.stdout[-500:])
        check("runner replays the pool: fixed entry is not flagged",
              "P2" not in p.stdout.split("pool-still-wrong")[-1]
              if "pool-still-wrong" in p.stdout else True)
        # newest-first: 25 recorded inputs, crashing ones oldest and newest
        runner4 = run_copy(tmp, "r8")
        crash_target = make_target(tmp, "crasht.py",
                                   "import sys\n"
                                   "x = sys.argv[1]\n"
                                   "if x.startswith('CRASH'):\n"
                                   "    print('Traceback (most recent call last): boom')\n"
                                   "    sys.exit(1)\n"
                                   "print('  value: 0')\n")
        log_path = os.path.join(os.path.dirname(runner4), "findings.jsonl")
        with open(log_path, "w") as f:
            for i in range(5):
                f.write(json.dumps({"kind": "crash", "severity": "high",
                                    "input": f"CRASH-old-{i}", "detail": "x",
                                    "cause": "", "fix": ""}) + "\n")
            for i in range(15):
                f.write(json.dumps({"kind": "crash", "severity": "high",
                                    "input": f"ok-{i}", "detail": "x",
                                    "cause": "", "fix": ""}) + "\n")
            for i in range(5):
                f.write(json.dumps({"kind": "crash", "severity": "high",
                                    "input": f"CRASH-new-{i}", "detail": "x",
                                    "cause": "", "fix": ""}) + "\n")
        p = subprocess.run([sys.executable, runner4, crash_target, "--seed", "1",
                            "--rounds", "0", "--timeout", "5"],
                           capture_output=True, text=True, timeout=300)
        check("replay takes the newest 20 inputs (newest crashes replayed)",
              "CRASH-new-4" in p.stdout, p.stdout[-300:])
        check("replay takes the newest 20 inputs (oldest crashes dropped)",
              "CRASH-old-0" not in p.stdout, p.stdout[-300:])

        print("== seed determinism (input generation) ==")
        run_mod = load_run()
        import random as _random
        rng1 = _random.Random(3)
        seq1 = [run_mod.gen_input(rng1) for _ in range(60)]
        rng2 = _random.Random(3)
        seq2 = [run_mod.gen_input(rng2) for _ in range(60)]
        check("same seed generates the same inputs",
              seq1 == seq2 and any(len(s) > 100000 for s in seq1),
              f"equal={seq1 == seq2} maxlen={max(len(s) for s in seq1)}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{PASS} passed, {FAIL} failed")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
