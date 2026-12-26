---
name: big-number-calc
description: 'Compute huge integers exactly: 64/128/1024-bit maxima (2^N-1), powers, factorials, binomial coefficients, permutations, digit counts, modpow, GCD/LCM, primality (Miller-Rabin), trailing zeros, bit lengths, factorization, Euler totient, integer roots, Fibonacci, modular inverses, extended GCD, digit sums, base conversion, Catalan numbers. Research-level: Bernoulli numbers, Faulhaber sums, Stirling/partition/Bell numbers, harmonic numbers, Möbius, primorial, Legendre/Jacobi symbols, Pell equation, Tonelli-Shanks, Lucas theorem, Carmichael function. Also explains 5 graduate-level formulas (variational free energy, tensor optimization, Lindblad, HJB, information geometry). Use when asked "what is the 64-bit max?", "how many digits is 100!?", "is this number prime?", or to explain one of those five formulas. Input can be short, like `128`, `2^64-1`, `100!`. Never answer from memory; always run the script.'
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
python3 <skill-dir>/scripts/bigcalc.py <input>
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
- `expr "<expression>"` — integer expression. `+ - * // % **` and parentheses, plus `fact(n)`, `comb(n,k)`, `perm(n,k)`, `gcd(a,b)`, `lcm(a,b)`, `modpow(a,b,m)`, `fib(n)`, `isqrt(n)`, `icbrt(n)`, `catalan(n)`, `digitsum(n)`, `digits(n)`, `phi(n)`, `stirling2(n,k)`, `stirling1(n,k)`, `partition(n)`, `bell(n)`, `mobius(n)`, `primorial(n)`, `legendre(a,p)`, `jacobi(a,n)`, `carmichael(n)`, `lucas(n,k,p)`. `/` (float division) is not allowed. The caps listed above apply inside expressions too (e.g. `fact` ≤ 1,000,000, `phi` < 10^30). An expression is also capped at 10,000 characters and 100 nesting levels (a long flat a+b+c+… chain counts toward the nesting levels, since + groups left-to-right).

## Options

- `--full` — print very long values in full.
- `--out <file>` — save the exact full value(s) to a file.

## Reading the output

Integer results show `value` (exact value), `digits` (digit count), and `sci` (scientific notation). Values over 200 digits show only the first 40 and last 20 digits. Other commands show their own named fields instead: `factor` shows factorization, divisor count, divisor sum, and φ; `isprime` shows result and method; `egcd` shows gcd, x, and y; `bitlen` shows bit length, bytes, and which widths fit; `tobase`/`frombase` and fraction results (Bernoulli, Faulhaber, harmonic) show a single value.

There is no mathematical limit on digit count (Python arbitrary precision). The practical ceiling is memory and time: measured 2^10000000 (3,010,300 digits) in about 2 seconds, 1000000! (5,565,709 digits) in about 28 seconds. Larger values are computable but take more time and memory.

## Answer rules

- Base every answer about a huge number on the script's output only. Never state a number from memory or estimation.
- Answer with the 3-point set: value, digit count, scientific notation.
- For values over 200 digits, do not paste the full value; lead with digit count and scientific notation, and save the full value with `--out` to hand over as a file.
- When asked what a formula means (e.g. "what is the 64-bit max?"), show both the formula (2^64-1) and the value.
- Answer in the user's language.
