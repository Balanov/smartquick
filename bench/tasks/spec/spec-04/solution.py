"""Reference solution for spec-04: write money.py."""
from pathlib import Path

MODULE = r'''import re
from decimal import Decimal, ROUND_HALF_UP

AMOUNT = re.compile(r"^(-?)(\$?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?$")


def parse_amount(text):
    if not isinstance(text, str):
        raise ValueError("amount must be text")
    match = AMOUNT.match(text.strip())
    if match is None:
        raise ValueError(f"invalid amount: {text!r}")
    sign, _, whole, fraction = match.groups()
    cents = int(whole.replace(",", "")) * 100 + int((fraction or "").ljust(2, "0"))
    return -cents if sign else cents


def format_amount(cents):
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    return f"{sign}${whole:,}.{fraction:02d}"


def average_amount(amounts):
    values = list(amounts)
    if not values:
        raise ValueError("at least one amount is required")
    mean = Decimal(sum(values)) / Decimal(len(values))
    return int(mean.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def split_bill(total_cents, people):
    if people < 1:
        raise ValueError("people must be at least 1")
    if total_cents < 0:
        raise ValueError("total must not be negative")
    base, extra = divmod(total_cents, people)
    return [base + (1 if index < extra else 0) for index in range(people)]
'''

Path("money.py").write_text(MODULE, encoding="utf-8", newline="\n")
