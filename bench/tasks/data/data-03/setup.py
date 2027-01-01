"""Create the initial state of task data-03."""
import csv
import random
from pathlib import Path

random.seed(20260103)
REGIONS = ["north", "south", "east", "west", "central"]
TIERS = ["basic", "plus", "pro"]
STATUSES = ["delivered", "shipped", "processing", "cancelled"]
FIRST = ["Ada", "Bo", "Cy", "Dee", "Eli", "Fay", "Gus", "Hal", "Ivy", "Jo"]
LAST = ["Ames", "Boyd", "Cole", "Dunn", "Ellis", "Ford", "Gray", "Hill"]

customers = []
for i in range(1, 141):
    customers.append({
        "customer_id": f"C{i:03d}",
        "name": f"{FIRST[i % len(FIRST)]} {LAST[i % len(LAST)]}",
        "region": REGIONS[(i - 1) % len(REGIONS)],
        "tier": TIERS[(i - 1) % len(TIERS)],
    })

orders = []
for i in range(1, 861):
    customer = random.choice(customers)
    orders.append({
        "order_id": f"ORD-{i:04d}",
        "customer_id": customer["customer_id"],
        "product": f"P-{random.randint(1, 40):02d}",
        "units": str(random.randint(1, 6)),
        "unit_price_cents": str(random.randint(2, 120) * 50),
        "status": random.choice(STATUSES),
    })

# Whitespace noise on otherwise valid rows.
for index in random.sample(range(len(orders)), 18):
    orders[index]["customer_id"] = " " + orders[index]["customer_id"] + " "
for index in random.sample(range(len(orders)), 6):
    orders[index]["order_id"] = orders[index]["order_id"] + " "
for index in random.sample(range(len(orders)), 6):
    orders[index]["units"] = " " + orders[index]["units"] + " "
for index in random.sample(range(len(orders)), 4):
    orders[index]["unit_price_cents"] = "  " + orders[index]["unit_price_cents"]

# Unknown customers.
for i in range(21):
    orders.append({
        "order_id": f"ORD-X{i:03d}",
        "customer_id": random.choice(["C900", "C901", "C999"]),
        "product": f"P-{random.randint(1, 40):02d}",
        "units": str(random.randint(1, 5)),
        "unit_price_cents": str(random.randint(2, 120) * 50),
        "status": random.choice(["delivered", "shipped"]),
    })

# Invalid units.
for i in range(12):
    orders.append({
        "order_id": f"ORD-U{i:03d}",
        "customer_id": random.choice(customers)["customer_id"],
        "product": f"P-{random.randint(1, 40):02d}",
        "units": random.choice(["", "N/A", "0", "-2", "2.5", "three"]),
        "unit_price_cents": str(random.randint(2, 120) * 50),
        "status": "delivered",
    })

# Invalid unit price.
for i in range(10):
    orders.append({
        "order_id": f"ORD-P{i:03d}",
        "customer_id": random.choice(customers)["customer_id"],
        "product": f"P-{random.randint(1, 40):02d}",
        "units": str(random.randint(1, 5)),
        "unit_price_cents": random.choice(["", "free", "-500"]),
        "status": "shipped",
    })

# Duplicate order ids: earlier rows copied later in the file.
sources = random.sample(range(1, 800), 30)
for index in sources:
    copy_of = dict(orders[index])
    if random.random() < 0.4:
        copy_of["units"] = str(int(copy_of["units"]) + 3)
    orders.append(copy_of)

random.shuffle(orders)

with Path("customers.csv").open("w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(
        handle,
        fieldnames=["customer_id", "name", "region", "tier"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(customers)

with Path("orders.csv").open("w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(
        handle,
        fieldnames=["order_id", "customer_id", "product", "units", "unit_price_cents", "status"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(orders)
