"""Reference solution for spec-03: write intervals.py."""
from pathlib import Path

MODULE = '''def _pairs(intervals):
    checked = []
    for item in intervals:
        try:
            pair = tuple(item)
        except TypeError:
            raise ValueError(f"not an interval: {item!r}") from None
        if len(pair) != 2:
            raise ValueError(f"not an interval: {item!r}")
        start, end = pair
        if isinstance(start, bool) or isinstance(end, bool):
            raise ValueError(f"bounds must be integers: {item!r}")
        if not isinstance(start, int) or not isinstance(end, int):
            raise ValueError(f"bounds must be integers: {item!r}")
        if end < start:
            raise ValueError(f"end comes before start: {item!r}")
        checked.append((start, end))
    return checked


def normalize(intervals):
    items = sorted(pair for pair in _pairs(intervals) if pair[0] < pair[1])
    merged = []
    for start, end in items:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def total_length(intervals):
    return sum(end - start for start, end in normalize(intervals))


def contains(intervals, point):
    return any(start <= point < end for start, end in normalize(intervals))


def subtract(a, b):
    remaining = normalize(a)
    for hole_start, hole_end in normalize(b):
        pieces = []
        for start, end in remaining:
            if hole_end <= start or hole_start >= end:
                pieces.append((start, end))
                continue
            if start < hole_start:
                pieces.append((start, hole_start))
            if hole_end < end:
                pieces.append((hole_end, end))
        remaining = pieces
    return remaining


def format_intervals(intervals):
    parts = [f"[{start}, {end})" for start, end in normalize(intervals)]
    return ", ".join(parts) if parts else "(empty)"
'''

Path("intervals.py").write_text(MODULE, encoding="utf-8", newline="\n")
