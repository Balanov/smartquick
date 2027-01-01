"""Reference solution for spec-01: write textstats.py."""
from pathlib import Path

Path("textstats.py").write_text('''from collections import Counter


def count_words(text):
    return len(text.split())


def count_lines(text):
    if not text:
        return 0
    return len(text.rstrip("\\n").split("\\n"))


def average_word_length(text):
    words = text.split()
    if not words:
        return 0.0
    return round(sum(len(word) for word in words) / len(words), 2)


def most_common_words(text, n):
    counts = Counter(word.lower() for word in text.split())
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:n]
''', encoding="utf-8")
