"""Toy model of late binding for SmartQuick (standard library only).

Three arms compete on one task:

A  frozen harness: the model must recognise the hidden mode itself (probability c);
B  preset-first: the model recognises the mode (c) but may still follow a frozen
   preset (probability a); when it does not recognise the mode it follows the preset
   and succeeds with probability p;
C  late-bound: the model recognises the mode (c) or, failing that, writes the
   structure itself (success p_m); in either case it fails if it breaks its own
   state (probability b).

Run 'python model/sq_model.py' to print the two thresholds and write
'model/sim.svg'.
"""

from __future__ import annotations

import random
from pathlib import Path

PARAMS = {"p": 0.6, "a": 0.3, "p_m": 0.7, "b": 0.1, "delta": 0.15, "lam": 0.25}
K_MODES = 4


def success(c, p, a, p_m, b):
    """Closed-form success probability of the three arms."""
    return {
        "A": c,
        "B": c * (1 - a) + (1 - c) * p,
        "C": (c + (1 - c) * p_m) * (1 - b),
    }


def b_beats_a_threshold(p, a):
    """B beats A exactly when c is below this value."""
    return p / (p + a)


def c_beats_a_threshold(c, p_m):
    """C beats A exactly when b is below this value."""
    return (1 - c) * p_m / (c + (1 - c) * p_m)


def cost(c, delta, lam):
    """Relative cost of the three arms."""
    return {"A": 1.0, "B": 1.0 + delta, "C": 1.0 + lam * (1 - c)}


def c_crossing_threshold(p_m, b):
    """Value of c at which C beats A flips for the given b."""
    return p_m * (1 - b) / (p_m + b - b * p_m)


def simulate(c, p, a, p_m, b, n=20000, seed=1):
    """Monte Carlo estimate of the three success probabilities."""
    rng = random.Random(seed)
    wins = {"A": 0, "B": 0, "C": 0}
    for _ in range(n):
        rng.randrange(K_MODES)  # the hidden mode; modes are symmetric, so it does not change the odds
        recognises = rng.random() < c
        preset_fits = rng.random() < p

        # A: only the model's own recognition counts.
        if recognises:
            wins["A"] += 1

        # B: once the mode is recognised, deferring to the frozen preset fails;
        # the preset's own fit p only helps when the mode is not recognised.
        if recognises:
            if rng.random() >= a:
                wins["B"] += 1
        elif preset_fits:
            wins["B"] += 1

        # C: late binding succeeds by recognition or by writing the structure,
        # unless the model breaks its own state.
        works = recognises or rng.random() < p_m
        if works and rng.random() >= b:
            wins["C"] += 1
    return {arm: wins[arm] / n for arm in ("A", "B", "C")}


WIDTH, HEIGHT = 720, 460
LEFT, RIGHT, TOP, BOTTOM = 78, 30, 54, 64
COLORS = {"A": "#64748b", "B": "#d97706", "C": "#0f766e"}
ARM_NAMES = {
    "A": "A  frozen harness",
    "B": "B  preset-first",
    "C": "C  late-bound",
}


def _fmt(value):
    return f"{value:.2f}"


def _point(c, v):
    plot_w = WIDTH - LEFT - RIGHT
    plot_h = HEIGHT - TOP - BOTTOM
    return LEFT + c * plot_w, TOP + (1 - v) * plot_h


def render_svg(params=None, samples=101):
    """Return the success-vs-c figure for A, B and C at params as SVG text."""
    prm = PARAMS if params is None else params
    p, a, p_m, b = prm["p"], prm["a"], prm["p_m"], prm["b"]
    c_b = b_beats_a_threshold(p, a)
    c_c = c_crossing_threshold(p_m, b)
    x_right, y_zero = _point(1.0, 0.0)
    _, y_top = _point(0.0, 1.0)

    el = []
    el.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" font-family="Segoe UI, Arial, sans-serif">')
    el.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>')
    el.append(f'<text x="{LEFT}" y="30" font-size="17" font-weight="600" fill="#0f172a">Success by arm against recognition probability c</text>')

    # grid and ticks
    for i in range(0, 6):
        v = i / 5
        _, gy = _point(0.0, v)
        el.append(f'<line x1="{LEFT}" y1="{gy:.1f}" x2="{x_right:.1f}" y2="{gy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        el.append(f'<text x="{LEFT - 10}" y="{gy + 4:.1f}" font-size="11" text-anchor="end" fill="#475569">{_fmt(v)}</text>')
        gx, _ = _point(v, 0.0)
        el.append(f'<text x="{gx:.1f}" y="{y_zero + 18:.1f}" font-size="11" text-anchor="middle" fill="#475569">{_fmt(v)}</text>')
    el.append(f'<path d="M {LEFT} {y_top:.1f} L {LEFT} {y_zero:.1f} L {x_right:.1f} {y_zero:.1f}" fill="none" stroke="#334155" stroke-width="1.4"/>')
    el.append(f'<text x="{(LEFT + x_right) / 2:.1f}" y="{HEIGHT - 16}" font-size="13" text-anchor="middle" fill="#0f172a">c  (probability the model recognises the hidden mode)</text>')
    el.append(f'<text x="20" y="{(y_top + y_zero) / 2:.1f}" font-size="13" text-anchor="middle" fill="#0f172a" transform="rotate(-90 20 {(y_top + y_zero) / 2:.1f})">probability of task success</text>')

    # threshold markers, labelled inside the plot near the x axis so the text stays in the canvas
    for cx, label, row in ((c_b, f"c = {cx_txt(c_b)}: B stops beating A", 0), (c_c, f"c = {cx_txt(c_c)}: C stops beating A", 1)):
        tx, _ = _point(cx, 0.0)
        el.append(f'<path d="M {tx:.1f} {y_top:.1f} L {tx:.1f} {y_zero:.1f}" fill="none" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="5 4"/>')
        el.append(f'<text x="{tx - 6:.1f}" y="{y_zero - 10 - 18 * row:.1f}" font-size="11" text-anchor="end" fill="#475569">{label}</text>')

    # curves, sampled from the closed form
    for arm in ("A", "B", "C"):
        pts = []
        for i in range(samples):
            c = i / (samples - 1)
            x, y = _point(c, success(c, p, a, p_m, b)[arm])
            pts.append(f"{'M' if i == 0 else 'L'} {x:.2f} {y:.2f}")
        el.append(f'<path d="{" ".join(pts)}" fill="none" stroke="{COLORS[arm]}" stroke-width="2.4" stroke-linejoin="round"/>')

    # legend
    for i, arm in enumerate(("A", "B", "C")):
        lx = LEFT + 12 + i * 178
        ly = y_top + 16
        el.append(f'<line x1="{lx}" y1="{ly}" x2="{lx + 26}" y2="{ly}" stroke="{COLORS[arm]}" stroke-width="2.4"/>')
        el.append(f'<text x="{lx + 32}" y="{ly + 4}" font-size="12" fill="#0f172a">{ARM_NAMES[arm]}</text>')

    el.append("</svg>")
    return "\n".join(el) + "\n"


def cx_txt(value):
    return f"{value:.3f}"


def main():
    prm = PARAMS
    t_b = b_beats_a_threshold(prm["p"], prm["a"])
    c_c = c_crossing_threshold(prm["p_m"], prm["b"])
    print(f"B beats A when c < {t_b:.4f}  (p / (p + a))")
    print(f"C beats A when b < {c_beats_a_threshold(c_c, prm['p_m']):.4f}  (c_beats_a_threshold at c = {c_c:.4f}; at PARAMS C beats A for c < {c_c:.4f})")
    out = Path(__file__).resolve().parent / "sim.svg"
    out.write_text(render_svg(prm), encoding="utf-8")
    print(f"wrote {out}")
    return out


if __name__ == "__main__":
    main()
