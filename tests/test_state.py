import tempfile
import unittest
from pathlib import Path

import sq

CALL = {"id": "c1", "type": "function", "function": {"name": "bash", "arguments": "{}"}}
OK = [
    {"role": "user", "content": "task"},
    {"role": "assistant", "content": None, "tool_calls": [CALL]},
    {"role": "tool", "tool_call_id": "c1", "content": "ok"},
]


class StateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = sq.State(Path(self.tmp.name))

    def test_init_seeds_files_once(self):
        self.state.init()
        for name in ("prompt.md", "loop.py", "tools/bash.py", "config.json"):
            self.assertTrue(self.state.path(name).exists(), name)
        self.state.path("prompt.md").write_text("mine", encoding="utf-8")
        self.state.init()
        self.assertEqual(self.state.path("prompt.md").read_text(encoding="utf-8"), "mine")

    def test_transcript_round_trip_one_message_per_line(self):
        self.state.init()
        self.state.save_transcript(OK)
        self.assertEqual(self.state.load_transcript(), OK)
        text = self.state.path("transcript.json").read_text(encoding="utf-8")
        self.assertEqual(len(text.strip().splitlines()), 5)

    def test_validate_transcript(self):
        self.assertIsNone(sq.State.validate_transcript(OK))
        self.assertIsNone(sq.State.validate_transcript(OK[:2]))          # mid-turn: the result is still coming
        self.assertIsNotNone(sq.State.validate_transcript(OK[:2], final=True))
        self.assertIsNotNone(sq.State.validate_transcript([OK[2]]))
        self.assertIsNotNone(sq.State.validate_transcript([{"content": "no role"}]))
        self.assertIsNotNone(sq.State.validate_transcript("not a list"))

    def test_broken_transcript_loads_as_none(self):
        self.state.init()
        self.state.path("transcript.json").write_text("{not json", encoding="utf-8")
        self.assertIsNone(self.state.load_transcript())

    def test_checkpoint_and_rollback_restore_bytes(self):
        self.state.init()
        self.state.save_transcript([{"role": "user", "content": "one"}])
        self.state.checkpoint(1)
        self.state.path("prompt.md").write_text("changed", encoding="utf-8")
        self.state.path("tools/extra.py").write_text("def extra():\n    pass\n", encoding="utf-8")
        self.state.save_transcript([{"role": "user", "content": "two"}])
        self.assertEqual(self.state.rollback(1), "0001")
        self.assertEqual(self.state.path("prompt.md").read_text(encoding="utf-8"), sq.DEFAULT_PROMPT)
        self.assertFalse(self.state.path("tools/extra.py").exists())
        self.assertEqual(self.state.load_transcript(), [{"role": "user", "content": "one"}])
        self.assertEqual(self.state.last_checkpoint(), 1)

    def test_load_checked_rolls_back_a_broken_edit(self):
        self.state.init()
        self.state.save_transcript(OK)
        self.state.path("transcript.json").write_text('[{"role": "tool", "tool_call_id": "zz", "content": "x"}]', encoding="utf-8")
        messages = self.state.load_checked(3)
        self.assertEqual(messages[:3], OK)
        self.assertIn("transcript.json was invalid", messages[3]["content"])
        self.assertEqual(len(list((self.state.dir / "broken").iterdir())), 1)

    def test_non_string_tool_call_id_is_invalid(self):
        self.assertIsNotNone(sq.State.validate_transcript([{"role": "tool", "tool_call_id": {"a": 1}, "content": "x"}]))
        self.state.init()
        self.state.save_transcript(OK)
        self.state.path("transcript.json").write_text('[{"role": "tool", "tool_call_id": {"a": 1}, "content": "x"}]', encoding="utf-8")
        messages = self.state.load_checked(4)
        self.assertEqual(messages[:3], OK)
        self.assertIn("does not answer a tool call", messages[3]["content"])

    def test_transcript_that_is_not_a_list_is_reported_as_such(self):
        self.state.init()
        self.state.path("transcript.json").write_text('{"role": "user"}', encoding="utf-8")
        messages = self.state.load_checked(0)
        self.assertIn("transcript is not a list", messages[0]["content"])
