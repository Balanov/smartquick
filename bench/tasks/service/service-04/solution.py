"""Reference solution for service-04: write kv_api.py."""
from pathlib import Path

SOURCE = '''"""In-memory key-value store of JSON values behind a small JSON API."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

STORE = {}


def reset():
    STORE.clear()


def _json(status, payload, extra=None):
    headers = {"Content-Type": "application/json"}
    if extra:
        headers.update(extra)
    return status, headers, json.dumps(payload)


def handle(method, path, query, body):
    method = method.upper()
    query = query or {}
    if path == "/kv":
        if method == "GET":
            return _list(query)
        return _json(405, {"error": "method not allowed"}, {"Allow": "GET"})
    if path.startswith("/kv/"):
        parts = path[len("/kv/"):].split("/")
        if len(parts) == 1 and parts[0]:
            return _item(method, parts[0], body)
        if len(parts) == 2 and parts[0] and parts[1] == "exists":
            key = parts[0]
            if method == "GET":
                return _json(200, {"key": key, "exists": key in STORE})
            return _json(405, {"error": "method not allowed"}, {"Allow": "GET"})
    return _json(404, {"error": "not found"})


def _list(query):
    prefix = query.get("prefix", "")
    order = query.get("sort", "asc")
    if order not in ("asc", "desc"):
        return _json(400, {"error": "invalid sort"})
    keys = sorted(key for key in STORE if key.startswith(prefix))
    if order == "desc":
        keys.reverse()
    return _json(200, {"keys": keys})


def _item(method, key, body):
    if method == "GET":
        if key not in STORE:
            return _json(404, {"error": "not found"})
        return _json(200, {"key": key, "value": STORE[key]})
    if method == "PUT":
        try:
            value = json.loads(body)
        except (TypeError, ValueError):
            return _json(400, {"error": "invalid json"})
        created = key not in STORE
        STORE[key] = value
        return _json(201 if created else 200, {"key": key, "value": value})
    if method == "DELETE":
        if key not in STORE:
            return _json(404, {"error": "not found"})
        del STORE[key]
        return 204, {}, ""
    return _json(405, {"error": "method not allowed"}, {"Allow": "DELETE, GET, PUT"})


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

    def do_PUT(self):
        self._serve("PUT")

    def do_DELETE(self):
        self._serve("DELETE")

    def log_message(self, *args):
        pass


def build_server(port=0):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    build_server(8000).serve_forever()
'''

with open("kv_api.py", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(SOURCE)
