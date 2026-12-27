#!/usr/bin/env python3
"""Full regression suite for bigcalc.py. Usage: verify_bigcalc.py <path-to-bigcalc.py>"""
import subprocess
import sys
import time

SCRIPT = sys.argv[1]
PASS = FAIL = 0
FAILURES = []


def run(args, timeout=120):
    p = subprocess.run([sys.executable, SCRIPT] + args,
                       capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def check(name, args, expect, timeout=120):
    global PASS, FAIL
    try:
        rc, out = run(args, timeout)
    except subprocess.TimeoutExpired:
        FAIL += 1
        FAILURES.append(f"{name}: TIMEOUT")
        print(f"FAIL {name}: timeout")
        return
    ok = rc == 0 and all(e in out for e in expect)
    if ok:
        PASS += 1
        print(f"pass {name}")
    else:
        FAIL += 1
        FAILURES.append(f"{name}: rc={rc} out={out[:200]!r}")
        print(f"FAIL {name}: rc={rc}\n{out[:400]}")


def check_err(name, args, expect_sub, timeout=60):
    global PASS, FAIL
    try:
        rc, out = run(args, timeout)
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
        FAILURES.append(f"{name}: rc={rc} out={out[:200]!r}")
        print(f"FAIL {name}: rc={rc}\n{out[:400]}")


def timeit(name, args, timeout=180):
    t0 = time.time()
    rc, out = run(args, timeout)
    dt = time.time() - t0
    ok = rc == 0
    print(f"{'pass' if ok else 'FAIL'} {name}: {dt:.2f}s rc={rc}")
    global PASS, FAIL
    if ok:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append(f"{name}: rc={rc}")
    return out


# ---- isprime regressions (the fix) ----
check("isprime counterexample -> composite",
      ["isprime(318665857834031151167461)"], ["composite"])
check("isprime counterexample method deterministic 13 bases",
      ["isprime(318665857834031151167461)"],
      ["deterministic (Miller-Rabin, 13 bases)"])
check("isprime 2", ["isprime(2)"], ["prime"])
# small primes: Baillie-PSW must accept them (D-search edge cases)
for _p in (3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41):
    check(f"isprime {_p}", [f"isprime({_p})"], ["prime"])
check("isprime 104729", ["isprime(104729)"], ["prime"])
check("isprime 104730 composite", ["isprime(104730)"], ["composite"])
check("isprime 561 composite", ["isprime(561)"], ["composite"])
check("isprime 2^61-1", ["isprime(2305843009213693951)"], ["prime"])
check("isprime 2^127-1 (probable path)", ["isprime(170141183460469231731687303715884105727)"],
      ["prime", "probable prime (Miller-Rabin, 13 bases)"])
check("isprime largest prime below bound",
      ["isprime(3317044064679887385961813)"],
      ["prime", "deterministic (Miller-Rabin, 13 bases)"])
check("isprime smallest prime above bound",
      ["isprime(3317044064679887385962123)"],
      ["prime", "probable prime (Miller-Rabin, 13 bases)"])
check("isprime 2^64-1 composite", ["isprime(18446744073709551615)"], ["composite"])

# ---- factor cases (rho cap must not break them) ----
check("factor 360", ["factor(360)"],
      ["2^3 * 3^2 * 5", "divisors:", "24", "1170", "96"])
check("factor 2^64-1", ["factor(2^64-1)"],
      ["3 * 5 * 17 * 257 * 641 * 65537 * 6700417", "128",
       "31421980989189888768", "9208981628670443520"])
check("factor 18-digit semiprime", ["factor(999999943999999559)"],
      ["999999937 * 1000000007"])
check("factor 24-digit semiprime", ["factor(999999999948000000000451)"],
      ["999999999959 * 999999999989"])

# ---- new caps ----
# Length cap is tested with digit literals (depth 1), not flat +-chains:
# a left-associative a+b+c+... chain is ~5000 deep at 10000 chars and
# is correctly rejected by the depth cap instead.
long_ok = "1" * 10000                # exactly 10000 chars
long_bad = "1" * 10001               # 10001 chars
assert len(long_ok) == 10000, len(long_ok)
assert len(long_bad) == 10001, len(long_bad)
check("expr 10000 chars ok", ["expr", long_ok], ["digits: 10000"])
check_err("expr 10001 chars rejected", ["expr", long_bad], "expression too long")
# a long flat chain is a depth-cap case, not a length-cap case
flat150 = "1" + "+1" * 150
check_err("expr 150-term flat chain rejected (depth)", ["expr", flat150],
          "too deeply nested")
nested50 = "1"
for _ in range(50):
    nested50 = f"1+({nested50})"
check("expr 50-deep nesting ok", ["expr", nested50], ["51"])
nested150 = "1"
for _ in range(150):
    nested150 = f"1+({nested150})"
check_err("expr 150-deep nesting rejected", ["expr", nested150],
          "too deeply nested")

# ---- 37 short-form documented examples ----
check("bits 128", ["128"], ["340282366920938463463374607431768211455"])
check("2^64-1", ["2^64-1"], ["18446744073709551615"])
check("100! digits", ["100!"], ["digits: 158"])
check("C(100,50)", ["C(100,50)"], ["100891344545564193334812497256"])
check("P(100,5)", ["P(100,5)"], ["9034502400"])
check("gcd", ["gcd(12,18)"], ["value: 6"])
check("lcm", ["lcm(12,18)"], ["value: 36"])
check("modpow", ["modpow(2,1000000,1000000007)"], ["235042059"])
check("trail0 100", ["trail0(100)"], ["value: 24"])
check("bitlen 2^64-1", ["bitlen(2^64-1)"], ["64 bits"])
check("phi 360", ["phi(360)"], ["value: 96"])
check("isqrt 10^100", ["isqrt(10^100)"],
      ["100000000000000000000000000000000000000000000000000", "exact", "yes"])
check("icbrt 27", ["icbrt(27)"], ["value: 3", "exact", "yes"])
check("fib 100", ["fib(100)"], ["354224848179261915075"])
check("modinv", ["modinv(3,11)"], ["value: 4"])
check("egcd", ["egcd(1071,462)"], ["gcd:", "21", "x:", "-3", "y:", "7"])
check("digits 2^1000000", ["digits(2^1000000)"], ["301030"])
check("digitsum", ["digitsum(12345)"], ["15", "digital root", "6"])
check("tobase", ["tobase(255,16)"], ["FF"])
check("frombase", ['frombase("ff",16)'], ["255"])
# [v1.2.7] Leading zeros are valid input: the verifier compares
# numerically now, so "00ff" must convert to 255 instead of failing
# the round-trip check against the canonical "FF".
check("frombase 00ff", ['frombase("00ff",16)'], ["value: 255"])
check("frombase 0000", ['frombase("0000",16)'], ["value: 0"])
check("frombase 000101 base2", ['frombase("000101",2)'], ["value: 5"])
check("catalan 10", ["catalan(10)"], ["16796"])
check("bernoulli 12", ["bernoulli(12)"], ["-691/2730"])
check("faulhaber", ["faulhaber(10,3)"], ["3025"])
check("stirling2", ["stirling2(10,3)"], ["9330"])
check("stirling1", ["stirling1(5,2)"], ["-50"])
check("partition 100", ["partition(100)"], ["190569292"])
check("bell 10", ["bell(10)"], ["115975"])
check("harmonic 10", ["harmonic(10)"], ["7381/2520"])
check("mobius 30", ["mobius(30)"], ["-1"])
check("primorial 10", ["primorial(10)"], ["210"])
check("legendre", ["legendre(2,7)"], ["value: 1"])
# [v1.2.7] p=2 uses the documented convention (0 if a even, 1 if a
# odd); the verifier used to route through _jacobi and fail on it.
check("legendre(1,2)", ["legendre(1,2)"], ["value: 1"])
check("legendre(2,2)", ["legendre(2,2)"], ["value: 0"])
check("legendre(3,2)", ["legendre(3,2)"], ["value: 1"])
check("jacobi", ["jacobi(2,15)"], ["value: 1"])
# [v1.2.7] dsqrt at high precision: the Newton recomputation used to
# run only 8 fixed iterations (~197 digits), so prec 200 and 1000
# failed verification. It now iterates to convergence at prec+10.
check("dsqrt prec 200", ["--prec", "200", "dsqrt", "2"],
      ["verified:", "1.41421356237309504880168872420969807856"])
check("dsqrt prec 1000", ["--prec", "1000", "dsqrt", "2"],
      ["verified:", "1.41421356237309504880168872420969807856"])
check("pell 61", ["pell(61)"], ["1766319049", "226153980"])
check("tonelli 2,7", ["tonelli(2,7)"], ["value: 3"])
check("lucas", ["lucas(1000,500,7)"], ["value: 4"])
check("carmichael 561", ["carmichael(561)"], ["value: 80"])
check("expr fib+isqrt", ["expr", "fib(10) + isqrt(100)"], ["65"])
check("bits 1024 digits", ["1024"], ["digits: 309"])
check("2^100000 digits", ["2^100000"], ["digits: 30103"])
check("2^1000000 digits", ["2^1000000"], ["digits: 301030"])

# ---- paper-level examples ----
check("partition 1000", ["partition(1000)"],
      ["24061467864032622473692149727991"])
check("bell 20", ["bell(20)"], ["51724158235372"])
check("pell 109", ["pell(109)"], ["158070671986249", "15140424455100"])
check("tonelli no solution", ["tonelli(3,7)"], ["no solution"])
# [v1.2.6] Tonelli-Shanks proper path (p=13, not the p=7 shortcut)
check("tonelli 10,13", ["tonelli(10,13)"], ["value: 6"])
# [v1.2.6] Lucas with small moduli, not just p=7
check("lucas p=2", ["lucas(10,2,2)"], ["value: 1"])
check("lucas p=5", ["lucas(12,5,5)"], ["value: 2"])
# [v1.2.6] Carmichael on powers of 2 (the special 2^e>=3 branch)
check("carmichael 1", ["carmichael(1)"], ["value: 1"])
check("carmichael 2", ["carmichael(2)"], ["value: 1"])
check("carmichael 4", ["carmichael(4)"], ["value: 2"])
check("carmichael 8", ["carmichael(8)"], ["value: 2"])
check("carmichael 16", ["carmichael(16)"], ["value: 4"])
# [v1.2.6] Pell with an even continued-fraction period length
# (sqrt(13) = [3; 1,1,1,1,6], period 6)
check("pell 13 (even period)", ["pell(13)"], ["649", "180"])
# [v1.2.6] lcm with negative inputs must stay non-negative
check("lcm(-12,18)", ["lcm(-12,18)"], ["value: 36"])
check("lcm(12,-18)", ["lcm(12,-18)"], ["value: 36"])
check("lcm(-12,-18)", ["lcm(-12,-18)"], ["value: 36"])
# [v1.2.6] pow edge inputs are verified exactly, not skipped
# (explicit form: pow(...) is not a smart() function call)
check("pow 1 100", ["pow", "1", "100"], ["value: 1"])
check("pow 0 100", ["pow", "0", "100"], ["value: 0"])
check("pow 2 0", ["pow", "2", "0"], ["value: 1"])
check("pow -1 100", ["pow", "-1", "100"], ["value: 1"])
check("stirling1 s(4,2)=+11", ["stirling1(4,2)"], ["value: 11"])
check("egcd negative fixed", ["egcd(12,-18)"],
      ["gcd:", "6"])
check("egcd -5,0", ["egcd(-5,0)"], ["gcd:", "5"])
check("bitlen -129", ["bitlen(-129)"], ["9 bits", "16-bit"])
check("bitlen -128", ["bitlen(-128)"], ["8 bits"])
check("bitlen -1", ["bitlen(-1)"], ["1 bit"])
check("icbrt -27", ["icbrt(-27)"], ["-3"])
check("isqrt non-exact", ["isqrt(10^100+1)"], ["exact", "no"])

# ---- error cases (must fail) ----
check_err("expr fact over cap", ["expr", "fact(1000001)"], "too large")
check_err("expr fib over cap", ["expr", "fib(1000001)"], "too large")
check_err("expr catalan over cap", ["expr", "catalan(1000001)"], "too large")
check_err("expr phi over cap", ["expr", "phi(10^40)"], "too large")
check_err("float division rejected", ["expr", "7/2"], "unsupported expression")
check_err("negative factorial", ["fact(-1)"], "error")
check_err("import rejected", ["expr", "__import__('os')"], "unsupported expression")
check_err("modinv not coprime", ["modinv(2,4)"], "not coprime")

# ---- timings (rough) ----
timeit("2^10000000 (3,010,300 digits)", ["2^10000000"], timeout=60)
timeit("1000000! (5,565,709 digits)", ["1000000!"], timeout=120)
timeit("partition(10000)", ["partition(10000)"], timeout=60)
timeit("bell(1000)", ["bell(1000)"], timeout=60)
timeit("primorial(1000000)", ["primorial(1000000)"], timeout=60)

print(f"\n==== {PASS} passed, {FAIL} failed ====")
if FAILURES:
    print("FAILURES:")
    for f in FAILURES:
        print(" -", f)
# Pin the expected total: a test deleted by accident must fail loudly
# instead of silently passing with fewer checks.
EXPECTED_TOTAL = 121
if PASS + FAIL != EXPECTED_TOTAL:
    print(f"FAIL: expected {EXPECTED_TOTAL} checks, "
          f"ran {PASS + FAIL}")
    sys.exit(1)
sys.exit(1 if FAIL else 0)
