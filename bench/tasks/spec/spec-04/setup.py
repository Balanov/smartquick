"""Create the initial state of task spec-04."""
from pathlib import Path

SPEC = """# money

Helpers for amounts of money held as integer cents. Amounts are never floats.
Functions use only the Python standard library and return new values.

- parse_amount(text): read an amount written as text and return integer cents.
  Whitespace around the text is ignored. What remains is an optional "-" sign,
  an optional "$" sign, an integer part, and an optional fractional part of
  one or two digits after "."; the integer part is either plain digits or
  groups of three digits separated by commas. Examples: "12" gives 1200,
  "1,234.5" gives 123450, "$1,000" gives 100000 and "-$0.05" gives -5.
  Raise ValueError for anything else, including an empty string, "$", ".5",
  "1,23", "12.345", "12." and "$-5".
- format_amount(cents): render integer cents with a leading "$", commas in the
  integer part and exactly two decimals; a negative amount puts the minus sign
  before the dollar sign, so 0 gives "$0.00", 123450 gives "$1,234.50" and -5
  gives "-$0.05".
- average_amount(amounts): the mean of a sequence of integer cents, rounded to
  the nearest whole cent, with an exact half rounded away from zero. An empty
  sequence raises ValueError. Examples: [1, 2] gives 2, [-1, -2] gives -2 and
  [10, 10, 11] gives 10.
- split_bill(total_cents, people): split a non-negative total as evenly as
  possible and return a list of shares. Every share is either the floor of
  total_cents / people or that value plus one cent, and the shares that get the
  extra cent come first. Raise ValueError when people is less than 1 or the
  total is negative. Examples: split_bill(100, 3) gives [34, 33, 33] and
  split_bill(5, 2) gives [3, 2].
"""

TESTS = '''import unittest

import money


class MoneyTest(unittest.TestCase):
    def test_parse_amount(self):
        self.assertEqual(money.parse_amount("12"), 1200)
        self.assertEqual(money.parse_amount(" $1,234.5 "), 123450)
        self.assertEqual(money.parse_amount("-$0.05"), -5)
        self.assertEqual(money.parse_amount("$1,000"), 100000)

    def test_parse_amount_rejects_bad_text(self):
        for text in ("", " ", "$", ".5", "1,23", "12.345", "12.", "$-5"):
            with self.assertRaises(ValueError):
                money.parse_amount(text)

    def test_format_amount(self):
        self.assertEqual(money.format_amount(0), "$0.00")
        self.assertEqual(money.format_amount(123450), "$1,234.50")
        self.assertEqual(money.format_amount(-5), "-$0.05")

    def test_average_amount(self):
        self.assertEqual(money.average_amount([1, 2]), 2)
        self.assertEqual(money.average_amount([-1, -2]), -2)
        self.assertEqual(money.average_amount([10, 10, 11]), 10)
        with self.assertRaises(ValueError):
            money.average_amount([])

    def test_split_bill(self):
        self.assertEqual(money.split_bill(100, 3), [34, 33, 33])
        self.assertEqual(money.split_bill(5, 2), [3, 2])
        self.assertEqual(money.split_bill(90, 3), [30, 30, 30])
        with self.assertRaises(ValueError):
            money.split_bill(10, 0)
        with self.assertRaises(ValueError):
            money.split_bill(-1, 2)


if __name__ == "__main__":
    unittest.main()
'''

if __name__ == "__main__":
    Path("SPEC.md").write_text(SPEC, encoding="utf-8", newline="\n")
    Path("test_money.py").write_text(TESTS, encoding="utf-8", newline="\n")
