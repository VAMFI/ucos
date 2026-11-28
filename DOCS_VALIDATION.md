# Documentation validation

This documentation overlay was prepared from the original UCoS v0.4 Markdown, v0.4 kit, the archived smoke REPORT.md and the project’s earlier experiment summaries.

## Passed

- Exact SHA-256 of the canonical v0.4 protocol (`e4206e69...68b9`) and frozen historical protocols (`v0.1`–`v0.3`).
- All manifest entries across `benchmarks/v0.2`, `v0.3`, `v0.4`, and `v0.4.2`, plus offline self-tests (`v0.1` smoke, `v0.2` 32/32, `v0.3` 26/26, `v0.4` 28/28, `v0.4.2` 7 tests / 1 skipped without `--legacy-results`).
- Five archived v0.4 arm aggregates (formal pass count, planned trials, sessions, mean seconds, output tokens) matched against `evidence/v0.4-report.md`.
- Relative Markdown and HTML links, unique HTML IDs, consistent embedded evidence JSON, v0.4 aggregate totals, and zero PII/local-path/secret leaks (`scripts/check_docs.py`, `scripts/check_release_hygiene.py`).
- Local JavaScript behavior with a minimal DOM test double (`scripts/check_ui.mjs`): host/scope choices and safe prompt, copy action, seven representative routing branches, promotion/reset, all five evidence views.
- Live browser rendering and interactive smoke check on Apple Silicon macOS (`http://127.0.0.1:8765/`): 0 console/page errors, zero horizontal document overflow at `1440×1000` (`1440/1440`), `390×844` (`390/390`), and `360×844` (`360/360`), verified host/scope switching (`codex` global + `antigravity` workspace), live copy action (`Prompt copied.`), routing branches, promotion gate check/reset, and all five evidence tabs (`v0.1`–`v0.4.2`).

## Scope & limits

No live model inference or host configuration writes were performed during documentation validation. Earlier/later aggregate claims are labeled as historical summaries; the v0.4.2 runner-only pilot does not demonstrate protocol efficacy. This public repository contains Apache-2.0 licensed protocols, benchmarks, and sanitized summaries; raw machine experiment logs remain private.
