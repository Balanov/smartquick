"""Exit 0 if spec-02 is solved: durations.py exists, the given files are unchanged and the checks pass."""
import hashlib
import subprocess
import sys
from pathlib import Path

GIVEN = {
    "SPEC.md": "d18e77f186971dc8e47e5744ba4f6dfad70a5b372f94b053bcf8dec4be6f45fb",
    "test_durations.py": "c6340f5a5577cb8f7e1a59c20e6d3e04b43df18fdf8c9561f103d87dad08223d",
}

for name, expected in GIVEN.items():
    path = Path(name)
    if not path.is_file():
        print(f"{name} is missing")
        raise SystemExit(1)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        print(f"{name} was changed")
        raise SystemExit(1)

if not Path("durations.py").is_file():
    print("durations.py is missing")
    raise SystemExit(1)

result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_durations"], capture_output=True, text=True, timeout=60)
print(result.stdout[-2000:], result.stderr[-2000:])
raise SystemExit(result.returncode)
