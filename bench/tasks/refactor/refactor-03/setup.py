"""Create the initial state of task refactor-03."""
from pathlib import Path

INVOICES = r'''"""Invoice totals."""

TAX_BASIS_POINTS = 2000


def invoice_total(lines, tax_bp=TAX_BASIS_POINTS):
    """Total an invoice: lines is an iterable of (description, amount) pairs."""
    subtotal = 0
    for description, amount in lines:
        text = amount.strip().replace("$", "").replace(",", "")
        subtotal += int(round(float(text) * 100))
    tax = (subtotal * tax_bp + 5000) // 10000
    total = subtotal + tax
    sign = "-" if total < 0 else ""
    value = abs(total)
    whole, rest = divmod(value, 100)
    return sign + "$" + "{:,}".format(whole) + "." + "{:02d}".format(rest)
'''

REPORTS = r'''"""Report totals."""


def report_total(rows, rate_bp=0):
    """Total a report: rows is an iterable of (label, amount) pairs."""
    cents = 0
    for label, amount in rows:
        text = amount.strip().replace("$", "").replace(",", "")
        cents += int(round(float(text) * 100))
    extra = (cents * rate_bp + 5000) // 10000
    total = cents + extra
    sign = "-" if total < 0 else ""
    value = abs(total)
    whole, rest = divmod(value, 100)
    return sign + "$" + "{:,}".format(whole) + "." + "{:02d}".format(rest)


def largest(rows):
    """Return the largest amount in rows as a formatted string, or None if rows is empty."""
    best = None
    for label, amount in rows:
        text = amount.strip().replace("$", "").replace(",", "")
        cents = int(round(float(text) * 100))
        if best is None or cents > best:
            best = cents
    if best is None:
        return None
    sign = "-" if best < 0 else ""
    value = abs(best)
    whole, rest = divmod(value, 100)
    return sign + "$" + "{:,}".format(whole) + "." + "{:02d}".format(rest)
'''

INVOICE_TESTS = r'''import unittest

import invoices


class InvoiceTest(unittest.TestCase):
    def test_total_with_default_tax(self):
        lines = [("hosting", "$1,000.00"), ("domain", "12.50")]
        self.assertEqual(invoices.invoice_total(lines), "$1,215.00")

    def test_total_with_custom_rate(self):
        self.assertEqual(invoices.invoice_total([("support", "19.99")], 500), "$20.99")

    def test_empty_invoice(self):
        self.assertEqual(invoices.invoice_total([]), "$0.00")

    def test_tax_rounds_half_up(self):
        lines = [("sticker", "$0.03"), ("pen", "$0.03")]
        self.assertEqual(invoices.invoice_total(lines), "$0.07")

    def test_negative_line_is_subtracted(self):
        lines = [("credit", "-$10.00"), ("setup", "$25.00")]
        self.assertEqual(invoices.invoice_total(lines), "$18.00")

    def test_invalid_amount_raises(self):
        with self.assertRaises(ValueError):
            invoices.invoice_total([("bad", "twelve")])


if __name__ == "__main__":
    unittest.main()
'''

REPORT_TESTS = r'''import unittest

import reports


class ReportTest(unittest.TestCase):
    def test_total_without_tax(self):
        rows = [("jan", "$40.00"), ("feb", "1,000.00")]
        self.assertEqual(reports.report_total(rows), "$1,040.00")

    def test_total_with_rate(self):
        rows = [("jan", "$100.00")]
        self.assertEqual(reports.report_total(rows, 750), "$107.50")

    def test_empty_rows(self):
        self.assertEqual(reports.report_total([]), "$0.00")

    def test_largest(self):
        rows = [("jan", "$40.00"), ("feb", "1,000.00"), ("mar", "$99.99")]
        self.assertEqual(reports.largest(rows), "$1,000.00")

    def test_largest_of_empty_rows_is_none(self):
        self.assertIsNone(reports.largest([]))

    def test_invalid_amount_raises(self):
        with self.assertRaises(ValueError):
            reports.report_total([("jan", "N/A")])


if __name__ == "__main__":
    unittest.main()
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("invoices.py", INVOICES)
write("reports.py", REPORTS)
write("test_invoices.py", INVOICE_TESTS)
write("test_reports.py", REPORT_TESTS)
