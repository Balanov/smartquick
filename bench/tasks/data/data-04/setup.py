"""Create the initial state of task data-04."""
import csv
import json
import random
from pathlib import Path

random.seed(20260104)
CATEGORIES = ["garden", "kitchen", "lighting", "outdoor", "tools"]
DESTINATIONS = ["east-hub", "north-hub", "south-hub", "west-hub"]

products = []
for i in range(1, 61):
    products.append({
        "sku": f"SKU-{i:03d}",
        "name": f"Item {i:03d}",
        "category": CATEGORIES[(i - 1) % len(CATEGORIES)],
        "unit_price_cents": random.randint(3, 400) * 25,
    })

shipments = []
for i in range(1, 701):
    shipments.append({
        "shipment_id": f"SHP-{i:04d}",
        "sku": random.choice(products)["sku"],
        "quantity": random.randint(1, 12),
        "destination": random.choice(DESTINATIONS),
    })

# Whitespace and case noise on valid entries.
for index in random.sample(range(len(shipments)), 20):
    shipments[index]["sku"] = " " + shipments[index]["sku"] + " "
for index in random.sample(range(len(shipments)), 16):
    destination = shipments[index]["destination"]
    if random.random() < 0.5:
        shipments[index]["destination"] = " " + destination.upper() + " "
    else:
        shipments[index]["destination"] = destination.title()

# Unknown SKUs.
for i in range(15):
    shipments.append({
        "shipment_id": f"SHP-X{i:03d}",
        "sku": random.choice(["SKU-900", "SKU-999", ""]),
        "quantity": random.randint(1, 8),
        "destination": random.choice(DESTINATIONS),
    })

# Invalid quantities.
for i in range(14):
    shipments.append({
        "shipment_id": f"SHP-Q{i:03d}",
        "sku": random.choice(products)["sku"],
        "quantity": random.choice([0, -3, None, "4", 2.5]),
        "destination": random.choice(DESTINATIONS),
    })

# Duplicate shipment ids: earlier entries copied later in the list.
for index in random.sample(range(1, 650), 26):
    copy_of = dict(shipments[index])
    if random.random() < 0.4:
        copy_of["quantity"] = copy_of["quantity"] + 5
        copy_of["destination"] = random.choice(DESTINATIONS)
    shipments.append(copy_of)

random.shuffle(shipments)

with Path("products.csv").open("w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(
        handle,
        fieldnames=["sku", "name", "category", "unit_price_cents"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(products)

with Path("shipments.json").open("w", encoding="utf-8", newline="\n") as handle:
    json.dump(shipments, handle, indent=1)
    handle.write("\n")
