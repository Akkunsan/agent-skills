#!/usr/bin/env python3
"""Tamper tests for bigcalc.py: systematically corrupt one result field
per command and assert verify_command catches it.

Usage: verify_tamper.py <path-to-bigcalc.py>

Method: call the wrapped cmd_* (which computes and verifies the correct
result), strip the trailing ("verified", ...) row, mutate one field,
then call verify_command directly.

- check_caught: the tamper MUST raise ValueError (the verifier's job).
- check_gap: the verifier legitimately cannot catch this tamper; the
  case is recorded with its reason, never forced to pass. A gap that
  later gets fixed must move to check_caught (it will fail loudly here
  if it starts raising).
- check_skip: the verifier returns a "skipped:" string by design for
  inputs too large for its check; the skip itself is pinned here.

Stdlib only, deterministic, no network. Small inputs only, so the
whole suite runs in well under a minute.
"""
import contextlib
import importlib.util
import json
import math
import os
import sys
import tempfile
from decimal import Decimal, localcontext
from fractions import Fraction


def _dec_add(v, delta):
    """Add delta to a Decimal in a 60-digit context, so only the
    intended digits change (the default 28-digit context would
    truncate the value to 28 digits)."""
    with localcontext() as ctx:
        ctx.prec = 60
        return v + Decimal(delta)

TMPDIR = tempfile.mkdtemp(prefix="bigcalc-tamper-")
os.environ["BIGCALC_CACHE_DIR"] = TMPDIR

SCRIPT = sys.argv[1]
PASS = FAIL = 0
CAUGHT = 0
SKIPPED = 0
FAILURES = []
GAPS = []
REGRESSION = []


def load(path):
    spec = importlib.util.spec_from_file_location("bigcalc_tamper", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m = load(SCRIPT)


@contextlib.contextmanager
def flags(**kw):
    old = {k: getattr(m, k) for k in kw}
    for k, v in kw.items():
        setattr(m, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(m, k, v)


def raw(cmd, *args):
    """Run a cmd_* (wrapped: computes + verifies) and return the
    results without the trailing verified row."""
    results = list(getattr(m, f"cmd_{cmd}")(*args))
    if results and results[-1][0] == "verified":
        results = results[:-1]
    return results


def mut(results, row, fn):
    out = list(results)
    label, val = out[row]
    out[row] = (label, fn(val))
    return out


def check_caught(name, vname, args, results):
    global PASS, FAIL, CAUGHT
    try:
        m.verify_command(vname, args, results)
    except ValueError as e:
        PASS += 1
        CAUGHT += 1
        print(f"pass {name} (caught: {e})")
        return
    FAIL += 1
    FAILURES.append(f"{name}: NOT caught")
    print(f"FAIL {name}: tamper was NOT caught")


def check_ok(name, fn):
    """A regression check: fn() must run without raising (the fixed
    behavior holds: a computation that used to crash now succeeds,
    or a corrupt cache is discarded and the result recomputed).
    Counts separately from tamper catches."""
    global PASS, FAIL
    try:
        fn()
    except Exception as e:
        FAIL += 1
        FAILURES.append(f"{name}: raised {type(e).__name__}: {e}")
        print(f"FAIL {name}: raised {type(e).__name__}: {e}")
        return
    PASS += 1
    REGRESSION.append(name)
    print(f"pass {name}")


def check_raises_valueerror(name, fn):
    """A regression check: fn() must raise ValueError (and nothing else).
    Used for inputs that used to crash with an uncaught exception
    (e.g. wrong argument counts in the expr path)."""
    global PASS, FAIL
    try:
        fn()
    except ValueError as e:
        PASS += 1
        REGRESSION.append(name)
        print(f"pass {name} (ValueError: {e})")
        return
    except Exception as e:
        FAIL += 1
        FAILURES.append(f"{name}: raised {type(e).__name__}: {e}")
        print(f"FAIL {name}: raised {type(e).__name__}: {e}")
        return
    FAIL += 1
    FAILURES.append(f"{name}: no error raised")
    print(f"FAIL {name}: no error raised")


def check_gap(name, vname, args, results, reason):
    global PASS, FAIL
    try:
        r = m.verify_command(vname, args, results)
    except ValueError as e:
        FAIL += 1
        FAILURES.append(f"{name}: gap case unexpectedly caught: {e}")
        print(f"FAIL {name}: gap case was caught (move it to check_caught)")
        return
    PASS += 1
    GAPS.append(f"{name}: {reason} (verify returned {r!r})")
    print(f"pass {name} (known gap recorded)")


def check_skip(name, vname, args, results, expect="skipped:"):
    global PASS, FAIL, SKIPPED
    try:
        r = m.verify_command(vname, args, results)
    except ValueError as e:
        FAIL += 1
        FAILURES.append(f"{name}: raised instead of skipping: {e}")
        print(f"FAIL {name}: raised instead of skipping")
        return
    if r is not None and expect in r:
        PASS += 1
        SKIPPED += 1
        print(f"pass {name} (skipped as designed: {r})")
    else:
        FAIL += 1
        FAILURES.append(f"{name}: expected skip, got {r!r}")
        print(f"FAIL {name}: expected skip, got {r!r}")


# ---- the 9 ad-hoc patterns, folded in (marked [ad-hoc]) ----

# bits: all four rows feed the identities
r = raw("bits", 128)
check_caught("bits umax+1", "bits", (128,), mut(r, 1, lambda v: v + 1))
check_caught("bits smax+1", "bits", (128,), mut(r, 2, lambda v: v + 1))
check_caught("bits smin+1", "bits", (128,), mut(r, 3, lambda v: v + 1))
check_caught("bits 2^N+1", "bits", (128,), mut(r, 0, lambda v: v + 1))
# [v1.2.7] All four rows corrupted together to a self-consistent but
# wrong set (10, 9, 4, -5): the old verifier only checked relations
# between rows and passed this. Each row is now checked against n.
check_caught("bits all 4 rows coordinated", "bits", (128,),
             [("2^N", 10), ("unsigned max (2^128 - 1)", 9),
              ("signed max (2^127 - 1)", 4), ("signed min (-2^127)", -5)])

# pow: mod 97/89 spot check + digit estimate
r = raw("pow", 2, 100)
check_caught("pow +1", "pow", (2, 100), mut(r, 0, lambda v: v + 1))
check_caught("pow +8633 (97*89)", "pow", (2, 100), mut(r, 0, lambda v: v + 8633),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("pow +8633 (--verify)", "pow", (2, 100),
                 mut(r, 0, lambda v: v + 8633))

# [v1.2.6] A tamper by the product of all three moduli (97*89*101 =
# 871933) preserves every residue and the digit count, so the
# always-on check cannot catch it: a known gap by design, caught
# only by the --verify full recomputation.
check_gap("pow +871933 (97*89*101, always-on gap)", "pow", (2, 100),
          mut(r, 0, lambda v: v + 871933),
          "multi-residue spot check only; +871933 preserves all three "
          "residues and the digit count")
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("pow +871933 (--verify)", "pow", (2, 100),
                 mut(r, 0, lambda v: v + 871933))

# [v1.2.6] pow edge inputs (base 0/1/-1, exp 0) used to skip
# verification entirely; they are now verified exactly.
for _b, _e in [(1, 100), (0, 100), (2, 0), (-1, 100), (-1, 101)]:
    _r = raw("pow", _b, _e)
    check_caught(f"pow({_b},{_e}) ->999", "pow", (_b, _e),
                 mut(_r, 0, lambda v: 999))

# fact: lgamma digit count + Legendre trailing zeros
r = raw("fact", 100)
check_caught("fact +1 [ad-hoc]", "fact", (100,), mut(r, 0, lambda v: v + 1))
check_caught("fact +10^24", "fact", (100,), mut(r, 0, lambda v: v + 10 ** 24),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("fact +10^24 (--verify)", "fact", (100,),
                 mut(r, 0, lambda v: v + 10 ** 24))

# [v1.2.6] 8633 * 10^24 preserves the trailing-zero count (24) and
# both residues (8633 = 97*89), so the always-on check cannot catch
# it: a known gap by design, caught only by --verify.
check_gap("fact +8633*10^24 (always-on gap)", "fact", (100,),
          mut(r, 0, lambda v: v + 8633 * 10 ** 24),
          "multi-residue spot check only; the tamper preserves the "
          "trailing zeros and both residues")
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("fact +8633*10^24 (--verify)", "fact", (100,),
                 mut(r, 0, lambda v: v + 8633 * 10 ** 24))

# comb: C(n,k) mod 97 via Lucas
r = raw("comb", 100, 50)
check_caught("comb +1", "comb", (100, 50), mut(r, 0, lambda v: v + 1))
check_caught("comb +97", "comb", (100, 50), mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("comb +97 (--verify)", "comb", (100, 50),
                 mut(r, 0, lambda v: v + 97))

# [v1.2.6] +8633 (= 97*89) preserves both residues: a known gap by
# design in the always-on check, caught only by --verify.
check_gap("comb +8633 (97*89, always-on gap)", "comb", (100, 50),
          mut(r, 0, lambda v: v + 8633),
          "multi-residue spot check only; +8633 preserves both residues")
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("comb +8633 (--verify)", "comb", (100, 50),
                 mut(r, 0, lambda v: v + 8633))

# [v1.2.7] --verify full recomputation caps: comb's factorial-ratio
# recomputation applies only for n <= 10000. At the cap it catches
# the mod-product tamper; just above it, even --verify cannot.
_r = raw("comb", 10000, 5000)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("comb(10000,5000) +8633 (--verify, at cap)", "comb",
                 (10000, 5000), mut(_r, 0, lambda v: v + 8633))
_r = raw("comb", 10001, 5000)
with flags(CFG_VERIFY_EXTRA=True):
    check_gap("comb(10001,5000) +8633 (--verify, above cap)", "comb",
              (10001, 5000), mut(_r, 0, lambda v: v + 8633),
              "n > 10000: --verify factorial-ratio recomputation "
              "does not apply; only the mod 97/89 spot check runs")

# perm: P(n,k) mod 1009/101 via direct product
r = raw("perm", 100, 5)
check_caught("perm +1", "perm", (100, 5), mut(r, 0, lambda v: v + 1))
check_caught("perm +1009", "perm", (100, 5), mut(r, 0, lambda v: v + 1009),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("perm +1009 (--verify)", "perm", (100, 5),
                 mut(r, 0, lambda v: v + 1009))

# [v1.2.6] +1009*101 preserves both residues: a known gap by design
# in the always-on check, caught only by --verify.
check_gap("perm +1009*101 (always-on gap)", "perm", (100, 5),
          mut(r, 0, lambda v: v + 1009 * 101),
          "multi-residue spot check only; +1009*101 preserves both "
          "residues")
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("perm +1009*101 (--verify)", "perm", (100, 5),
                 mut(r, 0, lambda v: v + 1009 * 101))

# [v1.2.7] --verify full recomputation caps: perm's falling-product
# recomputation applies only for k <= 1000. At the cap it catches
# the mod-product tamper; just above it, even --verify cannot.
_r = raw("perm", 1000, 1000)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("perm k=1000 +1009*101 (--verify, at cap)", "perm",
                 (1000, 1000), mut(_r, 0, lambda v: v + 1009 * 101))
_r = raw("perm", 1100, 1001)
with flags(CFG_VERIFY_EXTRA=True):
    check_gap("perm k=1001 +1009*101 (--verify, above cap)", "perm",
              (1100, 1001), mut(_r, 0, lambda v: v + 1009 * 101),
              "k > 1000: --verify falling-product recomputation "
              "does not apply; only the mod 1009/101 spot check runs")

# gcd: divides both inputs, cofactors coprime (exact)
r = raw("gcd", 12, 18)
check_caught("gcd 6->7", "gcd", (12, 18), mut(r, 0, lambda v: 7))
check_caught("gcd 6->3 (cofactors not coprime)", "gcd", (12, 18),
             mut(r, 0, lambda v: 3))
check_caught("gcd 6->-6 (negative)", "gcd", (12, 18),
             mut(r, 0, lambda v: -6))

# lcm: divisible by both, equals |a*b|/gcd (exact)
r = raw("lcm", 12, 18)
check_caught("lcm +1", "lcm", (12, 18), mut(r, 0, lambda v: v + 1))
check_caught("lcm 36->72", "lcm", (12, 18), mut(r, 0, lambda v: 72))

# [v1.2.6] Negative inputs: math.lcm is non-negative, so the
# verifier must use |a*b|/gcd (a*b/gcd used to reject the correct
# result 36 for lcm(-12, 18) and lcm(12, -18)).
def _lcm_neg_ok():
    for _a, _b in [(-12, 18), (12, -18), (-12, -18)]:
        if raw("lcm", _a, _b)[0][1] != 36:
            raise AssertionError(f"lcm({_a},{_b}) must be 36")
check_ok("lcm negative inputs compute 36", _lcm_neg_ok)
r = raw("lcm", -12, 18)
check_caught("lcm(-12,18) 36->-36", "lcm", (-12, 18),
             mut(r, 0, lambda v: -36))

# modpow: independent binary exponentiation (exact)
r = raw("modpow", 2, 1000000, 1000000007)
check_caught("modpow wrong value [ad-hoc]", "modpow",
             (2, 1000000, 1000000007), mut(r, 0, lambda v: v + 1))

# isprime: Baillie-PSW cross-check (both label directions)
r = raw("isprime", 104730)
check_caught("isprime 104730 flipped to prime [ad-hoc]", "isprime",
             (104730,), mut(r, 0, lambda v: "prime"))
r = raw("isprime", 104729)
check_caught("isprime 104729 flipped to composite", "isprime",
             (104729,), mut(r, 0, lambda v: "composite"))
check_caught("isprime method row tampered", "isprime", (104729,),
             mut(r, 1, lambda v: "probable prime (Miller-Rabin, 13 bases)"))

# trail0: (n - s_5(n))/4 (exact)
r = raw("trail0", 100)
check_caught("trail0 +1", "trail0", (100,), mut(r, 0, lambda v: v + 1))

# bitlen: bit length brackets the value; bytes/fits rows are derived
r = raw("bitlen", "2^64-1")
check_caught("bitlen 64->65 bits", "bitlen", ("2^64-1",),
             mut(r, 0, lambda v: "65 bits"))
check_caught("bitlen bytes row tampered", "bitlen", ("2^64-1",),
             mut(r, 1, lambda v: "9 bytes"))
check_caught("bitlen fits row tampered", "bitlen", ("2^64-1",),
             mut(r, 2, lambda v: v.replace("64-bit", "32-bit")))

# factor: product + per-factor primality; derived rows too
r = raw("factor", 360)
check_caught("factor wrong prime 5->7", "factor", (360,),
             mut(r, 0, lambda v: v.replace(" * 5", " * 7")))
check_caught("factor composite factor 25", "factor", (360,),
             mut(r, 0, lambda v: v.replace(" * 5", " * 25")))
check_caught("factor divisors row tampered", "factor", (360,),
             mut(r, 1, lambda v: v + 1))
check_caught("factor divisor-sum row tampered", "factor", (360,),
             mut(r, 2, lambda v: v + 1))
check_caught("factor phi row tampered", "factor", (360,),
             mut(r, 3, lambda v: v + 1))
r = raw("factor", 1)
check_caught("factor(1) divisors row tampered", "factor", (1,),
             mut(r, 1, lambda v: v + 1))
BIG = 2 * 3317044064679887385962123  # 2 x smallest prime above the MR bound
r = raw("factor", BIG)
check_caught("factor above-bound composite factor", "factor", (BIG,),
             mut(r, 0, lambda v: v.replace("3317044064679887385962123",
                                           "3317044064679887385962125")))

# phi: Euler product recomputation (exact)
r = raw("phi", 360)
check_caught("phi +1", "phi", (360,), mut(r, 0, lambda v: v + 1))

# isqrt / icbrt: bracketing + exact flag
r = raw("isqrt", 10 ** 100)
check_caught("isqrt +1", "isqrt", (10 ** 100,), mut(r, 0, lambda v: v + 1))
check_caught("isqrt exact flag flipped", "isqrt", (10 ** 100,),
             mut(r, 1, lambda v: "no"))
r = raw("isqrt", 10 ** 100 + 1)
check_caught("isqrt non-exact flag flipped", "isqrt", (10 ** 100 + 1,),
             mut(r, 1, lambda v: "yes"))
r = raw("icbrt", 27)
check_caught("icbrt +1", "icbrt", (27,), mut(r, 0, lambda v: v + 1))
check_caught("icbrt exact flag flipped", "icbrt", (27,),
             mut(r, 1, lambda v: "no"))

# fib: mod 97/89/101 via matrix exponentiation + Cassini (cache on)
r = raw("fib", 100)
check_caught("fib +1 [ad-hoc]", "fib", (100,), mut(r, 0, lambda v: v + 1))
check_caught("fib -1 [ad-hoc]", "fib", (100,), mut(r, 0, lambda v: v - 1))
check_caught("fib +871933 (mod-preserving, Cassini) [ad-hoc]", "fib",
             (100,), mut(r, 0, lambda v: v + 871933))
r = raw("fib", 1000)
check_caught("fib(1000) +1 [ad-hoc]", "fib", (1000,),
             mut(r, 0, lambda v: v + 1))
with flags(CFG_NO_CACHE=True):
    r = raw("fib", 100)
    check_caught("fib +871933 (--no-cache, no --verify)", "fib", (100,),
              mut(r, 0, lambda v: v + 871933),)
with flags(CFG_NO_CACHE=True, CFG_VERIFY_EXTRA=True):
    r = raw("fib", 100)
    check_caught("fib +871933 (--no-cache, --verify)", "fib", (100,),
                 mut(r, 0, lambda v: v + 871933))

# modinv: a*inv == 1 mod m (exact)
r = raw("modinv", 3, 11)
check_caught("modinv wrong value [ad-hoc]", "modinv", (3, 11),
             mut(r, 0, lambda v: v + 1))

# egcd: Ax + By == gcd AND gcd is minimal (exact)
r = raw("egcd", 1071, 462)
check_caught("egcd wrong x [ad-hoc]", "egcd", (1071, 462),
             mut(r, 1, lambda v: v + 1))
check_caught("egcd wrong y", "egcd", (1071, 462),
             mut(r, 2, lambda v: v + 1))
check_caught("egcd wrong gcd", "egcd", (1071, 462),
             mut(r, 0, lambda v: v + 1))

# [v1.2.6] Bezout alone does not prove minimality: g=12, x=1, y=0
# satisfies 12*1 + 18*0 = 12, but the true gcd of 12 and 18 is 6.
check_caught("egcd gcd 6->12 (multiple of true gcd)", "egcd", (12, 18),
             [("gcd", 12), ("x", 1), ("y", 0)])
check_caught("egcd gcd 6->18 (multiple of true gcd)", "egcd", (12, 18),
             [("gcd", 18), ("x", 0), ("y", 1)])

# digits: logarithmic estimate / exact recount
r = raw("digits", "2^1000000")
check_caught("digits 301030->301031", "digits", ("2^1000000",),
             mut(r, 0, lambda v: "301031"))
r = raw("digits", "7-2")
check_caught("digits recount path 1->2", "digits", ("7-2",),
             mut(r, 0, lambda v: "2"))

# digitsum: exact digit sum + digital root
r = raw("digitsum", 12345)
check_caught("digitsum +1", "digitsum", (12345,),
             mut(r, 0, lambda v: v + 1))
check_caught("digitsum 15->6 (mod-9-preserving)", "digitsum", (12345,),
             mut(r, 0, lambda v: 6))
check_caught("digitsum digital-root row tampered", "digitsum", (12345,),
             mut(r, 1, lambda v: v + 1))

# tobase / frombase: round-trip (exact)
r = raw("tobase", 255, 16)
check_caught("tobase FF->FE", "tobase", (255, 16),
             mut(r, 0, lambda v: "FE"))
r = raw("frombase", "ff", 16)
check_caught("frombase 255->254", "frombase", ("ff", 16),
             mut(r, 0, lambda v: v - 1))

# catalan: mod 97 via Lucas
r = raw("catalan", 10)
check_caught("catalan +1", "catalan", (10,), mut(r, 0, lambda v: v + 1))
check_caught("catalan +97", "catalan", (10,), mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("catalan +97 (--verify)", "catalan", (10,),
                 mut(r, 0, lambda v: v + 97))
# catalan(96): n+1 = 97, so the mod-97 check used to crash the normal
# computation ("base is not invertible"); the verifier now falls back
# to mod 89 (then 101, then an exact recomputation).
def _catalan96_ok():
    results = raw("catalan", 96)
    if results[0][1] != math.comb(192, 96) // 97:
        raise AssertionError("catalan(96) wrong value")
check_ok("catalan(96) computes (no modulus crash)", _catalan96_ok)
r = raw("catalan", 96)
check_caught("catalan(96) +1", "catalan", (96,),
             mut(r, 0, lambda v: v + 1))

# bernoulli: denominator via von Staudt-Clausen + numerator via the
# recursive identity sum C(n+1,j) B_j = 0
r = raw("bernoulli", 12)
check_caught("bernoulli denominator tampered", "bernoulli", (12,),
             mut(r, 0, lambda v: "-691/2731"))
check_caught("bernoulli numerator tampered", "bernoulli", (12,),
             mut(r, 0, lambda v: "2039/2730"))
r = raw("bernoulli", 3)
check_caught("bernoulli odd B_3 must be 0", "bernoulli", (3,),
             mut(r, 0, lambda v: 1))

# faulhaber: direct summation (n <= 1000); skipped above
r = raw("faulhaber", 10, 3)
check_caught("faulhaber +1", "faulhaber", (10, 3),
             mut(r, 0, lambda v: v + 1))
r = raw("faulhaber", 2000, 3)
check_skip("faulhaber n>1000 skipped", "faulhaber", (2000, 3),
           mut(r, 0, lambda v: v + 1))

# stirling2: mod 97 via the recurrence; skipped when n*k > 500000
r = raw("stirling2", 10, 3)
check_caught("stirling2 +1", "stirling2", (10, 3),
             mut(r, 0, lambda v: v + 1))
check_caught("stirling2 +97", "stirling2", (10, 3),
          mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("stirling2 +97 (--verify)", "stirling2", (10, 3),
                 mut(r, 0, lambda v: v + 97))
r = raw("stirling2", 1000, 600)
check_skip("stirling2 n*k>500000 skipped", "stirling2", (1000, 600),
           mut(r, 0, lambda v: v + 1))

# stirling1: mod 97 via the recurrence
r = raw("stirling1", 5, 2)
check_caught("stirling1 +1", "stirling1", (5, 2),
             mut(r, 0, lambda v: v + 1))
check_caught("stirling1 +97", "stirling1", (5, 2),
          mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("stirling1 +97 (--verify)", "stirling1", (5, 2),
                 mut(r, 0, lambda v: v + 97))

# partition: mod 97 via the pentagonal recurrence; skipped when n > 2000
r = raw("partition", 100)
check_caught("partition +1", "partition", (100,),
             mut(r, 0, lambda v: v + 1))
check_caught("partition +97", "partition", (100,),
          mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("partition +97 (--verify)", "partition", (100,),
                 mut(r, 0, lambda v: v + 97))
r = raw("partition", 3000)
check_skip("partition n>2000 skipped", "partition", (3000,),
           mut(r, 0, lambda v: v + 1))

# bell: mod 97 via the Bell triangle; skipped when n > 500
r = raw("bell", 10)
check_caught("bell +1", "bell", (10,), mut(r, 0, lambda v: v + 1))
check_caught("bell +97", "bell", (10,), mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("bell +97 (--verify)", "bell", (10,),
                 mut(r, 0, lambda v: v + 97))
r = raw("bell", 501)
check_skip("bell n>500 skipped", "bell", (501,),
           mut(r, 0, lambda v: v + 1))

# harmonic: exact direct summation for every n (cap 1000)
r = raw("harmonic", 5)
check_caught("harmonic direct sum tampered", "harmonic", (5,),
             mut(r, 0, lambda v: "137/61"))
r = raw("harmonic", 10)
check_caught("harmonic approximation tampered", "harmonic", (10,),
             mut(r, 0, lambda v: "7382/2520"))
r = raw("harmonic", 100)
_h100 = Fraction(r[0][1])
check_caught("harmonic(100) numerator +1", "harmonic", (100,),
             mut(r, 0, lambda v: Fraction(_h100.numerator + 1,
                                          _h100.denominator)))

# mobius: re-derived from the verified factorization (exact)
r = raw("mobius", 30)
check_caught("mobius -1->1", "mobius", (30,), mut(r, 0, lambda v: 1))
r = raw("mobius", 12)
check_caught("mobius 0->1", "mobius", (12,), mut(r, 0, lambda v: 1))

# primorial: product mod 97 via an independent sieve; skipped n > 100000
r = raw("primorial", 10)
check_caught("primorial +1", "primorial", (10,),
             mut(r, 0, lambda v: v + 1))
check_caught("primorial +97", "primorial", (10,), mut(r, 0, lambda v: v + 97),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("primorial +97 (--verify)", "primorial", (10,),
                 mut(r, 0, lambda v: v + 97))
r = raw("primorial", 100001)
check_skip("primorial n>100000 skipped", "primorial", (100001,),
           mut(r, 0, lambda v: v + 1))

# legendre / jacobi: independent-symbol cross-checks (exact)
r = raw("legendre", 2, 7)
check_caught("legendre 1->-1", "legendre", (2, 7),
             mut(r, 0, lambda v: -1))
r = raw("jacobi", 2, 15)
check_caught("jacobi 1->-1 (composite n)", "jacobi", (2, 15),
             mut(r, 0, lambda v: -1))
r = raw("jacobi", 2, 7)
check_caught("jacobi 1->-1 (prime n)", "jacobi", (2, 7),
             mut(r, 0, lambda v: -1))
r = raw("jacobi", 2, 3000000000003)
check_skip("jacobi n>=10^12 skipped", "jacobi", (2, 3000000000003),
           mut(r, 0, lambda v: v + 1))

# pell: x^2 - D*y^2 == 1 AND the minimal positive solution
r = raw("pell", 61)
check_caught("pell x+1", "pell", (61,), mut(r, 0, lambda v: v + 1))
check_caught("pell y+1", "pell", (61,), mut(r, 1, lambda v: v + 1))
_x1, _y1 = 1766319049, 226153980
_x2 = _x1 * _x1 + 61 * _y1 * _y1  # the next (squared) solution: still 1
_y2 = 2 * _x1 * _y1
check_caught("pell next (squared) solution", "pell", (61,),
             [("x", _x2), ("y", _y2)])
check_caught("pell negative solution", "pell", (61,),
             [("x", -_x1), ("y", -_y1)])

# tonelli: x^2 == n (mod p), smallest root / Euler criterion
# ("no solution" requires the residue to be exactly p-1, since 0
# also gives a non-1 residue but HAS a root)
r = raw("tonelli", 2, 7)
check_caught("tonelli 3->2 (wrong root)", "tonelli", (2, 7),
             mut(r, 0, lambda v: 2))
check_caught("tonelli 3->4 (not smallest)", "tonelli", (2, 7),
             mut(r, 0, lambda v: 4))
check_caught("tonelli root->no solution", "tonelli", (2, 7),
             mut(r, 0, lambda v: "no solution"))
r = raw("tonelli", 3, 7)
check_caught("tonelli no-solution->root", "tonelli", (3, 7),
             mut(r, 0, lambda v: 3))
r = raw("tonelli", 0, 7)
check_caught("tonelli(0,7) 0->no solution", "tonelli", (0, 7),
             mut(r, 0, lambda v: "no solution"))

# lucas: direct binomial (n < 10000) / factorial method (n >= 10000)
r = raw("lucas", 1000, 500, 7)
check_caught("lucas +1 (direct)", "lucas", (1000, 500, 7),
             mut(r, 0, lambda v: v + 1))
r = raw("lucas", 20000, 5000, 7)
check_caught("lucas +1 (factorial method)", "lucas", (20000, 5000, 7),
             mut(r, 0, lambda v: v + 1))
r = raw("lucas", 20000, 10000, 7)
check_caught("lucas +1 (k==n-k, factorial method)", "lucas",
             (20000, 10000, 7), mut(r, 0, lambda v: v + 1))

# carmichael: exact recomputation from the factorization (proves
# minimality); a multiple of the true lambda no longer passes
r = raw("carmichael", 561)
check_caught("carmichael +1", "carmichael", (561,),
             mut(r, 0, lambda v: v + 1))
check_caught("carmichael ->0", "carmichael", (561,),
             mut(r, 0, lambda v: 0))
check_caught("carmichael ->160 (multiple of lambda)", "carmichael", (561,),
             mut(r, 0, lambda v: 160))

# expr: mod 97/89 re-evaluation (+, -, *, **, //, %, calls); exact
# re-evaluation fallback when the modular check cannot apply
r = raw("expr", "2^10+3")
check_caught("expr +1", "expr", ("2^10+3",), mut(r, 0, lambda v: v + 1))
check_caught("expr +8633 (97*89)", "expr", ("2^10+3",),
          mut(r, 0, lambda v: v + 8633),)
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("expr +8633 (--verify)", "expr", ("2^10+3",),
                 mut(r, 0, lambda v: v + 8633))
r = raw("expr", "100//3")
check_caught("expr 100//3 +1", "expr", ("100//3",),
             mut(r, 0, lambda v: v + 1))
r = raw("expr", "fib(10)+1")
check_caught("expr fib(10)+1 +1", "expr", ("fib(10)+1",),
             mut(r, 0, lambda v: v + 1))
r = raw("expr", "(2^(10^7))//3")
check_caught("expr (2^(10^7))//3 +1 (exact fallback)", "expr",
             ("(2^(10^7))//3",), mut(r, 0, lambda v: v + 1))
# [v1.2.7] The fallback re-uses the same evaluator and compares only
# residues in default mode, so a mod-product tamper passes there: a
# known gap by design, caught only by the --verify full-value check.
check_gap("expr (2^(10^7))//3 +871933 (fallback, always-on gap)",
          "expr", ("(2^(10^7))//3",), mut(r, 0, lambda v: v + 871933),
          "same-evaluator fallback compares residues only in default "
          "mode; +871933 preserves all three residues")
with flags(CFG_VERIFY_EXTRA=True):
    check_caught("expr (2^(10^7))//3 +871933 (--verify)", "expr",
                 ("(2^(10^7))//3",), mut(r, 0, lambda v: v + 871933))

# frac / rationals: value x den == num, reduced; digits row too
r = raw("frac", 12, 18)
check_caught("frac 2/3->3/4", "frac", (12, 18),
             mut(r, 0, lambda v: Fraction(3, 4)))
check_caught("frac digits row tampered", "frac", (12, 18),
             mut(r, 1, lambda v: v + 1))
for _cmd, _a1, _a2, _bad in (
        ("radd", "3/4", "1/2", Fraction(3, 2)),
        ("rsub", "3/4", "1/2", Fraction(1, 2)),
        ("rmul", "3/4", "1/2", Fraction(1, 2)),
        ("rdiv", "3/4", "1/2", Fraction(1, 1))):
    r = raw(_cmd, _a1, _a2)
    check_caught(f"{_cmd} wrong value", _cmd, (_a1, _a2),
                 mut(r, 0, lambda v: _bad))
    check_caught(f"{_cmd} digits row tampered", _cmd, (_a1, _a2),
                 mut(r, 1, lambda v: v + 1))

# decimals: tolerance 10^-(prec-2); digits row must equal precision
for _cmd, _arg, _last in (("dsqrt", "2", "1e-49"), ("pi", None, "1e-49"),
                          ("e", None, "1e-49"), ("dexp", "1", "1e-49"),
                          ("dln", "2", "1e-50")):
    _args = () if _arg is None else (_arg,)
    r = raw(_cmd, *_args)
    check_caught(f"{_cmd} +1e-9", _cmd, _args,
                 mut(r, 0, lambda v: _dec_add(v, "1e-9")))
    check_caught(f"{_cmd} last-digit tamper", _cmd, _args,
              mut(r, 0, lambda v: _dec_add(v, _last)),)
    check_caught(f"{_cmd} digits row tampered", _cmd, _args,
                 mut(r, 1, lambda v: v + 1))

# corrupt cache: a cache entry missing "results", with a wrong JSON
# type, or with an unparseable value must be discarded and the result
# recomputed — never a KeyError / ValueError from the computation.
def _cache_corrupt_case(name, cmd, args, entry, expect):
    def fn():
        key = m._cache_key("result", cmd, args, m.CFG_PREC)
        with open(os.path.join(TMPDIR, key + ".json"), "w") as f:
            json.dump(entry, f)
        results = list(getattr(m, f"cmd_{cmd}")(*args))
        if results and results[-1][0] == "verified":
            results = results[:-1]
        if results[0][1] != expect:
            raise AssertionError(
                f"wrong value after corrupt cache: {results[0][1]!r}")
    check_ok(name, fn)


# [v1.2.5] Wrong argument counts in the expr path must raise a clean
# ValueError, not an uncaught TypeError (found by NOOB). Too many args
# and too few args alike.
for _expr in ["legendre(13, 0, 7)", "mobius(3, 11)", "phi(5, 1, 1000)",
              "fact(3, 7, 10)", "stirling2(11)", "isqrt(97, 0)",
              "lucas(3)", "primorial(10, 7)"]:
    check_raises_valueerror(f"arity expr {_expr}",
                            lambda e=_expr: m.cmd_expr(e))


# [v1.2.5] Parser fixes (found by NOOB): whitespace inside
# function-call parentheses, and single-quoted strings for frombase.
def _gcd_space_ok():
    if m.smart("gcd(12, 18)")[0][1] != 6:
        raise AssertionError("gcd(12, 18) must be 6")
check_ok("gcd with space after comma", _gcd_space_ok)


def _frombase_squote_ok():
    if m.smart("frombase('ff',16)")[0][1] != 255:
        raise AssertionError("frombase('ff',16) must be 255")
check_ok("frombase with single quotes", _frombase_squote_ok)


_ver = m.__version__
_cache_corrupt_case("cache missing 'results' recomputes", "pow", (2, 100),
                    {"version": _ver}, 2 ** 100)
_cache_corrupt_case("cache results wrong JSON type recomputes", "fact",
                    (100,), {"version": _ver, "results": "not-a-list"},
                    math.factorial(100))
_cache_corrupt_case("cache results invalid value recomputes", "comb",
                    (100, 50),
                    {"version": _ver,
                     "results": [["C(100, 50)", "int", "not-a-number"]]},
                    math.comb(100, 50))

# [v1.2.6] A well-formed but incomplete cache entry (right types,
# wrong row count / wrong labels) used to crash verify_command
# (IndexError / ValueError) instead of recomputing.
_cache_corrupt_case("cache factor 1-row recomputes", "factor", (360,),
                    {"version": _ver,
                     "results": [["factorization", "str",
                                  "2^3 * 3^2 * 5"]]},
                    "2^3 * 3^2 * 5")
_cache_corrupt_case("cache bits 2-row recomputes", "bits", (128,),
                    {"version": _ver,
                     "results": [
                         ["2^N", "int",
                          "340282366920938463463374607431768211456"],
                         ["unsigned max (2^128 - 1)", "int",
                          "340282366920938463463374607431768211455"]]},
                    2 ** 128)
_cache_corrupt_case("cache label-tampered recomputes", "gcd", (12, 18),
                    {"version": _ver,
                     "results": [["not-gcd", "int", "6"]]},
                    6)
_cache_corrupt_case("cache extra-row recomputes", "gcd", (12, 18),
                    {"version": _ver,
                     "results": [["gcd(12, 18)", "int", "6"],
                                 ["extra", "int", "0"]]},
                    6)

# [v1.2.7] Non-finite Decimal cache values (NaN / Infinity) parse as
# Decimals, so the old shape check accepted them; the cached value
# then crashed the computation with decimal.InvalidOperation instead
# of being discarded and recomputed.
_SQRT2_50 = Decimal("1.4142135623730950488016887242096980785696718753769")
_cache_corrupt_case("cache dsqrt NaN recomputes", "dsqrt", (2,),
                    {"version": _ver,
                     "results": [["value", "dec", "NaN"],
                                 ["digits", "int", "50"]]},
                    _SQRT2_50)
_cache_corrupt_case("cache pi Infinity recomputes", "pi", (),
                    {"version": _ver,
                     "results": [["value", "dec", "Infinity"],
                                 ["digits", "int", "50"]]},
                    Decimal("3.1415926535897932384626433832795028841971693993751"))
_cache_corrupt_case("cache e -Infinity recomputes", "e", (),
                    {"version": _ver,
                     "results": [["value", "dec", "-Infinity"],
                                 ["digits", "int", "50"]]},
                    Decimal("2.7182818284590452353602874713526624977572470937000"))
# A finite but overflowing Decimal passes the shape check, then the
# verification itself raises a decimal arithmetic error: that must
# also discard and recompute, not crash.
_cache_corrupt_case("cache dsqrt overflow-value recomputes", "dsqrt", (2,),
                    {"version": _ver,
                     "results": [["value", "dec", "1E+999999999"],
                                 ["digits", "int", "50"]]},
                    _SQRT2_50)

print(f"\n==== {PASS} passed, {FAIL} failed ====")
print(f"BREAKDOWN: {CAUGHT} tamper catches, {len(GAPS)} known gaps, "
      f"{SKIPPED} design skips, {len(REGRESSION)} regression checks")
if GAPS:
    print(f"KNOWN GAPS ({len(GAPS)}):")
    for g in GAPS:
        print(f" - {g}")
if FAILURES:
    print("FAILURES:")
    for f in FAILURES:
        print(f" - {f}")
# Pin the expected total: a test deleted by accident must fail loudly
# instead of silently passing with fewer checks.
EXPECTED_TOTAL = 188
if PASS + FAIL != EXPECTED_TOTAL:
    print(f"FAIL: expected {EXPECTED_TOTAL} checks, "
          f"ran {PASS + FAIL}")
    sys.exit(1)
sys.exit(1 if FAIL else 0)
