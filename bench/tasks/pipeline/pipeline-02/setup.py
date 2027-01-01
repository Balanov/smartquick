"""Create the initial state of task pipeline-02."""
from pathlib import Path

TEXT = """The morning train from the valley reached the harbour before noon. The
harbour master checked the cargo list twice, then signed the papers and
sent the clerk to the office. Every wagon carried timber, salt, or wool;
the wool came from the northern farms, and the salt came from the coast.

By evening the same train returned empty. The clerk filed the papers at
the station, the harbour master closed the gate, and the valley waited for
the next morning. A short note on the wall said: "Next train, same time."
"""

RUN = '''"""Count the most frequent words in input.txt."""
from collections import Counter
from pathlib import Path

INPUT = Path("input.txt")
OUTPUT = Path("top_words.csv")
LIMIT = 12


def count_words(text):
    counts = Counter()
    for chunk in text.split():
        counts[chunk.lower()] += 1
    return counts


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

Path("input.txt").write_text(TEXT, encoding="utf-8", newline="\n")
Path("run.py").write_text(RUN, encoding="utf-8", newline="\n")
