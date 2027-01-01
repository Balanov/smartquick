"""Reference solution for service-01: write ping_api.py."""
from pathlib import Path

SOURCE = '''"""Small JSON API: health, greeting and echo."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

ALLOWED = {"/health": "GET", "/greet": "GET", "/echo": "POST"}


def _json(status, payload, extra=None):
    headers = {"Content-Type": "application/json"}
    if extra:
        headers.update(extra)
    return status, headers, json.dumps(payload)


def handle(method, path, query, body):
    allowed = ALLOWED.get(path)
    if allowed is None:
        return _json(404, {"error": "not found"})
    if method != allowed:
        return _json(405, {"error": "method not allowed"}, {"Allow": allowed})
    if path == "/health":
        return _json(200, {"status": "ok"})
    if path == "/greet":
        name = (query or {}).get("name", "")
        if not name:
            return _json(400, {"error": "missing name"})
        return _json(200, {"message": "Hello, " + name + "!"})
    try:
        value = json.loads(body)
    except (TypeError, ValueError):
        return _json(400, {"error": "invalid json"})
    return _json(200, value)


class Handler(BaseHTTPRequestHandler):
    def _serve(self, method):
        parts = urlsplit(self.path)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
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

with open("ping_api.py", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(SOURCE)
