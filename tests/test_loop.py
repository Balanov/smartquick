import json
import tempfile
import unittest
from pathlib import Path

import sq
from mock_openai import MockOpenAI

GREET = 'def greet(name: str) -> str:\n    """Say hi."""\n    return "hi " + name\n'
ECHO = [{"name": "bash", "arguments": {"command": "echo ok"}}]


class LoopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def options(self, mock, **extra):
        return dict({"model": "mock", "base_url": mock.base_url, "api_key_env": "", "stream": False, "quiet": True, "max_turns": 10}, **extra)

    def loop(self, replies, **extra):
        with MockOpenAI(replies) as mock:
            result = sq.run("do it", self.root, self.options(mock, **extra))
            return result, mock, sq.State(self.root).load_transcript(), self.journal()

    def journal(self):
        text = (self.root / ".sq" / "journal.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines()]

    def tool(self, name, text):
        (self.root / ".sq" / "tools" / name).write_text(text, encoding="utf-8")

    def test_tool_written_by_model_is_native_next_turn(self):
        replies = [
            {"content": "adding a tool", "tool_calls": ECHO, "side_effect": lambda body: self.tool("greet.py", GREET)},
            {"content": "", "tool_calls": [{"name": "greet", "arguments": {"name": "Ann"}}]},
            {"content": "done: hi Ann", "tool_calls": []},
        ]
        result, mock, transcript, events = self.loop(replies)
        self.assertEqual(result["reason"], "stop")
        self.assertEqual(result["answer"], "done: hi Ann")
        self.assertIn("greet", [t["function"]["name"] for t in mock.requests[1]["tools"]])
        results = [m["content"] for m in transcript if m["role"] == "tool"]
        self.assertIn("ok", results[0])
        self.assertEqual(results[1], "hi Ann")
        self.assertTrue(any(e["type"] == "edit" and e["path"] == "tools/greet.py" and e["action"] == "created" for e in events))

    def test_reasoning_content_is_sent_back_with_the_assistant_message(self):
        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "reasoning": "plan: echo"},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(result["reason"], "stop")
        assistant = [m for m in transcript if m["role"] == "assistant"][0]
        self.assertEqual(assistant["reasoning_content"], "plan: echo")
        sent = [m for m in mock.requests[1]["messages"] if m.get("role") == "assistant"][0]
        self.assertEqual(sent["reasoning_content"], "plan: echo")

    def test_prompt_edit_is_picked_up(self):
        def edit_prompt(body):
            (self.root / ".sq" / "prompt.md").write_text("NEW PROMPT", encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": edit_prompt},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(mock.requests[0]["messages"][0]["content"], sq.DEFAULT_PROMPT)
        self.assertEqual(mock.requests[1]["messages"][0]["content"], "NEW PROMPT")
        self.assertTrue(any(e["type"] == "edit" and e["kind"] == "prompt" and e["action"] == "changed" for e in events))

    def test_should_stop_hook_continues(self):
        def write_loop(body):
            (self.root / ".sq" / "loop.py").write_text('def should_stop(state):\n    return "tests still fail" if state["turn"] < 3 else True\n', encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": write_loop},
            {"content": "finished", "tool_calls": []},
            {"content": "really finished", "tool_calls": []},
        ])
        self.assertEqual(result["turns"], 3)
        self.assertEqual(result["answer"], "really finished")
        self.assertIn("[sq] tests still fail", [m["content"] for m in transcript])

    def test_broken_tool_is_rolled_back_and_reported(self):
        replies = [
            {"content": "", "tool_calls": ECHO, "side_effect": lambda body: self.tool("x.py", "def x(a: int) -> int\n    return a\n")},
            {"content": "done", "tool_calls": []},
        ]
        result, mock, transcript, events = self.loop(replies)
        self.assertNotIn("x", [t["function"]["name"] for t in mock.requests[1]["tools"]])
        self.assertTrue(any("failed to load" in m["content"] for m in transcript if m["role"] == "user"))
        self.assertEqual(len(list((self.root / ".sq" / "broken").iterdir())), 1)
        self.assertFalse((self.root / ".sq" / "tools" / "x.py").exists())
        self.assertTrue(any(e["type"] == "edit" and e["action"] == "broken" for e in events))

    def test_failing_hook_does_not_crash_the_loop(self):
        def write_loop(body):
            (self.root / ".sq" / "loop.py").write_text('def before_turn(state):\n    raise RuntimeError("boom")\n\n\ndef should_stop(state):\n    raise RuntimeError("bang")\n', encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": write_loop},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(result["reason"], "stop")
        self.assertEqual(result["answer"], "done")
        said = [m["content"] for m in transcript if m["role"] == "user"]
        self.assertTrue(any("hook before_turn failed" in s for s in said))
        self.assertTrue(any("hook should_stop failed" in s for s in said))

    def test_freeze_ignores_new_tools(self):
        replies = [
            {"content": "", "tool_calls": ECHO, "side_effect": lambda body: self.tool("greet.py", GREET)},
            {"content": "done", "tool_calls": []},
        ]
        result, mock, transcript, events = self.loop(replies, freeze=True)
        self.assertNotIn("greet", [t["function"]["name"] for t in mock.requests[1]["tools"]])
        self.assertEqual(mock.requests[0]["messages"][0]["content"], sq.DEFAULT_FROZEN_PROMPT)

    def test_model_edit_of_transcript_is_kept(self):
        def prune(body):
            path = self.root / ".sq" / "transcript.json"
            messages = json.loads(path.read_text(encoding="utf-8"))
            path.write_text(json.dumps(messages[1:]), encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": prune},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual([m["role"] for m in mock.requests[1]["messages"]], ["system", "assistant", "tool", "user"])
        self.assertTrue(any(e["type"] == "edit" and e["kind"] == "transcript" and e["action"] == "changed" for e in events))

    def test_invalid_transcript_is_rolled_back(self):
        def corrupt(body):
            (self.root / ".sq" / "transcript.json").write_text('[{"role": "tool", "tool_call_id": "zzz", "content": "x"}]', encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": corrupt},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(result["reason"], "stop")
        self.assertTrue(any("transcript.json was invalid" in m["content"] for m in transcript if m["role"] == "user"))
        self.assertEqual([m["role"] for m in mock.requests[1]["messages"]], ["system", "user", "user", "assistant", "tool", "user"])

    def test_meter_and_journal(self):
        result, mock, transcript, events = self.loop(
            [{"content": "working", "tool_calls": ECHO}, {"content": "done", "tool_calls": []}],
            prices={"mock": {"in": 1.0, "out": 2.0}},
        )
        self.assertAlmostEqual(result["cost"], (200 * 1.0 + 20 * 2.0) / 1e6)
        self.assertEqual(result["usage"], {"input": 200, "output": 20, "cached": 0})
        kinds = [e["type"] for e in events]
        for kind in ("start", "turn", "model", "tool", "meter", "checkpoint", "end"):
            self.assertIn(kind, kinds)
        self.assertEqual(events[-1]["reason"], "stop")
        self.assertTrue(any(m["role"] == "user" and m["content"].startswith("[sq] turn 1 |") for m in transcript))

    def test_max_turns(self):
        replies = [{"content": "", "tool_calls": ECHO} for _ in range(4)]
        result, mock, transcript, events = self.loop(replies, max_turns=2)
        self.assertEqual(result["reason"], "max_turns")
        self.assertEqual(result["turns"], 2)
        self.assertEqual(len(mock.requests), 2)

    def test_api_error_ends_the_run(self):
        result, mock, transcript, events = self.loop([{"status": 500, "body": "server exploded"}])
        self.assertEqual(result["reason"], "api_error")
        self.assertEqual(events[-1]["reason"], "api_error")

    def test_streaming_run(self):
        result, mock, transcript, events = self.loop(
            [{"content": "hello", "tool_calls": ECHO}, {"content": "done", "tool_calls": []}], stream=True
        )
        self.assertEqual(result["reason"], "stop")
        self.assertTrue(mock.requests[0]["stream"])
        self.assertEqual(transcript[1]["content"], "hello")

    def test_state_class_is_used(self):
        seen = []

        class MyState(sq.State):
            def __init__(self, workdir):
                super().__init__(workdir)
                seen.append(self)

        with MockOpenAI([{"content": "done", "tool_calls": []}]) as mock:
            result = sq.run("do it", self.root, self.options(mock), state_class=MyState)
        self.assertEqual(result["reason"], "stop")
        self.assertEqual(len(seen), 1)

    def test_continue_keeps_the_transcript(self):
        with MockOpenAI([{"content": "", "tool_calls": ECHO}, {"content": "first", "tool_calls": []}]) as mock:
            sq.run("task one", self.root, self.options(mock))
        with MockOpenAI([{"content": "", "tool_calls": ECHO}, {"content": "second", "tool_calls": []}]) as mock:
            sq.run("task two", self.root, self.options(mock, **{"continue": True}))
        said = [m["content"] for m in mock.requests[0]["messages"] if m["role"] == "user"]
        self.assertIn("task one", said)
        self.assertIn("task two", said)
        self.assertEqual(sorted(p.name for p in (self.root / ".sq" / "checkpoints").iterdir()), ["0001", "0002"])

    def test_transport_failure_ends_with_api_error(self):
        result, mock, transcript, events = self.loop([{"raw": "[1,2,3]"}])
        self.assertEqual(result["reason"], "api_error")
        self.assertEqual(events[-1]["reason"], "api_error")

    def test_system_exit_in_model_code_is_contained(self):
        def write_files(body):
            (self.root / ".sq" / "loop.py").write_text("import sys\n\ndef before_turn(state):\n    sys.exit(9)\n", encoding="utf-8")
            self.tool("quitter.py", "import sys\n\ndef quit_now() -> str:\n    \"\"\"Exit.\"\"\"\n    sys.exit(5)\n")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": write_files},
            {"content": "", "tool_calls": [{"name": "quit_now", "arguments": {}}]},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(result["reason"], "stop")
        said = [m["content"] for m in transcript if m["role"] == "user"]
        self.assertTrue(any("hook before_turn failed (SystemExit: 9)" in s for s in said))
        self.assertIn("[error] SystemExit: 5", [m["content"] for m in transcript if m["role"] == "tool"])

    def test_system_exit_at_import_is_a_broken_file(self):
        def write_loop(body):
            (self.root / ".sq" / "loop.py").write_text("import sys\nsys.exit(3)\n", encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": write_loop},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(result["reason"], "stop")
        said = [m["content"] for m in transcript if m["role"] == "user"]
        self.assertTrue(any("loop.py failed to load (SystemExit: 3)" in s for s in said))
        self.assertEqual(len(list((self.root / ".sq" / "broken").iterdir())), 1)

    def test_transcript_reset_mid_turn_stays_valid(self):
        def reset(body):
            (self.root / ".sq" / "transcript.json").write_text("[]", encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": reset},
            {"content": "done", "tool_calls": []},
        ])
        self.assertEqual(result["reason"], "stop")
        self.assertIsNone(sq.State.validate_transcript(transcript, final=True))
        self.assertEqual([m["role"] for m in transcript[:2]], ["assistant", "tool"])
        self.assertTrue(any(e["type"] == "edit" and e["kind"] == "transcript" and e["action"] == "changed" for e in events))

    def test_bad_config_types_fall_back_to_defaults(self):
        (self.root / ".sq").mkdir()
        (self.root / ".sq" / "config.json").write_text(json.dumps({"max_turns": "lots", "prices": {"mock": "free"}}), encoding="utf-8")
        result, mock, transcript, events = self.loop([{"content": "done", "tool_calls": []}])
        self.assertEqual(result["reason"], "stop")
        self.assertEqual(result["cost"], 0.0)

    def test_meter_hook_result_is_always_text(self):
        def write_loop(body):
            (self.root / ".sq" / "loop.py").write_text('def meter(state):\n    return {"turn": state["turn"]}\n', encoding="utf-8")

        result, mock, transcript, events = self.loop([
            {"content": "", "tool_calls": ECHO, "side_effect": write_loop},
            {"content": "done", "tool_calls": []},
        ])
        self.assertTrue(all(isinstance(m["content"], str) for m in transcript if m["role"] == "user"))
