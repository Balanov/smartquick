"""Reference solution for data-03: clean, join and summarise orders."""
import csv
import json
from pathlib import Path


def read_csv(name):
    with Path(name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def is_digits(text):
    return bool(text) and text.isascii() and text.isdigit()


customers = {row["customer_id"].strip(): row for row in read_csv("customers.csv")}
by_region = {row["region"].strip(): 0 for row in customers.values()}
by_tier = {row["tier"].strip(): 0 for row in customers.values()}

seen = set()
kept = []
for row in read_csv("orders.csv"):
    clean = {key: (value or "").strip() for key, value in row.items() if key is not None}
    if not (is_digits(clean["units"]) and int(clean["units"]) > 0):
        continue
    if not is_digits(clean["unit_price_cents"]):
        continue
    if clean["status"] == "cancelled":
        continue
    if clean["customer_id"] not in customers:
        continue
    if clean["order_id"] in seen:
        continue
    seen.add(clean["order_id"])
    kept.append(clean)

total = 0
for row in kept:
    customer = customers[row["customer_id"]]
    revenue = int(row["units"]) * int(row["unit_price_cents"])
    total += revenue
    by_region[customer["region"].strip()] += revenue
    by_tier[customer["tier"].strip()] += 1

top_region = sorted(by_region.items(), key=lambda item: (-item[1], item[0]))[0][0]
report = {
    "orders": len(kept),
    "revenue_cents_total": total,
    "revenue_cents_by_region": by_region,
    "orders_by_tier": by_tier,
    "top_region": top_region,
}
with Path("report.json").open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, indent=2, sort_keys=True)
    handle.write("\n")
