"""Create sales.csv with 300 orders; product names with a comma are quoted."""
import random
from pathlib import Path

REGIONS = ["North", "South", "East", "West", "Central", "Coastal"]
PRODUCTS = ["Notebook", "Pen, blue", "Stapler", "Paper, 5 reams", "Desk lamp", "Cable, USB-C", "Folder"]

random.seed(202)
rows = ["order_id,region,product,amount"]
for i in range(1, 301):
    product = random.choice(PRODUCTS)
    cell = '"' + product + '"' if "," in product else product
    rows.append(f"ORD-{i:04d},{random.choice(REGIONS)},{cell},{random.randint(-2500, 40000) / 100:.2f}")
Path("sales.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
