# UCoS Benchmark Kits (v0.1 – v0.4.2)

[Back to README](../README.md) · [Evaluation & research evidence](../docs/EVALUATION.md) · [Sanitized experiment reports](../evidence/README.md)

These standalone, standard-library Python benchmark kits reproduce the controlled experiments documented in [docs/EVALUATION.md](../docs/EVALUATION.md). They are **not required** for ordinary daily use of the [UCoS v0.4 Markdown protocol](../docs/protocol/universal-chief-of-staff-v0.4.md).

## Kits included

| Kit | Research focus | Integrity check | Offline validation command |
| --- | --- | --- | --- |
| [v0.1](v0.1/) | Operational learning & transfer | — | `python3 -B benchmarks/v0.1/ucos-learning-transfer-test.py self-test` |
| [v0.2](v0.2/) | Compatibility guards, drift rejection & 4-arm transfer | `MANIFEST.sha256` | `(cd benchmarks/v0.2 && shasum -a 256 -c MANIFEST.sha256 && python3 -B selftest.py)` |
| [v0.3](v0.3/) | Multi-generation revision & fail-closed rollback | `MANIFEST.sha256` | `(cd benchmarks/v0.3 && shasum -a 256 -c MANIFEST.sha256 && python3 -B selftest.py)` |
| [v0.4](v0.4/) | Adaptive orchestration vs. fixed teams (5 arms) | `MANIFEST.sha256` | `(cd benchmarks/v0.4 && shasum -a 256 -c MANIFEST.sha256 && python3 -B selftest.py)` |
| [v0.4.2](v0.4.2/) | v0.4.1 evidence overlay + parallel specialist runner pilot | `MANIFEST.sha256` | `(cd benchmarks/v0.4.2 && shasum -a 256 -c MANIFEST.sha256 && python3 -B offline_tests.py)` |

## Safety & reproducibility notes

- **Offline checks are zero-cost and deterministic:** All commands in the table above run purely locally with zero network access, credentials, or model inference.
- **Live runs require explicit authorization:** Live Codex CLI experiments (`--confirm-live`) invoke real model sessions that consume account quota. Always inspect `plan` and `preflight` first, write outputs to a fresh directory **outside** this repository, and keep raw run archives scrubbed or private.
- **Immutability:** Do not edit files inside frozen benchmark kits (`v0.2`–`v0.4.2`); their `MANIFEST.sha256` files are verified continuously in CI. Propose future benchmarks under a new version directory.
