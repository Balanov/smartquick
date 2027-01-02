"""One pilot run: setup, arm, sq.run, verify, metrics.

    python bench/run_one.py --task-dir DIR --arm A --workdir DIR --model ID
        --base-url URL [--api-key-env VAR] --seed N --max-turns N
        --max-seconds N [--extra-json "{}"] [--journal-out FILE] [--out FILE]

Nothing is deleted: the working directory is created by the caller and stays.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "bench"))


def load_harness(which: str):
    """The harness to run: the copy frozen at protocol time, or the one in the repository root."""
    sys.path.insert(0, str(ROOT / "bench" / "frozen" if which == "frozen" else ROOT))
    import arms
    import sq
    return arms, sq


def journal_metrics(journal: Path) -> dict:
    # a JSON line ends at \n only: splitlines() also cuts at U+2028, U+2029 and NEL, which JSON leaves raw inside strings
    events = [json.loads(line) for line in journal.read_text(encoding="utf-8").split("\n") if line.strip()]
    edits = {"prompt": 0, "tool": 0, "loop": 0, "transcript": 0}
    broken = notes = tool_calls = sq_mentions = 0
    for event in events:
        kind = event["type"]
        if kind == "edit":
            if event.get("action") == "broken":
                broken += 1
            else:
                edits[event.get("kind", "tool")] = edits.get(event.get("kind", "tool"), 0) + 1
        elif kind == "note":
            notes += 1
        elif kind == "tool":
            tool_calls += 1
            if ".sq" in json.dumps(event.get("args"), ensure_ascii=False):
                sq_mentions += 1
    return {"edits": edits, "broken_edits": broken, "notes": notes, "tool_calls": tool_calls, "sq_mentions": sq_mentions}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-dir", required=True)
    parser.add_argument("--arm", required=True, choices=["A", "B", "C", "Cf"])
    parser.add_argument("--workdir", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--max-turns", type=int, default=12)
    parser.add_argument("--max-seconds", type=float, default=600)
    parser.add_argument("--extra-json", default="{}")
    parser.add_argument("--extra-file", default="", help="JSON file with the extra request fields; takes precedence over --extra-json")
    parser.add_argument("--stream", action="store_true", help="stream the answer: a provider that thinks for long sends nothing until it is done otherwise")
    parser.add_argument("--no-seed", action="store_true", help="do not add seed to the request (a provider that fixes its sampling does not take one)")
    parser.add_argument("--window", type=int, default=16384, help="context window of the model in tokens; arm B compacts at 80%% of it")
    parser.add_argument("--harness", choices=["frozen", "current"], default="frozen", help="frozen: the copy the protocol fixed; current: sq.py in the repository root")
    parser.add_argument("--restricted", action="store_true", help="use the shell of the mechanism test (bench/presets/mech/bash.py) in every arm")
    parser.add_argument("--journal-out", default="")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    arms, sq = load_harness(args.harness)

    task_dir = Path(args.task_dir).resolve()
    workdir = Path(args.workdir).resolve()
    meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    task_text = (task_dir / "task.md").read_text(encoding="utf-8").strip()

    setup = subprocess.run([sys.executable, str(task_dir / "setup.py")], cwd=str(workdir), capture_output=True, text=True, timeout=120)
    if setup.returncode != 0:
        raise SystemExit("setup.py failed: " + (setup.stdout + setup.stderr)[-400:])

    extra = json.loads(Path(args.extra_file).read_text(encoding="utf-8")) if args.extra_file else json.loads(args.extra_json)
    if not args.no_seed:
        extra.setdefault("seed", args.seed)
    opts = {
        "model": args.model, "base_url": args.base_url, "api_key_env": args.api_key_env,
        "max_turns": args.max_turns, "max_seconds": args.max_seconds, "stream": bool(args.stream), "quiet": True, "extra": extra,
    }
    opts.update(arms.prepare(args.arm, workdir, window=args.window, restricted=args.restricted))
    result = sq.run(task_text, workdir, opts, state_class=opts.pop("state_class", sq.State))

    try:
        verify = subprocess.run([sys.executable, str(task_dir / "verify.py")], cwd=str(workdir), capture_output=True, text=True, timeout=180)
        verify_exit = verify.returncode
    except subprocess.TimeoutExpired:
        verify_exit = 124

    journal = workdir / ".sq" / "journal.jsonl"
    record = {
        "task": meta["id"], "family": meta["family"], "level": meta["level"], "arm": args.arm, "model": args.model, "seed": args.seed,
        "solved": verify_exit == 0, "verify_exit": verify_exit, "harness": sq.__file__,
        "reason": result["reason"], "turns": result["turns"],
        "input_tokens": result["usage"]["input"], "output_tokens": result["usage"]["output"], "cached_tokens": result["usage"].get("cached", 0), "elapsed_s": result["elapsed_s"],
    }
    record.update(journal_metrics(journal))
    if args.journal_out:
        Path(args.journal_out).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(journal, args.journal_out)
        record["journal"] = args.journal_out
    text = json.dumps(record, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
