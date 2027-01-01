import json
import tempfile
import unittest
from pathlib import Path

import sq

ROOT = Path(__file__).resolve().parent.parent


class TraceTest(unittest.TestCase):
    def test_trace_builds_a_standalone_page(self):
        if not all((ROOT / "viewer" / name).exists() for name in ("index.html", "viewer.css", "viewer.js")):
            self.skipTest("viewer/ is not built yet")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "trace.html"
            sq.trace(ROOT / "tests" / "fixtures" / "journal.jsonl", out)
            html = out.read_text(encoding="utf-8")
        opening = '<script type="application/json" id="trace">'
        start = html.index(opening) + len(opening)
        events = json.loads(html[start:html.index("</script>", start)])
        self.assertEqual(events[-1]["type"], "end")
        for marker in ("DATA_JSON", "/*STYLES*/", "/*APP*/"):
            self.assertNotIn(marker, html)
        self.assertNotIn('src="http', html)
        self.assertNotIn('href="http', html)

    def test_unreadable_lines_are_skipped_and_markers_in_data_survive(self):
        if not all((ROOT / "viewer" / name).exists() for name in ("index.html", "viewer.css", "viewer.js")):
            self.skipTest("viewer/ is not built yet")
        text = (ROOT / "tests" / "fixtures" / "journal.jsonl").read_text(encoding="utf-8")
        text += json.dumps({"t": 1, "type": "note", "turn": 1, "text": "/*APP*/ and /*STYLES*/ and </script>"}) + "\n"
        text += '{"t": 2, "type": "no'
        with tempfile.TemporaryDirectory() as tmp:
            journal = Path(tmp) / "journal.jsonl"
            journal.write_text(text, encoding="utf-8")
            out = Path(tmp) / "trace.html"
            count, unreadable = sq.trace(journal, out)
            html = out.read_text(encoding="utf-8")
        self.assertEqual(unreadable, 1)
        self.assertEqual(count, 37)
        opening = '<script type="application/json" id="trace">'
        start = html.index(opening) + len(opening)
        events = json.loads(html[start:html.index("</script>", start)])
        self.assertEqual(events[-1]["text"], "/*APP*/ and /*STYLES*/ and </script>")
