import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))

import arms
import sq
from mock_openai import MockOpenAI


class ArmsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def prompt(self):
        return (self.root / ".sq" / "prompt.md").read_text(encoding="utf-8")

    def test_arm_a_uses_the_freehand_prompt_and_freezes(self):
        opts = arms.prepare("A", self.root)
        self.assertTrue(opts["freeze"])
        prompt = self.prompt()
        self.assertIn("You are a coding agent.", prompt)
        self.assertIn(".sq/transcript.json", prompt)
        self.assertNotIn("{transcript_path}", prompt)
        self.assertNotIn("{image_part}", prompt)
        self.assertNotIn("Your harness is the folder", prompt)
        harness, notes = sq.load_harness(sq.State(self.root), None)
        self.assertEqual(notes, [])
        self.assertEqual(sorted(harness.tools), ["bash"])

    def test_arm_c_adds_one_paragraph_and_reloads(self):
        opts = arms.prepare("C", self.root)
        self.assertFalse(opts["freeze"])
        prompt = self.prompt()
        self.assertIn("You are a coding agent.", prompt)
        self.assertEqual(prompt.count("Your harness is the folder .sq/"), 1)
        self.assertEqual(prompt.count("You are a coding agent."), 1)

    def test_arm_cf_is_c_with_a_frozen_harness(self):
        opts = arms.prepare("Cf", self.root)
        self.assertTrue(opts["freeze"])
        self.assertNotIn("state_class", opts)
        prompt = self.prompt()
        self.assertIn("You are a coding agent.", prompt)
        self.assertEqual(prompt.count("Your harness is the folder .sq/"), 1)

    def test_restricted_replaces_the_shell_in_every_arm(self):
        for arm in ("A", "B", "C", "Cf"):
            root = self.root / arm
            root.mkdir()
            arms.prepare(arm, root, restricted=True)
            shell = (root / ".sq" / "tools" / "bash.py").read_text(encoding="utf-8")
            self.assertIn("ALLOWED = (", shell)
            harness, notes = sq.load_harness(sq.State(root), None)
            self.assertEqual(notes, [])
            self.assertIn("only into .sq/", harness.tools["bash"].schema["function"]["description"])
        self.assertEqual(sorted(harness.tools), ["bash"])

    def test_restricted_arm_b_writes_only_into_the_harness_folder(self):
        root = self.root / "B"
        root.mkdir()
        arms.prepare("B", root, restricted=True)
        harness, notes = sq.load_harness(sq.State(root), None)
        self.assertEqual(notes, [])
        self.assertEqual(sorted(harness.tools), ["bash", "grep", "list_dir", "read_file", "write_file"])
        self.assertIn("only inside .sq/", harness.tools["write_file"].schema["function"]["description"])
        write = harness.tools["write_file"].fn
        self.assertTrue(write(".sq/notes.md", "x").startswith("wrote"))
        self.assertTrue(write("out/x.txt", "x").startswith("[error]"))
        self.assertTrue(write(".sq/../out/y.txt", "x").startswith("[error]"))
        self.assertFalse((root / "out").exists())
        self.assertEqual((root / ".sq" / "notes.md").read_text(encoding="utf-8"), "x")
        (root / "data.txt").write_text("1\n", encoding="utf-8")
        self.assertEqual(harness.tools["read_file"].fn("data.txt"), "1\n")

    def test_arm_b_has_the_preset_tools_and_a_fixed_timeout(self):
        opts = arms.prepare("B", self.root)
        self.assertTrue(opts["freeze"])
        self.assertIs(opts["state_class"], arms.FrozenTranscript)
        harness, notes = sq.load_harness(sq.State(self.root), None)
        self.assertEqual(notes, [])
        self.assertEqual(sorted(harness.tools), ["bash", "grep", "list_dir", "read_file", "write_file"])
        self.assertEqual(sorted(harness.tools["bash"].schema["function"]["parameters"]["properties"]), ["command"])
        self.assertIn("before_turn", harness.hooks)
        self.assertNotIn("should_stop", harness.hooks)
        self.assertEqual(harness.hooks["meter"]({"turn": 1, "context": 1}), "")
        self.assertIsNone(harness.hooks["before_turn"]({"turn": 1, "context": 100}))
        self.assertFalse((self.root / ".sq" / ".compacted.json").exists())
        self.assertNotIn(".sq", self.prompt())

    def test_arm_b_ignores_model_edits_of_the_transcript(self):
        arms.prepare("B", self.root)
        state = arms.FrozenTranscript(self.root)
        state.append({"role": "user", "content": "task"})
        (self.root / ".sq" / "transcript.json").write_text("[]", encoding="utf-8")
        self.assertEqual(state.load_checked(), [{"role": "user", "content": "task"}])

    def test_arm_b_applies_compaction_once(self):
        arms.prepare("B", self.root, window=100)
        state = arms.FrozenTranscript(self.root)
        messages = [{"role": "user", "content": f"m{i}"} for i in range(10)]
        state.save_transcript(messages)
        with MockOpenAI([{"content": "SUMMARY", "tool_calls": []}]) as mock:
            (self.root / ".sq" / "config.json").write_text(json.dumps({"model": "mock", "base_url": mock.base_url, "api_key_env": ""}), encoding="utf-8")
            harness, _ = sq.load_harness(sq.State(self.root), None)
            harness.hooks["before_turn"]({"turn": 3, "context": 500})
        self.assertEqual(len(mock.requests), 1)
        compacted = state.load_checked()
        self.assertEqual(len(compacted), 7)
        self.assertEqual(compacted[2]["content"], "[summary of earlier turns] SUMMARY")
        self.assertEqual(state.load_checked(), compacted)
