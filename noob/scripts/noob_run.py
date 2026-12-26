#!/usr/bin/env python3
"""NOOB runner: disorderly trial verification for a bigcalc-like CLI script.

Usage: noob_run.py <target-script> [--seed N] [--rounds N] [--timeout S]
- Random abnormal expressions (huge ints, deep nesting, 0/negatives, //0,
  unsupported ops, unicode, mismatched parens, extreme precision).
- Disorderly operations: repeats with different flags, contradictory flags,
  random order, feeding output back as input.
- Load test: many small calls, timing watched.
- Findings are recorded to scripts/findings.jsonl so later runs replay the
  abnormal inputs that found bugs (self-improving exploration).
- The target is run in an isolated cache dir; nothing outside /tmp is touched.
"""
import ast, json, os, random, re, subprocess, sys, tempfile, time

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


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--rounds", type=int, default=60)
    ap.add_argument("--timeout", type=int, default=10)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    cache = tempfile.mkdtemp(prefix="noob-cache-")
    env = dict(os.environ, BIGCALC_CACHE_DIR=cache)
    findings = []
    total = 0

    def run(argv, timeout=None):
        nonlocal total
        total += 1
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, args.target] + argv,
                               capture_output=True, text=True,
                               timeout=timeout or args.timeout, env=env)
            return p.returncode, p.stdout + p.stderr, time.time() - t0, None
        except subprocess.TimeoutExpired:
            return None, "", time.time() - t0, "TIMEOUT"

    def note(kind, severity, inp, detail, cause="", fix=""):
        findings.append({"kind": kind, "severity": severity, "input": inp,
                         "detail": detail, "cause": cause, "fix": fix})
        print(f"[{severity}] {kind}: {inp!r} -> {detail[:200]}")

    # Replay past successful abnormal inputs (self-improving exploration).
    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "findings.jsonl")
    replay = []
    if os.path.exists(log_path):
        for line in open(log_path):
            try:
                replay.append(json.loads(line)["input"])
            except Exception:
                pass
    for inp in replay[:20]:
        rc, out, dt, err = run([inp])
        if err or (rc != 0 and "Traceback" in out):
            note("replay-regression", "high", inp, err or out[:200])

    # Random abnormal expressions.
    for _ in range(args.rounds):
        inp = gen_input(rng)
        rc, out, dt, err = run([inp])
        if err:
            note("hang", "high", inp, f"no output after {dt:.1f}s", "timeout", "enforce per-run timeout; check for unbounded loop")
            continue
        if "Traceback" in out:
            note("crash", "high", inp, out[out.find("Traceback"):][:300], "uncaught exception", "catch and report as error:")
            continue
        if rc != 0 and not out.lstrip().startswith("error:"):
            note("abnormal-exit", "medium", inp, f"rc={rc} {out[:200]}", "non-error exit", "route all failures through error:")
            continue
        if rc == 0:
            # Repeat consistency: same input twice, value must match.
            rc2, out2, _, _ = run([inp])
            v1, v2 = value_of(out), value_of(out2)
            if rc2 == 0 and v1 is not None and v1 != v2:
                note("inconsistent-repeat", "high", inp, f"{v1!r} vs {v2!r}", "nondeterminism or cache", "verify repeat determinism")
            # --verify cross-check: value must match plain run.
            rc3, out3, _, _ = run([inp, "--verify"])
            if rc3 == 0 and v1 is not None and value_of(out3) != v1:
                note("verify-mismatch", "high", inp, f"plain {v1!r} vs --verify {value_of(out3)!r}", "verification recomputes differently", "align verify path with compute path")
            if rc3 != 0 and "verification failed" in out3:
                note("verify-rejects-plain", "high", inp, out3[:200], "plain result fails its own verification", "fix computation or verification")
            # Oracle for pure arithmetic. Skip bare numbers: the short form
            # treats a bare N as 2^N, not as the literal value.
            exp = None
            if re.search(r"[+\-*/%^()a-zA-Z]", inp):
                exp = oracle(inp)
            if exp is not None and v1 is not None and v1 != exp:
                note("wrong-answer", "high", inp, f"got {v1!r}, oracle {exp!r}", "computation error", "fix computation")

    # Disorderly operations: same input, different / contradictory flags.
    for inp in ["fib(100)", "100!", "C(100,50)"]:
        base = run([inp])
        for flags in [["--verify"], ["--no-cache"], ["--serial"], ["--jobs", "4"],
                      ["--serial", "--jobs", "4"], ["--verify", "--no-cache"]]:
            rc, out, dt, err = run([inp] + flags)
            if err:
                note("hang", "high", inp + " " + " ".join(flags), f"timeout {dt:.1f}s", "flag combo hangs", "check flag handling")
            elif rc == 0 and value_of(out) != value_of(base[1]):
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
    print("9. re-verify after fix: rerun with the same --seed; replay list now includes these inputs")


if __name__ == "__main__":
    main()
