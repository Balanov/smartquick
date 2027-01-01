"""Create the initial state of task service-02: API.md."""
from pathlib import Path

API = """# toolkit_api

A small JSON API in one module. Importing the module must not start a server,
write files or print anything.

## parse_query(qs)

Takes the raw query string without the leading "?" (nothing, or text such as
"part=a&part=b&sep=+") and returns a dict mapping each parameter name to the
list of its values in the order they appear. The result is exactly what
urllib.parse.parse_qs(qs, keep_blank_values=True) returns:

- "" -> {}
- "a=1&b=2" -> {"a": ["1"], "b": ["2"]}
- "part=a&part=b" -> {"part": ["a", "b"]}
- "x=" -> {"x": [""]}
- "flag" -> {"flag": [""]}
- "q=a+b&p=a%2Fb" -> {"q": ["a b"], "p": ["a/b"]}

## handle(method, path, query, body)

Pure function. Arguments:

- method: the HTTP method as an upper-case string, for example "GET".
- path: the request path, starting with "/" and without the query string.
- query: a dict in the shape parse_query returns: each name maps to a list
  of strings, and an absent parameter has no key.
- body: the raw request body as text; "" when there is no body.

It returns a tuple (status, headers, body): status is an integer HTTP status
code, headers is a dict of header names to string values, and body is the
response text. Every response has "Content-Type": "application/json" and its
body is the JSON text of the object described below; JSON whitespace and key
order are free. Errors are JSON objects of the shape {"error": "<code>"}.
Paths are compared exactly, so "/about/" and "/About" are unknown paths.

## Routes

- GET /about -> 200 with the JSON object
  {"name": "toolkit", "routes": ["GET /about", "GET /join", "POST /split"]}.
- GET /join -> the "part" parameter may repeat; all of its values are joined
  with the separator taken from the first value of the "sep" parameter. When
  "sep" is absent the separator is "-"; further values of "sep" are ignored.
  Values are used as they are, including the empty string. When "sep" is
  present and its first value is empty, the answer is 400 with
  {"error": "bad sep"}. When "part" is absent or has no values, the answer
  is 400 with {"error": "missing part"}. On success: 200 with
  {"result": "<the joined text>"}. Other query parameters are ignored.
- POST /split -> the body must be valid JSON, otherwise 400 with
  {"error": "invalid json"}; an empty body is not valid JSON. The JSON must
  be an object whose "text" member is a string (it may be empty), otherwise
  400 with {"error": "bad text"}. The optional "sep" member must be a
  non-empty string, otherwise 400 with {"error": "bad sep"}; without "sep"
  the separator is "-". On success: 200 with {"parts": "<text split by sep>"},
  the list of pieces that text.split(sep) gives. Other members are ignored.
- Any other path -> 404 with {"error": "not found"}, whatever the method.
- A known path with another method -> 405 with {"error": "method not
  allowed"} and the header "Allow" holding the allowed method of that path:
  "GET" for /about and /join, "POST" for /split.

## build_server(port=0)

Returns an http.server.ThreadingHTTPServer instance (a subclass is fine)
bound to ("127.0.0.1", port); port 0 lets the system choose a free port. Its
request handler class subclasses http.server.BaseHTTPRequestHandler and
defines do_GET and do_POST; each of them reads the path, the query string
(parsed with parse_query) and the body of the request, calls handle(...) with
the request's method, and writes the returned status, headers and body back
to the client. build_server must not call serve_forever and the handler must
not start threads of its own.

## test_toolkit_api.py

You also write test_toolkit_api.py: a unittest module with at least six test
methods that import toolkit_api and exercise parse_query and handle. It must
pass from the working directory with: python -m unittest -q test_toolkit_api
"""

with open("API.md", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(API)
