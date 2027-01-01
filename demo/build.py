#!/usr/bin/env python3
"""Build docs/index.html for SmartQuick (SQ) from the demo sources.

Run from the repository root (standard library only):

    python demo/build.py

Inputs:
    viewer/viewer.css, viewer/viewer.js   inlined into the page
    demo/landing.html                     page source with placeholders
    demo/fonts/*.woff2                    embedded as base64 @font-face rules (optional)
    demo/trace.json                       trace viewer data (JSON array of journal events)
    tests/fixtures/journal.jsonl          fallback when demo/trace.json is missing
    measure/results.json                  measurement table (optional; "not measured yet" without it)

Output:
    docs/index.html                       one self-contained page for GitHub Pages

Optional flags exist so the build can be checked against other inputs without
touching the real ones: --trace PATH, --measure PATH, --out PATH.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIEWER = ROOT / "viewer"
DEMO = ROOT / "demo"
FIXTURE = ROOT / "tests" / "fixtures" / "journal.jsonl"
MEASURE = ROOT / "measure" / "results.json"
OUT = ROOT / "docs" / "index.html"
REPO_URL = "https://github.com/Balanov/smartquick"
MEASURE_README_URL = REPO_URL + "/blob/main/measure/README.md"

FONTS = [
    ("Outfit", "outfit-latin.woff2", "300 700"),
    ("JetBrains Mono", "jetbrains-mono-latin.woff2", "400 700"),
]

# What {SQ} stands for in the install snippets: the path to sq.py.
SOURCE_PATH = "sq.py"

SNIPPETS = [
    (
        "Ollama",
        "A local model served on 127.0.0.1:11434. No API key.",
        ['python sq.py run "fix the failing test" --base-url http://127.0.0.1:11434/v1 --model qwen3:14b'],
    ),
    (
        "LM Studio",
        "A local model from the LM Studio server on 127.0.0.1:1234.",
        ['python sq.py run "fix the failing test" --base-url http://127.0.0.1:1234/v1 --model <model id>'],
    ),
    (
        "Paid API",
        "Any OpenAI-compatible endpoint. The key is read from the environment (OPENAI_API_KEY here) and never written to .sq/.",
        ['OPENAI_API_KEY=... python sq.py run "fix the failing test" --base-url https://api.openai.com/v1 --model <model id>'],
    ),
    (
        "Claude Code",
        "Add SQ as an MCP server to a Claude Code session.",
        ["claude mcp add smartquick -- python {SQ} mcp"],
    ),
    (
        "Codex",
        "Register SQ as an MCP server with the Codex CLI.",
        ["codex mcp add smartquick -- python {SQ} mcp"],
    ),
    (
        "MCode, Cursor, any MCP client",
        "Run the stdio server directly, or paste the JSON into the client's MCP configuration.",
        ["python {SQ} mcp", '{"mcpServers": {"smartquick": {"command": "python", "args": ["{SQ}", "mcp"]}}}'],
    ),
]


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


# ---------- trace ----------


def parse_jsonl(text: str) -> list:
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            events.append(item)
    return events


def load_trace(trace_path: Path):
    """Return (events, source_label). demo/trace.json wins; the fixture is the fallback."""
    if trace_path.exists():
        try:
            raw = trace_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            print("warning: cannot read %s (%s); using the fixture" % (trace_path, exc), file=sys.stderr)
            raw = ""
        if raw:
            data = None
            try:
                data = json.loads(raw)
            except ValueError:
                data = None
            if isinstance(data, list):
                events = [e for e in data if isinstance(e, dict)]
                return events, "%s (%d events)" % (rel(trace_path), len(events))
            events = parse_jsonl(raw)
            if events:
                return events, "%s (%d events)" % (rel(trace_path), len(events))
        print("warning: %s holds no usable event list" % rel(trace_path), file=sys.stderr)
    if FIXTURE.exists():
        events = parse_jsonl(FIXTURE.read_text(encoding="utf-8"))
        return events, "%s (%d events, fallback)" % (rel(FIXTURE), len(events))
    return [], "no trace file found"


def embed_json(data) -> str:
    """JSON for an inline <script type="application/json"> block.
    '<', '>' and '&' are escaped so the data can never close the script tag."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


# ---------- fonts ----------


def font_css():
    faces = []
    missing = []
    for family, filename, weight in FONTS:
        path = DEMO / "fonts" / filename
        data = b""
        if path.exists():
            try:
                data = path.read_bytes()
            except OSError:
                data = b""
        if not data:
            missing.append(filename)
            continue
        encoded = base64.b64encode(data).decode("ascii")
        faces.append(
            "@font-face{font-family:'%s';font-style:normal;font-weight:%s;font-display:swap;"
            "src:url(data:font/woff2;base64,%s) format('woff2');}" % (family, weight, encoded)
        )
    return "\n".join(faces), missing


# ---------- measurement table ----------


def _num(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return None


def fmt_int(value) -> str:
    return "{:,}".format(int(round(value)))


def fmt_bytes(value) -> str:
    return fmt_int(value) + " B"


def fmt_ms(value) -> str:
    if float(value).is_integer():
        return fmt_int(value) + " ms"
    return "{:,.1f} ms".format(value)


def fmt_ratio(value) -> str:
    """FreeHand ÷ SQ, kept close to results.json: up to two decimals, trailing zeros trimmed."""
    if value >= 1:
        text = "{:,.2f}".format(value).rstrip("0")
    else:
        text = "{:.3f}".format(value).rstrip("0")
    if text.endswith("."):
        text += "0"
    return text + "×"


def _measure_missing() -> str:
    return "\n".join(
        [
            '<div class="sql-measure sql-measure-missing">',
            '  <p class="sql-missing-title">Not measured yet.</p>',
            "  <p>Nothing here is estimated. This table fills in once <code>python measure/compare.py all</code> has written <code>measure/results.json</code>.</p>",
            '  <p class="sql-measure-caveat">No quality comparison was run: the table measures size, prefix, startup and per-turn overhead, not how well either harness solves tasks.</p>',
            "</div>",
        ]
    )


def measure_html(measure_path: Path) -> str:
    if not measure_path.exists():
        return _measure_missing()
    try:
        data = json.loads(measure_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("warning: %s is not valid JSON; showing 'not measured yet'" % rel(measure_path), file=sys.stderr)
        return _measure_missing()
    if not isinstance(data, dict):
        return _measure_missing()

    sq = data.get("smartquick") if isinstance(data.get("smartquick"), dict) else {}
    fh = data.get("freehand") if isinstance(data.get("freehand"), dict) else {}
    ratios = data.get("ratios") if isinstance(data.get("ratios"), dict) else {}
    env = data.get("environment") if isinstance(data.get("environment"), dict) else {}

    prefix_unit = "tokens" if env.get("tiktoken") is True else "bytes"

    def missing_cell() -> str:
        return '<td><span class="sql-null">not measured</span></td>'

    def value_cell(value, formatter) -> str:
        number = _num(value)
        if number is None:
            return missing_cell()
        return "<td>%s</td>" % esc(formatter(number))

    def ratio_td(key: str) -> str:
        ratio = _num(ratios.get(key))
        if ratio is None:
            return '<td><span class="sql-null">—</span></td>'
        return '<td><span class="sql-ratio">%s</span></td>' % esc(fmt_ratio(ratio))

    rows = []
    rows.append(
        (
            "Lines of code",
            value_cell(sq.get("lines_code"), fmt_int),
            value_cell(fh.get("lines_code"), fmt_int),
            '<td><span class="sql-null">—</span></td>',
        )
    )
    rows.append(
        (
            "Lines, total",
            value_cell(sq.get("lines_total"), fmt_int),
            value_cell(fh.get("lines_total"), fmt_int),
            ratio_td("lines"),
        )
    )
    rows.append(
        (
            "Files (.py)",
            value_cell(sq.get("py_files"), fmt_int),
            value_cell(fh.get("py_files"), fmt_int),
            '<td><span class="sql-null">—</span></td>',
        )
    )
    rows.append(
        (
            "Runtime dependencies",
            value_cell(sq.get("runtime_dependencies"), fmt_int),
            value_cell(fh.get("runtime_dependencies"), fmt_int),
            ratio_td("dependencies"),
        )
    )

    unpacked = _num(fh.get("unpacked_bytes"))
    wheel = _num(fh.get("wheel_bytes"))
    if unpacked is not None:
        sub = "unpacked wheel"
        if wheel is not None:
            sub += " · wheel file " + fmt_bytes(wheel)
        fh_pkg = "<td>%s<span class=\"sql-sub\">%s</span></td>" % (esc(fmt_bytes(unpacked)), esc(sub))
    elif wheel is not None:
        fh_pkg = '<td>%s<span class="sql-sub">wheel file</span></td>' % esc(fmt_bytes(wheel))
    else:
        fh_pkg = missing_cell()
    rows.append(("Package bytes", value_cell(sq.get("bytes"), fmt_bytes), fh_pkg, ratio_td("bytes")))

    def prefix_value(n) -> str:
        return fmt_int(n) + " " + prefix_unit

    rows.append(
        (
            "Static prefix",
            value_cell(sq.get("static_prefix_tokens"), prefix_value),
            value_cell(fh.get("static_prefix_tokens"), prefix_value),
            ratio_td("prefix"),
        )
    )
    rows.append(
        (
            "Startup to first request",
            value_cell(sq.get("startup_ms_median"), fmt_ms),
            value_cell(fh.get("startup_ms_median"), fmt_ms),
            ratio_td("startup"),
        )
    )
    rows.append(
        (
            "Per-turn overhead",
            value_cell(sq.get("per_turn_overhead_ms_median"), fmt_ms),
            value_cell(fh.get("per_turn_overhead_ms_median"), fmt_ms),
            ratio_td("per_turn"),
        )
    )

    meta = []
    measured_at = data.get("measured_at")
    if isinstance(measured_at, str) and measured_at.strip():
        shown = measured_at.strip().replace("T", " ")[:19]
        meta.append('on <time datetime="%s">%s</time>' % (esc(measured_at.strip()), esc(shown)))
    else:
        meta.append("at a time the results file does not record")
    fh_version = fh.get("version")
    if isinstance(fh_version, str) and fh_version.strip():
        meta.append("against FreeHand <strong>%s</strong>" % esc(fh_version.strip()))
    else:
        meta.append("against FreeHand (version not recorded)")

    env_bits = []
    if env.get("python"):
        env_bits.append("Python " + str(env.get("python")))
    if env.get("os"):
        env_bits.append(str(env.get("os")))
    if env:
        if env.get("tiktoken") is True:
            env_bits.append("static prefix in o200k_base tokens")
        else:
            env_bits.append("static prefix in bytes (tiktoken not available)")
    if env_bits:
        meta.append(esc(" · ".join(env_bits)))

    parts = ['<div class="sql-measure">']
    parts.append('  <p class="sql-measure-meta">Measured %s.</p>' % " · ".join(meta))
    parts.append('  <div class="sql-table-wrap">')
    parts.append('    <table class="sql-table">')
    parts.append(
        '      <thead><tr><th scope="col">Metric</th><th scope="col">SmartQuick (SQ)</th>'
        '<th scope="col">FreeHand</th><th scope="col">FreeHand ÷ SQ</th></tr></thead>'
    )
    parts.append("      <tbody>")
    for label, sq_cell, fh_cell, ratio_cell in rows:
        parts.append('        <tr><th scope="row">%s</th>%s%s%s</tr>' % (esc(label), sq_cell, fh_cell, ratio_cell))
    parts.append("      </tbody>")
    parts.append("    </table>")
    parts.append("  </div>")
    parts.append('  <p class="sql-measure-link"><a href="%s">How the numbers were produced (measure/README.md) ↗</a></p>' % MEASURE_README_URL)
    parts.append(
        '  <p class="sql-measure-caveat">No quality comparison was run: the table measures size, prefix, startup and per-turn overhead, not how well either harness solves tasks.</p>'
    )
    reason = fh.get("not_measured_reason")
    if isinstance(reason, str) and reason.strip():
        parts.append('  <p class="sql-measure-caveat">Not measured on the FreeHand side: %s</p>' % esc(reason.strip()))
    parts.append("</div>")
    return "\n".join(parts)


# ---------- install snippets ----------


def snippets_html() -> str:
    def snip(command: str) -> str:
        text = esc(command.replace("{SQ}", SOURCE_PATH))
        return (
            '<div class="sql-snip"><pre><code>' + text + "</code></pre>"
            '<button class="sql-copy" type="button" aria-label="Copy command">'
            '<span class="sql-copy-label">Copy</span></button></div>'
        )

    cards = []
    for title, desc, commands in SNIPPETS:
        cards.append(
            '<article class="sql-card"><h3 class="sql-card-title">' + esc(title) + "</h3>"
            '<p class="sql-card-desc">' + esc(desc) + "</p>"
            '<div class="sql-snips">' + "".join(snip(c) for c in commands) + "</div></article>"
        )
    note = (
        '<p class="sql-run-note">In these commands <code>sq.py</code> is the path to the file. '
        "Use its full path in an MCP client configuration when the client starts SQ from another folder.</p>"
    )
    return '<div class="sql-run-grid">' + "".join(cards) + "</div>\n" + note


# ---------- build ----------


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build docs/index.html for SmartQuick (SQ).")
    parser.add_argument("--trace", default=None, help="journal file (JSON array or JSONL); default demo/trace.json, then the fixture")
    parser.add_argument("--measure", default=None, help="measurement results JSON; default measure/results.json")
    parser.add_argument("--out", default=None, help="output HTML path; default docs/index.html")
    args = parser.parse_args(argv)

    landing_path = DEMO / "landing.html"
    css_path = VIEWER / "viewer.css"
    js_path = VIEWER / "viewer.js"
    for path in (landing_path, css_path, js_path):
        if not path.exists():
            print("error: missing source file: %s" % rel(path), file=sys.stderr)
            return 1

    trace_path = Path(args.trace) if args.trace else DEMO / "trace.json"
    measure_path = Path(args.measure) if args.measure else MEASURE
    out_path = Path(args.out) if args.out else OUT

    landing = read_text(landing_path)
    viewer_css = read_text(css_path)
    viewer_js = read_text(js_path)

    fonts_css, missing_fonts = font_css()
    trace, trace_src = load_trace(trace_path)
    styles = (fonts_css + "\n" if fonts_css else "") + viewer_css

    replacements = [
        ("/*STYLES*/", styles),
        ("/*APP*/", viewer_js),
        ("DATA_JSON", embed_json(trace)),
        ("<!--MEASURE-->", measure_html(measure_path)),
        ("<!--SNIPPETS-->", snippets_html()),
    ]

    page = landing
    for token, value in replacements:
        if token not in page:
            print("error: demo/landing.html is missing the placeholder %s" % token, file=sys.stderr)
            return 1
        page = page.replace(token, value, 1)

    leftovers = [token for token, _ in replacements if token in page]
    if leftovers:
        print("error: placeholders left in the output: %s" % ", ".join(leftovers), file=sys.stderr)
        return 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8", newline="\n")

    size_kb = len(page.encode("utf-8")) / 1024.0
    print("wrote %s (%.1f kB)" % (rel(out_path), size_kb))
    print("  styles: %s (%.1f kB) + %d/%d embedded font(s)%s" % (
        rel(css_path), len(viewer_css.encode("utf-8")) / 1024.0,
        len(FONTS) - len(missing_fonts), len(FONTS),
        "" if not missing_fonts else " — missing: " + ", ".join(missing_fonts) + " (falling back to system fonts)",
    ))
    print("  app: %s (%.1f kB)" % (rel(js_path), len(viewer_js.encode("utf-8")) / 1024.0))
    print("  trace: %s" % trace_src)
    if measure_path.exists():
        print("  measure: %s" % rel(measure_path))
    else:
        print("  measure: not measured yet (%s is missing)" % rel(measure_path))
    print("  snippets: %d cards" % len(SNIPPETS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
