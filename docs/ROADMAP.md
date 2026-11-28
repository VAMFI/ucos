# Roadmap & open research

[Back to README](../README.md) · [Interactive guide](index.html#roadmap)

The release labels indicate research milestones, not a promise of delivery or proof of readiness.

| Phase | Status | Exit evidence |
| --- | --- | --- |
| v0.1 — transfer | Pilot completed | Reusable capability invoked on fresh compatible tasks; efficiency gains measured. |
| v0.2 — safety gates | Pilot completed | Compatibility failure and prior-output preservation, persisted regressions. |
| v0.3 — generations | Pilot completed | Separate baseline, candidate, evaluator and promotion decisions; rollback path exercised offline. |
| v0.4 — adaptive orchestration | Pilot completed | Matched work, actual sessions, recovery and routing evidence. Useful adaptive delegation not yet demonstrated. |
| v0.4.1 / v0.4.2 | Reported runner maintenance/pilot | Historical verdicts preserved; actual protocol effect unmeasured in v0.4.2. |
| v0.4.3 — isolated protocol comparison | Proposed | Exact prompt checksum and inclusion/exclusion, identical routing options, independent scoring, repeated matched tasks. |
| v0.5 — portability | Proposed | Verified instruction activation and observed behavior across independent hosts including plain chat. |
| Longer-horizon / real projects | Proposed | Safe durable learning across sessions, rollback under drift, value over realistic repeated workflows. |

## Next controlled experiment

Freeze v0.4 exactly. Separate two factors: protocol present/absent and real delegation available/unavailable. Compare four matched arms with otherwise equivalent setup:

| | No delegation available | Bounded delegation available |
| --- | --- | --- |
| Protocol off | A: ordinary direct | C: ordinary + same routing options |
| Protocol on | B: frozen UCoS direct | D: frozen UCoS + same routing options |

Use simple controls alongside harder independent streams, conflicting evidence, and missed-worker recovery. Predefine quality, timing, tokens, scope and recovery scoring. Validate actual archived prompts and ensure inherited context cannot silently inject the protocol into control arms. Narrowly recognize normal output discard to /dev/null if appropriate, and add regression coverage for actual out-of-workspace paths. Preserve the historical REVIEW verdicts. Do repeated independent seeds after a smoke run; publish matched comparisons and failure examples.

## OSS release checklist

- [x] Choose a license (`Apache-2.0`, `Copyright 2026 VAMFI`) and review rights for artifacts and third-party material.
- [x] Review frozen protocol, docs and supported installation claims.
- [x] Run the documentation and benchmark checks (and enforce in CI).
- [x] Remove private data and secrets from every artifact and repository history.
- [x] Publish reviewed version-specific test kits (`benchmarks/`) and sanitized evidence (`evidence/`), keeping raw machine logs private.
- [x] Set up GitHub Pages from the docs folder and add the verified public URL (`https://vamfi.github.io/ucos/`) to README.
- [x] Label claims as verified, observed, user-reported, or proposed.
- [x] Invite focused issues with a task, control, evidence, failure and reproducible steps.
