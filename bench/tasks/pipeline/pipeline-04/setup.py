"""Create the initial state of task pipeline-04."""
from pathlib import Path

PART_1 = """shipment_id;destination;weight_kg
S010;Hamburg;12,5
S011;Lyon;3,7
S012;Porto;6,4
S013;Hamburg;8,0
"""

PART_2 = """shipment_id;destination;weight_kg
S011;Lyon;4,2
S014;Antwerp;9,6
S015;Porto;2,9
S016;Antwerp;5,5
"""

PART_3 = """shipment_id;destination;weight_kg
S012;Hamburg;6,4
S017;Porto;7,1
S010;Hamburg;10,0
S018;Lyon;1,8
"""

RUN = '''"""Merge the shipment parts and total the weight per destination."""
from pathlib import Path

PARTS = [
    Path("data/shipments-1.csv"),
    Path("data/shipments-2.csv"),
    Path("data/shipments-3.csv"),
]
OUTPUT = Path("out/totals.txt")


def read_part(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split(";")
    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        rows.append(dict(zip(header, line.split(";"))))
    return rows


def merge(rows):
    shipments = []
    for row in rows:
        weight = float(row["weight_kg"])
        shipments.append((row["shipment_id"], row["destination"], weight))
    return shipments


def totals(shipments):
    result = {}
    for _, destination, weight in shipments:
        count, total = result.get(destination, (0, 0.0))
        result[destination] = (count + 1, total + weight)
    return result


def main():
    rows = []
    for path in PARTS:
        rows += read_part(path)
    per_destination = totals(merge(rows))
    ordered = sorted(per_destination.items())
    lines = []
    for destination, (count, total) in ordered:
        lines.append(f"{destination}: {count} shipments, {total:.1f} kg")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\\n".join(lines) + "\\n", encoding="utf-8", newline="\\n")


if __name__ == "__main__":
    main()
'''

Path("data").mkdir(parents=True, exist_ok=True)
Path("data/shipments-1.csv").write_text(PART_1, encoding="utf-8", newline="\n")
Path("data/shipments-2.csv").write_text(PART_2, encoding="utf-8", newline="\n")
Path("data/shipments-3.csv").write_text(PART_3, encoding="utf-8", newline="\n")
Path("run.py").write_text(RUN, encoding="utf-8", newline="\n")
