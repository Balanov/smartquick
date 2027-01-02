"""Reference solution for mech-02."""
import csv
from decimal import Decimal
from pathlib import Path

orders, totals = {}, {}
with open("sales.csv", encoding="utf-8", newline="") as fh:
    for row in csv.DictReader(fh):
        orders[row["region"]] = orders.get(row["region"], 0) + 1
        totals[row["region"]] = totals.get(row["region"], Decimal("0")) + Decimal(row["amount"])
lines = ["region,orders,total"] + [f"{region},{orders[region]},{totals[region]:.2f}" for region in sorted(orders)]
out = Path("out")
out.mkdir(exist_ok=True)
(out / "by_region.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
