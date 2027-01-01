`invoices.py` and `reports.py` in the working directory each carry their own copy of the same money code: parsing amounts and formatting cents. Remove the duplication.

Create `money.py` with these three module-level functions:

- `to_cents(text)`: takes an amount string with an optional leading sign, an optional `$`, digits with optional comma grouping and at most two decimal places, such as "$1,234.50", "12.5" or "-$10.00". Returns the amount as an `int` of cents and raises `ValueError` for any other string.
- `from_cents(cents)`: the inverse; returns a string such as "$1,234.50" or "-$12.50" (comma grouping, two decimals, sign in front of the `$`).
- `tax_of(cents, basis_points)`: the tax in cents for a non-negative amount, that is `cents * basis_points / 10000` rounded half up.

Then make both modules use it. Outside docstrings, neither `invoices.py` nor `reports.py` may contain a string literal with `$` or `{:,`; each must import `money`; `invoice_total` and `report_total` must call `to_cents`, `tax_of` and `from_cents`, and `largest` must call `to_cents` and `from_cents`. Keep `TAX_BASIS_POINTS` in `invoices.py`.

Keep the public functions exactly as they are: `invoice_total(lines, tax_bp=TAX_BASIS_POINTS)`, `report_total(rows, rate_bp=0)`, `largest(rows)` - same names, parameters, defaults and returned values.

Do not change `test_invoices.py` or `test_reports.py`; `python -m unittest test_invoices test_reports` must still pass all twelve tests.
