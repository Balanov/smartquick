"""Create the initial state of task output-03: regional sales for the first half of 2026."""
import csv
import random

random.seed(3303)

REGIONS = [
    ("North", "Dana Whitfield"),
    ("South", "Marco Ellis"),
    ("East", "Priya Nair"),
    ("West", "Tomas Berg"),
    ("Central", "Lena Hart"),
    ("Coastal", "Ruben Ortiz"),
    ("Highland", "Sigrid Olsen"),
    ("Valley", "Amara Okafor"),
    ("Lakeside", "Jonas Weber"),
    ("Harbor", "Clara Duarte"),
    ("Prairie", "Ethan Cole"),
    ("Summit", "Nadia Petrova"),
]

PRODUCTS = [
    ("Copper Kettle", 2450),
    ("Oak Stool", 3990),
    ("Linen Blanket", 5900),
    ("Glass Carafe", 1850),
    ("Slate Tray", 2200),
    ("Brass Lamp", 7400),
    ("Wool Throw", 4650),
    ("Cedar Planter", 3100),
    ("Iron Clamp", 1290),
    ("Birch Shelf", 6890),
    ("Clay Mug", 950),
    ("Steel Thermos", 2750),
    ("Moss Cushion", 3400),
    ("Hemp Rope", 1580),
]

orders = []
number = 0
for region, _manager in REGIONS:
    for product, price_cents in random.sample(PRODUCTS, 10):
        for _ in range(random.randint(2, 4)):
            number += 1
            orders.append({
                "order_id": "ORD-%04d" % number,
                "date": "2026-%02d-%02d" % (random.randint(1, 6), random.randint(1, 28)),
                "region": region,
                "product": product,
                "units": random.randint(1, 15),
                "unit_price": "%.2f" % (price_cents / 100),
            })

with open("regions.csv", "w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["region", "manager"])
    for pair in REGIONS:
        writer.writerow(list(pair))

with open("sales.csv", "w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=["order_id", "date", "region", "product", "units", "unit_price"], lineterminator="\n")
    writer.writeheader()
    writer.writerows(orders)
