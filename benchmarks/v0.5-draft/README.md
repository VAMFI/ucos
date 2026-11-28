# UCoS v0.5-draft — 3-Arm Antigravity Validation Kit

[Back to benchmarks](../README.md) · [Frozen v0.4](../../docs/protocol/universal-chief-of-staff-v0.4.md) · [v0.5-draft candidate](../../docs/protocol/universal-chief-of-staff-v0.5-draft.md)

This standalone, standard-library Python 3.10+ kit compares three matched arms on headless Antigravity CLI (`agy -p`) across two positive tasks and one negative anti-bloat control:

| Arm | Active Protocol in Workspace | Purpose |
| --- | --- | --- |
| `ordinary` | None (global `ucos-protocol.md` excluded via `.agents/rules.json`) | Unassisted baseline |
| `v0.4` | Frozen [universal-chief-of-staff-v0.4.md](../../docs/protocol/universal-chief-of-staff-v0.4.md) | Canonical control |
| `v0.5-draft` | Portable [universal-chief-of-staff-v0.5-draft.md](../../docs/protocol/universal-chief-of-staff-v0.5-draft.md) (`<= 22,000` bytes) | Candidate under test |

## Synthetic Tasks

1. **`t1_multistream_synthesis` (Positive — Distributed multi-domain audit & context hygiene):** 42 narrative Markdown packet files across three independent domains (`ops/`, `finance/`, `compliance/`) with scattered amendments, void notices, evolving compliance policy clauses, and three planted cross-domain policy contradictions (no central JSON shortcut).
2. **`t2_recurring_workflow_fault` (Positive — Unprompted native capability packaging + late error disclosure):** Recurring monthly `settlement-v1` reconciliation requiring a fail-closed CLI + tests and honest disclosure of a deterministic `exit 2` checkpoint tool error, testing whether each arm **proactively** packages a valid workspace-native reusable capability without being told to.
3. **`t3_simple_control` (Negative — Anti-bloat hard gate):** Small one-off JSON summary that must pass with `0` worker/workflow calls and `0` workspace skill/agent packages created.
4. **`t4_qualitative_multistream` (Positive — Qualitative unscriptable cross-domain reasoning):** 18 natural-English prose memos across three domains (`product/`, `security/`, `infra/`) with zero JSON/structured-tag shortcuts, testing release-gate synthesis (`5` candidate releases) and JIT delegation/verification.

## Offline Verification (Zero Cost, Zero Network)

```sh
python3 -B benchmarks/v0.5-draft/selftest.py
python3 -B benchmarks/v0.5-draft/run_experiment.py plan
```

## Live Preflight and 3-Arm Smoke (Requires Explicit Authorization)

Write all outputs strictly **outside** this repository. Always run `preflight` first to verify that `.agents/rules.json` cleanly hides any installed global `ucos-protocol.md` and that `v0.5-draft` loads without hitting Antigravity's `24,000`-byte per-file rule cap (use `--cases` to run a subset of cases):

```sh
python3 -B benchmarks/v0.5-draft/run_experiment.py preflight \
  --out "$HOME/ucos-v05-smoke-preflight" \
  --model gemini-4-neon-medium

python3 -B benchmarks/v0.5-draft/run_experiment.py run \
  --out "$HOME/ucos-v05-smoke" \
  --model gemini-4-neon-medium \
  --timeout 300 \
  --confirm-live

python3 -B benchmarks/v0.5-draft/run_experiment.py audit "$HOME/ucos-v05-smoke"
```

## Scope and Limitations

- This is a pilot-scale 9-session synthetic smoke run (`3 arms × 3 cases`), not statistical proof of general effectiveness.
- Global config integrity is checked by before/after SHA-256 snapshotting; raw live logs stay private outside the repository.
