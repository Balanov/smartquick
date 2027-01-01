#!/usr/bin/env python3
"""Build the SmartQuick README graphics.

Run from the repository root:

    python docs/readme/build.py

Writes docs/readme/header.svg (1200x650) and docs/readme/architecture.svg
(1200x592). Every letter is a glyph outline taken from the two variable fonts
in docs/readme/fonts, so the files carry no <text> elements and no font
references. Every number in the header is read from measure/results.json at
build time; a number that is absent is drawn as the words "not measured".

The build is deterministic: the same inputs give byte-identical files.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FONT_DIR = HERE / "fonts"
RESULTS = ROOT / "measure" / "results.json"
OUT_HEADER = HERE / "header.svg"
OUT_ARCH = HERE / "architecture.svg"

OUTFIT = "Outfit-VF.ttf"
MONO = "JetBrainsMono-VF.ttf"

# ---------------------------------------------------------------- palette ---
INK_0, INK_1, INK_2 = "#0a1426", "#10203f", "#162646"
BAND = "#0e1c36"
PANEL_DARK = "#0a1221"
RULE_BAND = "#436899"
RULE_DIV = "#37537f"
RULE_CARD = "#354863"
RULE_SOFT = "#2d456e"

BLUE = "#87baff"
BLUE_SOFT = "#8dbdfb"
BLUE_LABEL = "#c0e1ff"
BLUE_ICON = "#65a8ff"
DOT_BLUE = "#619fff"

MINT = "#7de4c5"
MINT_TEXT = "#81e5c0"
AMBER = "#ffcf82"
AMBER_TEXT = "#ffcf82"
CORAL = "#ffa997"
CORAL_ICON = "#ff9d94"

WHITE = "#f5f8ff"
WHITE_SOFT = "#f2f7ff"
SUB = "#c7d6ec"
GREY_BLUE = "#c0d0e7"
GREY_LABEL = "#b9cdec"
GREY_DIM = "#87a3c5"

# ------------------------------------------------------------------ helpers ---


def num(v) -> str:
    """Format a coordinate or size: integers without a dot, floats to 2 dp."""
    if isinstance(v, int):
        return str(v)
    r = round(float(v) + 0.0, 2)
    if r == int(r):
        return str(int(r))
    return ("%.2f" % r).rstrip("0").rstrip(".")


def esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


_SAFE_ID = re.compile(r"[^A-Za-z0-9_]")


class Face:
    """One static weight of a variable font, rendered as SVG outlines."""

    def __init__(self, prefix: str, filename: str, wght: int):
        self.prefix = prefix
        font = TTFont(str(FONT_DIR / filename))
        static = instancer.instantiateVariableFont(font, {"wght": wght})
        self.glyphs = static.getGlyphSet()
        self.cmap = static.getBestCmap()
        self.upm = static["head"].unitsPerEm
        self._used: dict[str, bool] = {}

    def gid(self, gname: str) -> str:
        return self.prefix + "_" + _SAFE_ID.sub("_", gname)

    def _gname(self, ch: str) -> str:
        gname = self.cmap.get(ord(ch))
        if gname is None:
            raise SystemExit(
                "no glyph for %r in font %s; refusing to build" % (ch, self.prefix)
            )
        return gname

    def advance(self, ch: str) -> int:
        return int(round(self.glyphs[self._gname(ch)].width))

    def _track(self, tracking: float) -> int:
        return int(round(tracking * self.upm))

    def width(self, text: str, size: float, tracking: float = 0.0) -> float:
        tr = self._track(tracking)
        total = -tr
        for ch in text:
            total += self.advance(ch) + tr
        return total * size / self.upm

    def run(self, text: str, size: float, x: float, y: float,
            fill: str, tracking: float = 0.0) -> str:
        tr = self._track(tracking)
        pen = 0
        uses = []
        for ch in text:
            gname = self._gname(ch)
            if ch != " " and not ch.isspace():
                self._used[gname] = True
                uses.append('<use x="%d" xlink:href="#%s"/>' % (pen, self.gid(gname)))
            pen += self.advance(ch) + tr
        k = size / self.upm
        return (
            '<g fill="%s" transform="translate(%s %s) scale(%.7f -%.7f)">%s</g>'
            % (fill, num(x), num(y), k, k, "".join(uses))
        )

    def right(self, text: str, size: float, right_x: float, y: float,
              fill: str, tracking: float = 0.0) -> str:
        x = right_x - self.width(text, size, tracking)
        return self.run(text, size, x, y, fill, tracking)

    def defs(self) -> list[str]:
        out = []
        for gname in self._used:
            pen = SVGPathPen(self.glyphs)
            self.glyphs[gname].draw(pen)
            out.append('<path id="%s" d="%s"/>' % (self.gid(gname), pen.getCommands()))
        return out


def load_results() -> dict:
    if not RESULTS.exists():
        raise SystemExit("missing %s: nothing to read the header numbers from" % RESULTS)
    try:
        data = json.loads(RESULTS.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise SystemExit("cannot parse %s: %s" % (RESULTS, exc))
    if not isinstance(data, dict):
        raise SystemExit("%s does not hold a JSON object" % RESULTS)
    return data


def measured_number(results: dict, path: list[str]):
    """Return a float or None when the value is absent or not a number."""
    node = results
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    if isinstance(node, bool) or not isinstance(node, (int, float)):
        return None
    return float(node)


def svg_open(w: int, h: int, title: str, desc: str) -> list[str]:
    return [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
        ' viewBox="0 0 %d %d" width="100%%" role="img" aria-labelledby="title desc">' % (w, h),
        '<title id="title">%s</title>' % esc(title),
        '<desc id="desc">%s</desc>' % esc(desc),
    ]


# --------------------------------------------------------------- monogram ---
# One face is shared by both pictures; it is created once and its glyphs are
# emitted in whichever file uses them.

FACES: dict[str, Face] = {}


def face(key: str) -> Face:
    if key not in FACES:
        spec = {
            "o5": (OUTFIT, 500),
            "o6": (OUTFIT, 600),
            "o7": (OUTFIT, 700),
            "o8": (OUTFIT, 800),
            "m7": (MONO, 700),
        }[key]
        FACES[key] = Face(key, spec[0], spec[1])
    return FACES[key]


# =================================================================== header ===

HEADER_W, HEADER_H = 1200, 650
MONO_TRACK = 0.052

STAT_VALUE_SIZE = 52
STAT_FALLBACK_SIZE = 26
STAT_LABEL_SIZE = 23


def stat_specs(results: dict) -> list[dict]:
    """Three header stats, every value derived from measure/results.json."""
    missing = "not measured"
    lines = measured_number(results, ["ratios", "lines"])
    startup = measured_number(results, ["ratios", "startup"])
    deps = measured_number(results, ["smartquick", "runtime_dependencies"])

    def value_text(v, kind: str):
        if v is None:
            return missing, "o6", STAT_FALLBACK_SIZE
        if kind == "round":
            return "%dx" % round(v), "o7", STAT_VALUE_SIZE
        if kind == "tenth":
            return "%.1fx" % v, "o7", STAT_VALUE_SIZE
        return (str(int(v)) if float(v).is_integer() else "%g" % v), "o7", STAT_VALUE_SIZE

    out = []
    for v, kind, label in (
        (lines, "round", "fewer lines"),
        (startup, "tenth", "faster start"),
        (deps, "plain", "dependencies"),
    ):
        text, fkey, size = value_text(v, kind)
        out.append({"value": text, "face": fkey, "size": size, "label": label})
    return out


def header_stats_svg(results: dict) -> list[str]:
    f7, f6, f5 = face("o7"), face("o6"), face("o5")
    starts = [592, 789, 986]
    dividers = [770, 967]
    els = ['<g id="stats">']
    for start, st in zip(starts, stat_specs(results)):
        f = face(st["face"])
        els.append(f.run(st["value"], st["size"], start, 94, WHITE_SOFT))
        els.append(f5.run(st["label"], STAT_LABEL_SIZE, start, 134, GREY_LABEL))
    for dx in dividers:
        els.append('<path d="M%d 40V140" stroke="#395783" stroke-width="2"/>' % dx)
    els.append("</g>")
    return els


def monogram_defs() -> list[str]:
    """Stacked S over Q: echoed outline, enamel fill, diagonal stripe grain."""
    o8 = face("o8")
    s_name, q_name = o8._gname("S"), o8._gname("Q")
    o8._used[s_name] = True
    o8._used[q_name] = True
    s_adv, q_adv = o8.advance("S"), o8.advance("Q")
    s_off = (q_adv - s_adv) / 2.0
    cap = 706  # Outfit cap height in font units, identical for S and Q
    gap = 90
    q_baseline = cap + gap + cap  # glyphs are drawn in a y-down local space
    return [
        '<g id="sqmono">',
        '<g transform="scale(1 -1)">'
        '<use x="%s" y="-%d" xlink:href="#%s"/>'
        '<use x="0" y="-%d" xlink:href="#%s"/>'
        "</g>" % (num(s_off), cap, o8.gid(s_name), q_baseline, o8.gid(q_name)),
        "</g>",
    ]


def header_svg(results: dict) -> str:
    f7, f6, f5, m7 = (face("o7"), face("o6"), face("o5"), face("m7"))
    title = "SmartQuick: the harness is a file"
    stats = stat_specs(results)
    desc = ("SmartQuick header card. The model writes its own harness: prompt, transcript, "
            "tools, hooks, skills and MCP servers are files, re-read before every turn. "
            "Measured against FreeHand: %s fewer lines, %s faster start, %s. "
            "Run it through an API, through MCode, or on local models." % (
                stats[0]["value"], stats[1]["value"], stats[2]["value"]))

    body: list[str] = []
    body.append('<g clip-path="url(#area)">')
    body.append('<rect width="1200" height="650" fill="url(#ink)"/>')
    body.append('<ellipse cx="934" cy="340" rx="499" ry="390" fill="url(#aura)"/>')
    body.append('<rect x="579" y="197" width="640" height="466" fill="url(#grid)"/>')

    # ---- top band ----
    body.append('<g id="band">')
    body.append('<rect width="1200" height="195" fill="%s"/>' % BAND)
    body.append('<ellipse cx="202" cy="25" rx="414" ry="255" fill="url(#aura)"/>')
    body.append('<g id="monogram" transform="translate(74 27) skewY(-8) scale(0.09)">')
    for k in range(4, 0, -1):
        body.append(
            '<use x="%d" y="%d" xlink:href="#sqmono" fill="none" stroke="%s" stroke-width="16"/>'
            % (-40 * k, 40 * k, BLUE_ICON))
    body.append('<use xlink:href="#sqmono" fill="url(#enamel)"/>')
    body.append('<use xlink:href="#sqmono" fill="url(#grain)" stroke="#cff0ff" stroke-width="16"/>')
    body.append("</g>")

    wordmark = "SmartQuick"
    wm_w = f7.width(wordmark, 54)
    body.append(f7.run(wordmark, 54, 185, 93, WHITE_SOFT))
    body.append('<circle cx="%s" cy="88" r="5.5" fill="%s"/>' % (num(185 + wm_w + 13), DOT_BLUE))
    body.append(m7.run("THE HARNESS IS A FILE", 24, 188, 141, BLUE_LABEL, MONO_TRACK))
    body.append('<path d="M568 32V163" stroke="%s" stroke-width="2"/>' % RULE_DIV)
    body.extend(header_stats_svg(results))
    body.append('<path d="M0 194H1200" stroke="%s" stroke-width="2"/>' % RULE_BAND)
    body.append("</g>")

    # ---- left column ----
    body.append('<g id="claim">')
    body.append(m7.run("sq.py / .sq", 32, 48, 264, BLUE, MONO_TRACK))
    body.append(f7.run("The model writes", 66, 44, 358, WHITE_SOFT))
    body.append(f7.run("its own harness.", 66, 44, 430, BLUE))
    for i, line in enumerate((
        "Prompt, transcript, tools, hooks,",
        "skills and MCP servers are files.",
        "They are re-read before every turn.",
    )):
        body.append(f5.run(line, 33, 48, 490 + 40 * i, SUB))
    # footer row: the three ways to run it
    fx = 48
    for label, color in (("API", BLUE_SOFT), ("MCode", MINT), ("local models", AMBER)):
        body.append('<circle cx="%s" cy="611" r="5" fill="%s"/>' % (num(fx + 5), color))
        body.append(m7.run(label, 21, fx + 20, 618, GREY_BLUE, MONO_TRACK))
        fx += 20 + m7.width(label, 21, MONO_TRACK) + 34
    body.append("</g>")

    # ---- edit table card ----
    cx0, cy0, cw, ch = 625, 232, 530, 360
    body.append('<g id="edit-table">')
    body.append('<rect x="%d" y="%d" width="%d" height="%d" rx="18" fill="%s" stroke="#43638f" stroke-width="1.8"/>'
                % (cx0, cy0, cw, ch, PANEL_DARK))
    body.append(m7.run("WHAT THE MODEL CAN EDIT", 27, 655, 283, BLUE_LABEL, MONO_TRACK))
    body.append('<path d="M656 307H1124" stroke="%s" stroke-width="2"/>' % RULE_CARD)
    body.append(f7.right("FreeHand", 24, 966, 350, GREY_LABEL))
    body.append(f7.right("SmartQuick", 24, 1124, 350, WHITE_SOFT))
    body.append('<path d="M656 368H1124" stroke="%s" stroke-width="2"/>' % RULE_SOFT)
    rows = [
        ("prompt", "frozen", "editable"),
        ("tools", "frozen", "editable"),
        ("loop hooks", "frozen", "editable"),
        ("transcript", "editable", "editable"),
        ("skills, MCP", "none", "files"),
    ]
    first_center, step = 400, 37
    for i, (label, free, quick) in enumerate(rows):
        cy = first_center + step * i
        if i:
            body.append('<path d="M656 %dH1124" stroke="#1d3049" stroke-width="1.5"/>' % (cy - 19))
        body.append(f6.run(label, 28, 655, cy + 10, WHITE_SOFT))
        for word, right_x in ((free, 966), (quick, 1124)):
            minted = word in ("editable", "files")
            fill, bg = (MINT_TEXT, "#163a36") if minted else (CORAL, "#422738")
            tw = f6.width(word, 25)
            pw = tw + 30
            body.append('<rect x="%s" y="%s" width="%s" height="34" rx="8" fill="%s"/>'
                        % (num(right_x - pw), cy - 17, num(pw), bg))
            body.append(f6.run(word, 25, right_x - pw + 15, cy + 8.8, fill))
    body.append("</g>")
    body.append("</g>")

    defs = [
        '<linearGradient id="ink" x1="0" y1="0" x2="1" y2=".35"><stop stop-color="%s"/><stop offset=".54" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % (INK_0, INK_1, INK_2),
        '<radialGradient id="aura"><stop stop-color="#37589f" stop-opacity=".47"/><stop offset="1" stop-color="#334693" stop-opacity="0"/></radialGradient>',
        '<linearGradient id="enamel" x1="0" y1="0" x2=".6" y2="1"><stop stop-color="#3a66c4"/><stop offset=".6" stop-color="#243a80"/><stop offset="1" stop-color="#101e4b"/></linearGradient>',
        '<pattern id="grid" width="25" height="25" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r="1.35" fill="#4d6ea9" opacity=".65"/></pattern>',
        '<pattern id="grain" width="100" height="100" patternUnits="userSpaceOnUse"><path d="M-8 -8L108 108M-8 92L8 108M92 -8L108 8" fill="none" stroke="#bde2ff" stroke-width="34"/></pattern>',
        '<clipPath id="area"><rect width="1200" height="650" rx="24"/></clipPath>',
    ]
    defs.extend(monogram_defs())
    defs.extend(face("o5").defs() + face("o6").defs() + face("o7").defs() + face("o8").defs() + face("m7").defs())

    parts = svg_open(HEADER_W, HEADER_H, title, desc)
    parts.append("<defs>")
    parts.extend(defs)
    parts.append("</defs>")
    parts.extend(body)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# ============================================================= architecture ===

ARCH_W, ARCH_H = 1200, 592

CARD_XS = (40, 421, 802)
CARD_W, CARD_Y, CARD_H = 358, 93, 288
CARD_PAD = 26

ARCH_TITLE = "One folder. Three ways to run it."
ARCH_TITLE_1 = "One folder. "
ARCH_TITLE_2 = "Three ways to run it."

CARDS = [
    {
        "x": 40, "accent": BLUE_SOFT, "panel": "#102241", "border": "#3d6296",
        "rule": "#38536c", "icon": "cloud", "name": "API",
        "heading": ["Any OpenAI-", "compatible endpoint"],
        "sub": ["Cloud by key, or a server", "on this machine"],
        "cmd": ["python sq.py run"],
    },
    {
        "x": 421, "accent": MINT, "panel": "#0e272e", "border": "#366560",
        "rule": "#365560", "icon": "plug", "name": "MCode",
        "heading": ["Claude Code, Codex,", "MCode, Cursor"],
        "sub": ["The same .sq/ over MCP"],
        "cmd": ["python sq.py mcp"],
    },
    {
        "x": 802, "accent": AMBER, "panel": "#2a2214", "border": "#6f5a35",
        "rule": "#5d4b2d", "icon": "chip", "name": "local",
        "heading": ["Ollama, LM Studio"],
        "sub": ["The same loop, no network"],
        "cmd": ["python sq.py run", "--model ..."],
    },
]

SHARED_X, SHARED_Y, SHARED_W, SHARED_H = 40, 452, 1120, 110
SHARED_FILES = "prompt.md, transcript.json, tools/*.py, loop.py, skills/, mcp.json"
SHARED_NOTE = "Re-read before every turn. The model edits them while it works."


def icon_paths(kind: str) -> list[str]:
    """Small line icons, drawn in a local box centred on (0, 0)."""
    if kind == "cloud":
        return ['<path d="M-16 10A7 7 0 0 1 -16 -4A15 15 0 0 1 12 -3A8 8 0 0 1 16 10Z"/>']
    if kind == "plug":
        return [
            '<path d="M-6 -15V-6M6 -15V-6M-12 -6H12V0A12 12 0 0 1 -12 0ZM0 12V20"/>',
        ]
    if kind == "chip":
        return ['<path d="M-12 -12H12V12H-12ZM-5 -5H5V5H-5ZM-6 -12V-18M6 -12V-18M-6 12V18M6 12V18M-12 -6H-18M-12 6H-18M12 -6H18M12 6H18"/>']
    if kind == "folder":
        return ['<path d="M-22 -19q0 -4 4 -4h12l5 6h19q4 0 4 4v22q0 4 -4 4h-36q-4 0 -4 -4zM-22 -4h44"/>']
    raise ValueError(kind)


def icon_svg(kind: str, cx: float, cy: float, color: str, sw: str = "3.2") -> str:
    return ('<g transform="translate(%s %s)" fill="none" stroke="%s" stroke-width="%s"'
            ' stroke-linecap="round" stroke-linejoin="round">%s</g>'
            % (num(cx), num(cy), color, sw, "".join(icon_paths(kind))))


def architecture_svg() -> str:
    f7, f6, f5, m7 = (face("o7"), face("o6"), face("o5"), face("m7"))
    title = "One folder. Three ways to run it"
    desc = ("SmartQuick architecture. Three ways to run the same harness: an "
            "OpenAI-compatible API, MCode over MCP, or local models in Ollama or LM Studio. "
            "All three share one .sq/ folder that holds prompt.md, transcript.json, "
            "tools/*.py, loop.py, skills/ and mcp.json, re-read before every turn while "
            "the model edits them.")

    body: list[str] = []
    body.append('<g clip-path="url(#area)">')
    body.append('<rect width="1200" height="592" fill="#0a1426"/>')
    body.append('<ellipse cx="1010" cy="80" rx="430" ry="270" fill="url(#aura)" opacity=".5"/>')
    body.append('<rect width="1200" height="592" fill="url(#grid)" opacity=".26"/>')

    # ---- title row ----
    body.append('<g id="heading">')
    body.append(f7.run(ARCH_TITLE_1, 44, 43, 59, WHITE))
    x2 = 43 + f7.width(ARCH_TITLE_1, 44)
    body.append(f7.run(ARCH_TITLE_2, 44, x2, 59, BLUE_SOFT))
    body.append(m7.right("ARCHITECTURE", 23, 1158, 56, BLUE_SOFT, MONO_TRACK))
    body.append("</g>")

    # ---- three entry cards ----
    body.append('<g id="entry-cards">')
    for c in CARDS:
        x = c["x"]
        accent = c["accent"]
        tx = x + CARD_PAD
        body.append('<g class="entry" data-name="%s">' % c["name"])
        body.append('<rect x="%d" y="%d" width="%d" height="%d" rx="17" fill="%s" stroke="%s" stroke-width="1.7"/>'
                    % (x, CARD_Y, CARD_W, CARD_H, c["panel"], c["border"]))
        # header: icon + mono caps name + rule
        body.append(icon_svg(c["icon"], x + 36, 135 - (2 if c["icon"] == "plug" else 0), accent))
        body.append(m7.run(c["name"], 33, x + 72, 147, accent, MONO_TRACK))
        body.append('<path d="M%d 170H%d" stroke="%s" stroke-width="2"/>' % (x + 24, x + CARD_W - 24, c["rule"]))
        # heading
        for i, line in enumerate(c["heading"]):
            body.append(f7.run(line, 30, tx, 212 + 38 * i, WHITE))
        # sub
        for i, line in enumerate(c["sub"]):
            body.append(f5.run(line, 25, tx, 286 + 31 * i, GREY_BLUE))
        # command bullet (bottom aligned; a long command wraps under itself)
        cmd = c["cmd"]
        first_baseline = 357 - 28 * (len(cmd) - 1)
        body.append('<circle cx="%s" cy="%s" r="6" fill="%s"/>' % (num(x + 37), num(first_baseline - 7), accent))
        for i, line in enumerate(cmd):
            body.append(m7.run(line, 21, x + 58, first_baseline + 28 * i, accent, 0.03))
        body.append("</g>")
    body.append("</g>")

    # ---- connectors: three cards into one shared folder ----
    body.append('<g id="flow">')
    left_cx = CARDS[0]["x"] + CARD_W / 2.0
    mid_cx = CARDS[1]["x"] + CARD_W / 2.0
    right_cx = CARDS[2]["x"] + CARD_W / 2.0
    body.append('<path d="M%s 381V403Q%s 417 %s 417H577Q%s 417 %s 440" fill="none" stroke="%s" stroke-width="3.1" stroke-linecap="round" stroke-linejoin="round"/>'
                % (num(left_cx), num(left_cx), num(left_cx + 14), num(mid_cx), num(mid_cx), BLUE_SOFT))
    body.append('<path d="M%s 381V403Q%s 417 %s 417H623Q%s 417 %s 440" fill="none" stroke="%s" stroke-width="3.1" stroke-linecap="round" stroke-linejoin="round"/>'
                % (num(right_cx), num(right_cx), num(right_cx - 14), num(mid_cx), num(mid_cx), AMBER))
    body.append('<path d="M%s 381V440" fill="none" stroke="%s" stroke-width="3.1" stroke-linecap="round"/>'
                % (num(mid_cx), MINT))
    body.append('<path d="M589 428L600 441L611 428" fill="none" stroke="%s" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>' % GREY_BLUE)
    for cx, color in ((left_cx, BLUE_SOFT), (mid_cx, MINT), (right_cx, AMBER)):
        body.append('<circle cx="%s" cy="381" r="6" fill="%s"/>' % (num(cx), color))
    body.append("</g>")

    # ---- shared folder card ----
    body.append('<g id="shared-sq">')
    body.append('<rect x="%d" y="%d" width="%d" height="%d" rx="17" fill="#152846" stroke="#42638d" stroke-width="1.7"/>'
                % (SHARED_X, SHARED_Y, SHARED_W, SHARED_H))
    body.append(icon_svg("folder", 96, 505, BLUE_SOFT, "3.2"))
    body.append(m7.run(".sq/", 38, 137, 517, WHITE, MONO_TRACK))
    body.append('<path d="M268 472V542" stroke="#476187" stroke-width="2"/>')
    body.append(f6.run(SHARED_FILES, 28, 298, 499, WHITE))
    body.append(f5.run(SHARED_NOTE, 27, 298, 537, GREY_BLUE))
    body.append("</g>")
    body.append("</g>")

    defs = [
        '<radialGradient id="aura"><stop stop-color="#37589f" stop-opacity=".47"/><stop offset="1" stop-color="#334693" stop-opacity="0"/></radialGradient>',
        '<pattern id="grid" width="25" height="25" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" r="1.35" fill="#4d6ea9" opacity=".65"/></pattern>',
        '<clipPath id="area"><rect width="1200" height="592" rx="22"/></clipPath>',
    ]
    defs.extend(face("o5").defs() + face("o6").defs() + face("o7").defs() + face("m7").defs())

    parts = svg_open(ARCH_W, ARCH_H, title, desc)
    parts.append("<defs>")
    parts.extend(defs)
    parts.append("</defs>")
    parts.extend(body)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# ==================================================================== main ===


def check(path: Path, text: str) -> str:
    data = text.encode("utf-8")
    if "<text" in text:
        raise SystemExit("%s contains a <text> element" % path.name)
    if "font-family" in text or "font-face" in text:
        raise SystemExit("%s references a font" % path.name)
    if "http://" in text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace('xmlns:xlink="http://www.w3.org/1999/xlink"', "") or "https://" in text:
        raise SystemExit("%s contains an external reference" % path.name)
    if "<script" in text:
        raise SystemExit("%s contains a script" % path.name)
    if len(data) > 250 * 1024:
        raise SystemExit("%s is %d bytes, over the 250 KB budget" % (path.name, len(data)))
    return "%s: %d bytes" % (path.name, len(data))


def main() -> int:
    results = load_results()
    header = header_svg(results)
    arch = architecture_svg()
    OUT_HEADER.write_bytes(header.encode("utf-8"))
    OUT_ARCH.write_bytes(arch.encode("utf-8"))
    print(check(OUT_HEADER, header))
    print(check(OUT_ARCH, arch))
    stats = stat_specs(results)
    print("header stats: %s" % "; ".join(
        "%s %s" % (s["value"], s["label"]) for s in stats))
    return 0


if __name__ == "__main__":
    sys.exit(main())
