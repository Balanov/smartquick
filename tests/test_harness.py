import tempfile
import unittest
from pathlib import Path

import sq

GREET = 'def greet(name: str) -> str:\n    """Say hi."""\n    return "hi " + name\n'


class HarnessTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = sq.State(Path(self.tmp.name))
        self.state.init()

    def tool(self, name, text):
        (self.state.dir / "tools" / name).write_text(text, encoding="utf-8")

    def test_new_tool_file_becomes_a_tool(self):
        self.tool("greet.py", GREET)
        harness, notes = sq.load_harness(self.state, None)
        self.assertEqual(notes, [])
        self.assertIn("greet", harness.tools)
        self.assertIn("bash", harness.tools)
        self.assertEqual(harness.tools["greet"].schema["function"]["description"], "Say hi.")
        self.assertEqual(harness.tools["greet"].fn("Ann"), "hi Ann")

    def test_changed_tool_replaces_the_previous_one(self):
        self.tool("greet.py", GREET)
        first, _ = sq.load_harness(self.state, None)
        self.tool("greet.py", GREET.replace("hi ", "hello "))
        second, notes = sq.load_harness(self.state, first)
        self.assertEqual(notes, [])
        self.assertEqual(second.tools["greet"].fn("Ann"), "hello Ann")

    def test_broken_tool_is_rolled_back_and_quarantined(self):
        self.tool("greet.py", GREET)
        first, _ = sq.load_harness(self.state, None)
        self.tool("greet.py", "def greet(name: str) -> str\n    return 1\n")
        second, notes = sq.load_harness(self.state, first)
        self.assertEqual(len(notes), 1)
        self.assertIn("tools/greet.py failed to load", notes[0])
        self.assertEqual(second.tools["greet"].fn("Ann"), "hi Ann")
        self.assertEqual((self.state.dir / "tools" / "greet.py").read_text(encoding="utf-8"), GREET)
        broken = list((self.state.dir / "broken").iterdir())
        self.assertEqual(len(broken), 1)
        self.assertIn("return 1", broken[0].read_text(encoding="utf-8"))

    def test_new_broken_tool_file_is_dropped(self):
        self.tool("oops.py", "def oops(:\n")
        harness, notes = sq.load_harness(self.state, None)
        self.assertNotIn("oops", harness.tools)
        self.assertFalse((self.state.dir / "tools" / "oops.py").exists())
        self.assertEqual(len(notes), 1)
        self.assertIn("the file was removed", notes[0])

    def test_deleted_tool_disappears(self):
        self.tool("greet.py", GREET)
        first, _ = sq.load_harness(self.state, None)
        (self.state.dir / "tools" / "greet.py").unlink()
        second, notes = sq.load_harness(self.state, first)
        self.assertEqual(notes, [])
        self.assertNotIn("greet", second.tools)

    def test_broken_loop_keeps_previous_hooks(self):
        good = 'def should_stop(state):\n    return "again"\n'
        self.state.path("loop.py").write_text(good, encoding="utf-8")
        first, _ = sq.load_harness(self.state, None)
        self.state.path("loop.py").write_text("def should_stop(state)\n", encoding="utf-8")
        second, notes = sq.load_harness(self.state, first)
        self.assertEqual(len(notes), 1)
        self.assertEqual(second.hooks["should_stop"]({}), "again")
        self.assertEqual(self.state.path("loop.py").read_text(encoding="utf-8"), good)

    def test_tool_schema_from_type_hints(self):
        def f(a: str, b: int = 1, c: list[str] | None = None, d: bool = False, e: float = 0.5):
            """Doc."""

        schema = sq.tool_schema(f)["function"]
        self.assertEqual(schema["name"], "f")
        self.assertEqual(schema["description"], "Doc.")
        self.assertEqual(schema["parameters"]["required"], ["a"])
        properties = schema["parameters"]["properties"]
        self.assertEqual(properties["a"], {"type": "string"})
        self.assertEqual(properties["b"], {"type": "integer"})
        self.assertEqual(properties["c"], {"type": "array", "items": {"type": "string"}})
        self.assertEqual(properties["d"], {"type": "boolean"})
        self.assertEqual(properties["e"], {"type": "number"})

    def test_broken_files_with_the_same_name_do_not_collide(self):
        self.state.path("loop.py").write_text("def should_stop(state)\n", encoding="utf-8")
        self.tool("loop.py", "def x(:\n")
        harness, notes = sq.load_harness(self.state, None)
        self.assertEqual(len(notes), 2)
        names = sorted(p.name for p in (self.state.dir / "broken").iterdir())
        self.assertEqual(names, ["0000-loop.py", "0000-tools__loop.py"])
