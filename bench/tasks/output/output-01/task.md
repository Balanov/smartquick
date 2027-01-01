Read `inventory.csv` in the working directory. It has a header row and the columns `sku`, `name`, `category`, `quantity`, `unit_price`.

Write `inventory.md` with:

1. The heading line `# Inventory report`.
2. One Markdown table: a header row whose cells are exactly `SKU`, `Name`, `Category`, `Quantity`, `Unit price`, `Line total`; a separator row of dashes; then one row for every data row of the CSV, in the same order as the CSV.
   - `Unit price` is the CSV price written with two decimals.
   - `Line total` is quantity times unit price, written with two decimals.
   - Write all numbers as plain digits without thousands separators.
3. After the table, one line in exactly this form:
   `Total: <rows> rows, <units> units, total value <value>`
   where `<rows>` is the number of data rows, `<units>` the sum of the quantities and `<value>` the sum of the line totals with two decimals. For example, a file of 3 rows, 12 units and 100.50 in total would end with `Total: 3 rows, 12 units, total value 100.50`.

Do not change `inventory.csv`.
