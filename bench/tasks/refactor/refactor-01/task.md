`sales.py` in the working directory turns sales records into a summary, but the whole job sits in one long function. Restructure it without changing what `summarize_sales(text)` returns.

Move the three steps into these module-level helpers, defined in `sales.py` itself (not imported from another module):

- `parse_records(text)` builds the records as a list of `(region, product, quantity, unit_price)` tuples, skipping blank lines and lines starting with `#`, and raising `ValueError` on a line that does not have four comma-separated fields.
- `revenue_by_region(records)` returns a dict mapping each region to `(number_of_orders, total_revenue)`, where an order earns `round(quantity * unit_price, 2)` and `total_revenue` is the sum over that region, rounded to 2 decimals.
- `format_summary(totals)` returns the summary lines as a list of strings, sorted by region name.

`summarize_sales(text)` must stay and must call the three helpers instead of doing their work itself.

Rules: every function in `sales.py`, nested ones included, is at most 15 lines long when counted from its `def` line to the last line of its body; `summarize_sales` is at most 8 lines long. Do not change `test_sales.py`; `python -m unittest test_sales` must still pass all six tests.
