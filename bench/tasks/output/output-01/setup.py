"""Create the initial state of task output-01: a product inventory."""
import csv
import random

random.seed(1101)

ADJECTIVES = ["Steel", "Copper", "Oak", "Linen", "Glass", "Slate", "Brass", "Wool", "Cedar", "Iron", "Clay", "Birch"]
NOUNS = ["Kettle", "Lamp", "Bracket", "Blanket", "Tray", "Stool", "Hinge", "Mug", "Planter", "Rope", "Clamp", "Cushion"]
CATEGORIES = ["Hardware", "Kitchen", "Outdoor", "Office", "Lighting", "Garden"]

rows = []
for number in range(1, 151):
    rows.append({
        "sku": "SKU-%04d" % number,
        "name": "%s %s" % (random.choice(ADJECTIVES), random.choice(NOUNS)),
        "category": random.choice(CATEGORIES),
        "quantity": random.randint(1, 40),
        "unit_price": "%.2f" % (random.randint(50, 19950) / 100),
    })

with open("inventory.csv", "w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=["sku", "name", "category", "quantity", "unit_price"], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
