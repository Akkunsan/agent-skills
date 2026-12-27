---
name: big-number-calc
description: 'Compute huge integers exactly: 64/128/1024-bit maxima (2^N-1), powers, factorials, binomial coefficients, permutations, digit counts, modpow, GCD/LCM, primality (Miller-Rabin), trailing zeros, bit lengths, factorization, Euler totient, integer roots, Fibonacci, modular inverses, extended GCD, digit sums, base conversion, Catalan numbers. Research-level: Bernoulli numbers, Faulhaber sums, Stirling/partition/Bell numbers, harmonic numbers, Möbius, primorial, Legendre/Jacobi symbols, Pell equation, Tonelli-Shanks, Lucas theorem, Carmichael function. Also explains 5 graduate-level formulas (variational free energy, tensor optimization, Lindblad, HJB, information geometry). Use when asked "what is the 64-bit max?", "how many digits is 100!?", "is this number prime?", or to explain one of those five formulas. Input can be short, like `128`, `2^64-1`, `100!`. Never answer from memory; always run the script. Fractions and 50-digit decimals (pi, e, sqrt, exp, ln); every result is verified, with the independence and strength of the check depending on the command (see "Guarantee scope" below).'
---

# Big Number Calc

## Overview

Compute huge integers exactly with Python's arbitrary-precision integers. Never rely on mental arithmetic or memory; always run `scripts/bigcalc.py` and answer from its output.

## Direction

Grow this skill in two directions.

1. **Strict calculation** — Use the expressions and formulas the user specifies as-is. Never approximate or omit anything on your own. When an expression is ambiguous, ask instead of deciding.
2. **Huge numbers (university level)** — Number theory and combinatorics: prime factorization, Euler's totient, modular arithmetic, Fibonacci numbers, and more, handled exactly.

## Graduate-level formulas

When asked to explain, derive from, prove something about, or critique one
of these five graduate/research-level formulas, read
`references/graduate-formulas.md` first and answer from it:

1. Variational free energy for a nonlinear stochastic process
2. Multi-layer tensor nonlinear optimization
3. Quantum state evolution with non-commuting operators (Lindblad / GKSL)
4. Hamilton–Jacobi–Bellman equation in stochastic control (with jumps)
5. Information-geometry adaptive learning (integrated equation)

### Mandatory checklist — follow mechanically, in order (95+ stability)

The five graded answers averaged 89.0 (82, 85, 91, 93, 94; follow-up 91).
The lost points came from skipped checks, not missing knowledge. For every
graduate-level answer, run these steps in order and do not skip one because
it "looks obvious":

1. **Restate the formula cleanly first.** Fix typos and loose notation and
   flag every ambiguity before deriving anything. A derivation from a
   misread formula is worthless.
2. **Structure by the rubric** (structure 20, variables 15, derivation 25,
   conditions 20, application/critique 20). Cover all five sections; do not
   merge or skip any.
3. **Separate interpretation from proof of validity.** Explaining what a
   term means does not prove the formula is valid. State which claims are
   interpretation and which are proved, and keep them apart. This is the
   biggest source of lost points. Say what is established theory and what
   is a constructed composite (problem 5 is constructed for teaching, not a
   single established theory — testing its validity is the point).
4. **Verify every condition explicitly.** For each claim, check existence,
   uniqueness, convergence, compactness, domain, boundary terms, and
   endpoint cases. Name the condition and the result of the check. Never
   infer one condition from another (e.g. Lévy integrability alone does not
   give existence/uniqueness; an argmin needs compactness or lower
   semicontinuity).
5. **Verify the derivation one step at a time.** Each line must follow from
   the previous one; flag any step that needs an extra assumption.
6. **Name every undefined point, then add critique and application.** List
   undefined symbols, ambiguous operators, and missing assumptions by name;
   then give counterexamples, edge cases, or applications.
7. **Run the script for any computation.** Never answer a number from
   memory; run `scripts/bigcalc.py` and answer from its output.
8. **Check the guardrails last.** Before finalizing, check the draft
   against the failure-pattern guardrails in
   `references/graduate-formulas.md` and fix any match.

## Usage (short form)

No subcommand needed. Pass the input as-is and it is routed to the right calculation.

```bash
python3 ~/workspace/custom-skills/big-number-calc/scripts/bigcalc.py <input>
```

- `128` — ranges of 128-bit integers
- `2^64-1` — expression (`^` is power; `**` also works)
- `100!` — factorial
- `C(100,50)` — binomial coefficient, `P(100,5)` — permutation
- `gcd(12,18)` — greatest common divisor, `lcm(12,18)` — least common multiple
- `modpow(2,1000000,1000000007)` — power modulo (fast even for huge exponents)
- `isprime(104729)` — primality test (Miller-Rabin, 13 bases 2–41; deterministic below 3,317,044,064,679,887,385,961,981)
- `trail0(100)` — trailing zeros of 100! (computed without the factorial itself)
- `bitlen(2^64-1)` — bit length, bytes, and which standard widths it fits
- `factor(360)` — prime factorization, plus divisor count, divisor sum, Euler's totient
- `phi(360)` — Euler's totient
- `isqrt(10^100)` — integer square root, `icbrt(27)` — integer cube root (also says whether it is exact)
- `fib(100)` — Fibonacci number (fast doubling)
- `modinv(3,11)` — modular inverse, `egcd(1071,462)` — extended Euclidean algorithm
- `digits(2^1000000)` — digit count only, without printing the value
- `digitsum(12345)` — digit sum + digital root
- `tobase(255,16)` / `frombase("ff",16)` — base conversion
- `catalan(10)` — Catalan number
- `bernoulli(12)` — Bernoulli number B_n as an exact fraction (B_12 = -691/2730)
- `faulhaber(10,3)` — power sum Σk^p as an exact fraction (Σk^3 to 10 = 3025)
- `stirling2(10,3)` — Stirling number of the second kind, `stirling1(5,2)` — signed Stirling number of the first kind (s(4,2) = +11, s(5,2) = -50)
- `partition(100)` — partition number p(n), `bell(10)` — Bell number
- `harmonic(10)` — harmonic number H_n as an exact fraction (H_10 = 7381/2520)
- `mobius(30)` — Möbius function μ(n), `primorial(10)` — product of primes ≤ n (10# = 210)
- `legendre(2,7)` — Legendre symbol, `jacobi(2,15)` — Jacobi symbol
- `pell(61)` — minimal solution (x, y) of x² - Dy² = 1
- `tonelli(2,7)` — smallest x with x² ≡ n (mod p), or "no solution"
- `lucas(1000,500,7)` — binomial coefficient C(n,k) mod p via Lucas' theorem
- `carmichael(561)` — Carmichael function λ(n)
- `frac(12,18)` — exact fraction 12/18 reduced to 2/3
- `radd(3/4,1/2)` / `rsub(3/4,1/2)` / `rmul(3/4,1/2)` / `rdiv(3/4,1/2)` — exact rational arithmetic (5/4, 1/4, 3/8, 3/2)
- `dsqrt(2)` — square root to 50 significant digits (default precision), `pi`, `e` — pi and e to 50 digits, `dexp(1)` — e^x, `dln(2)` — natural log; `pi`/`e` are also accepted as arguments (`dexp(pi)` = e^π)

## Usage (explicit form)

Numeric arguments can be expressions too (e.g. `factor 2^64-1`, `isqrt 10^100`, `gcd 2^10 3^5`).

- `bits <N>` — ranges of N-bit integers: unsigned max 2^N-1, signed max 2^(N-1)-1, signed min -2^(N-1), and 2^N. Verified up to 1024 bits; larger works too with arbitrary precision.
- `pow <base> <exp>` — power (exponent 0–10,000,000).
- `fact <N>` — factorial N! (N 0–1,000,000).
- `comb <N> <K>` — binomial coefficient C(N, K).
- `perm <N> <K>` — permutation P(N, K).
- `gcd <A> <B>` — greatest common divisor, `lcm <A> <B>` — least common multiple.
- `modpow <base> <exp> <mod>` — power modulo (exponent 0–10,000,000). Fast even for huge exponents.
- `isprime <N>` — primality test (Miller-Rabin). Deterministic for N < 3.3×10^24 with 13 bases (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41); above that a strong probable-prime test with the same 13 bases.
- `trail0 <N>` — trailing zeros of N! (Legendre's formula; the factorial itself is not computed).
- `bitlen "<expression>"` — bit length, bytes, and standard widths the value fits (8/16/32/64/128/256/512/1024). For a negative value the minimal signed width is used.
- `factor <N>` — prime factorization (Pollard's rho, N < 10^30, at most 2,000,000 rho iterations per factor search). Also prints divisor count, divisor sum, and Euler's totient.
- `phi <N>` — Euler's totient φ(N).
- `isqrt <N>` — integer square root (also says whether it is exact), `icbrt <N>` — integer cube root (negative numbers allowed).
- `fib <N>` — Fibonacci number (fast doubling, N 0–1,000,000).
- `modinv <A> <M>` — modular inverse (errors when not coprime).
- `egcd <A> <B>` — extended Euclidean algorithm (prints gcd and x, y with Ax + By = gcd).
- `digits "<expression>"` — digit count of the value only (the value itself is not printed).
- `digitsum <N>` — digit sum and digital root.
- `tobase <N> <base>` — convert to base 2–36, `frombase <digits> <base>` — convert from base 2–36 to decimal.
- `catalan <N>` — Catalan number (N 0–1,000,000).
- `bernoulli <N>` — Bernoulli number B_n as an exact fraction (Akiyama–Tanigawa, standard convention B_1 = -1/2; N 0–100).
- `faulhaber <N> <P>` — power sum Σ_{k=1}^N k^P as an exact fraction (P 0–100, N 0–1,000,000).
- `stirling2 <N> <K>` — Stirling number of the second kind S(n,k) (N 0–1000).
- `stirling1 <N> <K>` — signed Stirling number of the first kind s(n,k) (N 0–300). Sign convention: s(4,2) = +11, s(5,2) = -50 (coefficients of the falling factorial).
- `partition <N>` — partition number p(n) via Euler's pentagonal recurrence (N 0–10000).
- `bell <N>` — Bell number (N 0–1000).
- `harmonic <N>` — harmonic number H_n as an exact fraction (N 0–1000).
- `mobius <N>` — Möbius function μ(n) (N < 10^30).
- `primorial <N>` — product of all primes ≤ n (N 0–1,000,000).
- `legendre <A> <P>` — Legendre symbol (a/p), p prime (p = 2 allowed: 0 if a even, 1 if a odd).
- `jacobi <A> <N>` — Jacobi symbol (a/n), n odd positive.
- `pell <D>` — minimal positive solution (x, y) of x² - Dy² = 1 via continued fractions (D non-square, 2 ≤ D < 1,000,000).
- `tonelli <N> <P>` — smallest x with x² ≡ n (mod p), p odd prime; "no solution" when none exists.
- `lucas <N> <K> <P>` — C(n,k) mod p via Lucas' theorem, p prime ≤ 1,000,000.
- `carmichael <N>` — Carmichael function λ(n) (N < 10^30).
- `frac <num> <den>` — exact fraction num/den, reduced (denominator ≠ 0).
- `radd <f1> <f2>` / `rsub <f1> <f2>` / `rmul <f1> <f2>` / `rdiv <f1> <f2>` — exact rational arithmetic. Each operand is a fraction like `3/4`, an integer, or a decimal like `1.5`; division by zero errors.
- `dsqrt <N>` — square root as a Decimal with CFG_PREC significant digits (default 50; `pi`/`e` accepted as the argument).
- `pi` / `e` — pi (Chudnovsky series) and e (1/k! series) as Decimals with CFG_PREC significant digits.
- `dexp <x>` — e^x as a Decimal; `dln <x>` — natural log (x > 0). `pi`/`e` accepted as arguments.
- `version` — print the script version (also `--version`).
- `expr "<expression>"` — integer expression. `+ - * // % **` and parentheses, plus `fact(n)`, `comb(n,k)`, `perm(n,k)`, `gcd(a,b)`, `lcm(a,b)`, `modpow(a,b,m)`, `fib(n)`, `isqrt(n)`, `icbrt(n)`, `catalan(n)`, `digitsum(n)`, `digits(n)`, `phi(n)`, `stirling2(n,k)`, `stirling1(n,k)`, `partition(n)`, `bell(n)`, `mobius(n)`, `primorial(n)`, `legendre(a,p)`, `jacobi(a,n)`, `carmichael(n)`, `lucas(n,k,p)`. `/` (float division) is not allowed. The caps listed above apply inside expressions too (e.g. `fact` ≤ 1,000,000, `phi` < 10^30). An expression is also capped at 10,000 characters and 100 nesting levels (a long flat a+b+c+… chain counts toward the nesting levels, since + groups left-to-right).

## Options

- `--full` — print very long values in full.
- `--out <file>` — save the exact full value(s) to a file.
- `--verify` — also run the expensive full re-computation checks (product-tree recomputation for `fact`, matrix exponentiation for `fib`, binary exponentiation for `pow`, factorial-ratio for `comb` when n ≤ 10000, falling-product for `perm` when k ≤ 1000, multiplicative-recurrence for `catalan` when n ≤ 10000, recurrence-DP for `stirling2` when n ≤ 200 and k ≤ 100, falling-factorial polynomial for `stirling1` when n ≤ 200, coin-change DP for `partition` when n ≤ 1000, Stirling-sum for `bell` when n ≤ 100, trial-division for `primorial` when n ≤ 10000, and exact re-evaluation for `expr`). Each full recomputation applies only within its stated range; outside it, `--verify` leaves the partial always-on check in place. Off by default; the cheap always-on checks still run.
- `--stats` — append `elapsed` (wall-clock seconds) and `peak memory` (MiB, largest single process — not the sum of all processes) rows to the output.
- `--timeout <seconds>` — wall-clock limit per run (default 300; env `BIGCALC_TIMEOUT`). A run that exceeds it fails with `time limit exceeded`.
- `--max-digits <N>` — cap on the digit count of any computed integer result (default 10,000,000; env `BIGCALC_MAX_DIGITS`). Estimated digit counts are checked before computing where feasible, so an over-cap request fails fast without computing.
- `--prec <N>` — significant digits for Decimal results (default 50, max 1000; env `BIGCALC_PREC`).
- `--jobs <N>` — worker count for parallel computation (default: os.cpu_count(); env `BIGCALC_JOBS`). `--serial` forces serial execution.
- `--no-cache` — disable the disk cache (results are still verified). `--clear-cache` — delete all cached results and exit.
- `--receipt <file>` — write a JSON run receipt (command, arguments, script version, Python version, SHA-256 hash of the full result). `--check-receipt <file>` — re-run the recorded command and report MATCH/MISMATCH.
- `--version` — print the script version and exit.

## Verification

Every result carries a `verified:` row naming the check that was run on it — except `version`, a metadata command with no computation to verify, which has no `verified:` row. Every result gets verification processing, but the independence of the check and the strength of the guarantee differ by command: some checks are independent recomputations, some are partial spot checks, and the `expr` fallback re-runs the same evaluator (see "Guarantee scope" below for the four strengths). A check that fails raises `verification failed` instead of printing a wrong answer — a failed verification is a hard error, never a warning. Checks are cheap relative to the computation; the expensive full re-computations run only with `--verify`.

| Command | Always-on check | `--verify` extra |
| --- | --- | --- |
| `bits` | 2^N, unsigned/signed max/min checked directly against n (plus the row identities) | — |
| `pow` | digit-count estimate + result mod 97/89/101 (partial spot check); base 0/1/−1 or exp 0 verified exactly | independent binary exponentiation recomputation |
| `fact` | digit count via lgamma; trailing zeros via Legendre's formula; n! mod 97/89 | product-tree recomputation |
| `comb` | C(n,k) mod 97/89 via Lucas' theorem | factorial-ratio recomputation (n ≤ 10000) |
| `perm` | P(n,k) mod 1009/101 via direct product | falling-product recomputation (k ≤ 1000) |
| `gcd` | divides both inputs; cofactors coprime; non-negative | — |
| `lcm` | divisible by both; equals \|a·b\|/gcd (non-negative for any signs) | — |
| `modpow` | independent binary exponentiation | — |
| `isprime` | Baillie-PSW cross-check (strong Miller-Rabin base 2 + strong Lucas) | — |
| `trail0` | (n − s₅(n))/4, an independent form of Legendre's formula | — |
| `bitlen` | bit length brackets the value (signed width for negatives) | — |
| `factor` | factors multiply to N; all factors pass Miller-Rabin (13 bases) + Baillie-PSW — proven prime below 3.3×10²⁴, probable prime above | — |
| `phi` | Euler product formula n·∏(1−1/p) | — |
| `isqrt` / `icbrt` | r² ≤ n < (r+1)² / r³ ≤ n < (r+1)³ | — |
| `fib` | F(n) mod 97/89/101/103 via matrix exponentiation + Cassini's identity F(n+1)·F(n−1) − F(n)² = (−1)^n (from the cached pair when available) | matrix-exponentiation recomputation |
| `modinv` | a·inv ≡ 1 (mod m) | — |
| `egcd` | Ax + By = gcd; g is the minimal gcd (equals math.gcd) | — |
| `digits` | logarithmic estimate + consistency with bit-length bounds; exact recount when the value is small enough | — |
| `digitsum` | exact digit sum agrees; digital root agrees | — |
| `tobase` / `frombase` | round-trip through the other direction (`frombase` compares numerically — the input parses to the value and the value round-trips via `tobase` — so leading zeros in the input are accepted) | — |
| `catalan` | Catalan mod 97/89/101 via Lucas' theorem (checks every modulus not dividing n+1); exact recomputation when all three divide n+1 | multiplicative-recurrence recomputation (n ≤ 10000) |
| `bernoulli` | denominator matches von Staudt–Clausen; numerator satisfies the recursive identity Σ C(n+1,j)·B_j = 0 | — |
| `faulhaber` | direct summation (n ≤ 1000) | — |
| `stirling2` / `stirling1` | mod 97/89 via the recurrence (table ≤ 500,000 cells) | exact recurrence-DP recomputation (stirling2, n ≤ 200, k ≤ 100) / falling-factorial polynomial recomputation (stirling1, n ≤ 200) |
| `partition` | p(n) mod 97/89 via the pentagonal recurrence (n ≤ 2000) | coin-change DP recomputation (n ≤ 1000) |
| `bell` | Bell(n) mod 97/89 via the Bell triangle (n ≤ 500) | sum of Stirling numbers (n ≤ 100) |
| `harmonic` | direct summation (exact, n ≤ 1000) | — |
| `mobius` | re-derived from the verified factorization | — |
| `primorial` | product mod 97/89 via an independent sieve (n ≤ 100000) | trial-division recomputation (n ≤ 10000) |
| `legendre` / `jacobi` | agrees with the Jacobi / Legendre symbol (independent algorithm); `legendre` with p = 2 uses the 0-if-a-even / 1-if-a-odd convention (`_jacobi` needs an odd modulus) | — |
| `pell` | x² − Dy² = 1; matches the minimal positive solution (first convergent of √D satisfying the equation) | — |
| `tonelli` | x² ≡ n (mod p), smallest root; Euler criterion for "no solution" (residue must be exactly p−1, since n ≡ 0 also gives a non-1 residue but has a root) | — |
| `lucas` | direct binomial (n < 10000) or factorial method (p-adic valuation + Wilson) | — |
| `carmichael` | recomputed from the factorization (lcm of prime-power lambdas) — proves minimality | — |
| `expr` | result mod 97/89/101 via modular re-evaluation (+, −, *, **, //, %, function calls); when the modular check cannot apply, the fallback re-runs the same evaluator and compares residues only in default mode (partial check, named as such in the row) | exact re-evaluation (full value, same evaluator) |
| `frac` | value × den = num; numerator and denominator coprime | — |
| `radd` / `rsub` / `rmul` / `rdiv` | inverse-operation check | — |
| `dsqrt` | d² agrees with n to prec digits; Newton recomputation at prec+10 agrees exactly | — |
| `pi` | Machin's formula (16·arctan(1/5) − 4·arctan(1/239)) agrees; recomputed at prec+10 agrees exactly | — |
| `e` | Decimal.exp(1) agrees; recomputed at prec+10 agrees exactly | — |
| `dexp` / `dln` | ln(exp(x)) = x / exp(ln(x)) = x; recomputed at prec+10 agrees exactly | — |

When no check applies (e.g. a check would need the full value materialized, or the table is too large), the row says `skipped: ...` and names the reason. The shared factorization used by `factor`/`phi`/`mobius`/`carmichael` is itself verified at the source (product equals N, every factor prime — checked with Miller-Rabin (13 bases) + Baillie-PSW, the same standard as `factor` itself) before it is used or cached.
### Guarantee scope — what is proven, what is probable

The `verified:` row does not mean the same thing for every command. Four strengths:

- **Strict verification**: a passing check proves the result is correct — either an independent full recomputation (every `--verify` extra in the table, within its stated input range) or a mathematically sufficient condition. Strict always-on checks include `gcd` (divides both, coprime cofactors, non-negative), `lcm` (divisible by both, equals \|a·b\|/gcd), `egcd` (Ax + By = gcd and g is the minimal gcd), `modpow` (independent binary exponentiation), `isqrt`/`icbrt` (bracketing), `digitsum` (exact digit sum), `tobase`/`frombase` (round-trip), `trail0`, `bitlen`, `bits` (each row checked directly against n), `factor` (factors multiply to N and every factor is prime), `phi`/`mobius`/`carmichael` (recomputed from the verified factorization), `pell` (x² − Dy² = 1 plus minimality), `tonelli` (x² ≡ n (mod p), smallest root; Euler criterion for "no solution"), `modinv` (a·inv ≡ 1 mod m), `lucas` (direct binomial, or the p-adic factorial method), and the fraction/decimal checks (`frac`, `radd`/`rsub`/`rmul`/`rdiv`, `dsqrt`, `pi`, `e`, `dexp`, `dln` — recomputed at prec+10 and rounded back exactly).
- **Partial verification (default mode)**: multi-residue / necessary-condition spot checks. A passing check makes an error unlikely but does **not** prove exactness: `pow`, `comb`, `perm`, `fact` (digit count + trailing zeros + two residues), `fib` (four residues + Cassini's identity), `catalan`, `stirling2`/`stirling1`, `partition`, `bell`, `primorial`, and `expr` (modular re-evaluation; the fallback for modularly-uncoverable expressions re-runs the same evaluator and compares residues only). Adding a multiple of the product of the checked moduli passes these checks (e.g. +871933 = 97·89·101 for `pow`); run with `--verify` for the exact recomputation that catches them — within each command's stated range (`comb` n ≤ 10000, `perm` k ≤ 1000, `catalan` n ≤ 10000, `stirling2` n ≤ 200 and k ≤ 100, `stirling1` n ≤ 200, `partition` n ≤ 1000, `bell` n ≤ 100, `primorial` n ≤ 10000; `pow`, `fact`, `fib`, and `expr` recompute for all inputs). Outside a command's range the partial check remains even with `--verify`. `bernoulli`'s numerator check reuses the same Akiyama–Tanigawa family for the lower terms, so it is strong but not fully algorithm-independent.
- **Probabilistic**: **Primality** — Miller-Rabin with 13 bases (2–41) is deterministic below 3,317,044,064,679,887,385,961,981 (≈3.3×10²⁴). Above that it is a strong probable-prime test, cross-checked by Baillie-PSW (no known counterexamples, but not a proof). Factors of `factor` results are proven prime only below the bound; above it they are probable primes that passed both tests. No primality proof (e.g. an ECPP certificate) is implemented. `tonelli` and `legendre` judge the primality of their modulus with `_is_prime` (13-base Miller-Rabin) only — deterministic below the same bound, probable-prime above; a composite modulus above the bound that passes would be treated as prime.
- **Skipped**: when no check applies (e.g. a check would need the full value materialized, or the table is too large), the row says `skipped: ...` and names the reason.
- **Decimals** are correctly rounded to the requested significant digits (10 guard digits); `pi` is cross-checked against Machin's formula.


## Time and memory limits

- **Timeout**: 300 seconds of wall clock per run by default (`--timeout <seconds>` or `BIGCALC_TIMEOUT`). It covers the whole run, including parallel workers and `--verify` re-computation. All documented examples pass with the default.
- **Output-size limit**: 10,000,000 digits by default (`--max-digits <N>` or `BIGCALC_MAX_DIGITS`). Estimated digit counts are checked before computing where feasible (factorial/power via logarithms); a request over the cap fails with a clean error naming the limit instead of computing.
- **Stats**: `--stats` appends `elapsed` and `peak memory` (MiB) rows, measured with `time.perf_counter` and `resource.getrusage`. It is the largest single process peak (the parent or one worker), not the sum of all processes; on macOS the byte unit is converted to KiB first. On platforms without the `resource` module (Windows), peak memory reports n/a (unmeasured, not zero).
- **Platforms**: the script also runs on Windows. The `resource` import is guarded, the SIGALRM timeout is skipped where unavailable (the run proceeds without a timer), and parallel workers fall back to serial where `fork` is unavailable.

## Rational numbers and high-precision decimals

Stdlib only (`fractions.Fraction`, `decimal.Decimal`); no floats are used for results.

- **Exact rationals**: `frac <num> <den>` builds a reduced fraction; `radd`/`rsub`/`rmul`/`rdiv` do exact arithmetic on fractions (`3/4`, integers, or decimals like `1.5` as operands). Results print as a reduced fraction (`5/4`) or an integer.
- **High-precision decimals**: `dsqrt`, `pi`, `e`, `dexp`, `dln` return Decimals with `--prec` significant digits (default 50, max 1000). Internally 10 guard digits are kept, so the reported digits are correctly rounded. `pi` uses the Chudnovsky series, `e` the 1/k! series; `dsqrt`/`dexp`/`dln` use Decimal's own operations. Known values check out: pi, sqrt(2), and e to 50 digits.
- The 3-point output style applies where it fits: `value` + `digits` (significant digits for Decimals, numerator+denominator digits for fractions).

## Reproducibility

- **No unseeded randomness.** Pollard's rho uses a fixed seed (0); parallel rho searches use fixed seeds (1000+j). Nothing depends on wall-clock time, hash order, or dict ordering.
- **Run receipts**: `--receipt <file>` writes a JSON receipt with the command, arguments, script version, Python version, precision, and a SHA-256 hash of the full result. `--check-receipt <file>` re-runs the recorded command and reports MATCH or MISMATCH. The hash covers the core results only (not the `verified:` or `--stats` rows), so it is stable across runs.
- **Version**: `version` (or `--version`) prints the script version.
- **Cache presence and worker count never change results.** See the next two sections.

## Adaptive parallel processing

The script switches between serial and parallel automatically, by problem size and `os.cpu_count()`. Small inputs stay serial (pool startup and pickling big ints cost more than the computation); large inputs use workers. Stdlib `multiprocessing` only (fork on Unix; Windows has no fork, so it falls back to serial there). If worker creation fails, it falls back to serial and logs it. Results are identical regardless of worker count (order-independent combining, e.g. product trees). The timeout applies to the whole run; the memory limit accounts for all workers (peak memory is the largest single process, not a sum).

| Command | Parallelized | Threshold |
| --- | --- | --- |
| `fact` | interval product tree | n ≥ 200,000 |
| `primorial` | interval products over prime chunks | n ≥ 200,000 |
| `isprime` | Miller-Rabin bases in parallel | bit length ≥ 2048 |
| `factor` | multiple Pollard's rho seeds in parallel (first factor wins) | n ≥ 10^18 |

**Not parallelized, and why**: sequential recurrences cannot be split without changing the algorithm — `fib` (fast doubling is a dependent chain), `stirling1`/`stirling2`/`partition`/`bell` (row-by-row DP tables), `harmonic` (sequential Fraction accumulation), `bernoulli` (Akiyama–Tanigawa recurrence), `pell` (continued-fraction convergents). `comb`/`perm`/`catalan` use C-optimized `math.comb`/`math.factorial` directly, so a pool would only add overhead.

**Flags**: `--jobs <N>` forces a worker count; `--serial` forces serial execution. On a ~1.5-core VM the speedup is small — correctness (serial == parallel on all documented examples) is the pass criterion, not speed.

## Deferred computation

Parts of a result that are not needed are never computed.

- `digits(<expression>)` computes only the digit count, without materializing the value: `digits(2^1000000)` answers 301030 from logarithms. The same idea covers `fact`/`comb`/`fib`/`catalan` in expressions (via lgamma / Binet), products, and powers. `bitlen(<expression>)` likewise uses a logarithmic bit-length estimate when the value is certainly non-negative.
- The logarithmic estimate is used only when its fractional part is safely away from an integer (margin 1e-9); otherwise the value is materialized. Sums, differences, division, and modulo have no usable logarithmic form and always materialize.
- Expression parts whose value is not needed are not evaluated: `digits(...)` never evaluates the value at all when the estimate is exact.

## Incremental computation

Repeated work is reused, never recomputed.

- **Disk cache** (default `~/.cache/bigcalc`, or `BIGCALC_CACHE_DIR`): results are cached keyed by command + arguments + precision + script version. Re-running the same command returns the cached result. `--no-cache` disables it; `--clear-cache` deletes all cached results. Entries from an older script version never match. Only results that passed verification are stored, and a cached result is re-verified before use. A corrupt cache entry (missing keys, wrong types, unparseable values — in the result cache, the factor-group cache, or the Fibonacci-pair cache) is discarded and the result recomputed; a cache failure never fails the computation. On a cache hit the entry is also checked structurally first: its row count and row labels must match the command's expected rows, non-finite Decimal values (NaN, Infinity, -Infinity) are rejected as corrupt, and a structural failure while re-verifying it (IndexError, TypeError, KeyError, a non-verification ValueError, or a decimal arithmetic error such as InvalidOperation) discards the entry and recomputes instead of crashing. A cached entry that is well-formed but mathematically wrong still fails verification and raises, as a fresh computation would. Results over ~1,000,000 digits are not cached: serializing and re-parsing them costs more than recomputing.
- **Shared factorization**: `factor(360)` caches the factorization, so a later `phi(360)`, `mobius(360)`, or `carmichael(360)` reuses it instead of factoring again.
- **Fibonacci pairs**: `fib(n)` caches the (F(n), F(n+1)) pair, so `fib(n+1)` reuses the previous result.

## Reading the output

Integer results show `value` (exact value), `digits` (digit count), and `sci` (scientific notation). Values over 200 digits show only the first 40 and last 20 digits. Other commands show their own named fields instead: `factor` shows factorization, divisor count, divisor sum, and φ; `isprime` shows result and method; `egcd` shows gcd, x, and y; `bitlen` shows bit length, bytes, and which widths fit; `tobase`/`frombase` and fraction results (Bernoulli, Faulhaber, harmonic) show a single value.

Every result also carries a `verified:` row naming the check that was run (see "Verification" above; the independence and strength of the check differ by command — see "Guarantee scope"). With `--stats` two more rows appear: `elapsed` and `peak memory`.

There is no mathematical limit on digit count (Python arbitrary precision). The practical ceiling is memory and time: measured 2^10000000 (3,010,300 digits) in about 2 seconds, 1000000! (5,565,709 digits) in about 28 seconds. Larger values are computable but take more time and memory.

## Answer rules

- Base every answer about a huge number on the script's output only. Never state a number from memory or estimation.
- Answer with the 3-point set: value, digit count, scientific notation.
- For values over 200 digits, do not paste the full value; lead with digit count and scientific notation, and save the full value with `--out` to hand over as a file.
- When asked what a formula means (e.g. "what is the 64-bit max?"), show both the formula (2^64-1) and the value.
- Answer in the user's language.

## Tests

`tests/verify_bigcalc.py` (121 checks), `tests/verify_new_features.py` (85 checks), and `tests/verify_tamper.py` (188 checks) run the documented examples, the newer features, and systematic intentional-corruption tests against the script — 394 checks in total (v1.2.8). `verify_tamper.py` corrupts one result field per command and asserts the verifier catches it; of its 188 checks, 152 actually catch a tamper, 6 confirm design skips, and 23 confirm fixed regressions (a computation that used to crash now succeeds, a corrupt cache is discarded and recomputed, or a parser edge case is handled). Seven known gaps remain by design, recorded with `check_gap` and never forced to pass: in the default (non-`--verify`) mode the multi-residue spot checks cannot catch a tamper that adds a multiple of the product of the checked moduli — `pow` +871933, `fact` +8633·10²⁴, `comb` +8633, `perm` +1009·101, and the same-evaluator `expr` fallback +871933 — and each of them is caught by the `--verify` full recomputation within its range; `comb` n > 10000 and `perm` k > 1000 are above their `--verify` recomputation caps, so even `--verify` leaves the partial check there. Each test file pins its expected total check count, so a deleted test fails loudly instead of silently passing with fewer checks. Run them from the skill directory as `python3 tests/verify_bigcalc.py scripts/bigcalc.py`.
