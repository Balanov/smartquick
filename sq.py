#!/usr/bin/env python3
"""SmartQuick (SQ): the harness is a file.

One file, standard library only. The session lives in .sq/ as plain files that
are re-read before every turn, so the model can rewrite its own harness while
it works: prompt.md, transcript.json, tools/*.py, loop.py.

    python sq.py run "fix the failing test" --model qwen3:14b
    python sq.py mcp                 # the same .sq/ for Claude Code, Codex, MCode, Cursor
    python sq.py extend               # add the skill and MCP tools; --profile imports an agent profile
    python sq.py selftest             # run the unit tests that ship next to sq.py
    python sq.py trace .sq/journal.jsonl -o trace.html
    python sq.py doctor

No sandbox: commands run with your permissions. See README.md.
"""
from __future__ import annotations

import argparse
import atexit
import copy
import difflib
import hashlib
import http.client
import importlib.util
import inspect
import json
import os
import platform
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import types
import typing
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "0.1.0"
STATE_DIR = ".sq"
NOTE = "[sq]"
HOOKS = ("before_turn", "after_tool", "should_stop", "meter")
MCP_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_CONFIG = {
    "model": "",
    "base_url": "http://127.0.0.1:11434/v1",
    "api_key_env": "",
    "max_turns": 20,
    "max_seconds": 1800,
    "stream": True,
    "prices": {},
    "extra": {},
}

DEFAULT_PROMPT = """You are an agent. A minimal loop sends this conversation to you, runs the tools you call and appends the results. Nothing else is decided for you: strategy, context and when to stop are yours.

Tool: bash(command, timeout).

Your harness is the folder .sq/, re-read before every turn, so you can rewrite it while you work. prompt.md is this system prompt. transcript.json is this conversation in API format; your edits are what gets sent next. Every public function in tools/*.py becomes a native tool next turn. loop.py holds the hooks before_turn, after_tool, should_stop, meter. A file that fails to load is rolled back and reported.

A meter line follows each turn. To finish, reply without a tool call and say what was produced and where."""

DEFAULT_FROZEN_PROMPT = """You are an agent. A minimal loop sends this conversation to you, runs the tools you call and appends the results. Nothing else is decided for you: strategy, context and when to stop are yours.

Tool: bash(command, timeout).

This conversation is the file .sq/transcript.json, in API format, re-read before every turn; your edits are what gets sent next. To view an image, add it to the file as an image part.

A meter line follows each turn. To finish, reply without a tool call and say what was produced and where."""

DEFAULT_BASH = '''"""The only tool you start with. It is a file like any other: edit it.

The command runs in bash when bash is installed (Git Bash on Windows); without
bash it runs in the system shell.
"""
import locale
import os
import shutil
import signal
import subprocess
import tempfile

MAX_OUTPUT = 200_000  # characters


def bash(command: str, timeout: int = 120) -> str:
    """Run a bash command in the working directory. Returns its combined stdout and stderr."""
    shell = _bash()
    script = None
    if shell and os.name == "nt":
        # Windows quoting would mangle the command, so bash reads it from a file
        handle, script = tempfile.mkstemp(suffix=".sh")
        with os.fdopen(handle, "w", encoding="utf-8", newline="\\n") as fh:
            fh.write(command)
        argv = [shell, script.replace("\\\\", "/")]  # MSYS bash drops backslashes in arguments
    elif shell:
        argv = [shell, "-c", command]
    else:
        argv = command
    extra = {"shell": not shell}
    if os.name != "nt":
        extra["start_new_session"] = True
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **extra)
    try:
        out, _ = proc.communicate(timeout=timeout)
        tail = "" if proc.returncode == 0 else "\\n[exit %d]" % proc.returncode
    except subprocess.TimeoutExpired:
        _kill(proc)
        out, _ = proc.communicate()
        tail = "\\n[timeout after %ds]" % timeout
    finally:
        if script:
            os.unlink(script)
    text = _decode(out)
    if len(text) > MAX_OUTPUT:
        text = text[:MAX_OUTPUT] + "\\n[truncated at %d characters]" % MAX_OUTPUT
    return text + tail


def _bash():
    if os.name != "nt":
        return shutil.which("bash")
    # Git Bash only: the bash.exe alias of the Windows Store starts WSL, which is another system
    candidates = []
    git = shutil.which("git")
    if git:
        candidates.append(os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "bash.exe"))
    for variable, default in (("ProgramFiles", "C:\\\\Program Files"), ("ProgramFiles(x86)", "C:\\\\Program Files (x86)")):
        candidates.append(os.path.join(os.environ.get(variable, default), "Git", "bin", "bash.exe"))
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return None


def _kill(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)


def _decode(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode(locale.getpreferredencoding(False) or "utf-8", "replace")
'''

DEFAULT_LOOP = '''"""Loop hooks. Edit freely: this file is re-imported before every turn.

state is a dict: turn, elapsed, usage {input, output, cached}, cost, context, last_tool.

Hooks you may define (all optional):
    before_turn(state) -> str | None                      note to append before the model call
    after_tool(state, name, args, result) -> str | None    note to append after a tool result
    should_stop(state) -> bool | str                      True ends the run; False continues;
                                                           a string continues with that note
    meter(state) -> str                                   the line appended after each turn
"""


def should_stop(state) -> bool | str:
    return True
'''


DEFAULT_MCP_TOOLS = '''"""MCP servers listed in .sq/mcp.json, reached through the SmartQuick client."""
import sq


def mcp_tools(server: str = "") -> str:
    """List the MCP servers in .sq/mcp.json, or the tools of one server with their parameters."""
    return sq.mcp_list(server)


def mcp_call(server: str, tool: str, arguments_json: str = "{}") -> str:
    """Call a tool of an MCP server. arguments_json is a JSON object, for example '{"url": "https://example.com"}'."""
    return sq.mcp_call(server, tool, arguments_json)
'''

DEFAULT_SKILL_TOOL = '''"""Saved skills: instructions for a kind of task, kept in .sq/skills/<name>/SKILL.md."""
import re
from pathlib import Path

SKILLS = Path(".sq") / "skills"


def skill(name: str = "", query: str = "") -> str:
    """List the saved skills with their descriptions, search them, or read one in full."""
    found = _all()
    if name:
        if name not in found:
            return f"[error] no skill named {name}. Available: {', '.join(sorted(found)) or 'none'}"
        return f"# Skill: {name}\\n\\n{_body(found[name])}"
    if query:
        needle = query.lower()
        hits = [f"{n} — {_describe(p)}" for n, p in sorted(found.items()) if needle in n.lower() or needle in _describe(p).lower() or needle in _body(p).lower()]
        return "\\n".join(hits) if hits else f"no skill matches {query!r}"
    return "\\n".join(f"{n} — {_describe(p)}" for n, p in sorted(found.items())) or "no skills saved in .sq/skills/"


def _all():
    if not SKILLS.is_dir():
        return {}
    return {p.parent.name: p for p in sorted(SKILLS.glob("*/SKILL.md"))}


def _front(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.match(r"---\\s*\\n(.*?)\\n---\\s*\\n?", text, re.S)
    return (match.group(1) if match else ""), (text[match.end():] if match else text)


def _describe(path):
    front, _ = _front(path)
    match = re.search(r"^description:\\s*(.+)$", front, re.M)
    if not match:
        return ""
    value = match.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\\"'":
        value = value[1:-1]
    return value


def _body(path):
    return _front(path)[1]
'''


# ---------------------------------------------------------------- helpers


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()


def _diff(path: str, before: str | None, after: str | None) -> str:
    lines = difflib.unified_diff((before or "").splitlines(), (after or "").splitlines(), "a/" + path, "b/" + path, lineterm="")
    text = "\n".join(lines)
    return text if len(text) <= 4000 else text[:4000] + "\n[diff truncated]"


def _short_error(exc: BaseException) -> str:
    text = " ".join(str(exc).split())[:300] or type(exc).__name__
    return f"{type(exc).__name__}: {text}"


def _safe(label: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in label)[:40] or "manual"


def _broken_path(state, turn: int, rel: str) -> Path:
    """A free name in .sq/broken/ for the attempt that failed."""
    base = state.dir / "broken" / f"{turn:04d}-{rel.replace('/', '__')}"
    path, n = base, 1
    while path.exists():
        n += 1
        path = base.with_name(f"{base.name}.{n}")
    return path


def _public_url(url: str) -> str:
    """The URL without embedded credentials, safe to write to the journal."""
    parts = urllib.parse.urlsplit(url)
    if not (parts.username or parts.password):
        return url
    host = parts.hostname or ""
    if parts.port:
        host += f":{parts.port}"
    return urllib.parse.urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment))


def _parse_args(raw) -> dict | None:
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _maybe_json(raw):
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


def _compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)[:160]


def _trace(quiet: bool, text: str) -> None:
    if not quiet:
        sys.stderr.write(text + "\n")
        sys.stderr.flush()


# ---------------------------------------------------------------- journal


class Journal:
    """Append-only trace of a run: one JSON object per line."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = self.path.open("a", encoding="utf-8")

    def write(self, type_: str, turn: int = 0, **fields) -> None:
        record = {"t": round(time.time(), 3), "type": type_, "turn": turn}
        record.update(fields)
        text = json.dumps(record, ensure_ascii=False, default=str)
        for char in ("\u2028", "\u2029", "\u0085"):  # line separators for str.splitlines(), raw in JSON: escape them
            text = text.replace(char, "\\u%04x" % ord(char))
        self.fh.write(text + "\n")
        self.fh.flush()

    def close(self) -> None:
        self.fh.close()


# ---------------------------------------------------------------- state


class State:
    """The .sq/ directory: files on disk, nothing hidden in memory except the
    last transcript the harness itself wrote (used to roll back broken edits)."""

    def __init__(self, workdir):
        self.workdir = Path(workdir).resolve()
        self.dir = self.workdir / STATE_DIR
        self.good: list | None = None

    def path(self, name: str) -> Path:
        return self.dir / name

    def init(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        for sub in ("tools", "checkpoints", "broken"):
            (self.dir / sub).mkdir(exist_ok=True)
        for stale in (self.dir / "__pycache__", self.dir / "tools" / "__pycache__"):
            shutil.rmtree(stale, ignore_errors=True)
        self._seed("prompt.md", DEFAULT_PROMPT)
        self._seed("tools/bash.py", DEFAULT_BASH)
        self._seed("loop.py", DEFAULT_LOOP)
        self._seed("config.json", json.dumps(DEFAULT_CONFIG, indent=2) + "\n")

    def _seed(self, name: str, content: str) -> None:
        path = self.path(name)
        if not path.exists():
            _write(path, content)

    # transcript

    def load_transcript(self) -> list | None:
        try:
            data = json.loads(self.path("transcript.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, list) else None

    def save_transcript(self, messages: list) -> None:
        lines = [json.dumps(m, ensure_ascii=False, default=str) for m in messages]
        _write(self.path("transcript.json"), "[\n" + ",\n".join(lines) + "\n]\n")
        self.good = copy.deepcopy(messages)

    @staticmethod
    def validate_transcript(messages, final: bool = False) -> str | None:
        """Structure check. With final=True every tool call must have its result,
        which is what the model API requires before a request."""
        if not isinstance(messages, list):
            return "transcript is not a list"
        pending: set[str] = set()
        for i, m in enumerate(messages):
            if not isinstance(m, dict) or not isinstance(m.get("role"), str):
                return f"message {i} has no role"
            role = m["role"]
            if role == "assistant":
                for call in m.get("tool_calls") or []:
                    cid = call.get("id") if isinstance(call, dict) else None
                    if not isinstance(cid, str):
                        return f"message {i}: tool call without id"
                    pending.add(cid)
            elif role == "tool":
                cid = m.get("tool_call_id")
                if not isinstance(cid, str) or cid not in pending:
                    return f"message {i}: tool result {cid!r} does not answer a tool call"
                pending.discard(cid)
        if final and pending:
            return "tool calls without results: " + ", ".join(sorted(pending))
        return None

    def load_checked(self, turn: int = 0, journal: Journal | None = None, final: bool = False) -> list:
        """The transcript as the model left it. A broken edit is rolled back to
        the last working version, kept in broken/ and reported as a note.
        A transcript that does not exist yet is empty, not broken."""
        path = self.path("transcript.json")
        if not path.exists():
            return []
        text = _read(path) or ""
        try:
            data = json.loads(text)
        except ValueError:
            problem = "not valid JSON"
        else:
            problem = "transcript is not a list" if not isinstance(data, list) else self.validate_transcript(data, final)
        if problem is None:
            return data
        broken = _broken_path(self, turn, "transcript.json")
        _write(broken, text)
        if self.good is not None and self.validate_transcript(self.good, final) is None:
            messages = list(self.good)
            outcome = "rolled back to the last working version"
        else:
            messages = []
            outcome = "started a new transcript"
            last = self.last_checkpoint()
            source = self.dir / "checkpoints" / f"{last:04d}" / "transcript.json"
            if last and source.exists():
                try:
                    restored = json.loads(source.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    restored = None
                if isinstance(restored, list) and self.validate_transcript(restored, final) is None:
                    messages = restored
                    outcome = f"restored checkpoint {last:04d}"
        note = f"{NOTE} transcript.json was invalid ({problem}); {outcome}. The broken file is in {STATE_DIR}/broken/{broken.name}"
        messages.append({"role": "user", "content": note})
        self.save_transcript(messages)
        if journal is not None:
            journal.write("note", turn, text=note)
            journal.write("edit", turn, path="transcript.json", kind="transcript", action="broken", diff="", content="", delta=0)
        return messages

    def accept(self, messages: list, journal: Journal | None = None, turn: int = 0) -> None:
        """The model edited its own transcript and the edit is valid: record it
        and take it as the new baseline."""
        if journal is not None and self.good is not None and messages != self.good:
            size = len(json.dumps(messages, ensure_ascii=False, default=str))
            delta = size - len(json.dumps(self.good, ensure_ascii=False, default=str))
            journal.write("edit", turn, path="transcript.json", kind="transcript", action="changed", diff="", content="", delta=delta)
        self.good = copy.deepcopy(messages)

    def append(self, message: dict, journal: Journal | None = None, turn: int = 0, ensure: dict | None = None) -> None:
        """Append a message. ensure is a message that has to be there first: the
        assistant message a tool result answers. If the model removed it from
        the transcript (a reset, a compaction), it is put back, so what the
        loop writes is always a valid transcript."""
        messages = self.load_checked(turn, journal)
        self.accept(messages, journal, turn)
        if ensure is not None:
            issued = {
                call.get("id")
                for m in messages
                if isinstance(m, dict) and m.get("role") == "assistant"
                for call in (m.get("tool_calls") or [])
                if isinstance(call, dict)
            }
            if message.get("tool_call_id") not in issued:
                messages.append(ensure)
        messages.append(message)
        self.save_transcript(messages)

    # checkpoints

    def checkpoint(self, turn: int, label: str = "") -> Path:
        name = f"{turn:04d}" if not label else f"m-{int(time.time())}-{_safe(label)}"
        dest = self.dir / "checkpoints" / name
        dest.mkdir(parents=True, exist_ok=True)
        for file in ("prompt.md", "transcript.json", "loop.py"):
            src = self.path(file)
            if src.exists():
                shutil.copy2(src, dest / file)
        tools = self.path("tools")
        if tools.is_dir():
            shutil.copytree(tools, dest / "tools", dirs_exist_ok=True)
        return dest

    def last_checkpoint(self) -> int:
        names = sorted(p.name for p in (self.dir / "checkpoints").glob("[0-9][0-9][0-9][0-9]") if p.is_dir())
        return int(names[-1]) if names else 0

    def latest_checkpoint(self) -> str:
        """Name of the most recent checkpoint directory, numbered or manual."""
        pattern = r"[0-9]{4}|m-[0-9]+-[A-Za-z0-9_-]+"
        found = [p for p in (self.dir / "checkpoints").iterdir() if p.is_dir() and re.fullmatch(pattern, p.name)]
        newest = max(found, key=lambda p: (p.stat().st_mtime, p.name), default=None)
        return newest.name if newest else ""

    def rollback(self, target) -> str:
        name = f"{target:04d}" if isinstance(target, int) else str(target)
        if not re.fullmatch(r"[0-9]{4}|m-[0-9]+-[A-Za-z0-9_-]+", name):
            raise ValueError(f"not a checkpoint name: {name}")
        src = self.dir / "checkpoints" / name
        if not src.is_dir():
            raise FileNotFoundError(f"no checkpoint {name}")
        for file in ("prompt.md", "transcript.json", "loop.py"):
            if (src / file).exists():
                shutil.copy2(src / file, self.path(file))
        tools = self.path("tools")
        if tools.is_dir():
            shutil.rmtree(tools)
        if (src / "tools").is_dir():
            shutil.copytree(src / "tools", tools)
        self.good = None
        return name


def load_config(state: State, opts: dict) -> dict:
    try:
        stored = json.loads(state.path("config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stored = {}
    cfg = dict(DEFAULT_CONFIG)
    if isinstance(stored, dict):
        cfg.update({k: v for k, v in stored.items() if v not in (None, "")})
    for key in DEFAULT_CONFIG:
        value = opts.get(key)
        if value not in (None, ""):
            cfg[key] = value
    for key in ("model", "base_url", "api_key_env"):
        if not isinstance(cfg.get(key), str):
            cfg[key] = ""
    try:
        cfg["max_turns"] = max(1, int(cfg["max_turns"]))
    except (TypeError, ValueError):
        cfg["max_turns"] = DEFAULT_CONFIG["max_turns"]
    try:
        cfg["max_seconds"] = max(1.0, float(cfg["max_seconds"]))
    except (TypeError, ValueError):
        cfg["max_seconds"] = DEFAULT_CONFIG["max_seconds"]
    if not isinstance(cfg.get("stream"), bool):
        cfg["stream"] = bool(cfg.get("stream"))
    if not isinstance(cfg.get("prices"), dict):
        cfg["prices"] = {}
    if not isinstance(cfg.get("extra"), dict):
        cfg["extra"] = {}
    _write(state.path("config.json"), json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
    return cfg


# ---------------------------------------------------------------- harness


class Tool:
    def __init__(self, name: str, fn, schema: dict, source: str):
        self.name = name
        self.fn = fn
        self.schema = schema
        self.source = source


class Harness:
    """What the model gets to work with: prompt, native tools and loop hooks,
    all loaded from files. files maps a relative path to the text of its last
    working version."""

    def __init__(self, prompt: str, tools: dict, hooks: dict, files: dict):
        self.prompt = prompt
        self.tools = tools
        self.hooks = hooks
        self.files = files
        self.sources = {path: _sha(text) for path, text in files.items()}
        self.errors: list[str] = []

    def call(self, name: str, *args, default=None):
        """Run a hook. A hook that raises is reported and replaced by the default:
        code written by the model must not stop the loop."""
        hook = self.hooks.get(name)
        if hook is None:
            return default
        try:
            return hook(*args)
        except KeyboardInterrupt:
            raise
        except BaseException as exc:  # SystemExit from model-written code must not stop the loop
            self.errors.append(f"{NOTE} hook {name} failed ({_short_error(exc)}); the default was used")
            return default


def _json_type(tp) -> dict:
    origin = typing.get_origin(tp)
    args = typing.get_args(tp)
    if origin is typing.Union or origin is types.UnionType:
        real = [a for a in args if a is not type(None)]
        return _json_type(real[0]) if len(real) == 1 else {}
    if origin is typing.Literal:
        return {"type": "string", "enum": [str(a) for a in args]}
    if origin in (list, set, tuple):
        return {"type": "array", "items": _json_type(args[0]) if args else {}}
    if origin is dict or tp is dict:
        return {"type": "object"}
    if tp is bool:
        return {"type": "boolean"}
    if tp is int:
        return {"type": "integer"}
    if tp is float:
        return {"type": "number"}
    if tp is str:
        return {"type": "string"}
    return {}


def tool_schema(fn) -> dict:
    hints = typing.get_type_hints(fn)
    properties, required = {}, []
    for name, param in inspect.signature(fn).parameters.items():
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        properties[name] = _json_type(hints.get(name, str))
        if param.default is param.empty:
            required.append(name)
    return {
        "type": "function",
        "function": {
            "name": fn.__name__,
            "description": inspect.getdoc(fn) or "",
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


def _import_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # keep .sq/ free of __pycache__
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


def _tools_from(path: Path) -> list:
    module = _import_module("sq_tool_" + path.stem, path)
    found = [
        Tool(name, fn, tool_schema(fn), path.name)
        for name, fn in vars(module).items()
        if not name.startswith("_") and inspect.isfunction(fn) and fn.__module__ == module.__name__
    ]
    return sorted(found, key=lambda tool: tool.name)


def _quarantine(state: State, path: Path, kind: str, previous, journal, turn: int, notes: list, exc: BaseException) -> str | None:
    """A file failed to load. Keep the broken attempt, put the last working
    version back on disk, tell the model. Returns that version (None if the
    file is gone)."""
    rel = path.relative_to(state.dir).as_posix()
    text = _read(path) or ""
    broken = _broken_path(state, turn, rel)
    _write(broken, text)
    old = previous.files.get(rel) if previous else None
    if old is not None:
        _write(path, old)
        outcome = "rolled back to the last working version"
    elif rel == "loop.py":
        old = DEFAULT_LOOP
        _write(path, old)
        outcome = "restored the default"
    elif rel == "tools/bash.py":
        old = DEFAULT_BASH
        _write(path, old)
        outcome = "restored the default"
    else:
        path.unlink(missing_ok=True)
        outcome = "the file was removed"
    notes.append(f"{NOTE} {rel} failed to load ({_short_error(exc)}); {outcome}. The broken file is in {STATE_DIR}/broken/{broken.name}")
    if journal is not None:
        journal.write("edit", turn, path=rel, kind=kind, action="broken", diff=_diff(rel, old, text), content=text[:8000])
    return old


def _extensions_note(state: State) -> str:
    """What the saved skills and MCP servers are; appended to the system prompt."""
    parts = []
    skills = state.dir / "skills"
    if (state.dir / "tools" / "skill.py").exists() and skills.is_dir():
        count = len(list(skills.glob("*/SKILL.md")))
        if count:
            parts.append(f"{count} saved skills are in .sq/skills/: call skill() to list them, skill(query) to search, skill(name) to read one.")
    servers = mcp_config(state.dir)
    if servers and (state.dir / "tools" / "mcp.py").exists():
        parts.append(f"MCP servers in .sq/mcp.json: {', '.join(sorted(servers))}. Call mcp_tools(server) for the tools of one, mcp_call(server, tool, arguments_json) to call one.")
    return ("\n\n" + " ".join(parts)) if parts else ""


def load_harness(state: State, previous: Harness | None, journal: Journal | None = None, turn: int = 0):
    """Read prompt.md, loop.py and tools/*.py from disk. Returns (harness, notes)."""
    notes: list[str] = []
    prompt = _read(state.path("prompt.md"))
    if prompt is None:
        prompt = DEFAULT_PROMPT
    files = {"prompt.md": prompt}
    prompt += _extensions_note(state)

    loop = state.path("loop.py")
    hooks: dict = {}
    text = _read(loop)
    if text is not None:
        try:
            module = _import_module("sq_loop", loop)
            hooks = {name: getattr(module, name) for name in HOOKS if callable(getattr(module, name, None))}
        except KeyboardInterrupt:
            raise
        except BaseException as exc:
            text = _quarantine(state, loop, "loop", previous, journal, turn, notes, exc)
            if text is not None:
                module = _import_module("sq_loop", loop)
                hooks = {name: getattr(module, name) for name in HOOKS if callable(getattr(module, name, None))}
        if text is not None:
            files["loop.py"] = text

    tools: dict = {}
    for path in sorted((state.dir / "tools").glob("*.py")):
        rel = "tools/" + path.name
        text = _read(path) or ""
        try:
            found = _tools_from(path)
            for tool in found:
                if tool.name in tools:
                    raise ValueError(f"tool {tool.name} is already defined by another file")
        except KeyboardInterrupt:
            raise
        except BaseException as exc:
            text = _quarantine(state, path, "tool", previous, journal, turn, notes, exc)
            if text is None:
                continue
            loaded = _tools_from(path)
            found = [tool for tool in loaded if tool.name not in tools]
            for tool in loaded:
                if tool.name in tools:
                    notes.append(f"{NOTE} tool {tool.name} in {rel} is also defined by another file and was not loaded")
        for tool in found:
            tools[tool.name] = tool
        files[rel] = text

    return Harness(prompt, tools, hooks, files), notes


# ---------------------------------------------------------------- model


class ModelError(Exception):
    def __init__(self, status: int, body: str):
        super().__init__(f"model call failed ({status}): {body[:500]}")
        self.status = status
        self.body = body


_call_counter = 0


def _assistant(content, calls: list, reasoning: str = "") -> dict:
    global _call_counter
    _call_counter += 1
    if content is not None and not isinstance(content, str):
        content = str(content)
    message = {"role": "assistant", "content": content or None}
    if reasoning:
        message["reasoning_content"] = reasoning  # a thinking provider (MiniMax-M4) wants its reasoning back in the history
    if calls:
        message["tool_calls"] = [
            {
                "id": str(call.get("id") or f"call_{_call_counter}_{i}"),
                "type": "function",
                "function": {"name": str(call.get("name") or ""), "arguments": call.get("args") if isinstance(call.get("args"), str) else json.dumps(call.get("args") or "")},
            }
            for i, call in enumerate(calls)
        ]
    return message


def _usage(raw, messages) -> dict:
    if isinstance(raw, dict) and "prompt_tokens" in raw:
        return {
            "input": int(raw.get("prompt_tokens") or 0),
            "output": int(raw.get("completion_tokens") or 0),
            "cached": int((raw.get("prompt_tokens_details") or {}).get("cached_tokens") or 0),
            "estimated": False,
        }
    return {"input": len(json.dumps(messages, ensure_ascii=False, default=str)) // 4, "output": 0, "cached": 0, "estimated": True}


def _post(url: str, payload: dict, headers: dict, messages, stream: bool, on_text):
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        response = urllib.request.urlopen(request, timeout=600)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        exc.close()
        raise ModelError(exc.code, body) from None
    except urllib.error.URLError as exc:
        raise ModelError(0, str(exc.reason)) from None
    try:
        with response:
            if not stream:
                data = json.loads(response.read().decode("utf-8"))
                choices = data.get("choices") if isinstance(data, dict) else None
                raw = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
                if not isinstance(raw, dict):
                    raise ModelError(0, "unexpected response: no choices[0].message object")
                calls = [
                    {"id": c.get("id"), "name": (c.get("function") or {}).get("name"), "args": (c.get("function") or {}).get("arguments")}
                    for c in raw.get("tool_calls") or []
                    if isinstance(c, dict)
                ]
                reasoning = raw.get("reasoning_content")
                return _assistant(raw.get("content"), calls, reasoning if isinstance(reasoning, str) else ""), _usage(data.get("usage"), messages)
            text, calls, usage, reasoning_parts = "", {}, None, []
            finished = False
            for raw_line in response:
                line = raw_line.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                chunk = line[5:].strip()
                if chunk == "[DONE]":
                    finished = True
                    break
                try:
                    data = json.loads(chunk)
                except ValueError:
                    continue
                if not isinstance(data, dict):
                    continue
                if data.get("error"):
                    raise ModelError(0, json.dumps(data["error"], ensure_ascii=False))
                if data.get("usage"):
                    usage = data["usage"]
                choices = data.get("choices")
                choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
                if choice.get("finish_reason"):
                    finished = True
                delta = choice.get("delta")
                if not isinstance(delta, dict):
                    continue
                if delta.get("content"):
                    text += delta["content"]
                    if on_text:
                        on_text(delta["content"])
                if isinstance(delta.get("reasoning_content"), str):
                    reasoning_parts.append(delta["reasoning_content"])
                for call in delta.get("tool_calls") or []:
                    if not isinstance(call, dict):
                        continue
                    slot = calls.setdefault(call.get("index", 0), {"id": "", "name": "", "args": ""})
                    if call.get("id"):
                        slot["id"] = call["id"]
                    fn = call.get("function") or {}
                    slot["name"] += fn.get("name") or ""
                    slot["args"] += fn.get("arguments") or ""
            if not finished:
                raise ModelError(0, "the model stream ended before the reply was complete")
            ordered = [calls[i] for i in sorted(calls)]
            return _assistant(text, ordered, "".join(reasoning_parts)), _usage(usage, messages)
    except ModelError:
        raise
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        raise ModelError(0, f"unexpected response: {_short_error(exc)}") from None


def call_model(cfg: dict, messages: list, tools: list, stream: bool = False, on_text=None):
    """POST {base_url}/chat/completions. Returns (assistant message, usage)."""
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    payload = dict(cfg.get("extra") or {})  # provider-specific fields; the core fields below always win
    payload["model"] = cfg["model"]
    payload["messages"] = messages
    if tools:
        payload["tools"] = tools
    if stream:
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}
    headers = {"Content-Type": "application/json"}
    key_env = cfg.get("api_key_env") or ""
    if key_env and os.environ.get(key_env):
        headers["Authorization"] = "Bearer " + os.environ[key_env]
    try:
        return _post(url, payload, headers, messages, stream, on_text)
    except ModelError as exc:
        if stream and exc.status == 400 and "stream_options" in exc.body:
            payload.pop("stream_options")
            return _post(url, payload, headers, messages, stream, on_text)
        raise


def run_tool(harness: Harness, name: str, args: dict) -> str:
    """Run a native tool. Failures come back as text, they never stop the loop."""
    tool = harness.tools.get(name)
    if tool is None:
        return f"[error] no tool named {name}. Available: {', '.join(sorted(harness.tools)) or 'none'}"
    try:
        result = tool.fn(**args)
    except KeyboardInterrupt:
        raise
    except BaseException as exc:  # SystemExit from model-written code comes back as text
        return f"[error] {_short_error(exc)}"
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)


# ---------------------------------------------------------------- the loop


def _cost(cfg: dict, totals: dict) -> float:
    price = (cfg.get("prices") or {}).get(cfg["model"]) or {}
    if not isinstance(price, dict):
        price = {}

    def number(value, default=0.0):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    p_in = number(price.get("in"))
    p_out = number(price.get("out"))
    p_cached = number(price.get("cached"), p_in)
    fresh = totals["input"] - totals["cached"]
    return (fresh * p_in + totals["cached"] * p_cached + totals["output"] * p_out) / 1_000_000


def _view(turn, started, totals, cost, context, last_tool) -> dict:
    return {
        "turn": turn,
        "elapsed": round(time.time() - started, 1),
        "usage": dict(totals),
        "cost": round(cost, 6),
        "context": context,
        "last_tool": last_tool,
    }


def _meter_line(view: dict) -> str:
    usage = view["usage"]
    cost = "$%.4f" % view["cost"]
    return (
        f"{NOTE} turn {view['turn']} | context {view['context']} tok | in {usage['input']} | "
        f"out {usage['output']} | {cost} | {int(view['elapsed'])}s"
    )


def _note(state: State, text: str, journal: Journal, turn: int) -> None:
    state.append({"role": "user", "content": text}, journal, turn)
    journal.write("note", turn, text=text)


def _record_edits(journal: Journal, turn: int, old: Harness, new: Harness) -> None:
    for path in sorted(set(old.files) | set(new.files)):
        before, after = old.files.get(path), new.files.get(path)
        if before == after:
            continue
        kind = "prompt" if path == "prompt.md" else "loop" if path == "loop.py" else "tool"
        action = "deleted" if after is None else "created" if before is None else "changed"
        journal.write("edit", turn, path=path, kind=kind, action=action, diff=_diff(path, before, after), content=(after or "")[:8000])


def _sync_prompt(state: State, freeze: bool) -> None:
    """The default prompt depends on the mode; a custom prompt is left alone."""
    path = state.path("prompt.md")
    text = _read(path)
    if freeze and text == DEFAULT_PROMPT:
        _write(path, DEFAULT_FROZEN_PROMPT)
    elif not freeze and text == DEFAULT_FROZEN_PROMPT:
        _write(path, DEFAULT_PROMPT)


def run(task: str | None, workdir, opts: dict, state_class=State) -> dict:
    """Run the loop. opts: model, base_url, api_key_env, max_turns, max_seconds,
    stream, freeze, quiet, continue, extra, prices."""
    state = state_class(workdir)
    state.init()
    cfg = load_config(state, opts)
    if not cfg["model"]:
        raise SystemExit("no model: pass --model, or set it in .sq/config.json (sq.py doctor lists local models)")
    key_env = cfg.get("api_key_env") or ""
    if key_env and not os.environ.get(key_env):
        raise SystemExit(f"environment variable {key_env} is not set")
    freeze = bool(opts.get("freeze"))
    quiet = bool(opts.get("quiet"))
    _sync_prompt(state, freeze)

    journal = Journal(state.path("journal.jsonl"))
    started = time.time()
    totals = {"input": 0, "output": 0, "cached": 0}
    cost, context, elapsed = 0.0, 0, 0.0
    last_tool = None
    answer = ""
    reason = "max_turns"
    turn = 0
    previous_cwd = os.getcwd()
    os.chdir(state.workdir)
    try:
        messages = state.load_checked(0, journal, final=True)
        if task is not None:
            if not opts.get("continue"):
                messages = []
            messages.append({"role": "user", "content": task})
            state.save_transcript(messages)
        elif not messages:
            raise SystemExit("nothing to do: pass a task, or --continue to resume the transcript")
        journal.write(
            "start", 0, task=task or "", model=cfg["model"], base_url=_public_url(cfg["base_url"]), version=VERSION,
            python=platform.python_version(), platform=sys.platform, freeze=freeze,
        )
        checkpoint_no = state.last_checkpoint()

        def reload_harness(previous):
            new, notes = load_harness(state, previous, journal, turn)
            for note in notes:
                _note(state, note, journal, turn)
            return new

        def hook(name, *args, default=None):
            result = harness.call(name, *args, default=default)
            for error in harness.errors:
                _note(state, error, journal, turn)
            harness.errors.clear()
            return result

        harness = reload_harness(None) if freeze else None

        while turn < int(cfg["max_turns"]):
            if time.time() - started > float(cfg["max_seconds"]):
                reason = "max_seconds"
                break
            turn += 1
            if not freeze:
                harness = reload_harness(harness)
            view = _view(turn, started, totals, cost, context, last_tool)
            note = hook("before_turn", view)
            if note:
                _note(state, f"{NOTE} {note}", journal, turn)
            if not freeze:
                harness = reload_harness(harness)

            messages = state.load_checked(turn, journal, final=True)
            state.accept(messages, journal, turn)
            request = [{"role": "system", "content": harness.prompt}] + messages
            journal.write(
                "turn", turn, tools=sorted(harness.tools), prompt_sha=harness.sources.get("prompt.md", "")[:8],
                context_chars=len(json.dumps(request, ensure_ascii=False, default=str)),
            )

            streamed = []

            def emit(chunk):
                streamed.append(chunk)
                if not quiet:
                    sys.stdout.write(chunk)
                    sys.stdout.flush()

            t0 = time.time()
            try:
                message, usage = call_model(cfg, request, [tool.schema for tool in harness.tools.values()], stream=bool(cfg["stream"]), on_text=emit)
            except Exception as exc:  # any transport or shape failure ends the run as api_error
                journal.write("note", turn, text=f"{NOTE} {exc}")
                _trace(quiet, f"{NOTE} {exc}")
                reason = "api_error"
                break
            if streamed and not quiet:
                sys.stdout.write("\n")
                sys.stdout.flush()
            for key in totals:
                totals[key] += int(usage.get(key) or 0)
            context = int(usage.get("input") or 0) + int(usage.get("output") or 0)
            cost = _cost(cfg, totals)
            state.append(message, journal, turn)
            calls = message.get("tool_calls") or []
            journal.write(
                "model", turn, content=message.get("content") or "",
                tool_calls=[{"name": c["function"]["name"], "args": _maybe_json(c["function"].get("arguments"))} for c in calls],
                usage=usage, latency_ms=int((time.time() - t0) * 1000), stream=bool(cfg["stream"]),
            )

            if not calls:
                verdict = hook("should_stop", _view(turn, started, totals, cost, context, last_tool), default=True)
                if verdict is True or (not isinstance(verdict, (bool, str)) and bool(verdict)):
                    reason = "stop"
                    answer = message.get("content") or ""
                    break
                if isinstance(verdict, str):
                    _note(state, f"{NOTE} {verdict}", journal, turn)

            for call in calls:
                name = call["function"]["name"]
                raw = call["function"].get("arguments") or "{}"
                args = _parse_args(raw)
                t1 = time.time()
                out = f"[error] arguments are not valid JSON: {raw[:200]}" if args is None else run_tool(harness, name, args)
                _trace(quiet, f"  {name}({_compact(args if args is not None else raw)})")
                state.append({"role": "tool", "tool_call_id": call["id"], "content": out}, journal, turn, ensure=message)
                journal.write(
                    "tool", turn, name=name, args=args if args is not None else raw, result=out[:4000],
                    truncated=len(out) > 4000, ms=int((time.time() - t1) * 1000), error=out.startswith("[error]"),
                )
                last_tool = {"name": name, "args": args, "result": out}
                note = hook("after_tool", _view(turn, started, totals, cost, context, last_tool), name, args, out)
                if note:
                    _note(state, f"{NOTE} {note}", journal, turn)

            view = _view(turn, started, totals, cost, context, last_tool)
            line = hook("meter", view, default=_meter_line(view))
            if line is not None and not isinstance(line, str):
                line = str(line)
            if line:
                state.append({"role": "user", "content": line}, journal, turn)
            meter = {
                "turn": turn, "context": context, "input": totals["input"], "output": totals["output"], "cached": totals["cached"],
                "cost": round(cost, 6), "elapsed_s": round(time.time() - started, 1), "line": line,
            }
            _write(state.path("meter.json"), json.dumps(meter, ensure_ascii=False) + "\n")
            journal.write("meter", turn, **{key: value for key, value in meter.items() if key != "turn"})

            if not freeze:
                new_harness = reload_harness(harness)
                _record_edits(journal, turn, harness, new_harness)
                harness = new_harness
            state.accept(state.load_checked(turn, journal, final=True), journal, turn)
            checkpoint_no += 1
            state.checkpoint(checkpoint_no)
            journal.write("checkpoint", turn, dir=f"checkpoints/{checkpoint_no:04d}")
    except BaseException:
        reason = "error"
        raise
    finally:
        elapsed = round(time.time() - started, 1)
        journal.write("end", turn, reason=reason, turns=turn, elapsed_s=elapsed)
        journal.close()
        os.chdir(previous_cwd)
    return {"reason": reason, "turns": turn, "usage": totals, "cost": cost, "elapsed_s": elapsed, "answer": answer}


# ---------------------------------------------------------------- MCP bridge


SQ_TOOLS = [
    {"name": "sq_state", "description": "Show the SmartQuick harness: files in .sq/ with sizes, native tools, hooks and the last meter line.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "sq_read", "description": "Read a file of the harness: prompt.md, loop.py, tools/*.py, notes/*.md, transcript.json, meter.json, or the tail of journal.jsonl.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "sq_write", "description": "Write a file of the harness (prompt.md, loop.py, tools/*.py, notes/*.md) and reload it. Every public function in tools/*.py becomes a native tool. A file that fails to load is rolled back and the error is returned.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}},
    {"name": "sq_check", "description": "Reload the harness and report files that fail to load.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "sq_checkpoint", "description": "Snapshot the harness now (prompt, loop, tools, transcript).", "inputSchema": {"type": "object", "properties": {"label": {"type": "string"}}}},
    {"name": "sq_rollback", "description": "Restore a checkpoint by name (for example 0003) or the latest one.", "inputSchema": {"type": "object", "properties": {"turn": {"type": "string"}}}},
    {"name": "sq_call", "description": "Call any native tool of the harness by name with a JSON object of arguments.", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "arguments_json": {"type": "string"}}, "required": ["name", "arguments_json"]}},
    {"name": "sq_meter", "description": "The meter of the last loop session: turn, context, tokens, cost, time.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "sq_reload", "description": "Run the unit tests of sq.py and, if they pass, reload this server from the code on disk. Use it after editing sq.py itself. If the tests fail, the running harness stays as it is.", "inputSchema": {"type": "object", "properties": {}}},
]

RESOURCES = [
    ("sq://prompt", "prompt.md", "text/markdown", "The system prompt of the loop"),
    ("sq://loop", "loop.py", "text/x-python", "Loop hooks"),
    ("sq://meter", "meter.json", "application/json", "Meter of the last loop session"),
    ("sq://journal", "journal.jsonl", "application/x-ndjson", "Last 50 journal lines"),
    ("sq://tools", "", "application/json", "Native tools of the harness with their schemas"),
]


def _harness_path(path: str, write: bool = False) -> str | None:
    path = (path or "").replace("\\", "/").strip()
    if path.startswith("./"):
        path = path[2:]
    if path.startswith(STATE_DIR + "/"):
        path = path[len(STATE_DIR) + 1:]
    if path in ("prompt.md", "loop.py"):
        return path
    if re.fullmatch(r"tools/[A-Za-z0-9_-]+\.py", path) or re.fullmatch(r"notes/[A-Za-z0-9_-]+\.md", path):
        return path
    if not write and path in ("transcript.json", "meter.json", "journal.jsonl"):
        return path
    return None


class MCP:
    """The same .sq/ directory, served over MCP to a subscription agent."""

    def __init__(self, workdir):
        self.state = State(workdir)
        self.state.init()
        os.chdir(self.state.workdir)
        self.started = time.time()
        self.last_tool = None
        self.pending: list[str] = []
        self.replacement = None
        self.harness, notes = load_harness(self.state, None)
        self.pending.extend(notes)
        self.signature = self._signature()

    def _signature(self) -> str:
        return _sha(json.dumps([(t.name, t.schema) for t in sorted(self.harness.tools.values(), key=lambda t: t.name)], sort_keys=True))

    def _view(self) -> dict:
        return {"turn": 0, "elapsed": round(time.time() - self.started, 1), "usage": {"input": 0, "output": 0, "cached": 0}, "cost": 0.0, "context": 0, "last_tool": self.last_tool}

    def reload(self) -> str:
        self.harness, notes = load_harness(self.state, self.harness)
        self.pending.extend(notes)
        return self._signature()

    def tools(self) -> list:
        dynamic = [
            {"name": t.name, "description": t.schema["function"]["description"], "inputSchema": t.schema["function"]["parameters"]}
            for t in self.harness.tools.values()
        ]
        return dynamic + SQ_TOOLS

    def summary(self) -> str:
        lines = [f"SmartQuick {VERSION} · {self.state.dir}"]
        for path, text in sorted(self.harness.files.items()):
            lines.append(f"  {path:24} {len(text.encode('utf-8')):>7} bytes")
        lines.append("tools: " + (", ".join(sorted(self.harness.tools)) or "none"))
        lines.append("hooks: " + (", ".join(sorted(self.harness.hooks)) or "none"))
        lines.append("meter: " + (_read(self.state.path("meter.json")) or "no loop session yet").strip())
        return "\n".join(lines)

    def resource(self, name: str) -> str:
        if name == "":
            return json.dumps([t.schema for t in self.harness.tools.values()], indent=2, ensure_ascii=False)
        text = _read(self.state.path(name))
        if text is None:
            return ""
        if name == "journal.jsonl":
            return "\n".join([line for line in text.split("\n") if line][-50:])
        return text

    def call(self, name: str, args: dict) -> tuple[str, bool]:
        """Run a tool or a built-in. Returns (text, failed)."""
        if not isinstance(args, dict):
            args = {}
        handler = getattr(self, "do_" + name, None) if name.startswith("sq_") else None
        if handler is not None:
            out = handler(args)
        elif name.startswith("sq_"):
            out = f"[error] no built-in named {name}"
        else:
            out = run_tool(self.harness, name, args)
            self.last_tool = {"name": name, "args": args, "result": out}
            note = self.harness.call("after_tool", self._view(), name, args, out)
            self.pending.extend(self.harness.errors)
            self.harness.errors.clear()
            if note:
                out += f"\n{NOTE} {note}"
        failed = out.startswith("[error]")
        if self.pending:
            out = "\n".join(self.pending) + "\n" + out
            self.pending = []
        return out, failed

    # built-ins

    def do_sq_state(self, args: dict) -> str:
        return self.summary()

    def do_sq_read(self, args: dict) -> str:
        rel = _harness_path(str(args.get("path") or ""))
        if rel is None:
            return "[error] path not allowed"
        text = self.resource(rel)
        return text if text else f"[error] {rel} is empty or missing"

    def do_sq_write(self, args: dict) -> str:
        rel = _harness_path(str(args.get("path") or ""), write=True)
        if rel is None:
            return "[error] path not allowed: write prompt.md, loop.py, tools/<name>.py or notes/<name>.md"
        content = args.get("content")
        if not isinstance(content, str):
            return "[error] content must be a string"
        _write(self.state.path(rel), content)
        self.reload()
        if self.pending:
            notes, self.pending = self.pending, []
            return "[error] " + "\n".join(notes)
        return f"ok. tools: {', '.join(sorted(self.harness.tools)) or 'none'}"

    def do_sq_check(self, args: dict) -> str:
        self.reload()
        if self.pending:
            notes, self.pending = self.pending, []
            return "\n".join(notes)
        return "ok. tools: " + (", ".join(sorted(self.harness.tools)) or "none")

    def do_sq_checkpoint(self, args: dict) -> str:
        dest = self.state.checkpoint(0, str(args.get("label") or "manual"))
        return f"checkpoint {dest.name}"

    def do_sq_rollback(self, args: dict) -> str:
        target = str(args.get("turn") or "").strip() or self.state.latest_checkpoint()
        if not target:
            return "[error] no checkpoint to restore"
        try:
            name = self.state.rollback(int(target) if target.isdigit() else target)
        except (FileNotFoundError, ValueError) as exc:
            return f"[error] {exc}"
        self.reload()
        return f"restored checkpoint {name}. tools: {', '.join(sorted(self.harness.tools)) or 'none'}"

    def do_sq_call(self, args: dict) -> str:
        inner = _parse_args(args.get("arguments_json"))
        if inner is None:
            return "[error] arguments_json must be a JSON object"
        return run_tool(self.harness, str(args.get("name") or ""), inner)

    def do_sq_meter(self, args: dict) -> str:
        return (_read(self.state.path("meter.json")) or "no loop session yet").strip()

    def do_sq_reload(self, args: dict) -> str:
        """Test the code on disk and rebuild this server from it, in place."""
        env = dict(os.environ, SQ_RELOADING="1", PYTHONIOENCODING="utf-8")  # a selftest started by a reload must not reload again
        proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "selftest"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
        try:
            stdout, stderr = proc.communicate(timeout=900)
        except subprocess.TimeoutExpired:
            _stop_group(proc)
            proc.communicate()
            return "[error] selftest timed out after 900 s; the running harness is unchanged"
        if proc.returncode != 0:
            return "[error] selftest failed; the running harness is unchanged\n" + (stdout + stderr).decode("utf-8", "replace")[-1500:]
        previous = sys.modules.get("sq")
        try:
            module = _import_module("sq", Path(__file__).resolve())
            sys.modules["sq"] = module  # tools and hooks import the new code
            replacement = module.MCP(self.state.workdir)
            version = module.VERSION
        except Exception as exc:
            if previous is not None:
                sys.modules["sq"] = previous
            return f"[error] the code on disk passed the tests but did not load ({_short_error(exc)}); the running harness is unchanged"
        _stop_mcp_clients()  # the servers started by the old code end with it
        self.replacement = replacement
        return f"selftest passed; reloaded from the code on disk (SmartQuick {version})"

    # JSON-RPC

    def handle(self, method: str, params: dict) -> dict:
        if not isinstance(params, dict):
            raise _InvalidParams("params must be an object")
        if method == "initialize":
            wanted = params.get("protocolVersion")
            return {
                "protocolVersion": wanted if wanted in MCP_VERSIONS else MCP_VERSIONS[-1],
                "capabilities": {"tools": {"listChanged": True}, "resources": {"subscribe": False, "listChanged": False}},
                "serverInfo": {"name": "smartquick", "version": VERSION},
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": self.tools()}
        if method == "tools/call":
            text, failed = self.call(str(params.get("name") or ""), params.get("arguments") or {})
            return {"content": [{"type": "text", "text": text}], "isError": failed}
        if method == "resources/list":
            return {"resources": [{"uri": u, "name": n or "tools", "mimeType": m, "description": d} for u, n, m, d in RESOURCES]}
        if method == "resources/read":
            uri = params.get("uri")
            for u, n, m, _ in RESOURCES:
                if u == uri:
                    return {"contents": [{"uri": u, "mimeType": m, "text": self.resource(n)}]}
            raise _NotFound(uri)
        raise KeyError(method)


class _InvalidParams(Exception):
    pass


class _NotFound(Exception):
    pass


def mcp_server(workdir) -> None:
    """JSON-RPC 2.0 over stdin/stdout, one JSON object per line."""
    proto = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", newline="\n")
    try:
        sys.stdout.flush()
        os.dup2(sys.stderr.fileno(), 1)  # fd 1 is stderr now: prints, os.write(1) and child processes cannot corrupt the protocol
    except (OSError, ValueError, AttributeError):
        pass
    sys.stdout = sys.stderr
    server = MCP(workdir)
    stdin = sys.stdin.buffer

    def send(obj: dict) -> None:
        proto.write(json.dumps(obj, ensure_ascii=False) + "\n")
        proto.flush()

    while True:
        raw = stdin.readline()
        if not raw:
            break
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            continue
        if not isinstance(msg, dict):
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}})
            continue
        mid = msg.get("id")
        if mid is None:
            continue  # a notification from the client
        try:
            reply = {"jsonrpc": "2.0", "id": mid, "result": server.handle(msg.get("method") or "", msg.get("params") or {})}
        except _InvalidParams as exc:
            reply = {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": str(exc)}}
        except _NotFound as exc:
            reply = {"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": f"not found: {exc}"}}
        except KeyError as exc:
            reply = {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {exc}"}}
        except Exception as exc:
            reply = {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": _short_error(exc)}}
        send(reply)
        if server.replacement is not None:
            server = server.replacement
            send({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})
            continue
        try:
            signature = server.reload()
        except Exception as exc:
            server.pending.append(f"{NOTE} reload failed ({_short_error(exc)})")
            continue
        if signature != server.signature:
            server.signature = signature
            send({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})


# ---------------------------------------------------------------- MCP client


class MCPError(Exception):
    pass


def _stop_tree(proc) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()


def _stop_group(proc) -> None:
    """Stop a child started with start_new_session=True and everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()


class MCPClient:
    """One MCP server over stdio: newline-delimited JSON-RPC, started on first use."""

    def __init__(self, name: str, spec: dict):
        self.name = name
        self.spec = spec
        self.proc = None
        self.reader = None
        self.lines: queue.Queue = queue.Queue()
        self.next_id = 0

    def start(self) -> None:
        if self.proc is not None:
            return
        spec = self.spec
        command = shutil.which(spec["command"]) or spec["command"]  # npx on Windows is npx.cmd
        try:
            proc = self.proc = subprocess.Popen(
                [command, *spec.get("args", [])],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, **(spec.get("env") or {})},
            )
        except OSError as exc:
            raise MCPError(f"cannot start {spec['command']}: {exc}") from None
        self.lines = queue.Queue()  # a restart must not read what the previous reader thread left
        self.reader = threading.Thread(target=self._read, args=(proc, self.lines), daemon=True)
        self.reader.start()
        try:
            self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "smartquick", "version": VERSION}}, 120)
            self.send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        except Exception:
            self.stop()
            raise

    def _read(self, proc, lines: queue.Queue) -> None:
        for raw in proc.stdout:
            lines.put(raw)
        lines.put(None)

    def send(self, message: dict) -> None:
        try:
            self.proc.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except (OSError, ValueError) as exc:
            raise MCPError(f"{self.name}: cannot write to the server: {exc}") from None

    def request(self, method: str, params: dict, timeout: float) -> dict:
        self.next_id += 1
        wanted = self.next_id
        self.send({"jsonrpc": "2.0", "id": wanted, "method": method, "params": params})
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise MCPError(f"{self.name}: no answer to {method} within {timeout:.0f}s")
            try:
                raw = self.lines.get(timeout=remaining)
            except queue.Empty:
                continue
            if raw is None:
                raise MCPError(f"{self.name}: the server exited")
            try:
                message = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if message.get("id") != wanted:
                continue  # a notification, or noise on stdout
            if "error" in message:
                error = message["error"]
                raise MCPError(f"{self.name}: {error.get('message', error) if isinstance(error, dict) else error}")
            return message.get("result") or {}

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        if proc is None:
            return
        for stream in (proc.stdin,):
            try:
                stream.close()
            except (OSError, ValueError):
                pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _stop_tree(proc)
            proc.wait(timeout=5)
        if self.reader is not None:
            self.reader.join(timeout=5)
        try:
            proc.stdout.close()
        except (OSError, ValueError):
            pass


MCP_CLIENTS: dict[str, MCPClient] = {}
MCP_CALL_TIMEOUT = 300.0


def _stop_mcp_clients() -> None:
    for client in list(MCP_CLIENTS.values()):
        client.stop()


atexit.register(_stop_mcp_clients)


def mcp_config(state_dir: Path) -> dict:
    """The servers of .sq/mcp.json: {name: {command, args, env?}}."""
    try:
        data = json.loads((state_dir / "mcp.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    servers = data.get("servers") if isinstance(data, dict) else None
    return servers if isinstance(servers, dict) else {}


def _mcp_client(name: str) -> MCPClient:
    servers = mcp_config(Path(STATE_DIR))
    spec = servers.get(name)
    if not isinstance(spec, dict) or not spec.get("command"):
        raise MCPError(f"no MCP server named {name!r} in {STATE_DIR}/mcp.json. Available: {', '.join(sorted(servers)) or 'none'}")
    client = MCP_CLIENTS.get(name)
    if client is None or client.spec != spec:
        if client is not None:
            client.stop()
        client = MCP_CLIENTS[name] = MCPClient(name, spec)
    client.start()
    return client


def mcp_list(name: str = "") -> str:
    """Names of the servers in .sq/mcp.json, or the tools of one server."""
    servers = mcp_config(Path(STATE_DIR))
    if not name:
        return f"servers in {STATE_DIR}/mcp.json: " + (", ".join(sorted(servers)) or "none")
    tools = _mcp_client(name).request("tools/list", {}, 120).get("tools") or []
    lines = []
    for tool in tools:
        schema = tool.get("inputSchema") or {}
        required = schema.get("required") or []
        params = ", ".join(f"{key}: {value.get('type', 'any')}{'' if key in required else '?'}" for key, value in (schema.get("properties") or {}).items())
        lines.append(f"{tool.get('name')}({params}) — {tool.get('description', '')}")
    return "\n".join(lines) if lines else f"{name} has no tools"


def mcp_call(name: str, tool: str, arguments_json: str = "{}") -> str:
    """Call a tool of an MCP server; the answer comes back as text."""
    args = _parse_args(arguments_json)
    if args is None:
        return "[error] arguments_json must be a JSON object"
    try:
        result = _mcp_client(name).request("tools/call", {"name": tool, "arguments": args}, MCP_CALL_TIMEOUT)
    except MCPError as exc:
        return f"[error] {exc}"
    parts = [item.get("text", "") if item.get("type") == "text" else f"[{item.get('type', 'other')} content omitted]" for item in result.get("content") or []]
    text = "\n".join(parts)
    return f"[error] {text}" if result.get("isError") else text


# ---------------------------------------------------------------- CLI


def trace(journal_path, out_path) -> tuple[int, int]:
    """Inline viewer/ and a journal into one standalone HTML file. Returns
    (events, unreadable lines). The journal is inserted last, so nothing in it
    can be mistaken for a placeholder."""
    viewer = Path(__file__).resolve().parent / "viewer"
    try:
        html = (viewer / "index.html").read_text(encoding="utf-8")
        css = (viewer / "viewer.css").read_text(encoding="utf-8")
        js = (viewer / "viewer.js").read_text(encoding="utf-8")
        lines = Path(journal_path).read_text(encoding="utf-8").split("\n")
    except OSError as exc:
        raise SystemExit(f"cannot read {exc.filename}: {exc.strerror}") from None
    if "DATA_JSON" not in html:
        raise SystemExit("viewer/index.html has no placeholder DATA_JSON")
    head, tail = html.split("DATA_JSON", 1)
    for marker, text in (("/*STYLES*/", css), ("/*APP*/", js)):
        if marker not in head and marker not in tail:
            raise SystemExit(f"viewer/index.html has no placeholder {marker}")
        head, tail = head.replace(marker, text, 1), tail.replace(marker, text, 1)
    events, unreadable = [], 0
    for line in lines:
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except ValueError:
            unreadable += 1
    data = json.dumps(events, ensure_ascii=False).replace("</", "<\\/")
    _write(Path(out_path), head + data + tail)
    return len(events), unreadable


def _snippet(agent: str) -> str:
    sq = str(Path(__file__).resolve())
    if agent == "claude":
        return f'claude mcp add smartquick -- python "{sq}" mcp'
    if agent == "codex":
        return f'codex mcp add smartquick -- python "{sq}" mcp'
    return json.dumps({"mcpServers": {"smartquick": {"command": "python", "args": [sq, "mcp"]}}}, indent=2)


def cmd_doctor(args) -> int:
    state = State(args.workdir)
    state.init()
    cfg = load_config(state, {"base_url": args.base_url, "model": args.model})
    harness, notes = load_harness(state, None)
    key_env = cfg.get("api_key_env") or ""
    key = os.environ.get(key_env) if key_env else ""
    print(f"SmartQuick {VERSION} · Python {platform.python_version()} · {sys.platform}")
    print(f"state: {state.dir}")
    print(f"tools: {', '.join(sorted(harness.tools)) or 'none'}")
    print(f"hooks: {', '.join(sorted(harness.hooks)) or 'none'}")
    for note in notes:
        print(note)
    print(f"model: {cfg['model'] or '(not set)'} · base_url: {_public_url(cfg['base_url'])}")
    if key_env:
        print(f"api key: {key_env} {'set' if key else 'NOT SET'}")
    url = cfg["base_url"].rstrip("/") + "/models"
    headers = {"Authorization": "Bearer " + key} if key else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
        ids = [m.get("id") for m in data.get("data") or []]
    except Exception as exc:
        print(f"cannot reach {url}: {exc}")
        return 1
    print("models: " + (", ".join(str(i) for i in ids) or "none"))
    if cfg["model"] and cfg["model"] not in ids:
        print(f"warning: model {cfg['model']} is not in the list")
    return 0


def license_name(text: str) -> str:
    """The name of a permissive license, or an empty string for anything else."""
    head = text[:8000].lower()
    marks = (
        ("MIT", (("permission is hereby granted, free of charge",),)),
        ("Apache-2.0", (("apache license",), ("version 2.0",))),
        ("BSD", (("redistribution and use in source and binary forms",),)),
        ("ISC", (("permission to use, copy, modify, and/or distribute this software",),)),
        ("CC0", (("creative commons zero", "cc0 1.0 universal"),)),
        ("Unlicense", (("this is free and unencumbered software",),)),
    )
    for name, groups in marks:
        if all(any(alternative in head for alternative in group) for group in groups):
            return name
    return ""


def cmd_extend(args) -> int:
    """Seed the skill and MCP tools. With --profile, import the skills and the
    stdio MCP servers of plugins under a permissive license, and with --own the
    profile's own skills. Nothing is ever removed."""
    state = State(args.workdir)
    state.init()
    seeded = []
    for name, content in (("mcp.py", DEFAULT_MCP_TOOLS), ("skill.py", DEFAULT_SKILL_TOOL)):
        path = state.path("tools") / name
        if not path.exists():
            _write(path, content)
            seeded.append(name)
    print("tools: " + (", ".join(seeded) + " added" if seeded else "mcp.py and skill.py already present"))
    if not args.profile:
        return 0
    profile = Path(args.profile).expanduser()
    cache = profile / "v2" / "plugin-cache" / "official"
    imported, skipped = [], []
    servers = dict(mcp_config(state.dir))
    for plugin in sorted(p for p in cache.iterdir() if p.is_dir()) if cache.is_dir() else []:
        meta_path = plugin / ".minimax-plugin" / "plugin.json"
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        except (OSError, ValueError):
            meta = {}
        name = meta.get("name") or plugin.name
        lic_path = plugin / "LICENSE"
        license = license_name(_read(lic_path) or "") if lic_path.exists() else ""
        if not license:
            skipped.append(f"{name}: no permissive LICENSE")
            continue
        for skill_md in sorted(plugin.glob("skills/*/SKILL.md")):
            target = state.dir / "skills" / f"{name}__{skill_md.parent.name}"
            imported.append(f"skill {name}__{skill_md.parent.name} ({license})")
            if not args.dry_run:
                shutil.copytree(skill_md.parent, target, dirs_exist_ok=True)
                shutil.copy2(lic_path, target / "LICENSE")
        for value in meta.get("mcpServers") or []:
            if not isinstance(value, str):
                continue
            try:
                cfg = json.loads((plugin / value).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                skipped.append(f"{name}: cannot read {value}")
                continue
            entries = cfg.get("mcpServers") if isinstance(cfg.get("mcpServers"), dict) else cfg
            for server, spec in (entries.items() if isinstance(entries, dict) else []):
                if not isinstance(spec, dict):
                    continue
                if spec.get("type", "stdio") != "stdio" or not spec.get("command"):
                    skipped.append(f"mcp {name}/{server}: not a stdio server")
                    continue
                entry = {"command": spec["command"], "args": list(spec.get("args") or [])}
                if spec.get("env"):
                    entry["env"] = spec["env"]
                servers[server] = entry
                imported.append(f"mcp {server} ({name}, {license})")
    if args.own:
        for skill_md in sorted((profile / "skills").glob("*/SKILL.md")):
            target = state.dir / "skills" / skill_md.parent.name
            imported.append(f"skill {skill_md.parent.name} (own)")
            if not args.dry_run:
                shutil.copytree(skill_md.parent, target, dirs_exist_ok=True)
    if not args.dry_run:
        _write(state.path("mcp.json"), json.dumps({"servers": servers}, indent=2, ensure_ascii=False) + "\n")
    for line in imported:
        print(("would import " if args.dry_run else "imported ") + line)
    for line in skipped:
        print("skipped " + line)
    print(f"{len(imported)} imported, {len(skipped)} skipped" + (" (dry run: nothing written)" if args.dry_run else ""))
    return 0


def cmd_selftest() -> int:
    here = Path(__file__).resolve().parent
    if not (here / "tests").is_dir():
        print("no tests directory next to sq.py")
        return 1
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=str(here)).returncode


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="sq.py", description="SmartQuick (SQ): the harness is a file.")
    parser.add_argument("--version", action="version", version=f"SmartQuick {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help="run the loop on a task")
    p.add_argument("task", nargs="?")
    p.add_argument("--workdir", default=".")
    p.add_argument("--model")
    p.add_argument("--base-url")
    p.add_argument("--api-key-env")
    p.add_argument("--max-turns", type=int)
    p.add_argument("--max-seconds", type=float)
    p.add_argument("--no-stream", action="store_true")
    p.add_argument("--freeze", action="store_true", help="early binding: load the harness once, as FreeHand does")
    p.add_argument("--continue", dest="cont", action="store_true", help="keep the existing transcript")
    p.add_argument("--quiet", action="store_true")

    p = sub.add_parser("mcp", help="serve .sq/ over MCP (stdio) to Claude Code, Codex, MCode, Cursor")
    p.add_argument("--workdir", default=".")

    p = sub.add_parser("trace", help="build a standalone HTML timeline from a journal")
    p.add_argument("journal")
    p.add_argument("-o", "--out", default="trace.html")

    p = sub.add_parser("rollback", help="restore a checkpoint (default: the latest)")
    p.add_argument("turn", nargs="?", type=int)
    p.add_argument("--workdir", default=".")

    p = sub.add_parser("doctor", help="check the state, the harness and the model endpoint")
    p.add_argument("--workdir", default=".")
    p.add_argument("--base-url")
    p.add_argument("--model")

    p = sub.add_parser("install", help="print the command that connects an MCP client to sq.py")
    p.add_argument("--agent", choices=["claude", "codex", "mcode", "cursor", "json"], default="json")

    p = sub.add_parser("extend", help="add the skill and MCP tools, optionally importing skills and MCP servers from an agent profile")
    p.add_argument("--workdir", default=".")
    p.add_argument("--profile", help="profile directory to import from, for example ~/.minimax")
    p.add_argument("--own", action="store_true", help="also import the profile's own skills (its skills/ folder)")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("selftest", help="run the unit tests that ship next to sq.py")

    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    if args.command == "run":
        opts = {
            "model": args.model, "base_url": args.base_url, "api_key_env": args.api_key_env,
            "max_turns": args.max_turns, "max_seconds": args.max_seconds,
            "stream": False if args.no_stream else None, "freeze": args.freeze, "quiet": args.quiet, "continue": args.cont,
        }
        result = run(args.task, args.workdir, opts)
        _trace(args.quiet, f"{NOTE} {result['reason']} after {result['turns']} turns · {result['elapsed_s']}s")
        return 0 if result["reason"] == "stop" else 2 if result["reason"] in ("max_turns", "max_seconds") else 1
    if args.command == "mcp":
        mcp_server(args.workdir)
        return 0
    if args.command == "trace":
        count, unreadable = trace(args.journal, args.out)
        print(f"wrote {args.out}: {count} events" + (f", {unreadable} unreadable lines skipped" if unreadable else ""))
        return 0
    if args.command == "rollback":
        state = State(args.workdir)
        target = args.turn if args.turn is not None else state.last_checkpoint()
        if not target:
            print("no checkpoint to restore")
            return 1
        try:
            print(f"restored checkpoint {state.rollback(target)}")
        except FileNotFoundError as exc:
            print(exc)
            return 1
        return 0
    if args.command == "doctor":
        return cmd_doctor(args)
    if args.command == "install":
        print(_snippet(args.agent))
        return 0
    if args.command == "extend":
        return cmd_extend(args)
    if args.command == "selftest":
        return cmd_selftest()
    return 1


if __name__ == "__main__":
    sys.modules.setdefault("sq", sys.modules[__name__])  # tools and hooks can `import sq` and reach this running module
    sys.exit(main())
