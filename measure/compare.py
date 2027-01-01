#!/usr/bin/env python3
"""Measure SmartQuick (sq.py) against Microsoft Research FreeHand (freehand-ai).

Standard library only. Subcommands:

    python measure/compare.py size      # bytes, lines, .py files, runtime dependencies
    python measure/compare.py prefix    # o200k_base tokens of the first request (system + tools)
    python measure/compare.py startup   # Popen -> first request reaching the mock, median of 10
    python measure/compare.py overhead  # (wall - mock handler time) / 5 turns, median of 5 runs
    python measure/compare.py all       # all of the above

Flag --offline skips every network step (no PyPI, no download) and reuses an already
unpacked FreeHand wheel. Every subcommand merges its numbers into measure/results.json;
a metric that could not be measured stays null and its exact reason is recorded.

The mock server (stdlib http.server) lives in this file. It answers OpenAI Chat
Completions requests: four replies with one bash tool call "echo ok", then a final
reply "done". Every request body it receives is kept as evidence of the prefix.
"""
from __future__ import annotations

import argparse
import ast
import datetime
import hashlib
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MEASURE_DIR = Path(__file__).resolve().parent
SQ_FILE = REPO / "sq.py"
RESULTS = MEASURE_DIR / "results.json"

# Scratch directory (owned by this task): unpacked FreeHand wheel, its dependencies,
# downloaded wheels, PyPI metadata, evidence, per-run working directories.
SCRATCH = Path(os.environ.get("SMARTQUICK_MEASURE_TMP", r"F:\.tmp\smartquick"))
FH_ENV = SCRATCH / "freehand-env"           # unpacked freehand_ai wheel (measured for size)
FH_DEPS = SCRATCH / "freehand-deps"         # unpacked dependency wheels (rich, prompt_toolkit, ...)
FH_HOME = SCRATCH / "freehand-home"         # FREEHAND_HOME, cleared before each run
FH_META = SCRATCH / "pypi-freehand-ai.json" # PyPI JSON of the package (cached metadata)
WHEEL_DIR = SCRATCH                          # freehand_ai-*.whl lives here
EVIDENCE = SCRATCH / "evidence"
WORK_ROOT = SCRATCH / "work"

# Workspace rule: one request per host, spaced. Repeated PyPI fetches go through this client.
PACED_FETCH = Path(r"C:\Users\Admin\.minimax\hooks\net-pace-fetch.py")
PYPI_JSON = "https://pypi.org/pypi/freehand-ai/json"

TASK = ("Use the bash tool to run `echo ok` four times, one call after another. "
        "After the fourth result, reply with the single word: done.")
TOOL_CALL_COMMAND = "echo ok"
FINAL_REPLY = "done"
TOOL_CALL_TURNS = 4       # replies with one bash tool call
TURNS = 5                 # 4 tool-call turns + 1 final reply
STARTUP_RUNS = 10
OVERHEAD_RUNS = 5
RUN_TIMEOUT_S = 180

HARNESSES = ("smartquick", "freehand")


# --------------------------------------------------------------------------- #
# results.json state
# --------------------------------------------------------------------------- #

def new_results() -> dict:
    return {
        "measured_at": None,
        "environment": {"python": platform.python_version(), "os": platform.platform(), "tiktoken": False},
        "smartquick": {"file": "sq.py", "bytes": None, "lines_total": None, "lines_code": None, "py_files": None,
                       "runtime_dependencies": None, "static_prefix_tokens": None, "startup_ms_median": None,
                       "per_turn_overhead_ms_median": None},
        "freehand": {"version": None, "wheel": None, "wheel_sha256": None, "wheel_bytes": None,
                     "unpacked_bytes": None, "py_files": None, "lines_total": None, "lines_code": None,
                     "runtime_dependencies": None, "static_prefix_tokens": None, "startup_ms_median": None,
                     "per_turn_overhead_ms_median": None, "not_measured_reason": None},
        "ratios": {"lines": None, "bytes": None, "dependencies": None, "prefix": None, "startup": None,
                   "per_turn": None},
        "notes": [],
    }


def load_results() -> dict:
    base = new_results()
    if RESULTS.exists():
        try:
            saved = json.loads(RESULTS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        for key in ("environment", "smartquick", "freehand", "ratios"):
            if isinstance(saved.get(key), dict):
                base[key].update({k: v for k, v in saved[key].items() if k in base[key] or k == "not_measured_reason"})
        if isinstance(saved.get("notes"), list):
            base["notes"] = list(saved["notes"])
        if isinstance(saved.get("_sq_fingerprints"), dict):
            base["_sq_fingerprints"] = dict(saved["_sq_fingerprints"])
        base["measured_at"] = saved.get("measured_at")
    return base


def add_note(results: dict, note: str) -> None:
    if note not in results["notes"]:
        results["notes"].append(note)


def set_note(results: dict, prefix: str, note: str) -> None:
    """Replace the earlier note with this prefix: a rerun updates a finding instead of piling up."""
    results["notes"] = [n for n in results["notes"] if not n.startswith(prefix)]
    results["notes"].append(note)


def note_sq_fingerprint(results: dict, step: str) -> None:
    """Record which sq.py the numbers came from; the file can change between subcommands."""
    if SQ_FILE.exists():
        digest = sha256_file(SQ_FILE)[:16]
        mtime = datetime.datetime.fromtimestamp(SQ_FILE.stat().st_mtime).astimezone().isoformat(timespec="seconds")
        results["_sq_fingerprints"] = results.get("_sq_fingerprints", {})
        results["_sq_fingerprints"][step] = {"sha256_16": digest, "bytes": SQ_FILE.stat().st_size, "mtime": mtime}
        set_note(results, f"sq.py when {step} ran:",
                 f"sq.py when {step} ran: sha256 {digest}..., {SQ_FILE.stat().st_size} bytes, modified {mtime}")


def stamp(results: dict) -> None:
    results["measured_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    results["environment"] = {"python": platform.python_version(), "os": platform.platform(),
                              "tiktoken": tiktoken_encoding()[0] is not None}


def ratio(numerator, denominator):
    if numerator is None or denominator in (None, 0):
        return None
    return round(numerator / denominator, 3)


def compute_ratios(results: dict) -> None:
    sq, fh = results["smartquick"], results["freehand"]
    results["ratios"] = {
        # "lines" compares lines_total; "bytes" compares FreeHand's unpacked_bytes with sq.py's bytes.
        "lines": ratio(fh.get("lines_total"), sq.get("lines_total")),
        "bytes": ratio(fh.get("unpacked_bytes"), sq.get("bytes")),
        "dependencies": ratio(fh.get("runtime_dependencies"), sq.get("runtime_dependencies")),
        "prefix": ratio(fh.get("static_prefix_tokens"), sq.get("static_prefix_tokens")),
        "startup": ratio(fh.get("startup_ms_median"), sq.get("startup_ms_median")),
        "per_turn": ratio(fh.get("per_turn_overhead_ms_median"), sq.get("per_turn_overhead_ms_median")),
    }


def save_results(results: dict) -> None:
    compute_ratios(results)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# FreeHand wheel: metadata, download (paced, online only), unpack
# --------------------------------------------------------------------------- #

def wheel_path() -> Path | None:
    found = sorted(WHEEL_DIR.glob("freehand_ai-*.whl"))
    return found[-1] if found else None


def dist_info_dir() -> Path | None:
    found = sorted(FH_ENV.glob("freehand_ai-*.dist-info"))
    return found[-1] if found else None


def wheel_version_from_name(p: Path) -> str | None:
    # freehand_ai-0.2.2-py3-none-any.whl
    parts = p.name.split("-")
    return parts[1] if len(parts) >= 5 else None


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def paced_get(url: str, out: Path) -> None:
    """One HTTP GET through the workspace paced client (or urllib when it is not there)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    if PACED_FETCH.exists():
        proc = subprocess.run([sys.executable, str(PACED_FETCH), url, "--out", str(out)],
                              capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            raise RuntimeError(f"paced fetch failed ({proc.returncode}) for {url}: {(proc.stderr or proc.stdout)[:400]}")
        return
    import urllib.request
    with urllib.request.urlopen(url, timeout=120) as resp:  # noqa: S310 - fixed PyPI URL
        out.write_bytes(resp.read())


def fetch_and_unpack_wheel(offline: bool, log) -> str | None:
    """Online: (re)download the latest wheel and unpack it. Offline: reuse what is unpacked."""
    if offline:
        if FH_ENV.is_dir() and dist_info_dir() is not None:
            return None
        return "freehand wheel is not unpacked in " + str(FH_ENV) + " and --offline forbids downloading it"
    try:
        log("fetching " + PYPI_JSON)
        paced_get(PYPI_JSON, FH_META)
        meta = json.loads(FH_META.read_text(encoding="utf-8"))
        wheels = [u for u in meta["urls"] if u.get("packagetype") == "bdist_wheel"]
        if not wheels:
            return "PyPI metadata lists no bdist_wheel for freehand-ai"
        w = wheels[0]
        target = SCRATCH / w["filename"]
        if not (target.exists() and target.stat().st_size == w["size"]
                and sha256_file(target) == (w.get("digests") or {}).get("sha256")):
            log("downloading " + w["url"])
            paced_get(w["url"], target)
        got = sha256_file(target)
        want = (w.get("digests") or {}).get("sha256")
        if want and got != want:
            return f"wheel sha256 mismatch: got {got}, PyPI says {want}"
        if not (FH_ENV.is_dir() and dist_info_dir() is not None):
            log("unpacking " + target.name + " into " + str(FH_ENV))
            FH_ENV.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(target) as z:
                z.extractall(FH_ENV)
        return None
    except Exception as exc:  # noqa: BLE001 - the reason is recorded, the metric becomes null
        return f"could not obtain the freehand-ai wheel: {type(exc).__name__}: {exc}"


# --------------------------------------------------------------------------- #
# Static facts: FreeHand unpacked wheel and sq.py
# --------------------------------------------------------------------------- #

def line_stats(path: Path) -> tuple[int, int]:
    """(lines_total, lines_code): code = not blank and not a line whose first non-space is '#'."""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    code = sum(1 for ln in lines if ln.strip() and not ln.lstrip().startswith("#"))
    return len(lines), code


def runtime_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"), filename=str(path))
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module.split(".")[0])
    stdlib = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    return sorted(m for m in mods if m not in stdlib)


def freehand_metadata() -> dict:
    """Facts about the unpacked FreeHand wheel that need no network."""
    info: dict = {"wheel": None, "version": None, "wheel_sha256": None, "wheel_bytes": None,
                  "requires": [], "error": None}
    wheel = wheel_path()
    if wheel is not None:
        info["wheel"] = wheel.name
        info["version"] = wheel_version_from_name(wheel)
        info["wheel_sha256"] = sha256_file(wheel)
        info["wheel_bytes"] = wheel.stat().st_size
    dist = dist_info_dir()
    if dist is not None:
        name_parts = dist.name.split("-")  # freehand_ai-0.2.2.dist-info
        if info["version"] is None and len(name_parts) >= 2:
            info["version"] = name_parts[1]
        meta_file = dist / "METADATA"
        if meta_file.exists():
            for ln in meta_file.read_text(encoding="utf-8", errors="replace").splitlines():
                if ln.startswith("Requires-Dist:"):
                    spec = ln.split(":", 1)[1].strip()
                    if "extra ==" not in spec:
                        info["requires"].append(spec)
        else:
            info["error"] = "METADATA missing in " + str(dist)
    else:
        info["error"] = "freehand wheel is not unpacked under " + str(FH_ENV)
    return info


def measure_size(results: dict, offline: bool, log) -> None:
    sq, fh = results["smartquick"], results["freehand"]

    # --- SmartQuick ------------------------------------------------------- #
    if SQ_FILE.exists():
        sq["file"] = SQ_FILE.name
        sq["bytes"] = SQ_FILE.stat().st_size
        sq["lines_total"], sq["lines_code"] = line_stats(SQ_FILE)
        sq["py_files"] = 1
        imports = runtime_imports(SQ_FILE)
        sq["runtime_dependencies"] = len(imports)
        add_note(results, "SmartQuick runtime dependencies: non-stdlib imports of sq.py = "
                          + (", ".join(imports) if imports else "none (standard library only)"))
    else:
        for key in ("bytes", "lines_total", "lines_code", "py_files", "runtime_dependencies"):
            sq[key] = None
        set_note(results, "sq.py missing (size):", "sq.py was not present at " + str(SQ_FILE) + " when size ran; SmartQuick size not measured")

    # --- FreeHand --------------------------------------------------------- #
    problem = fetch_and_unpack_wheel(offline, log)
    if problem and not (FH_ENV.is_dir() and dist_info_dir() is not None):
        for key in ("version", "unpacked_bytes", "py_files", "lines_total", "lines_code", "runtime_dependencies"):
            fh[key] = None
        fh["not_measured_reason"] = problem
        set_note(results, "FreeHand size not measured:", "FreeHand size not measured: " + problem)
        return

    meta = freehand_metadata()
    fh["version"] = meta["version"]
    fh["wheel"] = meta["wheel"]
    fh["wheel_sha256"] = meta["wheel_sha256"]
    fh["wheel_bytes"] = meta["wheel_bytes"]
    if meta["error"]:
        add_note(results, "FreeHand wheel metadata problem: " + meta["error"])

    total_bytes = 0
    total_lines = total_code = py_files = 0
    for p in sorted(FH_ENV.rglob("*")):
        if "__pycache__" in p.parts:
            continue  # bytecode written by earlier runs, not part of the wheel
        if p.is_file():
            total_bytes += p.stat().st_size
            if p.suffix == ".py":
                py_files += 1
                lt, lc = line_stats(p)
                total_lines += lt
                total_code += lc
    fh["unpacked_bytes"] = total_bytes
    fh["py_files"] = py_files
    fh["lines_total"] = total_lines
    fh["lines_code"] = total_code
    fh["runtime_dependencies"] = len(meta["requires"])
    if meta["requires"]:
        add_note(results, "FreeHand runtime dependencies from wheel METADATA (Requires-Dist without markers for extras): "
                          + "; ".join(meta["requires"]))
    add_note(results, "FreeHand unpacked_bytes/py_files/lines cover every file of the unpacked wheel under "
                      + str(FH_ENV) + " (the package plus its .dist-info; web assets included); dependency wheels live "
                      "separately in " + str(FH_DEPS))
    add_note(results, "lines_code counts lines that are neither blank nor start with '#'; docstrings count as code")
    add_note(results, "ratios.lines uses lines_total; ratios.bytes uses FreeHand unpacked_bytes against sq.py bytes")
    fh["not_measured_reason"] = None


# --------------------------------------------------------------------------- #
# Token counting (o200k_base via tiktoken when importable; otherwise bytes)
# --------------------------------------------------------------------------- #

_TIKTOKEN_CACHE: dict = {}


def tiktoken_encoding():
    if "enc" in _TIKTOKEN_CACHE:
        return _TIKTOKEN_CACHE["enc"], _TIKTOKEN_CACHE["why"]
    enc, why = None, None
    try:
        import tiktoken  # type: ignore
        enc = tiktoken.get_encoding("o200k_base")
    except Exception as exc:  # noqa: BLE001
        why = f"{type(exc).__name__}: {exc}"
    _TIKTOKEN_CACHE["enc"], _TIKTOKEN_CACHE["why"] = enc, why
    return enc, why


def count_tokens(text: str) -> tuple[int, str]:
    enc, why = tiktoken_encoding()
    if enc is None:
        return len(text.encode("utf-8")), f"tiktoken unavailable ({why}); the number is UTF-8 bytes, not tokens"
    return len(enc.encode(text)), "o200k_base tokens"


# --------------------------------------------------------------------------- #
# Mock OpenAI Chat Completions server
# --------------------------------------------------------------------------- #

def tool_call_shape(body: dict | None) -> tuple[str, dict]:
    """(tool name, arguments) for the scripted bash call, adapted to the harness's own tool schema.

    FreeHand declares one tool named "bash" with command + optional timeout_s. SmartQuick's
    schema is read from its first request: "bash", otherwise the tool that takes "command",
    otherwise the first declared tool. Only this shape is adapted; the action is always `echo ok`.
    """
    specs = []
    for t in (body or {}).get("tools") or []:
        if not isinstance(t, dict):
            continue
        fn = t.get("function") if isinstance(t.get("function"), dict) else t
        name = fn.get("name") or t.get("name")
        params = fn.get("parameters") if isinstance(fn, dict) else None
        props = list(((params or {}).get("properties") or {}).keys()) if isinstance(params, dict) else []
        specs.append((name, props))
    name = "bash"
    if not any(nm == "bash" for nm, _ in specs):
        with_command = [nm for nm, props in specs if "command" in props]
        if with_command:
            name = with_command[0]
        elif specs:
            name = specs[0][0] or "bash"
    return name, {"command": TOOL_CALL_COMMAND}


def make_reply(index: int, body: dict | None) -> dict:
    reply = {"id": f"chatcmpl-measure-{index}", "object": "chat.completion", "created": 0, "model": "mock",
             "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
    if index < TOOL_CALL_TURNS:
        name, args = tool_call_shape(body)
        reply["choices"] = [{"index": 0, "finish_reason": "tool_calls",
                             "message": {"role": "assistant", "content": "",
                                         "tool_calls": [{"id": f"call_measure_{index}", "type": "function",
                                                         "function": {"name": name,
                                                                      "arguments": json.dumps(args)}}]}}]
    else:
        reply["choices"] = [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": FINAL_REPLY}}]
    return reply


class Mock:
    """Local OpenAI Chat Completions mock on 127.0.0.1; records every request body it receives."""

    def __init__(self) -> None:
        self.requests: list[dict] = []
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.url: str = ""

    def start(self) -> "Mock":
        mock = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):  # keep the measurement output quiet
                pass

            def do_POST(self):
                arrival = time.perf_counter()
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    body = json.loads(raw.decode("utf-8"))
                except Exception:  # noqa: BLE001 - keep the raw body as evidence
                    body = None
                with mock._lock:
                    index = len(mock.requests)
                    entry = {"index": index, "path": self.path, "arrival": arrival, "raw_bytes": len(raw),
                             "body": body, "raw": raw.decode("utf-8", "replace") if body is None else None,
                             "handler_s": None}
                    mock.requests.append(entry)
                payload = json.dumps(make_reply(index, body if isinstance(body, dict) else None)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                self.wfile.flush()
                entry["handler_s"] = time.perf_counter() - arrival

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        port = self._server.server_address[1]
        self.url = f"http://127.0.0.1:{port}/v1"
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.05},
                                        daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
            finally:
                self._server.server_close()
            self._server = None

    def all_handled(self, timeout: float = 2.0) -> bool:
        deadline = time.perf_counter() + timeout
        while time.perf_counter() < deadline:
            with self._lock:
                if all(r["handler_s"] is not None for r in self.requests):
                    return True
            time.sleep(0.01)
        return False


# --------------------------------------------------------------------------- #
# Running a harness against the mock
# --------------------------------------------------------------------------- #

def fresh_dir(path: Path) -> Path:
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)
    return path


def base_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")}
    env["MOCK_KEY"] = "dummy-non-empty-key"
    env["PYTHONIOENCODING"] = "utf-8"
    # Neither harness writes .pyc: the FreeHand tree being measured stays the unpacked wheel,
    # and both harnesses compile their sources on every run.
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def build_command(harness: str, mock_url: str) -> tuple[list[str], dict, str]:
    """(argv, env, workdir) for one run of the harness."""
    if harness == "smartquick":
        workdir = fresh_dir(WORK_ROOT / "smartquick-run")
        argv = [sys.executable, str(SQ_FILE), "run", TASK,
                "--base-url", mock_url, "--model", "mock", "--api-key-env", "MOCK_KEY",
                "--no-stream", "--quiet"]
        return argv, base_env(), str(workdir)
    # freehand: README `freehand -p "<task>" --provider openai-chat ...`; no console script is
    # installed (no pip install), so the same entry point is started as `python -m freehand`.
    workdir = fresh_dir(WORK_ROOT / "freehand-run")
    env = base_env()
    env["PYTHONPATH"] = os.pathsep.join([str(FH_ENV), str(FH_DEPS)])
    env["FREEHAND_HOME"] = str(fresh_dir(FH_HOME))
    argv = [sys.executable, "-m", "freehand", "-p", TASK,
            "--provider", "openai-chat", "--api-base", mock_url, "--model", "mock",
            "--api-key-env", "MOCK_KEY"]
    return argv, env, str(workdir)


def run_once(harness: str) -> dict:
    """Run one full scripted conversation; return timings, request count, exit code, stderr tail."""
    mock = Mock().start()
    record: dict = {"harness": harness, "requests": [], "rc": None, "error": None,
                    "first_request_ms": None, "wall_ms": None, "handler_ms": None, "stderr": "", "stdout": ""}
    try:
        argv, env, workdir = build_command(harness, mock.url)
        record["argv"] = argv
        t0 = time.perf_counter()
        proc = subprocess.Popen(argv, cwd=workdir, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = proc.communicate(timeout=RUN_TIMEOUT_S)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
            rc = "timeout"
        t_exit = time.perf_counter()
        record["rc"] = rc
        record["stdout"] = out.decode("utf-8", "replace")
        record["stderr"] = err.decode("utf-8", "replace")
        mock.all_handled(2.0)
        with mock._lock:
            entries = list(mock.requests)
        record["requests"] = [{"index": e["index"], "path": e["path"], "raw_bytes": e["raw_bytes"],
                               "arrival_ms": round((e["arrival"] - t0) * 1000, 3),
                               "handler_ms": round((e["handler_s"] or 0.0) * 1000, 3),
                               "body": e["body"], "raw": e["raw"]} for e in entries]
        record["wall_ms"] = round((t_exit - t0) * 1000, 3)
        record["handler_ms"] = round(sum((e["handler_s"] or 0.0) for e in entries) * 1000, 3)
        if entries:
            record["first_request_ms"] = round((entries[0]["arrival"] - t0) * 1000, 3)
    except Exception as exc:  # noqa: BLE001
        record["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        mock.stop()
    return record


def failure_reason(harness: str, record: dict) -> str:
    """One line explaining why a run was not usable."""
    bits = []
    if record.get("error"):
        bits.append("runner error: " + record["error"])
    if record.get("rc") not in (0, None):
        bits.append(f"exit code {record['rc']}")
    bits.append(f"{len(record.get('requests') or [])} request(s) reached the mock, {TURNS} expected")
    tail = " | ".join(ln.strip() for ln in (record.get("stderr") or "").strip().splitlines()[-4:] if ln.strip())
    if tail:
        bits.append("stderr: " + tail[:500])
    return "; ".join(bits)


# --------------------------------------------------------------------------- #
# Subcommands
# --------------------------------------------------------------------------- #

def measure_prefix(results: dict, offline: bool, log) -> None:
    problem = fetch_and_unpack_wheel(offline, log)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    enc_used = tiktoken_encoding()[0] is not None
    results["environment"]["tiktoken"] = enc_used
    if not enc_used:
        add_note(results, "tiktoken not importable; static_prefix_tokens holds UTF-8 bytes, not tokens")

    for harness in HARNESSES:
        if harness == "smartquick" and not SQ_FILE.exists():
            results[harness]["static_prefix_tokens"] = None
            set_note(results, "sq.py missing (prefix):", "sq.py was not present at " + str(SQ_FILE) + " when prefix ran")
            continue
        if harness == "freehand" and problem and not dist_info_dir():
            results[harness]["static_prefix_tokens"] = None
            results[harness]["not_measured_reason"] = problem
            add_note(results, "FreeHand prefix not measured: " + problem)
            continue
        record = run_once(harness)
        reqs = record["requests"]
        if not reqs or not isinstance(reqs[0].get("body"), dict):
            results[harness]["static_prefix_tokens"] = None
            why = "no request reached the mock: " + failure_reason(harness, record)
            if harness == "freehand":
                results[harness]["not_measured_reason"] = why
            set_note(results, f"{harness} static prefix not measured:",
                     f"{harness} static prefix not measured: " + failure_reason(harness, record))
            continue
        body = reqs[0]["body"]
        # Evidence: the first request exactly as received.
        (EVIDENCE / f"{harness}-first-request.json").write_text(
            json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (EVIDENCE / f"{harness}-first-request.raw.json").write_text(
            reqs[0].get("raw") or json.dumps(body, ensure_ascii=False), encoding="utf-8")
        system_parts = [m.get("content") if isinstance(m.get("content"), str)
                        else json.dumps(m.get("content"), ensure_ascii=False)
                        for m in body.get("messages") or [] if isinstance(m, dict) and m.get("role") == "system"]
        system_text = "\n".join(p for p in system_parts if p)
        tools = body.get("tools") or []
        tools_json = json.dumps(tools, ensure_ascii=False, separators=(",", ":"))
        prefix_text = system_text + "\n" + tools_json
        tokens, unit = count_tokens(prefix_text)
        results[harness]["static_prefix_tokens"] = tokens
        set_note(results, f"{harness} first request:", f"{harness} first request: system message {len(system_text.encode('utf-8'))} UTF-8 bytes, "
                          f"tools array {len(tools_json.encode('utf-8'))} UTF-8 bytes; counted text = system message + "
                          f"one newline + compact JSON of the tools array; this run counted {tokens} {unit}; saved to "
                          f"{EVIDENCE / (harness + '-first-request.json')}")
        name, args = tool_call_shape(body)
        set_note(results, f"{harness} scripted tool call shape:",
                 f"{harness} scripted tool call shape: name={name!r} arguments={json.dumps(args)}")
        # A second identical run shows whether the harness's static prefix is stable from run to run.
        repeat = run_once(harness)
        rreqs = repeat["requests"]
        if rreqs and isinstance(rreqs[0].get("body"), dict):
            rbody = rreqs[0]["body"]
            rsystem = "\n".join((m.get("content") if isinstance(m.get("content"), str)
                                  else json.dumps(m.get("content"), ensure_ascii=False))
                                 for m in rbody.get("messages") or []
                                 if isinstance(m, dict) and m.get("role") == "system")
            rtools = json.dumps(rbody.get("tools") or [], ensure_ascii=False, separators=(",", ":"))
            rtokens, runit = count_tokens(rsystem + "\n" + rtools)
            same_text = (rsystem + "\n" + rtools) == prefix_text
            hint = ""
            if not same_text:
                hint = (" (FreeHand puts its session directory, which carries a timestamp and a random suffix, "
                        "into the system prompt, so its first request is not byte-identical between runs)"
                        if harness == "freehand" else "")
            set_note(results, f"{harness} prefix repeat:",
                     f"{harness} prefix repeat: a second identical run counted {rtokens} {runit} "
                     f"(first run {tokens}); byte-identical counted text: {same_text}{hint}")


def _availability(results: dict, problem: str | None, step: str, field: str) -> dict:
    """Which harnesses cannot be run for this step? Record why and return the skip map."""
    skip: dict[str, str | None] = {"smartquick": None, "freehand": None}
    if not SQ_FILE.exists():
        results["smartquick"][field] = None
        set_note(results, f"sq.py missing ({step}):",
                 "sq.py was not present at " + str(SQ_FILE) + f" when {step} ran")
        skip["smartquick"] = "missing"
    if problem and not dist_info_dir():
        results["freehand"][field] = None
        results["freehand"]["not_measured_reason"] = problem
        set_note(results, f"FreeHand {step} not measured:", f"FreeHand {step} not measured: " + problem)
        skip["freehand"] = "missing"
    return skip


def _interleaved_timing(results: dict, runs: int, per_run, label: str, skip: dict,
                        field: str, note_for) -> None:
    """Run both harnesses alternately, `runs` times each, so both see the same machine load.

    per_run(record) returns (value_or_None, raw_entry). note_for(harness, values, raw, runs) builds the note.
    """
    good: dict[str, list[float]] = {h: [] for h in HARNESSES}
    bad: dict[str, list[dict]] = {h: [] for h in HARNESSES}
    raw: dict[str, list] = {h: [] for h in HARNESSES}
    for _ in range(runs):
        for harness in HARNESSES:
            if skip.get(harness):
                continue
            record = run_once(harness)
            value, extra = per_run(record)
            if value is None:
                bad[harness].append(record)
            else:
                good[harness].append(value)
                raw[harness].append(extra)
    for harness in HARNESSES:
        if skip.get(harness):
            continue
        values = good[harness]
        if not values:
            why = failure_reason(harness, bad[harness][-1]) if bad[harness] else "no runs completed"
            why = f"{label} could not be measured for {harness}: {why}"
            results[harness][field] = None
            set_note(results, f"{harness} {label} not measured:", why)
            if harness == "freehand" and results["freehand"].get("not_measured_reason") is None:
                results["freehand"]["not_measured_reason"] = why
            continue
        if bad[harness]:
            set_note(results, f"{harness} {label}: discarded",
                     f"{harness} {label}: {len(bad[harness])} of {runs} runs were discarded (incomplete or failed); "
                     f"median over the other {len(values)}; example: " + failure_reason(harness, bad[harness][-1])[:300])
        results[harness][field] = round(statistics.median(values), 2)
        set_note(results, f"{harness} {label}:", note_for(harness, values, raw[harness], runs))


def measure_startup(results: dict, offline: bool, log) -> None:
    problem = fetch_and_unpack_wheel(offline, log)
    skip = _availability(results, problem, "startup", "startup_ms_median")

    def per_run(record: dict):
        reqs = record["requests"]
        if record.get("error") or record.get("rc") != 0 or len(reqs) != TURNS:
            return None, None
        return record["first_request_ms"], record["first_request_ms"]

    def note_for(harness: str, values: list[float], raw: list, runs: int) -> str:
        return (f"{harness} startup: Popen -> first request reaching the mock, median of {len(values)} of {runs} runs "
                f"(harnesses alternated run by run); raw ms = {raw}")

    _interleaved_timing(results, STARTUP_RUNS, per_run, "startup", skip, "startup_ms_median", note_for)


def measure_overhead(results: dict, offline: bool, log) -> None:
    problem = fetch_and_unpack_wheel(offline, log)
    skip = _availability(results, problem, "overhead", "per_turn_overhead_ms_median")

    def per_run(record: dict):
        reqs = record["requests"]
        if record.get("error") or record.get("rc") != 0 or len(reqs) != TURNS:
            return None, None
        value = (record["wall_ms"] - record["handler_ms"]) / float(TURNS)
        return value, {"wall_ms": record["wall_ms"], "handler_ms": record["handler_ms"],
                       "per_turn_ms": round(value, 2)}

    def note_for(harness: str, values: list[float], raw: list, runs: int) -> str:
        return (f"{harness} per-turn overhead: (wall - mock handler time) / {TURNS}, median of {len(values)} of "
                f"{runs} runs (harnesses alternated run by run); raw = {json.dumps(raw)}")

    _interleaved_timing(results, OVERHEAD_RUNS, per_run, "per-turn overhead", skip,
                        "per_turn_overhead_ms_median", note_for)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure SmartQuick against FreeHand.")
    parser.add_argument("--offline", action="store_true", help="skip every network step; reuse the unpacked wheel")
    parser.add_argument("--fresh", action="store_true", help="ignore an existing results.json and start from empty")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in (("size", "bytes, lines, .py files, runtime dependencies"),
                       ("prefix", "o200k_base tokens of the first request: system + tools"),
                       ("startup", "median ms from Popen to the first request"),
                       ("overhead", "median ms per turn outside the mock handler"),
                       ("all", "everything")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--offline", action="store_true", default=argparse.SUPPRESS,
                       help="skip every network step; reuse the unpacked wheel")
    args = parser.parse_args(argv)
    offline = bool(getattr(args, "offline", False))

    results = new_results() if getattr(args, "fresh", False) else load_results()

    def log(message: str) -> None:
        print("[compare] " + message, flush=True)

    steps = {"size": measure_size, "prefix": measure_prefix,
             "startup": measure_startup, "overhead": measure_overhead}
    order = ["size", "prefix", "startup", "overhead"] if args.command == "all" else [args.command]
    for step in order:
        log(f"{step}: start (offline={offline})")
        note_sq_fingerprint(results, step)
        steps[step](results, offline, log)
        stamp(results)
        save_results(results)
        log(f"{step}: done")

    # Were all the steps of this invocation measured against the same sq.py?
    prints = results.get("_sq_fingerprints") or {}
    used = [prints.get(step) for step in order if prints.get(step)]
    if used:
        digests = sorted({p["sha256_16"] for p in used})
        results["notes"] = [n for n in results["notes"]
                            if not n.startswith(("every step of this run", "WARNING: sq.py changed"))]
        if len(digests) == 1:
            add_note(results, f"every step of this run ({', '.join(order)}) ran against sq.py sha256 {digests[0]}...")
        else:
            add_note(results, f"WARNING: sq.py changed while this run ({', '.join(order)}) executed; steps saw "
                              + ", ".join(f"{step}={prints[step]['sha256_16']}..." for step in order if step in prints))
        save_results(results)

    summary = {k: results[k] for k in ("smartquick", "freehand", "ratios")}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
