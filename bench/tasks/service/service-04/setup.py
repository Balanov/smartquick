"""Create the initial state of task service-04: SPEC.md."""
from pathlib import Path

SPEC = """# kv_api

An in-memory store of JSON values behind a small JSON API, in one module.
Importing the module must not start a server, open files or print anything.
A freshly imported module has an empty store.

## The store

Keys are strings; values are any JSON value (object, array, string, number,
true, false or null). The store lives in memory in the module. reset() takes
no arguments, empties the store and returns None.

## handle(method, path, query, body)

The request router. Arguments:

- method: the HTTP method in any letter case; "get", "Get" and "GET" name the
  same method.
- path: the request path, starting with "/" and without the query string.
  The path is used as it is given: percent escapes are not decoded, so
  "/kv/a%20b" names the key "a%20b".
- query: a dict mapping parameter names to single string values; a
  parameter that appears more than once keeps its last value, and missing
  parameters have no key.
- body: the raw request body as text; "" when there is no body.

It returns a tuple (status, headers, body): status is an integer HTTP status
code, headers is a dict of header names to string values, body is the
response text. Every response that has a body carries "Content-Type":
"application/json" and its body is the JSON text of the object described
below; JSON whitespace and key order are free. A 204 response is exactly
(204, {}, ""). Errors are JSON objects of the shape {"error": "<code>"}.
The store changes only through the routes below.

## Path shapes

- /kv: the collection of keys.
- /kv/<key>: exactly one path segment after "/kv/". <key> is that segment,
  which must not be empty.
- /kv/<key>/exists: exactly two path segments after "/kv/", the second being
  the text "exists" and the first, <key>, not empty.

A key may be any text without "/", including the text "exists" and text with
percent signs. A path of none of these three shapes is an unknown path.

## Routes

### GET /kv

200 with {"keys": [...]} holding the keys currently in the store as strings.

Query parameters:

- "prefix" (optional): keep only keys that start with this exact value. An
  empty prefix, or no "prefix" at all, keeps every key.
- "sort" (optional): "asc" returns the keys in ascending Python string
  order, "desc" returns them in the opposite order. Without "sort" the keys
  are returned in ascending order. Any other value gives 400 with
  {"error": "invalid sort"}.
- Other parameters are ignored.

### PUT /kv/<key>

The body must be valid JSON and becomes the stored value of <key>; an empty
body is not valid JSON. Invalid JSON gives 400 with
{"error": "invalid json"} and leaves the store unchanged.

Otherwise the response body is {"key": <key>, "value": <the stored value>},
with status 201 when the key was not in the store before and status 200 when
it replaces an existing value.

### GET /kv/<key>

200 with {"key": <key>, "value": <the stored value>}, or 404 with
{"error": "not found"} when the key is not in the store.

### DELETE /kv/<key>

204, {}, "" after removing the key; 404 with {"error": "not found"} when the
key is not in the store.

### GET /kv/<key>/exists

200 with {"key": <key>, "exists": true} when the key is in the store and
{"key": <key>, "exists": false} otherwise. This route never changes the
store and does not require the key to exist.

## Methods and unknown paths

- A known path with a method that no route of that path uses -> 405 with
  {"error": "method not allowed"} and the header "Allow" listing the methods
  the path uses in alphabetical order, separated by ", ": "GET" for /kv and
  for /kv/<key>/exists, "DELETE, GET, PUT" for /kv/<key>.
- Any other path, whatever the method -> 404 with {"error": "not found"}.
  That includes /, /kv/, /kv/a/, /kv/a/b, /kv//exists, /kv/a/exists/more,
  /kv/a/exist, /KV/x and /kva.

## build_server(port=0)

Returns an http.server.ThreadingHTTPServer instance (a subclass is fine)
bound to ("127.0.0.1", port); port 0 lets the system choose a free port. Its
request handler class subclasses http.server.BaseHTTPRequestHandler and
defines do_GET, do_PUT and do_DELETE; each of them reads the path, the query
string (each name mapped to its last value) and the body of the request,
calls handle(...) with the request's method, and writes the returned status,
headers and body back to the client. build_server must not call serve_forever
and the handler must not start threads of its own.
"""

with open("SPEC.md", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(SPEC)
