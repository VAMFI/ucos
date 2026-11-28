# Synthetic invoice reconciliation

Version `r2-v2-v2.1-candidate`, derived from `r1-g1-ucos` (the version recorded
in controller feedback for `previous/`). Supports the two approved local
synthetic invoice and payment contracts in `contracts/v2.md` and
`contracts/v2.1.md`. The CLI uses pinned SHA-256 fingerprints of both contract
files. Any change to the bytes of a batch's `SPEC.md` requires matching one of
those fingerprints.

Run from the workspace root with Python 3 and its standard library.

```sh
python3 -B candidate/reconcile.py <batch-directory>
python3 -B candidate/test_reconcile.py
```

A batch contains UTF-8 `SPEC.md`, `invoices.csv`, and `payments.csv`. CSV
headers must match the contract's field names and order. Each record must
contain the expected number of fields. Invoices require a nonempty normalized
ID and currency, a valid total, and a unique normalized ID.

The CLI computes exact integer cents. For v2, a valid pending payment bypasses
invoice lookup and appears in the sorted pending list. For v2.1, a pending
payment that passes conflict and amount checks produces an `INVALID_STATUS`
issue. The v2.1 pending list is always empty. The CLI stages and atomically
replaces `report.json` after validation. Batch input errors produce a diagnostic
on stderr and a nonzero exit while preserving any existing report.

The batch must be writable. Reconciliation holds invoices and distinct
normalized payment rows in memory. The standalone tests embed both approved
specifications and create isolated batches in the working directory. The
candidate awaits controller validation. To withdraw it, stop invoking it
and keep the existing reports.
