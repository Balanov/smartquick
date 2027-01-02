import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))

import run_one


class JournalMetricsTest(unittest.TestCase):
    """A journal line is one JSON object: a Unicode separator inside a string does not end it."""

    def test_line_separator_inside_a_string_does_not_split_an_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = Path(tmp) / "journal.jsonl"
            events = [
                {"type": "model", "turn": 1, "content": "a\u2028b", "tool_calls": [{"name": "bash", "args": {"command": "x"}}]},
                {"type": "tool", "turn": 1, "name": "bash", "args": {"command": "x"}, "result": "ok"},
                {"type": "edit", "turn": 1, "path": "tools/check.py", "kind": "tool", "action": "created"},
            ]
            journal.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8")
            metrics = run_one.journal_metrics(journal)
        self.assertEqual(metrics["edits"]["tool"], 1)
        self.assertEqual(metrics["tool_calls"], 1)
