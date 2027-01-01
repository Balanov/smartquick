"""Create the initial state of task spec-01."""
from pathlib import Path

SPEC = """# textstats

A small text statistics module. All functions take a string and return a
value; none of them reads files or prints anything.

- count_words(text): number of words, where words are separated by any amount
  of whitespace. An empty or blank string has 0 words.
- count_lines(text): number of lines. A trailing newline does not start a new
  line; an empty string has 0 lines.
- average_word_length(text): mean number of characters in the words, rounded
  to 2 decimals. Blank text has 0.0.
- most_common_words(text, n): the n most frequent words as a list of
  (word, count) tuples, lowercased, ties broken alphabetically. Returns fewer
  pairs when the text has fewer distinct words.
"""

TESTS = '''import unittest

import textstats


class TextStatsTest(unittest.TestCase):
    def test_count_words(self):
        self.assertEqual(textstats.count_words("one two  three\\n"), 3)
        self.assertEqual(textstats.count_words(""), 0)

    def test_count_lines(self):
        self.assertEqual(textstats.count_lines("a\\nb\\n"), 2)
        self.assertEqual(textstats.count_lines(""), 0)

    def test_average_word_length(self):
        self.assertEqual(textstats.average_word_length("aa bbbb"), 3.0)
        self.assertEqual(textstats.average_word_length(""), 0.0)

    def test_most_common_words(self):
        self.assertEqual(textstats.most_common_words("b a b c a b", 2), [("b", 3), ("a", 2)])
        self.assertEqual(textstats.most_common_words("x", 3), [("x", 1)])


if __name__ == "__main__":
    unittest.main()
'''

Path("SPEC.md").write_text(SPEC, encoding="utf-8")
Path("test_textstats.py").write_text(TESTS, encoding="utf-8")
