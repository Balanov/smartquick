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
            for command in ("cat data.txt", "ls -la", "grep -n 2 data.txt", "cat data.txt | head -2", "wc -l data.txt", "pwd", "find . -name '*.txt'", "cat data.txt 2>&1", "echo hello"):
                self.assertIsNone(self.shell._check(command), command)

    def test_writes_into_the_harness_folder_are_allowed(self):
        with self.enter():
            self.assertIsNone(self.shell._check("echo 'x = 1' > .sq/tools/x.py"))
            self.assertIsNone(self.shell._check("cat > .sq/tools/x.py <<'EOF'\nprint(1)\nEOF"))
            self.assertIsNone(self.shell._check("cat data.txt >> .sq/notes.md"))

    def test_writes_anywhere_else_are_refused(self):
        with self.enter():
            for command in ("echo x > out.txt", "cat data.txt > .sq/../out.txt", "cat data.txt > /tmp/out.txt", "cat data.txt 1> out.txt", "cat data.txt > out.txt 2>&1", "mkdir -p out", "cp data.txt out.txt", "touch out.txt", "tee out.txt"):
                self.assertTrue(self.shell._check(command), command)

    def test_interpreters_and_substitution_are_refused(self):
        with self.enter():
            for command in ("python x.py", "python3 -c 'print(1)'", "awk '{s+=$1}' data.txt", "sed -i s/a/b/ data.txt", "sh -c 'cat data.txt'", "cat $(python -V)", "echo `python -V`", "find . -exec cat {} ;", "find . -delete", "/bin/cat data.txt", "sort data.txt"):
                self.assertTrue(self.shell._check(command), command)

    def test_it_runs_what_it_allows_and_refuses_the_rest(self):
        with self.enter():
            self.assertEqual(self.shell.bash("echo ok").strip(), "ok")
            self.assertEqual(self.shell.bash("wc -l < data.txt").strip(), "3")
            self.assertTrue(self.shell.bash("echo x > out.txt").startswith("[error]"))
            self.assertFalse((self.cwd / "out.txt").exists())
            self.shell.bash("cat > .sq/tools/y.py <<'EOF'\nVALUE = 7\nEOF")
            self.assertEqual((self.cwd / ".sq" / "tools" / "y.py").read_text(encoding="utf-8"), "VALUE = 7\n")
