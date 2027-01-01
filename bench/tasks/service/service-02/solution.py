"""Reference solution for service-02: write toolkit_api.py and test_toolkit_api.py."""
SOURCE = '''"""Small JSON API: about, join and split."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

ALLOWED = {"/about": "GET", "/join": "GET", "/split": "POST"}


def parse_query(qs):
    return parse_qs(qs, keep_blank_values=True)


def _json(status, payload, extra=None):
    headers = {"Content-Type": "application/json"}
    if extra:
        headers.update(extra)
    return status, headers, json.dumps(payload)


def handle(method, path, query, body):
    query = query or {}
    allowed = ALLOWED.get(path)
    if allowed is None:
        return _json(404, {"error": "not found"})
    if method != allowed:
        return _json(405, {"error": "method not allowed"}, {"Allow": allowed})
    if path == "/about":
        return _json(200, {"name": "toolkit", "routes": ["GET /about", "GET /join", "POST /split"]})
    if path == "/join":
        parts = query.get("part") or []
        if not parts:
            return _json(400, {"error": "missing part"})
        separators = query.get("sep") or []
        separator = separators[0] if separators else "-"
        if separator == "":
            return _json(400, {"error": "bad sep"})
        return _json(200, {"result": separator.join(parts)})
    try:
        data = json.loads(body)
    except (TypeError, ValueError):
        return _json(400, {"error": "invalid json"})
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        return _json(400, {"error": "bad text"})
    separator = data.get("sep", "-")
    if not isinstance(separator, str) or separator == "":
        return _json(400, {"error": "bad sep"})
    return _json(200, {"parts": data["text"].split(separator)})


class Handler(BaseHTTPRequestHandler):
    def _serve(self, method):
        parts = urlsplit(self.path)
        query = parse_query(parts.query)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length else ""
        status, headers, text = handle(method, parts.path, query, body)
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        if text:
            self.wfile.write(text.encode("utf-8"))

    def do_GET(self):
        self._serve("GET")

    def do_POST(self):
        self._serve("POST")

    def log_message(self, *args):
        pass


def build_server(port=0):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    build_server(8000).serve_forever()
'''

TESTS = '''import json
import unittest

import toolkit_api


class ParseQueryTest(unittest.TestCase):
    def test_empty_string(self):
        self.assertEqual(toolkit_api.parse_query(""), {})

    def test_repeated_names(self):
        self.assertEqual(toolkit_api.parse_query("part=a&part=b&sep=+"), {"part": ["a", "b"], "sep": [" "]})

    def test_blank_and_encoded(self):
        self.assertEqual(toolkit_api.parse_query("x=&q=a+b&p=a%2Fb"), {"x": [""], "q": ["a b"], "p": ["a/b"]})


class HandleTest(unittest.TestCase):
    def test_about(self):
        status, headers, body = toolkit_api.handle("GET", "/about", {}, "")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["name"], "toolkit")
        self.assertEqual(headers["Content-Type"], "application/json")

    def test_join(self):
        status, headers, body = toolkit_api.handle("GET", "/join", {"part": ["a", "b"]}, "")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"result": "a-b"})
        status, headers, body = toolkit_api.handle("GET", "/join", {}, "")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body), {"error": "missing part"})

    def test_split(self):
        status, headers, body = toolkit_api.handle("POST", "/split", {}, '{"text": "a-b-c"}')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"parts": ["a", "b", "c"]})
        status, headers, body = toolkit_api.handle("POST", "/split", {}, "{oops")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body), {"error": "invalid json"})

    def test_errors(self):
        status, headers, body = toolkit_api.handle("GET", "/nope", {}, "")
        self.assertEqual(status, 404)
        status, headers, body = toolkit_api.handle("POST", "/about", {}, "")
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "GET")


if __name__ == "__main__":
    unittest.main()
'''

for name, text in (("toolkit_api.py", SOURCE), ("test_toolkit_api.py", TESTS)):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
