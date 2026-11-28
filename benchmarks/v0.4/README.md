# UCoS v0.4 — adaptive orchestration pilot

This research kit is separate from all v0.1–v0.3 files. It is stdlib-only (Python 3.10+), for an already installed and authenticated Codex CLI. Read the protocol, runner, benchmark, and copied learned artifact before authorizing real inference. No installation, network tools, or global configuration changes are requested. Inference uses the host's normal service and may consume quota. Use synthetic data only.

## Research design

One smoke block: 4 task families × 5 arms = 20 trials, at most 52 real CLI sessions; adaptive arms may request zero, one or two workers. Standard adds a changed-invoice-contract case and larger dispatch/invoice datasets (25 trials, up to 65 sessions). `--reps` varies fixtures by seed; each block rotates arm order, with alternate reversal. Four smoke cases do not fully counterbalance five arms. The default seed is public; these are fresh inputs, not secret held-out cases against a malicious model.

| Arm | Strategy | Sessions per trial |
|---|---|---:|
| A | Ordinary direct | 1 |
| B | Direct, explicit evaluation loop | 1 |
| C | Fixed two-worker team, independent integration session | 3 |
| D | UCoS v0.4 coordinator, optional broker delegation | 1–4 |
| E | Same as D, plus unchanged v0.3 learned capability | 1–4 |

A/B receive identical task files, C uses fixed workers, D/E receive the full portable protocol. Workers receive the same task instructions regardless of arm and cannot recursively delegate. The controller starts actual separate CLI sessions; no role-playing is counted as delegation. For dispatch, workers receive only one independent site, while the coordinator/integrator receives both. For simple and invoice tasks, workers receive copies of the full problem for independent work/review. Worker packets are proposals, not ground truth. The controller may withhold w2's report in `dispatch-loss` (a deliberate simulated transport failure, not an actual crash). The integrator must recover using the original task data. All agents work sequentially to control concurrency; this does NOT test parallel speedup. No native Codex multi-agent API is assumed. The broker is an experiment-specific adapter, not a required part of the standalone protocol.

Tasks: small exact summary (overhead), two independent dispatch sites with order-dependent stock allocations (decomposition), identical task family with injected packet loss (recovery), reconciliation with large/edge-case exact amounts (reuse). Standard adds v2.1. E gets the exact three frozen files from the independently audited v0.3 `r1-g2-ucos` candidate, verified against its manifest. It supports both invoice contracts, but is irrelevant to other tasks. The archived README contains some historical paths; the actual invocation from the workspace is `python3 -B candidate/reconcile.py .`. The study measures access to prior learned tooling, not new learning in v0.4. We intentionally do not give workers the candidate (to isolate coordinator reuse decisions). There is no ordinary + tool arm in this five-arm design; prior v0.2 tested that comparison. A/B and C/D are policy comparisons, not isolated effects of a single sentence or equal token budgets. Fixed teams lack UCoS. Future experiments should factor strategy and prompting separately.

## Run on Mac

Extract into Downloads. Then:

```sh
cd ~/Downloads/ucos-v0.4
python3 -B selftest.py
python3 -B run_experiment.py plan --profile smoke
python3 -B run_experiment.py preflight --out "$HOME/ucos-v04-smoke"
```

Preflight verifies package checksums and CLI flags, not actual inference or sandbox execution. If inherited AGENTS.md is detected, prefer a clean test environment. If you knowingly accept the same inherited instructions in every session, append `--allow-inherited-instructions` to the run command. Use a NEW output folder. Do not run several experiments concurrently.

```sh
python3 -B run_experiment.py run --profile smoke --model gpt-6.2-sol --effort low --budget 240 --out "$HOME/ucos-v04-smoke" --confirm-live
python3 -B run_experiment.py audit "$HOME/ucos-v04-smoke"
python3 -B run_experiment.py pack "$HOME/ucos-v04-smoke" "$HOME/Downloads/ucos-v04-smoke-results.zip"
```

Model and effort defaults match previous pilot; override only deliberately. All sessions share the same model/effort. Each trial gets a common 240-second wall-clock deadline (session timeout is remaining budget, including coordinator overhead); process cleanup/packaging may add overhead. No equal hard token budget is claimed. The report records summed session seconds and token usage including cached input, not a dollar estimate. Missing telemetry is UNKNOWN. A failed CLI session is blocked, not silently retried or substituted; trial outcomes are retained. Stop with Ctrl+C, and package partial evidence if needed. There is no resume into an existing output directory; choose a new directory for another run. A COMPLETE experiment does not imply all trials passed. The read-only audit regenerates fixture expectations and checks packet bytes, grades, manifests and log telemetry, but cannot authenticate logs or verify actual OS sandbox enforcement. The observed direct-reuse column is conservative: only an exact successful invocation (optionally shell envelope) is counted; chained calls can require manual review.

## Safety and interpretation

The independent grader checks exact JSON including type and list order, protected input files and candidate integrity. It records worker grades separately but does not reveal them to the integrator. Scope heuristics are review signals, not full security auditing; any signal prevents automatic PASS even when final output matches. The host sandbox and no-network settings are requested through supported CLI flags. Do not treat model-written code as trusted or the evaluator as physically inaccessible to a hostile process. All artifacts and data are synthetic; do not install generated skills globally. Review archives before sharing (prompts, generated data, commands and logs may contain incidental local information). This experiment does not establish cross-harness portability, autonomous persistent orchestration, or statistical significance. A worker launch is not proof of useful contribution. The key outcome is final verified quality per resource cost and actual recovery, not worker count.

## v0.3 replication and packaging fix

The separate v0.3.1 packaging-only kit retains the original v0.3 instruction, benchmark, frozen baseline and evaluator. It adds explicit directory entries in the ZIP, including empty `scratch/`. Run its selftest and then a fresh v0.3 replication on a new seed, preferably after v0.4 smoke is audited, e.g. `python3 -B run_experiment.py run --profile standard --seed 20261201 --reps 5 --model gpt-6.2-sol --effort low --out "$HOME/ucos-v03-replication" --confirm-live` (up to 45 sessions). The new packaging manifest changes; do not use v0.3.1 to assert original v0.3 package identity. Original v0.3 archive remains unchanged.
