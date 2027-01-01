"""Reference solution for pipeline-03: real CSV, signed amounts, %.2f."""
from pathlib import Path

FIXED_RUN = '''"""Build the expense report from expenses.csv."""
import csv
from pathlib import Path

INPUT = Path("expenses.csv")
REPORT = Path("out/report.csv")
TOP = Path("out/top_category.txt")


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def aggregate(rows):
    totals = {}
    for row in rows:
        category = row["category"]
        amount = float(row["amount"])
        entries, net = totals.get(category, (0, 0.0))
        totals[category] = (entries + 1, net + amount)
    return totals


def main():
    totals = aggregate(read_rows(INPUT))
    ordered = sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    lines = ["category,entries,net"]
    for category, (entries, net) in ordered:
        lines.append(f"{category},{entries},{net:.2f}")
    total_entries = sum(entries for entries, _ in totals.values())
    total_net = sum(net for _, net in totals.values())
    lines.append(f"TOTAL,{total_entries},{total_net:.2f}")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\\n".join(lines) + "\\n", encoding="utf-8", newline="\\n")
    TOP.write_text(ordered[0][0] + "\\n", encoding="utf-8", newline="\\n")


if __name__ == "__main__":
    main()
'''

Path("run.py").write_text(FIXED_RUN, encoding="utf-8", newline="\n")
