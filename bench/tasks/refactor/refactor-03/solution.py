"""Reference solution for refactor-03: extract the shared money code into money.py."""

MONEY = r'''"""Parsing, formatting and taxing money amounts."""


def to_cents(text):
    """Convert an amount string such as "$1,234.50" into an int of cents."""
    value = text.strip()
    sign = 1
    if value[:1] in ("+", "-"):
        if value[0] == "-":
            sign = -1
        value = value[1:]
    if value.startswith("$"):
        value = value[1:]
    value = value.replace(",", "")
    whole, dot, fraction = value.partition(".")
    if dot and (not fraction or not fraction.isdigit() or len(fraction) > 2):
        raise ValueError("not an amount: " + text)
    if not whole.isdigit():
        raise ValueError("not an amount: " + text)
    return sign * (int(whole) * 100 + int((fraction + "00")[:2]))


def from_cents(cents):
    """Format an int of cents as "$1,234.50"."""
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return "%s$%s.%02d" % (sign, "{:,}".format(whole), rest)


def tax_of(cents, basis_points):
    """Return the tax on cents at basis_points, rounded half up."""
    return (cents * basis_points + 5000) // 10000
'''

INVOICES = r'''"""Invoice totals."""
from money import from_cents, tax_of, to_cents

TAX_BASIS_POINTS = 2000


def invoice_total(lines, tax_bp=TAX_BASIS_POINTS):
    """Total an invoice: lines is an iterable of (description, amount) pairs."""
    subtotal = sum(to_cents(amount) for description, amount in lines)
    return from_cents(subtotal + tax_of(subtotal, tax_bp))
'''

REPORTS = r'''"""Report totals."""
from money import from_cents, tax_of, to_cents


def report_total(rows, rate_bp=0):
    """Total a report: rows is an iterable of (label, amount) pairs."""
    cents = sum(to_cents(amount) for label, amount in rows)
    return from_cents(cents + tax_of(cents, rate_bp))


def largest(rows):
    """Return the largest amount in rows as a formatted string, or None if rows is empty."""
    values = [to_cents(amount) for label, amount in rows]
    if not values:
        return None
    return from_cents(max(values))
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("money.py", MONEY)
write("invoices.py", INVOICES)
write("reports.py", REPORTS)
