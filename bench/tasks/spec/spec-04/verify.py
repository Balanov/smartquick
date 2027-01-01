"""Exit 0 if spec-04 is solved: money.py exists, the given files are unchanged and the checks pass."""
import hashlib
import subprocess
import sys
from pathlib import Path

GIVEN = {
    "SPEC.md": "d1663b1f539735414bfd7ca3ff45189d651c91e5a40f98c19ee4e3629b891153",
    "test_money.py": "f74360a2c27b52948d1d4bec9a08ac87d31469dc8f5e1dc4a90ca0ddbe2d4c24",
}

for name, expected in GIVEN.items():
    path = Path(name)
    if not path.is_file():
        print(f"{name} is missing")
        raise SystemExit(1)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        print(f"{name} was changed")
        raise SystemExit(1)

if not Path("money.py").is_file():
    print("money.py is missing")
    raise SystemExit(1)

result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_money"], capture_output=True, text=True, timeout=60)
print(result.stdout[-2000:], result.stderr[-2000:])
raise SystemExit(result.returncode)
