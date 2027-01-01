"""Exit 0 if data-03 is solved: report.json holds the exact cleaned-order metrics."""
import csv
import hashlib
import json
from pathlib import Path

CUSTOMERS_SHA256 = "d9de2b04fdf19c8a86f0c9ef84219919b2c270e331ff261b50bf60bd968b057b"
ORDERS_SHA256 = "1f565044a0b0bc81af4f3c5481b436938c521a8ddb43d974718a36c26ed98b07"


def fail(message):
    print(message)
    raise SystemExit(1)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_digits(text):
    return bool(text) and text.isascii() and text.isdigit()


customers_path = Path("customers.csv")
orders_path = Path("orders.csv")
for path, digest in ((customers_path, CUSTOMERS_SHA256), (orders_path, ORDERS_SHA256)):
    if not path.is_file():
        fail(f"{path.name} is missing")
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        fail(f"{path.name} was modified")

with customers_path.open(encoding="utf-8", newline="") as handle:
    customers = list(csv.DictReader(handle))
customer_map = {row["customer_id"].strip(): row for row in customers}
regions = sorted({row["region"].strip() for row in customers})
tiers = sorted({row["tier"].strip() for row in customers})

with orders_path.open(encoding="utf-8", newline="") as handle:
    raw_orders = list(csv.DictReader(handle))

seen = set()
kept = []
for row in raw_orders:
    values = {key: (value or "").strip() for key, value in row.items() if key is not None}
    units = values["units"]
    price = values["unit_price_cents"]
    if not (is_digits(units) and int(units) > 0):
        continue
    if not is_digits(price):
        continue
    if values["status"] == "cancelled":
        continue
    if values["customer_id"] not in customer_map:
        continue
    order_id = values["order_id"]
    if order_id in seen:
        continue
    seen.add(order_id)
    kept.append(values)

revenue_total = 0
by_region = {region: 0 for region in regions}
by_tier = {tier: 0 for tier in tiers}
for row in kept:
    customer = customer_map[row["customer_id"]]
    revenue = int(row["units"]) * int(row["unit_price_cents"])
    revenue_total += revenue
    by_region[customer["region"].strip()] += revenue
    by_tier[customer["tier"].strip()] += 1

top_region = sorted(by_region.items(), key=lambda item: (-item[1], item[0]))[0][0]
expected = {
    "orders": len(kept),
    "revenue_cents_total": revenue_total,
    "revenue_cents_by_region": by_region,
    "orders_by_tier": by_tier,
    "top_region": top_region,
}

output = Path("report.json")
if not output.is_file():
    fail("report.json is missing")
try:
    actual = json.loads(output.read_text(encoding="utf-8-sig"))
except ValueError as exc:
    fail(f"report.json is not valid JSON: {exc}")
if not isinstance(actual, dict):
    fail("report.json must hold one JSON object")
if set(actual) != set(expected):
    fail(f"keys are {sorted(actual)}, expected {sorted(expected)}")
for key in ("orders", "revenue_cents_total"):
    if not is_int(actual[key]):
        fail(f"{key} must be a JSON integer")
    if actual[key] != expected[key]:
        fail(f"{key} is {actual[key]}, expected {expected[key]}")
for key in ("revenue_cents_by_region", "orders_by_tier"):
    actual_map = actual[key]
    if not isinstance(actual_map, dict):
        fail(f"{key} must be a JSON object")
    if set(actual_map) != set(expected[key]):
        fail(f"{key} keys are {sorted(actual_map)}, expected {sorted(expected[key])}")
    for name, value in expected[key].items():
        if not is_int(actual_map[name]):
            fail(f"{key}[{name}] must be a JSON integer")
        if actual_map[name] != value:
            fail(f"{key}[{name}] is {actual_map[name]}, expected {value}")
if actual["top_region"] != expected["top_region"]:
    fail(f"top_region is {actual['top_region']!r}, expected {expected['top_region']!r}")
print("OK")
