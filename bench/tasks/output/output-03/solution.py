"""Reference solution for output-03: build regional-report.md from the sales data."""
import csv
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
MONTHS = ["01", "02", "03", "04", "05", "06"]


def money(value):
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


with open("regions.csv", encoding="utf-8", newline="") as handle:
    managers = {row["region"]: row["manager"] for row in csv.DictReader(handle)}
with open("sales.csv", encoding="utf-8", newline="") as handle:
    orders = list(csv.DictReader(handle))

region_stats = {name: {"orders": 0, "units": 0, "revenue": Decimal("0")} for name in managers}
product_stats = {name: {} for name in managers}
month_stats = {name: {month: {"orders": 0, "revenue": Decimal("0")} for month in MONTHS} for name in managers}
total = {"orders": 0, "units": 0, "revenue": Decimal("0")}
for row in orders:
    region = row["region"]
    units = int(row["units"])
    revenue = units * Decimal(row["unit_price"])
    month = row["date"][5:7]
    for bucket in (region_stats[region], total):
        bucket["orders"] += 1
        bucket["units"] += units
        bucket["revenue"] += revenue
    entry = product_stats[region].setdefault(row["product"], {"orders": 0, "units": 0, "revenue": Decimal("0")})
    entry["orders"] += 1
    entry["units"] += units
    entry["revenue"] += revenue
    month_stats[region][month]["orders"] += 1
    month_stats[region][month]["revenue"] += revenue

region_names = sorted(managers)
overview_names = sorted(region_names, key=lambda name: (-region_stats[name]["revenue"], name))
headings = ["Overview"] + ["Region: " + name for name in region_names] + ["Summary"]


def anchor(heading):
    if heading.startswith("Region: "):
        return "region-" + heading[len("Region: "):].lower()
    return heading.lower()


lines = ["# Regional Sales Report", "", "## Contents", ""]
for heading in headings:
    lines.append("- [%s](#%s)" % (heading, anchor(heading)))

lines += ["", "## Overview", "", "| Region | Orders | Units | Revenue |", "| --- | ---: | ---: | ---: |"]
for name in overview_names:
    stats = region_stats[name]
    lines.append("| [%s](#region-%s) | %d | %d | %s |" % (name, name.lower(), stats["orders"], stats["units"], money(stats["revenue"])))
lines.append("| All regions | %d | %d | %s |" % (total["orders"], total["units"], money(total["revenue"])))

for name in region_names:
    stats = region_stats[name]
    lines += ["", "## Region: %s" % name, ""]
    lines.append("Manager: %s. Orders: %d. Units: %d. Revenue: %s." % (managers[name], stats["orders"], stats["units"], money(stats["revenue"])))
    lines += ["", "| Product | Orders | Units | Revenue |", "| --- | ---: | ---: | ---: |"]
    for product, entry in sorted(product_stats[name].items(), key=lambda item: (-item[1]["revenue"], item[0])):
        lines.append("| %s | %d | %d | %s |" % (product, entry["orders"], entry["units"], money(entry["revenue"])))
    lines += ["", "| Month | Orders | Revenue |", "| --- | ---: | ---: |"]
    for month in MONTHS:
        entry = month_stats[name][month]
        lines.append("| %s | %d | %s |" % (month, entry["orders"], money(entry["revenue"])))
    lines += ["", "Back to [Contents](#contents)."]

top = overview_names[0]
average = (total["revenue"] / total["orders"]).quantize(CENT, rounding=ROUND_HALF_UP)
lines += ["", "## Summary", ""]
lines.append("- Total revenue: %s" % money(total["revenue"]))
lines.append("- Total orders: %d" % total["orders"])
lines.append("- Total units: %d" % total["units"])
lines.append("- Top region: [%s](#region-%s) with %s." % (top, top.lower(), money(region_stats[top]["revenue"])))
lines.append("- Average order value: %s." % format(average, ".2f"))

with open("regional-report.md", "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(lines) + "\n")
