#!/usr/bin/env python3
"""bigcalc.py -- exact arbitrary-precision integer calculations.

Stdlib only. No network. The disk cache (--no-cache to disable),
--receipt and --out write files; everything else is in-memory.
Expressions are parsed with ast (no eval). Results print as value /
digits / scientific notation. Values over 200 digits are shown
truncated unless --full is given; --out FILE saves the full decimal
value to a file.

Simple form (no subcommand needed):
    bigcalc.py 128          -> 128-bit integer ranges
    bigcalc.py 2^64-1       -> expression (^ works as power, like **)
    bigcalc.py 100!         -> factorial
    bigcalc.py C(100,50)    -> binomial
    bigcalc.py P(100,5)     -> permutation
    bigcalc.py gcd(12,18)   -> greatest common divisor
    bigcalc.py modpow(2,1000000,1000000007) -> power modulo
    bigcalc.py isprime(104729) -> Miller-Rabin primality test
    bigcalc.py trail0(100)  -> trailing zeros of 100!
    bigcalc.py bitlen(2^64-1) -> bit length / bytes / which widths it fits
    bigcalc.py factor(360)  -> prime factorization + divisors + phi
    bigcalc.py phi(360)     -> Euler's totient
    bigcalc.py isqrt(10^100) / icbrt(27) -> exact integer roots
    bigcalc.py fib(100)     -> Fibonacci number (fast doubling)
    bigcalc.py modinv(3,11) -> modular inverse
    bigcalc.py egcd(1071,462) -> extended GCD
    bigcalc.py digits(2^1000000) -> digit count without printing the value
    bigcalc.py digitsum(12345) -> digit sum + digital root
    bigcalc.py tobase(255,16) / frombase("ff",16) -> base conversion
    bigcalc.py catalan(10)  -> Catalan number
    bigcalc.py bernoulli(12) -> Bernoulli number B_12 (exact fraction)
    bigcalc.py faulhaber(10,3) -> sum k^3 for k=1..10
    bigcalc.py stirling2(10,3) / stirling1(5,2) -> Stirling numbers
    bigcalc.py partition(100) -> partition number p(100)
    bigcalc.py bell(10) / harmonic(10) / mobius(30) / primorial(10)
    bigcalc.py legendre(2,7) / jacobi(2,15) -> Legendre/Jacobi symbols
    bigcalc.py pell(61) -> minimal solution of x^2 - 61 y^2 = 1
    bigcalc.py tonelli(2,7) -> smallest x with x^2 = 2 mod 7
    bigcalc.py lucas(1000,500,7) -> C(1000,500) mod 7
    bigcalc.py carmichael(561) -> Carmichael function
Explicit form: same names as subcommands, e.g.
    bigcalc.py bits 128 / pow 2 64 / fact 100 / comb 100 50 / perm 100 5
    bigcalc.py gcd 12 18 / lcm 12 18 / modpow 2 1000000 1000000007
    bigcalc.py isprime 104729 / trail0 100 / bitlen "2^64-1"
    bigcalc.py factor 360 / phi 360 / isqrt 100 / icbrt 27 / fib 100
    bigcalc.py modinv 3 11 / egcd 1071 462 / digits "2^1000000"
    bigcalc.py digitsum 12345 / tobase 255 16 / frombase ff 16 / catalan 10
    bigcalc.py bernoulli 12 / faulhaber 10 3 / stirling2 10 3 / stirling1 5 2
    bigcalc.py partition 100 / bell 10 / harmonic 10 / mobius 30 / primorial 10
    bigcalc.py legendre 2 7 / jacobi 2 15 / pell 61 / tonelli 2 7
    bigcalc.py lucas 1000 500 7 / carmichael 561
    bigcalc.py expr "2**64-1"
    bigcalc.py frac 12 18 / radd 3/4 1/2 / rsub 3/4 1/2 / rmul 3/4 1/2
    bigcalc.py rdiv 3/4 1/2
    bigcalc.py dsqrt 2 / pi / e / dexp 1 / dln 2   (Decimal, --prec N, default 50)
    bigcalc.py version
Flags: --full --out FILE --verify --stats --timeout SECONDS
    --max-digits N --prec N --jobs N --serial --no-cache --clear-cache
    --receipt FILE --check-receipt FILE --version
Env: BIGCALC_TIMEOUT BIGCALC_MAX_DIGITS BIGCALC_PREC BIGCALC_JOBS
    BIGCALC_CACHE_DIR
Every result carries a `verified:` line naming the independent check
(or why it was skipped). Results are cached on disk keyed by
command + arguments + script version (--no-cache disables it).
"""

import ast
import functools
import hashlib
import json
import math
import multiprocessing as mp
import os
import random
import re
try:
    import resource  # Unix only; absent on Windows
except ImportError:
    resource = None
import signal
import sys
import time
from decimal import (Context, Decimal, DecimalException, InvalidOperation,
                     localcontext)
from fractions import Fraction

__version__ = "1.2.7"

# --- configuration (flags override env vars override these defaults) ---
DEFAULT_TIMEOUT = 300.0      # seconds of wall clock per run
DEFAULT_MAX_DIGITS = 10_000_000  # max digits of any computed integer result
DEFAULT_PREC = 50            # significant digits for Decimal results
MAX_PREC = 1000              # max --prec
DEFAULT_JOBS = None          # None -> os.cpu_count()

# Runtime configuration, set by main() from flags/env. Commands read these.
CFG_TIMEOUT = DEFAULT_TIMEOUT
CFG_MAX_DIGITS = DEFAULT_MAX_DIGITS
CFG_PREC = DEFAULT_PREC
CFG_JOBS = 1                 # effective worker count (1 = serial)
CFG_SERIAL = False           # --serial forces serial even if jobs > 1
CFG_VERIFY_EXTRA = False     # --verify: expensive full re-computation checks
CFG_STATS = False            # --stats: print elapsed time + peak memory
CFG_NO_CACHE = False         # --no-cache: disable the disk cache
CFG_CACHE_DIR = None         # resolved by _cache_dir()

# Adaptive parallelism thresholds (documented in SKILL.md). Below a
# threshold the serial path is used: pool startup + pickling big ints
# costs more than the computation itself.
PAR_FACT_N = 200_000         # factorial: parallel product tree at n >= this
PAR_PRIMORIAL_N = 200_000    # primorial: parallel product at n >= this
PAR_ISPRIME_BITS = 2048      # isprime: bases in parallel at bit_length >= this
PAR_FACTOR_N = 10 ** 18      # factor: parallel rho seeds at n >= this

FULL_LIMIT = 200
HEAD = 40
TAIL = 20
MAX_POW_EXP = 10_000_000
MAX_FACT = 1_000_000
MAX_FIB = 1_000_000
MAX_CATALAN = 1_000_000
MAX_FACTOR = 10 ** 30
MAX_BERNOULLI = 100
MAX_FAULHABER_P = 100
MAX_FAULHABER_N = 1_000_000
MAX_STIRLING2_N = 1000
MAX_STIRLING1_N = 300
MAX_PARTITION_N = 10000
MAX_BELL_N = 1000
MAX_HARMONIC_N = 1000
MAX_PRIMORIAL_N = 1_000_000
MAX_LUCAS_P = 1_000_000
MAX_PELL_D = 1_000_000
MAX_EXPR_LEN = 10_000   # max characters of one expression
MAX_EXPR_DEPTH = 100    # max AST nesting depth of one expression
MAX_RHO_ITERS = 2_000_000  # max Pollard's rho iterations per factor search
SUBCOMMANDS = ("bits", "pow", "fact", "comb", "perm", "expr",
               "gcd", "lcm", "modpow", "isprime", "trail0", "bitlen",
               "factor", "phi", "isqrt", "icbrt", "fib", "modinv",
               "egcd", "digits", "digitsum", "tobase", "frombase",
               "catalan", "bernoulli", "faulhaber", "stirling2",
               "stirling1", "partition", "bell", "harmonic", "mobius",
               "primorial", "legendre", "jacobi", "pell", "tonelli",
               "lucas", "carmichael", "frac", "radd", "rsub", "rmul",
               "rdiv", "dsqrt", "pi", "e", "dexp", "dln", "version")

USAGE = (
    "usage: bigcalc.py [--full] [--out FILE] <input>\n"
    "  128        128-bit integer ranges\n"
    "  2^64-1     expression (^ is power)\n"
    "  100!       factorial\n"
    "  C(100,50)  binomial / P(100,5) permutation\n"
    "  gcd(12,18) / lcm(12,18) / modpow(2,1000000,1000000007)\n"
    "  isprime(104729) / trail0(100) / bitlen(2^64-1)\n"
    "  factor(360) / phi(360) / isqrt(10^100) / icbrt(27) / fib(100)\n"
    "  modinv(3,11) / egcd(1071,462) / digits(2^1000000)\n"
    "  digitsum(12345) / tobase(255,16) / frombase(\"ff\",16) / catalan(10)\n"
    "  bernoulli(12) / faulhaber(10,3) / stirling2(10,3) / stirling1(5,2)\n"
    "  partition(100) / bell(10) / harmonic(10) / mobius(30)\n"
    "  primorial(10) / legendre(2,7) / jacobi(2,15) / pell(61)\n"
    "  tonelli(2,7) / lucas(1000,500,7) / carmichael(561)\n"
    "  bits 128 / pow 2 64 / fact 100 / comb 100 50 / perm 100 5 / expr \"2**64-1\""
)

# Python 3.11+ caps int<->str conversion at 4300 digits by default.
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

# Fixed seed so Pollard's rho is reproducible.
random.seed(0)

# --- timeout, output-size limits, stats -------------------------------
# A wall-clock timeout is enforced with SIGALRM where available
# (Unix main thread). It covers the whole run, including parallel
# workers and --verify re-computation. The handler raises in the
# main thread; any pool in use is terminated by the caller's finally.


class _TimeoutError(ValueError):
    pass


def _alarm_handler(signum, frame):
    raise _TimeoutError(
        f"time limit exceeded ({CFG_TIMEOUT:g}s); "
        "raise it with --timeout SECONDS or BIGCALC_TIMEOUT")


def _install_timeout():
    """Arm the wall-clock timeout. Returns True if a timer is armed."""
    if CFG_TIMEOUT is None or CFG_TIMEOUT <= 0:
        return False
    try:
        signal.signal(signal.SIGALRM, _alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, CFG_TIMEOUT)
        return True
    except (ValueError, OSError, AttributeError):
        return False  # no SIGALRM here (e.g. non-Unix): run without a timer


def _cancel_timeout():
    try:
        signal.setitimer(signal.ITIMER_REAL, 0)
    except (ValueError, OSError, AttributeError):
        pass


def _env_int(name, default):
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


def _env_float(name, default):
    try:
        return float(os.environ[name])
    except (KeyError, ValueError):
        return default


# Env vars override the defaults (flags override env vars, in main()).
# Invalid env values fall back to the defaults.
_CFG_TIMEOUT_ENV = _env_float("BIGCALC_TIMEOUT", DEFAULT_TIMEOUT)
CFG_TIMEOUT = _CFG_TIMEOUT_ENV if _CFG_TIMEOUT_ENV > 0 else DEFAULT_TIMEOUT
_CFG_MAX_DIGITS_ENV = _env_int("BIGCALC_MAX_DIGITS", DEFAULT_MAX_DIGITS)
CFG_MAX_DIGITS = (_CFG_MAX_DIGITS_ENV if _CFG_MAX_DIGITS_ENV >= 1
                  else DEFAULT_MAX_DIGITS)
_CFG_PREC_ENV = _env_int("BIGCALC_PREC", DEFAULT_PREC)
CFG_PREC = _CFG_PREC_ENV if 1 <= _CFG_PREC_ENV <= MAX_PREC else DEFAULT_PREC
_CFG_JOBS_ENV = _env_int("BIGCALC_JOBS", DEFAULT_JOBS)
CFG_JOBS = _CFG_JOBS_ENV if _CFG_JOBS_ENV is None or _CFG_JOBS_ENV >= 1 \
    else DEFAULT_JOBS


def _est_digits_from_bits(n: int) -> int:
    """Upper estimate of the digit count of |n| from its bit length.

    True digits are this estimate or one less, so the estimate is a
    safe over-approximation for limit checks.
    """
    if n == 0:
        return 1
    return int(abs(n).bit_length() * 0.30103) + 1


def _check_output_digits(est_digits: int, what: str):
    """Fail before computing when an estimated digit count is over the cap."""
    if est_digits > CFG_MAX_DIGITS:
        raise ValueError(
            f"{what}: estimated {est_digits} digits exceeds the output "
            f"limit of {CFG_MAX_DIGITS} digits "
            "(raise it with --max-digits N or BIGCALC_MAX_DIGITS)")


def _check_int_size(n: int, what: str):
    """Fail after computing (before printing) when a result is over the cap.

    Uses the bit-length estimate, so no giant str() conversion happens
    for the check itself. Only the borderline band (estimate within 1
    of the cap) pays for an exact digit count.
    """
    est = _est_digits_from_bits(n)
    if est - 1 > CFG_MAX_DIGITS:
        raise ValueError(
            f"{what}: result has over {CFG_MAX_DIGITS} digits "
            "(raise the limit with --max-digits N or BIGCALC_MAX_DIGITS)")
    if est > CFG_MAX_DIGITS:
        exact = 1 if n == 0 else len(str(abs(n)))
        if exact > CFG_MAX_DIGITS:
            raise ValueError(
                f"{what}: result has {exact} digits, over the limit of "
                f"{CFG_MAX_DIGITS} digits "
                "(raise it with --max-digits N or BIGCALC_MAX_DIGITS)")


def _digits_lgamma(n: int) -> int:
    """Digit count of n! via lgamma (no factorial computed)."""
    return int(math.lgamma(n + 1) / math.log(10)) + 1


def _peak_rss_kib():
    """Peak resident memory (KiB) of this process and of waited-for
    children (workers), where the platform reports it."""
    if resource is None:
        return None, None  # no resource module (e.g. Windows)
    try:
        own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (ValueError, OSError):
        own = None
    try:
        children = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    except (ValueError, OSError):
        children = None
    if own is None and children is None:
        return None, None  # getrusage unavailable: unmeasured, not zero
    if sys.platform == "darwin":
        # macOS reports ru_maxrss in bytes; Linux reports KiB.
        if own is not None:
            own //= 1024
        if children is not None:
            children //= 1024
    return own or 0, children or 0


def _decimal_ctx(prec: int):
    """A Decimal context with prec significant digits plus 10 guard
    digits, so intermediate rounding never touches the reported digits."""
    return localcontext(Context(prec=prec + 10))


# --- rational numbers and high-precision decimals (item 4) -----------
# Fractions are exact (fractions.Fraction). Decimals use decimal.Decimal
# with configurable precision (default 50 digits, --prec N). pi is
# computed by the Chudnovsky series and cross-checked against Machin's
# formula; e is computed by the 1/k! series and cross-checked against
# Decimal.exp(1).


def _dec_round(d: Decimal, prec: int) -> Decimal:
    """Round a Decimal to exactly prec significant digits."""
    with localcontext() as ctx:
        ctx.prec = prec
        return +d


def _parse_fraction(text: str) -> Fraction:
    """Parse "3/4", "5", "-2/3", "1.5" into an exact Fraction."""
    try:
        return Fraction(str(text).strip())
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"not a fraction: {text!r}")


def _frac_digits(f: Fraction) -> int:
    """Digit count of a fraction: numerator digits + denominator digits."""
    n = len(str(abs(f.numerator)))
    return n if f.denominator == 1 else n + len(str(f.denominator))


def _decimal_from_text(text: str) -> Decimal:
    """Parse a decimal number; 'pi' and 'e' are accepted as constants."""
    t = str(text).strip().lower()
    if t == "pi":
        return _pi_chudnovsky(CFG_PREC)
    if t == "e":
        return _e_series(CFG_PREC)
    try:
        return Decimal(str(text).strip())
    except InvalidOperation:
        raise ValueError(f"not a decimal number: {text!r}")


def _arctan_decimal(x: Decimal, prec: int) -> Decimal:
    """arctan(x) by the Taylor series, to prec+5 digits. |x| < 1."""
    with _decimal_ctx(prec):
        x2 = x * x
        term = x
        total = x
        k = 1
        sign = -1
        tol = Decimal(10) ** (-(prec + 5))
        while True:
            term = term * x2
            add = term / (2 * k + 1)
            total = total - add if sign < 0 else total + add
            if abs(add) < tol:
                break
            sign = -sign
            k += 1
        return +total


def _pi_machin(prec: int) -> Decimal:
    """pi via Machin's formula (independent of the Chudnovsky path)."""
    with _decimal_ctx(prec):
        one = Decimal(1)
        pi = (16 * _arctan_decimal(one / 5, prec)
              - 4 * _arctan_decimal(one / 239, prec))
        return _dec_round(pi, prec)


def _pi_chudnovsky(prec: int) -> Decimal:
    """pi via the Chudnovsky series (the fast path for cmd_pi)."""
    with _decimal_ctx(prec):
        C = 426880 * Decimal(10005).sqrt()
        total = Decimal(0)
        nterms = prec // 14 + 2  # each term adds ~14.18 digits
        for k in range(nterms):
            num = math.factorial(6 * k) * (13591409 + 545140134 * k)
            den = (math.factorial(3 * k) * math.factorial(k) ** 3
                   * 640320 ** (3 * k))
            term = Decimal(num) / Decimal(den)
            total = total - term if k % 2 == 1 else total + term
        return _dec_round(C / total, prec)


def _e_series(prec: int) -> Decimal:
    """e via the series sum 1/k! (independent of Decimal.exp)."""
    with _decimal_ctx(prec):
        total = Decimal(0)
        term = Decimal(1)  # 1/0!
        k = 0
        tol = Decimal(10) ** (-(prec + 5))
        while term > tol:
            total += term
            k += 1
            term = term / k
        return _dec_round(total, prec)


def cmd_frac(num: int, den: int):
    if den == 0:
        raise ValueError("frac: denominator must not be 0")
    f = Fraction(num, den)
    return [("value", f), ("digits", _frac_digits(f))]


def cmd_radd(f1: str, f2: str):
    f = _parse_fraction(f1) + _parse_fraction(f2)
    return [("value", f), ("digits", _frac_digits(f))]


def cmd_rsub(f1: str, f2: str):
    f = _parse_fraction(f1) - _parse_fraction(f2)
    return [("value", f), ("digits", _frac_digits(f))]


def cmd_rmul(f1: str, f2: str):
    f = _parse_fraction(f1) * _parse_fraction(f2)
    return [("value", f), ("digits", _frac_digits(f))]


def cmd_rdiv(f1: str, f2: str):
    d = _parse_fraction(f2)
    if d == 0:
        raise ValueError("rdiv: division by zero")
    f = _parse_fraction(f1) / d
    return [("value", f), ("digits", _frac_digits(f))]


def cmd_dsqrt(n: str):
    x = _decimal_from_text(n)
    if x < 0:
        raise ValueError("dsqrt: square root of a negative number")
    with _decimal_ctx(CFG_PREC):
        v = _dec_round(x.sqrt(), CFG_PREC)
    return [("value", v), ("digits", CFG_PREC)]


def cmd_pi():
    return [("value", _pi_chudnovsky(CFG_PREC)), ("digits", CFG_PREC)]


def cmd_e():
    return [("value", _e_series(CFG_PREC)), ("digits", CFG_PREC)]


def cmd_dexp(x: str):
    d = _decimal_from_text(x)
    if d > 0:
        est = int(float(d) / math.log(10)) + CFG_PREC + 2
        _check_output_digits(est, "dexp")
    with _decimal_ctx(CFG_PREC):
        v = _dec_round(d.exp(), CFG_PREC)
    return [("value", v), ("digits", CFG_PREC)]


def cmd_dln(x: str):
    d = _decimal_from_text(x)
    if d <= 0:
        raise ValueError("dln: logarithm of a non-positive number")
    with _decimal_ctx(CFG_PREC):
        v = _dec_round(d.ln(), CFG_PREC)
    return [("value", v), ("digits", CFG_PREC)]


# --- disk cache (incremental computation) -----------------------------
# Results are cached under ~/.cache/bigcalc (or BIGCALC_CACHE_DIR),
# one JSON file per key. The key includes the script version, so
# entries written by an older script never match. Only results that
# passed verification are stored.


def _cache_dir():
    if CFG_CACHE_DIR:
        return CFG_CACHE_DIR
    env = os.environ.get("BIGCALC_CACHE_DIR")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".cache", "bigcalc")


def _cache_key(kind, *parts):
    raw = json.dumps([__version__, kind, [str(p) for p in parts]],
                     separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cache_get(key):
    if CFG_NO_CACHE:
        return None
    try:
        with open(os.path.join(_cache_dir(), key + ".json")) as f:
            entry = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(entry, dict):
        return None  # not an object (list, string, number): corrupt, ignore
    if entry.get("version") != __version__:
        return None  # written by another script version: never use it
    return entry


def _cache_put(key, entry):
    if CFG_NO_CACHE:
        return
    try:
        os.makedirs(_cache_dir(), exist_ok=True)
        tmp = os.path.join(_cache_dir(), key + ".tmp")
        with open(tmp, "w") as f:
            json.dump(entry, f)
        os.replace(tmp, os.path.join(_cache_dir(), key + ".json"))
    except OSError:
        pass  # a cache that cannot be written is ignored, never fatal


def _cache_clear():
    import shutil
    d = _cache_dir()
    if os.path.isdir(d):
        shutil.rmtree(d)
        return True
    return False


def _results_to_json(results):
    """(label, value) list -> JSON-safe list. Ints are stored as
    decimal strings with a type tag so huge values round-trip exactly."""
    out = []
    for label, v in results:
        if isinstance(v, int):
            out.append([label, "int", str(v)])
        elif isinstance(v, Decimal):
            out.append([label, "dec", str(v)])
        else:
            out.append([label, "str", str(v)])
    return out


def _results_from_json(stored):
    out = []
    for label, kind, s in stored:
        if kind == "int":
            out.append((label, int(s)))
        elif kind == "dec":
            out.append((label, Decimal(s)))
        else:
            out.append((label, s))
    return out


def _results_entry_valid(entry):
    """True when a cached result entry is well-formed: a dict with a
    non-empty results list of [label, kind, value-string] triples
    whose values parse for their kind. Anything else is a corrupt
    cache entry to discard (recompute), never a computation failure."""
    if not isinstance(entry, dict):
        return False
    results = entry.get("results")
    if not isinstance(results, list) or not results:
        return False
    for item in results:
        if not isinstance(item, list) or len(item) != 3:
            return False
        label, kind, s = item
        if not isinstance(label, str) or not isinstance(s, str):
            return False
        if kind == "int":
            try:
                int(s)
            except ValueError:
                return False
        elif kind == "dec":
            try:
                d = Decimal(s)
            except Exception:
                return False
            # NaN / Infinity / -Infinity parse as Decimals but are
            # never valid results: a cached NaN used to crash the
            # computation with decimal.InvalidOperation instead of
            # being discarded and recomputed.
            if not d.is_finite():
                return False
        elif kind != "str":
            return False
    return True


def _expected_cache_labels(name, args):
    """Expected core-result row labels for a cached command, or None
    when the command is unknown. Labels are computed from the
    arguments exactly as the cmd_* functions build them, so a cache
    entry whose rows were truncated, extended, or relabelled does not
    match even when every value still parses."""
    if name == "bits":
        n = args[0]
        return ["2^N", f"unsigned max (2^{n} - 1)",
                f"signed max (2^{n - 1} - 1)",
                f"signed min (-2^{n - 1})"]
    if name == "pow":
        return [f"{args[0]}^{args[1]}"]
    if name == "fact":
        return [f"{args[0]}!"]
    if name == "comb":
        return [f"C({args[0]}, {args[1]})"]
    if name == "perm":
        return [f"P({args[0]}, {args[1]})"]
    if name == "gcd":
        return [f"gcd({args[0]}, {args[1]})"]
    if name == "lcm":
        return [f"lcm({args[0]}, {args[1]})"]
    if name == "modpow":
        return [f"{args[0]}^{args[1]} mod {args[2]}"]
    if name == "isprime":
        return ["result", "method"]
    if name == "trail0":
        return [f"trailing zeros of {args[0]}!"]
    if name == "bitlen":
        return ["bit length", "bytes", "fits in"]
    if name == "factor":
        return ["factorization", "divisors", "divisor sum", "phi"]
    if name == "phi":
        return [f"phi({args[0]})"]
    if name == "isqrt":
        return ["sqrt", "exact"]
    if name == "icbrt":
        return ["cbrt", "exact"]
    if name == "fib":
        return [f"fib({args[0]})"]
    if name == "modinv":
        return [f"{args[0]}^-1 mod {args[1]}"]
    if name == "egcd":
        return ["gcd", "x", "y"]
    if name == "digits":
        return ["digits"]
    if name == "digitsum":
        return ["digit sum", "digital root"]
    if name == "tobase":
        return [f"{args[0]} in base {args[1]}"]
    if name == "frombase":
        return [f"{args[0]} (base {args[1]})"]
    if name == "catalan":
        return [f"Catalan({args[0]})"]
    if name == "bernoulli":
        return [f"B_{args[0]}"]
    if name == "faulhaber":
        return [f"sum k^{args[1]} k=1..{args[0]}"]
    if name == "stirling2":
        return [f"S({args[0]}, {args[1]})"]
    if name == "stirling1":
        return [f"s({args[0]}, {args[1]})"]
    if name == "partition":
        return [f"p({args[0]})"]
    if name == "bell":
        return [f"Bell({args[0]})"]
    if name == "harmonic":
        return [f"H_{args[0]}"]
    if name == "mobius":
        return [f"mu({args[0]})"]
    if name == "primorial":
        return [f"{args[0]}#"]
    if name == "legendre":
        return [f"({args[0]}/{args[1]})"]
    if name == "jacobi":
        return [f"({args[0]}/{args[1]})"]
    if name == "pell":
        return ["x", "y"]
    if name == "tonelli":
        return [f"x^2 = {args[0]} (mod {args[1]})"]
    if name == "lucas":
        return [f"C({args[0]}, {args[1]}) mod {args[2]}"]
    if name == "carmichael":
        return [f"lambda({args[0]})"]
    if name == "expr":
        return [args[0]]
    if name in ("frac", "radd", "rsub", "rmul", "rdiv",
                "dsqrt", "pi", "e", "dexp", "dln"):
        return ["value", "digits"]
    return None


def _cache_entry_shape_valid(name, args, entry):
    """True when a cached result entry is well-formed for this
    command: the generic triple-shape check passes AND the row count
    and row labels match the command's expected rows. A mismatch is
    a corrupt entry to discard (recompute), never a computation
    failure. (A pell x/y label swap is already caught positionally
    by the equation check; the shape check's job is the truncated
    or relabelled rows that used to crash verify_command.)"""
    if not _results_entry_valid(entry):
        return False
    expected = _expected_cache_labels(name, args)
    if expected is None:
        return True
    return [item[0] for item in entry["results"]] == expected



# --- adaptive parallel processing ---------------------------------------
# Stdlib multiprocessing only (fork context on Linux). Parallelism is
# adaptive: a command uses workers only when its input is above a
# threshold AND more than one worker is available. Below the threshold
# the serial path runs (pool startup + pickling big ints costs more
# than the computation). --serial forces serial; --jobs N sets the
# worker count (clamped to os.cpu_count()). Results are identical
# regardless of worker count: every parallel split combines with an
# order-independent operation (product tree, AND of base tests, first
# factor found with a sorted regroup). If a pool cannot be created,
# the work falls back to serial with a note on stderr.
# The wall-clock timeout (item 2) covers pool work too: the parent's
# SIGALRM fires while waiting on the pool and the pool is terminated.
# Workers cancel the inherited timer on start so a stray alarm cannot
# fire inside a worker.

_POOL_DEPTH = 0  # > 0 while the parent is inside a pool call (no nesting)


def _worker_init():
    """Run in each pool worker at startup: cancel the inherited timer."""
    try:
        signal.setitimer(signal.ITIMER_REAL, 0)
    except (ValueError, OSError, AttributeError):
        pass


def _effective_jobs():
    if CFG_SERIAL:
        return 1
    n = CFG_JOBS if CFG_JOBS else (os.cpu_count() or 1)
    return max(1, min(n, os.cpu_count() or 1))


def _parallel_map(func, tasks, jobs):
    """pool.map with a serial fallback. Timeout is never swallowed:
    a _TimeoutError terminates the pool and propagates."""
    global _POOL_DEPTH
    if jobs <= 1 or len(tasks) <= 1 or _POOL_DEPTH > 0:
        return [func(t) for t in tasks]
    pool = None
    try:
        pool = mp.get_context("fork").Pool(jobs, initializer=_worker_init)
    except Exception as e:
        print(f"note: parallel workers unavailable ({e}); "
              "falling back to serial", file=sys.stderr)
        return [func(t) for t in tasks]
    _POOL_DEPTH += 1
    try:
        return pool.map(func, tasks)
    except _TimeoutError:
        pool.terminate()
        raise
    except Exception:
        pool.terminate()
        return [func(t) for t in tasks]
    finally:
        _POOL_DEPTH -= 1
        try:
            pool.close()
            pool.join()
        except Exception:
            pass


def _parallel_first(func, tasks, jobs):
    """First non-None result (early exit); None when all return None."""
    global _POOL_DEPTH
    if jobs <= 1 or len(tasks) <= 1 or _POOL_DEPTH > 0:
        for t in tasks:
            r = func(t)
            if r is not None:
                return r
        return None
    pool = None
    try:
        pool = mp.get_context("fork").Pool(jobs, initializer=_worker_init)
    except Exception as e:
        print(f"note: parallel workers unavailable ({e}); "
              "falling back to serial", file=sys.stderr)
        for t in tasks:
            r = func(t)
            if r is not None:
                return r
        return None
    _POOL_DEPTH += 1
    try:
        for r in pool.imap_unordered(func, tasks):
            if r is not None:
                pool.terminate()
                return r
        return None
    except _TimeoutError:
        pool.terminate()
        raise
    except Exception:
        # worker-side failure: run serially so the same outcome
        # surfaces deterministically instead of a pool artifact
        pool.terminate()
        for t in tasks:
            r = func(t)
            if r is not None:
                return r
        return None
    finally:
        _POOL_DEPTH -= 1
        try:
            pool.close()
            pool.join()
        except Exception:
            pass


def _product_range(task):
    """Worker: product of the integers in [lo, hi], via a pairwise
    product tree. (math.prod is a sequential loop here and quadratic
    in digits — far too slow for a 250k interval.)"""
    lo, hi = task
    return _product_tree(range(lo, hi + 1))


def _product_list(nums):
    """Worker: product of a list of ints (primorial chunks), via a
    pairwise product tree (same math.prod caveat as _product_range)."""
    return _product_tree(nums)


def _fact_parallel(n: int) -> int:
    """n! as a product tree over J intervals. Used when
    n >= PAR_FACT_N and jobs > 1; otherwise math.factorial (C)."""
    jobs = _effective_jobs()
    if jobs <= 1 or n < PAR_FACT_N:
        return math.factorial(n)
    bounds = []
    chunk = n // jobs
    lo = 1
    for j in range(jobs):
        hi = n if j == jobs - 1 else lo + chunk - 1
        bounds.append((lo, hi))
        lo = hi + 1
    parts = _parallel_map(_product_range, bounds, jobs)
    return _product_tree(parts)


def _primorial_parallel(primes, jobs: int) -> int:
    """Product of a prime list, split into J chunks (sieve stays serial)."""
    if jobs <= 1 or len(primes) < 1000:
        return _product_tree(primes)
    chunks, size = [], (len(primes) + jobs - 1) // jobs
    for i in range(0, len(primes), size):
        chunks.append(primes[i:i + size])
    parts = _parallel_map(_product_list, chunks, jobs)
    return _product_tree(parts)


def _mr_bases_worker(task):
    """Worker: strong probable-prime test of n against a subset of bases.

    Returns True when n passes every given base, False on the first
    failing base. (n, d, r, bases) with n-1 = 2^r * d, d odd."""
    n, d, r, bases = task
    for a in bases:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _rho_worker(task):
    """Worker: one Pollard's rho search with its own fixed seed.

    Returns a nontrivial factor of n, or None when this seed finds
    nothing within its iteration budget. Deterministic per seed."""
    n, seed, max_iters = task
    rng = random.Random(seed)
    iters = 0
    for _ in range(20):  # restarts with fresh constants
        c = rng.randrange(1, n)
        x, y, d = 2, 2, 1
        while d == 1:
            iters += 1
            if iters > max_iters:
                return None
            x = (x * x + c) % n
            y = (y * y + c) % n
            y = (y * y + c) % n
            d = math.gcd(abs(x - y), n)
        if d != n:
            return d
    return None


def _sci_from_str(s: str) -> str:
    """Scientific notation from the decimal string (no re-conversion)."""
    if s in ("0", "-0"):
        return "0e+0"
    sign = "-" if s.startswith("-") else ""
    body = s.lstrip("-")
    if len(body) == 1:
        return f"{sign}{body}e+0"
    return f"{sign}{body[0]}.{body[1:7]}e+{len(body) - 1}"


def sci_str(n: int) -> str:
    """Scientific notation like 1.8446744073709552e+19 (sign kept)."""
    return _sci_from_str(str(n))


def _truncate(s: str, full: bool) -> str:
    if len(s) <= FULL_LIMIT or full:
        return s
    sign = "-" if s.startswith("-") else ""
    body = s.lstrip("-")
    return f"{sign}{body[:HEAD]}...{body[-TAIL:]}"


def render(label, n, full: bool = False) -> str:
    """Render one result: integers as value / digits / sci lines,
    strings as a plain value line (truncated the same way when long)."""
    lines = []
    if label:
        lines.append(f"{label}:")
    if not isinstance(n, int):
        lines.append(f"  value: {_truncate(str(n), full)}")
        return "\n".join(lines)
    s = str(n)
    digits = len(s.lstrip("-"))
    lines.append(f"  value: {_truncate(s, full)}")
    lines.append(f"  digits: {digits}")
    lines.append(f"  sci: {_sci_from_str(s)}")
    return "\n".join(lines)


# --- independent verification (item 1) ----------------------------------
# Every command result carries a `verified:` line naming the
# independent check that was run on it (or why it was skipped).
# A check that FAILS raises "verification failed" instead of printing
# a wrong answer. Checks are cheap relative to the computation; the
# expensive full re-computations run only with --verify.
# Verification runs inside the @_computed wrapper (below), so it also
# runs on cache hits, and only results that passed verification are
# ever written to the disk cache.


def _verify_fail(what):
    raise ValueError(f"verification failed: {what}")


def _binpow_mod(base: int, exp: int, mod: int) -> int:
    """Independent binary exponentiation (not builtin pow)."""
    r = 1 % mod
    b = base % mod
    e = exp
    while e:
        if e & 1:
            r = (r * b) % mod
        b = (b * b) % mod
        e >>= 1
    return r


def _binpow(base: int, exp: int) -> int:
    """Independent binary exponentiation (not builtin **)."""
    r = 1
    b, e = base, exp
    while e:
        if e & 1:
            r *= b
        b *= b
        e >>= 1
    return r


def _fib_matrix(n: int) -> int:
    """F(n) via 2x2 matrix exponentiation (independent of fast doubling)."""
    def mat_mult(A, B):
        return ((A[0][0] * B[0][0] + A[0][1] * B[1][0],
                 A[0][0] * B[0][1] + A[0][1] * B[1][1]),
                (A[1][0] * B[0][0] + A[1][1] * B[1][0],
                 A[1][0] * B[0][1] + A[1][1] * B[1][1]))
    result = ((1, 0), (0, 1))
    base = ((1, 1), (1, 0))
    e = n
    while e:
        if e & 1:
            result = mat_mult(result, base)
        base = mat_mult(base, base)
        e >>= 1
    return result[0][1]


def _fib_matrix_mod(n: int, m: int) -> int:
    """F(n) mod m via 2x2 matrix exponentiation (independent of the
    fast-doubling computation). All arithmetic stays mod m, so it is
    cheap for any n."""
    def mat_mult(A, B):
        return (((A[0][0] * B[0][0] + A[0][1] * B[1][0]) % m,
                 (A[0][0] * B[0][1] + A[0][1] * B[1][1]) % m),
                ((A[1][0] * B[0][0] + A[1][1] * B[1][0]) % m,
                 (A[1][0] * B[0][1] + A[1][1] * B[1][1]) % m))
    result = ((1, 0), (0, 1))
    base = ((1, 1), (1, 0))
    e = n
    while e:
        if e & 1:
            result = mat_mult(result, base)
        base = mat_mult(base, base)
        e >>= 1
    return result[0][1] % m


def _lucas_uv(n: int, D: int, P: int, Q: int, k: int):
    """(U_k, V_k, Q^k) mod n for Lucas sequences U(P,Q), V(P,Q).

    Binary method. Halves use the inverse of 2 mod n (n is odd).
    The tuple assignments evaluate the right-hand side first, so the
    doubling/increment formulas always use the previous pair."""
    inv2 = (n + 1) // 2
    U, V, Qk = 1, P, Q  # U_1, V_1, Q^1
    for bit in bin(k)[3:]:
        U, V, Qk = (U * V) % n, (V * V - 2 * Qk) % n, (Qk * Qk) % n
        if bit == "1":
            U, V = ((P * U + V) * inv2) % n, ((P * V + D * U) * inv2) % n
            Qk = (Qk * Q) % n
    return U, V, Qk


def _strong_lucas_prp(n: int) -> bool:
    """Strong Lucas probable-prime test (second half of Baillie-PSW)."""
    D = 5
    while True:
        j = _jacobi(D, n)
        if j == -1:
            break
        if j == 0:
            if abs(D) % n == 0:
                # D is a multiple of n: no evidence either way.
                # Move on to the next D instead of calling it composite.
                pass
            else:
                return False  # D shares a proper factor with n: composite
        D = -D - 2 if D > 0 else -D + 2
        if abs(D) > 10000:
            return False
    Q = (1 - D) // 4
    d = n + 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    U, V, Qk = _lucas_uv(n, D, 1, Q, d)
    if U == 0 or V == 0:
        return True
    for _ in range(s - 1):
        V = (V * V - 2 * Qk) % n
        Qk = (Qk * Qk) % n
        if V == 0:
            return True
    return False


def _baillie_psw(n: int) -> bool:
    """Baillie-PSW: strong Miller-Rabin base 2 AND strong Lucas test.
    No known counterexamples; an independent cross-check of the
    deterministic Miller-Rabin result (different test, different math)."""
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1
    x = pow(2, d, n)
    if x != 1 and x != n - 1:
        for _ in range(r - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return _strong_lucas_prp(n)


def _eval_const_int(node, cap_bits=10 ** 6):
    """Exact integer value of a small constant-only subtree, or None.
    Used for exponents in the modular evaluator: an exponent must NOT
    be reduced mod m (pow(a, b % m, m) != pow(a, b, m) in general).
    It also evaluates //, %, and calls to the allowed functions, so
    the modular evaluator can cover the whole expression language.
    cap_bits bounds the returned value's size (None = no cap); the
    modular evaluator passes None because it reduces mod m at once,
    while the exponent use keeps the default cap.
    Returns None when the subtree is not constant-only, a function
    call fails, or the value would exceed cap_bits."""
    if isinstance(node, ast.Constant) and isinstance(node.value, int) \
            and not isinstance(node.value, bool):
        v = node.value
        return v if cap_bits is None or abs(v).bit_length() <= cap_bits else None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval_const_int(node.operand, cap_bits)
        if v is None:
            return None
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Pow,
                      ast.FloorDiv, ast.Mod)):
        a = _eval_const_int(node.left, cap_bits)
        b = _eval_const_int(node.right, cap_bits)
        if a is None or b is None:
            return None
        try:
            if isinstance(node.op, ast.Add):
                v = a + b
            elif isinstance(node.op, ast.Sub):
                v = a - b
            elif isinstance(node.op, ast.Mult):
                v = a * b
            elif isinstance(node.op, ast.FloorDiv):
                if b == 0:
                    return None
                v = a // b
            elif isinstance(node.op, ast.Mod):
                if b == 0:
                    return None
                v = a % b
            else:
                if b < 0 or b > 10 ** 6:
                    return None
                v = a ** b
        except (ValueError, OverflowError):
            return None
        return v if cap_bits is None or abs(v).bit_length() <= cap_bits else None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ALLOWED_FUNCS and not node.keywords:
        args = []
        for a in node.args:
            v = _eval_const_int(a, cap_bits)
            if v is None:
                return None
            args.append(v)
        try:
            v = ALLOWED_FUNCS[node.func.id](*args)
        except (ValueError, TypeError, OverflowError):
            return None
        if not isinstance(v, int) or isinstance(v, bool):
            return None
        return v if cap_bits is None or abs(v).bit_length() <= cap_bits else None
    return None


def _eval_mod(node, m: int):
    """Evaluate an AST node modulo m (+, -, *, **, //, %, int constants,
    and calls whose arguments are constant-only). // and % need the
    exact operand values, and a call's value mod m cannot be derived
    from its arguments mod m, so those are evaluated exactly (with no
    size cap: the result is reduced mod m at once) and then reduced.
    Returns None when the expression uses anything else, or an exact
    value is unavailable (e.g. a huge exponent)."""
    if isinstance(node, ast.Expression):
        return _eval_mod(node.body, m)
    if isinstance(node, ast.Constant) and isinstance(node.value, int) \
            and not isinstance(node.value, bool):
        return node.value % m
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval_mod(node.operand, m)
        if v is None:
            return None
        return (-v) % m if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Pow)):
        a = _eval_mod(node.left, m)
        if a is None:
            return None
        if isinstance(node.op, ast.Pow):
            exp = _eval_const_int(node.right)
            if exp is None or exp < 0:
                return None
            return pow(a, exp, m)
        b = _eval_mod(node.right, m)
        if b is None:
            return None
        if isinstance(node.op, ast.Add):
            return (a + b) % m
        if isinstance(node.op, ast.Sub):
            return (a - b) % m
        return (a * b) % m
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.FloorDiv, ast.Mod)):
        a = _eval_const_int(node.left, cap_bits=None)
        b = _eval_const_int(node.right, cap_bits=None)
        if a is None or b is None or b == 0:
            return None
        if isinstance(node.op, ast.FloorDiv):
            return (a // b) % m
        return (a % b) % m
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ALLOWED_FUNCS and not node.keywords:
        v = _eval_const_int(node, cap_bits=None)
        if v is None:
            return None
        return v % m
    return None


def _dp_mod_stirling2(n: int, k: int, m: int) -> int:
    """S(n,k) mod m via the recurrence (independent of the explicit sum)."""
    if k > n:
        return 0
    prev = [0] * (k + 1)
    prev[0] = 1
    for row in range(1, n + 1):
        cur = [0] * (k + 1)
        for j in range(1, min(row, k) + 1):
            cur[j] = (j * prev[j] + prev[j - 1]) % m
        prev = cur
    return prev[k]


def _dp_mod_stirling1(n: int, k: int, m: int) -> int:
    """s(n,k) mod m via the recurrence (independent of the DP table)."""
    if k > n:
        return 0
    prev = [0] * (k + 1)
    prev[0] = 1
    for row in range(1, n + 1):
        cur = [0] * (k + 1)
        for j in range(1, min(row, k) + 1):
            cur[j] = (prev[j - 1] - (row - 1) * prev[j]) % m
        prev = cur
    return prev[k]


def _dp_mod_partition(n: int, m: int) -> int:
    """p(n) mod m via the pentagonal recurrence (small ints only)."""
    p = [0] * (n + 1)
    p[0] = 1
    for total in range(1, n + 1):
        s = 0
        k = 1
        while True:
            g1 = k * (3 * k - 1) // 2
            if g1 > total:
                break
            sign = 1 if k % 2 == 1 else -1
            s = (s + sign * p[total - g1]) % m
            g2 = k * (3 * k + 1) // 2
            if g2 <= total:
                s = (s + sign * p[total - g2]) % m
            k += 1
        p[total] = s
    return p[n]


def _dp_mod_bell(n: int, m: int) -> int:
    """Bell(n) mod m via the Bell triangle (small ints only)."""
    if n == 0:
        return 1
    prev = [1]
    for row in range(1, n + 1):
        cur = [prev[-1] % m]
        for k in range(1, row + 1):
            cur.append((cur[-1] + prev[k - 1]) % m)
        prev = cur
    return prev[0]


def _simple_sieve(n: int):
    """Primes <= n, written independently of _sieve (odd-only classic)."""
    if n < 2:
        return []
    size = (n + 1) // 2
    sieve = bytearray(b"\x01") * size
    limit = int(n ** 0.5)
    for i in range(3, limit + 1, 2):
        if sieve[i // 2]:
            step = i
            start = i * i // 2
            sieve[start:size:step] = b"\x00" * ((size - 1 - start) // step + 1)
    return [2] + [2 * i + 1 for i in range(1, size) if sieve[i]]


def _vp_fact(n: int, p: int) -> int:
    """Exponent of the prime p in n! (Legendre's formula)."""
    v = 0
    while n:
        n //= p
        v += n
    return v


def _factmod(n: int, p: int) -> int:
    """n! with all factors of p removed, mod p (p prime).

    A full block of p consecutive integers coprime to p multiplies
    to -1 mod p (Wilson), so f(n) = f(n//p) * (-1)^(n//p) * (n%p)!."""
    if n == 0:
        return 1
    res = _factmod(n // p, p)
    if (n // p) % 2 == 1:
        res = (-res) % p
    small = 1
    for i in range(2, n % p + 1):
        small = small * i % p
    return res * small % p


def _binom_mod_prime(n: int, k: int, p: int) -> int:
    """C(n, k) mod p (p prime) by the factorial method: the p-adic
    valuation of the binomial coefficient plus the p-free factorials.
    Independent of Lucas' theorem (digit-based), so it cross-checks
    the lucas command without reusing its algorithm."""
    if k < 0 or k > n:
        return 0
    e = _vp_fact(n, p) - _vp_fact(k, p) - _vp_fact(n - k, p)
    if e > 0:
        return 0
    return (_factmod(n, p) * pow(_factmod(k, p), -1, p)
            * pow(_factmod(n - k, p), -1, p)) % p


def _check_digits_row(results, expect, what):
    """The secondary 'digits' row of a result must match its value.
    Several commands used to verify only the primary value, so a
    corrupted digits row was printed without any complaint."""
    if len(results) > 1 and results[1][1] != expect:
        _verify_fail(f"{what} digits row mismatch")


def _perm_exact(n: int, k: int) -> int:
    """P(n, k) by the direct falling-factorial product — a different
    code path from math.perm, used for the --verify recomputation."""
    acc = 1
    for i in range(k):
        acc *= n - i
    return acc


def _catalan_iter(n: int) -> int:
    """Catalan number by the multiplicative recurrence
    C_{k+1} = C_k * 2(2k+1)/(k+2) — independent of the closed form
    binom(2n, n)/(n+1)."""
    c = 1
    for i in range(n):
        c = c * 2 * (2 * i + 1) // (i + 2)
    return c


def _stirling2_dp(n: int, k: int) -> int:
    """S(n, k) by the exact recurrence S(n,k) = k*S(n-1,k) +
    S(n-1,k-1) — independent of the explicit inclusion-exclusion
    formula used by the computation."""
    if k > n:
        return 0
    prev = [0] * (k + 1)
    prev[0] = 1
    for _m in range(1, n + 1):
        cur = [0] * (k + 1)
        for j in range(1, min(_m, k) + 1):
            cur[j] = j * prev[j] + prev[j - 1]
        prev = cur
    return prev[k]


def _stirling1_poly(n: int, k: int) -> int:
    """s(n, k) as a coefficient of the falling factorial
    x(x-1)...(x-n+1), multiplied out — independent of the recurrence
    DP used by the computation."""
    if k > n:
        return 0
    poly = [1]
    for m in range(n):
        new = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            new[j] -= m * c
            new[j + 1] += c
        poly = new
    return poly[k]


def _partition_dp(n: int) -> int:
    """p(n) by the coin-change DP (partitions by part size) —
    independent of Euler's pentagonal recurrence."""
    dp = [0] * (n + 1)
    dp[0] = 1
    for part in range(1, n + 1):
        for s in range(part, n + 1):
            dp[s] += dp[s - part]
    return dp[n]


def _primorial_trial(n: int) -> int:
    """Product of the primes <= n, found by trial division —
    independent of the sieve used by the computation."""
    acc = 1
    for m in range(2, n + 1):
        is_p = True
        for d in range(2, math.isqrt(m) + 1):
            if m % d == 0:
                is_p = False
                break
        if is_p:
            acc *= m
    return acc


def _sqrt_newton(n: Decimal, prec: int) -> Decimal:
    """sqrt(n) by Newton iteration, independent of Decimal.sqrt.
    Starts from an order-of-magnitude guess; each iteration roughly
    doubles the correct digits, so iterate until the value stops
    changing in the working context (at most 100 iterations — about
    10 doublings cover prec+10 <= 1010 digits from a 1-digit guess).
    A fixed 8 iterations only reached ~197 digits, so dsqrt failed
    verification at prec 200 and above."""
    if n == 0:
        return Decimal(0)
    with _decimal_ctx(prec):
        x = Decimal(10) ** ((n.adjusted() + 1) // 2)
        for _ in range(100):
            nxt = (x + n / x) / 2
            if nxt == x:
                return +x
            x = nxt
        return +x


def verify_command(name, args, results):
    """Independent check for one command. Returns a short method string
    for the `verified:` line, or None when no check applies. Raises
    ValueError when a check FAILS (a wrong answer is never printed)."""
    v = results[0][1] if results else None

    if name == "bits":
        n = args[0]
        two_n, umax, smax, smin = (r[1] for r in results)
        # The row relations alone are not enough: a coordinated
        # tamper of all four rows (e.g. 10, 9, 4, -5 for bits(128))
        # satisfies every relation between rows. Check each row
        # directly against the input n.
        if (two_n != 1 << n or umax != (1 << n) - 1
                or smax != (1 << (n - 1)) - 1 or smin != -(1 << (n - 1))
                or umax + 1 != two_n or smax * 2 + 1 != umax
                or smin != -(smax + 1)):
            _verify_fail("bits identities do not hold")
        return ("2^N, unsigned/signed max/min checked directly "
                "against n; identities hold")

    if name == "pow":
        base, exp = args
        if abs(base) <= 1 or exp == 0:
            # Edge cases (base 0, 1, -1, or exp 0): the result is
            # tiny, so verify it exactly against an independent
            # binary exponentiation. These inputs used to skip
            # verification entirely (the mod/digit checks below only
            # ran for abs(base) > 1 and exp > 0).
            if _binpow(base, exp) != v:
                _verify_fail("pow exact recomputation mismatch")
            return "exact binary-exponentiation recomputation agrees"
        for p in (97, 89, 101):
            if v % p != pow(base, exp, p):
                _verify_fail(f"pow mod {p} mismatch")
        est = int(exp * math.log10(abs(base))) + 1
        if abs(est - len(str(abs(v)))) > 1:
            _verify_fail("pow digit-count estimate mismatch")
        if CFG_VERIFY_EXTRA:
            if _binpow(base, exp) != v:
                _verify_fail("pow binary-exponentiation recomputation mismatch")
            return ("digit estimate + mod 97/89/101 spot check; "
                    "independent binary exponentiation agrees")
        return "digit-count estimate + mod 97/89/101 spot check"

    if name == "fact":
        n = args[0]
        s = str(v)  # one conversion, reused for both checks below
        if abs(_digits_lgamma(n) - len(s)) > 1:
            _verify_fail("fact digit-count (lgamma) mismatch")
        tz = 0
        d = n
        while d:
            d //= 5
            tz += d
        if len(s) - len(s.rstrip("0")) != tz:
            _verify_fail("fact trailing-zero (Legendre) mismatch")
        # n! mod p: for n >= p the product contains p, so the residue
        # is 0; below p it is the short product 1..n mod p. A tamper
        # like +10^24 preserves the digit count and the trailing
        # zeros but changes both residues (10^24 is coprime to 97
        # and 89), so this catches it.
        for p in (97, 89):
            acc = 1
            for i in range(1, min(n, p - 1) + 1):
                acc = acc * i % p
            if v % p != (0 if n >= p else acc):
                _verify_fail(f"fact mod {p} mismatch")
        if CFG_VERIFY_EXTRA:
            if _product_tree(list(range(1, n + 1))) != v:
                _verify_fail("fact product-tree recomputation mismatch")
            return ("digit count via lgamma; trailing zeros via Legendre; "
                    "n! mod 97/89 agrees; product-tree recomputation agrees")
        return ("digit count via lgamma; trailing zeros via Legendre's "
                "formula; n! mod 97/89 agrees")

    if name == "comb":
        n, k = args
        if v % 97 != _lucas(n, k, 97):
            _verify_fail("comb mod 97 (Lucas) mismatch")
        if v % 89 != _lucas(n, k, 89):
            _verify_fail("comb mod 89 (Lucas) mismatch")
        if CFG_VERIFY_EXTRA and n <= 10000:
            if math.factorial(n) // (math.factorial(k)
                                     * math.factorial(n - k)) != v:
                _verify_fail("comb factorial-ratio recomputation mismatch")
            return ("C(n,k) mod 97/89 via Lucas; factorial-ratio "
                    "recomputation agrees")
        return "C(n,k) mod 97/89 via Lucas' theorem agrees"

    if name == "perm":
        n, k = args
        if k > 100000:
            return "skipped: k too large for the mod-1009 product check"
        acc = 1
        acc101 = 1
        for i in range(k):
            acc = (acc * ((n - i) % 1009)) % 1009
            acc101 = (acc101 * ((n - i) % 101)) % 101
        if v % 1009 != acc:
            _verify_fail("perm mod 1009 (direct product) mismatch")
        if v % 101 != acc101:
            _verify_fail("perm mod 101 (direct product) mismatch")
        if CFG_VERIFY_EXTRA and k <= 1000:
            if _perm_exact(n, k) != v:
                _verify_fail("perm falling-product recomputation mismatch")
            return ("P(n,k) mod 1009/101 via direct product agrees; "
                    "falling-product recomputation agrees")
        return "P(n,k) mod 1009/101 via direct product agrees"

    if name == "gcd":
        a, b = args
        if v < 0:
            _verify_fail("gcd must be non-negative")
        if v == 0:
            if a != 0 or b != 0:
                _verify_fail("gcd is 0 but inputs are not both 0")
        else:
            if a % v or b % v or math.gcd(a // v, b // v) != 1:
                _verify_fail("gcd does not divide both inputs "
                             "with coprime cofactors")
        return "divides both inputs; cofactors coprime; non-negative"

    if name == "lcm":
        a, b = args
        if a == 0 or b == 0:
            if v != 0:
                _verify_fail("lcm with a zero input must be 0")
        # math.lcm is non-negative for any signs of a and b, so the
        # identity needs |a*b|/gcd, not a*b/gcd (the latter is
        # negative when exactly one input is negative, and used to
        # reject the correct result, e.g. lcm(-12, 18) = 36).
        elif v % a or v % b or v != abs(a * b) // math.gcd(a, b):
            _verify_fail("lcm divisibility / |a*b|/gcd mismatch")
        return "divisible by both; equals |a*b|/gcd"

    if name == "modpow":
        base, exp, mod = args
        if _binpow_mod(base, exp, mod) != v:
            _verify_fail("modpow binary-exponentiation mismatch")
        return "independent binary exponentiation agrees"

    if name == "isprime":
        n = args[0]
        is_p = (v == "prime")
        if _baillie_psw(n) != is_p:
            _verify_fail("Baillie-PSW disagrees with Miller-Rabin")
        expect_method = ("deterministic (Miller-Rabin, 13 bases)"
                         if n < _MR_DETERMINISTIC_LIMIT else
                         "probable prime (Miller-Rabin, 13 bases)")
        if len(results) > 1 and results[1][1] != expect_method:
            _verify_fail("isprime method row does not match the bound")
        return ("Baillie-PSW cross-check agrees (strong Miller-Rabin "
                "base 2 + strong Lucas)")

    if name == "trail0":
        n = args[0]
        s5, d = 0, n
        while d:
            s5 += d % 5
            d //= 5
        if (n - s5) // 4 != v:
            _verify_fail("trail0 (n - s_5(n))/4 mismatch")
        return "trailing zeros via (n - s_5(n))/4 (independent Legendre form)"

    if name == "bitlen":
        text = args[0]
        bl = int(str(results[0][1]).split()[0])
        value = cmd_expr(text)[0][1]
        if value == 0:
            if bl != 0:
                _verify_fail("bit length of 0 must be 0")
        elif value < 0:
            # minimal signed width: -2^(w-1) <= value < 2^(w-1)
            if bl != (-value - 1).bit_length() + 1:
                _verify_fail("bit length (signed width) mismatch")
        elif not (2 ** (bl - 1) <= value < 2 ** bl):
            _verify_fail("bit length does not bracket the value")
        if len(results) > 1:
            by = (bl + 7) // 8
            expect_bytes = f"{by} byte" if by == 1 else f"{by} bytes"
            if results[1][1] != expect_bytes:
                _verify_fail("bitlen bytes row mismatch")
            fits = [w for w in (8, 16, 32, 64, 128, 256, 512, 1024)
                    if bl <= w]
            expect_fits = (", ".join(f"{w}-bit" for w in fits) if fits
                           else "none of 8/16/32/64/128/256/512/1024-bit")
            if results[2][1] != expect_fits:
                _verify_fail("bitlen fits row mismatch")
        return "bit length brackets the value (signed width for negatives)"

    if name == "factor":
        n = args[0]
        if n == 1:
            if (str(results[0][1]) != "1" or results[1][1] != 1
                    or results[2][1] != 1 or results[3][1] != 1):
                _verify_fail("factor(1) rows must all be 1")
            return "n = 1 (no factors)"
        fac_s = str(results[0][1])
        prod = 1
        proven = True  # every factor below the deterministic limit?
        groups = []
        try:
            for part in fac_s.split(" * "):
                if "^" in part:
                    p, e = part.split("^")
                    p, e = int(p), int(e)
                    groups.append((p, e))
                    prod *= p ** e
                else:
                    p = int(part)
                    groups.append((p, 1))
                    prod *= p
        except ValueError:
            _verify_fail("factorization string is malformed")
        for p, _e in groups:
            if not _is_prime(p) or not _baillie_psw(p):
                _verify_fail(f"factor {p} is not prime")
            if p >= _MR_DETERMINISTIC_LIMIT:
                proven = False
        if prod != n:
            _verify_fail("factors do not multiply to N")
        if (results[1][1] != _divisor_count(groups)
                or results[2][1] != _divisor_sum(groups)
                or results[3][1] != _phi(groups)):
            _verify_fail("factor divisors/divisor-sum/phi rows mismatch")
        if proven:
            return ("factors multiply to N; all factors proven prime "
                    "(deterministic Miller-Rabin)")
        return ("factors multiply to N; all factors pass Miller-Rabin "
                "(13 bases) + Baillie-PSW "
                "(proven prime below 3.3e24; probable prime above)")

    if name == "phi":
        n = args[0]
        if n == 1:
            return "phi(1) = 1 by definition"
        groups = _group_factors(n)
        check = n
        for p, _ in groups:
            check = check // p * (p - 1)
        if check != v:
            _verify_fail("phi Euler-product recomputation mismatch")
        return "Euler product formula n·∏(1−1/p) agrees"

    if name == "isqrt":
        n = args[0]
        r = v
        if not (r * r <= n < (r + 1) * (r + 1)):
            _verify_fail("isqrt does not bracket n")
        if len(results) > 1 and results[1][1] != (
                "yes" if r * r == n else "no"):
            _verify_fail("isqrt exact flag mismatch")
        return "r² ≤ n < (r+1)²"

    if name == "icbrt":
        n = args[0]
        r = v
        if n >= 0:
            ok = r ** 3 <= n < (r + 1) ** 3
        else:
            ok = (r - 1) ** 3 < n <= r ** 3
        if not ok:
            _verify_fail("icbrt does not bracket n")
        if len(results) > 1 and results[1][1] != (
                "yes" if r ** 3 == n else "no"):
            _verify_fail("icbrt exact flag mismatch")
        return "r³ ≤ n < (r+1)³ (truncated root for negatives)"

    if name == "fib":
        n = args[0]
        for p in (97, 89, 101, 103):
            if v % p != _fib_matrix_mod(n, p):
                _verify_fail(f"fib mod {p} (matrix exponentiation) mismatch")
        # Cassini's identity: F(n+1)*F(n-1) - F(n)^2 = (-1)^n, with
        # F(n-1) = F(n+1) - F(n). It checks an algebraic identity of
        # the result, independent of the recurrence that computed it.
        # The pair is read from the cache only (never recomputed here).
        cassini = ""
        if not CFG_NO_CACHE:
            entry = _cache_get(_cache_key("fibpair", n))
            if entry is not None:
                fn, fn1 = int(entry["f"]), int(entry["g"])
                if fn != v:
                    _verify_fail("fib cached pair disagrees with result")
                if fn1 * (fn1 - fn) - fn * fn != (-1) ** n:
                    _verify_fail("fib Cassini identity mismatch")
                cassini = "; Cassini's identity holds"
        if CFG_VERIFY_EXTRA:
            if _fib_matrix(n) != v:
                _verify_fail("fib matrix-exponentiation mismatch")
            return ("F(n) mod 97/89/101/103 via matrix exponentiation; "
                    "matrix-exponentiation recomputation agrees" + cassini)
        return ("F(n) mod 97/89/101/103 via matrix exponentiation agrees"
                + cassini)

    if name == "modinv":
        a, m = args
        if (a * v) % m != 1:
            _verify_fail("modinv product is not 1 mod m")
        return "a·inv ≡ 1 (mod m)"

    if name == "egcd":
        a, b = args
        g, x, y = (r[1] for r in results)
        if a * x + b * y != g or g < 0:
            _verify_fail("egcd Ax + By != gcd")
        # Bezout alone does not prove minimality: any multiple of
        # the true gcd also satisfies Ax + By = g (e.g. g=12, x=1,
        # y=0 for a=12, b=18, whose true gcd is 6). Require the
        # minimal gcd itself.
        if g != math.gcd(a, b):
            _verify_fail("egcd gcd is not the minimal gcd")
        return "Ax + By = gcd; g is the minimal gcd"

    if name == "digits":
        text = args[0]
        d = int(v)
        est = _digits_of_text(text)
        if est is not None:
            if est != d:
                _verify_fail("digits logarithmic estimate mismatch")
            # cross-check against the independent log2-based estimate
            bl = _bitlen_of_text(text)
            if bl is not None:
                lo = bl * math.log10(2)
                if not (d - 1 - 1e-9 <= lo < d + 1 + 1e-9):
                    _verify_fail("digits inconsistent with bit-length bounds")
            return ("digit count via logarithmic estimate agrees; "
                    "consistent with bit-length bounds")
        if d <= 100000:
            value = cmd_expr(text)[0][1]
            exact = 1 if value == 0 else len(str(abs(value)))
            if exact != d:
                _verify_fail("digits exact recount mismatch")
            return "digit count via exact recount agrees"
        return "skipped: value too large to re-materialize for checking"

    if name == "digitsum":
        n = args[0]
        exact = sum(int(ch) for ch in str(abs(n)))
        if v != exact:
            _verify_fail("digit sum does not equal the sum of the "
                         "input's digits")
        if len(results) > 1:
            expect_dr = 0 if n == 0 else 1 + (abs(n) - 1) % 9
            if results[1][1] != expect_dr:
                _verify_fail("digitsum digital root mismatch")
        return "exact digit sum agrees; digital root agrees"

    if name == "tobase":
        n, b = args
        if int(str(v), b) != n:
            _verify_fail("tobase round-trip mismatch")
        return "round-trip via frombase agrees"

    if name == "frombase":
        s, b = args
        # Compare numerically, not as strings: a valid input with
        # leading zeros ("00ff") converts to the same value, but
        # _to_base returns the canonical form ("FF"), so a string
        # comparison used to reject correct results. Both directions
        # are checked: the input string must parse to v (this is
        # what catches a tampered value), and v must round-trip
        # through _to_base (this cross-checks the converter).
        if int(s, b) != v or int(_to_base(v, b), b) != v:
            _verify_fail("frombase round-trip mismatch")
        return "input parses to the value; numeric round-trip via tobase agrees"

    if name == "catalan":
        n = args[0]
        # C_n = binom(2n, n) / (n+1); mod p the division is an inverse
        # only when p does not divide n+1. Check every prime in
        # (97, 89, 101) that applies: a +97 tamper preserves one
        # residue but not the others. When all three divide n+1 at
        # once (only n = 871932 in range) fall back to an exact
        # recomputation.
        checked = []
        for p in (97, 89, 101):
            if (n + 1) % p != 0:
                if v % p != (_lucas(2 * n, n, p)
                              * pow(n + 1, -1, p)) % p:
                    _verify_fail(f"catalan mod {p} (Lucas) mismatch")
                checked.append(str(p))
        if checked:
            if CFG_VERIFY_EXTRA and n <= 10000:
                if _catalan_iter(n) != v:
                    _verify_fail("catalan recurrence recomputation mismatch")
                return (f"Catalan mod {'/'.join(checked)} via Lucas' "
                        "theorem agrees; recurrence recomputation agrees")
            return (f"Catalan mod {'/'.join(checked)} via Lucas' "
                    "theorem agrees")
        if math.comb(2 * n, n) // (n + 1) != v:
            _verify_fail("catalan exact recomputation mismatch")
        return "exact recomputation agrees"

    if name == "bernoulli":
        n = args[0]
        if n == 0:
            return "B_0 = 1 by definition" if v == 1 else _verify_fail("B_0")
        if n == 1:
            if str(v) != "-1/2":
                _verify_fail("B_1 must be -1/2")
            return "B_1 = -1/2 (standard convention)"
        if n % 2 == 1:
            if v != 0:
                _verify_fail("odd Bernoulli number above 1 must be 0")
            return "odd Bernoulli numbers above B_1 vanish"
        f = v if isinstance(v, Fraction) else Fraction(v)
        den = f.denominator
        prod = 1
        for p in _sieve(n + 1):
            if (n % (p - 1)) == 0:
                prod *= p
        if den != prod:
            _verify_fail("bernoulli denominator (von Staudt–Clausen) mismatch")
        # Recursive identity: sum_{j=0}^{n} C(n+1, j) B_j = 0. The
        # lower Bernoulli numbers come from an independent
        # recomputation; the candidate B_n enters once, so any
        # numerator tamper moves the sum by (n+1) times the error.
        lower = _bernoulli_numbers(n - 1)
        total = sum(Fraction(math.comb(n + 1, j)) * lower[j]
                    for j in range(n))
        total += Fraction(math.comb(n + 1, n)) * f
        if total != 0:
            _verify_fail("bernoulli recursive identity mismatch")
        return ("denominator matches von Staudt–Clausen; numerator "
                "satisfies the recursive identity "
                "Σ C(n+1,j)·B_j = 0")

    if name == "faulhaber":
        n, p = args
        if n <= 1000:
            if Fraction(sum(k ** p for k in range(1, n + 1))) != (
                    v if isinstance(v, Fraction) else Fraction(v)):
                _verify_fail("faulhaber direct summation mismatch")
            return "direct summation agrees"
        return "skipped: n too large for direct summation"

    if name == "stirling2":
        n, k = args
        if n * k > 500_000:
            return "skipped: table too large for the mod-97/89 recurrence check"
        if v % 97 != _dp_mod_stirling2(n, k, 97):
            _verify_fail("stirling2 mod 97 (recurrence) mismatch")
        if v % 89 != _dp_mod_stirling2(n, k, 89):
            _verify_fail("stirling2 mod 89 (recurrence) mismatch")
        if CFG_VERIFY_EXTRA and n <= 200 and k <= 100:
            if _stirling2_dp(n, k) != v:
                _verify_fail("stirling2 recurrence-DP recomputation mismatch")
            return ("S(n,k) mod 97/89 via the recurrence agrees; "
                    "exact recurrence-DP recomputation agrees")
        return "S(n,k) mod 97/89 via the recurrence agrees"

    if name == "stirling1":
        n, k = args
        if v % 97 != _dp_mod_stirling1(n, k, 97):
            _verify_fail("stirling1 mod 97 (recurrence) mismatch")
        if v % 89 != _dp_mod_stirling1(n, k, 89):
            _verify_fail("stirling1 mod 89 (recurrence) mismatch")
        if CFG_VERIFY_EXTRA and n <= 200:
            if _stirling1_poly(n, k) != v:
                _verify_fail("stirling1 polynomial recomputation mismatch")
            return ("s(n,k) mod 97/89 via the recurrence agrees; "
                    "falling-factorial polynomial recomputation agrees")
        return "s(n,k) mod 97/89 via the recurrence agrees"

    if name == "partition":
        n = args[0]
        if n > 2000:
            return "skipped: n too large for the mod-97 recurrence check"
        if v % 97 != _dp_mod_partition(n, 97):
            _verify_fail("partition mod 97 (recurrence) mismatch")
        if v % 89 != _dp_mod_partition(n, 89):
            _verify_fail("partition mod 89 (recurrence) mismatch")
        if CFG_VERIFY_EXTRA and n <= 1000:
            if _partition_dp(n) != v:
                _verify_fail("partition coin-change DP recomputation mismatch")
            return ("p(n) mod 97/89 via the pentagonal recurrence agrees; "
                    "coin-change DP recomputation agrees")
        return "p(n) mod 97/89 via the pentagonal recurrence agrees"

    if name == "bell":
        n = args[0]
        if n > 500:
            return "skipped: n too large for the mod-97 triangle check"
        if v % 97 != _dp_mod_bell(n, 97):
            _verify_fail("bell mod 97 (Bell triangle) mismatch")
        if v % 89 != _dp_mod_bell(n, 89):
            _verify_fail("bell mod 89 (Bell triangle) mismatch")
        if CFG_VERIFY_EXTRA and n <= 100:
            if sum(_stirling2(n, k) for k in range(n + 1)) != v:
                _verify_fail("bell Stirling-sum recomputation mismatch")
            return ("Bell(n) mod 97/89 via the Bell triangle agrees; "
                    "sum of Stirling numbers agrees")
        return "Bell(n) mod 97/89 via the Bell triangle agrees"

    if name == "harmonic":
        n = args[0]
        f = v if isinstance(v, Fraction) else Fraction(v)
        # Exact direct sum for every n (the cap is 1000, so the
        # denominators stay small); no approximation is needed.
        if sum(Fraction(1, k) for k in range(1, n + 1)) != f:
            _verify_fail("harmonic direct summation mismatch")
        return "direct summation agrees"

    if name == "mobius":
        n = args[0]
        groups = _group_factors(n)
        expect = 0 if any(e >= 2 for _, e in groups) else (
            -1 if len(groups) % 2 == 1 else 1)
        if expect != v:
            _verify_fail("mobius re-derivation from verified groups mismatch")
        return "re-derived from the verified factorization"

    if name == "primorial":
        n = args[0]
        if n > 100000:
            return "skipped: n too large for the independent-sieve check"
        acc = 1
        acc89 = 1
        for p in _simple_sieve(n):
            acc = (acc * p) % 97
            acc89 = (acc89 * p) % 89
        if v % 97 != acc:
            _verify_fail("primorial mod 97 (independent sieve) mismatch")
        if v % 89 != acc89:
            _verify_fail("primorial mod 89 (independent sieve) mismatch")
        if CFG_VERIFY_EXTRA and n <= 10000:
            if _primorial_trial(n) != v:
                _verify_fail("primorial trial-division recomputation mismatch")
            return ("product mod 97/89 via an independent sieve agrees; "
                    "trial-division recomputation agrees")
        return "product mod 97/89 via an independent sieve agrees"

    if name == "legendre":
        a, p = args
        if p == 2:
            # _jacobi requires an odd modulus, so it cannot cross-check
            # p = 2. Use the documented convention instead: _legendre
            # reduces a mod p first, so it is 0 when a is even and 1
            # when a is odd.
            if v != (0 if a % 2 == 0 else 1):
                _verify_fail("legendre(a,2) must be 0 if a even, 1 if a odd")
            return "p=2 convention: 0 if a even, 1 if a odd"
        if _jacobi(a, p) != v:
            _verify_fail("legendre disagrees with the Jacobi symbol")
        return "agrees with the Jacobi symbol (independent algorithm)"

    if name == "jacobi":
        a, n = args
        if _is_prime(n):
            if _legendre(a, n) != v:
                _verify_fail("jacobi disagrees with the Legendre symbol")
            return "agrees with the Legendre symbol (n is prime)"
        if n < 10 ** 12:
            acc = 1
            for p, e in _group_factors(n):
                acc *= _legendre(a, p) ** e
            if acc != v:
                _verify_fail("jacobi product-of-Legendre mismatch")
            return "product of Legendre symbols over the prime factors agrees"
        return "skipped: n too large to factor for the check"

    if name == "pell":
        D = args[0]
        x, y = (r[1] for r in results)
        if not (isinstance(x, int) and isinstance(y, int)) \
                or x <= 1 or y <= 0:
            _verify_fail("pell solution must be positive with x > 1, y > 0")
        if x * x - D * y * y != 1:
            _verify_fail("pell x² − Dy² != 1")
        mx, my = _pell_minimal(D)
        if (x, y) != (mx, my):
            _verify_fail("pell solution is not the minimal positive solution")
        return ("x² − Dy² = 1; matches the minimal positive solution "
                "(first convergent of √D satisfying the equation)")

    if name == "tonelli":
        n, p = args
        if v == "no solution":
            # Euler's criterion gives 1 for a residue, p-1 for a
            # non-residue, and 0 when n ≡ 0 (mod p) — and zero HAS a
            # root (0). So "no solution" requires exactly p-1.
            if pow(n, (p - 1) // 2, p) != p - 1:
                _verify_fail("tonelli claims no solution but Euler says "
                             "a root exists (or n ≡ 0)")
            return "Euler criterion confirms no solution"
        if (v * v) % p != n % p or not (0 <= v <= p // 2):
            _verify_fail("tonelli x² != n (mod p) or not smallest")
        return "x² ≡ n (mod p), smallest root"

    if name == "lucas":
        n, k, p = args
        if n < 10000:
            if math.comb(n, k) % p != v:
                _verify_fail("lucas direct binomial mismatch")
            return "direct binomial coefficient agrees"
        # Large inputs used to be checked by symmetry with the same
        # Lucas implementation; now the factorial method (p-adic
        # valuation + Wilson) is used instead — a different algorithm.
        if _binom_mod_prime(n, k, p) != v:
            _verify_fail("lucas factorial-method (p-adic) mismatch")
        return "factorial method (p-adic valuation + Wilson) agrees"

    if name == "carmichael":
        n = args[0]
        if v < 1:
            _verify_fail("carmichael lambda must be >= 1")
        if n == 1:
            if v != 1:
                _verify_fail("carmichael(1) must be 1")
            return "lambda(1) = 1 by definition"
        # Exact recomputation from the (verified) factorization:
        # lambda(n) is the lcm of the prime-power lambdas. Any
        # multiple of the true lambda fails here, so minimality is
        # proven, not just a^lambda == 1 for a few bases.
        lam = 1
        for p, e in _group_factors(n):
            if p == 2 and e >= 3:
                cur = 1 << (e - 2)
            else:
                cur = (p - 1) * p ** (e - 1)
            lam = lam * cur // math.gcd(lam, cur)
        if lam != v:
            _verify_fail("carmichael recomputation from the "
                         "factorization mismatch")
        return ("recomputed from the factorization "
                "(lcm of prime-power lambdas)")

    if name == "expr":
        text = args[0]
        try:
            tree = ast.parse(text.replace("^", "**"), mode="eval")
        except SyntaxError:
            return None
        mods = []
        for m in (97, 89, 101):
            got = _eval_mod(tree, m)
            if got is None:
                mods = None
                break
            mods.append(got)
        if mods is not None:
            for m, got in zip((97, 89, 101), mods):
                if v % m != got:
                    _verify_fail(f"expr mod {m} (modular re-evaluation) mismatch")
            if CFG_VERIFY_EXTRA:
                try:
                    exact = eval_node(tree)
                except ValueError:
                    return ("result mod 97/89/101 via modular re-evaluation "
                            "agrees (exact re-evaluation not possible)")
                if exact != v:
                    _verify_fail("expr exact re-evaluation mismatch")
                return ("result mod 97/89/101 via modular re-evaluation "
                        "agrees; exact re-evaluation agrees")
            return "result mod 97/89/101 via modular re-evaluation agrees"
        # The modular check cannot cover this expression (e.g. a huge
        # exponent): fall back to a re-evaluation with the SAME
        # evaluator as the computation. That is not an independent
        # check — it cannot catch a bug in the evaluator itself — and
        # in default mode only the residues are compared, so a
        # mod-product tamper (+871933) passes here. Say so plainly:
        # --verify compares the full value; default mode is partial.
        try:
            exact = eval_node(tree)
        except ValueError:
            return ("unverified: expression could not be re-evaluated "
                    "for checking")
        if CFG_VERIFY_EXTRA:
            if exact != v:
                _verify_fail("expr exact re-evaluation mismatch")
            return ("exact re-evaluation agrees (full value, same "
                    "evaluator; modular check does not cover this "
                    "expression)")
        for m in (97, 89, 101):
            if v % m != exact % m:
                _verify_fail(f"expr mod {m} (same-evaluator re-evaluation) mismatch")
        return ("result mod 97/89/101 via same-evaluator re-evaluation "
                "agrees (partial check only; modular check does not "
                "cover this expression)")

    if name == "frac":
        num, den = args
        f = v if isinstance(v, Fraction) else Fraction(v)
        if f * den != num or math.gcd(f.numerator, f.denominator) != 1:
            _verify_fail("frac value × den != num or not reduced")
        _check_digits_row(results, _frac_digits(f), "frac")
        return "value × den = num; numerator and denominator coprime"

    if name in ("radd", "rsub", "rmul", "rdiv"):
        f1 = _parse_fraction(args[0])
        f2 = _parse_fraction(args[1])
        f = v if isinstance(v, Fraction) else Fraction(v)
        if name == "radd":
            ok = (f - f1 == f2)
        elif name == "rsub":
            ok = (f + f2 == f1)
        elif name == "rmul":
            ok = (f / f1 == f2) if f1 != 0 else (f == 0)
        else:
            ok = (f * f2 == f1) if f2 != 0 else False
        if not ok:
            _verify_fail(f"{name} inverse-operation check failed")
        _check_digits_row(results, _frac_digits(f), name)
        return "inverse-operation check agrees"

    if name == "dsqrt":
        n = args[0]
        d = v if isinstance(v, Decimal) else Decimal(str(v))
        prec = CFG_PREC
        with _decimal_ctx(prec):
            diff = abs(d * d - Decimal(n))
            tol = Decimal(10) ** (-(prec - 2)) * max(Decimal(1), abs(Decimal(n)))
            if diff > tol:
                _verify_fail("dsqrt d² does not agree with n to prec digits")
        # Tight check: Newton iteration at prec+10 digits, rounded back
        # to prec, must agree exactly. The d² check above uses a
        # 10^-(prec-2) tolerance, so a 1-ulp (last-digit) tamper slips
        # through it; an exact recomputation catches it.
        if _dec_round(_sqrt_newton(_decimal_from_text(n), prec + 10),
                       prec) != d:
            _verify_fail("dsqrt Newton recomputation (prec+10) mismatch")
        _check_digits_row(results, CFG_PREC, "dsqrt")
        return ("d² agrees with n to prec digits; Newton recomputation "
                "at prec+10 agrees exactly")

    if name == "pi":
        with _decimal_ctx(CFG_PREC):
            alt = _pi_machin(CFG_PREC)
            if abs(v - alt) > Decimal(10) ** (-(CFG_PREC - 2)):
                _verify_fail("pi Machin-formula cross-check mismatch")
        # Tight check: Machin at prec+10 digits, rounded back to prec,
        # must agree exactly — a 1-ulp tamper slips through the
        # 10^-(prec-2) tolerance above.
        if _dec_round(_pi_machin(CFG_PREC + 10), CFG_PREC) != v:
            _verify_fail("pi Machin recomputation (prec+10) mismatch")
        _check_digits_row(results, CFG_PREC, "pi")
        return ("Machin's formula (16·arctan(1/5) − 4·arctan(1/239)) "
                "agrees; recomputed at prec+10 agrees exactly")

    if name == "e":
        with _decimal_ctx(CFG_PREC):
            alt = Decimal(1).exp()
            if abs(v - alt) > Decimal(10) ** (-(CFG_PREC - 2)):
                _verify_fail("e Decimal.exp(1) cross-check mismatch")
        # Tight check: Decimal.exp(1) at prec+10 digits, rounded back
        # to prec, must agree exactly.
        with _decimal_ctx(CFG_PREC + 10):
            alt10 = Decimal(1).exp()
        if _dec_round(alt10, CFG_PREC) != v:
            _verify_fail("e Decimal.exp(1) recomputation (prec+10) mismatch")
        _check_digits_row(results, CFG_PREC, "e")
        return ("Decimal.exp(1) agrees; recomputed at prec+10 agrees "
                "exactly")

    if name == "dexp":
        x = _decimal_from_text(args[0])
        with _decimal_ctx(CFG_PREC):
            back = v.ln()
            if abs(back - x) > Decimal(10) ** (-(CFG_PREC - 2)) * max(
                    Decimal(1), abs(x)):
                _verify_fail("dexp ln(exp(x)) != x")
        # Tight check: recompute exp(x) at prec+10 digits (the inverse
        # check above cannot see a 1-ulp tamper: the rounded value
        # itself carries up to 0.5 ulp of error into ln).
        with _decimal_ctx(CFG_PREC + 10):
            alt10 = x.exp()
        if _dec_round(alt10, CFG_PREC) != v:
            _verify_fail("dexp Decimal.exp recomputation (prec+10) mismatch")
        _check_digits_row(results, CFG_PREC, "dexp")
        return ("ln(exp(x)) = x; recomputed at prec+10 agrees exactly")

    if name == "dln":
        x = _decimal_from_text(args[0])
        with _decimal_ctx(CFG_PREC):
            back = v.exp()
            if abs(back - x) > Decimal(10) ** (-(CFG_PREC - 2)) * max(
                    Decimal(1), abs(x)):
                _verify_fail("dln exp(ln(x)) != x")
        # Tight check: recompute ln(x) at prec+10 digits, for the same
        # reason as dexp (the inverse check cannot see a 1-ulp tamper).
        with _decimal_ctx(CFG_PREC + 10):
            alt10 = x.ln()
        if _dec_round(alt10, CFG_PREC) != v:
            _verify_fail("dln Decimal.ln recomputation (prec+10) mismatch")
        _check_digits_row(results, CFG_PREC, "dln")
        return ("exp(ln(x)) = x; recomputed at prec+10 agrees exactly")

    return None


def _results_big(results) -> bool:
    """True when the results are too large to cache (over ~1M digits
    total): serializing and re-parsing them costs more than
    recomputing, so the disk cache would be a net loss."""
    total = 0
    for _, v in results:
        if isinstance(v, int):
            total += _est_digits_from_bits(v)
        elif isinstance(v, (str, Fraction, Decimal)):
            total += len(str(v))
        if total > 1_000_000:
            return True
    return False


def _computed(name):
    """Wrap a cmd_* function: disk-cache lookup, then compute, then
    independent verification. The verified row is appended after
    verification; only results that passed verification are stored.
    On a cache hit the stored results are re-verified before use.
    Results over ~1M digits are not cached (see _results_big)."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            key = None
            if not CFG_NO_CACHE:
                key = _cache_key("result", name, args, CFG_PREC)
                hit = _cache_get(key)
                if hit is not None and _cache_entry_shape_valid(
                        name, args, hit):
                    # A corrupt entry is discarded and recomputed;
                    # the conversion is guarded so a cache failure
                    # can never propagate as a computation failure.
                    # (A cached result that FAILS verification still
                    # raises: only the entry's shape is forgiven.)
                    try:
                        results = _results_from_json(hit["results"])
                    except (ValueError, TypeError, KeyError):
                        results = None
                    if results is not None:
                        try:
                            method = verify_command(name, args, results)
                        except ValueError as e:
                            # A mathematical verification failure
                            # ("verification failed: ...") keeps
                            # raising; any other ValueError is
                            # structural (e.g. unpacking a short
                            # row) and the entry is discarded.
                            if str(e).startswith("verification failed:"):
                                raise
                            results = None
                        except (IndexError, TypeError, KeyError,
                                AttributeError, DecimalException):
                            # Structurally broken entry: discard and
                            # recompute instead of crashing. Decimal
                            # arithmetic errors (e.g. InvalidOperation
                            # from a non-finite cached value) belong
                            # here too; a mathematical "verification
                            # failed:" ValueError still raises above.
                            results = None
                        if results is not None:
                            if method is not None:
                                results = results + [("verified", method)]
                            return results
            results = fn(*args, **kwargs)
            method = verify_command(name, args, results)
            if method is not None:
                results = results + [("verified", method)]
            if (not CFG_NO_CACHE and key is not None
                    and not _results_big(results)):
                raw = results[:-1] if method is not None else results
                _cache_put(key, {"version": __version__,
                                 "cmd": name,
                                 "args": [str(a) for a in args],
                                 "prec": CFG_PREC,
                                 "results": _results_to_json(raw),
                                 "verified": method})
            return results
        return wrapper
    return deco


def cmd_bits(n: int):
    if n < 1:
        raise ValueError("bits: N must be >= 1")
    if n > 4 * CFG_MAX_DIGITS:
        # 2^N has ~0.301*N digits; beyond 4x the cap it cannot fit.
        raise ValueError(
            f"bits: 2^{n} has over {CFG_MAX_DIGITS} digits "
            "(raise the limit with --max-digits N or BIGCALC_MAX_DIGITS)")
    _check_output_digits(int(n * 0.30103) + 1, "bits")
    return [
        ("2^N", 1 << n),
        (f"unsigned max (2^{n} - 1)", (1 << n) - 1),
        (f"signed max (2^{n - 1} - 1)", (1 << (n - 1)) - 1),
        (f"signed min (-2^{n - 1})", -(1 << (n - 1))),
    ]


def cmd_pow(base: int, exp: int):
    if exp < 0:
        raise ValueError("pow: exponent must be >= 0 (integers only)")
    if exp > MAX_POW_EXP:
        raise ValueError(f"pow: exponent too large (max {MAX_POW_EXP})")
    if abs(base) > 1:
        # log10(|base|) via bit length is an over-estimate by < 0.31,
        # so this pre-check never rejects a result that would fit.
        est = int(exp * abs(base).bit_length() * 0.30103) + 1
        _check_output_digits(est, "pow")
    return [(f"{base}^{exp}", base ** exp)]


def cmd_fact(n: int):
    return [(f"{n}!", _fact_checked(n))]


def _comb_digits_est(n: int, k: int) -> int:
    """Estimated digit count of C(n, k) via lgamma. Returns a number
    above the cap when n is too large to convert to float."""
    if n > 10 ** 15:
        return CFG_MAX_DIGITS + 1
    v = (math.lgamma(n + 1) - math.lgamma(k + 1)
         - math.lgamma(n - k + 1)) / math.log(10)
    return int(v) + 1


def cmd_comb(n: int, k: int):
    if n < 0 or k < 0 or k > n:
        raise ValueError("comb: need 0 <= K <= N")
    _check_output_digits(_comb_digits_est(n, k), "comb")
    return [(f"C({n}, {k})", math.comb(n, k))]


def cmd_perm(n: int, k: int):
    if n < 0 or k < 0 or k > n:
        raise ValueError("perm: need 0 <= K <= N")
    if n > 10 ** 15:
        _check_output_digits(CFG_MAX_DIGITS + 1, "perm")
    else:
        v = (math.lgamma(n + 1) - math.lgamma(n - k + 1)) / math.log(10)
        _check_output_digits(int(v) + 1, "perm")
    return [(f"P({n}, {k})", math.perm(n, k))]


def cmd_gcd(a: int, b: int):
    return [(f"gcd({a}, {b})", math.gcd(a, b))]


def cmd_lcm(a: int, b: int):
    return [(f"lcm({a}, {b})", math.lcm(a, b))]


def cmd_modpow(base: int, exp: int, mod: int):
    if mod < 1:
        raise ValueError("modpow: mod must be >= 1")
    if exp < 0:
        raise ValueError("modpow: exponent must be >= 0 (integers only)")
    if exp > MAX_POW_EXP:
        raise ValueError(f"modpow: exponent too large (max {MAX_POW_EXP})")
    return [(f"{base}^{exp} mod {mod}", pow(base, exp, mod))]


# Miller-Rabin. Bases 2..41 (13 bases) are deterministic for
# n < 3,317,044,064,679,887,385,961,981; above that they are a strong
# probable-prime test (13 bases). The 13th base matters: with only
# the first 12 bases (2..37) the bound does not hold, e.g.
# 318665857834031151167461 is composite yet a strong pseudoprime to
# all 12 of them (its factors are 399165290221 * 798330580441).
_MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
_MR_DETERMINISTIC_LIMIT = 3317044064679887385961981


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    for p in _MR_BASES:
        if n % p == 0:
            return n == p
    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1
    jobs = _effective_jobs()
    if jobs > 1 and n.bit_length() >= PAR_ISPRIME_BITS and _POOL_DEPTH == 0:
        # 13 bases, split into `jobs` groups; every group must pass.
        groups = [[] for _ in range(jobs)]
        for i, a in enumerate(_MR_BASES):
            groups[i % jobs].append(a)
        tasks = [(n, d, r, tuple(g)) for g in groups if g]
        return all(_parallel_map(_mr_bases_worker, tasks, jobs))
    for a in _MR_BASES:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def cmd_isprime(n: int):
    prime = _is_prime(n)
    if n < _MR_DETERMINISTIC_LIMIT:
        method = "deterministic (Miller-Rabin, 13 bases)"
    else:
        method = "probable prime (Miller-Rabin, 13 bases)"
    return [
        ("result", "prime" if prime else "composite"),
        ("method", method),
    ]


def cmd_trail0(n: int):
    """Trailing zeros of n! (Legendre's formula), without computing n!."""
    if n < 0:
        raise ValueError("trail0: N must be >= 0")
    if n > MAX_FACT:
        raise ValueError(f"trail0: N too large (max {MAX_FACT})")
    total, d = 0, n
    while d:
        d //= 5
        total += d
    return [(f"trailing zeros of {n}!", total)]


# --- deferred computation (item 3, part 2) -----------------------------
# Digit counts and bit lengths are computed from logarithms when the
# estimate is exact, so the value is never materialized. The estimate
# is used ONLY when the fractional part of the logarithm is safely
# away from an integer (margin 1e-9); otherwise the value is
# materialized. Supported forms: constants, products, powers, and
# fact/comb/fib/catalan (via lgamma / Binet). Sums, differences,
# division and modulo have no usable logarithmic form and always
# materialize.
_LN2 = math.log(2)
_LN10 = math.log(10)
_LOG10_PHI = math.log10((1 + 5 ** 0.5) / 2)
_LOG10_SQRT5 = math.log10(5 ** 0.5)
_LOG2_PHI = math.log2((1 + 5 ** 0.5) / 2)
_LOG2_SQRT5 = math.log2(5 ** 0.5)


def _const_int(node):
    """The integer value of a Constant node, or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, int) \
            and not isinstance(node.value, bool):
        return node.value
    return None


def _ln_est(node):
    """ln(|value|) for an AST node, or None when no logarithmic form
    exists (or the value is 0)."""
    c = _const_int(node)
    if c is not None:
        return None if c == 0 else math.log(abs(c))
    if isinstance(node, ast.UnaryOp) and isinstance(
            node.op, (ast.USub, ast.UAdd)):
        return _ln_est(node.operand)
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Mult):
            a = _ln_est(node.left)
            b = _ln_est(node.right)
            return None if a is None or b is None else a + b
        if isinstance(node.op, ast.Pow):
            e = _const_int(node.right)
            if e is None or e < 0:
                return None
            if e == 0:
                return 0.0  # x^0 = 1
            b = _ln_est(node.left)
            return None if b is None else e * b
        return None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        name = node.func.id
        ints = [_const_int(a) for a in node.args]
        if any(v is None for v in ints):
            return None
        if name == "fact" and len(ints) == 1 and ints[0] >= 0:
            return math.lgamma(ints[0] + 1)
        if name == "comb" and len(ints) == 2:
            n, k = ints
            if 0 <= k <= n:
                return (math.lgamma(n + 1) - math.lgamma(k + 1)
                        - math.lgamma(n - k + 1))
            return None
        if name == "fib" and len(ints) == 1 and ints[0] >= 45:
            # Binet: F(n) = phi^n/sqrt(5) rounded; the psi^n correction
            # is below 1e-18 for n >= 45, so the log is exact here.
            return ints[0] * math.log((1 + 5 ** 0.5) / 2) - math.log(5 ** 0.5)
        if name == "catalan" and len(ints) == 1 and ints[0] >= 0:
            n = ints[0]
            return (math.lgamma(2 * n + 1) - 2 * math.lgamma(n + 1)
                    - math.log(n + 1))
        return None
    return None


def _digits_of(node) -> int | None:
    """Exact digit count of an AST node's value, or None when the
    logarithmic estimate is unavailable or ambiguous."""
    c = _const_int(node)
    if c is not None:
        return 1 if c == 0 else len(str(abs(c)))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        base = _const_int(node.left)
        exp = _const_int(node.right)
        if base == 0 and exp is not None and exp > 0:
            return 1  # 0^positive = 0
        if exp == 0:
            return 1  # x^0 = 1
    est = _ln_est(node)
    if est is None:
        return None
    log10v = est / _LN10
    frac = log10v - math.floor(log10v)
    if frac < 1e-9 or frac > 1 - 1e-9:
        return None  # too close to an integer boundary to trust
    return int(log10v) + 1


def _bitlen_of(node) -> int | None:
    """Exact bit length of an AST node's value, or None when the
    logarithmic estimate is unavailable or ambiguous."""
    c = _const_int(node)
    if c is not None:
        return 0 if c == 0 else abs(c).bit_length()
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
        base = _const_int(node.left)
        exp = _const_int(node.right)
        if base == 0 and exp is not None and exp > 0:
            return 0
        if exp == 0:
            return 1
    est = _ln_est(node)
    if est is None:
        return None
    log2v = est / _LN2
    frac = log2v - math.floor(log2v)
    if frac < 1e-9 or frac > 1 - 1e-9:
        return None
    return int(log2v) + 1


_NONNEG_CALLS = frozenset([
    "fact", "comb", "fib", "catalan", "primorial", "partition", "bell",
    "stirling1", "stirling2", "gcd", "lcm", "isqrt", "digits", "digitsum",
    "bitlen", "phi", "carmichael", "modpow", "modinv", "pell", "tonelli",
    "lucas", "trail0",
])


def _sign_of(node) -> int:
    """1 if the value is certainly >= 0, -1 if certainly <= 0,
    0 when the sign is unknown."""
    c = _const_int(node)
    if c is not None:
        return 1 if c >= 0 else -1
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        s = _sign_of(node.operand)
        return -s
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return _sign_of(node.operand)
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Add):
            a, b = _sign_of(node.left), _sign_of(node.right)
            if a == 1 and b == 1:
                return 1
            if a == -1 and b == -1:
                return -1
            return 0
        if isinstance(node.op, ast.Mult):
            a, b = _sign_of(node.left), _sign_of(node.right)
            if a == 0 or b == 0:
                return 0
            return 1 if a == b else -1
        if isinstance(node.op, ast.Pow):
            e = _const_int(node.right)
            if e is not None:
                if e == 0:
                    return 1
                if e % 2 == 0:
                    return 1
                return _sign_of(node.left)
            return 0
        return 0
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in _NONNEG_CALLS:
            return 1
        return 0
    return 0


def _parse_expr_ast(text: str):
    try:
        return ast.parse(text.replace("^", "**"), mode="eval").body
    except SyntaxError:
        return None


def _digits_of_text(text: str):
    node = _parse_expr_ast(text)
    return None if node is None else _digits_of(node)


def _bitlen_of_text(text: str):
    node = _parse_expr_ast(text)
    return None if node is None else _bitlen_of(node)


def _sign_of_text(text: str) -> int:
    node = _parse_expr_ast(text)
    return 0 if node is None else _sign_of(node)


def cmd_bitlen(text: str):
    """Bit length / bytes / standard widths a value fits in.
    The argument is an expression (e.g. 2^64-1). Deferred: when the
    value is certainly non-negative and a logarithmic bit-length
    estimate is exact, the value is never materialized."""
    bl = None
    if _sign_of_text(text) == 1:
        bl = _bitlen_of_text(text)
    if bl is None:
        value = cmd_expr(text)[0][1]
        if value < 0:
            # minimal signed width: -2^(w-1) <= value < 2^(w-1)
            bl = (-value - 1).bit_length() + 1
        else:
            bl = value.bit_length()
    by = (bl + 7) // 8
    fits = [w for w in (8, 16, 32, 64, 128, 256, 512, 1024) if bl <= w]
    fits_s = ", ".join(f"{w}-bit" for w in fits) if fits \
        else "none of 8/16/32/64/128/256/512/1024-bit"
    return [
        ("bit length", f"{bl} bit" if bl == 1 else f"{bl} bits"),
        ("bytes", f"{by} byte" if by == 1 else f"{by} bytes"),
        ("fits in", fits_s),
    ]


def _pollard_rho(n: int) -> int:
    if n % 2 == 0:
        return 2
    if n % 3 == 0:
        return 3
    jobs = _effective_jobs()
    if jobs > 1 and n >= PAR_FACTOR_N and _POOL_DEPTH == 0:
        # J rho searches with different fixed seeds in parallel; the
        # first factor found wins. Seeds are fixed, so the search is
        # reproducible; the final factorization is sorted anyway.
        tasks = [(n, 1000 + j, MAX_RHO_ITERS) for j in range(jobs)]
        found = _parallel_first(_rho_worker, tasks, jobs)
        if found is not None:
            return found
        # every seed failed: fall through to the serial search below
    iters = 0
    while True:
        c = random.randrange(1, n)
        x, y, d = 2, 2, 1
        while d == 1:
            iters += 1
            if iters > MAX_RHO_ITERS:
                raise ValueError(
                    "factor: Pollard's rho iteration limit reached "
                    f"(max {MAX_RHO_ITERS}); try a smaller factor or "
                    "a different method")
            x = (x * x + c) % n
            y = (y * y + c) % n
            y = (y * y + c) % n
            d = math.gcd(abs(x - y), n)
        if d != n:
            return d


def _factor_list(n: int, out: list):
    if n == 1:
        return
    if _is_prime(n):
        out.append(n)
        return
    d = _pollard_rho(n)
    _factor_list(d, out)
    _factor_list(n // d, out)


def _verify_groups(n: int, groups):
    """Verify a factorization: product equals n and every factor prime.
    Primality is checked with Miller-Rabin (13 bases) AND Baillie-PSW,
    the same standard as the factor command's own verification.
    Raises ValueError on failure; this is the shared check used by
    factor/phi/mobius/carmichael (item 1) and by the cache loader."""
    prod = 1
    for p, e in groups:
        if not _is_prime(p) or not _baillie_psw(p):
            raise ValueError(f"factor: internal error: non-prime factor {p}")
        prod *= p ** e
    if prod != n:
        raise ValueError("factor: internal error: "
                         "factors do not multiply to N")


def _group_factors(n: int):
    """n -> sorted list of (prime, exponent), verified (product + primality).

    The factorization is cached on disk keyed by (script version, n), so
    a later phi/mobius/carmichael on the same n reuses it (item 5,
    incremental). A cached entry that fails verification is discarded
    and the factorization is recomputed; a fresh result that fails
    verification raises instead of being returned."""
    if not CFG_NO_CACHE:
        entry = _cache_get(_cache_key("groups", n))
        if entry is not None:
            try:
                groups = [(p, e) for p, e in entry["groups"]]
                _verify_groups(n, groups)
                return groups
            except (ValueError, TypeError, KeyError):
                pass  # corrupt cache entry: recompute below
    facs = []
    _factor_list(n, facs)
    facs.sort()
    groups = []
    for p in facs:
        if groups and groups[-1][0] == p:
            groups[-1][1] += 1
        else:
            groups.append([p, 1])
    groups = [(p, e) for p, e in groups]
    _verify_groups(n, groups)
    if not CFG_NO_CACHE:
        _cache_put(_cache_key("groups", n),
                   {"version": __version__, "groups": groups})
    return groups


def _divisor_count(groups) -> int:
    total = 1
    for _, e in groups:
        total *= e + 1
    return total


def _divisor_sum(groups) -> int:
    total = 1
    for p, e in groups:
        total *= (p ** (e + 1) - 1) // (p - 1)
    return total


def _phi(groups) -> int:
    total = 1
    for p, e in groups:
        total *= (p - 1) * p ** (e - 1)
    return total


def cmd_factor(n: int):
    if n < 1:
        raise ValueError("factor: N must be >= 1")
    if n == 1:
        return [("factorization", "1"), ("divisors", 1),
                ("divisor sum", 1), ("phi", 1)]
    if n >= MAX_FACTOR:
        raise ValueError(f"factor: N too large (max {MAX_FACTOR})")
    groups = _group_factors(n)
    fac_s = " * ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in groups)
    return [
        ("factorization", fac_s),
        ("divisors", _divisor_count(groups)),
        ("divisor sum", _divisor_sum(groups)),
        ("phi", _phi(groups)),
    ]


def cmd_phi(n: int):
    return [(f"phi({n})", _phi_checked(n))]


def cmd_isqrt(n: int):
    if n < 0:
        raise ValueError("isqrt: N must be >= 0")
    r = math.isqrt(n)
    return [
        ("sqrt", r),
        ("exact", "yes" if r * r == n else "no"),
    ]


def _icbrt(n: int) -> int:
    if n < 0:
        return -_icbrt(-n)
    if n == 0:
        return 0
    x = 1 << ((n.bit_length() + 2) // 3)
    while True:
        y = (2 * x + n // (x * x)) // 3
        if y >= x:
            break
        x = y
    while x ** 3 > n:
        x -= 1
    while (x + 1) ** 3 <= n:
        x += 1
    return x


def cmd_icbrt(n: int):
    r = _icbrt(n)
    return [
        ("cbrt", r),
        ("exact", "yes" if r ** 3 == n else "no"),
    ]


def _fib_pair(k: int):
    if k == 0:
        return (0, 1)
    a, b = _fib_pair(k >> 1)
    c = a * ((b << 1) - a)
    d = a * a + b * b
    return (d, c + d) if k & 1 else (c, d)


def cmd_fib(n: int):
    return [(f"fib({n})", _fib_checked(n))]


def cmd_modinv(a: int, m: int):
    if m < 1:
        raise ValueError("modinv: mod must be >= 1")
    try:
        inv = pow(a, -1, m)
    except ValueError:
        raise ValueError(f"modinv: {a} has no inverse mod {m} (not coprime)")
    return [(f"{a}^-1 mod {m}", inv)]


def _egcd(a: int, b: int):
    if b == 0:
        return (a, 1, 0)
    g, x1, y1 = _egcd(b, a % b)
    return (g, y1, x1 - (a // b) * y1)


def cmd_egcd(a: int, b: int):
    g, x, y = _egcd(a, b)
    if g < 0:  # gcd is non-negative by definition; keep Ax + By = gcd
        g, x, y = -g, -x, -y
    return [
        ("gcd", g),
        ("x", x),
        ("y", y),
    ]


def cmd_digits(text: str):
    """Digit count of a value, without printing the value itself.
    Deferred: when a logarithmic estimate is exact, the value is never
    materialized (see _digits_of)."""
    d = _digits_of_text(text)
    if d is None:
        value = cmd_expr(text)[0][1]
        d = 1 if value == 0 else len(str(abs(value)))
    return [("digits", f"{d}")]


def cmd_digitsum(n: int):
    s = sum(int(ch) for ch in str(abs(n)))
    dr = 0 if n == 0 else 1 + (abs(n) - 1) % 9
    return [
        ("digit sum", s),
        ("digital root", dr),
    ]


_BASE_DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _to_base(n: int, b: int) -> str:
    if b < 2 or b > 36:
        raise ValueError("tobase: base must be 2..36")
    if n == 0:
        return "0"
    sign = "-" if n < 0 else ""
    n = abs(n)
    out = []
    while n:
        n, r = divmod(n, b)
        out.append(_BASE_DIGITS[r])
    return sign + "".join(reversed(out))


def cmd_tobase(n: int, b: int):
    return [(f"{n} in base {b}", _to_base(n, b))]


def cmd_frombase(s: str, b: int):
    if b < 2 or b > 36:
        raise ValueError("frombase: base must be 2..36")
    try:
        value = int(s, b)
    except ValueError:
        raise ValueError(f"frombase: {s!r} is not a valid base-{b} number")
    return [(f"{s} (base {b})", value)]


def cmd_catalan(n: int):
    return [(f"Catalan({n})", _catalan_checked(n))]


def _frac_out(f: Fraction):
    """Fraction -> plain int when integral, else 'p/q' string."""
    return f.numerator if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def _bernoulli_numbers(m: int):
    """Bernoulli numbers B_0..B_m as exact Fractions.

    Akiyama–Tanigawa algorithm. As published it yields the "second"
    Bernoulli numbers (B_1 = +1/2); we negate B_1 to use the standard
    modern convention (B_1 = -1/2). All other B_n agree.
    """
    A = [Fraction(0)] * (m + 1)
    out = []
    for n in range(m + 1):
        A[n] = Fraction(1, n + 1)
        for j in range(n, 0, -1):
            A[j - 1] = j * (A[j - 1] - A[j])
        out.append(A[0])
    if m >= 1:
        out[1] = -out[1]
    return out


def _bernoulli(n: int) -> Fraction:
    if n < 0:
        raise ValueError("bernoulli: N must be >= 0")
    if n > MAX_BERNOULLI:
        raise ValueError(f"bernoulli: N too large (max {MAX_BERNOULLI})")
    return _bernoulli_numbers(n)[n]


def cmd_bernoulli(n: int):
    return [(f"B_{n}", _frac_out(_bernoulli(n)))]


def _faulhaber(n: int, p: int) -> Fraction:
    """sum_{k=1}^n k^p, exact, via Bernoulli numbers (Faulhaber formula)."""
    if p < 0:
        raise ValueError("faulhaber: P must be >= 0")
    if p > MAX_FAULHABER_P:
        raise ValueError(f"faulhaber: P too large (max {MAX_FAULHABER_P})")
    if n < 0:
        raise ValueError("faulhaber: N must be >= 0")
    if n > MAX_FAULHABER_N:
        raise ValueError(f"faulhaber: N too large (max {MAX_FAULHABER_N})")
    B = _bernoulli_numbers(p)
    total = Fraction(0)
    for j in range(p + 1):
        term = math.comb(p + 1, j) * B[j] * n ** (p + 1 - j)
        total += -term if j % 2 == 1 else term
    return total / (p + 1)


def cmd_faulhaber(n: int, p: int):
    return [(f"sum k^{p} k=1..{n}", _frac_out(_faulhaber(n, p)))]


def _stirling2(n: int, k: int) -> int:
    """Stirling number of the second kind S(n, k), explicit formula."""
    if n < 0 or k < 0:
        raise ValueError("stirling2: N and K must be >= 0")
    if n > MAX_STIRLING2_N:
        raise ValueError(f"stirling2: N too large (max {MAX_STIRLING2_N})")
    if k > n:
        return 0
    if k == 0:
        return 1 if n == 0 else 0
    total = 0
    for j in range(k + 1):
        term = math.comb(k, j) * j ** n
        total += -term if (k - j) % 2 == 1 else term
    return total // math.factorial(k)


def cmd_stirling2(n: int, k: int):
    return [(f"S({n}, {k})", _stirling2(n, k))]


def _stirling1(n: int, k: int) -> int:
    """Signed Stirling number of the first kind s(n, k).

    s(n, k) = s(n-1, k-1) - (n-1) * s(n-1, k); these are the
    coefficients of the falling factorial x(x-1)...(x-n+1).
    """
    if n < 0 or k < 0:
        raise ValueError("stirling1: N and K must be >= 0")
    if n > MAX_STIRLING1_N:
        raise ValueError(f"stirling1: N too large (max {MAX_STIRLING1_N})")
    if k > n:
        return 0
    if n == 0:
        return 1
    prev = [0] * (n + 1)
    prev[0] = 1
    for m in range(1, n + 1):
        cur = [0] * (n + 1)
        for j in range(1, m + 1):
            cur[j] = prev[j - 1] - (m - 1) * prev[j]
        prev = cur
    return prev[k]


def cmd_stirling1(n: int, k: int):
    return [(f"s({n}, {k})", _stirling1(n, k))]


def _partition(n: int) -> int:
    """Partition number p(n) via Euler's pentagonal recurrence."""
    if n < 0:
        raise ValueError("partition: N must be >= 0")
    if n > MAX_PARTITION_N:
        raise ValueError(f"partition: N too large (max {MAX_PARTITION_N})")
    p = [0] * (n + 1)
    p[0] = 1
    for m in range(1, n + 1):
        total = 0
        k = 1
        while True:
            g1 = k * (3 * k - 1) // 2
            if g1 > m:
                break
            sign = 1 if k % 2 == 1 else -1
            total += sign * p[m - g1]
            g2 = k * (3 * k + 1) // 2
            if g2 <= m:
                total += sign * p[m - g2]
            k += 1
        p[m] = total
    return p[n]


def cmd_partition(n: int):
    return [(f"p({n})", _partition(n))]


def _bell(n: int) -> int:
    """Bell number B_n via the Bell (Aitken) triangle."""
    if n < 0:
        raise ValueError("bell: N must be >= 0")
    if n > MAX_BELL_N:
        raise ValueError(f"bell: N too large (max {MAX_BELL_N})")
    if n == 0:
        return 1
    prev = [1]
    for row in range(1, n + 1):
        cur = [prev[-1]]
        for k in range(1, row + 1):
            cur.append(cur[-1] + prev[k - 1])
        prev = cur
    return prev[0]


def cmd_bell(n: int):
    return [(f"Bell({n})", _bell(n))]


def _harmonic(n: int) -> Fraction:
    if n < 0:
        raise ValueError("harmonic: N must be >= 0")
    if n > MAX_HARMONIC_N:
        raise ValueError(f"harmonic: N too large (max {MAX_HARMONIC_N})")
    total = Fraction(0)
    for k in range(1, n + 1):
        total += Fraction(1, k)
    return total


def cmd_harmonic(n: int):
    return [(f"H_{n}", _frac_out(_harmonic(n)))]


def _mobius(n: int) -> int:
    if n < 1:
        raise ValueError("mobius: N must be >= 1")
    if n >= MAX_FACTOR:
        raise ValueError(f"mobius: N too large (max {MAX_FACTOR})")
    if n == 1:
        return 1
    groups = _group_factors(n)
    for _, e in groups:
        if e >= 2:
            return 0
    return -1 if len(groups) % 2 == 1 else 1


def cmd_mobius(n: int):
    return [(f"mu({n})", _mobius(n))]


def _sieve(n: int):
    """Primes <= n (bytearray sieve of Eratosthenes)."""
    if n < 2:
        return []
    sieve = bytearray(b"\x01") * (n + 1)
    sieve[0] = sieve[1] = 0
    for i in range(2, math.isqrt(n) + 1):
        if sieve[i]:
            sieve[i * i:n + 1:i] = b"\x00" * ((n - i * i) // i + 1)
    return [i for i, is_p in enumerate(sieve) if is_p]


def _product_tree(nums):
    """Product of a list of ints via pairwise multiplication."""
    nums = list(nums)
    if not nums:
        return 1
    while len(nums) > 1:
        nxt = []
        for i in range(0, len(nums) - 1, 2):
            nxt.append(nums[i] * nums[i + 1])
        if len(nums) % 2 == 1:
            nxt.append(nums[-1])
        nums = nxt
    return nums[0]


def _primorial(n: int) -> int:
    if n < 0:
        raise ValueError("primorial: N must be >= 0")
    if n > MAX_PRIMORIAL_N:
        raise ValueError(f"primorial: N too large (max {MAX_PRIMORIAL_N})")
    return _product_tree(_sieve(n))


def cmd_primorial(n: int):
    return [(f"{n}#", _primorial(n))]


def _legendre(a: int, p: int) -> int:
    if p < 2:
        raise ValueError("legendre: P must be >= 2")
    if not _is_prime(p):
        raise ValueError("legendre: P must be prime")
    a %= p
    if a == 0:
        return 0
    if p == 2:
        return 1
    return 1 if pow(a, (p - 1) // 2, p) == 1 else -1


def cmd_legendre(a: int, p: int):
    return [(f"({a}/{p})", _legendre(a, p))]


def _jacobi(a: int, n: int) -> int:
    """Jacobi symbol (a/n) for odd positive n, via quadratic reciprocity."""
    if n <= 0 or n % 2 == 0:
        raise ValueError("jacobi: N must be odd and positive")
    a %= n
    result = 1
    while a != 0:
        while a % 2 == 0:
            a //= 2
            r = n % 8
            if r == 3 or r == 5:
                result = -result
        a, n = n, a
        if a % 4 == 3 and n % 4 == 3:
            result = -result
        a %= n
    return result if n == 1 else 0


def cmd_jacobi(a: int, n: int):
    return [(f"({a}/{n})", _jacobi(a, n))]


def _pell_minimal(D: int):
    """Minimal positive solution (x, y) of x^2 - D*y^2 = 1, found by
    scanning the convergents of sqrt(D) in order and taking the first
    that satisfies the equation. This does not use _pell's
    period-parity index rule: it tests each convergent directly, so
    it is an independent check of minimality (a larger solution, or
    a negative one, is not the first convergent that works)."""
    a0 = math.isqrt(D)
    if a0 * a0 == D:
        raise ValueError("pell: D must not be a perfect square")
    m, d, a = 0, 1, a0
    period = []
    while True:
        m = d * a - m
        d = (D - m * m) // d
        a = (a0 + m) // d
        period.append(a)
        if a == 2 * a0:
            break
    l = len(period)
    p_prev2, p_prev1 = 0, 1
    q_prev2, q_prev1 = 1, 0
    # The minimal solution is the convergent at index l-1 (l even)
    # or 2l-1 (l odd); scanning past 2l means something is wrong.
    for k in range(2 * l + 1):
        t = a0 if k == 0 else period[(k - 1) % l]
        p = t * p_prev1 + p_prev2
        q = t * q_prev1 + q_prev2
        p_prev2, p_prev1 = p_prev1, p
        q_prev2, q_prev1 = q_prev1, q
        if p * p - D * q * q == 1:
            return p, q
    raise ValueError("pell: no solution found among the convergents")


def _pell(D: int):
    """Minimal positive solution (x, y) of x^2 - D*y^2 = 1.

    From the continued fraction of sqrt(D): if the period length is
    even, the solution is the convergent p_{l-1}/q_{l-1}; if odd,
    it is p_{2l-1}/q_{2l-1} (period repeated).
    """
    if D < 2:
        raise ValueError("pell: D must be >= 2")
    if D >= MAX_PELL_D:
        raise ValueError(f"pell: D too large (max {MAX_PELL_D})")
    a0 = math.isqrt(D)
    if a0 * a0 == D:
        raise ValueError("pell: D must not be a perfect square")
    m, d, a = 0, 1, a0
    period = []
    while True:
        m = d * a - m
        d = (D - m * m) // d
        a = (a0 + m) // d
        period.append(a)
        if a == 2 * a0:
            break
    if len(period) % 2 == 0:
        terms = [a0] + period[:-1]
    else:
        terms = [a0] + period + period[:-1]
    p_prev2, p_prev1 = 0, 1
    q_prev2, q_prev1 = 1, 0
    for t in terms:
        p = t * p_prev1 + p_prev2
        q = t * q_prev1 + q_prev2
        p_prev2, p_prev1 = p_prev1, p
        q_prev2, q_prev1 = q_prev1, q
    return p_prev1, q_prev1


def cmd_pell(D: int):
    x, y = _pell(D)
    return [
        ("x", x),
        ("y", y),
    ]


def _tonelli(n: int, p: int):
    """Smallest x with x^2 = n (mod p), or None if no solution.

    Tonelli-Shanks; p must be an odd prime.
    """
    if p < 3:
        raise ValueError("tonelli: P must be an odd prime")
    if not _is_prime(p):
        raise ValueError("tonelli: P must be prime")
    n %= p
    if n == 0:
        return 0
    if pow(n, (p - 1) // 2, p) != 1:
        return None
    if p % 4 == 3:
        x = pow(n, (p + 1) // 4, p)
    else:
        q = p - 1
        s = 0
        while q % 2 == 0:
            q //= 2
            s += 1
        z = 2
        while pow(z, (p - 1) // 2, p) != p - 1:
            z += 1
        c = pow(z, q, p)
        x = pow(n, (q + 1) // 2, p)
        t = pow(n, q, p)
        m = s
        while t != 1:
            i = 1
            t2 = (t * t) % p
            while i < m:
                if t2 == 1:
                    break
                t2 = (t2 * t2) % p
                i += 1
            b = pow(c, 1 << (m - i - 1), p)
            x = (x * b) % p
            c = (b * b) % p
            t = (t * c) % p
            m = i
    return min(x, p - x)


def cmd_tonelli(n: int, p: int):
    x = _tonelli(n, p)
    return [(f"x^2 = {n} (mod {p})", x if x is not None else "no solution")]


def _lucas(n: int, k: int, p: int) -> int:
    """C(n, k) mod p via Lucas' theorem (p prime)."""
    if n < 0 or k < 0:
        raise ValueError("lucas: N and K must be >= 0")
    if p < 2:
        raise ValueError("lucas: P must be >= 2")
    if p > MAX_LUCAS_P:
        raise ValueError(f"lucas: P too large (max {MAX_LUCAS_P})")
    if not _is_prime(p):
        raise ValueError("lucas: P must be prime")
    if k > n:
        return 0
    result = 1
    while n > 0 or k > 0:
        ni, ki = n % p, k % p
        if ki > ni:
            return 0
        result = (result * math.comb(ni, ki)) % p
        n //= p
        k //= p
    return result


def cmd_lucas(n: int, k: int, p: int):
    return [(f"C({n}, {k}) mod {p}", _lucas(n, k, p))]


def _carmichael_num(n: int) -> int:
    """Carmichael function lambda(n) from the prime factorization."""
    if n < 1:
        raise ValueError("carmichael: N must be >= 1")
    if n >= MAX_FACTOR:
        raise ValueError(f"carmichael: N too large (max {MAX_FACTOR})")
    if n == 1:
        return 1
    lam = 1
    for p, e in _group_factors(n):
        if p == 2 and e >= 3:
            cur = 1 << (e - 2)
        else:
            cur = (p - 1) * p ** (e - 1)
        lam = lam * cur // math.gcd(lam, cur)
    return lam


def cmd_carmichael(n: int):
    return [(f"lambda({n})", _carmichael_num(n))]


def _fact_checked(n: int) -> int:
    if n < 0:
        raise ValueError("fact: N must be >= 0")
    if n > MAX_FACT:
        raise ValueError(f"fact: N too large (max {MAX_FACT})")
    _check_output_digits(_digits_lgamma(n), "fact")
    return _fact_parallel(n)


def _fibpair_entry(entry):
    """(f, g) from a cached fibpair entry, or None when the entry is
    missing keys or holds non-integer values. A corrupt fibpair entry
    is discarded (the pair is recomputed), never a failure."""
    if not isinstance(entry, dict):
        return None
    try:
        f, g = entry["f"], entry["g"]
    except (KeyError, TypeError):
        return None
    if type(f) is not int or type(g) is not int:
        return None
    return (f, g)


def _fib_pair_cached(n: int):
    """(F(n), F(n+1)) with pair reuse (incremental computation).

    The pair is cached on disk keyed by (script version, n). A cached
    pair for n-1 gives this pair with one addition, and a cached pair
    for n+1 gives it with one subtraction, so fib(n+1) after fib(n)
    never recomputes. Safety net: every F(n) returned through
    _fib_checked is still verified by the @_computed wrapper (mod
    97/89/101), so a stale or wrong cached pair cannot produce a
    wrong printed answer."""
    if not CFG_NO_CACHE:
        pair = _fibpair_entry(_cache_get(_cache_key("fibpair", n)))
        if pair is not None:
            return pair
        if n >= 1:
            prev = _fibpair_entry(_cache_get(_cache_key("fibpair", n - 1)))
            if prev is not None:
                a, b = prev
                pair = (b, a + b)
                _cache_put(_cache_key("fibpair", n),
                           {"version": __version__, "f": pair[0],
                            "g": pair[1]})
                return pair
        nxt = _fibpair_entry(_cache_get(_cache_key("fibpair", n + 1)))
        if nxt is not None:
            a, b = nxt
            pair = (b - a, a)
            _cache_put(_cache_key("fibpair", n),
                       {"version": __version__, "f": pair[0], "g": pair[1]})
            return pair
    pair = _fib_pair(n)
    if not CFG_NO_CACHE:
        _cache_put(_cache_key("fibpair", n),
                   {"version": __version__, "f": pair[0], "g": pair[1]})
    return pair


def _fib_checked(n: int) -> int:
    if n < 0:
        raise ValueError("fib: N must be >= 0")
    if n > MAX_FIB:
        raise ValueError(f"fib: N too large (max {MAX_FIB})")
    if n >= 2:
        # Binet: F(n) ~ phi^n / sqrt(5); the digit estimate is exact
        # except in the astronomically unlikely near-integer case, and
        # the post-check in main() catches any over-estimate anyway.
        est = int(n * 0.20898764024997873 - 0.3494850021680094) + 1
        _check_output_digits(est, "fib")
    return _fib_pair_cached(n)[0]


def _catalan_checked(n: int) -> int:
    if n < 0:
        raise ValueError("catalan: N must be >= 0")
    if n > MAX_CATALAN:
        raise ValueError(f"catalan: N too large (max {MAX_CATALAN})")
    if n >= 1:
        est = int((math.lgamma(2 * n + 1) - 2 * math.lgamma(n + 1)
                   - math.log10(n + 1)) / math.log(10)) + 1
        _check_output_digits(est, "catalan")
    return math.comb(2 * n, n) // (n + 1)


def _phi_checked(n: int) -> int:
    if n < 1:
        raise ValueError("phi: N must be >= 1")
    if n >= MAX_FACTOR:
        raise ValueError(f"phi: N too large (max {MAX_FACTOR})")
    return _phi(_group_factors(n)) if n > 1 else 1


ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow)
ALLOWED_FUNCS = {
    "fact": _fact_checked,
    "comb": math.comb,
    "perm": math.perm,
    "gcd": math.gcd,
    "lcm": math.lcm,
    "modpow": lambda a, b, m: pow(a, b, m),
    "fib": _fib_checked,
    "isqrt": math.isqrt,
    "icbrt": _icbrt,
    "catalan": _catalan_checked,
    "digitsum": lambda n: sum(int(ch) for ch in str(abs(n))),
    "digits": lambda n: 1 if n == 0 else len(str(abs(n))),
    "phi": _phi_checked,
    "stirling2": lambda n, k: _stirling2(n, k),
    "stirling1": lambda n, k: _stirling1(n, k),
    "partition": _partition,
    "bell": _bell,
    "mobius": _mobius,
    "primorial": _primorial,
    "legendre": lambda a, p: _legendre(a, p),
    "jacobi": lambda a, n: _jacobi(a, n),
    "carmichael": _carmichael_num,
    "lucas": lambda n, k, p: _lucas(n, k, p),
}


def eval_node(node, depth=0):
    if depth > MAX_EXPR_DEPTH:
        raise ValueError(
            f"expression too deeply nested (max {MAX_EXPR_DEPTH})")
    if isinstance(node, ast.Expression):
        return eval_node(node.body, depth + 1)
    if isinstance(node, ast.Constant) and isinstance(node.value, int) \
            and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = eval_node(node.operand, depth + 1)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and isinstance(node.op, ALLOWED_BINOPS):
        a, b = eval_node(node.left, depth + 1), eval_node(node.right, depth + 1)
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.Mult):
            return a * b
        if isinstance(node.op, ast.FloorDiv):
            if b == 0:
                raise ValueError("division by zero")
            return a // b
        if isinstance(node.op, ast.Mod):
            if b == 0:
                raise ValueError("division by zero")
            return a % b
        if isinstance(node.op, ast.Pow):
            if b < 0:
                raise ValueError("negative exponent not supported (integers only)")
            if b > MAX_POW_EXP:
                raise ValueError(f"pow: exponent too large (max {MAX_POW_EXP})")
            if abs(a) > 1:
                # bit-length estimate over-approximates log10(|a|), so
                # this rejects only results that cannot fit the cap.
                est = int(b * abs(a).bit_length() * 0.30103) + 1
                _check_output_digits(est, "pow")
            return a ** b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ALLOWED_FUNCS and not node.keywords:
        args = [eval_node(a, depth + 1) for a in node.args]
        try:
            return ALLOWED_FUNCS[node.func.id](*args)
        except TypeError:
            # Wrong argument count (all args here are ints, so a
            # TypeError from the call is an arity mismatch). Report it
            # as a clean error instead of leaking a traceback.
            raise ValueError(
                f"{node.func.id}: wrong number of arguments "
                f"({len(args)} given)")
    raise ValueError("unsupported expression")


def cmd_expr(text: str):
    text = text.strip()
    if len(text) > MAX_EXPR_LEN:
        raise ValueError(
            f"expression too long (max {MAX_EXPR_LEN} characters)")
    text = text.replace("^", "**")  # ^ is power, like **
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"bad expression: {e}")
    return [(text, eval_node(tree))]


def _eval_int(text: str) -> int:
    return cmd_expr(text)[0][1]


def _split_top_commas(s: str):
    parts, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def _call_args(t: str, name: str, count: int):
    """Match name(a, b, ...) and evaluate each argument as an expression."""
    m = re.fullmatch(rf"{name}\((.+)\)", t, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    parts = _split_top_commas(m.group(1))
    if len(parts) != count:
        return None
    return [_eval_int(p) for p in parts]


def smart(text: str):
    """Route a bare input to the right calculation: 128 -> bits, 100! -> fact,
    C(100,50) -> comb, P(100,5) -> perm, named forms like gcd(12,18) /
    factor(2^64-1) / fib(100) by name, anything else -> expression.
    Arguments of named forms are expressions themselves."""
    t = text.strip()
    if re.fullmatch(r"\d+", t):
        return cmd_bits(int(t))
    m = re.fullmatch(r"(\d+)!", t)
    if m:
        return cmd_fact(int(m.group(1)))
    m = re.fullmatch(r"[Cc]\(\s*(\d+)\s*,\s*(\d+)\s*\)", t)
    if m:
        return cmd_comb(int(m.group(1)), int(m.group(2)))
    m = re.fullmatch(r"[Pp]\(\s*(\d+)\s*,\s*(\d+)\s*\)", t)
    if m:
        return cmd_perm(int(m.group(1)), int(m.group(2)))
    if t.lower() == "pi":
        return cmd_pi()
    if t.lower() == "e":
        return cmd_e()
    if t.lower() == "version":
        return [("version", __version__)]
    for name, fn, count in (
        ("gcd", cmd_gcd, 2), ("lcm", cmd_lcm, 2),
        ("modpow", cmd_modpow, 3), ("egcd", cmd_egcd, 2),
        ("modinv", cmd_modinv, 2), ("tobase", cmd_tobase, 2),
        ("faulhaber", cmd_faulhaber, 2), ("stirling2", cmd_stirling2, 2),
        ("stirling1", cmd_stirling1, 2), ("legendre", cmd_legendre, 2),
        ("jacobi", cmd_jacobi, 2), ("tonelli", cmd_tonelli, 2),
        ("lucas", cmd_lucas, 3), ("frac", cmd_frac, 2),
    ):
        args = _call_args(t, name, count)
        if args is not None:
            return fn(*args)
    for name, fn in (
        ("isprime", cmd_isprime), ("trail0", cmd_trail0),
        ("trailing0", cmd_trail0), ("factor", cmd_factor),
        ("fact", cmd_fact),
        ("phi", cmd_phi), ("isqrt", cmd_isqrt), ("icbrt", cmd_icbrt),
        ("fib", cmd_fib), ("digitsum", cmd_digitsum),
        ("catalan", cmd_catalan), ("bernoulli", cmd_bernoulli),
        ("partition", cmd_partition), ("bell", cmd_bell),
        ("harmonic", cmd_harmonic), ("mobius", cmd_mobius),
        ("primorial", cmd_primorial), ("pell", cmd_pell),
        ("carmichael", cmd_carmichael),
    ):
        args = _call_args(t, name, 1)
        if args is not None:
            return fn(*args)
    m = re.fullmatch(r"[Bb]itlen\((.+)\)", t)
    if m:
        return cmd_bitlen(m.group(1))
    m = re.fullmatch(r"[Dd]igits\((.+)\)", t)
    if m:
        return cmd_digits(m.group(1))
    m = re.fullmatch(r"[Ff]rombase\(\s*[\"']?([0-9A-Za-z]+)[\"']?\s*,\s*(\d+)\s*\)", t)
    if m:
        return cmd_frombase(m.group(1), int(m.group(2)))
    for name, fn in (("dsqrt", cmd_dsqrt), ("dexp", cmd_dexp),
                     ("dln", cmd_dln)):
        m = re.fullmatch(rf"{name}\((.+)\)", t, re.IGNORECASE | re.DOTALL)
        if m:
            return fn(m.group(1).strip())
    for name, fn in (("radd", cmd_radd), ("rsub", cmd_rsub),
                     ("rmul", cmd_rmul), ("rdiv", cmd_rdiv)):
        m = re.fullmatch(rf"{name}\((.+)\)", t, re.IGNORECASE | re.DOTALL)
        if m:
            parts = _split_top_commas(m.group(1))
            if len(parts) == 2:
                return fn(parts[0].strip(), parts[1].strip())
    return cmd_expr(t)


def _need_args(cmd: str, usage: str, a: list, count: int):
    if len(a) != count:
        raise ValueError(f"{cmd}: usage: {usage}")


def run_explicit(rest):
    # Numeric arguments are expressions themselves (e.g. factor 2^64-1).
    cmd, a = rest[0], rest[1:]
    if cmd == "bits":
        _need_args(cmd, "bits <N>", a, 1)
        return cmd_bits(_eval_int(a[0]))
    if cmd == "pow":
        _need_args(cmd, "pow <base> <exp>", a, 2)
        return cmd_pow(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "fact":
        _need_args(cmd, "fact <N>", a, 1)
        return cmd_fact(_eval_int(a[0]))
    if cmd == "comb":
        _need_args(cmd, "comb <N> <K>", a, 2)
        return cmd_comb(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "perm":
        _need_args(cmd, "perm <N> <K>", a, 2)
        return cmd_perm(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "gcd":
        _need_args(cmd, "gcd <A> <B>", a, 2)
        return cmd_gcd(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "lcm":
        _need_args(cmd, "lcm <A> <B>", a, 2)
        return cmd_lcm(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "modpow":
        _need_args(cmd, "modpow <base> <exp> <mod>", a, 3)
        return cmd_modpow(_eval_int(a[0]), _eval_int(a[1]), _eval_int(a[2]))
    if cmd == "isprime":
        _need_args(cmd, "isprime <N>", a, 1)
        return cmd_isprime(_eval_int(a[0]))
    if cmd == "trail0":
        _need_args(cmd, "trail0 <N>", a, 1)
        return cmd_trail0(_eval_int(a[0]))
    if cmd == "bitlen":
        if not a:
            raise ValueError('bitlen: usage: bitlen "<expression>"')
        return cmd_bitlen(" ".join(a))
    if cmd == "factor":
        _need_args(cmd, "factor <N>", a, 1)
        return cmd_factor(_eval_int(a[0]))
    if cmd == "phi":
        _need_args(cmd, "phi <N>", a, 1)
        return cmd_phi(_eval_int(a[0]))
    if cmd == "isqrt":
        _need_args(cmd, "isqrt <N>", a, 1)
        return cmd_isqrt(_eval_int(a[0]))
    if cmd == "icbrt":
        _need_args(cmd, "icbrt <N>", a, 1)
        return cmd_icbrt(_eval_int(a[0]))
    if cmd == "fib":
        _need_args(cmd, "fib <N>", a, 1)
        return cmd_fib(_eval_int(a[0]))
    if cmd == "modinv":
        _need_args(cmd, "modinv <A> <M>", a, 2)
        return cmd_modinv(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "egcd":
        _need_args(cmd, "egcd <A> <B>", a, 2)
        return cmd_egcd(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "digits":
        if not a:
            raise ValueError('digits: usage: digits "<expression>"')
        return cmd_digits(" ".join(a))
    if cmd == "digitsum":
        _need_args(cmd, "digitsum <N>", a, 1)
        return cmd_digitsum(_eval_int(a[0]))
    if cmd == "tobase":
        _need_args(cmd, "tobase <N> <base>", a, 2)
        return cmd_tobase(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "frombase":
        _need_args(cmd, "frombase <digits> <base>", a, 2)
        return cmd_frombase(a[0], _eval_int(a[1]))
    if cmd == "catalan":
        _need_args(cmd, "catalan <N>", a, 1)
        return cmd_catalan(_eval_int(a[0]))
    if cmd == "bernoulli":
        _need_args(cmd, "bernoulli <N>", a, 1)
        return cmd_bernoulli(_eval_int(a[0]))
    if cmd == "faulhaber":
        _need_args(cmd, "faulhaber <N> <P>", a, 2)
        return cmd_faulhaber(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "stirling2":
        _need_args(cmd, "stirling2 <N> <K>", a, 2)
        return cmd_stirling2(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "stirling1":
        _need_args(cmd, "stirling1 <N> <K>", a, 2)
        return cmd_stirling1(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "partition":
        _need_args(cmd, "partition <N>", a, 1)
        return cmd_partition(_eval_int(a[0]))
    if cmd == "bell":
        _need_args(cmd, "bell <N>", a, 1)
        return cmd_bell(_eval_int(a[0]))
    if cmd == "harmonic":
        _need_args(cmd, "harmonic <N>", a, 1)
        return cmd_harmonic(_eval_int(a[0]))
    if cmd == "mobius":
        _need_args(cmd, "mobius <N>", a, 1)
        return cmd_mobius(_eval_int(a[0]))
    if cmd == "primorial":
        _need_args(cmd, "primorial <N>", a, 1)
        return cmd_primorial(_eval_int(a[0]))
    if cmd == "legendre":
        _need_args(cmd, "legendre <A> <P>", a, 2)
        return cmd_legendre(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "jacobi":
        _need_args(cmd, "jacobi <A> <N>", a, 2)
        return cmd_jacobi(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "pell":
        _need_args(cmd, "pell <D>", a, 1)
        return cmd_pell(_eval_int(a[0]))
    if cmd == "tonelli":
        _need_args(cmd, "tonelli <N> <P>", a, 2)
        return cmd_tonelli(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "lucas":
        _need_args(cmd, "lucas <N> <K> <P>", a, 3)
        return cmd_lucas(_eval_int(a[0]), _eval_int(a[1]), _eval_int(a[2]))
    if cmd == "carmichael":
        _need_args(cmd, "carmichael <N>", a, 1)
        return cmd_carmichael(_eval_int(a[0]))
    if cmd == "frac":
        _need_args(cmd, "frac <num> <den>", a, 2)
        return cmd_frac(_eval_int(a[0]), _eval_int(a[1]))
    if cmd == "radd":
        _need_args(cmd, "radd <f1> <f2>", a, 2)
        return cmd_radd(a[0], a[1])
    if cmd == "rsub":
        _need_args(cmd, "rsub <f1> <f2>", a, 2)
        return cmd_rsub(a[0], a[1])
    if cmd == "rmul":
        _need_args(cmd, "rmul <f1> <f2>", a, 2)
        return cmd_rmul(a[0], a[1])
    if cmd == "rdiv":
        _need_args(cmd, "rdiv <f1> <f2>", a, 2)
        return cmd_rdiv(a[0], a[1])
    if cmd == "dsqrt":
        _need_args(cmd, "dsqrt <N>", a, 1)
        return cmd_dsqrt(a[0])
    if cmd == "pi":
        return cmd_pi()
    if cmd == "e":
        return cmd_e()
    if cmd == "dexp":
        _need_args(cmd, "dexp <x>", a, 1)
        return cmd_dexp(a[0])
    if cmd == "dln":
        _need_args(cmd, "dln <x>", a, 1)
        return cmd_dln(a[0])
    if cmd == "version":
        return [("version", __version__)]
    if cmd == "expr":
        if not a:
            raise ValueError('expr: usage: expr "<expression>"')
        return cmd_expr(" ".join(a))
    raise ValueError(f"unknown command: {cmd}")


# --- apply the @_computed wrapper (cache + verification) --------------
# Every cmd_* function goes through it. This runs after all cmd_* are
# defined, so the wrappers see the final implementations, and smart()
# / run_explicit() call the wrapped versions from here on.
_CMD_FUNCTIONS = (
    "bits", "pow", "fact", "comb", "perm", "gcd", "lcm", "modpow",
    "isprime", "trail0", "bitlen", "factor", "phi", "isqrt", "icbrt",
    "fib", "modinv", "egcd", "digits", "digitsum", "tobase", "frombase",
    "catalan", "bernoulli", "faulhaber", "stirling2", "stirling1",
    "partition", "bell", "harmonic", "mobius", "primorial", "legendre",
    "jacobi", "pell", "tonelli", "lucas", "carmichael", "expr",
    "frac", "radd", "rsub", "rmul", "rdiv", "dsqrt", "pi", "e",
    "dexp", "dln",
)
for _name in _CMD_FUNCTIONS:
    globals()["cmd_" + _name] = _computed(_name)(globals()["cmd_" + _name])
del _name


# --- run receipts (item 5) ---------------------------------------------
# A receipt records the command, its arguments, the script version, the
# Python version and a SHA-256 hash of the full core result (verified
# and stats rows excluded, so the hash is stable). --check-receipt
# re-runs the recorded command and reports match/mismatch.


def _result_text(results) -> str:
    """Canonical text of the core results, used for the receipt hash."""
    return "\n".join(f"{label} = {v}" for label, v in results)


def _result_hash(results) -> str:
    return hashlib.sha256(_result_text(results).encode("utf-8")).hexdigest()


def _preview(v, limit=60) -> str:
    s = str(v)
    return s if len(s) <= limit else s[:40] + "..." + s[-20:]


def _write_receipt(path, rest, results):
    receipt = {
        "tool": "bigcalc",
        "version": __version__,
        "python": sys.version.split()[0],
        "argv": rest,
        "prec": CFG_PREC,
        "results_hash": _result_hash(results),
        "preview": {label: _preview(v) for label, v in results},
    }
    with open(path, "w") as f:
        json.dump(receipt, f, indent=2)
    return receipt


def _run_check_receipt(path):
    try:
        with open(path) as f:
            receipt = json.load(f)
    except (OSError, ValueError) as e:
        print(f"error: cannot read receipt {path}: {e}", file=sys.stderr)
        return 2
    global CFG_PREC
    prec = receipt.get("prec", DEFAULT_PREC)
    if isinstance(prec, int) and 1 <= prec <= MAX_PREC:
        CFG_PREC = prec
    argv = receipt.get("argv")
    if not isinstance(argv, list) or not argv:
        print("error: receipt has no command (argv)", file=sys.stderr)
        return 2
    if receipt.get("version") != __version__:
        print(f"note: receipt was written by bigcalc "
              f"{receipt.get('version')}, current version is {__version__}",
              file=sys.stderr)
    _install_timeout()
    try:
        if argv[0] in SUBCOMMANDS:
            results = run_explicit(argv)
        else:
            results = smart(" ".join(argv))
    except ValueError as e:
        _cancel_timeout()
        print(f"error: re-run failed: {e}", file=sys.stderr)
        return 1
    _cancel_timeout()
    core = [r for r in results if r[0] != "verified"]
    actual = _result_hash(core)
    expected = receipt.get("results_hash")
    print(f"receipt: {' '.join(argv)}")
    print(f"receipt: expected {expected}")
    print(f"receipt: actual   {actual}")
    if actual == expected:
        print("receipt: MATCH")
        return 0
    print("receipt: MISMATCH")
    print(f"receipt: expected preview: {receipt.get('preview')}")
    actual_preview = {label: _preview(v) for label, v in core}
    print(f"receipt: actual preview:   {actual_preview}")
    return 1


def main(argv=None):
    global CFG_TIMEOUT, CFG_MAX_DIGITS, CFG_PREC, CFG_JOBS, CFG_SERIAL
    global CFG_VERIFY_EXTRA, CFG_STATS, CFG_NO_CACHE
    args = list(sys.argv[1:] if argv is None else argv)
    full, out, rest = False, None, []
    receipt_path = None
    check_path = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--full":
            full = True
        elif a == "--out":
            i += 1
            if i >= len(args):
                print("error: --out needs a file", file=sys.stderr)
                return 2
            out = args[i]
        elif a == "--verify":
            CFG_VERIFY_EXTRA = True
        elif a == "--stats":
            CFG_STATS = True
        elif a == "--serial":
            CFG_SERIAL = True
        elif a == "--no-cache":
            CFG_NO_CACHE = True
        elif a == "--clear-cache":
            _cache_clear()
            print("cache cleared")
            return 0
        elif a == "--version":
            print(f"bigcalc {__version__}")
            return 0
        elif a in ("--jobs", "--timeout", "--max-digits", "--prec",
                   "--receipt", "--check-receipt"):
            i += 1
            if i >= len(args):
                print(f"error: {a} needs a value", file=sys.stderr)
                return 2
            val = args[i]
            try:
                if a == "--jobs":
                    CFG_JOBS = int(val)
                    if CFG_JOBS < 1:
                        raise ValueError
                elif a == "--timeout":
                    CFG_TIMEOUT = float(val)
                    if CFG_TIMEOUT <= 0:
                        raise ValueError
                elif a == "--max-digits":
                    CFG_MAX_DIGITS = int(val)
                    if CFG_MAX_DIGITS < 1:
                        raise ValueError
                elif a == "--prec":
                    CFG_PREC = int(val)
                    if not (1 <= CFG_PREC <= MAX_PREC):
                        raise ValueError
                elif a == "--receipt":
                    receipt_path = val
                elif a == "--check-receipt":
                    check_path = val
            except ValueError:
                print(f"error: bad value for {a}: {val!r}", file=sys.stderr)
                return 2
        else:
            rest.append(a)
        i += 1
    if receipt_path and check_path:
        print("error: --receipt and --check-receipt cannot be combined",
              file=sys.stderr)
        return 2
    if check_path:
        return _run_check_receipt(check_path)
    if not rest:
        print(USAGE, file=sys.stderr)
        return 2
    t0 = time.perf_counter()
    _install_timeout()
    try:
        if rest[0] in SUBCOMMANDS:
            results = run_explicit(rest)
        else:
            results = smart(" ".join(rest))
    except ValueError as e:
        _cancel_timeout()
        print(f"error: {e}", file=sys.stderr)
        return 1
    _cancel_timeout()
    elapsed = time.perf_counter() - t0
    core = [r for r in results if r[0] != "verified"]
    display = list(results)
    if CFG_STATS:
        own, children = _peak_rss_kib()
        display.append(("elapsed", f"{elapsed:.2f} s"))
        if own is None:
            display.append(("peak memory",
                            "n/a (not measured on this platform)"))
        else:
            peak = max(own, children)
            display.append(("peak memory",
                            f"{peak / 1024:.1f} MiB "
                            "(largest single process)"))
    if receipt_path:
        try:
            _write_receipt(receipt_path, rest, core)
            print(f"receipt written to {receipt_path}")
        except OSError as e:
            print(f"error: cannot write receipt: {e}", file=sys.stderr)
            return 1
    print("\n".join(render(label, v, full) for label, v in display))
    if out:
        with open(out, "w") as f:
            for label, v in display:
                f.write(f"{label} = {v}\n")
        print(f"saved full value(s) to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
