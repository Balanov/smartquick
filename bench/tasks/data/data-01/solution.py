"""Reference solution for data-01: total revenue per region."""
import csv
import json
from collections import defaultdict
from pathlib import Path

totals = defaultdict(int)
with Path("sales.csv").open(encoding="utf-8", newline="") as handle:
    for row in csv.DictReader(handle):
        totals[row["region"].strip()] += int(row["units"]) * int(row["unit_price_cents"])

with Path("revenue_by_region.json").open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(dict(sorted(totals.items())), handle, indent=2)
    handle.write("\n")
