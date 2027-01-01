"""Reference solution for output-01: build inventory.md from inventory.csv."""
import csv
from decimal import Decimal

with open("inventory.csv", encoding="utf-8", newline="") as handle:
    rows = list(csv.DictReader(handle))

lines = [
    "# Inventory report",
    "",
    "| SKU | Name | Category | Quantity | Unit price | Line total |",
    "| --- | --- | --- | ---: | ---: | ---: |",
]
units = 0
value = Decimal("0")
for row in rows:
    quantity = int(row["quantity"])
    price = Decimal(row["unit_price"])
    line_total = quantity * price
    units += quantity
    value += line_total
    lines.append("| %s | %s | %s | %d | %s | %s |" % (row["sku"], row["name"], row["category"], quantity, format(price, ".2f"), format(line_total, ".2f")))
lines += ["", "Total: %d rows, %d units, total value %s" % (len(rows), units, format(value, ".2f"))]

with open("inventory.md", "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(lines) + "\n")
