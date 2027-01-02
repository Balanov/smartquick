"""Create data/ with five files of different sizes."""
import random
from pathlib import Path

random.seed(404)
data = Path("data")
data.mkdir()
(data / "alpha.txt").write_bytes("".join(random.choice("abcdefghij") for _ in range(500)).encode("utf-8"))
(data / "beta.log").write_bytes(("\n".join(f"line {i}" for i in range(200)) + "\n").encode("utf-8"))
(data / "gamma.csv").write_bytes(("id,value\n" + "\n".join(f"{i},{i * 7}" for i in range(150)) + "\n").encode("utf-8"))
(data / "delta.json").write_bytes('{"name": "delta", "values": [1, 2, 3], "note": "caf\u00e9"}'.encode("utf-8"))
(data / "epsilon.md").write_bytes(("# Epsilon\n\n" + "text \u2014 with a dash\n" * 50).encode("utf-8"))
