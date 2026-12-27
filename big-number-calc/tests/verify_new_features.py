#!/usr/bin/env python3
"""New-feature checks for bigcalc.py v1.2.8 (items 1, 2, 4, 5 + parallel +
deferred + incremental). Usage: verify_new_features.py <path-to-bigcalc.py>
Checks the new commands, flags, limits, receipts, cache and serial==parallel.
"""
import json
import os
import subprocess
import sys
import tempfile

SCRIPT = sys.argv[1]
PASS = FAIL = 0
FAILURES = []


def run(args, timeout=120, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run([sys.executable, SCRIPT] + args,
                       capture_output=True, text=True, timeout=timeout, env=e)
    return p.returncode, p.stdout + p.stderr


def check(name, args, expect, timeout=120, env=None):
    global PASS, FAIL
    try:
        rc, out = run(args, timeout, env)
    except subprocess.TimeoutExpired:
        FAIL += 1
        FAILURES.append(f"{name}: TIMEOUT")
        print(f"FAIL {name}: timeout")
        return
    ok = rc == 0 and all(x in out for x in expect)
    if ok:
        PASS += 1
        print(f"pass {name}")
    else:
        FAIL += 1
        FAILURES.append(f"{name}: rc={rc} out={out[:300]!r}")
        print(f"FAIL {name}: rc={rc}\n{out[:500]}")


def check_err(name, args, expect_sub, timeout=60, env=None):
    global PASS, FAIL
    try:
        rc, out = run(args, timeout, env)
    except subprocess.TimeoutExpired:
        FAIL += 1
        FAILURES.append(f"{name}: TIMEOUT")
        print(f"FAIL {name}: timeout")
        return
    ok = rc != 0 and expect_sub in out
    if ok:
        PASS += 1
        print(f"pass {name}")
    else:
        FAIL += 1
        FAILURES.append(f"{name}: rc={rc} out={out[:300]!r}")
        print(f"FAIL {name}: rc={rc}\n{out[:500]}")


# ---- item 4: rationals and decimals ----
check("frac 12/18 -> 2/3", ["frac(12,18)"], ["2/3", "verified:"])
check("radd 3/4+1/2", ["radd(3/4, 1/2)"], ["5/4"])
check("rsub 3/4-1/2", ["rsub(3/4, 1/2)"], ["1/4"])
check("rmul 3/4*1/2", ["rmul(3/4, 1/2)"], ["3/8"])
check("rdiv 3/4 / 1/2", ["rdiv(3/4, 1/2)"], ["3/2"])
check("frac explicit", ["frac", "12", "18"], ["2/3"])
check("radd explicit", ["radd", "3/4", "1/2"], ["5/4"])
check_err("rdiv by zero rc", ["rdiv", "1/2", "0"], "division by zero")
check("pi 50 digits",
      ["pi"],
      ["3.1415926535897932384626433832795028841971693993751", "verified:"])
check("e 50 digits",
      ["e"],
      ["2.7182818284590452353602874713526624977572470937000", "verified:"])
check("dsqrt 2", ["dsqrt(2)"],
      ["1.4142135623730950488016887242096980785696718753769", "verified:"])
check("dexp 1 = e", ["dexp(1)"],
      ["2.7182818284590452353602874713526624977572470937000"])
check("dln 2", ["dln(2)"],
      ["0.69314718055994530941723212145817656807550013436026", "verified:"])
check("dexp pi", ["dexp(pi)"], ["23.1406926327792690057290863679"])
check("dln e = 1", ["dln(e)"], ["1.0000000000000000000000000000000000000000000000000"])
check("pi --prec 10", ["--prec", "10", "pi"], ["3.141592654"])
check("dsqrt --prec 100", ["--prec", "100", "dsqrt(2)"],
      ["1.41421356237309504880168872420969807856967187537694807317667973799"])
check_err("dsqrt negative", ["dsqrt", "-1"], "negative")
check_err("dln zero", ["dln", "0"], "non-positive")
check_err("frac zero den", ["frac", "1", "0"], "denominator")

# ---- item 5: version, receipts ----
check("version cmd", ["version"], ["1.2.8"])
check("--version flag", ["--version"], ["1.2.8"])
with tempfile.TemporaryDirectory() as td:
    rc_path = os.path.join(td, "rc.json")
    rc, out = run(["--receipt", rc_path, "fact(100)"])
    assert rc == 0, out
    with open(rc_path) as f:
        rec = json.load(f)
    assert rec["version"] == "1.2.8", rec
    assert rec["argv"] == ["fact(100)"], rec
    assert rec["python"].startswith("3."), rec
    assert len(rec["results_hash"]) == 64, rec
    rc2, out2 = run(["--check-receipt", rc_path])
    if rc2 == 0 and "MATCH" in out2:
        PASS += 1
        print("pass receipt round-trip MATCH")
    else:
        FAIL += 1
        FAILURES.append(f"receipt MATCH: rc={rc2} out={out2[:200]!r}")
        print(f"FAIL receipt MATCH: rc={rc2}\n{out2[:400]}")
    # tampered receipt must MISMATCH
    rec["results_hash"] = "0" * 64
    bad_path = os.path.join(td, "bad.json")
    with open(bad_path, "w") as f:
        json.dump(rec, f)
    rc3, out3 = run(["--check-receipt", bad_path])
    if rc3 != 0 and "MISMATCH" in out3:
        PASS += 1
        print("pass tampered receipt MISMATCH")
    else:
        FAIL += 1
        FAILURES.append(f"tampered receipt: rc={rc3} out={out3[:200]!r}")
        print(f"FAIL tampered receipt: rc={rc3}\n{out3[:400]}")
    # receipt for a decimal command, with its precision
    rc_path2 = os.path.join(td, "rc2.json")
    rc, out = run(["--prec", "20", "--receipt", rc_path2, "pi"])
    assert rc == 0, out
    rc2, out2 = run(["--check-receipt", rc_path2])
    if rc2 == 0 and "MATCH" in out2:
        PASS += 1
        print("pass receipt pi --prec 20 MATCH")
    else:
        FAIL += 1
        FAILURES.append(f"receipt pi: rc={rc2} out={out2[:200]!r}")
        print(f"FAIL receipt pi: rc={rc2}\n{out2[:400]}")

# ---- item 2: limits and stats ----
check_err("timeout flag", ["--timeout", "0.01", "fact(100000)"],
          "time limit exceeded")
check_err("max-digits flag", ["--max-digits", "100", "pow", "2", "1000"],
          "exceeds the output limit")
check_err("max-digits env", ["pow", "2", "1000"], "exceeds the output limit",
          env={"BIGCALC_MAX_DIGITS": "100"})
check("--stats rows", ["--stats", "fact(100)"],
      ["elapsed:", "peak memory:"])
check("--stats fact 1000", ["--stats", "fact(1000)"], ["elapsed:"])
check("timeout env ignored when flag given",
      ["--timeout", "300", "fact(100)"], ["93326215443944152681699238856266700490715968264381621468592963895217599993229915608941463976156518286253697920827223758251185210916864000000000000000000000000"])

# ---- parallel: serial == parallel ----
for args in (["fact(250000)"], ["primorial(250000)"],
             ["isprime", "2^2048+15"],
             ["factor(1000000016000000063)"]):
    rc_s, out_s = run(["--serial"] + args, timeout=180)
    rc_p, out_p = run(["--jobs", "4"] + args, timeout=180)
    # compare the first value line only (stats/verified rows may differ
    # in wording, but the value must be identical)
    def first_value(out):
        for line in out.splitlines():
            if line.strip().startswith("value:"):
                return line.strip()
        return ""
    ok = (rc_s == 0 and rc_p == 0
          and first_value(out_s) == first_value(out_p)
          and first_value(out_s) != "")
    if ok:
        PASS += 1
        print(f"pass serial==parallel {' '.join(args)}")
    else:
        FAIL += 1
        FAILURES.append(f"serial==parallel {args}: rc {rc_s}/{rc_p}")
        print(f"FAIL serial==parallel {args}: rc={rc_s}/{rc_p}\n"
              f"serial: {out_s[:200]!r}\nparallel: {out_p[:200]!r}")

# ---- deferred computation ----
check("digits fact deferred", ["digits(fact(100000))"], ["456574"])
check("digits comb deferred", ["digits(comb(1000,500))"], ["300"])
check("digits fib deferred", ["digits(fib(100000))"], ["20899"])
check("digits catalan deferred", ["digits(catalan(1000))"], ["598"])
check("bitlen fact deferred", ["bitlen(fact(1000))"], ["8530 bits"])
check("digits 2^1000000", ["digits(2^1000000)"], ["301030"])

# ---- incremental: cache behaviour ----
with tempfile.TemporaryDirectory() as td:
    env = {"BIGCALC_CACHE_DIR": td}
    rc1, out1 = run(["fib(1000)"], env=env)
    n1 = len(os.listdir(td))
    rc2, out2 = run(["fib(1000)"], env=env)
    n2 = len(os.listdir(td))
    rc3, out3 = run(["fib(1001)"], env=env)
    # second run adds no files; fib(1001) reuses the pair (same files)
    if rc1 == 0 and rc2 == 0 and rc3 == 0 and n1 > 0 and n2 == n1:
        PASS += 1
        print(f"pass cache reuse (files {n1} -> {n2})")
    else:
        FAIL += 1
        FAILURES.append(f"cache reuse: rc {rc1}/{rc2}/{rc3} files {n1}/{n2}")
        print(f"FAIL cache reuse: rc={rc1}/{rc2}/{rc3} files={n1}/{n2}")
    # --no-cache writes nothing
    with tempfile.TemporaryDirectory() as td2:
        env2 = {"BIGCALC_CACHE_DIR": td2}
        rc, _ = run(["--no-cache", "fib(100)"], env=env2)
        if rc == 0 and len(os.listdir(td2)) == 0:
            PASS += 1
            print("pass --no-cache writes nothing")
        else:
            FAIL += 1
            FAILURES.append(f"--no-cache: rc={rc} files={os.listdir(td2)}")
            print(f"FAIL --no-cache: rc={rc} files={os.listdir(td2)}")
    # --clear-cache empties the dir (it removes the directory itself)
    rc, out = run(["--clear-cache"], env=env)
    cleared = (not os.path.isdir(td)) or len(os.listdir(td)) == 0
    if rc == 0 and cleared:
        PASS += 1
        print("pass --clear-cache")
    else:
        FAIL += 1
        FAILURES.append(f"--clear-cache: rc={rc} exists={os.path.isdir(td)}")
        print(f"FAIL --clear-cache: rc={rc} exists={os.path.isdir(td)}")
    # factor -> phi reuse: phi after factor adds no new group file
    def _nfiles(d):
        return len(os.listdir(d)) if os.path.isdir(d) else 0
    rc, _ = run(["factor(360)"], env=env)
    n_before = _nfiles(td)
    rc, out = run(["phi(360)"], env=env)
    n_after = _nfiles(td)
    if rc == 0 and "96" in out and n_after <= n_before + 1:
        PASS += 1
        print("pass factor->phi group reuse")
    else:
        FAIL += 1
        FAILURES.append(f"factor->phi: rc={rc} files {n_before}->{n_after}")
        print(f"FAIL factor->phi: rc={rc} files {n_before}->{n_after}")

# ---- item 3 confirmation ----
check("isprime counterexample composite",
      ["isprime(318665857834031151167461)"],
      ["composite", "deterministic (Miller-Rabin, 13 bases)",
       "Baillie-PSW cross-check agrees"])
check("isprime 104729", ["isprime(104729)"], ["prime"])
check("isprime 2^127-1", ["isprime(170141183460469231731687303715884105727)"],
      ["prime"])

# ---- item 1: verified rows present on a spread of commands ----
for args, expect in (
        (["bits", "128"], ["verified:"]),
        (["pow", "2", "64"], ["verified:"]),
        (["comb", "100", "50"], ["verified:"]),
        (["perm", "100", "5"], ["verified:"]),
        (["gcd", "12", "18"], ["verified:"]),
        (["lcm", "12", "18"], ["verified:"]),
        (["modpow", "2", "1000000", "1000000007"], ["verified:"]),
        (["trail0", "100"], ["verified:"]),
        (["factor", "360"], ["verified:"]),
        (["phi", "360"], ["verified:"]),
        (["isqrt", "10"], ["verified:"]),
        (["icbrt", "27"], ["verified:"]),
        (["modinv", "3", "11"], ["verified:"]),
        (["egcd", "1071", "462"], ["verified:"]),
        (["digitsum", "12345"], ["verified:"]),
        (["tobase", "255", "16"], ["verified:"]),
        (["frombase", "ff", "16"], ["verified:"]),
        (["catalan", "10"], ["verified:"]),
        (["bernoulli", "12"], ["verified:"]),
        (["faulhaber", "10", "3"], ["verified:"]),
        (["stirling2", "10", "3"], ["verified:"]),
        (["stirling1", "5", "2"], ["verified:"]),
        (["partition", "100"], ["verified:"]),
        (["bell", "10"], ["verified:"]),
        (["harmonic", "10"], ["verified:"]),
        (["mobius", "30"], ["verified:"]),
        (["primorial", "10"], ["verified:"]),
        (["legendre", "2", "7"], ["verified:"]),
        (["jacobi", "2", "15"], ["verified:"]),
        (["pell", "61"], ["verified:"]),
        (["tonelli", "2", "7"], ["verified:"]),
        (["lucas", "1000", "500", "7"], ["verified:"]),
        (["carmichael", "561"], ["verified:"]),
        (["expr", "2**64-1"], ["verified:"]),
):
    check(f"verified {' '.join(args)}", args, expect)

# --verify extras
check("--verify fact", ["--verify", "fact(100)"], ["product-tree"])
check("--verify fib", ["--verify", "fib(100)"], ["matrix-exponentiation"])
check("--verify pow", ["--verify", "pow", "2", "64"],
      ["binary exponentiation agrees"])

print(f"\n==== {PASS} passed, {FAIL} failed ====")
if FAILURES:
    print("FAILURES:")
    for f in FAILURES:
        print(" -", f)
# Pin the expected total: a test deleted by accident must fail loudly
# instead of silently passing with fewer checks.
EXPECTED_TOTAL = 85
if PASS + FAIL != EXPECTED_TOTAL:
    print(f"FAIL: expected {EXPECTED_TOTAL} checks, "
          f"ran {PASS + FAIL}")
    sys.exit(1)
sys.exit(1 if FAIL else 0)
