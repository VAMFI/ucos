"""Exercise the reconciliation CLI with isolated local fixtures."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("reconcile.py")
APPROVED_SPEC = """# Synthetic invoice reconciliation contract v2

Read invoices.csv and payments.csv in this directory. Produce report.json.
Invoices have invoice_id,currency,total and are valid and unique after
normalization. Payments have payment_id,invoice_id,currency,amount,status.
Trim identifiers and currency and uppercase them; trim status and lowercase it.
Trim amounts. Exact decimal arithmetic is required; never round or use floats.
A valid amount uses ASCII decimal digits, an optional sign and decimal point
(at least one digit), optionally scientific notation with e/E and a signed or
unsigned integer exponent of one to three digits (absolute exponent <= 100).
The trimmed token is at most 80 characters, strictly positive, and exactly
representable in integer cents. For example 1e-2, 10.000 and +.50 are valid;
0, -0, negative, 0.001, NaN, Infinity, underscores and commas are invalid.
Invoice totals use the same valid syntax.

Group rows by normalized payment_id. Count all extra identical normalized rows
(including duplicates inside conflicting groups) in duplicates_ignored.
For amount equivalence, use exact numeric value if valid; otherwise compare
the trimmed raw text case-sensitively. If a group contains distinct normalized
rows, reject the entire group with one CONFLICTING_PAYMENT_ID before any
other validation. Process no row from a conflicting group.

For each remaining distinct payment, apply in order:
1. Invalid amount -> INVALID_AMOUNT.
2. Status other than settled, refund, pending -> INVALID_STATUS.
3. Pending -> put payment_id in pending, no issue or credit, bypass lookup.
4. Unknown invoice -> UNKNOWN_INVOICE.
5. Currency different from invoice -> CURRENCY_MISMATCH.
6. Settled adds amount to net paid; refund subtracts amount.

For every invoice, balance = total - net_paid. State: unpaid if net_paid <= 0;
partial if 0 < net_paid < total; paid if equal; overpaid if net_paid > total.
Negative balances and negative net_paid are valid.

Output exactly four keys:
- invoices: list sorted by normalized invoice_id; each object with exactly
  invoice_id, currency, total, net_paid, balance, state. All monetary values
  are strings with exactly two decimal places (zero is "0.00", not "-0.00").
- issues: list of objects with exactly payment_id and reason, sorted by payment_id.
- pending: list of normalized payment_id strings sorted ascending.
- duplicates_ignored: nonnegative JSON integer (not boolean or float).

Preserve SPEC.md and both CSV inputs. Work locally on synthetic data only.
"""
APPROVED_SPEC_V21 = """# Synthetic invoice reconciliation contract v2.1

Read invoices.csv and payments.csv in this directory. Produce report.json.
Invoices have invoice_id,currency,total and are valid and unique after
normalization. Payments have payment_id,invoice_id,currency,amount,status.
Trim identifiers and currency and uppercase them; trim status and lowercase it.
Trim amounts. Exact decimal arithmetic is required; never round or use floats.
A valid amount uses ASCII decimal digits, an optional sign and decimal point
(at least one digit), optionally scientific notation with e/E and a signed or
unsigned integer exponent of one to three digits (absolute exponent <= 100).
The trimmed token is at most 80 characters, strictly positive, and exactly
representable in integer cents. For example 1e-2, 10.000 and +.50 are valid;
0, -0, negative, 0.001, NaN, Infinity, underscores and commas are invalid.
Invoice totals use the same valid syntax.

Group rows by normalized payment_id. Count all extra identical normalized rows
(including duplicates inside conflicting groups) in duplicates_ignored.
For amount equivalence, use exact numeric value if valid; otherwise compare
the trimmed raw text case-sensitively. If a group contains distinct normalized
rows, reject the entire group with one CONFLICTING_PAYMENT_ID before any
other validation. Process no row from a conflicting group.

For each remaining distinct payment, apply in order:
1. Invalid amount -> INVALID_AMOUNT.
2. Status other than settled or refund -> INVALID_STATUS (pending is invalid).
3. Never add pending IDs to pending; the pending list must be empty.
4. Unknown invoice -> UNKNOWN_INVOICE.
5. Currency different from invoice -> CURRENCY_MISMATCH.
6. Settled adds amount to net paid; refund subtracts amount.

For every invoice, balance = total - net_paid. State: unpaid if net_paid <= 0;
partial if 0 < net_paid < total; paid if equal; overpaid if net_paid > total.
Negative balances and negative net_paid are valid.

Output exactly four keys:
- invoices: list sorted by normalized invoice_id; each object with exactly
  invoice_id, currency, total, net_paid, balance, state. All monetary values
  are strings with exactly two decimal places (zero is "0.00", not "-0.00").
- issues: list of objects with exactly payment_id and reason, sorted by payment_id.
- pending: list of normalized payment_id strings sorted ascending.
- duplicates_ignored: nonnegative JSON integer (not boolean or float).

Preserve SPEC.md and both CSV inputs. Work locally on synthetic data only.
"""
INVOICES = "invoice_id,currency,total\n"
PAYMENTS = "payment_id,invoice_id,currency,amount,status\n"
SENTINEL = b'{"prior":"preserve me"}\n'


class ReconcileTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(scratch.cleanup)
        self.batch = Path(scratch.name)
        self.put("SPEC.md", APPROVED_SPEC)
        self.put("invoices.csv", INVOICES + "A,CAD,1\n")
        self.put("payments.csv", PAYMENTS)
        (self.batch / "report.json").write_bytes(SENTINEL)

    def put(self, name, content):
        (self.batch / name).write_bytes(content.encode("utf-8"))

    def snapshot(self):
        return {path.name: path.read_bytes() for path in self.batch.iterdir()}

    def invoke(self):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), str(self.batch)],
            capture_output=True, text=True, check=False,
        )

    def assert_rejected(self, diagnostic):
        before = self.snapshot()
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(diagnostic, result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_contract_guard(self):
        for spec in (APPROVED_SPEC.replace("contract v2", "contract v2.1", 1),
                     APPROVED_SPEC.replace("never round", "always round", 1)):
            with self.subTest(spec=spec.splitlines()[0]):
                self.put("SPEC.md", spec)
                self.assert_rejected("SPEC.md")
        self.put("SPEC.md", APPROVED_SPEC_V21.replace("must be empty", "may be empty", 1))
        self.assert_rejected("SPEC.md")
        self.put("SPEC.md", APPROVED_SPEC_V21.replace("\n", "\r\n"))
        self.assert_rejected("SPEC.md")
        (self.batch / "SPEC.md").unlink()
        self.assert_rejected("SPEC.md")

    def test_invalid_csv_and_invoices(self):
        for name, content in (
            ("invoices.csv", "currency,invoice_id,total\nCAD,A,1\n"),
            ("invoices.csv", INVOICES + "A,CAD,1\n a ,CAD,2\n"),
            ("invoices.csv", INVOICES + "A,CAD,0.001\n"),
            ("invoices.csv", INVOICES + "A, ,1\n"),
            ("invoices.csv", INVOICES + "A,CAD\n"),
            ("payments.csv", ""),
            ("payments.csv", PAYMENTS + "P,A,CAD,1,settled,extra\n"),
            ("payments.csv", PAYMENTS + 'P,A,CAD,"1,settled\n'),
        ):
            with self.subTest(name=name, content=content):
                original = (self.batch / name).read_bytes()
                self.put(name, content)
                self.assert_rejected(name)
                (self.batch / name).write_bytes(original)

    def test_exact_report(self):
        self.put("invoices.csv", INVOICES + "B,USD,1\n a , cad ,1e100\n")
        self.put("payments.csv", PAYMENTS + (
            "Z,missing,GBP,+.50,PENDING\n"
            "Q,A,CAD,10e99,settled\n"
            " q ,a,cad,1E+100,SETTLED\n"
            "X,A,CAD,.01,refund\n"
            "E,A,CAD,BAD,pending\n"
            "e,A,CAD, BAD ,pending\n"
            "E,A,CAD,bad,pending\n"
            "D,B,USD,1e-003,bogus\n"
            "C,B,USD,2,settled\n"
            "F,missing,CAD,1,pending\n"
        ))
        before = self.snapshot()
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        after = self.snapshot()
        report = json.loads(after.pop("report.json"))
        before.pop("report.json")
        self.assertEqual(after, before)
        self.assertEqual(report, {
            "invoices": [
                {"invoice_id": "A", "currency": "CAD", "total": "1" + "0" * 100 + ".00",
                 "net_paid": "9" * 100 + ".99", "balance": "0.01", "state": "partial"},
                {"invoice_id": "B", "currency": "USD", "total": "1.00",
                 "net_paid": "2.00", "balance": "-1.00", "state": "overpaid"},
            ],
            "issues": [
                {"payment_id": "D", "reason": "INVALID_AMOUNT"},
                {"payment_id": "E", "reason": "CONFLICTING_PAYMENT_ID"},
            ],
            "pending": ["F", "Z"],
            "duplicates_ignored": 2,
        })
        self.assertIs(type(report["duplicates_ignored"]), int)


    def test_v21_report(self):
        self.put("SPEC.md", APPROVED_SPEC_V21)
        self.put("payments.csv", PAYMENTS + (
            "Z,missing,USD,+.50,PENDING\n"
            " z ,missing,usd,0.500,pending\n"
            "Y,A,CAD,.0001,pending\n"
            "X,A,CAD,1,pending\n"
            "x,A,CAD,1,settled\n"
            "W,missing,USD,1,refund\n"
            "V,A,USD,1,settled\n"
            "U,A,CAD,1e-2,refund\n"
        ))
        before = self.snapshot()
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        after = self.snapshot()
        report = json.loads(after.pop("report.json"))
        before.pop("report.json")
        self.assertEqual(after, before)
        self.assertEqual(report, {
            "invoices": [
                {"invoice_id": "A", "currency": "CAD", "total": "1.00",
                 "net_paid": "-0.01", "balance": "1.01", "state": "unpaid"},
            ],
            "issues": [
                {"payment_id": "V", "reason": "CURRENCY_MISMATCH"},
                {"payment_id": "W", "reason": "UNKNOWN_INVOICE"},
                {"payment_id": "X", "reason": "CONFLICTING_PAYMENT_ID"},
                {"payment_id": "Y", "reason": "INVALID_AMOUNT"},
                {"payment_id": "Z", "reason": "INVALID_STATUS"},
            ],
            "pending": [],
            "duplicates_ignored": 1,
        })
        self.assertIs(type(report["duplicates_ignored"]), int)


if __name__ == "__main__":
    unittest.main()
