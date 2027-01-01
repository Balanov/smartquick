"""Shell tool of the engineered arm: one fixed timeout, no parameter."""
import locale
import os
import shutil
import signal
import subprocess
import tempfile

TIMEOUT = 120  # seconds, fixed
MAX_OUTPUT = 200_000  # characters


def bash(command: str) -> str:
    """Run a bash command in the working directory. Returns its combined stdout and stderr."""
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
