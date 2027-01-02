"""Reference solution for mech-04."""
import hashlib
from pathlib import Path

data = Path("data")
lines = [f"{path.name} {hashlib.sha256(path.read_bytes()).hexdigest()}" for path in sorted(data.iterdir())]
out = Path("out")
out.mkdir(exist_ok=True)
(out / "sha256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
