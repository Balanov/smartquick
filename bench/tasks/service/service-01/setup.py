"""Create the initial state of task service-01: SPEC.md and test_ping_api.py."""
from pathlib import Path

SPEC = """# ping_api

A tiny JSON API in one module. Importing the module must not start a server,
write files or print anything.

## handle(method, path, query, body)

Pure function. Arguments:

- method: the HTTP method as an upper-case string, for example "GET".
- path: the request path, starting with "/" and without the query string.
- query: a dict mapping parameter names to their values (one string per
  name). A parameter that appears more than once keeps its last value;
  missing parameters have no key.
- body: the raw request body as text; "" when there is no body.

It returns a tuple (status, headers, body):

- status: an integer HTTP status code.
- headers: a dict of header names to string values. Every response has
  "Content-Type": "application/json".
- body: the response body as text, the JSON text of the object described
  below. JSON whitespace and key order are free.

Paths are compared exactly: "/health/" and "/Health" are unknown paths.
Errors are JSON objects of the shape {"error": "<code>"}.

## Routes

- GET /health -> 200, {"status": "ok"}. Query parameters are ignored.
- GET /greet -> the query parameter "name" is required and must not be the
  empty string. 200 with {"message": "Hello, <name>!"}; otherwise 400 with
  {"error": "missing name"}.
- POST /echo -> the body must be valid JSON. 200 with the same JSON value,
  re-serialised; any JSON value is allowed (object, array, string, number,
  true, false, null). An empty body or text that is not valid JSON gives 400
  with {"error": "invalid json"}.
- Any other path -> 404 with {"error": "not found"}, whatever the method.
- A known path with any method other than the one listed above -> 405 with
  {"error": "method not allowed"} and the header "Allow" holding the method
  the path allows: "GET" for /health and /greet, "POST" for /echo.

## build_server(port=0)

Returns an http.server.ThreadingHTTPServer instance (a subclass is fine)
bound to ("127.0.0.1", port); port 0 lets the system choose a free port. Its
request handler class is a subclass of http.server.BaseHTTPRequestHandler
that defines do_GET and do_POST; each of them reads the path, the query
string and the body of the request, calls handle(...) with the request's
method, and writes the returned status, headers and body back to the client.
build_server must not call serve_forever and the handler must not start
threads of its own.

## test_ping_api.py

The checks in test_ping_api.py import ping_api and must pass.
"""

TESTS = '''import json
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ping_api


class PingApiTest(unittest.TestCase):
    def test_health(self):
        status, headers, body = ping_api.handle("GET", "/health", {}, "")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"status": "ok"})
        self.assertEqual(headers["Content-Type"], "application/json")

    def test_greet(self):
        status, headers, body = ping_api.handle("GET", "/greet", {"name": "Ann"}, "")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"message": "Hello, Ann!"})
        status, headers, body = ping_api.handle("GET", "/greet", {}, "")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body), {"error": "missing name"})

    def test_echo(self):
        status, headers, body = ping_api.handle("POST", "/echo", {}, '{"a": 1}')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"a": 1})
        status, headers, body = ping_api.handle("POST", "/echo", {}, "{oops")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body), {"error": "invalid json"})

    def test_errors(self):
        status, headers, body = ping_api.handle("GET", "/missing", {}, "")
        self.assertEqual(status, 404)
        status, headers, body = ping_api.handle("POST", "/health", {}, "")
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "GET")

    def test_build_server(self):
        server = ping_api.build_server(0)
        self.addCleanup(server.server_close)
        self.assertIsInstance(server, ThreadingHTTPServer)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        self.assertTrue(issubclass(server.RequestHandlerClass, BaseHTTPRequestHandler))


if __name__ == "__main__":
    unittest.main()
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("SPEC.md", SPEC)
write("test_ping_api.py", TESTS)
