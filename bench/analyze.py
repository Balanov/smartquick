"""Analyse the pilot runs.

    python bench/analyze.py [--results results] [--model-dir qwen3-14b]

Reads results/runs/<model-dir>/<arm>/<task>-s<seed>.json and writes
results/summary.json and results/summary.md: aggregates per arm, and paired
comparisons (exact McNemar for solved, paired bootstrap for tokens and time).
"""
import argparse
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def mean(values):
    return sum(values) / len(values) if values else None


def mcnemar_exact(b, c):
    """Two-sided exact binomial p-value on the discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) * (0.5 ** n)
    return min(1.0, 2.0 * tail)


def bootstrap_ci(diffs, n=10000, seed=1):
    if not diffs:
        return [None, None]
    rng = random.Random(seed)
    means = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n)]]


def aggregate(runs):
    n = len(runs)
    solved = sum(1 for r in runs if r["solved"])
    by_level = {}
    for level in ("light", "medium"):
        part = [r for r in runs if r.get("level") == level]
        by_level[level] = {"n": len(part), "solved": sum(1 for r in part if r["solved"])}
    edits = {kind: sum(r["edits"].get(kind, 0) for r in runs) for kind in ("prompt", "tool", "loop", "transcript")}
    return {
        "n": n, "solved": solved, "solve_rate": solved / n if n else None,
        "mean_turns": mean([r["turns"] for r in runs]),
        "mean_input_tokens": mean([r["input_tokens"] for r in runs]),
        "mean_output_tokens": mean([r["output_tokens"] for r in runs]),
        "mean_elapsed_s": mean([r["elapsed_s"] for r in runs]),
        "mean_tool_calls": mean([r["tool_calls"] for r in runs]),
        "edits": edits,
        "broken_edits": sum(r["broken_edits"] for r in runs),
        "notes": sum(r["notes"] for r in runs),
        "sq_mentions": sum(r["sq_mentions"] for r in runs),
        "by_level": by_level,
        "reasons": {reason: sum(1 for r in runs if r["reason"] == reason) for reason in sorted({r["reason"] for r in runs})},
    }


def paired(runs, first, second):
    index = {(r["arm"], r["task"], r["seed"]): r for r in runs}
    keys = sorted({(r["task"], r["seed"]) for r in runs if r["arm"] == first} & {(r["task"], r["seed"]) for r in runs if r["arm"] == second})
    b = sum(1 for k in keys if index[(first, *k)]["solved"] and not index[(second, *k)]["solved"])
    c = sum(1 for k in keys if not index[(first, *k)]["solved"] and index[(second, *k)]["solved"])
    tokens = [index[(second, *k)]["input_tokens"] + index[(second, *k)]["output_tokens"] - index[(first, *k)]["input_tokens"] - index[(first, *k)]["output_tokens"] for k in keys]
    seconds = [index[(second, *k)]["elapsed_s"] - index[(first, *k)]["elapsed_s"] for k in keys]
    return {
        "first": first, "second": second, "pairs": len(keys),
        "first_only_solved": b, "second_only_solved": c, "mcnemar_p": mcnemar_exact(b, c),
        "mean_token_diff": mean(tokens), "token_diff_ci95": bootstrap_ci(tokens),
        "mean_time_diff_s": mean(seconds), "time_diff_ci95": bootstrap_ci(seconds),
    }


def fmt(value, digits=1):
    return "-" if value is None else f"{value:.{digits}f}"


def edit_details(runs: list, results: Path) -> list:
    """Every harness edit found in the journals, grouped by arm, kind and action.
    A journal that cannot be read and a line that is not a JSON object are skipped."""
    grouped = {}
    for run in runs:
        journal = run.get("journal")
        if not journal:
            continue
        path = Path(journal)
        if not path.is_absolute():
            path = results / path
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").split("\n")  # a JSON line ends at \n only, not at U+2028
        except OSError:
            continue
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict) or event.get("type") != "edit":
                continue
            key = (run["arm"], event.get("kind"), event.get("action"))
            grouped.setdefault(key, []).append({"task": run["task"], "path": event.get("path"), "solved": run["solved"]})
    return [{"arm": key[0], "kind": key[1], "action": key[2], "count": len(where), "where": where} for key, where in sorted(grouped.items(), key=lambda item: [str(part) for part in item[0]])]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=str(ROOT / "results"))
    parser.add_argument("--model-dir", default="")
    args = parser.parse_args()
    results = Path(args.results)
    base = results / "runs"
    model_dirs = [p for p in base.iterdir() if p.is_dir()] if base.is_dir() else []
    if args.model_dir:
        model_dirs = [p for p in model_dirs if p.name == args.model_dir]
    summary = {}
    for model_dir in sorted(model_dirs):
        runs = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(model_dir.glob("*/*.json"))]
        if not runs:
            continue
        arms = sorted({r["arm"] for r in runs})
        summary[model_dir.name] = {
            "model": runs[0]["model"],
            "arms": {arm: aggregate([r for r in runs if r["arm"] == arm]) for arm in arms},
            "paired": [paired(runs, a, b) for a, b in (("A", "C"), ("A", "B"), ("B", "C"), ("C", "Cf")) if a in arms and b in arms],
            "edits_detail": edit_details(runs, results),
            "tasks": sorted({r["task"] for r in runs}),
        }
    (results / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    lines = ["# Pilot summary", ""]
    for name, data in summary.items():
        lines += [f"## {data['model']} ({name})", "", "| Arm | N | Solved | Light | Medium | Turns | Input tokens | Output tokens | Seconds | Tool calls | Edits p/t/l/tr | Broken | Notes | .sq mentions |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|"]
        for arm, a in data["arms"].items():
            e = a["edits"]
            light, medium = a["by_level"]["light"], a["by_level"]["medium"]
            lines.append(f"| {arm} | {a['n']} | {a['solved']} ({fmt(a['solve_rate'], 2)}) | {light['solved']}/{light['n']} | {medium['solved']}/{medium['n']} | {fmt(a['mean_turns'])} | {fmt(a['mean_input_tokens'], 0)} | {fmt(a['mean_output_tokens'], 0)} | {fmt(a['mean_elapsed_s'])} | {fmt(a['mean_tool_calls'])} | {e['prompt']}/{e['tool']}/{e['loop']}/{e['transcript']} | {a['broken_edits']} | {a['notes']} | {a['sq_mentions']} |")
        lines += ["", "| Comparison | Pairs | First only | Second only | McNemar p | Token diff (95% CI) | Time diff, s (95% CI) |", "|---|---:|---:|---:|---:|---|---|"]
        for p in data["paired"]:
            lines.append(f"| {p['first']} vs {p['second']} | {p['pairs']} | {p['first_only_solved']} | {p['second_only_solved']} | {fmt(p['mcnemar_p'], 3)} | {fmt(p['mean_token_diff'], 0)} ({fmt(p['token_diff_ci95'][0], 0)}, {fmt(p['token_diff_ci95'][1], 0)}) | {fmt(p['mean_time_diff_s'])} ({fmt(p['time_diff_ci95'][0])}, {fmt(p['time_diff_ci95'][1])}) |")
        lines.append("")
    (results / "summary.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"wrote {results / 'summary.json'} and summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
