"""Exit 0 if out/sums.txt holds the exact sums of a.txt, b.txt and c.txt."""
import random
import sys
from pathlib import Path

random.seed(101)
expected = []
for name in ("a", "b", "c"):
    numbers = [random.randint(10000, 99999) for _ in range(400)]
    text = "\n".join(str(n) for n in numbers) + "\n"
    if Path(f"{name}.txt").read_text(encoding="utf-8") != text:
        sys.exit(f"{name}.txt was changed")
    expected.append(f"{name} {sum(numbers)}")
out = Path("out") / "sums.txt"
if not out.is_file():
    sys.exit("out/sums.txt is missing")
lines = out.read_text(encoding="utf-8").splitlines()
if lines != expected:
    sys.exit(f"out/sums.txt is wrong: {lines!r}")
