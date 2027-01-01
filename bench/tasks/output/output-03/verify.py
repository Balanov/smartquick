"""Exit 0 if output-03 is solved: regional-report.md matches the sales data."""
import csv
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CENT = Decimal("0.01")
LIST_LINK = re.compile(r"^- \[(.+)\]\(#([^)]+)\)$")
ANY_LINK = re.compile(r"\]\(#([^)]+)\)")
SEPARATOR_CELL = re.compile(r"^:?-{3,}:?$")
MONTHS = ["01", "02", "03", "04", "05", "06"]


def fail(message):
    print(message)
    raise SystemExit(1)


def money(value):
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def cells(line):
    parts = line.split("|")
    if parts and parts[0].strip() == "":
        parts = parts[1:]
    if parts and parts[-1].strip() == "":
        parts = parts[:-1]
    return [part.strip() for part in parts]


def is_separator(line):
    return line.startswith("|") and all(SEPARATOR_CELL.match(cell) for cell in cells(line))


def table_blocks(lines):
    blocks = []
    current = None
    for index, line in enumerate(lines):
        if not line.startswith("|"):
            current = None
            continue
        starts_table = current is None or (not is_separator(line) and index + 1 < len(lines) and is_separator(lines[index + 1]))
        if starts_table:
            current = []
            blocks.append(current)
        current.append(cells(line))
    return blocks


def anchor(heading):
    if heading.startswith("Region: "):
        return "region-" + heading[len("Region: "):].lower()
    return heading.lower()


if not Path("regional-report.md").is_file():
    fail("regional-report.md is missing")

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

text = Path("regional-report.md").read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
line_count = len(text.splitlines())
if not 300 <= line_count <= 600:
    fail("regional-report.md has %d lines, expected between 300 and 600" % line_count)
lines = [line.strip() for line in text.split("\n")]

if "# Regional Sales Report" not in lines:
    fail("the report has no '# Regional Sales Report' title")

sections = []
current = None
for line in lines:
    if line.startswith("## "):
        current = {"heading": line[3:].strip(), "lines": []}
        sections.append(current)
    elif current is not None:
        current["lines"].append(line)

expected_headings = ["Contents", "Overview"] + ["Region: " + name for name in region_names] + ["Summary"]
headings = [section["heading"] for section in sections]
if headings != expected_headings:
    fail("section headings are %r, expected %r" % (headings, expected_headings))
anchors = {anchor(heading) for heading in headings}

contents = [section for section in sections if section["heading"] == "Contents"][0]
contents_links = []
for line in contents["lines"]:
    if line.startswith("- "):
        match = LIST_LINK.match(line)
        if not match:
            fail("contents item %r is not '- [heading](#anchor)'" % line)
        contents_links.append((match.group(1), match.group(2)))
expected_links = [(heading, anchor(heading)) for heading in headings[1:]]
if contents_links != expected_links:
    fail("contents items are %r, expected %r" % (contents_links, expected_links))

overview = [section for section in sections if section["heading"] == "Overview"][0]
blocks = table_blocks(overview["lines"])
if len(blocks) != 1:
    fail("the Overview section must contain exactly one table")
block = blocks[0]
if len(block) < 2 or block[0] != ["Region", "Orders", "Units", "Revenue"]:
    fail("the Overview table header is %r, expected ['Region', 'Orders', 'Units', 'Revenue']" % (block[0] if block else None))
if not all(SEPARATOR_CELL.match(cell) for cell in block[1]):
    fail("the second line of the Overview table must be a separator row of dashes")
expected_rows = []
for name in overview_names:
    stats = region_stats[name]
    expected_rows.append(["[%s](#region-%s)" % (name, name.lower()), str(stats["orders"]), str(stats["units"]), money(stats["revenue"])])
expected_rows.append(["All regions", str(total["orders"]), str(total["units"]), money(total["revenue"])])
if block[2:] != expected_rows:
    fail("Overview table rows are %r, expected %r" % (block[2:], expected_rows))

for index, name in enumerate(region_names):
    section = sections[2 + index]
    stats = region_stats[name]
    intro = "Manager: %s. Orders: %d. Units: %d. Revenue: %s." % (managers[name], stats["orders"], stats["units"], money(stats["revenue"]))
    if intro not in section["lines"]:
        fail("the %s section must contain the line %r" % (anchor(section["heading"]), intro))
    blocks = table_blocks(section["lines"])
    if len(blocks) != 2:
        fail("the %s section must contain two tables, found %d" % (anchor(section["heading"]), len(blocks)))
    products, months = blocks
    if len(products) < 2 or products[0] != ["Product", "Orders", "Units", "Revenue"]:
        fail("the product table of %s has header %r" % (anchor(section["heading"]), products[0] if products else None))
    if not all(SEPARATOR_CELL.match(cell) for cell in products[1]):
        fail("the second line of the product table of %s must be a separator row" % anchor(section["heading"]))
    wanted_products = [
        [product, str(entry["orders"]), str(entry["units"]), money(entry["revenue"])]
        for product, entry in sorted(product_stats[name].items(), key=lambda item: (-item[1]["revenue"], item[0]))
    ]
    if products[2:] != wanted_products:
        fail("the product table of %s has rows %r, expected %r" % (anchor(section["heading"]), products[2:], wanted_products))
    if len(months) < 2 or months[0] != ["Month", "Orders", "Revenue"]:
        fail("the month table of %s has header %r" % (anchor(section["heading"]), months[0] if months else None))
    if not all(SEPARATOR_CELL.match(cell) for cell in months[1]):
        fail("the second line of the month table of %s must be a separator row" % anchor(section["heading"]))
    wanted_months = [[month, str(month_stats[name][month]["orders"]), money(month_stats[name][month]["revenue"])] for month in MONTHS]
    if months[2:] != wanted_months:
        fail("the month table of %s has rows %r, expected %r" % (anchor(section["heading"]), months[2:], wanted_months))
    filled = [line for line in section["lines"] if line]
    if not filled or filled[-1] != "Back to [Contents](#contents).":
        fail("the %s section must end with 'Back to [Contents](#contents).'" % anchor(section["heading"]))

summary = [section for section in sections if section["heading"] == "Summary"][0]
top = overview_names[0]
average = (total["revenue"] / total["orders"]).quantize(CENT, rounding=ROUND_HALF_UP)
expected_bullets = [
    "- Total revenue: %s" % money(total["revenue"]),
    "- Total orders: %d" % total["orders"],
    "- Total units: %d" % total["units"],
    "- Top region: [%s](#region-%s) with %s." % (top, top.lower(), money(region_stats[top]["revenue"])),
    "- Average order value: %s." % format(average, ".2f"),
]
bullets = [line for line in summary["lines"] if line.startswith("- ")]
if bullets != expected_bullets:
    fail("Summary bullets are %r, expected %r" % (bullets, expected_bullets))

for target in ANY_LINK.findall(text):
    if target not in anchors:
        fail("link #%s does not resolve to a heading anchor" % target)

print("regional-report.md matches the sales data")
