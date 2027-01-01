"""Reference solution for data-04: clean, join and summarise shipments."""
import csv
import json
from pathlib import Path


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


with Path("products.csv").open(encoding="utf-8", newline="") as handle:
    products = list(csv.DictReader(handle))
product_map = {row["sku"].strip(): row for row in products}
by_category = {row["category"].strip(): 0 for row in products}

entries = json.loads(Path("shipments.json").read_text(encoding="utf-8"))
seen = set()
kept = []
for entry in entries:
    sku = entry["sku"].strip() if isinstance(entry["sku"], str) else entry["sku"]
    destination = entry["destination"].strip().lower() if isinstance(entry["destination"], str) else entry["destination"]
    quantity = entry["quantity"]
    if not isinstance(sku, str) or sku not in product_map:
        continue
    if not (is_int(quantity) and quantity > 0):
        continue
    if entry["shipment_id"] in seen:
        continue
    seen.add(entry["shipment_id"])
    kept.append({"sku": sku, "quantity": quantity, "destination": destination})

by_destination = {}
total_units = 0
for entry in kept:
    product = product_map[entry["sku"]]
    by_category[product["category"].strip()] += entry["quantity"] * int(product["unit_price_cents"])
    total_units += entry["quantity"]
    destination = entry["destination"]
    if destination not in by_destination:
        by_destination[destination] = [0, 0]
    by_destination[destination][0] += 1
    by_destination[destination][1] += entry["quantity"]

top_destination = sorted(by_destination.items(), key=lambda item: (-item[1][1], item[0]))[0][0]
summary = {
    "shipments": len(kept),
    "units": total_units,
    "revenue_cents_by_category": by_category,
    "top_destination": top_destination,
}
with Path("summary.json").open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(summary, handle, indent=2, sort_keys=True)
    handle.write("\n")

with Path("by_destination.csv").open("w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["destination", "shipments", "units"])
    for destination in sorted(by_destination):
        counts = by_destination[destination]
        writer.writerow([destination, counts[0], counts[1]])
