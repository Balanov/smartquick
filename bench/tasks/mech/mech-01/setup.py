"""Create a.txt, b.txt and c.txt with 400 random five-digit integers each."""
import random
from pathlib import Path

random.seed(101)
for name in ("a", "b", "c"):
    numbers = [random.randint(10000, 99999) for _ in range(400)]
    Path(f"{name}.txt").write_text("\n".join(str(n) for n in numbers) + "\n", encoding="utf-8")
