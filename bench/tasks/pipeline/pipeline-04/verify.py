"""Exit 0 if pipeline-04 is solved: run.py writes the expected totals."""
import hashlib
import subprocess
import sys
from pathlib import Path

EXPECTED_TOTALS = (
    "Hamburg: 3 shipments, 24.4 kg\n"
    "Antwerp: 2 shipments, 15.1 kg\n"
    "Porto: 2 shipments, 10.0 kg\n"
    "Lyon: 2 shipments, 6.0 kg\n"
)
PART_SHA256 = {
    "data/shipments-1.csv": "4927c0fdee9a651421edbb28b24a0175b96770eebbb9700ba6c85f725a757b13",
    "data/shipments-2.csv": "fd112f849b359eb2032887611785b79ee3c940b0f172e4c57354830ce2f6a9a0",
    "data/shipments-3.csv": "d8b4e8309f6feb631b5bef1a2238c727934a8a21795a3962d303a9e22c5e0f91",
}


def main():
    problems = []
    if not Path("run.py").is_file():
        problems.append("run.py is missing")
    for name, expected_hash in PART_SHA256.items():
        path = Path(name)
        if not path.is_file():
            problems.append(name + " is missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
            problems.append(name + " was modified")
    if problems:
        print("\n".join(problems))
        return 1
    done = subprocess.run([sys.executable, "run.py"], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        print("run.py failed:", (done.stdout + done.stderr)[-1500:])
        return 1
    totals = Path("out/totals.txt")
    if not totals.is_file():
        problems.append("out/totals.txt is missing")
    elif totals.read_text(encoding="utf-8") != EXPECTED_TOTALS:
        problems.append("out/totals.txt is wrong:\n" + totals.read_text(encoding="utf-8")[-800:])
    if problems:
        print("\n".join(problems))
        return 1
    print("pipeline-04 ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
