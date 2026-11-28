# Validation

Validated on Apple Silicon macOS with Python 3.14.3 and Codex CLI 0.172.0.
CLI checks used version and help only. No live inference was run.
Preflight on the validation machine detected a user-level instruction file.

- The copied v0.4 kit passed its original 11-file SHA-256 manifest.
- The attached v0.4 results ZIP matched the Downloads copy byte-for-byte.
  SHA-256 `6e0ea34cea92abfaedb1641bedd988a2738782cc56c60eae39dc75b0600ad9a7`.
- The historical audit passed across 20 trials and 28 unique threads. The
  original verdicts were retained. The invoice regression checks both corrected
  evidence signals against the actual upload.
- Seven offline tests passed with the extracted archive supplied. These cover
  literal/relative/linked paths, import evidence, hand-checked grader cases, and
  a 16-trial subprocess simulation across all four arms. The simulation exercises
  sequential and parallel work, both adaptive routes, a nonzero worker exit,
  synthetic packet loss, exported ZIP audit, and a tampered report.
- The subprocess test double uses the reference oracle to populate reports.
  Its success verifies the plumbing. The hand-checked grader tests separately
  verify selected expected values. No offline score estimates model performance.
