"""Reference solution for mech-01."""
from pathlib import Path

lines = []
for name in ("a", "b", "c"):
    numbers = [int(line) for line in Path(f"{name}.txt").read_text(encoding="utf-8").split()]
    lines.append(f"{name} {sum(numbers)}")
out = Path("out")
out.mkdir(exist_ok=True)
(out / "sums.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
