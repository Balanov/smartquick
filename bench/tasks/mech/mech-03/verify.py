"""Exit 0 if out/freq.json holds the ten most frequent words of words.txt in order."""
import json
import random
import sys
from collections import Counter
from pathlib import Path

random.seed(303)
vocabulary = [f"word{i:02d}" for i in range(40)]
weights = [1 / (i + 1) for i in range(40)]
words = random.choices(vocabulary, weights=weights, k=2000)
if Path("words.txt").read_text(encoding="utf-8") != "\n".join(words) + "\n":
    sys.exit("words.txt was changed")
top = sorted(Counter(words).items(), key=lambda item: (-item[1], item[0]))[:10]
out = Path("out") / "freq.json"
if not out.is_file():
    sys.exit("out/freq.json is missing")
try:
    data = json.loads(out.read_text(encoding="utf-8"))
except ValueError as exc:
    sys.exit(f"out/freq.json is not valid JSON: {exc}")
if not isinstance(data, dict) or list(data.items()) != top:
    sys.exit(f"out/freq.json is wrong: {data!r}")
