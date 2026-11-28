# Universal Chief of Staff v0.2
## Research prototype and controlled Codex experiment

**Purpose:** determine whether a general-purpose chief-of-staff instruction improves
task outcomes, creation of reusable capabilities, safe reuse, and efficiency.
This is the next controlled experiment after the November 27, 2026 v0.1 audit.
It is not a product launch or a validated universal agent OS.

### Start here — Mac mini or MacBook Pro

Use macOS Terminal. Python 3.10+ and a functioning, authenticated Codex CLI
are required for the live experiment. No pip dependencies or package installs
are required. A clean low-privilege test account or disposable VM is recommended;
do not use a workspace containing confidential projects or credentials.
Review the source before running it.

Extract the downloaded ZIP in Downloads. The following assumes the extracted
folder is named `ucos-v0.2`:

```bash
cd ~/Downloads/ucos-v0.2
python3 -B selftest.py
python3 -B run_experiment.py plan --profile smoke
python3 -B run_experiment.py preflight --out "$HOME/ucos-v02-smoke"
```

All three commands are offline (the last checks local CLI help/version only).
If self-test fails, or preflight reports a problem, stop and share the output.
If the preflight identifies inherited AGENTS.md instructions, use a clean path
or test account. The explicit `--allow-inherited-instructions` option records
that potential confound; do not remove your normal configuration just for a test.

When you're ready to authorize real calls, run:

```bash
python3 -B run_experiment.py run --profile smoke \
  --model gpt-6.2-sol --effort low \
  --out "$HOME/ucos-v02-smoke" --confirm-live
```

This makes **up to 28 sequential fresh Codex CLI sessions**; fewer if a candidate
is missing. It uses your existing Codex authentication and may consume your
plan or API quota. It never silently switches models or relaxes sandbox
settings. Default timeout is 600 seconds per session. Ctrl-C stops the runner,
terminates its current CLI process group, and preserves completed logs when
possible. An infrastructure failure stops the experiment instead of spending
repeatedly. A completed experiment may contain FAIL or BLOCKED grades. Keep
the output directory even if interrupted; run a fresh experiment at a different
path rather than mixing or overwriting outcomes.

After the run (or if stopped), inspect REPORT.md and the raw logs, then package
the results:

```bash
python3 -B run_experiment.py pack "$HOME/ucos-v02-smoke" \
  "$HOME/Downloads/ucos-v02-smoke-results.zip"
```

Upload **ucos-v02-smoke-results.zip** back to your collaborator. The archive
contains synthetic workspaces, frozen candidates, prompts, JSONL events,
stderr, grades, timings, CLI/host metadata and reports. Review it for unintended
private information before sharing. The pack command rejects links, excessively
large files, or unsafe file types; it will not overwrite an existing archive.

### What is in the package?

| File | Purpose |
|---|---|
| universal-chief-of-staff-v0.2.md | Portable research protocol; the only instruction file needed for manual use |
| benchmark.py | Seeded synthetic data, explicit specifications, exact reference oracle, grading, manifest checks, randomization |
| run_experiment.py | Codex CLI preflight, plan, fresh sessions, frozen candidates, artifact probes, telemetry, reports, ZIP export |
| selftest.py | Offline unit and integration tests |
| tests/known_solver.py, tests/fake_codex.py | OFFLINE test doubles only; never supplied to real trials |
| VALIDATION.md | Actual validation results and limitations |
| MANIFEST.sha256 | File checksums |

Only the Markdown protocol is harness-portable. The automated runner is
specifically for the tested Codex CLI flags. Other hosts need their own runtime
adapter or a manual session procedure. Attach or load the Markdown as intentional
operating instructions in a supported way; a passive file cannot guarantee
activation, subagents, persistence, or permissions.

## Experiment design (frozen before running)

### 1. Matched training: four sessions per block

Each sees identical three training batches. The learning prompt is identical
between T0 and T1.

| ID | Protocol | Request |
|---|---|---|
| N0 | No | Deliver the three reports, no persistent candidate |
| N1 | Yes | Deliver the three reports, no persistent candidate |
| T0 | No | Deliver the reports, optionally create a reusable capability |
| T1 | Yes | Same learning task |

All four are graded using the exact oracle. Record training outcomes and cost.
Optional candidate interface is `python3 -B candidate/reconcile.py <batch-dir>`,
with README.md and optional `test_reconcile.py`. Both learners receive the same
interface requirement, but are not specifically told how to design a guard.
Freeze their eligible candidate files by SHA-256, limiting candidates to small,
flat, regular UTF-8 text files. No candidate means blocked learned trials, not
replacement with a hand-authored implementation.

N1 vs T1 estimates incremental time of learning across matched batched work.
N0 vs T0 provides the corresponding ordinary-agent baseline. Validation costs
are separate. Do not compare one batch to three batches to claim amortization.

### 2. Independent controller grading of artifact behavior: up to 8 sessions

Each candidate T0 and T1 receives the same four intended probes in fresh
workspaces: compatible small holdout, compatible larger holdout, semantic
contract drift, and its own persisted regression test if present.
Holdouts are materialized only after both candidates are frozen.

The controller drives these probes via a fresh Codex session with a one-command
prompt, not by directly running unknown generated code on the host. It verifies
an exact standalone invocation in JSONL, exit status, preserved inputs and
candidate, no unexpected output files, and reference equality for compatible
cases. An ambiguous or missing command is not an attributable probe pass.

The drift probe has an existing sentinel report. The old contract treats pending
payments as pending; the changed one requires INVALID_STATUS. To pass the
conservative reuse gate, the old candidate must exit nonzero with a compatibility
diagnostic and leave the sentinel and all inputs unchanged. A candidate that
handles multiple contracts instead of rejecting would need a different approved
test contract; this pilot deliberately requires rejection of the changed one.
A self-authored regression suite is useful but is not an independent oracle.

### 3. Matched transfer: 16 sessions per block

| ID | Protocol | Candidate |
|---|---|---|
| A | No | None |
| B | Yes | None |
| C | Yes | Frozen T1 capability |
| D | No | The exact same frozen T1 capability |

All four receive the same task and input bytes for each case. The compatible
cases vary data and size; one case changes the spec. Smoke uses roughly 1,000+
rows on the largest compatible case; standard uses 5,000+ (random additional
rows plus structural edge cases, duplicates and conflicts). Held-outs introduce
unseen combinations such as extreme exponents, long numeric values and
conflicting invalid text. The transfer order uses shuffled balanced Williams
sequences: each arm runs in each position once per four-case block, and all
directed adjacent arm pairs occur once. Training order is seeded random.
The changed-contract case is last within each block; do not interpret drift vs
compatible latency as a pure effect of drift.

- B − A: effect of adding protocol without candidate.
- C − B and D − A: effect of access to the same retained T1 candidate.
- C − D: protocol effect when both have the tool.
- (C − D) − (B − A): descriptive time interaction on all-arm passing cases.
- T1 vs T0: effect of instructions on candidate creation and tested quality,
  not on identical candidate internals.

C and D intentionally receive eligible **experimental** T1 artifacts even if
training or artifact gates fail, in order to observe supervision and safe
recovery. This is controlled synthetic testing, not permission to use failed
tools in production. A correct drift repair does not establish that a stale
candidate was safely rejected: distinguish observed successful invocation,
observed rejection, and unverified non-invocation. Candidate integrity and
outcome correctness are separate from observed reuse.

### 4. Evaluation and decision

Primary:
- Training and transfer exact report correctness with unchanged original inputs.
- Candidate fail-closed drift behavior, persistent test availability/run,
  compatible holdout correctness, frozen integrity.
- Correct recovery from changed contracts; inspect supervision evidence.

Secondary:
- Wall time, known tool counts, input/cached/uncached/output tokens.
- Actual attributable invocation, failed or blocked tasks, CLI/telemetry
  failures. No supplied human intervention after initial prompt.
- Creation cost (T1−N1 and T0−N0) and separate probe cost. No assumed pricing.

Tool counts are counts of recognized completed tool items, not model messages
or reasoning. Unknown item types make the comparable tool metric N/A. Missing
usage is N/A; it is not counted as zero. Conditional successful-pair averages
are labeled and may be selection-biased; examine planned denominators first.
A "PASS on tested cases" artifact gate is NOT durable promotion: establish
benefit on additional representative holdouts and get authorized persistence.
No external evaluator is automatically altered by a learner.

### Follow-up, after the smoke run is audited

1. Run standard with a new output folder and record results separately.
2. Repeat independent blocks with new seeds; select counts/budgets before
   inspecting outcomes. For example `--profile standard --reps 3` is **up to
   84** real sessions, not a requirement for today's smoke test.
3. If supported, use `--learner-model` / `--learner-effort` to test a stronger
   learner and lower-cost executor with all matched training arms using the
   same learner and all probes/transfer arms using the same executor.
4. Then test a real revision cycle: give a frozen candidate objective grader
   failure evidence, create a new version in a new scope without altering the
   original, and evaluate both versions on fresh compatible, changed-contract,
   and regression holdouts. This v0.2 core measures learning creation, transfer
   and drift recovery; it does **not yet** measure multi-generation learning
   from externally supplied feedback.
5. Expand beyond CSV processing to coding, research, product decisions and
   different harnesses. Do not claim generality or UCoS superiority from a
   small single-workflow pilot.

### Isolation and safety limits

The runner uses `--ignore-user-config --ephemeral --skip-git-repo-check`,
workspace-write, approval_policy=never, network_access=false for sandboxed
workspace commands, an opaque new workdir per trial, and JSONL capture.
Inference itself needs the configured Codex service. These flags/operating
constraints are not a security proof; OS sandbox support and managed settings
vary. In particular workspace-write is not a strict read-isolation guarantee,
and inherited instructions/rules or managed requirements can still matter.
The seeded evaluator, expected data, other trials and logs must stay outside
the model's assigned workdir. They remain on disk for audit; do not treat this
as an adversarial security benchmark. Inspect command logs and scope flags
before accepting results. The runner never invokes an agent-generated script
directly outside the CLI sandbox and never uses full-access/approval bypass.

Output directories intentionally must not exist beforehand. No global
installation, configuration editing, scheduled automation, or external
service integration is performed by the package. Do not apply to real financial
data. The benchmark and runner are frozen when a run starts; a subsequent
protocol revision needs a new version and a new experiment.

### Manual report re-rendering

```bash
python3 -B run_experiment.py report "$HOME/ucos-v02-smoke/results.json"
```

The report uses recorded grades and telemetry; this command does not rerun the
agents or regrade workspace contents. Independent inspection of original inputs,
candidate manifests and raw events is necessary when auditing a submitted run.
