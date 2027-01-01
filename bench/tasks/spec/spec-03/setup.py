"""Create the initial state of task spec-03."""
from pathlib import Path

SPEC = """# intervals

Helpers for sets of integer intervals. An interval is a pair `(start, end)` of
integers that stands for the half-open range [start, end): start is inside the
range, end is not. A pair with end < start is not a valid interval. Functions
return new lists and never modify their arguments.

- normalize(intervals): validate every pair, then return a new list of tuples
  sorted by start, where zero-length intervals (start == end) are dropped and
  intervals that overlap or touch are merged into one; for example (1, 2) and
  (2, 3) merge into (1, 3).
- total_length(intervals): the number of integer points covered, counting a
  point that lies in several intervals only once.
- contains(intervals, point): True when point lies in at least one interval,
  so an interval's start is inside and its end is outside.
- subtract(a, b): the part of a that is not covered by b, as a normalized
  list; one interval of a can be cut into two pieces.
- format_intervals(intervals): the normalized intervals written as
  "[start, end)", in that order, joined by ", "; when there are no intervals
  the result is "(empty)".

normalize, total_length, contains, subtract and format_intervals all raise
ValueError when an item of an intervals argument is not a pair of two integers
or when end < start.
"""

TESTS = '''import unittest

import intervals


class IntervalsTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(intervals.normalize([(5, 8), (1, 3), (2, 5)]), [(1, 8)])
        self.assertEqual(intervals.normalize([(4, 4), (1, 2), (2, 2)]), [(1, 2)])
        self.assertEqual(intervals.normalize([]), [])

    def test_normalize_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            intervals.normalize([(5, 4)])
        with self.assertRaises(ValueError):
            intervals.normalize([(1,)])

    def test_arguments_are_not_modified(self):
        data = [(5, 8), (1, 3), (2, 5)]
        intervals.normalize(data)
        self.assertEqual(data, [(5, 8), (1, 3), (2, 5)])

    def test_total_length(self):
        self.assertEqual(intervals.total_length([(1, 4), (3, 6)]), 5)
        self.assertEqual(intervals.total_length([(1, 2), (5, 5), (4, 6)]), 3)
        self.assertEqual(intervals.total_length([]), 0)

    def test_contains(self):
        self.assertTrue(intervals.contains([(1, 4)], 1))
        self.assertFalse(intervals.contains([(1, 4)], 4))
        self.assertFalse(intervals.contains([(1, 4)], 0))

    def test_subtract(self):
        self.assertEqual(intervals.subtract([(0, 10)], [(3, 5)]), [(0, 3), (5, 10)])
        self.assertEqual(intervals.subtract([(0, 5), (10, 15)], [(4, 11)]), [(0, 4), (11, 15)])
        self.assertEqual(intervals.subtract([(1, 3)], [(0, 5)]), [])
        self.assertEqual(intervals.subtract([(1, 3)], []), [(1, 3)])

    def test_format_intervals(self):
        self.assertEqual(intervals.format_intervals([(7, 9), (1, 5)]), "[1, 5), [7, 9)")
        self.assertEqual(intervals.format_intervals([(3, 3)]), "(empty)")
        self.assertEqual(intervals.format_intervals([(1, 2), (2, 5)]), "[1, 5)")


if __name__ == "__main__":
    unittest.main()
'''

if __name__ == "__main__":
    Path("SPEC.md").write_text(SPEC, encoding="utf-8", newline="\n")
    Path("test_intervals.py").write_text(TESTS, encoding="utf-8", newline="\n")
