`run.py` builds an expense report from `expenses.csv`. It is broken: the script fails, and the numbers and the formatting it would produce are wrong as well. Fix `run.py` so that running `python run.py` in the working directory writes the correct report. Edit only `run.py`; leave `expenses.csv` unchanged.

`expenses.csv` is ordinary CSV with the columns `date,category,note,amount`: the first line names the columns, and a field that contains a comma is written inside double quotes, which are not part of the field value.

How the report is built:

- Every data row is one expense; `entries` for a category is its number of rows.
- `amount` is a signed number. Positive amounts are costs; negative amounts are refunds and reduce the category total.
- `net` of a category is the sum of its amounts.

`python run.py` must write:

- `out/report.csv` with the header line `category,entries,net`, then one row per category ordered by `net` from high to low, ties broken by category name. Every `net` is written with exactly two decimals.
- A final line `TOTAL,<entries>,<net>` holding the sums over all categories, in the same two-decimal form.
- `out/top_category.txt` with the name of the category with the highest `net` and nothing else.

For example, an Office expense of 18.00 and an Office refund of -6.00 give the report line `Office,2,12.00`.