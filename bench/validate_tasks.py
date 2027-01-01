"""Validate pilot tasks.

    python bench/validate_tasks.py [task-dir ...]

Without arguments every task under bench/tasks/ is checked. For each task:
setup.py succeeds, verify.py fails on the initial state, and setup.py followed
by solution.py makes verify.py pass. verify.py must not use the network or
delete anything. Every check runs in a fresh directory; nothing is deleted.
"""
import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TASKS = Path(__file__).resolve().parent / "tasks"
SCRATCH = Path(os.environ.get("SMARTQUICK_VALIDATE_TMP", "F:/.tmp/smartquick/bench/validate"))
FORBIDDEN_IMPORTS = {"urllib", "requests", "socket", "http", "shutil"}
FORBIDDEN_CALLS = {"remove", "unlink", "rmtree", "rmdir"}
REQUIRED = ("task.md", "setup.py", "verify.py", "solution.py", "meta.json")


def run(script: Path, cwd: Path, timeout: int = 60):
    start = time.time()
    try:
        done = subprocess.run([sys.executable, str(script)], cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "timeout", time.time() - start
    return done.returncode, (done.stdout + done.stderr)[-300:], time.time() - start


def static_problems(verify: Path) -> list:
    problems = []
    tree = ast.parse(verify.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_IMPORTS:
                    problems.append(f"verify.py imports {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in FORBIDDEN_IMPORTS:
            problems.append(f"verify.py imports from {node.module}")
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else None
            if name in FORBIDDEN_CALLS:
                problems.append(f"verify.py calls {name}()")
    return problems


def check(task_dir: Path) -> list:
    problems = []
    for name in REQUIRED:
        if not (task_dir / name).is_file():
            return [f"missing {name}"]
    try:
        meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"meta.json is not valid JSON: {exc}"]
    if meta.get("id") != task_dir.name:
        problems.append(f"meta.id is {meta.get('id')!r}, directory is {task_dir.name!r}")
    if meta.get("family") != task_dir.parent.name:
        problems.append(f"meta.family is {meta.get('family')!r}, parent directory is {task_dir.parent.name!r}")
    if meta.get("level") not in ("light", "medium"):
        problems.append(f"meta.level is {meta.get('level')!r}")
    text = (task_dir / "task.md").read_text(encoding="utf-8")
    if not 200 <= len(text) <= 1500:
        problems.append(f"task.md has {len(text)} characters, expected 200-1500")
    lowered = text.lower()
    for word in (".sq", "harness", "loop.py", "prompt.md"):
        if word in lowered:
            problems.append(f"task.md mentions {word}")
    try:
        problems += static_problems(task_dir / "verify.py")
    except SyntaxError as exc:
        return problems + [f"verify.py has a syntax error: {exc}"]

    SCRATCH.mkdir(parents=True, exist_ok=True)
    first = Path(tempfile.mkdtemp(dir=str(SCRATCH)))
    code, out, _ = run(task_dir / "setup.py", first)
    if code != 0:
        return problems + [f"setup.py failed ({code}): {out.strip()}"]
    code, out, _ = run(task_dir / "verify.py", first)
    if code == 0:
        problems.append("verify.py passes on the initial state")

    second = Path(tempfile.mkdtemp(dir=str(SCRATCH)))
    code, out, _ = run(task_dir / "setup.py", second)
    if code != 0:
        return problems + [f"setup.py failed on the second run ({code}): {out.strip()}"]
    code, out, _ = run(task_dir / "solution.py", second)
    if code != 0:
        return problems + [f"solution.py failed ({code}): {out.strip()}"]
    code, out, seconds = run(task_dir / "verify.py", second)
    if code != 0:
        problems.append(f"verify.py fails after the reference solution ({code}): {out.strip()}")
    elif seconds > 60:
        problems.append(f"verify.py takes {seconds:.0f}s after the reference solution")
    return problems


def main(argv) -> int:
    if argv:
        targets = [Path(a).resolve() for a in argv]
    else:
        targets = sorted(p for p in TASKS.glob("*/*") if p.is_dir())
    if not targets:
        print("no tasks found")
        return 1
    failed = 0
    for task_dir in targets:
        problems = check(task_dir)
        if problems:
            failed += 1
            print(f"FAIL {task_dir.parent.name}/{task_dir.name}")
            for problem in problems:
                print(f"     - {problem}")
        else:
            print(f"OK   {task_dir.parent.name}/{task_dir.name}")
    print(f"{len(targets) - failed} of {len(targets)} tasks valid")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
