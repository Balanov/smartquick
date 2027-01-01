"""Create the initial state of task data-01."""
import csv
import random
from pathlib import Path

random.seed(20260101)
REGIONS = ["north", "south", "east", "west", "central"]
CHANNELS = ["web", "store", "partner"]

rows = []
for i in range(1, 1201):
    rows.append({
        "date": f"2026-{i % 12 + 1:02d}-{i % 28 + 1:02d}",
        "region": random.choice(REGIONS),
        "channel": random.choice(CHANNELS),
        "units": random.randint(1, 9),
        "unit_price_cents": random.randint(5, 150) * 100,
    })

with Path("sales.csv").open("w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(
        handle,
        fieldnames=["date", "region", "channel", "units", "unit_price_cents"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
