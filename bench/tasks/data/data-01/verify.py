"""Exit 0 if data-01 is solved: revenue_by_region.json holds the exact totals."""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

SALES_SHA256 = "a1863f556ba54a442f5c8da51e95a4416286c73b171f6c96f086113d83520786"


def fail(message):
    print(message)
    raise SystemExit(1)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


source = Path("sales.csv")
if not source.is_file():
    fail("sales.csv is missing")
if hashlib.sha256(source.read_bytes()).hexdigest() != SALES_SHA256:
    fail("sales.csv was modified")

totals = defaultdict(int)
with source.open(encoding="utf-8", newline="") as handle:
    for row in csv.DictReader(handle):
        totals[row["region"].strip()] += int(row["units"]) * int(row["unit_price_cents"])
expected = dict(totals)

output = Path("revenue_by_region.json")
if not output.is_file():
    fail("revenue_by_region.json is missing")
try:
    actual = json.loads(output.read_text(encoding="utf-8-sig"))
except ValueError as exc:
    fail(f"revenue_by_region.json is not valid JSON: {exc}")
if not isinstance(actual, dict):
    fail("revenue_by_region.json must hold one JSON object")
if set(actual) != set(expected):
    fail(f"regions are {sorted(actual)}, expected {sorted(expected)}")
for region, value in expected.items():
    if not is_int(actual[region]):
        fail(f"value for {region} must be a JSON integer")
    if actual[region] != value:
        fail(f"total for {region} is {actual[region]}, expected {value}")
print("OK")
