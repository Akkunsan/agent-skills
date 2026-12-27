#!/usr/bin/env python3
"""NOOB runner: disorderly trial verification for a bigcalc-like CLI script.

Usage: noob_run.py <target-script> [--seed N] [--rounds N] [--timeout S]
       [--pool-dir DIR]
- Random abnormal expressions (huge ints, deep nesting, 0/negatives, //0,
  unsupported ops, unicode, mismatched parens, extreme precision).
- Disorderly operations: repeats with different flags, contradictory flags,
  random order, feeding output back as input.
- Load test: many small calls, timing watched.
- Findings are recorded to scripts/findings.jsonl so later runs replay the
  abnormal inputs that found bugs (self-improving exploration). Replay
  takes the NEWEST 20 recorded inputs first, plus up to 20 reproduction
  inputs from the shared pool (--pool-dir, default scripts/pool): for a
  pooled report the live value is compared against its expected value,
  so a bug that is still wrong is reported and a fixed one is not.
- The target is run with an isolated cache dir and a 4 GiB per-call
  memory limit (POSIX); nothing outside /tmp is touched. The runner
  does NOT copy the target and does NOT disable the network for it:
  snapshot the target yourself before running, and run offline when
  the target must not reach the network (see SKILL.md section 10).
- A case whose output has no `value:` line is UNDETERMINED (its
  correctness cannot be judged), never a pass. An input too large
  for one argument (>100000 chars) is recorded as an oversized-input
  skip, and a per-case OS failure never kills the whole run.
"""
import ast, json, os, random, re, shutil, subprocess, sys, tempfile, time

try:
    import resource
except ImportError:
    resource = None

sys.set_int_max_str_digits(1000000)

FUNCS = ["fib", "fact", "isqrt", "icbrt", "catalan", "phi", "mobius", "carmichael",
         "primorial", "partition", "bell", "harmonic", "bernoulli", "digitsum",
         "trail0", "bitlen", "digits", "isprime"]
FUNCS2 = ["gcd", "lcm", "egcd", "modinv", "legendre", "jacobi", "pell", "tonelli"]
FUNCS3 = ["C", "P", "modpow", "lucas", "faulhaber", "stirling1", "stirling2",
          "tobase", "frombase", "radd", "rsub", "rmul", "rdiv", "frac"]
SMALL = [0, 1, 2, 3, 5, 7, 10, 11, 13, 97, 100, 360, 1000]
BIG = [10**20, 10**30, 2**1000, 10**100, 10**100000]
WEIRD = ["", " ", "hello", "???", "😀", "2 +* 3", "((", "x//0", "1//0", "2%0",
         "10^100000000", "fact(1000001)", "fib(1000001)", "2^10000001",
         "modpow(2,10,0)", "modinv(2,4)", "tonelli(2,4)", "tobase(255,1)",
         "frombase('zz',16)", "gcd(12, 18)", "13435^3751 ÷ 9134281",
         "13435^3751 / 9134281", "dsqrt(2)", "pi", "e", "0/0", "(-1)", "2^-3",
         "x" * 12000, "9" * 500, "1" + "+1" * 200, "(" * 60 + "1" + ")" * 60]

MAX_ARG_CHARS = 100000
MEMORY_LIMIT_BYTES = 4 * 1024 ** 3
REPLAY_LIMIT = 20


def atom(rng):
    r = rng.random()
    if r < 0.45:
        return str(rng.choice(SMALL))
    if r < 0.60:
        return str(-rng.choice(SMALL))
    if r < 0.70:
        return str(rng.choice(BIG))
    if r < 0.85:
        f = rng.choice(FUNCS)
        return f"{f}({rng.choice(SMALL)})"
    f = rng.choice(FUNCS2 + FUNCS3)
    n = rng.choice([2, 3])
    args = ", ".join(str(rng.choice(SMALL)) for _ in range(n))
    return f"{f}({args})"


def expr(rng, depth=0):
    if depth > 3 or rng.random() < 0.4:
        return atom(rng)
    op = rng.choice(["+", "-", "*", "//", "%", "**"])
    if op == "**" and rng.random() < 0.7:
        return f"({atom(rng)})**{rng.choice([2, 3, 10, 100])}"
    return f"({expr(rng, depth+1)} {op} {expr(rng, depth+1)})"


def gen_input(rng):
    r = rng.random()
    if r < 0.55:
        return expr(rng)
    if r < 0.75:
        return rng.choice(WEIRD)
    f = rng.choice(FUNCS + FUNCS2 + FUNCS3)
    n = rng.choice([1, 1, 2, 3])
    args = ", ".join(str(rng.choice(SMALL + [10**6, -5, 0])) for _ in range(n))
    return f"{f}({args})"


def value_of(out):
    for line in out.splitlines():
        if line.startswith("  value:"):
            return line.split(":", 1)[1].strip()
    return None


def oracle(expr_text):
    """Pure-arithmetic oracle: Python ints only, small literals only."""
    try:
        tree = ast.parse(expr_text, mode="eval")
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, int) or abs(node.value) > 10**30:
                return None
        elif isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add,
                               ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod,
                               ast.Pow, ast.USub, ast.UAdd)):
            continue
        else:
            return None
    try:
        return str(eval(compile(tree, "<oracle>", "eval"), {"__builtins__": {}}))
    except Exception:
        return None


def _limit_preexec():
    """preexec_fn limiting the child to MEMORY_LIMIT_BYTES of virtual
    memory (POSIX only). Returns None where unsupported."""
    if resource is None or os.name != "posix":
        return None

    def _pre():
        try:
            resource.setrlimit(resource.RLIMIT_AS,
                               (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        except (ValueError, OSError):
            pass

    return _pre


def _load_pool_file(path):
    """Lenient pool read for the runner: a missing or damaged pool
    file means no pool entries, with a warning, never a crash."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except FileNotFoundError:
        return []  # no pool yet: normal, nothing to replay
    except (OSError, ValueError) as e:
        print(f"[warn] pool file {path} unreadable ({e}); skipping pool replay")
        return []


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--rounds", type=int, default=60)
    ap.add_argument("--timeout", type=int, default=10)
    ap.add_argument("--pool-dir", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "pool"),
        help="shared pool dir (critical.json / origins.json) to replay")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    cache = tempfile.mkdtemp(prefix="noob-cache-")
    env = dict(os.environ, BIGCALC_CACHE_DIR=cache)
    findings = []
    undetermined = []
    total = 0

    def run(argv, timeout=None):
        nonlocal total
        total += 1
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, args.target] + argv,
                               capture_output=True, text=True,
                               timeout=timeout or args.timeout, env=env,
                               preexec_fn=_limit_preexec())
            return p.returncode, p.stdout + p.stderr, time.time() - t0, None
        except subprocess.TimeoutExpired:
            return None, "", time.time() - t0, "TIMEOUT"
        except OSError as e:
            # e.g. "Argument list too long": a per-case failure, never
            # a reason to kill the whole run.
            return None, "", time.time() - t0, f"OS-ERROR: {e}"

    def note(kind, severity, inp, detail, cause="", fix=""):
        findings.append({"kind": kind, "severity": severity, "input": inp,
                         "detail": detail, "cause": cause, "fix": fix})
        print(f"[{severity}] {kind}: {inp!r} -> {detail[:200]}")

    def note_undetermined(inp, detail):
        undetermined.append({"input": inp, "detail": detail})
        print(f"[low] undetermined: {inp!r} -> {detail[:200]}")

    def note_os_error(inp, err):
        note("oversized-input", "low", inp[:100],
             f"could not run this input ({err}); recorded as a skip, "
             "not a bug", "input exceeds OS argument limits",
             "pass large inputs via stdin or a file, or shrink the case")

    # Replay past successful abnormal inputs (self-improving exploration):
    # the NEWEST inputs first, so new discoveries actually get replayed.
    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "findings.jsonl")
    replay = []
    if os.path.exists(log_path):
        for line in open(log_path):
            try:
                replay.append(json.loads(line)["input"])
            except Exception:
                pass
    for inp in reversed(replay[-REPLAY_LIMIT:]):
        rc, out, dt, err = run([inp])
        if err and err.startswith("OS-ERROR"):
            note_os_error(inp, err)
        elif err or "Traceback" in out:
            note("replay-regression", "high", inp, err or out[:200])

    # Replay the shared pool: pooled reports carry a reproduction
    # input and an expected value, so shared knowledge feeds the
    # search instead of sitting unread.
    pool_entries = (_load_pool_file(os.path.join(args.pool_dir, "critical.json"))
                    + _load_pool_file(os.path.join(args.pool_dir, "origins.json")))
    pool_repro = [e for e in pool_entries if (e.get("repro") or "").strip()]
    for entry in reversed(pool_repro[-REPLAY_LIMIT:]):
        inp = entry["repro"]
        expected = (entry.get("expected") or "").strip()
        rc, out, dt, err = run([inp])
        if err and err.startswith("OS-ERROR"):
            note_os_error(inp, err)
        elif err:
            note("pool-replay-hang", "medium", inp,
                 f"pool entry {entry.get('id')}: no output after {dt:.1f}s",
                 "timeout", "enforce per-run timeout; check for unbounded loop")
        elif "Traceback" in out:
            note("pool-regression", "high", inp,
                 f"pool entry {entry.get('id')}: still crashes: " + out[out.find("Traceback"):][:200],
                 "pooled bug still present", "fix the pooled bug")
        elif expected:
            if expected.startswith("error:"):
                if expected not in out:
                    note("pool-still-wrong", "high", inp,
                         f"pool entry {entry.get('id')}: expected {expected!r}, got {out[:200]!r}",
                         "pooled bug still present", "fix the pooled bug")
            else:
                v = value_of(out)
                if v is None:
                    note_undetermined(inp, f"pool entry {entry.get('id')}: no 'value:' line; cannot judge against expected {expected!r}")
                elif v != expected:
                    note("pool-still-wrong", "high", inp,
                         f"pool entry {entry.get('id')}: got {v!r}, expected {expected!r}",
                         "pooled bug still present", "fix the pooled bug")

    # Random abnormal expressions.
    for _ in range(args.rounds):
        try:
            inp = gen_input(rng)
        except Exception as e:
            note("runner-error", "low", "<generation>",
                 f"input generation failed: {e}", "generator bug",
                 "fix the generator")
            continue
        if len(inp) > MAX_ARG_CHARS:
            note("oversized-input", "low", inp[:100],
                 f"input is {len(inp)} chars, over the {MAX_ARG_CHARS}-char "
                 "single-argument cap; recorded as a skip, not a bug",
                 "input exceeds OS argument limits",
                 "pass large inputs via stdin or a file, or shrink the case")
            continue
        try:
            rc, out, dt, err = run([inp])
        except Exception as e:
            note("runner-error", "low", inp,
                 f"runner failed on this input: {e}", "runner bug",
                 "fix the runner")
            continue
        if err:
            if err.startswith("OS-ERROR"):
                note_os_error(inp, err)
            else:
                note("hang", "high", inp, f"no output after {dt:.1f}s", "timeout", "enforce per-run timeout; check for unbounded loop")
            continue
        if "Traceback" in out:
            note("crash", "high", inp, out[out.find("Traceback"):][:300], "uncaught exception", "catch and report as error:")
            continue
        if rc != 0 and not out.lstrip().startswith("error:"):
            note("abnormal-exit", "medium", inp, f"rc={rc} {out[:200]}", "non-error exit", "route all failures through error:")
            continue
        if rc == 0:
            v1 = value_of(out)
            if v1 is None:
                # No value to compare: correctness cannot be judged.
                # This is UNDETERMINED, never a pass.
                note_undetermined(inp, "no 'value:' line in output; correctness cannot be judged")
                continue
            # Repeat consistency: same input twice, value must match.
            rc2, out2, _, _ = run([inp])
            v2 = value_of(out2)
            if rc2 == 0 and v2 is not None and v1 != v2:
                note("inconsistent-repeat", "high", inp, f"{v1!r} vs {v2!r}", "nondeterminism or cache", "verify repeat determinism")
            # --verify cross-check: value must match plain run.
            rc3, out3, _, _ = run([inp, "--verify"])
            if rc3 == 0 and value_of(out3) is not None and value_of(out3) != v1:
                note("verify-mismatch", "high", inp, f"plain {v1!r} vs --verify {value_of(out3)!r}", "verification recomputes differently", "align verify path with compute path")
            if rc3 != 0 and "verification failed" in out3:
                note("verify-rejects-plain", "high", inp, out3[:200], "plain result fails its own verification", "fix computation or verification")
            # Oracle for pure arithmetic. Skip bare numbers: the short form
            # treats a bare N as 2^N, not as the literal value.
            exp = None
            if re.search(r"[+\-*/%^()a-zA-Z]", inp):
                exp = oracle(inp)
            if exp is not None and exp != v1:
                note("wrong-answer", "high", inp, f"got {v1!r}, oracle {exp!r}", "computation error", "fix computation")

    # Disorderly operations: same input, different / contradictory flags.
    for inp in ["fib(100)", "100!", "C(100,50)"]:
        base = run([inp])
        if value_of(base[1]) is None and base[0] == 0:
            note_undetermined(inp, "no 'value:' line in output; flag comparisons cannot judge correctness")
            continue
        for flags in [["--verify"], ["--no-cache"], ["--serial"], ["--jobs", "4"],
                      ["--serial", "--jobs", "4"], ["--verify", "--no-cache"]]:
            rc, out, dt, err = run([inp] + flags)
            if err:
                if err.startswith("OS-ERROR"):
                    note_os_error(inp + " " + " ".join(flags), err)
                else:
                    note("hang", "high", inp + " " + " ".join(flags), f"timeout {dt:.1f}s", "flag combo hangs", "check flag handling")
            elif rc == 0 and value_of(out) is not None and value_of(out) != value_of(base[1]):
                note("flag-changes-value", "high", inp + " " + " ".join(flags),
                     f"{value_of(base[1])!r} vs {value_of(out)!r}", "flag affects value", "flags must not change the value")

    # Load test: 100 small calls, watch timing.
    t0 = time.time()
    fails = 0
    worst = 0.0
    for i in range(100):
        inp = ["fib(100)", "100!", "C(100,50)"][i % 3]
        rc, out, dt, err = run([inp], timeout=10)
        worst = max(worst, dt)
        if err or rc != 0:
            fails += 1
    load_dt = time.time() - t0
    print(f"[load] 100 calls in {load_dt:.1f}s, worst single {worst:.2f}s, fails {fails}")
    if fails:
        note("load-failure", "medium", "100x small calls", f"{fails} failures", "load instability", "investigate")
    if worst > 5:
        note("load-slowdown", "medium", "100x small calls", f"worst {worst:.2f}s", "per-call slowdown under repetition", "investigate")

    # Save new findings for future self-improving runs.
    with open(log_path, "a") as f:
        for fd in findings:
            f.write(json.dumps(fd, ensure_ascii=False) + "\n")

    print("\n== NOOB report ==")
    print(f"1. tests run: {total}")
    print(f"2. bugs found: {len(findings)}")
    kinds = {}
    for fd in findings:
        kinds[fd["kind"]] = kinds.get(fd["kind"], 0) + 1
    print(f"3. kinds: {kinds or 'none'}")
    for i, fd in enumerate(findings, 1):
        print(f"4-8. [{i}] {fd['kind']} / {fd['severity']}: input={fd['input']!r} detail={fd['detail'][:200]} cause={fd['cause']} fix={fd['fix']}")
    if undetermined:
        print(f"UNDETERMINED: {len(undetermined)} cases (no 'value:' line; "
              "correctness could not be judged, not a pass)")
        for u in undetermined:
            print(f"  - input={u['input']!r} detail={u['detail'][:200]}")
    print("9. re-verify after fix: rerun with the same --seed; replay list now includes these inputs")


if __name__ == "__main__":
    main()
