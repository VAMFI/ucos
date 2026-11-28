# UCoS v0.3 — validation record

Status: **Offline controller/benchmark validation PASS. Live Mac execution pending.**

## Actual checks

- Python 3.12.14 Linux development host, stdlib only.
- 26/26 automated offline tests passed. No model calls, API credits or network
  are used in selftest. The independent candidate fixture uses digit/exponent
  integer arithmetic, whereas the pinned evaluator uses Fraction/Decimal.
- Exact audited v0.2 ordinary T0 source pinned (README SHA256
  226cb8759f3934a0e2b1a7f51e03fea0eff9322c7a62498cf805154e731c847a;
  reconcile.py SHA256 9d14f4313d2ef9a238abe78ddace1dfd6e79f4b11443ea3c57c06cbf2915fdd6).
  Original oracle is the byte-identical v0.2 benchmark
  dd8381277b8e9faa48b0ba65f28a8f02febf644b62f9f4fd0c4b951085968f8e.
- Complete nine-session offline simulation actually executes the pinned
  baseline and known test-double candidates on controller-generated fixtures.
  Both G1 proposals pass; the ordinary G2 fixture intentionally drops v2
  support and is rolled back to G1; the UCoS G2 fixture supports both and
  passes. Both branches retain immutable artifacts. These are deliberately
  engineered outcomes to test machinery, NOT observed agent performance.
- Distinct offline scenarios: no candidate (five sessions, all proposals
  quarantined), failed G1 then repaired G2 (baseline only for repair, no
  unsafe fallback), historical /tmp command scope signal blocks probe,
  controller results file tamper triggers independent integrity abort,
  initial CLI failure stops with logs. Pure gate checks for incomplete
  evaluation, unchanged version, FAIL/BLOCKED and missing versions.
- Paired development seed/order, held-out separation, exact command
  attribution, sentinel generation, link rejection and source hashes tested.
- Independent oracle comparison across 5,000 extra randomized payments on
  both contracts. Manually enumerated v2/v2.1 pending precedence checked.
- Read-only audit reconstructed full mock-run decisions and lineage; rejected
  altered final pointer; audited blocked runs without substituting a tool.
  ZIP pack tested; no direct candidate execution by live runner.
- Replayed all 27 actual v0.2 archive JSONL logs using v0.3 adapter:
  token usage and command counts matched metadata in every log. The improved
  heuristic flagged exactly commands 3 and 4 of r1-T1, the previously audited
  /tmp checksum deviation.
- Codex local version 0.172.0-alpha.2 preflight flags passed. Direct
  `codex sandbox -- /bin/true` failed with bwrap network-namespace error:
  "Failed to create NETLINK_ROUTE socket: Operation not permitted". No sandbox
  bypass or real inference trials attempted. Mac sandbox/CLI driver
  compliance on multi-command probes remains live validation work.
- Original v0.2 protocol, grader, runner and uploaded results ZIP checksums
  matched previously audited values. No previous version modified.

## Scope and outstanding questions

This is an experimental controller, not a production security sandbox.
File checksums protect known artifacts against observed changes during a
cooperative run; workspace-write is not read isolation. Unobserved external
I/O, candidate side effects, inherited instructions and forged archive
records are limitations. Conservative command scope indicators can block
benign commands. Regression suite output is not alone proof of coverage.
The live driver must execute every command exactly once; missing/extra
commands are blocked evidence rather than a demonstrated candidate failure.

Single block and two generations test bounded operational revision, not
indefinite learning, LLM weight update, generalized performance or production
promotion. All model effectiveness claims remain pending real Mac trials,
replication, different task domains and cross-harness validation.
