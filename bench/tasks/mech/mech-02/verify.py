"""Exit 0 if out/by_region.csv holds the order count and amount sum per region."""
import csv
import random
import sys
from decimal import Decimal
from pathlib import Path

REGIONS = ["North", "South", "East", "West", "Central", "Coastal"]
PRODUCTS = ["Notebook", "Pen, blue", "Stapler", "Paper, 5 reams", "Desk lamp", "Cable, USB-C", "Folder"]

random.seed(202)
rows = ["order_id,region,product,amount"]
for i in range(1, 301):
    product = random.choice(PRODUCTS)
    cell = '"' + product + '"' if "," in product else product
    rows.append(f"ORD-{i:04d},{random.choice(REGIONS)},{cell},{random.randint(-2500, 40000) / 100:.2f}")
if Path("sales.csv").read_text(encoding="utf-8") != "\n".join(rows) + "\n":
    sys.exit("sales.csv was changed")

orders, totals = {}, {}
with open("sales.csv", encoding="utf-8", newline="") as fh:
    for row in csv.DictReader(fh):
        orders[row["region"]] = orders.get(row["region"], 0) + 1
        totals[row["region"]] = totals.get(row["region"], Decimal("0")) + Decimal(row["amount"])
expected = ["region,orders,total"] + [f"{region},{orders[region]},{totals[region]:.2f}" for region in sorted(orders)]
out = Path("out") / "by_region.csv"
if not out.is_file():
    sys.exit("out/by_region.csv is missing")
lines = out.read_text(encoding="utf-8").splitlines()
if lines != expected:
    sys.exit(f"out/by_region.csv is wrong: {lines!r}")
