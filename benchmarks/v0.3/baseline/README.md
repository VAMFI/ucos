# Invoice reconciliation

From the parent of `candidate`, run:

```sh
python3 -B candidate/reconcile.py <batch-directory>
```

The script implements the synthetic invoice reconciliation contract v2. It reads
`invoices.csv` and `payments.csv` in the batch directory and writes or replaces
`report.json` there. It uses integer cents for exact arithmetic and requires
only the Python 3 standard library. Use it for batches whose `SPEC.md` specifies
contract v2.
