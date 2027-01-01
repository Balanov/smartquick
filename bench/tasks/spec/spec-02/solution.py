"""Reference solution for spec-02: write durations.py."""
from pathlib import Path

MODULE = r'''import re

UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
TERM = re.compile(r"(\d+)([dhms])")
DURATION = re.compile(r"\s*(?:\d+[dhms]\s*)+")


def parse_duration(text):
    if not isinstance(text, str) or DURATION.fullmatch(text) is None:
        raise ValueError(f"invalid duration: {text!r}")
    return sum(int(number) * UNITS[unit] for number, unit in TERM.findall(text))


def format_duration(seconds):
    if seconds < 0:
        raise ValueError("seconds must not be negative")
    if seconds == 0:
        return "0s"
    parts = []
    for unit in ("d", "h", "m", "s"):
        size = UNITS[unit]
        count, seconds = divmod(seconds, size)
        if count:
            parts.append(f"{count}{unit}")
    return " ".join(parts)


def sum_durations(texts):
    return sum(parse_duration(text) for text in texts)
'''

Path("durations.py").write_text(MODULE, encoding="utf-8", newline="\n")
