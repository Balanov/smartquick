"""Reference solution for refactor-01: split summarize_sales into helpers."""
SALES = r'''"""Sales summaries."""


def parse_records(text):
    """Return (region, product, quantity, unit_price) tuples."""
    records = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) != 4:
            raise ValueError("bad record: " + line)
        records.append((parts[0].strip(), parts[1].strip(), int(parts[2]), float(parts[3])))
    return records


def revenue_by_region(records):
    """Map every region to (number of orders, total revenue)."""
    totals = {}
    for region, product, quantity, unit_price in records:
        revenue = round(quantity * unit_price, 2)
        orders, total = totals.get(region, (0, 0.0))
        totals[region] = (orders + 1, round(total + revenue, 2))
    return totals


def format_summary(totals):
    """Format the totals as one line per region, sorted by region."""
    lines = []
    for region in sorted(totals):
        orders, total = totals[region]
        lines.append("%s: orders=%d total=%.2f" % (region, orders, total))
    return lines


def summarize_sales(text):
    """Summarise sales records, one per line: region,product,quantity,unit_price."""
    return "\n".join(format_summary(revenue_by_region(parse_records(text))))
'''

with open("sales.py", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(SALES)
