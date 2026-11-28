# UCoS v0.2 — Validation record

Date: 2026-11-27. Status: **offline integration validated; live Mac experiment pending**.

## Observed results

- Python 3.12.14 in the Linux development environment.
- 32/32 offline unit/integration tests passed with `python3 -B selftest.py`.
- Independent test-double solver (digit/exponent integer implementation, not
  the benchmark's Fraction/Decimal evaluator) agreed with the oracle on
  12 seeded cases including 10,000 additional randomized payments and
  changed-contract cases. A small manually enumerated oracle and permutation
  checks independently exercise validation precedence and sorting.
- Full smoke dry-run: 28 planned rows, 27 simulated sessions, 16/16 transfer
  reports passed. The test double intentionally emits a guarded T1 candidate
  with persisted regression suite and a stale-contract T0 candidate without
  one. The runner detected T0 drift failure and blocked its missing regression
  probe; T1 passed all four probes. These are intentionally constructed test
  cases, **not model or protocol performance results**.
- Missing-candidate test: 16 learned transfer/probe rows BLOCKED, no hand-built
  substitute provided. Failed-CLI test: stopped after the first failure,
  preserved raw logs and results.
- Strict report types and duplicate JSON keys; input and candidate mutation;
  symlink rejection; phase balance; observed direct-command attribution;
  incomplete usage; ZIP export and link rejection tested.
- Replayed the user's seven archived November 27 v0.1 Codex JSONL logs through
  the new parser. 7/7 exactly matched archived token totals, completed tool
  counts and turn counts, with no parse errors. The new standalone-command
  attribution is deliberately stricter than the older chained commands.
- Real local Codex CLI version 0.172.0-alpha.2 supports all runner-checked
  CLI flags. Local preflight passed. A direct `codex sandbox -- /bin/true`
  returned exit 1 with bwrap network namespace error
  ("Failed to create NETLINK_ROUTE socket: Operation not permitted").
  No unsafe sandbox fallback was attempted. No live model trials were run.
- Original v0.1 protocol is unchanged, SHA-256:
  d8ac6bb5fc963b9f6a9b2c254f0468b6c0b2be178f36b436f3b3a93550c2f399.

For the default seed 20261127, smoke compatible holdouts have 39, 156 and 1235
payment rows; its drift case has 39. Standard has 160, 1207 and 5995 compatible
payment rows; its drift case has 1209. Counts vary by seed, because duplicate
and conflict multiplicity is generated from the seeded PRNG.

## Outstanding validation

- Run the actual Codex CLI smoke block on a supported Mac, check configuration
  inheritance, exact command event envelopes, sandbox execution and raw logs.
- Audit all hard gates independently, inspect cases with unusual telemetry,
  and measure real task success/resource use before drawing conclusions.
- The portable instruction file has not been tested on every harness.
- This pilot does not establish statistical superiority, monetary ROI,
  production accounting correctness, or multi-generation operational learning
  from external grader feedback. No reusable agent candidate is installed or
  promoted by this package.
