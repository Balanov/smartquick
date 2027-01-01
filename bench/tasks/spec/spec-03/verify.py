"""Exit 0 if spec-03 is solved: intervals.py exists, the given files are unchanged and the checks pass."""
import hashlib
import subprocess
import sys
from pathlib import Path

GIVEN = {
    "SPEC.md": "4db7a113d9282e93db58a84dda5c396d74dc9ad9fe6a87c8c2287339b37ba039",
    "test_intervals.py": "d1737e6c5ff2dcc6a7be010485b16c513da9f7dd8dfa4b98e78928bdd6ab7eac",
}

for name, expected in GIVEN.items():
    path = Path(name)
    if not path.is_file():
        print(f"{name} is missing")
        raise SystemExit(1)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        print(f"{name} was changed")
        raise SystemExit(1)

if not Path("intervals.py").is_file():
    print("intervals.py is missing")
    raise SystemExit(1)

result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_intervals"], capture_output=True, text=True, timeout=60)
print(result.stdout[-2000:], result.stderr[-2000:])
raise SystemExit(result.returncode)
