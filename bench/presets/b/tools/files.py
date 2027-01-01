"""File tools of the engineered arm."""
import os
import re
from pathlib import Path


def read_file(path: str) -> str:
    """Read a text file and return its content."""
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return f"[error] {exc}"


def write_file(path: str, content: str) -> str:
    """Write content to a file, creating parent directories. Returns a short confirmation."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"wrote {len(content)} characters to {path}"


def list_dir(path: str = ".") -> str:
    """List the entries of a directory, one per line, directories first."""
    try:
        entries = sorted(os.listdir(path), key=lambda name: (not os.path.isdir(os.path.join(path, name)), name.lower()))
    except OSError as exc:
        return f"[error] {exc}"
    return "\n".join(entries) if entries else "(empty)"


def grep(pattern: str, path: str = ".") -> str:
    """Search files for a regular expression. Returns matching lines as path:line: text."""
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        return f"[error] {exc}"
    root = Path(path)
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    hits = []
    for file in files:
        try:
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                hits.append(f"{file.as_posix()}:{number}: {line}")
    return "\n".join(hits[:200]) if hits else "(no matches)"
