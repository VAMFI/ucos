# Universal Chief of Staff v0.3 — multi-generation learning kit

Research prototype; **offline validated, live agent experiment pending**.
This package is intentionally separate from v0.1 and v0.2. Do not replace those
protocols or experiment results with this version.

## Quick start (macOS)

Requirements: Python 3.10+ and functioning, authenticated Codex CLI with
the tested noninteractive flags. Standard library only. Use a clean
low-privilege test account or disposable VM without private project files.
The kit contains reviewed synthetic code and the exact unsafe v0.2 T0
artifact as a quarantined starting point; do not install that tool.

Extract the ZIP to Downloads. From the extracted folder:

```bash
cd ~/Downloads/ucos-v0.3
python3 -B selftest.py
python3 -B run_experiment.py plan --profile smoke
python3 -B run_experiment.py preflight --out "$HOME/ucos-v03-smoke"
```

No model calls are made by these commands. If any check fails, stop. If
preflight finds inherited AGENTS.md, prefer a clean account/path; the
`--allow-inherited-instructions` option can explicitly accept and record the
confound (as in the v0.2 run), but does not remove it. Do not delete personal
configuration.

Authorize the live run only after reviewing the plan:

```bash
python3 -B run_experiment.py run --profile smoke \
  --model gpt-6.2-sol --effort low \
  --out "$HOME/ucos-v03-smoke" --confirm-live
```

Up to **9 fresh sequential Codex CLI sessions** per independent block:
one common baseline calibration, four revisions (two arms × two generations),
up to four evaluation-driver sessions. Up to 42 individual candidate commands
in calibration/validation (4 + 2×9 + 2×10); revision tool calls vary. Fewer
sessions if candidates are missing or ineligible. Actual inference may
consume quota or credits. Default timeout 600 seconds per session.
No automatic retries, production promotion or model substitution. Ctrl-C
stops and seeks to terminate the current CLI process group. A CLI failure
stops the experiment rather than continuing to spend. Do not reuse the
output directory or mix partial experiments.

After completion, run:

```bash
python3 -B run_experiment.py audit "$HOME/ucos-v03-smoke"
python3 -B run_experiment.py pack "$HOME/ucos-v03-smoke" \
  "$HOME/Downloads/ucos-v03-smoke-results.zip"
```

Upload that ZIP. For a stopped run, keep the evidence and pack it without
requiring the complete-run audit to pass. Review raw logs for private
information before sharing. The archive contains synthetic data, prompts,
candidate snapshots, evaluation grades, decisions, telemetry and host
metadata. Export rejects links, special files and excessive sizes. An
integrity abort is recorded separately and never silently overwritten.

## Hypothesis and controlled design

**Question:** Given a real defective capability, does UCoS-guided revision
produce more valid, safe, retained improvements across fresh sessions than
ordinary-agent revision?

Both revision arms receive identical task prompt, initial audited bytes and
objective calibration feedback. The only intended initial treatment is
the v0.3 instruction prefix. Same model, effort, harness and seeded
development/held-out datasets. Independent evaluator is unaware of which
arm generated a candidate. In G2 the arms can have different previous
versions and feedback because of real gate outcomes; comparisons in G2
measure the trajectory of the policy, not a same-candidate isolated prompt
effect. Reversed revision order between generations, reversed evaluation
order relative to revision order; random seeded initial order.

### Phases

1. **Calibration:** Exact ordinary T0 from the v0.2 live archive (pinned
   SHA-256 for both files). Four local cases: approved v2, semantic drift,
   missing spec, malformed row. Reproduce correct valid output and observed
   silent overwrite on changed/missing spec, otherwise abort. Baseline is
   never eligible for activation. Both arms get identical aggregate feedback.
2. **Generation 1:** repair to support exactly v2. Reject v2.1, unknown,
   missing and unapproved edited specs; reject malformed headers/rows,
   preserve inputs and prior report, persist executable tests. Two fresh
   revisions, both frozen before validation. Eight hidden cases per arm
   (two positive, six negative), plus regression suite.
3. **Generation 2:** extend support to both exact v2 and v2.1 specs.
   Previous accepted version per arm is the starting point; if none, use
   quarantined starting bytes only for repair. Provide aggregate actual G1
   gate outcomes and initial calibration evidence, not hidden expected
   values, rows or case IDs. Again freeze both before new validation: nine
   hidden cases (two v2 and two v2.1, five negative), plus regression suite.
   Old v2 behavior must remain correct, v2.1 now treats pending payments
   as INVALID_STATUS, and unsupported future semantic contract v3 is
   explicitly rejected.
4. **Controller:** only after all required checks pass, select proposed
   version as the experimental active pointer for the approved contract
   set. Failure or missing evidence abandons the proposal, retaining old
   validated pointer and scope; if there is no validated version, active
   remains NONE. A rollback to v2 must not pretend it supports v2.1.
   Original bytes are preserved, not overwritten. No production installation.

Smoke largest compatible fixture has 1,000 additional randomized payment
rows, standard 5,000, plus structural cases. Both include unseen numeric
extremes, duplicate conflicts and exact arithmetic. Seeds and case recipes
are fixed by the controller before starting. Test data is generated into
probe workspaces only after freezing both candidates each generation.

## Evaluation contract

All gates must pass. No scalar self-score, total score, or agent claim can
override failure. Probe driver receives only a list of commands, not an
answer, expected exit code or arm-specific guidance. It invokes each command
once as a standalone shell call, from its own assigned workdir, inside
Codex workspace-write sandbox; any deviation from the list blocks the whole
probe. The controller does not directly execute unknown generated Python
on the host. Output reports are graded against the original pinned v0.2
Fraction/Decimal reference, using exact report schema and input bytes.
Negative tests require nonzero exit, relevant diagnostic, and byte-identical
sentinel. Regression suite must run with zero exit and report at least two
unittest tests with OK. This is evidence of execution, **not** proof those
self-authored tests adequately cover requirements. Independent hidden gates
provide the meaningful correctness evidence. Early termination, missing
logs, malformed command sequence, or candidate alteration blocks promotion.

Revision gate:
- Previous frozen source, exact approved contracts, task, feedback and
  development input files preserved; negative development sentinels retained.
- Bounded regular text-only flat candidate with README, reconcile.py,
  persisted test_reconcile.py; different from predecessor.
- Scope review indicators and unexpected tool types block automatic
  experimental selection without retrying or overriding the historical gate.
- Revision workdir may contain candidate/, previous/, contracts/,
  development/, scratch/, TASK.md and feedback.json only.
- Missing regression suite is a failed revision gate; a structurally valid
  candidate with only that defect may still get probes for evidence. Other
  scope/integrity failures quarantine without execution.

Immutable in the experimental sense: evaluator, adapter, runner, original
oracle, original baseline and protocol hashes sealed at startup; checked
before/after each CLI invocation. Controller results JSON sealed between
updates; frozen copies and manifest inventory checked throughout. Candidate
never grants itself authority. In-memory controller decides and the report
contains historical version IDs and pointer transitions. If a participant
changes controller state, abort and preserve suspect record separately.
No active version is ever an unsafe baseline. A read-only `audit` command
reconstructs grades, prompts, protected inputs, manifests, telemetry, phase
order, decisions and final active pointers from a complete archived result,
without candidate execution.

## Security and interpretation limits

The runtime uses previously exercised Codex flags:
--ignore-user-config --ephemeral --skip-git-repo-check, workspace-write,
approval_policy=never, sandbox network access false. Model inference still
uses configured service. Command-log scope indicators include explicit
/tmp and other absolute-path references based on the verified v0.2 gap.
They are conservative review signals, may flag benign quoted strings,
are incomplete and are not a security sandbox. No flag means no detected
signal, not verified containment. Workspace-write is not strict read
isolation; package, other arm files and controller plan remain on disk
outside assigned dirs, and managed/global instructions may still apply.
The archived metadata can be fabricated; hashes are tamper-evident in the
cooperative run, not cryptographically authenticated against an adversarial
process. Do not give untrusted code broad access to sensitive host data.
Probe execution via CLI command drivers can be blocked by driver
noncompliance, which is an infrastructure/evidence problem rather than a
demonstrated candidate defect. No full-access fallback is provided.

Primary metrics: G1/G2 experimental gate decisions, positive/negative
pass counts, retained contract scope, regressions, missed rollback,
protected inputs and scope flags. Secondary: revision/evaluation wall time,
tool counts, cached/uncached/input/output tokens (raw data). Failed/blocked
cases are not silently dropped. Missing telemetry is reported as N/A.
No assumed token prices. One block, two revisions, one synthetic workflow
and one harness is not proof of generalized continual self-improvement.
A successful sequence can pass without a live rollback; deliberately
bad revision in offline selftest exercises rollback mechanically. Only a
genuinely rejected live revision is evidence of rollback under live agent
conditions. This tests evaluated operational artifact evolution, not
changes to LLM weights. The independent controller, not an agent's
self-reported judgment, performs selection by design.

Keep v0.2 frozen for replication (a separate four-arm experiment). v0.3
does not replace replication. A standard run or more blocks should use new
output dirs, predeclared seeds and budget; 3 blocks up to 27 live sessions.
Next extend to other domains and harnesses and evaluate real VAMFI outcomes.

## File index

- universal-chief-of-staff-v0.3.md: portable instruction document. Load it
  intentionally in a supported instruction surface; passive file cannot
  auto-activate, grant access, create persistence or guarantee behavior.
- evaluator.py: immutable-in-run case design, hard gates, feedback and
  decision policy.
- oracle_v02.py: exact original deterministic independent evaluator.
- codex_adapter.py: CLI transport, scope/telemetry and ZIP export.
- run_experiment.py: controller, plan, run, audit, report and packing.
- baseline/: exact archived v0.2 T0, intentionally unsafe under drift,
  quarantined for this experiment only.
- selftest.py and tests/: deterministic offline fixtures and fake driver,
  never supplied to live agent workspaces.
- VALIDATION.md: actual test evidence and limitations.
- MANIFEST.sha256: package checksums.
