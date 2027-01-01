"""Reference solution for pipeline-04: decimal comma, de-duplication, ordering."""
from pathlib import Path

FIXED_RUN = '''"""Merge the shipment parts and total the weight per destination."""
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
    shipments = {}
    for row in rows:
        weight = float(row["weight_kg"].replace(",", "."))
        shipments[row["shipment_id"]] = (row["shipment_id"], row["destination"], weight)
    return list(shipments.values())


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
    ordered = sorted(per_destination.items(), key=lambda item: (-item[1][1], item[0]))
    lines = []
    for destination, (count, total) in ordered:
        lines.append(f"{destination}: {count} shipments, {total:.1f} kg")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\\n".join(lines) + "\\n", encoding="utf-8", newline="\\n")


if __name__ == "__main__":
    main()
'''

Path("run.py").write_text(FIXED_RUN, encoding="utf-8", newline="\n")
