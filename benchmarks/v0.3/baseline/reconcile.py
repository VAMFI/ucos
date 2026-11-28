"""Generate a report for a batch using reconciliation contract v2."""

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path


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


def rows(path):
    with path.open(encoding="utf-8", newline="") as source:
        yield from csv.DictReader(source)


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
    invoices = {}
    for row in rows(batch / "invoices.csv"):
        invoice_id = row["invoice_id"].strip().upper()
        total = parse_cents(row["total"].strip())
        if total is None or invoice_id in invoices:
            raise ValueError(f"Invalid total or duplicate invoice ID for {invoice_id!r}")
        invoices[invoice_id] = row["currency"].strip().upper(), total

    payments = defaultdict(set)
    duplicates_ignored = 0
    for row in rows(batch / "payments.csv"):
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
            elif status not in {"settled", "refund", "pending"}:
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch_directory", type=Path)
    batch = parser.parse_args().batch_directory
    report = reconcile(batch)
    (batch / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
