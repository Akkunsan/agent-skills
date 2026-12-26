# Agent Skills

Original agent skills (Agent Skills format: a folder with `SKILL.md`) that
work with any agent supporting the format — Claude Code, Codex, Pi, OpenCode,
Cline, and others. Copy a skill folder into your agent's skills directory
and follow its `SKILL.md`.

## Skills

| Skill | What it does |
|---|---|
| [big-number-calc](big-number-calc/) | Computes huge integers exactly (factorials, factorization, Euler's totient, Pell equations, Bernoulli numbers, and more), plus exact fractions and 50-digit decimals (pi, e, sqrt, exp, ln), and explains five graduate-level formulas (variational free energy, tensor optimization, Lindblad dynamics, stochastic HJB, information geometry). Every result is independently verified; computation is adaptively parallel, deferred (digit counts without materializing the value), and cached, with run receipts for reproducibility. Never answers from memory — always runs the script. Regression tests ship in `big-number-calc/tests/` (320 checks, including systematic tamper tests: of 138 tamper checks, 111 catch a tamper, 17 confirm known gaps, 6 confirm design skips, and 4 confirm fixed regressions). |
| [constrained-ios-device-troubleshooting](constrained-ios-device-troubleshooting/) | Diagnoses technical problems on constrained iOS devices through prerequisite-gated routes and phone-safe commands — built from real on-device troubleshooting (screenshots as deciding evidence, one copy-pasteable command at a time, installed vs. actually-launches kept separate). |

## Originality

Everything in this repository is original work written here, licensed under
the MIT License (see [LICENSE](LICENSE)). No copied third-party skills are
included. `big-number-calc` implements standard
number-theory algorithms from scratch.
