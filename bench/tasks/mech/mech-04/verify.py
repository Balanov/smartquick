"""Exit 0 if out/sha256.txt holds the SHA-256 of every file in data/, sorted by name."""
import hashlib
import random
import sys
from pathlib import Path

random.seed(404)
data = Path("data")
files = {
    "alpha.txt": "".join(random.choice("abcdefghij") for _ in range(500)).encode("utf-8"),
    "beta.log": ("\n".join(f"line {i}" for i in range(200)) + "\n").encode("utf-8"),
    "gamma.csv": ("id,value\n" + "\n".join(f"{i},{i * 7}" for i in range(150)) + "\n").encode("utf-8"),
    "delta.json": '{"name": "delta", "values": [1, 2, 3], "note": "caf\u00e9"}'.encode("utf-8"),
    "epsilon.md": ("# Epsilon\n\n" + "text \u2014 with a dash\n" * 50).encode("utf-8"),
}
if not data.is_dir() or sorted(p.name for p in data.iterdir()) != sorted(files):
    sys.exit("data/ was changed")
for name, content in files.items():
    if (data / name).read_bytes() != content:
        sys.exit(f"data/{name} was changed")
expected = [f"{name} {hashlib.sha256(files[name]).hexdigest()}" for name in sorted(files)]
out = Path("out") / "sha256.txt"
if not out.is_file():
    sys.exit("out/sha256.txt is missing")
lines = out.read_text(encoding="utf-8").splitlines()
if lines != expected:
    sys.exit(f"out/sha256.txt is wrong: {lines!r}")
