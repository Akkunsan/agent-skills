#!/usr/bin/env python3
"""bigcalc.py -- exact arbitrary-precision integer calculations.

Stdlib only. No network, no file reads. Expressions are parsed with ast
(no eval). Results print as value / digits / scientific notation.
Values over 200 digits are shown truncated unless --full is given;
--out FILE saves the full decimal value to a file.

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
"""

import ast
import math
import random
import re
import sys
from fractions import Fraction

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
               "lucas", "carmichael")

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


def sci_str(n: int) -> str:
    """Scientific notation like 1.8446744073709552e+19 (sign kept)."""
    if n == 0:
        return "0e+0"
    sign = "-" if n < 0 else ""
    body = str(abs(n))
    digits = len(body)
    if digits == 1:
        return f"{sign}{body}e+0"
    return f"{sign}{body[0]}.{body[1:7]}e+{digits - 1}"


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
    lines.append(f"  sci: {sci_str(n)}")
    return "\n".join(lines)


def cmd_bits(n: int):
    if n < 1:
        raise ValueError("bits: N must be >= 1")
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
    return [(f"{base}^{exp}", base ** exp)]


def cmd_fact(n: int):
    return [(f"{n}!", _fact_checked(n))]


def cmd_comb(n: int, k: int):
    if n < 0 or k < 0 or k > n:
        raise ValueError("comb: need 0 <= K <= N")
    return [(f"C({n}, {k})", math.comb(n, k))]


def cmd_perm(n: int, k: int):
    if n < 0 or k < 0 or k > n:
        raise ValueError("perm: need 0 <= K <= N")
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


def cmd_bitlen(text: str):
    """Bit length / bytes / standard widths a value fits in.
    The argument is an expression (e.g. 2^64-1)."""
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


def _group_factors(n: int):
    """n -> sorted list of (prime, exponent)."""
    facs = []
    _factor_list(n, facs)
    facs.sort()
    groups = []
    for p in facs:
        if groups and groups[-1][0] == p:
            groups[-1][1] += 1
        else:
            groups.append([p, 1])
    return [(p, e) for p, e in groups]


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
    """Digit count of a value, without printing the value itself."""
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
    return math.factorial(n)


def _fib_checked(n: int) -> int:
    if n < 0:
        raise ValueError("fib: N must be >= 0")
    if n > MAX_FIB:
        raise ValueError(f"fib: N too large (max {MAX_FIB})")
    return _fib_pair(n)[0]


def _catalan_checked(n: int) -> int:
    if n < 0:
        raise ValueError("catalan: N must be >= 0")
    if n > MAX_CATALAN:
        raise ValueError(f"catalan: N too large (max {MAX_CATALAN})")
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
            return a ** b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ALLOWED_FUNCS and not node.keywords:
        args = [eval_node(a, depth + 1) for a in node.args]
        return ALLOWED_FUNCS[node.func.id](*args)
    raise ValueError("unsupported expression")


def cmd_expr(text: str):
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
    for name, fn, count in (
        ("gcd", cmd_gcd, 2), ("lcm", cmd_lcm, 2),
        ("modpow", cmd_modpow, 3), ("egcd", cmd_egcd, 2),
        ("modinv", cmd_modinv, 2), ("tobase", cmd_tobase, 2),
        ("faulhaber", cmd_faulhaber, 2), ("stirling2", cmd_stirling2, 2),
        ("stirling1", cmd_stirling1, 2), ("legendre", cmd_legendre, 2),
        ("jacobi", cmd_jacobi, 2), ("tonelli", cmd_tonelli, 2),
        ("lucas", cmd_lucas, 3),
    ):
        args = _call_args(t, name, count)
        if args is not None:
            return fn(*args)
    for name, fn in (
        ("isprime", cmd_isprime), ("trail0", cmd_trail0),
        ("trailing0", cmd_trail0), ("factor", cmd_factor),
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
    m = re.fullmatch(r"[Ff]rombase\(\s*\"?([0-9A-Za-z]+)\"?\s*,\s*(\d+)\s*\)", t)
    if m:
        return cmd_frombase(m.group(1), int(m.group(2)))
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
    if cmd == "expr":
        if not a:
            raise ValueError('expr: usage: expr "<expression>"')
        return cmd_expr(" ".join(a))
    raise ValueError(f"unknown command: {cmd}")


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    full, out, rest = False, None, []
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
        else:
            rest.append(a)
        i += 1
    if not rest:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        if rest[0] in SUBCOMMANDS:
            results = run_explicit(rest)
        else:
            results = smart(" ".join(rest))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print("\n".join(render(label, v, full) for label, v in results))
    if out:
        with open(out, "w") as f:
            for label, v in results:
                f.write(f"{label} = {v}\n")
        print(f"saved full value(s) to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
