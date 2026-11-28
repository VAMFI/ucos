"""Generate a report for a batch using reconciliation contract v2 or v2.1."""

import argparse
import csv
import hashlib
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path


APPROVED_SPECS = {
    "a1146b998a25f084ca424d762401726cf5d0b27d9cc0c4d3d2da00bd8133d95c": "v2",
    "321d551633435da4d8b72d491f211ec2e9254d4481fdebf6b938a9ac4a6a5ac0": "v2.1",
}
INVOICE_HEADER = ["invoice_id", "currency", "total"]
PAYMENT_HEADER = ["payment_id", "invoice_id", "currency", "amount", "status"]

AMOUNT = re.compile(
    r"(?P<sign>[+-]?)(?P<whole>[0-9]*)(?:\.(?P<fraction>[0-9]*))?"
    r"(?:[eE](?P<exponent>[+-]?[0-9]{1,3}))?"
)


def parse_cents(token):
    """Return integer cents, or None for an invalid trimmed token."""
    if len(token) > 80:
        return None
    match = AMOUNT.fullmatch(token)
    if match is None or match["sign"] == "-":
        return None
    fraction = match["fraction"] or ""
    digits = match["whole"] + fraction
    exponent = int(match["exponent"] or "0")
    if not digits or abs(exponent) > 100:
        return None
    coefficient = int(digits)
    if coefficient == 0:
        return None
    shift = exponent + 2 - len(fraction)
    if shift >= 0:
        return coefficient * 10**shift
    cents, remainder = divmod(coefficient, 10**(-shift))
    return None if remainder else cents


def money(cents):
    whole, fraction = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole}.{fraction:02d}"


def rows(path, header):
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.reader(source, strict=True)
        try:
            if next(reader, None) != header:
                raise ValueError(f"{path.name}: expected header {','.join(header)}")
            for fields in reader:
                if len(fields) != len(header):
                    raise ValueError(
                        f"{path.name}:{reader.line_num}: expected {len(header)} fields, "
                        f"got {len(fields)}"
                    )
                yield dict(zip(header, fields))
        except (csv.Error, UnicodeError) as error:
            raise ValueError(f"{path.name}: {error}") from error


def invoice_report(invoice_id, currency, total, paid):
    if paid <= 0:
        state = "unpaid"
    elif paid < total:
        state = "partial"
    elif paid == total:
        state = "paid"
    else:
        state = "overpaid"
    return {
        "invoice_id": invoice_id,
        "currency": currency,
        "total": money(total),
        "net_paid": money(paid),
        "balance": money(total - paid),
        "state": state,
    }


def reconcile(batch):
    spec = (batch / "SPEC.md").read_bytes()
    version = APPROVED_SPECS.get(hashlib.sha256(spec).hexdigest())
    if version is None:
        raise ValueError("SPEC.md does not match either approved contract (v2 or v2.1)")

    valid_statuses = {"settled", "refund"}
    if version == "v2":
        valid_statuses.add("pending")

    invoices = {}
    for row in rows(batch / "invoices.csv", INVOICE_HEADER):
        invoice_id = row["invoice_id"].strip().upper()
        currency = row["currency"].strip().upper()
        total = parse_cents(row["total"].strip())
        if not invoice_id or not currency or total is None:
            raise ValueError(f"invoices.csv: invalid invoice fields for {invoice_id!r}")
        if invoice_id in invoices:
            raise ValueError(f"invoices.csv: duplicate normalized invoice ID {invoice_id!r}")
        invoices[invoice_id] = currency, total

    payments = defaultdict(set)
    duplicates_ignored = 0
    for row in rows(batch / "payments.csv", PAYMENT_HEADER):
        payment_id = row["payment_id"].strip().upper()
        raw_amount = row["amount"].strip()
        cents = parse_cents(raw_amount)
        normalized = (
            row["invoice_id"].strip().upper(),
            row["currency"].strip().upper(),
            raw_amount if cents is None else cents,
            row["status"].strip().lower(),
        )
        group = payments[payment_id]
        if normalized in group:
            duplicates_ignored += 1
        group.add(normalized)

    net_paid = defaultdict(int)
    issues = []
    pending = []
    for payment_id, group in sorted(payments.items()):
        if len(group) > 1:
            reason = "CONFLICTING_PAYMENT_ID"
        else:
            (invoice_id, currency, amount, status), = group
            if isinstance(amount, str):
                reason = "INVALID_AMOUNT"
            elif status not in valid_statuses:
                reason = "INVALID_STATUS"
            elif status == "pending":
                pending.append(payment_id)
                continue
            elif invoice_id not in invoices:
                reason = "UNKNOWN_INVOICE"
            elif currency != invoices[invoice_id][0]:
                reason = "CURRENCY_MISMATCH"
            else:
                net_paid[invoice_id] += amount if status == "settled" else -amount
                continue
        issues.append({"payment_id": payment_id, "reason": reason})

    return {
        "invoices": [
            invoice_report(invoice_id, currency, total, net_paid[invoice_id])
            for invoice_id, (currency, total) in sorted(invoices.items())
        ],
        "issues": issues,
        "pending": pending,
        "duplicates_ignored": duplicates_ignored,
    }


def write_report(batch, report):
    content = json.dumps(report, indent=2) + "\n"
    with tempfile.TemporaryDirectory(dir=batch, prefix=".reconcile-") as staging:
        staged_report = Path(staging) / "report.json"
        staged_report.write_text(content, encoding="utf-8")
        staged_report.replace(batch / "report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch_directory", type=Path)
    batch = parser.parse_args().batch_directory
    csv.field_size_limit(sys.maxsize)
    try:
        report = reconcile(batch)
        write_report(batch, report)
    except (OSError, ValueError) as error:
        print(f"reconcile: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
