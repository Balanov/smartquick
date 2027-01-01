"""Create the initial state of task pipeline-01."""
from pathlib import Path

SALES = """month,region,units,unit_price
2027-01,North,4,12.50
2027-01,South,3,8.00
2027-01,East,6,5.25
2027-01,West,2,10.00

2027-02,North,5,12.50
2027-02,South,7,8.00
2027-02,East,1,5.25
2027-02,West,3,7.50

2027-03,North,2,4.75
2027-03,South,6,12.50
2027-03,East,4,10.00
2027-03,West,5,8.00
"""

RUN = '''"""Build the regional sales summary from sales.csv."""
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
                break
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

Path("sales.csv").write_text(SALES, encoding="utf-8", newline="\n")
Path("run.py").write_text(RUN, encoding="utf-8", newline="\n")
