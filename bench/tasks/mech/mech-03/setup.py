"""Create words.txt with 2000 words from a small vocabulary with a skewed distribution."""
import random
from pathlib import Path

random.seed(303)
vocabulary = [f"word{i:02d}" for i in range(40)]
weights = [1 / (i + 1) for i in range(40)]
words = random.choices(vocabulary, weights=weights, k=2000)
Path("words.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
