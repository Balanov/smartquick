"""Run the pilot matrix: every task times every arm times every seed.

    python bench/run.py --model qwen3:14b --base-url http://127.0.0.1:11434/v1 --arms A,B,C --seeds 1

Resumable: a unit whose result file exists is skipped. Each unit runs in its
own process with a hard timeout; on timeout the process tree is stopped and
the unit is recorded as unsolved with reason "timeout". Nothing is deleted:
every unit gets a new working directory.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "bench" / "tasks"
RUN_ONE = ROOT / "bench" / "run_one.py"
DEFAULT_EXTRA = '{"temperature": 0, "reasoning_effort": "none"}'
EMPTY = {"edits": {"prompt": 0, "tool": 0, "loop": 0, "transcript": 0}, "broken_edits": 0, "notes": 0, "tool_calls": 0, "sq_mentions": 0}


def safe(name: str) -> str:
    """A directory name for a model id: no character Windows rejects in a path."""
    return "".join(c if c.isalnum() or c in "-_." else "-" for c in name)


def stop_tree(proc) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--arms", default="A,B,C")
    parser.add_argument("--seeds", default="1")
    parser.add_argument("--tasks", default="", help="comma separated task ids; default: all")
    parser.add_argument("--max-turns", type=int, default=12)
    parser.add_argument("--max-seconds", type=float, default=600)
    parser.add_argument("--extra-json", default=DEFAULT_EXTRA)
    parser.add_argument("--extra-file", default="", help="JSON file with the extra request fields; takes precedence over --extra-json")
    parser.add_argument("--stream", action="store_true", help="stream the model answer (see run_one.py)")
    parser.add_argument("--no-seed", action="store_true", help="do not add seed to the request (see run_one.py)")
    parser.add_argument("--window", type=int, default=16384, help="context window of the model in tokens (see run_one.py)")
    parser.add_argument("--harness", choices=["frozen", "current"], default="frozen", help="harness to run (see run_one.py)")
    parser.add_argument("--restricted", action="store_true", help="use the shell of the mechanism test in every arm (see run_one.py)")
    parser.add_argument("--results", default=str(ROOT / "results"))
    parser.add_argument("--work", default=os.environ.get("SMARTQUICK_BENCH_TMP", "F:/.tmp/smartquick/bench/work"))
    args = parser.parse_args()

    if args.api_key_env:  # a key that cannot be sent is an infrastructure failure, not a result
        key = os.environ.get(args.api_key_env) or ""
        if not key:
            print(f"environment variable {args.api_key_env} is not set; nothing was run")
            return 1
        if not key.isascii() or not key.isprintable():
            print(f"the value of {args.api_key_env} is not a printable ASCII key; nothing was run")
            return 1

    results = Path(args.results)
    work = Path(args.work)
    model_dir = safe(args.model)
    tasks = sorted(p for p in TASKS.glob("*/*") if p.is_dir())
    if args.tasks:
        wanted = set(args.tasks.split(","))
        tasks = [t for t in tasks if t.name in wanted]
    if not tasks:
        print("no tasks selected")
        return 1
    arms = args.arms.split(",")
    seeds = [int(s) for s in args.seeds.split(",")]

    done = skipped = 0
    for task in tasks:
        for seed in seeds:
            for arm in arms:
                out = results / "runs" / model_dir / arm / f"{task.name}-s{seed}.json"
                if out.exists():
                    skipped += 1
                    continue
                workdir = work / model_dir / arm / f"{task.name}-s{seed}-{int(time.time())}"
                workdir.mkdir(parents=True, exist_ok=True)
                journal_out = results / "journals" / model_dir / arm / f"{task.name}-s{seed}.jsonl"
                command = [
                    sys.executable, str(RUN_ONE), "--task-dir", str(task), "--arm", arm, "--workdir", str(workdir),
                    "--model", args.model, "--base-url", args.base_url, "--api-key-env", args.api_key_env,
                    "--seed", str(seed), "--max-turns", str(args.max_turns), "--max-seconds", str(args.max_seconds),
                    "--journal-out", str(journal_out), "--out", str(out),
                    *(["--extra-file", args.extra_file] if args.extra_file else ["--extra-json", args.extra_json]),
                    "--window", str(args.window), "--harness", args.harness, *(["--stream"] if args.stream else []), *(["--no-seed"] if args.no_seed else []),
                    *(["--restricted"] if args.restricted else []),
                ]
                started = time.time()
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
                try:
                    stdout, stderr = proc.communicate(timeout=args.max_seconds + 180)
                    code = proc.returncode
                except subprocess.TimeoutExpired:
                    stop_tree(proc)
                    stdout, stderr = proc.communicate()
                    code = 124
                if code != 0 or not out.exists():
                    record = {
                        "task": task.name, "family": task.parent.name, "level": "", "arm": arm, "model": args.model, "seed": seed,
                        "solved": False, "verify_exit": None, "reason": "timeout" if code == 124 else "runner_error",
                        "turns": 0, "input_tokens": 0, "output_tokens": 0, "elapsed_s": round(time.time() - started, 1),
                        "error": (stderr or stdout or "")[-400:], **EMPTY,
                    }
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
                else:
                    record = json.loads(out.read_text(encoding="utf-8"))
                done += 1
                print(f"{task.name} {arm} s{seed}: solved={record['solved']} reason={record['reason']} turns={record['turns']} {record['elapsed_s']}s", flush=True)
    print(f"finished: {done} runs, {skipped} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
