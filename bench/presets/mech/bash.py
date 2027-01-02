"""Shell tool of the mechanism test: read anything, write only inside .sq/, run no interpreter."""
import locale
import os
import shutil
import signal
import subprocess
import tempfile

TIMEOUT = 10  # seconds, fixed
MAX_OUTPUT = 8000  # characters
ALLOWED = ("cat", "ls", "grep", "head", "tail", "wc", "pwd", "find", "echo")
STATE = ".sq"
FIND_FORBIDDEN = ("-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fls")
META = "|&;<>()"
SEPARATORS = ("|", "&", ";")
OPERATOR_CHARS = "<>|&"
WRITES = (">", ">>", ">|", ">&", "<>")


def _tokens(line: str) -> tuple:
    """Tokens of one shell line and the quote it ends inside, if any. Outside quotes a
    metacharacter is a token of its own; inside quotes nothing is special."""
    tokens, word, quote = [], "", ""
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == quote:
                quote = ""
                i += 1
            elif ch == "\\" and quote == '"' and i + 1 < len(line):
                word += line[i + 1]
                i += 2
            else:
                word += ch
                i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "\\" and i + 1 < len(line):
            word += line[i + 1]
            i += 2
            continue
        elif ch in META:
            if word:
                tokens.append(word)
                word = ""
            tokens.append(ch)
        elif ch.isspace():
            if word:
                tokens.append(word)
                word = ""
        else:
            word += ch
        i += 1
    if word:
        tokens.append(word)
    return tokens, quote


def _segment(words: list, redirects: list) -> str | None:
    """Why one command of a line is refused, or None."""
    if not words:
        return "a redirection without a command is not available" if redirects else None
    if words[0] not in ALLOWED:
        return f"{words[0]} is not available; the shell has only {', '.join(ALLOWED)}"
    if words[0] == "find" and any(word.startswith(FIND_FORBIDDEN) for word in words[1:]):
        return "find can only list files here"
    return None


def _check(command: str) -> str | None:
    """Why the command is refused, or None when it is allowed."""
    if not command.strip():
        return "empty command"
    if "$(" in command or "`" in command:
        return "command and arithmetic substitution are not available"
    if "<(" in command or ">(" in command:
        return "process substitution is not available"
    state = os.path.realpath(os.path.join(os.getcwd(), STATE))
    delimiter = None
    strip_tabs = False
    for line in command.split("\n"):
        if delimiter is not None:
            closing = line.lstrip("\t") if strip_tabs else line
            if closing.rstrip("\r") == delimiter:
                delimiter = None
            continue
        tokens, quote = _tokens(line)
        if quote:
            return "unbalanced quotes"
        words, redirects, heredocs = [], [], []
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if token in SEPARATORS:
                problem = _segment(words, redirects)
                if problem:
                    return problem
                words, redirects = [], []
                i += 1
                continue
            if token in ("<", ">"):
                operator = token
                i += 1
                while i < len(tokens) and tokens[i] in OPERATOR_CHARS:
                    operator += tokens[i]
                    i += 1
                target = ""
                if i < len(tokens) and tokens[i] not in SEPARATORS and tokens[i] not in ("<", ">"):
                    target = tokens[i]
                    i += 1
                redirects.append(operator)
                if operator in ("<<", "<<-"):
                    if not target:
                        return "a heredoc needs a delimiter"
                    heredocs.append((target, operator == "<<-"))
                    continue
                if operator in ("<<<", "<", "<&"):
                    continue
                if operator not in WRITES:
                    return f"the redirection {operator} is not available"
                if not target:
                    return "a redirection needs a file name"
                if target.isdigit() or target == "-":
                    continue
                path = os.path.realpath(os.path.join(os.getcwd(), target))
                if path != state and not path.startswith(state + os.sep):
                    return f"output can be redirected only into {STATE}/, not to {target}"
                continue
            words.append(token)
            i += 1
        problem = _segment(words, redirects)
        if problem:
            return problem
        if len(heredocs) > 1:
            return "only one heredoc per line is available"
        if heredocs:
            delimiter, strip_tabs = heredocs[0]
    return None


def bash(command: str) -> str:
    """Run a shell command in the working directory and return its combined stdout and stderr. Only cat, ls, grep, head, tail, wc, pwd, find and echo are available, output can be redirected only into .sq/, and there is no interpreter (python, awk, sed -i), no command substitution and no process substitution."""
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
