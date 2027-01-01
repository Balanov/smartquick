"""Exit 0 if pipeline-01 is solved: run.py writes the expected summary."""
import hashlib
import subprocess
import sys
from pathlib import Path

EXPECTED_SUMMARY = (
    "region,units,revenue\n"
    "East,11,76.75\n"
    "North,11,122.00\n"
    "South,16,155.00\n"
    "West,10,82.50\n"
)
EXPECTED_TOTAL = "total_revenue=436.25\n"
SALES_SHA256 = "cab95ea797fd2dbb9daa8dc35cb0299c2776c462a95ea145833ab70d57f2387d"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    problems = []
    if not Path("run.py").is_file():
        problems.append("run.py is missing")
    if not Path("sales.csv").is_file():
        problems.append("sales.csv is missing")
    elif sha256(Path("sales.csv")) != SALES_SHA256:
        problems.append("sales.csv was modified")
    if problems:
        print("\n".join(problems))
        return 1
    done = subprocess.run([sys.executable, "run.py"], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        print("run.py failed:", (done.stdout + done.stderr)[-1500:])
        return 1
    summary = Path("out/region_summary.csv")
    if not summary.is_file():
        problems.append("out/region_summary.csv is missing")
    elif summary.read_text(encoding="utf-8") != EXPECTED_SUMMARY:
        problems.append("out/region_summary.csv is wrong:\n" + summary.read_text(encoding="utf-8")[-800:])
    total = Path("out/total.txt")
    if not total.is_file():
        problems.append("out/total.txt is missing")
    elif total.read_text(encoding="utf-8") != EXPECTED_TOTAL:
        problems.append("out/total.txt is wrong:\n" + total.read_text(encoding="utf-8")[-800:])
    if problems:
        print("\n".join(problems))
        return 1
    print("pipeline-01 ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
