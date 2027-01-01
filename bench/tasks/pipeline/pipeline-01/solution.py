"""Reference solution for pipeline-01: skip blank lines in sales.csv."""
from pathlib import Path

FIXED_RUN = '''"""Build the regional sales summary from sales.csv."""
from pathlib import Path

INPUT = Path("sales.csv")
SUMMARY = Path("out/region_summary.csv")
TOTAL = Path("out/total.txt")


def read_rows(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        for line in handle:
            if not line.strip():
                continue
            rows.append(dict(zip(header, line.strip().split(","))))
    return rows


def build_summary(rows):
    totals = {}
    for row in rows:
        region = row["region"]
        units = int(row["units"])
        revenue = units * float(row["unit_price"])
        old_units, old_revenue = totals.get(region, (0, 0.0))
        totals[region] = (old_units + units, old_revenue + revenue)
    return totals


def main():
    totals = build_summary(read_rows(INPUT))
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    lines = ["region,units,revenue"]
    for region in sorted(totals):
        units, revenue = totals[region]
        lines.append(f"{region},{units},{revenue:.2f}")
    SUMMARY.write_text("\\n".join(lines) + "\\n", encoding="utf-8", newline="\\n")
    grand_total = sum(revenue for _, revenue in totals.values())
    TOTAL.write_text(f"total_revenue={grand_total:.2f}\\n", encoding="utf-8", newline="\\n")


if __name__ == "__main__":
    main()
'''

Path("run.py").write_text(FIXED_RUN, encoding="utf-8", newline="\n")
