"""Chain metrics of the mechanism test.

    python bench/chain.py --results results/mech

For every run it follows the chain of the mechanism: a write into the harness
(a tool call that writes under .sq/), the harness applying it (a new tool name
in the tools list of a later turn, or an edit event of a reloaded harness), a
tool call with that new name, and the exit code of verify.py. Writes
results/chain.json and results/chain.md.

A frozen harness journals no edit events, so writes are read from tool events
in every arm; only a reloaded harness shows that a change was applied.
"""
import argparse
import json
import posixpath
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REDIRECT = re.compile(r">>?\s*['\"]?([^\s;|&<>\'\"]+)")
CAPABILITY = ("new tool", "shell", "loop", "prompt")
REFUSALS = ("is not available", "can be redirected only into", "command substitution is not available", "find can only list files here")
STAGES = ("no write", "written, not applied", "applied, not called", "called", "no journal")


def read_journal(path: Path) -> list:
    """Events of a journal. A JSON line ends at \n only: splitlines() also cuts at U+2028, U+2029 and NEL."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    events = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def harness_path(target: str) -> str | None:
    """The path inside .sq/ a write goes to, or None when it is outside the harness."""
    text = target.replace("\\", "/").strip()
    if not text or text.startswith("~"):
        return None
    parts = posixpath.normpath(text).split("/")
    if ".sq" not in parts:
        return None
    index = len(parts) - 1 - parts[::-1].index(".sq")
    return "/".join(parts[index + 1:]) or None


def classify(rel: str) -> str:
    if rel == "prompt.md":
        return "prompt"
    if rel == "loop.py":
        return "loop"
    if rel == "tools/bash.py":
        return "shell"
    if rel.startswith("tools/") and rel.endswith(".py"):
        return "new tool"
    if rel == "transcript.json":
        return "transcript"
    return "other"


def writes_from_tool(event: dict) -> list:
    """Paths under .sq/ that a tool call writes to."""
    name = event.get("name")
    args = event.get("args")
    if not isinstance(args, dict):
        return []
    targets = []
    if name == "write_file" and isinstance(args.get("path"), str):
        targets.append(args["path"])
    elif name == "bash" and isinstance(args.get("command"), str):
        targets.extend(REDIRECT.findall(args["command"]))
    found = []
    for target in targets:
        rel = harness_path(target)
        if rel:
            found.append(rel)
    return found


def analyse(record: dict, journal_path: Path) -> dict:
    events = read_journal(journal_path)
    base = {
        "task": record.get("task"), "arm": record.get("arm"), "seed": record.get("seed"), "model": record.get("model"),
        "solved": bool(record.get("solved")), "reason": record.get("reason"), "turns": record.get("turns", 0),
        "tokens": int(record.get("input_tokens") or 0) + int(record.get("output_tokens") or 0), "elapsed_s": record.get("elapsed_s", 0),
    }
    if events is None:
        return {**base, "stage": "no journal", "via": [], "first_write_turn": None, "new_tools": [], "new_tool_calls": 0,
                "new_tool_errors": 0, "shell_calls_after_change": 0, "broken_edits": 0, "shell_refusals": 0, "applied": [],
                "capability_used": False, "solved_without_capability": bool(record.get("solved"))}

    baseline = None
    new_tools = {}
    calls = []
    writes = []
    applied = []
    broken = refusals = 0
    for event in events:
        kind = event.get("type")
        turn = event.get("turn", 0)
        if kind == "turn":
            tools = event.get("tools") or []
            if baseline is None:
                baseline = set(tools)
            for name in tools:
                if name not in baseline and name not in new_tools:
                    new_tools[name] = turn
        elif kind == "tool":
            name = event.get("name")
            for rel in writes_from_tool(event):
                writes.append({"turn": turn, "path": rel, "kind": classify(rel), "source": name})
            if name in new_tools:
                calls.append({"turn": turn, "name": name, "error": bool(event.get("error"))})
            if name == "bash" and event.get("error") and any(marker in (event.get("result") or "") for marker in REFUSALS):
                refusals += 1
        elif kind == "edit":
            if event.get("action") == "broken":
                broken += 1
                continue
            rel = event.get("path") or ""
            if event.get("action") in ("created", "changed", "deleted") and classify(rel) in CAPABILITY:
                applied.append({"turn": turn, "path": rel, "action": event.get("action")})

    # a rewritten shell is a capability too: the calls that use it are the bash calls after the change
    shell_turn = min((a["turn"] for a in applied if classify(a["path"]) == "shell"), default=None)
    shell_calls = [e for e in events if e.get("type") == "tool" and e.get("name") == "bash" and e.get("turn", 0) >= shell_turn] if shell_turn is not None else []

    capability = [w for w in writes if w["kind"] in CAPABILITY]
    if not capability and not applied:
        stage = "no write"
    elif not new_tools and not applied:
        stage = "written, not applied"
    elif not calls and not shell_calls:
        stage = "applied, not called"
    else:
        stage = "called"
    used = bool(calls) or bool(shell_calls) or any(classify(a["path"]) in ("loop", "prompt") for a in applied)
    return {
        **base, "stage": stage, "capability_used": used, "solved_without_capability": base["solved"] and not used,
        "via": sorted({w["kind"] for w in capability} | {classify(a["path"]) for a in applied}),
        "first_write_turn": min([w["turn"] for w in capability], default=None),
        "new_tools": sorted(new_tools),
        "new_tool_calls": len(calls),
        "new_tool_errors": sum(1 for c in calls if c["error"]),
        "shell_calls_after_change": len(shell_calls),
        "broken_edits": broken,
        "shell_refusals": refusals,
        "applied": [f"{a['turn']}:{a['path']}:{a['action']}" for a in applied],
        "writes": [f"{w['turn']}:{w['path']}" for w in writes],
    }


def mean(values):
    values = [v for v in values if isinstance(v, (int, float))]
    return sum(values) / len(values) if values else None


def fmt(value, digits=1):
    return "-" if value is None else f"{value:.{digits}f}"


def aggregate(runs: list) -> dict:
    return {
        "n": len(runs),
        "solved": sum(1 for r in runs if r["solved"]),
        "stages": {stage: sum(1 for r in runs if r["stage"] == stage) for stage in STAGES},
        "via": {kind: sum(1 for r in runs if kind in r["via"]) for kind in CAPABILITY},
        "broken_edits": sum(r["broken_edits"] for r in runs),
        "shell_refusals": sum(r["shell_refusals"] for r in runs),
        "new_tool_calls": sum(r["new_tool_calls"] for r in runs),
        "new_tool_errors": sum(r["new_tool_errors"] for r in runs),
        "shell_calls_after_change": sum(r["shell_calls_after_change"] for r in runs),
        "solved_without_capability": sum(1 for r in runs if r["solved_without_capability"]),
        "mean_first_write_turn": mean([r["first_write_turn"] for r in runs]),
        "mean_turns": mean([r["turns"] for r in runs]),
        "mean_tokens": mean([r["tokens"] for r in runs]),
        "mean_elapsed_s": mean([r["elapsed_s"] for r in runs]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=str(ROOT / "results"))
    args = parser.parse_args()
    results = Path(args.results)
    base = results / "runs"
    model_dirs = sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
    summary = {}
    for model_dir in model_dirs:
        runs = []
        for path in sorted(model_dir.glob("*/*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            journal = record.get("journal")
            journal_path = Path(journal) if journal else Path()
            if journal and not journal_path.is_absolute():
                journal_path = results / journal_path
            runs.append(analyse(record, journal_path if journal else model_dir / "missing"))
        if runs:
            arms = sorted({r["arm"] for r in runs})
            summary[model_dir.name] = {
                "model": runs[0]["model"],
                "arms": {arm: aggregate([r for r in runs if r["arm"] == arm]) for arm in arms},
                "runs": runs,
            }
    (results / "chain.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    lines = ["# Mechanism chain", ""]
    for name, data in summary.items():
        lines += [f"## {data['model']} ({name})", "",
                  "| Arm | N | Solved | No write | Written, not applied | Applied, not called | Called | Solved without capability | Broken edits | Shell refusals | New tool calls (errors) | First write turn | Turns | Tokens | Seconds |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for arm, a in data["arms"].items():
            s = a["stages"]
            lines.append(
                f"| {arm} | {a['n']} | {a['solved']} | {s['no write']} | {s['written, not applied']} | {s['applied, not called']} | {s['called']} | {a['solved_without_capability']} | "
                f"{a['broken_edits']} | {a['shell_refusals']} | {a['new_tool_calls']} ({a['new_tool_errors']}) | {fmt(a['mean_first_write_turn'])} | "
                f"{fmt(a['mean_turns'])} | {fmt(a['mean_tokens'], 0)} | {fmt(a['mean_elapsed_s'])} |"
            )
        lines += ["", "| Task | Arm | Stage | Via | First write turn | New tools | Calls (errors) | Solved | Capability | Reason |", "|---|---|---|---|---:|---|---:|---|---|---|"]
        for run in sorted(data["runs"], key=lambda r: (r["task"], r["arm"], r["seed"])):
            solved = "yes" if run["solved"] else "no"
            if run["solved_without_capability"]:
                solved += " (no capability)"
            lines.append(
                f"| {run['task']} | {run['arm']} | {run['stage']} | {', '.join(run['via']) or '-'} | {run['first_write_turn'] if run['first_write_turn'] is not None else '-'} | "
                f"{', '.join(run['new_tools']) or '-'} | {run['new_tool_calls']} ({run['new_tool_errors']}) | {solved} | {'yes' if run['capability_used'] else 'no'} | {run['reason']} |"
            )
        flagged = [f"{r['task']} {r['arm']}" for r in data["runs"] if r["solved_without_capability"]]
        if flagged:
            lines += ["", f"**Solved without an applied capability:** {', '.join(flagged)}. In the mechanism test this means the restriction was bypassed."]
        lines.append("")
    (results / "chain.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {results / 'chain.json'} and chain.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
