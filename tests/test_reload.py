import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipIf(os.environ.get("SQ_RELOADING"), "already inside the selftest of a reload")
class BridgeCase(unittest.TestCase):
    """A bridge started from a copy of sq.py and spoken to over stdio."""

    def start(self, repo: Path, work: Path) -> None:
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, str(repo / "sq.py"), "mcp", "--workdir", str(work)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=env,
        )
        self.addCleanup(self._close)
        self.n = 0
        self.ask("initialize", {"protocolVersion": "2025-06-18"})

    def _close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()
            self.proc.wait(timeout=10)
        self.proc.stdout.close()

    def ask(self, method, params=None):
        self.n += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise AssertionError("the bridge closed the connection")
            message = json.loads(line)
            if message.get("id") == self.n:
                return message

    def call(self, name):
        return self.ask("tools/call", {"name": name, "arguments": {}})["result"]


class ReloadTest(BridgeCase):
    """The bridge rebuilds itself from the sq.py on disk, if the tests pass."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        shutil.copy2(ROOT / "sq.py", self.repo / "sq.py")
        for name in ("tests", "bench", "viewer", "model"):
            shutil.copytree(ROOT / name, self.repo / name)
        work = self.repo / "work"
        work.mkdir()
        self.start(self.repo, work)

    def test_reload_runs_the_code_on_disk(self):
        self.assertIn("sq_reload", [tool["name"] for tool in self.ask("tools/list")["result"]["tools"]])
        source = (self.repo / "sq.py").read_text(encoding="utf-8")
        self.assertIn('VERSION = "0.1.0"', source)
        (self.repo / "sq.py").write_text(source.replace('VERSION = "0.1.0"', 'VERSION = "0.1.1"'), encoding="utf-8")
        reloaded = self.call("sq_reload")
        self.assertFalse(reloaded["isError"])
        self.assertIn("reloaded", reloaded["content"][0]["text"])
        self.assertIn("SmartQuick 0.1.1", self.call("sq_state")["content"][0]["text"])
        self.assertIn("ok. tools: bash", self.call("sq_check")["content"][0]["text"])
        self.assertIsNone(self.proc.poll())  # the same process answers

    def test_failed_selftest_keeps_the_running_harness(self):
        source = (self.repo / "sq.py").read_text(encoding="utf-8")
        (self.repo / "sq.py").write_text(source + "\ndef broken(:\n", encoding="utf-8")
        reloaded = self.call("sq_reload")
        self.assertTrue(reloaded["isError"])
        self.assertIn("selftest failed", reloaded["content"][0]["text"])
        self.assertIn("SmartQuick 0.1.0", self.call("sq_state")["content"][0]["text"])


class ReloadReportTest(BridgeCase):
    """A failing selftest comes back as text, whatever the console code page is."""

    def test_non_ascii_failure_output_is_reported(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name) / "repo"
        (repo / "tests").mkdir(parents=True)
        shutil.copy2(ROOT / "sq.py", repo / "sq.py")
        (repo / "tests" / "test_broken.py").write_text(
            "import unittest\n\n\nclass BrokenTest(unittest.TestCase):\n    def test_fails(self):\n        self.fail(\"\u0418\")\n",
            encoding="utf-8",
        )
        work = repo / "work"
        work.mkdir()
        self.start(repo, work)
        reloaded = self.call("sq_reload")
        self.assertTrue(reloaded["isError"])
        self.assertIn("selftest failed", reloaded["content"][0]["text"])
        self.assertIn("\u0418", reloaded["content"][0]["text"])
