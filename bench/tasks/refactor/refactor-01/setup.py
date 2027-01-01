"""Create the initial state of task refactor-01."""
from pathlib import Path

SALES = r'''"""Sales summaries."""


def summarize_sales(text):
    """Summarise sales records, one per line: region,product,quantity,unit_price."""
    records = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) != 4:
            raise ValueError("bad record: " + line)
        records.append((parts[0].strip(), parts[1].strip(), int(parts[2]), float(parts[3])))
    totals = {}
    for region, product, quantity, unit_price in records:
        revenue = round(quantity * unit_price, 2)
        orders, total = totals.get(region, (0, 0.0))
        totals[region] = (orders + 1, round(total + revenue, 2))
    lines = []
    for region in sorted(totals):
        orders, total = totals[region]
        lines.append("%s: orders=%d total=%.2f" % (region, orders, total))
    return "\n".join(lines)
'''

TESTS = r'''import unittest

import sales


class SalesSummaryTest(unittest.TestCase):
    def test_two_regions(self):
        text = "east,book,3,12.5\nwest,pen,2,4.25\neast,pen,1,10.0\n"
        self.assertEqual(
            sales.summarize_sales(text),
            "east: orders=2 total=47.50\nwest: orders=1 total=8.50",
        )

    def test_ignores_blank_and_comment_lines(self):
        text = "\n# weekly export\neast,book,1,2.5\n\n"
        self.assertEqual(sales.summarize_sales(text), "east: orders=1 total=2.50")

    def test_empty_and_comment_only_text(self):
        self.assertEqual(sales.summarize_sales(""), "")
        self.assertEqual(sales.summarize_sales("# nothing here\n"), "")

    def test_zero_quantity_still_counts_as_an_order(self):
        self.assertEqual(sales.summarize_sales("north,toy,0,5.0\n"), "north: orders=1 total=0.00")

    def test_regions_are_sorted(self):
        text = "south,a,1,1.0\nnorth,b,1,2.0\nalpha,c,1,3.0\n"
        self.assertEqual(
            sales.summarize_sales(text),
            "alpha: orders=1 total=3.00\nnorth: orders=1 total=2.00\nsouth: orders=1 total=1.00",
        )

    def test_malformed_record_raises(self):
        with self.assertRaises(ValueError):
            sales.summarize_sales("east,book,three,1.0")
        with self.assertRaises(ValueError):
            sales.summarize_sales("east,book,1")


if __name__ == "__main__":
    unittest.main()
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("sales.py", SALES)
write("test_sales.py", TESTS)
