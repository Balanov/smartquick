"""Exit 0 if data-02 is solved: error_counts.csv holds the exact error counts."""
import csv
import hashlib
import json
from pathlib import Path

EVENTS_SHA256 = "dd05e18967b44065927a16c64522ea6d2871a7f21e58407e64eeeccd6e7dc138"


def fail(message):
    print(message)
    raise SystemExit(1)


source = Path("events.json")
if not source.is_file():
    fail("events.json is missing")
if hashlib.sha256(source.read_bytes()).hexdigest() != EVENTS_SHA256:
    fail("events.json was modified")
try:
    events = json.loads(source.read_text(encoding="utf-8"))
except ValueError as exc:
    fail(f"events.json is not valid JSON: {exc}")
if not isinstance(events, list):
    fail("events.json must hold a list")

errors = {}
for event in events:
    service = event["service"]
    if service not in errors:
        errors[service] = 0
    if event["status"] >= 400:
        errors[service] += 1

expected_header = ["service", "errors"]
expected_rows = [[service, str(errors[service])] for service in sorted(errors)]

output = Path("error_counts.csv")
if not output.is_file():
    fail("error_counts.csv is missing")
with output.open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.reader(handle))
if not rows:
    fail("error_counts.csv is empty")
if rows[0] != expected_header:
    fail(f"header is {rows[0]!r}, expected {expected_header!r}")
if rows[1:] != expected_rows:
    fail(f"rows are {rows[1:]!r}, expected {expected_rows!r}")
print("OK")
