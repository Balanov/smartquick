"""Exit 0 if pipeline-02 is solved: run.py writes the expected word table."""
import hashlib
import subprocess
import sys
from pathlib import Path

EXPECTED = (
    "word,count\n"
    "the,21\n"
    "and,3\n"
    "from,3\n"
    "harbour,3\n"
    "train,3\n"
    "came,2\n"
    "clerk,2\n"
    "master,2\n"
    "morning,2\n"
    "next,2\n"
    "papers,2\n"
    "salt,2\n"
)
INPUT_SHA256 = "a233dc80aec985e31ff5e7bb9d65ea9bd2b5cff6cb417bdfec10de308a2cbb24"


def main():
    problems = []
    if not Path("run.py").is_file():
        problems.append("run.py is missing")
    if not Path("input.txt").is_file():
        problems.append("input.txt is missing")
    elif hashlib.sha256(Path("input.txt").read_bytes()).hexdigest() != INPUT_SHA256:
        problems.append("input.txt was modified")
    if problems:
        print("\n".join(problems))
        return 1
    done = subprocess.run([sys.executable, "run.py"], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        print("run.py failed:", (done.stdout + done.stderr)[-1500:])
        return 1
    output = Path("top_words.csv")
    if not output.is_file():
        problems.append("top_words.csv is missing")
    elif output.read_text(encoding="utf-8") != EXPECTED:
        problems.append("top_words.csv is wrong:\n" + output.read_text(encoding="utf-8")[-800:])
    if problems:
        print("\n".join(problems))
        return 1
    print("pipeline-02 ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
