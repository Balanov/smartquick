"""Create the initial state of task data-02."""
import json
import random
from pathlib import Path

random.seed(20260102)
SERVICES = ["auth", "billing", "gateway", "search", "storage"]
STATUSES = [200, 200, 200, 201, 204, 301, 400, 404, 500, 503]

events = []
for i in range(1, 901):
    events.append({
        "id": f"evt-{i:04d}",
        "service": random.choice(SERVICES),
        "status": random.choice(STATUSES),
        "duration_ms": random.randint(5, 900),
    })

with Path("events.json").open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(events, handle, indent=1)
    handle.write("\n")
