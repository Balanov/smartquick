The script `run.py` reads `sales.csv` and builds a regional sales summary, but the files it writes are wrong. Fix `run.py` so that running `python run.py` in the working directory produces the correct output. Edit only `run.py`; leave `sales.csv` exactly as it is.

`sales.csv` has the header `month,region,units,unit_price`. The rows are grouped into monthly blocks, and one or more blank lines may separate the blocks: blank lines are never data and may appear anywhere in the file. Every other line is one sale of `units` whole units at `unit_price`.

`python run.py` must write:

- `out/region_summary.csv` with the header line `region,units,revenue`, then one row per region ordered by region name. `units` is the total number of units sold in that region over all months, and `revenue` is the region's total income, the sum of `units * unit_price` over its sales, written with exactly two decimals, for example `East,11,76.75`.
- `out/total.txt` containing the single line `total_revenue=<number>`: the sum of all regional revenue, again with exactly two decimals.

For example, two North sales of 4 units at 12.50 and 5 units at 12.50 give the row `North,9,112.50`.