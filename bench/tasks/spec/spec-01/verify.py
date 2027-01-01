"""Exit 0 if spec-01 is solved: textstats.py exists and its checks pass."""
import subprocess
import sys
from pathlib import Path

if not Path("textstats.py").is_file():
    print("textstats.py is missing")
    raise SystemExit(1)
result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_textstats"], capture_output=True, text=True, timeout=60)
print(result.stdout[-2000:], result.stderr[-2000:])
raise SystemExit(result.returncode)
