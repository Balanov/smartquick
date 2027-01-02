import json
import os
import tempfile
import unittest
from pathlib import Path

import sq
from mock_openai import MockOpenAI

MSGS = [{"role": "user", "content": "hi"}]
BASH_SCHEMA = [{"type": "function", "function": {"name": "bash", "parameters": {"type": "object", "properties": {}}}}]


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        state = sq.State(Path(self.tmp.name))
        state.init()
        self.harness, _ = sq.load_harness(state, None)

    def test_non_stream_reply(self):
        with MockOpenAI([{"content": "hello", "tool_calls": []}]) as mock:
            message, usage = sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=False)
        self.assertEqual(message, {"role": "assistant", "content": "hello"})
        self.assertEqual(usage["input"], 100)
        self.assertEqual(usage["output"], 10)
        self.assertEqual(mock.requests[0]["model"], "mock")
        self.assertIsNone(mock.auth[0])

    def test_stream_reply_with_tool_call(self):
        with MockOpenAI([{"content": "thinking", "tool_calls": [{"name": "bash", "arguments": {"command": "echo ok"}}]}]) as mock:
            chunks = []
            message, usage = sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, BASH_SCHEMA, stream=True, on_text=chunks.append)
        self.assertEqual("".join(chunks), "thinking")
        call = message["tool_calls"][0]
        self.assertEqual(call["function"]["name"], "bash")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"command": "echo ok"})
        self.assertTrue(call["id"])
        self.assertFalse(usage["estimated"])

    def test_reasoning_content_is_kept_in_the_assistant_message(self):
        with MockOpenAI([{"content": "hello", "tool_calls": [], "reasoning": "step one"}]) as mock:
            message, _ = sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=False)
        self.assertEqual(message["reasoning_content"], "step one")
        with MockOpenAI([{"content": "", "tool_calls": [{"name": "bash", "arguments": {"command": "echo ok"}}], "reasoning": "plan a, plan b"}]) as mock:
            chunks = []
            message, _ = sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, BASH_SCHEMA, stream=True, on_text=chunks.append)
        self.assertEqual(message["reasoning_content"], "plan a, plan b")
        self.assertEqual(message["tool_calls"][0]["function"]["name"], "bash")
        self.assertEqual(chunks, [])
        with MockOpenAI([{"content": "hi", "tool_calls": []}]) as mock:
            message, _ = sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=False)
        self.assertNotIn("reasoning_content", message)

    def test_stream_falls_back_when_stream_options_is_rejected(self):
        with MockOpenAI([{"status": 400, "body": "stream_options is not supported"}, {"content": "ok", "tool_calls": []}]) as mock:
            message, _ = sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=True)
        self.assertEqual(message["content"], "ok")
        self.assertEqual(len(mock.requests), 2)
        self.assertNotIn("stream_options", mock.requests[1])

    def test_http_error_becomes_model_error(self):
        with MockOpenAI([{"status": 400, "body": "bad request"}]) as mock:
            with self.assertRaises(sq.ModelError) as ctx:
                sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=False)
        self.assertEqual(ctx.exception.status, 400)
        self.assertIn("bad request", ctx.exception.body)

    def test_extra_request_fields_are_sent_and_cannot_override_core_fields(self):
        with MockOpenAI([{"content": "ok", "tool_calls": []}]) as mock:
            sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": "", "extra": {"seed": 7, "temperature": 0, "model": "hijack", "messages": []}}, MSGS, [], stream=False)
        body = mock.requests[0]
        self.assertEqual(body["seed"], 7)
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(body["model"], "mock")
        self.assertEqual(body["messages"], MSGS)

    def test_api_key_is_read_from_the_environment(self):
        os.environ["SQ_TEST_KEY"] = "secret"
        self.addCleanup(os.environ.pop, "SQ_TEST_KEY", None)
        with MockOpenAI([{"content": "ok", "tool_calls": []}]) as mock:
            sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": "SQ_TEST_KEY"}, MSGS, [], stream=False)
        self.assertEqual(mock.auth[0], "Bearer secret")

    def test_tool_failures_are_text(self):
        harness = sq.Harness("p", {"boom": sq.Tool("boom", lambda: 1 / 0, {}, "x.py")}, {}, {})
        self.assertTrue(sq.run_tool(harness, "missing", {}).startswith("[error] no tool named missing"))
        self.assertTrue(sq.run_tool(harness, "boom", {}).startswith("[error] ZeroDivisionError"))

    def test_bash_runs_a_command(self):
        out = sq.run_tool(self.harness, "bash", {"command": 'python -c "print(6*7)"'})
        self.assertIn("42", out)
        self.assertNotIn("[exit", out)

    def test_bash_runs_a_heredoc(self):
        out = sq.run_tool(self.harness, "bash", {"command": "cat <<'EOF'\nline one\nline two\nEOF"})
        self.assertIn("line one\nline two", out.replace("\r\n", "\n"))

    def test_bash_reports_exit_code_and_timeout(self):
        failed = sq.run_tool(self.harness, "bash", {"command": 'python -c "import sys; sys.exit(3)"'})
        self.assertIn("[exit 3]", failed)
        slow = sq.run_tool(self.harness, "bash", {"command": 'python -c "import time; time.sleep(5)"', "timeout": 1})
        self.assertIn("[timeout after 1s]", slow)

    def test_malformed_response_becomes_model_error(self):
        for raw in ("[1,2,3]", '{"choices": "x"}', '{"choices": [{"message": "text"}]}'):
            with MockOpenAI([{"raw": raw}]) as mock:
                with self.assertRaises(sq.ModelError):
                    sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=False)
        with MockOpenAI([{"raw": "null"}]) as mock:
            with self.assertRaises(sq.ModelError):
                sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=True)

    def test_truncated_response_is_an_error(self):
        for stream in (True, False):
            with MockOpenAI([{"content": "hello", "tool_calls": [], "cut": True}]) as mock:
                with self.assertRaises(sq.ModelError):
                    sq.call_model({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}, MSGS, [], stream=stream)
