"""Exit 0 if pipeline-03 is solved: run.py writes the expected report."""
import hashlib
import subprocess
import sys
from pathlib import Path

EXPECTED_REPORT = (
    "category,entries,net\n"
    "Software,2,135.00\n"
    "Meals,3,53.80\n"
    "Office,2,27.60\n"
    "Travel,3,-106.75\n"
    "TOTAL,10,109.65\n"
)
EXPECTED_TOP = "Software\n"
EXPENSES_SHA256 = "d66c04e469f79c245774c9c4405fd40a9fccb29c1e7a84a3b097050456729564"


def main():
    problems = []
    if not Path("run.py").is_file():
        problems.append("run.py is missing")
    if not Path("expenses.csv").is_file():
        problems.append("expenses.csv is missing")
    elif hashlib.sha256(Path("expenses.csv").read_bytes()).hexdigest() != EXPENSES_SHA256:
        problems.append("expenses.csv was modified")
    if problems:
        print("\n".join(problems))
        return 1
    done = subprocess.run([sys.executable, "run.py"], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        print("run.py failed:", (done.stdout + done.stderr)[-1500:])
        return 1
    report = Path("out/report.csv")
    if not report.is_file():
        problems.append("out/report.csv is missing")
    elif report.read_text(encoding="utf-8") != EXPECTED_REPORT:
        problems.append("out/report.csv is wrong:\n" + report.read_text(encoding="utf-8")[-800:])
    top = Path("out/top_category.txt")
    if not top.is_file():
        problems.append("out/top_category.txt is missing")
    elif top.read_text(encoding="utf-8") != EXPECTED_TOP:
        problems.append("out/top_category.txt is wrong:\n" + top.read_text(encoding="utf-8")[-200:])
    if problems:
        print("\n".join(problems))
        return 1
    print("pipeline-03 ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
