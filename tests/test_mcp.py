import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SQ = Path(__file__).resolve().parent.parent / "sq.py"
GREET = 'def greet(name: str) -> str:\n    """Say hi."""\n    return "hi " + name\n'


class McpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(
            [sys.executable, str(SQ), "mcp", "--workdir", self.tmp.name],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env,
        )
        self.addCleanup(self._close)
        self.n = 0
        self.notifications = []

    def _close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()
        for pipe in (self.proc.stdout, self.proc.stderr):
            if pipe and not pipe.closed:
                pipe.close()

    def ask(self, method, params=None):
        self.n += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            self.assertTrue(line, "the server closed the connection")
            msg = json.loads(line)
            if "id" in msg:
                self.assertEqual(msg["id"], self.n)
                return msg
            self.notifications.append(msg)

    def call(self, name, arguments=None):
        return self.ask("tools/call", {"name": name, "arguments": arguments or {}})["result"]

    def test_subscription_agent_gets_the_same_harness(self):
        init = self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "smartquick")
        self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

        names = [t["name"] for t in self.ask("tools/list")["result"]["tools"]]
        for name in ("bash", "sq_state", "sq_write", "sq_read", "sq_rollback"):
            self.assertIn(name, names)

        wrote = self.call("sq_write", {"path": "tools/greet.py", "content": GREET})
        self.assertFalse(wrote["isError"])
        self.assertIn("greet", wrote["content"][0]["text"])
        self.assertIn("greet", [t["name"] for t in self.ask("tools/list")["result"]["tools"]])
        self.assertEqual(self.call("greet", {"name": "Ann"})["content"][0]["text"], "hi Ann")

        broken = self.call("sq_write", {"path": "tools/greet.py", "content": "def greet(name: str) -> str\n"})
        self.assertTrue(broken["isError"])
        self.assertIn("failed to load", broken["content"][0]["text"])
        self.assertEqual(self.call("greet", {"name": "Bob"})["content"][0]["text"], "hi Bob")

        self.assertIn("checkpoint m-", self.call("sq_checkpoint", {"label": "before cleanup"})["content"][0]["text"])
        self.assertTrue(self.call("sq_rollback", {"turn": "../../.."})["isError"])
        self.assertIn("greet", self.call("sq_rollback", {})["content"][0]["text"])

        prompt = self.ask("resources/read", {"uri": "sq://prompt"})["result"]["contents"][0]["text"]
        self.assertIn("Your harness is the folder .sq/", prompt)
        self.assertTrue(self.call("sq_write", {"path": "../../evil.py", "content": "x"})["isError"])
        self.assertTrue(any(m.get("method") == "notifications/tools/list_changed" for m in self.notifications))

    def test_error_codes(self):
        self.ask("initialize", {"protocolVersion": "2024-11-05"})
        self.assertEqual(self.ask("resources/read", {"uri": "sq://nope"})["error"]["code"], -32002)
        self.assertEqual(self.ask("initialize", [1])["error"]["code"], -32602)
        self.assertEqual(self.ask("no/such/method")["error"]["code"], -32601)

    def test_batch_and_scalar_lines_do_not_kill_the_server(self):
        self.ask("initialize", {"protocolVersion": "2024-11-05"})
        for bad in ('[{"jsonrpc": "2.0", "id": 1, "method": "ping"}]', "123", '"x"'):
            self.proc.stdin.write(bad + "\n")
            self.proc.stdin.flush()
            self.assertEqual(json.loads(self.proc.stdout.readline())["error"]["code"], -32600)
        self.assertEqual(self.ask("ping")["result"], {})

    def test_noisy_tool_cannot_corrupt_the_protocol(self):
        self.ask("initialize", {"protocolVersion": "2025-06-18"})
        noisy = "\n".join([
            "import os, subprocess, sys",
            "",
            "def noisy() -> str:",
            '    """Write to every stdout there is."""',
            '    print("PY-PRINT")',
            '    sys.__stdout__.write("DUNDER\\n")',
            '    os.write(1, b"RAW-FD1\\n")',
            '    subprocess.run([sys.executable, "-c", "print(123)"])',
            '    return "ok"',
        ]) + "\n"
        self.assertFalse(self.call("sq_write", {"path": "tools/noisy.py", "content": noisy})["isError"])
        self.assertEqual(self.call("noisy")["content"][0]["text"], "ok")
        self.assertEqual(self.ask("ping")["result"], {})

    def test_utf8_input_without_pythonioencoding(self):
        env = {key: value for key, value in os.environ.items() if key != "PYTHONIOENCODING"}
        proc = subprocess.Popen([sys.executable, str(SQ), "mcp", "--workdir", self.tmp.name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        def close():
            try:
                proc.stdin.close()
                proc.wait(timeout=10)
            except Exception:
                proc.kill()
            for pipe in (proc.stdout, proc.stderr):
                if pipe and not pipe.closed:
                    pipe.close()

        self.addCleanup(close)

        def ask(n, method, params):
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n, "method": method, "params": params}, ensure_ascii=False).encode("utf-8") + b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        text = "привет мир"
        ask(1, "tools/call", {"name": "sq_write", "arguments": {"path": "notes/ru.md", "content": text}})
        got = ask(2, "tools/call", {"name": "sq_read", "arguments": {"path": "notes/ru.md"}})
        self.assertEqual(got["result"]["content"][0]["text"], text)
