"""Exit 0 if data-04 is solved: summary.json and by_destination.csv hold the exact metrics."""
import csv
import hashlib
import json
from pathlib import Path

PRODUCTS_SHA256 = "f1c19f2eb5382344aacd698a3b095d3308c9990396fee64ed4d11dff08f0f17a"
SHIPMENTS_SHA256 = "223e23aa0e1dc32811ed7b4b8800bf379eba35abda98971211c61f5859abeae2"


def fail(message):
    print(message)
    raise SystemExit(1)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


products_path = Path("products.csv")
shipments_path = Path("shipments.json")
for path, digest in ((products_path, PRODUCTS_SHA256), (shipments_path, SHIPMENTS_SHA256)):
    if not path.is_file():
        fail(f"{path.name} is missing")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        fail(f"{path.name} was modified")

with products_path.open(encoding="utf-8", newline="") as handle:
    products = list(csv.DictReader(handle))
product_map = {row["sku"].strip(): row for row in products}
categories = sorted({row["category"].strip() for row in products})

try:
    entries = json.loads(shipments_path.read_text(encoding="utf-8"))
except ValueError as exc:
    fail(f"shipments.json is not valid JSON: {exc}")
if not isinstance(entries, list):
    fail("shipments.json must hold a list")

seen = set()
kept = []
for entry in entries:
    sku = entry.get("sku")
    destination = entry.get("destination")
    quantity = entry.get("quantity")
    shipment_id = entry.get("shipment_id")
    sku = sku.strip() if isinstance(sku, str) else sku
    destination = destination.strip().lower() if isinstance(destination, str) else destination
    if not isinstance(sku, str) or sku not in product_map:
        continue
    if not (is_int(quantity) and quantity > 0):
        continue
    if shipment_id in seen:
        continue
    seen.add(shipment_id)
    kept.append({"sku": sku, "quantity": quantity, "destination": destination})

total_units = 0
by_category = {category: 0 for category in categories}
by_destination = {}
for entry in kept:
    product = product_map[entry["sku"]]
    category = product["category"].strip()
    by_category[category] += entry["quantity"] * int(product["unit_price_cents"])
    total_units += entry["quantity"]
    destination = entry["destination"]
    if destination not in by_destination:
        by_destination[destination] = [0, 0]
    by_destination[destination][0] += 1
    by_destination[destination][1] += entry["quantity"]

top_destination = sorted(by_destination.items(), key=lambda item: (-item[1][1], item[0]))[0][0]
expected_summary = {
    "shipments": len(kept),
    "units": total_units,
    "revenue_cents_by_category": by_category,
    "top_destination": top_destination,
}

summary_path = Path("summary.json")
if not summary_path.is_file():
    fail("summary.json is missing")
try:
    actual_summary = json.loads(summary_path.read_text(encoding="utf-8-sig"))
except ValueError as exc:
    fail(f"summary.json is not valid JSON: {exc}")
if not isinstance(actual_summary, dict):
    fail("summary.json must hold one JSON object")
if set(actual_summary) != set(expected_summary):
    fail(f"summary.json keys are {sorted(actual_summary)}, expected {sorted(expected_summary)}")
for key in ("shipments", "units"):
    if not is_int(actual_summary[key]):
        fail(f"{key} must be a JSON integer")
    if actual_summary[key] != expected_summary[key]:
        fail(f"{key} is {actual_summary[key]}, expected {expected_summary[key]}")
actual_categories = actual_summary["revenue_cents_by_category"]
if not isinstance(actual_categories, dict):
    fail("revenue_cents_by_category must be a JSON object")
if set(actual_categories) != set(expected_summary["revenue_cents_by_category"]):
    fail(
        "revenue_cents_by_category keys are "
        f"{sorted(actual_categories)}, expected {sorted(expected_summary['revenue_cents_by_category'])}"
    )
for category, value in expected_summary["revenue_cents_by_category"].items():
    if not is_int(actual_categories[category]):
        fail(f"revenue_cents_by_category[{category}] must be a JSON integer")
    if actual_categories[category] != value:
        fail(f"revenue_cents_by_category[{category}] is {actual_categories[category]}, expected {value}")
if actual_summary["top_destination"] != expected_summary["top_destination"]:
    fail(
        f"top_destination is {actual_summary['top_destination']!r}, "
        f"expected {expected_summary['top_destination']!r}"
    )

expected_rows = [
    [destination, str(counts[0]), str(counts[1])]
    for destination, counts in sorted(by_destination.items())
]
csv_path = Path("by_destination.csv")
if not csv_path.is_file():
    fail("by_destination.csv is missing")
with csv_path.open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.reader(handle))
if not rows:
    fail("by_destination.csv is empty")
if rows[0] != ["destination", "shipments", "units"]:
    fail(f"by_destination.csv header is {rows[0]!r}, expected ['destination', 'shipments', 'units']")
if rows[1:] != expected_rows:
    fail(f"by_destination.csv rows are {rows[1:]!r}, expected {expected_rows!r}")
print("OK")
