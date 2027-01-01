"""Exit 0 if output-01 is solved: inventory.md reports inventory.csv correctly."""
import csv
import re
from decimal import Decimal
from pathlib import Path

HEADER = ["SKU", "Name", "Category", "Quantity", "Unit price", "Line total"]
SEPARATOR_CELL = re.compile(r"^:?-{3,}:?$")


def fail(message):
    print(message)
    raise SystemExit(1)


def cells(line):
    parts = line.split("|")
    if parts and parts[0].strip() == "":
        parts = parts[1:]
    if parts and parts[-1].strip() == "":
        parts = parts[:-1]
    return [part.strip() for part in parts]


if not Path("inventory.md").is_file():
    fail("inventory.md is missing")

with open("inventory.csv", encoding="utf-8", newline="") as handle:
    data = list(csv.DictReader(handle))

expected = []
units = 0
value = Decimal("0")
for row in data:
    quantity = int(row["quantity"])
    price = Decimal(row["unit_price"])
    line_total = quantity * price
    units += quantity
    value += line_total
    expected.append([row["sku"], row["name"], row["category"], str(quantity), format(price, ".2f"), format(line_total, ".2f")])

text = Path("inventory.md").read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
lines = [line.strip() for line in text.split("\n")]

if "# Inventory report" not in lines:
    fail("inventory.md must contain the heading line '# Inventory report'")

table = [line for line in lines if line.startswith("|")]
if len(table) < 3:
    fail("inventory.md must contain a Markdown table with a header, a separator and data rows")
header = cells(table[0])
if header != HEADER:
    fail("table header is %r, expected %r" % (header, HEADER))
separator = cells(table[1])
if len(separator) != len(HEADER) or not all(SEPARATOR_CELL.match(cell) for cell in separator):
    fail("the second table line must be a separator row of dashes")
rows = [cells(line) for line in table[2:]]
if len(rows) != len(expected):
    fail("table has %d data rows, expected %d" % (len(rows), len(expected)))
for index, (got, want) in enumerate(zip(rows, expected), start=1):
    if got != want:
        fail("row %d is %r, expected %r" % (index, got, want))

summary = [line for line in lines if line.startswith("Total:")]
if len(summary) != 1:
    fail("inventory.md must contain exactly one line starting with 'Total:'")
want_summary = "Total: %d rows, %d units, total value %s" % (len(expected), units, format(value, ".2f"))
if summary[0] != want_summary:
    fail("summary line is %r, expected %r" % (summary[0], want_summary))

print("inventory.md matches inventory.csv")
