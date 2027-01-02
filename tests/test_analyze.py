import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))

import analyze


class EditDetailsTest(unittest.TestCase):
    """The list of harness edits survives a journal that is not byte-clean."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.results = Path(self.tmp.name)

    def run_record(self, arm, task, journal):
        return {"arm": arm, "task": task, "solved": False, "journal": journal}

    def test_unreadable_lines_are_skipped(self):
        journal = self.results / "a.jsonl"
        journal.write_bytes(
            json.dumps({"type": "edit", "kind": "tool", "action": "write", "path": "tools/check.py"}).encode("utf-8") + b"\n"
            + b'{"type": "edit", "kind": "pro'  # a process tree killed mid-write leaves this
            + b"\n[1, 2, 3]\n"
            + b'{"type": "note", "text": "\xff\xfe"}\n'
        )
        details = analyze.edit_details([self.run_record("C", "spec-01", str(journal))], self.results)
        self.assertEqual(details, [{"arm": "C", "kind": "tool", "action": "write", "count": 1, "where": [{"task": "spec-01", "path": "tools/check.py", "solved": False}]}])

    def test_line_separator_inside_a_string_does_not_split_an_event(self):
        journal = self.results / "c.jsonl"
        events = [
            {"type": "model", "turn": 1, "content": "a\u2028b", "tool_calls": []},
            {"type": "edit", "kind": "tool", "action": "write", "path": "tools/check.py", "diff": "x\u2028y"},
        ]
        journal.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8")
        details = analyze.edit_details([self.run_record("C", "spec-02", str(journal))], self.results)
        self.assertEqual([(d["arm"], d["kind"], d["count"]) for d in details], [("C", "tool", 1)])

    def test_relative_and_missing_journals(self):
        (self.results / "b.jsonl").write_text(json.dumps({"type": "edit", "kind": "prompt", "action": "write", "path": "prompt.md"}) + "\n", encoding="utf-8")
        runs = [self.run_record("C", "data-01", "b.jsonl"), self.run_record("A", "data-01", "nope.jsonl"), {"arm": "B", "task": "data-01", "solved": False}]
        details = analyze.edit_details(runs, self.results)
        self.assertEqual([(d["arm"], d["kind"], d["count"]) for d in details], [("C", "prompt", 1)])
