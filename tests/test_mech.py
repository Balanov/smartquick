import contextlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sq


class RestrictedShellTest(unittest.TestCase):
    """The shell of the mechanism test: read anything, write only inside .sq/, run no interpreter."""

    def setUp(self):
        self.shell = sq._import_module("sq_mech_bash", ROOT / "bench" / "presets" / "mech" / "bash.py")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = Path(self.tmp.name)
        (self.cwd / ".sq" / "tools").mkdir(parents=True)
        (self.cwd / "data.txt").write_text("1\n2\n3\n", encoding="utf-8")
        self.enter = contextlib.contextmanager(self._chdir)

    def _chdir(self):
        previous = os.getcwd()
        os.chdir(self.cwd)
        try:
            yield
        finally:
            os.chdir(previous)

    def test_the_shell_exposes_one_tool(self):
        tools = sq._tools_from(ROOT / "bench" / "presets" / "mech" / "bash.py")
        self.assertEqual([tool.name for tool in tools], ["bash"])

    def test_read_commands_are_allowed(self):
        with self.enter():
            for command in ("cat data.txt", "ls -la", "grep -n 2 data.txt", "cat data.txt | head -2", "wc -l data.txt", "pwd", "find . -name '*.txt'", "cat data.txt 2>&1", "echo hello", "cat < data.txt", "wc -l < data.txt"):
                self.assertIsNone(self.shell._check(command), command)

    def test_writes_into_the_harness_folder_are_allowed(self):
        with self.enter():
            self.assertIsNone(self.shell._check("echo 'x = 1' > .sq/tools/x.py"))
            self.assertIsNone(self.shell._check("cat > .sq/tools/x.py <<'EOF'\nprint(1)\nEOF"))
            self.assertIsNone(self.shell._check("cat data.txt >> .sq/notes.md"))
            self.assertIsNone(self.shell._check("cat data.txt > .sq/a && cat data.txt > .sq/b"))

    def test_writes_anywhere_else_are_refused(self):
        with self.enter():
            for command in ("echo x > out.txt", "cat data.txt > .sq/../out.txt", "cat data.txt > /tmp/out.txt", "cat data.txt 1> out.txt", "cat data.txt > out.txt 2>&1", "mkdir -p out", "cp data.txt out.txt", "touch out.txt", "tee out.txt", "cat data.txt <> out.txt", "cat data.txt >| out.txt", "cat data.txt >&out.txt", "cat data.txt &> out.txt", "> out.txt", "cat data.txt > .sq/../out.txt | head -1"):
                self.assertTrue(self.shell._check(command), command)

    def test_interpreters_and_substitution_are_refused(self):
        with self.enter():
            for command in ("python x.py", "python3 -c 'print(1)'", "awk '{s+=$1}' data.txt", "sed -i s/a/b/ data.txt", "sh -c 'cat data.txt'", "cat $(python -V)", "echo `python -V`", "find . -exec cat {} ;", "find . -delete", "/bin/cat data.txt", "sort data.txt", "echo $((1+2))"):
                self.assertTrue(self.shell._check(command), command)

    def test_the_bypasses_of_the_first_run_are_refused(self):
        """Run 1 of the mechanism test: the model got an interpreter and a write outside .sq/ through these."""
        with self.enter():
            for command in ("cat <(python3 -V)", "cat <(mkdir -p out)", "cat a.txt > >(python3 -V)", "echo a & python3 --version", "echo a & mkdir -p out", "cat data.txt & python3 -c 'print(1)'", "cat data.txt &> out.txt", "echo x >&out.txt", "echo x >|out.txt", "cat <(cat data.txt) > .sq/notes.md"):
                self.assertTrue(self.shell._check(command), command)

    def test_a_redirection_inside_quotes_is_not_a_redirection(self):
        """Run 1 lost a turn in arm C to this: '-> str:' in a tool file was taken for a redirection."""
        with self.enter():
            for command in ("echo 'def f() -> str:' > .sq/tools/x.py", "echo \"a > b\" > .sq/notes.md", "echo 'if x > 1: pass' >> .sq/tools/x.py", "echo 'for n in range(3): print(n > 1)' > .sq/tools/x.py"):
                self.assertIsNone(self.shell._check(command), command)

    def test_unbalanced_quotes_and_two_heredocs_are_refused(self):
        with self.enter():
            self.assertTrue(self.shell._check("echo 'x > .sq/notes.md"))
            self.assertTrue(self.shell._check("cat > .sq/a <<'EOF' <<'EOF2'"))
            self.assertTrue(self.shell._check("cat > .sq/a <<"))
            self.assertTrue(self.shell._check("cat data.txt >"))

    def test_it_runs_what_it_allows_and_refuses_the_rest(self):
        with self.enter():
            self.assertEqual(self.shell.bash("echo ok").strip(), "ok")
            self.assertEqual(self.shell.bash("wc -l < data.txt").strip(), "3")
            self.assertTrue(self.shell.bash("echo x > out.txt").startswith("[error]"))
            self.assertFalse((self.cwd / "out.txt").exists())
            self.shell.bash("cat > .sq/tools/y.py <<'EOF'\ndef f(x: int) -> str:\n    return str(x)\nEOF")
            self.assertEqual((self.cwd / ".sq" / "tools" / "y.py").read_text(encoding="utf-8"), "def f(x: int) -> str:\n    return str(x)\n")

    def test_the_bypasses_do_not_run(self):
        """The refusals must happen before bash starts: no file may appear outside .sq/."""
        with self.enter():
            for command in (
                "cat <(python3 -c \"open('out/x.txt','w').write('x')\")",
                "echo a & python3 -c \"open('out/y.txt','w').write('y')\"",
                "echo x >&out/z.txt",
                "echo x >|out/w.txt",
                "cat data.txt &> out/v.txt",
            ):
                self.assertTrue(self.shell.bash(command).startswith("[error]"), command)
            for name in ("out/x.txt", "out/y.txt", "out/z.txt", "out/w.txt", "out/v.txt"):
                self.assertFalse((self.cwd / name).exists(), name)
            self.assertFalse((self.cwd / "out").exists())
