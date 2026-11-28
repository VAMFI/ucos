# Sanitized Experimental Evidence (v0.1 – v0.4.2)

[Back to README](../README.md) · [Evaluation & research evidence](../docs/EVALUATION.md) · [Benchmark kits](../benchmarks/README.md)

This directory contains sanitized summary reports from the pilot experiments executed on Apple Silicon macOS with `codex-cli 0.172.0` (`gpt-6.2-sol`), alongside machine-readable aggregates in [docs/research-data.json](../docs/research-data.json).

**Privacy boundary:** Full raw experiment archives (`workspaces/`, `logs/`, `events.jsonl`, `meta.json`) contain local filesystem paths, workstation hostnames, and full CLI transcripts. They are intentionally retained privately rather than committed to this public repository. Their original SHA-256 digests are recorded below for provenance.

## Reports & private-archive digests

| Experiment | Summary report | Model & effort | Control / confound note | Private raw archive SHA-256 |
| --- | --- | --- | --- | --- |
| **v0.1** learning transfer | [v0.1-report.md](v0.1-report.md) | `gpt-6.2-sol` (`low`) | 7 isolated sessions (`--ignore-user-config --ephemeral`) | `1fb1ba74aae2036ae71ef455b46993fd131e8c87b881511b0fe22e8b35072058` |
| **v0.2** guarded reuse | [v0.2-report.md](v0.2-report.md) | `gpt-6.2-sol` (`low`) | 27 sessions; inherited `AGENTS.md` accepted | `d27ad2bad4c16fa7e4981fa745ed9e5ef93dd88c946431608b90fa712ca8b1b6` |
| **v0.3** multi-generation | [v0.3-report.md](v0.3-report.md) | `gpt-6.2-sol` (`low`) | 9 sessions; inherited `AGENTS.md` accepted; read-only `audit` PASS | `a6a5fda354024b39f223cec593e26b93039c2cff71fb4f861677f3c40b1c6ace` |
| **v0.4** adaptive orchestration | [v0.4-report.md](v0.4-report.md) | `gpt-6.2-sol` (`low`) | 20 trials / 28 sessions; inherited `AGENTS.md` accepted; 19 PASS, 1 REVIEW | `6e0ea34cea92abfaedb1641bedd988a2738782cc56c60eae39dc75b0600ad9a7` |
| **v0.4.1** archive overlay | [v0.4.1-archive-overlay.json](v0.4.1-archive-overlay.json) | Read-only static audit | Reproduces all 20 v0.4 verdicts; historical REVIEW preserved | — |
| **v0.4.2** parallel runner pilot | [v0.4.2-report.md](v0.4.2-report.md) | `gpt-6.2-sol` (`medium`) | 16 trials / 40 sessions; zero inherited instructions; **protocol disabled in all arms** | `e88158505713bd61ba43209d083b881eb27060a26f4cab057d00d0fd13731b1e` |

All results above are small, pilot-scale, synthetic runs from one CLI harness and model family. Do not treat them as statistically generalizable or production-validated outcomes.
