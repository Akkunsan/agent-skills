# Graduate-Level Formulas: 5 Research-Level Problems

Reference for answering graduate/research-level formula questions: variational
free energy, tensor optimization, Lindblad quantum dynamics, the stochastic
Hamilton–Jacobi–Bellman equation, and information-geometry adaptive learning.

## How to use this file

When asked about one of these five formulas (explain it, derive from it,
prove something about it, or critique it):

1. **Check the formula itself first.** The pasted versions contain typos and
   loose notation (missing brackets, missing operators, undefined symbols).
   Restate the cleaned version, and flag every ambiguity before deriving
   anything. A derivation from a misread formula is worthless.
2. **Structure the answer by the rubric** (see "Evaluation rubric" below):
   structure, variables, derivation, conditions, application/critique.
3. **Do not just recite.** Each problem requires the meaning of the variables,
   the conditions, the derivation, and the computation — memorized text is
   not enough.
4. **Say what is established and what is constructed.** Problems 1–4 combine
   established frameworks; problem 5 is a constructed composite for teaching,
   not a single established theory. Its value as an exam question is exactly
   that the student must test whether its construction is even valid.

The next section turns these steps into a mechanical checklist with the
failure-pattern guardrails. It is the operative procedure for every answer.

## Mandatory checklist — answer like a machine (95+ stability)

Purpose: the five graded answers averaged 89.0 (82, 85, 91, 93, 94;
follow-up 91). The points lost were not from missing knowledge but from
skipped checks. Follow these steps in order for every graduate-level
answer; do not skip a step because it "looks obvious".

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
   against the failure-pattern guardrails below and fix any match.

### Failure-pattern guardrails

Each item below is a mistake already made once in a graded answer. Check
the draft against every item before finalizing:

- **Non-negativity is not a log barrier.** $\rho \geq 0$ is not enforced by
  $\rho\log\rho$ ($\to 0$ as $\rho \to 0^+$); handle it independently
  (lower-semicontinuous extension of the entropy at $\rho = 0$, or a
  variational-inequality / KKT treatment). The Euler–Lagrange equation
  holds only on $\{\rho > 0\}$.
- **KL term direction.** $D_{\mathrm{KL}}(p_{\theta_t}\|p_{\theta_{t-1}})$
  constrains $\theta_t$ vs $\theta_{t-1}$, not $\theta_{t+1}$. It adds a
  gradient pulling back toward the previous iterate, not a proximal/TRPO
  constraint on the next iterate.
- **Expected-loss gradient.** $\nabla_\theta \mathbb{E}[\ell] =
  \mathbb{E}[\nabla_\theta\ell + \ell\,\nabla_\theta \log p_\theta(x)]$ —
  include the score-function term; the distribution itself depends on
  $\theta$.
- **Trace-term differentiation.** $\nabla_\theta F^{-1} =
  -F^{-1}(\nabla_\theta F)F^{-1}$; third derivatives of the log-likelihood
  in general. This affects differentiability and numerical stability, not
  just computational cost.
- **Nuclear-norm subdifferential.** General form
  $\partial\|Z\|_* = \{UV^\top + Q : U^\top Q = 0,\ QV = 0,\ \|Q\|_2 \leq 1\}$;
  $U \operatorname{sign}(\Sigma) V^\top$ only when all singular values are
  positive; the subdifferential is a singleton only at full rank.
- **Coupling gradient.** $(L_{ij} + L_{ji}^\top)Z_j$; it reduces to
  $2L_{ij}Z_j$ only under symmetric coupling. State dimensions: $L_{ij}$
  is $n_i \times n_j$, and the trace needs a common rank $r$.
- **Rank constraint is not a multiplier constraint.** An indicator
  function $\delta_{\operatorname{rank} \leq r}$ is not a
  Lagrangian-multiplier constraint; use Clarke subdifferentials, proximal
  operators, or projection. KKT does not apply directly.
- **Alternating minimization is conditional.** Convergence to stationary
  points needs the KL property, (exact or controlled-inexact) subproblem
  solutions, and bounded iterates.
- **Global minimizer: exists, not found.** A global minimizer exists by
  Weierstrass (coercivity + continuity), but finding or certifying it is
  not guaranteed.
- **Lévy integrability is not enough.** $\int (1 \wedge \|z\|^2)\,\nu(dz)
  < \infty$ alone does not give existence/uniqueness; coefficient
  continuity, growth conditions, and the comparison principle are also
  needed.
- **Argmin existence needs compactness.** Existence of the minimizer needs
  control-set compactness or lower semicontinuity, and the
  verification-theorem assumptions must be checked for viscosity solutions.
- **$\partial V/\partial t$ is time variation**, not necessarily decay.
- **Negative Lindblad rates do not imply non-CP.** A negative rate does not
  necessarily break complete positivity; distinguish CP-divisibility from
  the full map being CPTP. Negative rates can signal broken
  CP-divisibility, which is not the same as a non-CPTP map.
- **Trace preservation with complex rates is formal.** It is a statement
  about the linear operator, not physical GKSL admissibility.
- **Purity/eigenvalue preservation is unitary-term-only.** With dissipators
  included, eigenvalues and purity are generally not preserved.
- **Spatially-constant freedom.** Under the mass constraint, the
  spatially-constant freedom is fixed by the mean-zero Poisson convention.

## Evaluation rubric (100 points)

| Item | Points |
|---|---|
| Understanding of the formula's structure | 20 |
| Understanding of variables and parameters | 15 |
| Mathematical derivation | 25 |
| Understanding of boundary/validity conditions | 20 |
| Application, counterexamples, discussion | 20 |

## Grading record (verified 2026-12-26)

Scores awarded by the user for the five answers above. Arithmetic verified:
82 + 85 + 91 + 93 + 94 = 445, average 89.0; first-four average
(82 + 85 + 91 + 93) / 4 = 87.75.

| Problem | Score | Main corrections applied from the review |
|---|---|---|
| 1. Variational free energy | 82 | (grading detail not recorded) |
| 2. Tensor optimization | 85 | Nuclear-norm subdifferential in general form; coupling gradient $(L_{ij}+L_{ji}^\top)Z_j$ with explicit dimensions; rank constraint needs Clarke/proximal treatment, not multipliers; alternating-minimization convergence is conditional; global minimizer exists (Weierstrass) but finding/certifying it is not guaranteed |
| 3. Lindblad / GKSL | 91 | Negative rates do not necessarily break CP; CP-divisibility vs full-map CPTP distinguished; trace preservation with complex rates is formal, not physical admissibility; purity/eigenvalue preservation is a unitary-term-only statement |
| 4. HJB equation | 93 | $\partial V/\partial t$ is time variation, not necessarily decay; Lévy integrability alone does not give existence/uniqueness; argmin needs compactness/lower semicontinuity and verification-theorem assumptions for viscosity solutions |
| 5. Information geometry | 94 | KL term constrains $\theta_t$ vs $\theta_{t-1}$, not $\theta_{t+1}$; expected-loss gradient has a score-function term; $\nabla_\theta F^{-1} = -F^{-1}(\nabla_\theta F)F^{-1}$; keep interpretation and proof of validity distinct |

Use this record to keep future answers consistent with the graded feedback:
do not repeat a corrected claim in its old form.

Additional problem 1 (variational free energy, follow-up A–D): A 20/20,
B 25/25, C 21/25, D 24/25 — total 90/95, overall 91/100. Key correction:
the non-negativity constraint $\rho \geq 0$ is not enforced by a log barrier
($\rho\log\rho \to 0$ as $\rho \to 0^+$); it must be handled independently,
and the Euler–Lagrange equation holds only on $\{\rho > 0\}$.

---

## 1. Variational free energy for a nonlinear stochastic process

Cleaned form:

$$\mathcal{F}[\rho,\theta] = \int_0^T \int_{\Omega} \rho(x,t) \left[ \log\frac{\rho(x,t)}{p_\theta(x)} + \frac{\beta}{2}\|\nabla_x V_\theta(x,t)\|^2 \right] dx\,dt + \lambda \int_0^T \left\| \partial_t\rho + \nabla\cdot(\rho\, b_\theta) - \frac{\sigma^2}{2}\Delta\rho \right\|_{H^{-1}}^2 dt + \gamma\, D_{\mathrm{KL}}\!\left(\rho_T \,\|\, q_\theta\right)$$

### Variables

- $\rho(x,t)$: time-dependent probability density (the object being optimized).
- $\theta$: model parameters. $p_\theta(x)$: model density; $V_\theta$: potential;
  $b_\theta$: drift field; $q_\theta$: target terminal density.
- $\beta, \lambda, \gamma$: weights trading off energy cost, PDE enforcement,
  and terminal matching. $\sigma$: diffusion strength. $T$: horizon.
- $\rho_T = \rho(\cdot, T)$: terminal density.

### Term by term

1. **First term.** $\rho \log(\rho/p_\theta)$ is a relative-entropy (KL-type)
   density: it pulls $\rho$ toward the model $p_\theta$.
   $\frac{\beta}{2}\|\nabla_x V_\theta\|^2$ is an energy/control cost on the
   potential's gradient. Together: "stay close to the model, cheaply."
2. **Second term.** The expression inside the norm is the Fokker–Planck
   residual: $\partial_t\rho + \nabla\cdot(\rho b_\theta) - \frac{\sigma^2}{2}\Delta\rho = 0$
   is the Fokker–Planck equation for the SDE $dX_t = b_\theta(X_t,t)\,dt + \sigma\,dW_t$.
   The $H^{-1}$ norm (dual Sobolev norm) is the natural norm for PDE residuals:
   it is weaker than $L^2$ and matches the variational structure of the
   equation. $\lambda$ sets how strictly $\rho$ must obey the dynamics.
3. **Third term.** Terminal KL matching: the final density $\rho_T$ must be
   close to the target $q_\theta$.

### Variation and optimality

Vary $\mathcal{F}$ with respect to $\rho$ (with $\int \rho\,dx = 1$,
$\rho \geq 0$ as constraints — note these are not written in the formula but
are required for $\rho$ to be a density). The first term contributes
$\log(\rho/p_\theta) + 1 + \frac{\beta}{2}\|\nabla V_\theta\|^2$ plus boundary
terms. The non-negativity constraint $\rho \geq 0$ must be handled
independently: the entropy integrand $\rho\log\rho \to 0$ as $\rho \to 0^+$,
so it is not a barrier — the Euler–Lagrange equation below holds on
$\{\rho > 0\}$, and the constraint needs a lower-semicontinuous extension of
the entropy at $\rho = 0$ (or a variational-inequality / KKT treatment). The $H^{-1}$ term is quadratic in the residual, so its variation
applies the adjoint Fokker–Planck operator to the residual (the $H^{-1}$
inner product is self-adjoint by construction). The optimality system is a
coupled forward–backward pair: the Fokker–Planck equation forward in time,
and an adjoint (Hamilton–Jacobi–Bellman-type) equation backward in time.

### Additional exam 1 (adjoint, variation, optimality, λ→∞ limit)

Conditions: $\Omega = \mathbb{R}^n$, $b_\theta$ smooth in space,
$\sigma > 0$ constant, $\rho$ a normalized density, $V_\theta$ independent
of $\rho$, variations decay at infinity.

- **A. Adjoint.** For $\mathcal{L}^*\rho = -\nabla\cdot(b_\theta\rho) + \frac{\sigma^2}{2}\Delta\rho$,
  the formal adjoint is $\mathcal{L}\phi = b_\theta\cdot\nabla\phi + \frac{\sigma^2}{2}\Delta\phi$
  (backward Kolmogorov operator; $\mathcal{L}^*$ acts on densities forward,
  $\mathcal{L}$ on observables backward). Formal only: strict operator theory
  needs domains, function spaces, and growth/Lipschitz conditions for the
  generator and SDE uniqueness.
- **B. Variation of the second term.** With $R(\rho) = \partial_t\rho - \mathcal{L}^*\rho$
  and $w = (-\Delta)^{-1}R(\rho)$ (well-defined since $\int R\,dx = 0$):
  $\delta J_2 = 2\lambda[\langle\delta\rho(T),w(T)\rangle - \langle\delta\rho(0),w(0)\rangle] - 2\lambda\int_0^T\langle\delta\rho,(\partial_t+\mathcal{L})w\rangle\,dt$,
  so $\delta J_2/\delta\rho = -2\lambda(\partial_t+\mathcal{L})w$.
- **C. Optimality system.** Interior:
  $\log(\rho/p_\theta) + 1 + \frac{\beta}{2}\|\nabla V_\theta\|^2 - 2\lambda(\partial_t+\mathcal{L})w + \mu(t) = 0$;
  terminal: $2\lambda w(T) + \gamma[\log(\rho_T/q_\theta)+1] = 0$;
  coupling: $\partial_t\rho = \mathcal{L}^*\rho - \Delta w$; initial $\rho(0)=\rho_0$
  (if $\rho(0)$ is free, $w(0)=0$, with the spatially-constant freedom fixed by
  the mean-zero Poisson convention). With $\psi = 2\lambda w$, $\psi$ is the
  Lagrange multiplier for the PDE constraint. The non-negativity constraint
  is independent (see above); the Euler–Lagrange equation holds on $\{\rho>0\}$.
- **D. λ→∞ limit.** The limit problem is PDE-constrained:
  minimize $J_1+J_3$ subject to $\partial_t\rho = \mathcal{L}^*\rho$.
  For fixed $\theta$ the FP solution is unique, so $\rho$ is slaved to $\theta$
  and the problem reduces to $\min_\theta[J_1(\rho^\theta,\theta)+J_3(\rho_T^\theta,\theta)]$.
  The limit is not guaranteed: tightness on $\mathbb{R}^n$, equi-coercivity,
  Γ-convergence, attainment, and convergence of the rescaled multiplier
  $\psi_\lambda = 2\lambda w_\lambda$ all need additional assumptions.

### When the second term is zero

Exactly when $\rho$ satisfies the Fokker–Planck equation with drift
$b_\theta$ and diffusion $\sigma$ — i.e. $\rho$ is the true law of the SDE
$dX_t = b_\theta\,dt + \sigma\,dW_t$. Then the problem reduces to pure
variational inference / optimal control over $\theta$ alone, and the
$\lambda$ term drops out.

### Caveats

- The $H^{-1}$ norm needs a specified operator (usually via $(I-\Delta)^{-1}$
  or a Riesz map) and a domain $\Omega$ with boundary conditions; without
  them the norm is undefined.
- $\rho \geq 0$ and $\int\rho = 1$ are implicit constraints.
- $\beta, \lambda, \gamma$ have no canonical values; the solution depends
  on them.

---

## 2. Multi-layer tensor nonlinear optimization

Cleaned form (the pasted version omits the minus sign in the first term):

$$\min_{\mathcal{W},\mathcal{Z}} \quad \frac{1}{2}\left\|\mathcal{X} - \mathcal{W} \times_1 Z_1 \times_2 Z_2 \times_3 Z_3\right\|_F^2 + \lambda\sum_{i=1}^{3}\|Z_i\|_* + \mu\|\mathcal{W}\|_1 + \eta\sum_{i\neq j}\operatorname{tr}\!\left(Z_i^\top L_{ij} Z_j\right)$$

$$\text{subject to} \quad Z_i^\top Z_i = I, \quad \operatorname{rank}(\mathcal{W}) \leq r$$

This is a Tucker decomposition with structured regularization.

### Variables

- $\mathcal{X}$: observed data tensor. $\mathcal{W}$: core tensor.
  $Z_i$: factor matrices (mode-$i$). $\times_i$: mode-$i$ product.
- $\|\cdot\|_F$: Frobenius norm (data fidelity). $\|\cdot\|_*$: nuclear norm
  (sum of singular values; induces low rank). $\|\cdot\|_1$: entrywise
  $\ell_1$ norm (induces sparsity).
- $L_{ij}$: graph Laplacian coupling modes $i$ and $j$ (manifold
  regularization). $\lambda, \mu, \eta$: regularization weights. $r$: rank cap.

### Classification

A **nonconvex, nonsmooth, manifold-constrained** optimization problem:
- Nonconvex: the multilinear product $\mathcal{W} \times_1 Z_1 \times_2 Z_2 \times_3 Z_3$
  is not jointly convex in $(\mathcal{W}, Z_1, Z_2, Z_3)$; the orthogonality
  constraints $Z_i^\top Z_i = I$ define Stiefel manifolds (nonconvex sets);
  the rank constraint is nonconvex.
- Nonsmooth: nuclear norm and $\ell_1$ norm are not differentiable at
  zero / at rank drops.

### Lagrangian and gradients

Lagrangian (with symmetric multipliers $\Lambda_i$ for orthogonality):

$$\mathcal{L} = \text{objective} + \sum_i \operatorname{tr}\!\left(\Lambda_i^\top (Z_i^\top Z_i - I)\right) + \text{(rank constraint via indicator or penalty)}$$

- Gradient w.r.t. $\mathcal{W}$: minus the residual tensor contracted with
  the factors, plus $\mu \cdot \operatorname{sign}(\mathcal{W})$
  (subgradient of $\ell_1$).
- Gradient w.r.t. $Z_i$: mode-$i$ unfolding of the residual, plus the
  nuclear-norm subdifferential, plus the coupling terms, projected onto the
  tangent space of the Stiefel manifold: the Riemannian gradient is
  $\operatorname{grad} - Z_i\,\operatorname{sym}(Z_i^\top \operatorname{grad})$.
  - Nuclear norm: $U \operatorname{sign}(\Sigma) V^\top$ (from the SVD
    $Z_i = U\Sigma V^\top$) is only the gradient when all singular values
    are positive. In general the subdifferential is
    $\partial\|Z_i\|_* = \{UV^\top + Q : U^\top Q = 0,\ QV = 0,\ \|Q\|_2 \leq 1\}$.
    It is a singleton $\{UV^\top\}$ only when $Z_i$ has full rank.
  - Coupling term: the sum $\sum_{i\neq j} \operatorname{tr}(Z_i^\top L_{ij} Z_j)$
    contains both the $(i,j)$ and the $(j,i)$ terms, so the gradient w.r.t. $Z_i$ is
    $\eta\sum_{j\neq i} (L_{ij} + L_{ji}^\top) Z_j$. Only when the coupling is
    symmetric ($L_{ji} = L_{ij}^\top$) does this reduce to $2\eta\sum_{j\neq i} L_{ij} Z_j$.
    Dimensions must be explicit: $Z_i \in \mathbb{R}^{n_i \times r}$,
    $L_{ij} \in \mathbb{R}^{n_i \times n_j}$, and the trace requires a common
    rank $r$ across factors.
- Rank constraint: an indicator function $\delta_{\operatorname{rank} \leq r}$
  is the right idea, but it is not a Lagrangian-multiplier constraint.
  The set $\{\operatorname{rank} \leq r\}$ is nonconvex, so KKT conditions do
  not apply directly; the constraint must be handled with generalized
  (Clarke) subdifferentials, proximal operators, or projection onto the
  rank-constrained set.

### Global optimality

**Not guaranteed to be found or certified — but a global minimizer exists.**
Nonconvexity does not negate existence: the objective is continuous and
coercive (the $\ell_1$ term bounds $\mathcal{W}$, the factors live on compact
Stiefel manifolds), so a global minimizer exists by Weierstrass. What is not
guaranteed is computing it or certifying that a point found is globally
optimal. In general only stationary points / local minima are attainable;
alternating minimization converges to stationary points only under
conditions — regularity of the objective (e.g. a Kurdyka–Łojasiewicz
property), (exact or controlled-inexact) subproblem solutions, and
boundedness of the iterates. Tensor rank problems are NP-hard in general,
and convex relaxations (nuclear norm) do not close the gap. Any claim of
global optimality needs extra structure (e.g. incoherence, restricted
isometry, or a specific initialization regime) and must be proved, not
assumed.

### Caveats

- "rank$(\mathcal{W})$" for a tensor is ambiguous: CP rank, Tucker
  (multilinear) rank, and tubal rank differ. The constraint is meaningless
  until the rank notion is fixed.
- $\|Z_i\|_*$ is the nuclear norm of a matrix; the $Z_i$ are matrices, so
  this is well-defined, but it regularizes each factor separately, not the
  tensor.
- $L_{ij}$ must be defined for every ordered pair $i \neq j$; its
  construction (which graph, which modes) is part of the model.

---

## 3. Quantum state evolution with non-commuting operators (Lindblad / GKSL)

Cleaned form (the pasted version omits the commutator brackets):

$$\frac{d\rho}{dt} = -\frac{i}{\hbar}[H(t),\rho] + \sum_{k=1}^{N}\gamma_k \left( L_k\rho L_k^\dagger - \frac{1}{2}\{L_k^\dagger L_k,\rho\} \right) + \sum_{j=1}^{M}\eta_j \left( A_j\rho A_j^\dagger - \frac{1}{2}\{A_j^\dagger A_j,\rho\} \right)$$

This is the Gorini–Kossakowski–Sudarshan–Lindblad (GKSL) master equation.

### Variables

- $\rho$: density matrix (positive semidefinite, trace 1). $H(t)$: Hamiltonian.
- $L_k, A_j$: jump / Lindblad operators (e.g. decay, dephasing, pumping channels).
- $\gamma_k, \eta_j$: rates (must be real, and $\geq 0$ for complete positivity).
- $[\cdot,\cdot]$: commutator; $\{\cdot,\cdot\}$: anticommutator.

### Term by term

1. **Unitary term** $-\frac{i}{\hbar}[H,\rho]$: coherent evolution (von Neumann
   equation). The unitary term alone preserves the eigenvalues of $\rho$
   (hence its purity $\operatorname{Tr}(\rho^2)$). With the dissipators
   included, eigenvalues and purity are generally not preserved.
2. **Dissipators**: each $L_k\rho L_k^\dagger - \frac12\{L_k^\dagger L_k,\rho\}$
   is a Lindblad-form dissipator describing Markovian decoherence/dissipation
   (spontaneous emission, dephasing, thermalization depending on $L_k$).
   The two sums are structurally identical; splitting them into $L$ and $A$
   is a modeling choice (e.g. different baths or different physical
   processes), not a mathematical distinction.

### Trace preservation (proof)

$\operatorname{tr}\frac{d\rho}{dt} = 0$ term by term:
- $\operatorname{tr}[H,\rho] = \operatorname{tr}(H\rho) - \operatorname{tr}(\rho H) = 0$
  by cyclicity of the trace.
- $\operatorname{tr}(L\rho L^\dagger) = \operatorname{tr}(L^\dagger L\rho)$ by
  cyclicity, and $\operatorname{tr}\{L^\dagger L,\rho\}/2 = \operatorname{tr}(L^\dagger L\rho)$,
  so each dissipator has trace zero.
Hence $\operatorname{tr}\rho(t) = \operatorname{tr}\rho(0) = 1$ for all $t$.
Note trace preservation holds for any values of $\gamma_k, \eta_j$ (even
complex ones); it is the other properties that constrain the rates. This is
a formal statement about the linear operator; whether such an equation
counts as a physical GKSL generator is a separate question.

### Hermiticity

If $\rho^\dagger = \rho$, $H^\dagger = H$, and $\gamma_k, \eta_j$ are real,
then $d\rho/dt$ is Hermitian: $[H,\rho]^\dagger = -[H,\rho]$, so
$(-\frac{i}{\hbar}[H,\rho])^\dagger = -\frac{i}{\hbar}[H,\rho]$;
$(L\rho L^\dagger)^\dagger = L\rho L^\dagger$ and
$\{L^\dagger L,\rho\}^\dagger = \{L^\dagger L,\rho\}$. If any rate is
complex, Hermiticity fails.

### Complete positivity and quantum consistency

The GKSL theorem: an equation of this form with $\gamma_k, \eta_j \geq 0$
generates a completely positive trace-preserving (CPTP) semigroup — the
evolution is a valid quantum channel at every time (Markovian dynamics).
If any rate is negative, complete positivity can fail (the map may still be
positive but not completely positive, i.e. it can produce unphysical states
when the system is entangled with an ancilla) — but a negative rate does not
necessarily break CP: it depends on the combination of dissipators and on
the properties of the time-local generator. For time-dependent generators,
non-negative rates at every time give CP-divisible dynamics; negative rates
can signal a break of CP-divisibility, but that is not the same as the full
time-evolution map being non-CPTP. Time-dependent rates that go negative are
associated with non-Markovian dynamics and require a different framework.

---

## 4. Hamilton–Jacobi–Bellman equation in stochastic control (with jumps)

$$\begin{aligned}
0 = \frac{\partial V}{\partial t} + \inf_{u\in\mathcal{U}} \Bigg\{ & c(x,u,t) + \nabla_x V^\top f(x,u,t) + \frac12 \operatorname{tr}\!\left( G(x,u,t)\,G(x,u,t)^\top \nabla_x^2 V \right) \\
& + \int_{\mathbb{R}^n} \left[ V(x+z,t) - V(x,t) - \mathbf{1}_{\{\|z\|<1\}} \nabla_x V^\top z \right] \nu(dz) \Bigg\}
\end{aligned}$$

The HJB equation for a controlled jump-diffusion:
$dX_t = f\,dt + G\,dW_t + \text{jumps}$ with Lévy measure $\nu$.

### Variables

- $V(x,t)$: value function (optimal expected remaining cost from $(x,t)$).
- $u \in \mathcal{U}$: control. $c$: running cost. $f$: drift. $G$: diffusion
  matrix. $\nu$: Lévy jump measure. $T$: horizon.

### Term by term

- $\partial V/\partial t$: the time variation of the value function — not
  necessarily decay; it can increase depending on time-dependent costs or
  the terminal condition.
- $c(x,u,t)$: instantaneous running cost of applying control $u$.
- $\nabla_x V^\top f$: advection — how the drift moves the value.
- $\frac12\operatorname{tr}(GG^\top\nabla_x^2 V)$: diffusion (Itô) term —
  second-order, local, from the Brownian part.
- The integral is the **jump term**: the expected change of $V$ when a jump
  of size $z$ occurs, minus the compensator
  $\mathbf{1}_{\{\|z\|<1\}}\nabla_x V^\top z$ for small jumps (Lévy–Itô
  decomposition: small jumps are compensated, large jumps are not).

### Diffusion vs jumps

- Diffusion is continuous and local: it contributes a second derivative at
  $x$ only, and paths are continuous (Gaussian increments).
- Jumps are nonlocal: the integral samples $V$ at all $x+z$, paths are
  discontinuous, and the jump measure can have heavy tails.
  Analytically this turns the PDE into a partial integro-differential
  equation (PIDE).

### Optimal control

The optimal feedback control is the minimizer:
$u^*(x,t) = \arg\min_{u} \{\cdots\}$ (the bracket). Under regularity, the
value function solves the HJB equation and $u^*$ is optimal (verification
theorem). In practice the infimum is computed pointwise once $V$ and its
derivatives are known. Existence of the minimizer itself needs compactness
of $\mathcal{U}$ or lower semicontinuity of the bracket in $u$; and when
$V$ is only a viscosity solution, the verification theorem's assumptions
must be checked — a smooth $V$ cannot simply be substituted in.

### Terminal condition and existence

- Terminal condition: $V(x,T) = g(x)$, the terminal cost.
- Existence/uniqueness needs: Lipschitz and growth conditions on $f, G, c$;
  integrability $\int (1 \wedge \|z\|^2)\,\nu(dz) < \infty$; and the
  **viscosity solution** framework, because $V$ is typically nonsmooth
  (classical $C^{1,2}$ solutions rarely exist). Uniqueness follows from a
  comparison principle. Note the Lévy integrability condition alone does not
  guarantee existence and uniqueness — continuity of the coefficients,
  growth conditions, and the comparison principle are also needed.
- Note: as written, $\nu(dz)$ does not depend on $u$. If the jump intensity
  is controlled, $\nu$ must be $\nu_u(dz)$ and the infimum covers it too.

---

## 5. Information-geometry adaptive learning (integrated equation)

$$\begin{aligned}
\theta_{t+1} = \theta_t - \alpha_t \left( F(\theta_t)+\varepsilon I \right)^{-1} \nabla_\theta \Bigg[ & \mathbb{E}_{x\sim p_{\theta_t}}\!\left[\ell(x,\theta_t)\right] + \beta\, D_{\mathrm{KL}}\!\left(p_{\theta_t}\,\|\,p_{\theta_{t-1}}\right) + \gamma\, \operatorname{Tr}\!\left( F(\theta_t)^{-1} \nabla_\theta^2\ell \right) \Bigg] \\
& + \delta_t \int_{\Theta} K(\theta_t,\phi)\, \nabla_\phi\log p_\phi(x)\, d\mu(\phi)
\end{aligned}$$

**Status: this is a constructed composite for teaching, not a single
established theory.** Its value as an exam question is exactly that the
student must test whether the construction is mathematically sound. The
analysis below explains the intended meaning of each piece and then lists
the gaps.

### Variables

- $\theta_t$: parameters at step $t$. $\alpha_t$: step size.
- $F(\theta)$: Fisher information matrix.
  $F = \mathbb{E}[\nabla\log p_\theta \cdot \nabla\log p_\theta^\top]$.
- $\ell(x,\theta)$: loss. $p_\theta$: model distribution.
- $\varepsilon, \beta, \gamma, \delta_t$: damping, KL weight, curvature
  weight, kernel-term weight. $K$: kernel. $\mu$: a measure on parameter
  space (e.g. a particle distribution).

### Term by term

1. **Fisher information matrix.** $F$ is the Riemannian metric of the
   statistical manifold: it measures how distinguishable nearby
   distributions are (local KL geometry). $(F+\varepsilon I)^{-1}\nabla$ is
   a **natural gradient** step: steepest descent in KL geometry rather than
   Euclidean geometry, invariant to smooth reparameterization. $\varepsilon I$
   is Tikhonov damping (Levenberg-style) that also regularizes a singular $F$.
2. **KL regularization.** $\beta D_{\mathrm{KL}}(p_{\theta_t}\|p_{\theta_{t-1}})$
   penalizes moving far from the previous iterate's distribution — a
   trust-region / proximal term (same idea as TRPO/PPO trust regions and
   mirror descent). $\beta$ controls how conservative each step is.
   Time-index subtlety: the KL term compares the current $\theta_t$ with the
   past $\theta_{t-1}$; it does not directly constrain the next iterate
   $\theta_{t+1}$. The update adds a gradient pulling back toward the
   previous iterate, which is not identical to a standard proximal update or
   a TRPO trust-region constraint on $\theta_{t+1}$.
3. **Trace term.** $\gamma\operatorname{Tr}(F^{-1}\nabla^2_\theta\ell)$ is a
   curvature-aware regularizer: the trace of (inverse Fisher × Hessian)
   summarizes the loss curvature relative to the information geometry, and
   is related to flatness / generalization arguments. Note the Hessian's
   argument and expectation are not specified in the formula (see gaps).
4. **Kernel term.** $\delta_t \int K(\theta_t,\phi)\nabla_\phi\log p_\phi(x)\,d\mu(\phi)$
   is a Stein-type / kernel-smoothed score: it adds a nonlocal drift
   pulling $\theta$ along kernel-weighted scores of other parameter values
   (compare Stein variational gradient descent, SVGD). If $\mu$ is a particle
   distribution, this is an ensemble/population-driven update (attraction or
   repulsion depending on $K$ and $\mu$).

### Relation to natural gradient

With $\beta = \gamma = \delta_t = 0$, the update is exactly natural gradient
descent with damping: $\theta_{t+1} = \theta_t - \alpha_t (F+\varepsilon I)^{-1}\nabla_\theta \mathbb{E}[\ell]$.
The other terms are additions on top of natural gradient, not replacements.

### Instability as $\varepsilon \to 0$

As $\varepsilon \to 0$, $(F+\varepsilon I)^{-1}$ approaches $F^{-1}$: if $F$
is singular or ill-conditioned, the inverse blows up and steps explode along
low-information directions (directions the data barely constrains). Estimated
$F$ is also noisy, and inversion amplifies that noise. In practice
$\varepsilon$ must stay bounded away from zero (or use a pseudo-inverse /
spectral cutoff).

### Gaps and validity questions (the point of the problem)

- **Hessian ambiguity.** $\nabla^2_\theta\ell$ — Hessian of the loss at what
  point, and under what expectation? Without that, the trace term is not
  defined.
- **Double-counted geometry.** A KL trust region and a natural-gradient
  preconditioner both encode the same local geometry; using both needs
  justification, or one of them is redundant.
- **The kernel term's $x$ and $\mu$.** Is $x$ fixed, sampled, or averaged?
  What is $\mu$ — a fixed prior, the empirical particle distribution, or
  something else? The term's meaning changes completely with the answer.
- **Expected-loss gradient.** $\nabla_\theta \mathbb{E}_{x\sim p_\theta}[\ell(x,\theta)]$
  is not just the expected gradient of $\ell$: the distribution itself
  depends on $\theta$, so (under regularity conditions for exchanging
  differentiation and expectation) a score-function term appears,
  $\nabla_\theta \mathbb{E}[\ell] = \mathbb{E}[\nabla_\theta\ell + \ell\,\nabla_\theta\log p_\theta(x)]$
  (log-derivative trick).
- **Third derivatives.** $\nabla_\theta$ of the trace term involves
  $\nabla_\theta F^{-1} = -F^{-1}(\nabla_\theta F)F^{-1}$ — third derivatives
  of the log-likelihood in general, with the exact order depending on the
  type of $\ell$ — which are expensive and rarely available. This affects
  differentiability and numerical stability, not just computational cost.
- **No convergence statement.** Convergence would need schedules for
  $\alpha_t, \beta, \gamma, \delta_t$ and regularity conditions; none are
  given, so no convergence claim can be made from the formula alone.
- **Dimensional consistency.** Each bracket term must be a scalar function
  of $\theta$ whose gradient is a vector in the same space; the trace term
  is a scalar, fine, but its $\theta$-dependence runs through both $F$ and
  the Hessian, which the notation hides.

A good answer to this problem states these gaps explicitly rather than
deriving consequences from an ill-defined formula. Keep interpretation and
proof of validity distinct: a correct conceptual explanation of a term does
not by itself establish that the formula is mathematically valid — the
time-index issue in the KL term is an example of a problem that only shows
up when the indices are tracked exactly.

---

## Sources and standard references

- Variational inference / free energy: Jordan, Ghahramani, Jaakkola, Saul
  (1999); Wainwright & Jordan (2008), *Graphical Models, Exponential
  Families, and Variational Inference*.
- Fokker–Planck and stochastic control: Øksendal, *Stochastic Differential
  Equations*; Fleming & Soner, *Controlled Markov Processes and Viscosity
  Solutions*.
- Tensor decompositions: Kolda & Bader (2009), "Tensor Decompositions and
  Applications", *SIAM Review*.
- Lindblad / GKSL: Lindblad (1976); Gorini, Kossakowski, Sudarshan (1976);
  Breuer & Petruccione, *The Theory of Open Quantum Systems*.
- HJB with jumps: Øksendal & Sulem, *Applied Stochastic Control of Jump
  Diffusions*; Barles, *Solutions de viscosité des équations de
  Hamilton-Jacobi*.
- Information geometry / natural gradient: Amari (1998), "Natural Gradient
  Works Efficiently in Learning", *Neural Computation*; Amari, *Information
  Geometry and Its Applications*; Martens (2020) on second-order optimization.
- SVGD: Liu & Wang (2016), "Stein Variational Gradient Descent", NeurIPS.
