"""Reference solution for data-02: error counts per service."""
import csv
import json
from pathlib import Path

events = json.loads(Path("events.json").read_text(encoding="utf-8"))
counts = {}
for event in events:
    service = event["service"]
    if service not in counts:
        counts[service] = 0
    if event["status"] >= 400:
        counts[service] += 1

with Path("error_counts.csv").open("w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["service", "errors"])
    for service in sorted(counts):
        writer.writerow([service, counts[service]])
