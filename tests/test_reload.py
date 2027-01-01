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
class ReloadTest(unittest.TestCase):
    """The bridge can restart itself with the sq.py on disk, if the tests pass."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        shutil.copy2(ROOT / "sq.py", self.repo / "sq.py")
        for name in ("tests", "bench", "viewer", "model"):
            shutil.copytree(ROOT / name, self.repo / name)
        self.work = self.repo / "work"
        self.work.mkdir()
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, str(self.repo / "sq.py"), "mcp", "--workdir", str(self.work)],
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
