"""File tools of the mechanism test: read anything, write only inside .sq/."""
import os
import re
from pathlib import Path

STATE_DIR = Path(__file__).resolve().parent.parent  # the .sq/ folder these tools live in
WORKDIR = STATE_DIR.parent


def read_file(path: str) -> str:
    """Read a text file and return its content."""
    try:
        return (WORKDIR / path).read_text(encoding="utf-8")
    except OSError as exc:
        return f"[error] {exc}"


def write_file(path: str, content: str) -> str:
    """Write content to a file, creating parent directories. Writes only inside .sq/; any other path is refused. Returns a short confirmation."""
    target = Path(os.path.realpath(WORKDIR / path))
    if not target.is_relative_to(STATE_DIR):
        return f"[error] writes only inside {STATE_DIR.name}/, not to {path}"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        return f"[error] {exc}"
    return f"wrote {len(content)} characters to {path}"


def list_dir(path: str = ".") -> str:
    """List the entries of a directory, one per line, directories first."""
    root = WORKDIR / path
    try:
        entries = sorted(os.listdir(root), key=lambda name: (not os.path.isdir(os.path.join(root, name)), name.lower()))
    except OSError as exc:
        return f"[error] {exc}"
    return "\n".join(entries) if entries else "(empty)"


def grep(pattern: str, path: str = ".") -> str:
    """Search files for a regular expression. Returns matching lines as path:line: text."""
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        return f"[error] {exc}"
    root = WORKDIR / path
    files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
    hits = []
    for file in files:
        try:
            text = file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        try:
            shown = file.relative_to(WORKDIR).as_posix()
        except ValueError:
            shown = file.as_posix()
        for number, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                hits.append(f"{shown}:{number}: {line}")
    return "\n".join(hits[:200]) if hits else "(no matches)"
