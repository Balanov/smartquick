"""Reference solution for pipeline-02: keep only letters in each word."""
from pathlib import Path

FIXED_RUN = '''"""Count the most frequent words in input.txt."""
import re
from collections import Counter
from pathlib import Path

INPUT = Path("input.txt")
OUTPUT = Path("top_words.csv")
LIMIT = 12


def count_words(text):
    return Counter(word.lower() for word in re.findall(r"[A-Za-z]+", text))


def main():
    counts = count_words(INPUT.read_text(encoding="utf-8"))
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:LIMIT]
    lines = ["word,count"]
    for word, count in ordered:
        lines.append(f"{word},{count}")
    OUTPUT.write_text("\\n".join(lines) + "\\n", encoding="utf-8", newline="\\n")


if __name__ == "__main__":
    main()
'''

Path("run.py").write_text(FIXED_RUN, encoding="utf-8", newline="\n")
