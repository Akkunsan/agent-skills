# Agent Skills

Original agent skills (Agent Skills format: a folder with `SKILL.md`) that
work with any agent supporting the format — Claude Code, Codex, Pi, OpenCode,
Cline, and others. Copy a skill folder into your agent's skills directory
and follow its `SKILL.md`.

## Skills

| Skill | What it does |
|---|---|
| [big-number-calc](big-number-calc/) | Computes huge integers exactly (factorials, factorization, Euler's totient, Pell equations, Bernoulli numbers, and more), plus exact fractions and 50-digit decimals (pi, e, sqrt, exp, ln), and explains five graduate-level formulas (variational free energy, tensor optimization, Lindblad dynamics, stochastic HJB, information geometry). Every result is verified, with the independence and strength of the check depending on the command; computation is adaptively parallel, deferred (digit counts without materializing the value), and cached, with run receipts for reproducibility. Never answers from memory — always runs the script. Regression tests ship in `big-number-calc/tests/` (394 checks, including systematic tamper tests: of 188 tamper checks, 152 catch a tamper, 7 are known gaps (5 caught only under `--verify`, 2 above the `--verify` range), 6 confirm design skips, and 23 confirm fixed regressions). |
| [constrained-ios-device-troubleshooting](constrained-ios-device-troubleshooting/) | Diagnoses technical problems on constrained iOS devices through prerequisite-gated routes and phone-safe commands — built from real on-device troubleshooting (screenshots as deciding evidence, one copy-pasteable command at a time, installed vs. actually-launches kept separate). |
| [noob](noob/) | Autonomous bug-discovery and analysis skill. Runs disorderly trials (abnormal inputs, extreme values, random operation order) to find bugs, then traces root causes, hunts similar bugs, explores bug chains, proposes fixes, and re-verifies after the fix. A shared bug-report pool (critical-defect pool + bug-origin pool) accumulates findings from every NOOB user, with error-consistency verification before any report is registered. Status (2026-12-27): `.noob` file exchange is NOT yet operational in this repository. The NOOB Binary Standard (`.noob` writer/parser, protocol verification with Ed25519 signatures, hierarchical archive) is implemented and tested locally, but its scripts (`noob/scripts/noob_binary.py`, `noob_protocol.py`, `noob_archive.py`) are not published here yet — only `noob_pool.py` and `noob_run.py` are. There is also no transport for `.noob` files between users yet (no registry, server, or exchange endpoint; the pool currently shares reports via GitHub Issues and local JSON import only, and cannot ingest `.noob` files). Until those land, do not expect `.noob` files to move between NOOB users. |

## Originality

Everything in this repository is original work written here, licensed under
the MIT License (see [LICENSE](LICENSE)). No copied third-party skills are
included. `big-number-calc` implements standard
number-theory algorithms from scratch.
