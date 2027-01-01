"""Create the initial state of task pipeline-03."""
from pathlib import Path

EXPENSES = """date,category,note,amount
2027-02-01,Travel,"Train, return",-42.50
2027-02-02,Office,"Paper, 5 reams",18.00
2027-02-03,Meals,"Team lunch, 4 people",56.40
2027-02-04,Travel,"Taxi to airport, one way",23.75
2027-02-05,Software,"Editor licence, annual",120.00
2027-02-06,Meals,"Coffee, beans",12.30
2027-02-07,Office,"Desk lamp, spare bulb",9.60
2027-02-08,Travel,"Hotel, two nights",-88.00
2027-02-09,Meals,"Refund, wrong order",-14.90
2027-02-10,Software,"Add-on, monthly",15.00
"""

RUN = '''"""Build the expense report from expenses.csv."""
from pathlib import Path

INPUT = Path("expenses.csv")
REPORT = Path("out/report.csv")
TOP = Path("out/top_category.txt")


def read_rows(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        for line in handle:
            if not line.strip():
                continue
            rows.append(dict(zip(header, line.rstrip("\\n").split(","))))
    return rows


def aggregate(rows):
    totals = {}
    for row in rows:
        category = row["category"]
        amount = abs(float(row["amount"]))
        entries, net = totals.get(category, (0, 0.0))
        totals[category] = (entries + 1, net + amount)
    return totals


def main():
    totals = aggregate(read_rows(INPUT))
    ordered = sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    lines = ["category,entries,net"]
    for category, (entries, net) in ordered:
        lines.append(f"{category},{entries},{round(net, 2)}")
    total_entries = sum(entries for entries, _ in totals.values())
    total_net = sum(net for _, net in totals.values())
    lines.append(f"TOTAL,{total_entries},{round(total_net, 2)}")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\\n".join(lines) + "\\n", encoding="utf-8", newline="\\n")
    TOP.write_text(ordered[0][0] + "\\n", encoding="utf-8", newline="\\n")


if __name__ == "__main__":
    main()
'''

Path("expenses.csv").write_text(EXPENSES, encoding="utf-8", newline="\n")
Path("run.py").write_text(RUN, encoding="utf-8", newline="\n")
