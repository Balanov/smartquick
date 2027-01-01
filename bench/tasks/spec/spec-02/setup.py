"""Create the initial state of task spec-02."""
from pathlib import Path

SPEC = """# durations

A small module for durations written in a compact form such as "1h 30m" or
"45s". Every duration is an integer number of seconds. Use only the Python
standard library.

- parse_duration(text): turn a duration string into an integer number of
  seconds. The units are `d` (86400 s), `h` (3600 s), `m` (60 s) and `s`
  (1 s). A duration is one or more terms; a term is a number of digits followed
  directly by a unit, for example "45s", "1h30m" or "2d 1h". Whitespace between
  terms is allowed, units may come in any order, and a unit may repeat, in
  which case the terms add up. Raise ValueError for an empty or blank string,
  for a term without a unit, for a unit without a number, for a leading minus
  sign and for any other text that is not a list of such terms.
- format_duration(seconds): render a non-negative integer number of seconds as
  the shortest string of the form above: use the largest units first, leave out
  terms that are zero, and join the terms with a single space. Zero renders as
  "0s", so 3661 renders as "1h 1m 1s" and 90000 as "1d 1h". Raise ValueError
  for a negative number of seconds.
- sum_durations(texts): parse every string in an iterable with parse_duration
  and return the total in seconds; an empty iterable gives 0.
"""

TESTS = '''import unittest

import durations


class DurationsTest(unittest.TestCase):
    def test_parse_duration(self):
        self.assertEqual(durations.parse_duration("45s"), 45)
        self.assertEqual(durations.parse_duration("1h30m"), 5400)
        self.assertEqual(durations.parse_duration(" 2d 1h "), 176400)
        self.assertEqual(durations.parse_duration("1m1m"), 120)
        self.assertEqual(durations.parse_duration("30m 1h"), 5400)

    def test_parse_duration_rejects_bad_text(self):
        for text in ("", "   ", "10", "10x", "h", "-5s", "1.5h", "1h 30 m"):
            with self.assertRaises(ValueError):
                durations.parse_duration(text)

    def test_format_duration(self):
        self.assertEqual(durations.format_duration(0), "0s")
        self.assertEqual(durations.format_duration(59), "59s")
        self.assertEqual(durations.format_duration(3661), "1h 1m 1s")
        self.assertEqual(durations.format_duration(90000), "1d 1h")
        with self.assertRaises(ValueError):
            durations.format_duration(-1)

    def test_sum_durations(self):
        self.assertEqual(durations.sum_durations(["1h", "30m", "30s"]), 5430)
        self.assertEqual(durations.sum_durations([]), 0)


if __name__ == "__main__":
    unittest.main()
'''

if __name__ == "__main__":
    Path("SPEC.md").write_text(SPEC, encoding="utf-8", newline="\n")
    Path("test_durations.py").write_text(TESTS, encoding="utf-8", newline="\n")
