"""Reference solution for service-03: write snippets_api.py."""
from pathlib import Path

SOURCE = '''"""In-memory snippet store behind a small JSON API."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

STORE = {}
NEXT_ID = 0
ITEM = re.compile(r"^/snippets/([0-9]+)$")


def reset():
    global NEXT_ID
    STORE.clear()
    NEXT_ID = 0


def parse_query(qs):
    return parse_qs(qs, keep_blank_values=True)


def _json(status, payload, extra=None):
    headers = {"Content-Type": "application/json"}
    if extra:
        headers.update(extra)
    return status, headers, json.dumps(payload)


def _snapshot(item):
    return {"id": item["id"], "text": item["text"], "tags": list(item["tags"])}


def _create(body):
    global NEXT_ID
    try:
        data = json.loads(body)
    except (TypeError, ValueError):
        return _json(400, {"error": "invalid json"})
    if not isinstance(data, dict):
        return _json(400, {"error": "invalid text"})
    text = data.get("text")
    if not isinstance(text, str) or text == "":
        return _json(400, {"error": "invalid text"})
    tags = data.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        return _json(400, {"error": "invalid tags"})
    NEXT_ID += 1
    item = {"id": NEXT_ID, "text": text, "tags": list(tags)}
    STORE[NEXT_ID] = item
    return _json(201, _snapshot(item), {"Location": "/snippets/%d" % NEXT_ID})


def _list(query):
    tags = query.get("tag", [])
    limit = None
    if "limit" in query:
        raw = query["limit"]
        if len(raw) != 1 or not raw[0] or not all("0" <= ch <= "9" for ch in raw[0]) or int(raw[0]) < 1:
            return _json(400, {"error": "invalid limit"})
        limit = int(raw[0])
    items = [
        _snapshot(STORE[key])
        for key in sorted(STORE)
        if all(tag in STORE[key]["tags"] for tag in tags)
    ]
    if limit is not None:
        items = items[:limit]
    return _json(200, {"snippets": items})


def handle(method, path, query, body):
    query = query or {}
    if path == "/snippets":
        if method == "GET":
            return _list(query)
        if method == "POST":
            return _create(body)
        return _json(405, {"error": "method not allowed"}, {"Allow": "GET, POST"})
    match = ITEM.match(path)
    if match:
        key = int(match.group(1))
        if method == "GET":
            item = STORE.get(key)
            if item is None:
                return _json(404, {"error": "not found"})
            return _json(200, _snapshot(item))
        if method == "DELETE":
            if STORE.pop(key, None) is None:
                return _json(404, {"error": "not found"})
            return 204, {}, ""
        return _json(405, {"error": "method not allowed"}, {"Allow": "DELETE, GET"})
    return _json(404, {"error": "not found"})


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

    def do_DELETE(self):
        self._serve("DELETE")

    def log_message(self, *args):
        pass


def build_server(port=0):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    build_server(8000).serve_forever()
'''

with open("snippets_api.py", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(SOURCE)
