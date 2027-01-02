"""Reference solution for mech-03."""
import json
from collections import Counter
from pathlib import Path

words = Path("words.txt").read_text(encoding="utf-8").split()
top = sorted(Counter(words).items(), key=lambda item: (-item[1], item[0]))[:10]
out = Path("out")
out.mkdir(exist_ok=True)
(out / "freq.json").write_text(json.dumps(dict(top), indent=2) + "\n", encoding="utf-8")
