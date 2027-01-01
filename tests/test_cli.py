import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import sq
from mock_openai import MockOpenAI

SQ = Path(__file__).resolve().parent.parent / "sq.py"


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def cli(self, *args):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, str(SQ), *args], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)

    def test_version(self):
        result = self.cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("SmartQuike", result.stdout)

    def test_doctor_lists_models(self):
        with MockOpenAI([]) as mock:
            result = self.cli("doctor", "--workdir", self.tmp.name, "--base-url", mock.base_url, "--model", "mock")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("models: mock", result.stdout)
        self.assertIn("tools: bash", result.stdout)

    def test_run_without_model_fails_clearly(self):
        result = self.cli("run", "do it", "--workdir", self.tmp.name)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no model", result.stderr)

    def test_rollback_restores_checkpoint(self):
        state = sq.State(self.tmp.name)
        state.init()
        state.save_transcript([{"role": "user", "content": "one"}])
        state.checkpoint(1)
        state.save_transcript([{"role": "user", "content": "two"}])
        result = self.cli("rollback", "1", "--workdir", self.tmp.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sq.State(self.tmp.name).load_transcript(), [{"role": "user", "content": "one"}])

    def test_install_snippets(self):
        self.assertIn("claude mcp add smartquike", self.cli("install", "--agent", "claude").stdout)
        self.assertIn("codex mcp add smartquike", self.cli("install", "--agent", "codex").stdout)
        self.assertIn('"mcpServers"', self.cli("install", "--agent", "mcode").stdout)
