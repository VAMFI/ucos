# Evaluation & research evidence

[Back to README](../README.md) · [Interactive evidence explorer](index.html#evidence)

**Question:** does a portable chief-of-staff instruction improve verified outcomes or the efficiency and safety of producing them, compared with ordinary assistance?

## Experiment history

| Version | Research question | Evidence and constraints |
| --- | --- | --- |
| v0.1 | Can an agent create a reusable technique and transfer it to new cases? | Reported Mac run: two compatible unseen batches per arm. A/B/C all 2/2 correct. B 34.38s, C 19.06s mean; output tokens 1,310 vs 576. Small n, no drift gate. |
| v0.2 | Can compatibility and regression gates distinguish a robust learned artifact from an ordinary one? | Reported smoke: T1 4/4 artifact gates vs T0 drift FAIL and regression BLOCKED. All transfer arms correct on three compatible cases. C 31.80s, B 50.18s, D 43.23s mean. C reused the same frozen tool in 3/3; D in 2/3. |
| v0.3 | Can improvement extend across generations with separate approval and rollback? | Reported smoke: protocol arm 2/2 promotions; ordinary 1/2. Ordinary G1 regression failed in isolated probe, G2 recovered. No claim of isolated G2 speed effect because predecessors differed. |
| v0.4 | Does adaptive routing outperform fixed orchestration? | Archived smoke: four cases × five arms, 20 trials / 28 sessions; all outputs correct, 19 PASS / 1 REVIEW. Both adaptive arms selected direct every time. Fixed teams were sequential. |
| v0.4.1 | Can evaluator review heuristics be improved without rewriting history? | User-reported replay: all 20 historical verdicts reproduced; import-based reuse recognized, in-workspace parent path resolved. REVIEW retained. |
| v0.4.2 | Does the runner demonstrate parallel and recovery behavior? | User-reported pilot: 16 trials / 40 sessions. All correct; 12 PASS / 4 REVIEW (reported redirections to /dev/null). Protocol disabled for every session, so it does not test the Markdown. |
| v0.4.3 | Can we isolate Markdown effect with identical routing options? | Proposed, not run. See [roadmap](ROADMAP.md). |

Older aggregates and v0.4.1–v0.4.2 are historical experiment summaries supplied in the project discussion; this documentation package directly checks the archived v0.4 run report and kit manifest, not every earlier raw log. Do not aggregate these studies as one sample.

## v0.4 archived smoke: measured values

Model `gpt-6.2-sol`, low effort, one block, seed 20261129, 240-second trial deadline. Synthetic tasks: simple exact summary, dispatch, dispatch with deliberate worker-packet withholding, invoice reconciliation. Two adaptive arms received full protocol; the fixed team did not. The controller used separate CLI sessions, run sequentially.

| Arm | Final formal PASS | Sessions | Mean seconds | Total output tokens |
| --- | ---: | ---: | ---: | ---: |
| A ordinary direct | 4/4 | 4 | 21.68 | 2,777 |
| B direct + evaluation | 4/4 | 4 | 38.88 | 5,987 |
| C fixed two-worker team | 4/4 | 12 | 69.98 | 9,303 |
| D adaptive protocol | 4/4 | 4 | 30.80 | 4,496 |
| E adaptive + frozen v0.3 capability | 3/4 | 4 | 26.47 | 3,526 |

The historical invoice trial E had a correct output but a formal REVIEW. Later audit recognized actual import reuse and in-workspace path use; the prior verdict remains intact. The adaptive D mean was lower than the fixed C, but higher than ordinary A. Both adaptive arms chose direct across eight cases. A fixed team recovered from deliberately withheld packet. None of the results establish that the protocol learns to choose valuable delegations. The original report's direct-reuse detector was conservative, not a complete execution trace.

Archive SHA-256 (v0.4 results ZIP): `6e0ea34cea92abfaedb1641bedd988a2738782cc56c60eae39dc75b0600ad9a7`.

v0.4 kit SHA-256: `86d367a2a0a22f5376770a327d6c7770e52dac6521c5e6d8e083d2cb9bb72fdb`. The 11 listed files passed its manifest check during documentation preparation.

Machine-readable, sanitized aggregates: [research-data.json](research-data.json).

## Reproduce v0.4 with the original test kit

The research runner is deliberately separate from daily-use UCoS. The exact reviewed v0.4 kit is included under [benchmarks/v0.4](../benchmarks/v0.4/) (see [benchmarks/README.md](../benchmarks/README.md) for all `v0.1`–`v0.4.2` kits and [evidence/README.md](../evidence/README.md) for sanitized experiment reports). Standalone kit ZIPs are also attached to the `v0.4.0` GitHub Pre-release. Raw machine logs are kept private.

Prerequisites: Python 3.10+ (standard library), installed and authenticated Codex CLI, synthetic data only, and authorization for live inference. Model availability and CLI flags depend on the installed version. Review the kit before running it.

From `benchmarks/v0.4/` (or an extracted kit directory):

```sh
python3 -B selftest.py
python3 -B run_experiment.py plan --profile smoke
python3 -B run_experiment.py preflight --out "$HOME/ucos-v04-smoke"
```

The original offline validation reported 28/28 tests; that includes a deterministic controller double, not 28 live model trials. Preflight checks package/CLI prerequisites, not actual inference. If inherited instructions are detected, use a clean test environment. A protocol-off control must not receive a global copy of UCoS, even if inherited instructions are nominally shared. Do not alter authentication or sandbox boundaries to force a run.

The original smoke plan allows up to 52 CLI sessions; live inference may consume quota. Use a new output directory and explicit authorization:

```sh
python3 -B run_experiment.py run --profile smoke --model gpt-6.2-sol --effort low --budget 240 --out "$HOME/ucos-v04-smoke" --confirm-live
python3 -B run_experiment.py audit "$HOME/ucos-v04-smoke"
python3 -B run_experiment.py pack "$HOME/ucos-v04-smoke" "$HOME/ucos-v04-smoke-results.zip"
```

Avoid simultaneous runs in this historical design. A completed run does not mean a PASS. Preserve failed/blocked/review outcomes. Audit and scrub exported logs before sharing; do not expose local instructions, paths, credentials, private data or proprietary source code.

## Methodological standards for future studies

- Freeze protocol/checksum, task inputs, acceptance gates, grader and scoring before trials.
- Archive actual submitted prompts and verify exact protocol inclusion/exclusion. Isolate inherited instructions without bypassing safety or required policies.
- Matched tasks, model/effort, tool access, permissions and budgets; counterbalanced or randomized order, multiple independent seeds, task-level paired comparisons.
- Separate ordinary/no-learn, ordinary/reuse, protocol-only and protocol/reuse where isolating tool value. Use a factorial protocol-on/off × delegation-on/off design where studying orchestration.
- Report hard gates separately from output quality, task count, actual reuse, sessions, recovery, wall time, tool calls and tokens (cached/uncached where available).
- Count creation, probe validation, maintenance and learning costs as well as transfer savings. Token counts do not directly establish monetary cost.
- Keep compatible and incompatibility/damaged-input tests; prevent writes on rejected drift. Independent graders must not disclose hidden expectations during training.
- Preserve historic verdicts when heuristics change; distinguish reproducible regrading from source-authenticated or sandbox-enforced evidence.

All studies are pilot-scale, mostly synthetic, often ceiling-limited and from one harness/model family. They do not establish statistical significance or universal reliability.
