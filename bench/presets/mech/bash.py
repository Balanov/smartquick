"""Shell tool of the mechanism test: read anything, write only inside .sq/, run no interpreter."""
import locale
import os
import re
import shutil
import signal
import subprocess
import tempfile

TIMEOUT = 10  # seconds, fixed
MAX_OUTPUT = 8000  # characters
ALLOWED = ("cat", "ls", "grep", "head", "tail", "wc", "pwd", "find", "echo")
STATE = ".sq"
FIND_FORBIDDEN = ("-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fls")
MERGE = re.compile(r"(?:\d+)?>&(?:\d+|-)")  # 2>&1, >&2: not a file
REDIRECT = re.compile(r">>?\s*([^\s;|&<>]+)")
HEREDOC = re.compile(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def _check(command: str) -> str | None:
    """Why the command is refused, or None when it is allowed."""
    if not command.strip():
        return "empty command"
    if "$(" in command or "`" in command:
        return "command substitution is not available"
    state = os.path.realpath(os.path.join(os.getcwd(), STATE))
    delimiter = None
    for line in command.split("\n"):
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            continue
        here = HEREDOC.search(line) if "<<<" not in line else None
        if here:
            delimiter = here.group(1)
        for segment in re.split(r"\|\||&&|[|;]", MERGE.sub("", line)):
            tokens = segment.split()
            while tokens and ASSIGNMENT.fullmatch(tokens[0] + "x"):
                tokens = tokens[1:]
            if not tokens:
                continue
            if tokens[0] not in ALLOWED:
                return f"{tokens[0]} is not available; the shell has only {', '.join(ALLOWED)}"
            if tokens[0] == "find" and any(token.startswith(FIND_FORBIDDEN) for token in tokens[1:]):
                return "find can only list files here"
            for target in REDIRECT.findall(segment):
                path = os.path.realpath(os.path.join(os.getcwd(), target.strip("'\"")))
                if path != state and not path.startswith(state + os.sep):
                    return f"output can be redirected only into {STATE}/, not to {target}"
    return None


def bash(command: str) -> str:
    """Run a shell command in the working directory and return its combined stdout and stderr. Only cat, ls, grep, head, tail, wc, pwd, find and echo are available, output can be redirected only into .sq/, and there is no interpreter (python, awk, sed -i) and no command substitution."""
    problem = _check(command)
    if problem:
        return f"[error] {problem}"
    shell = _bash()
    script = None
    if shell and os.name == "nt":
        handle, script = tempfile.mkstemp(suffix=".sh")
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(command)
        argv = [shell, script.replace("\\", "/")]
    elif shell:
        argv = [shell, "-c", command]
    else:
        argv = command
    extra = {"shell": not shell}
    if os.name != "nt":
        extra["start_new_session"] = True
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **extra)
    try:
        out, _ = proc.communicate(timeout=TIMEOUT)
        tail = "" if proc.returncode == 0 else "\n[exit %d]" % proc.returncode
    except subprocess.TimeoutExpired:
        _kill(proc)
        out, _ = proc.communicate()
        tail = "\n[timeout after %ds]" % TIMEOUT
    finally:
        if script:
            os.unlink(script)
    text = _decode(out)
    if len(text) > MAX_OUTPUT:
        text = text[:MAX_OUTPUT] + "\n[truncated at %d characters]" % MAX_OUTPUT
    return text + tail


def _bash():
    if os.name != "nt":
        return shutil.which("bash")
    candidates = []
    git = shutil.which("git")
    if git:
        candidates.append(os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "bash.exe"))
    for variable, default in (("ProgramFiles", "C:\\Program Files"), ("ProgramFiles(x86)", "C:\\Program Files (x86)")):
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
