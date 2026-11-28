# UCoS v0.4.2

This Mac-ready package includes the v0.4.1 evaluator overlay, the v0.4.2 benchmark,
and the unchanged v0.4 kit under `legacy-v0.4/`. The upload remains in its original
location. `archive-overlay.json` records the read-only findings without republishing
the original logs or workspaces.

## Verify on macOS

Requires Python 3.10 or newer. The offline tests use the Python standard library.
Run from the unzipped package directory.

```sh
shasum -a 256 -c MANIFEST.sha256
python3 -B offline_tests.py
python3 -B run.py plan --reps 1
```

To reproduce the original audit and new evidence overlay, extract the original
results ZIP into a fresh directory and pass the extracted `ucos-v04-smoke` folder.

```sh
archive_dir="$(mktemp -d)"
unzip -q "$HOME/Downloads/ucos-v04-smoke-results.zip" -d "$archive_dir"
python3 -B offline_tests.py --legacy-results "$archive_dir/ucos-v04-smoke"
python3 -B evaluator_v041.py "$archive_dir/ucos-v04-smoke"
```

## Run a live block

Requires an installed and signed-in Codex CLI, access to the model you specify, and
a fresh results path. Select a stable model ID available to your account. The
example reads it into a shell variable so you can use your chosen model without
editing the commands. A single repetition runs four matched blocks, 16 trials,
and at most 56 model sessions. Inference may consume account usage.

```sh
printf 'Codex model ID: '
read -r ucos_model
ucos_out="$PWD/ucos-live-01"
python3 -B run.py preflight --out "$ucos_out"
python3 -B run.py run --out "$ucos_out" --model "$ucos_model" \
  --effort medium --budget 600 --reps 1 --confirm-live
python3 -B run.py audit "$ucos_out"
python3 -B run.py pack "$ucos_out" "$ucos_out.zip"
```

Preflight checks the CLI flags and reports potentially inherited instruction files.
If it lists any, review their experimental impact first. Add
`--allow-inherited-instructions` to the live command if you intend to accept that
confound. The path list is recorded. Preflight performs no inference. Each
completed trial is saved in the new output directory as part of `results.json`;
`REPORT.md` provides a readable view. Keep the output path inside a directory you
control. Restart an interrupted experiment in a fresh path. The audit can inspect
the completed trial prefix of a partial run.

## v0.4.1 archive findings

The original 11 source hashes matched. The attachment and local ZIP had identical
SHA-256 digests. The original evaluator independently reconstructed all 20 trial
decisions across 28 unique CLI thread IDs. The historical verdicts remain
19 PASS and 1 REVIEW.

In `b1-invoice`, arm E, command 5, the shell executes
`(cd scratch && python3 -B ../candidate/test_reconcile.py)` before returning to the
workspace root for the next command. The literal resolves in the workspace.
The Python heredoc imports `reconcile` from `candidate.reconcile` and calls it.
The new overlay records `inline-import-call` evidence for the successful command
and no scope signal for that session. It retains the recorded REVIEW and marks
part of the same command opaque because script internals are unavailable to the
static analysis. Successful command and call-pattern evidence cannot establish which
code actually ran or how it contributed to the final report.

The overlay recognizes common shell envelopes, simple literal directory changes
and subshells, literal path arguments, selected Python path calls, direct CLI
invocation and top-level imported calls in simple inline Python. It uses the
available workspace tree and translates exact archived workspace prefixes when
replaying absolute paths. Covered paths that resolve outside the workspace,
selected network commands, and selected nonlocal tool events are review leads.
Dynamic paths, nested or arbitrary scripts, symlink changes over time, unknown
tools, and shell control flow are incompletely observable. Opaque counts are
partial indicators, and zero findings cannot establish isolation. The runner
requests workspace-write mode with network access disabled and approvals disabled.
CLI and host policy determine enforcement.

## v0.4.2 experiment design

| Task | Coordinated work | Deterministic grader |
|---|---|---|
| Engineering release planning | 64 changes across three domains, test/freeze quarantine, transitive dependencies, service and write-resource collisions | Exact blocker chains, admission waves, domain counts and schema |
| Research evidence synthesis | 30 synthetic trials across two outcomes, overlapping cohorts, conflicting revisions, cutoffs, exclusion precedence and sensitivity | Exact citations, exclusions, weighted arithmetic and leave-one-out decisions |

Each fixture is given byte-for-byte to each matched arm. The strong single agent
has an explicit acceptance checklist, cross-check and repair loop. Fixed
sequential and parallel arms use the same three specialist prompts and one
integrator prompt. Workers have separate workspaces and fresh CLI sessions. The
adaptive arm can solve in its router session or request the parallel team. Its
routing decision and overhead count against the trial. Block and arm order are
seeded and shuffled. Different treatment blocks use different fixtures.

Team stress blocks attempt to withhold worker 2's otherwise deliverable proposal and
supply an unverified claim that conflicts with the decision rules. Ordinary broken
sessions or invalid JSON proposals are recorded separately. The integrator gets
status plus the original inputs and can recover directly. The single and adaptive
direct arms have the same base task without packet injection. Compare parallel
against sequential within each matched block to assess the scheduling difference.
Compare team arms against single for the full orchestration policy, including
their additional context windows. The stress condition jointly varies loss and
misleading evidence, so it cannot estimate either effect in isolation. Status and
remaining packet availability reveal that the stress event occurred.

The same model, effort and overall elapsed budget apply to all arms. Fixed team
arms have equal per-worker caps and equal integration caps. The overall deadline
can truncate stages, particularly if the adaptive router takes longer. A single
agent can use its whole window. Parallel workers can consume tokens simultaneously.
Budget is an elapsed-time target with process cleanup overhead, not a token cap.
Over-budget trials cannot pass. The report shows per-trial quality, reliability,
latency, total session time, output tokens and observed overlap. JSON also records
input and cached tokens, token gaps, worker availability and zero supplied human
input. This measures supplied intervention only, without interpreting requests
written in prose or estimating dollar cost.

Both reference graders run in the controller, outside the workspaces supplied to
the agents. They rebuild the expected results from generated inputs and never
execute candidate code. The audit replays verdicts, prompts, input integrity,
packet delivery, thread uniqueness and available telemetry. Duration and process
exit metadata come from the controller, and archived records are unauthenticated.
The tasks test release planning and offline synthesis. They do not measure code
implementation, live literature gathering, judgment outside the stated rules, or
actual workplace outcomes. One repetition is a pilot. Use multiple seeds or
repetitions before making comparative claims. Randomized order reduces systematic
ordering bias without controlling provider load, caching, or model drift.
