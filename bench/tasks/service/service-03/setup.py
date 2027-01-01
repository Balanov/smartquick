"""Create the initial state of task service-03: SPEC.md."""
from pathlib import Path

SPEC = """# snippets_api

An in-memory snippet store behind a small JSON API, in one module. Importing
the module must not start a server, open files or print anything. A freshly
imported module has an empty store.

## The store

Snippets live in memory in the module. A snippet is the object
{"id": <int>, "text": <str>, "tags": [<str>, ...]}. Id values are 1, 2, 3,
... in creation order; an id that was deleted is never used again.

reset() empties the store so that the next created snippet gets id 1 again.
It takes no arguments and returns None.

## parse_query(qs)

Takes the raw query string without the leading "?" (possibly "") and returns
a dict mapping each parameter name to the list of its values in order. The
result is exactly what urllib.parse.parse_qs(qs, keep_blank_values=True)
returns:

- "" -> {}
- "tag=py&tag=web&limit=2" -> {"tag": ["py", "web"], "limit": ["2"]}
- "tag=" -> {"tag": [""]}
- "q=a+b&p=a%2Fb" -> {"q": ["a b"], "p": ["a/b"]}

## handle(method, path, query, body)

Pure apart from the store itself. Arguments:

- method: the HTTP method as an upper-case string, for example "GET".
- path: the request path, starting with "/" and without the query string.
- query: a dict in the shape parse_query returns: a name maps to a list of
  strings and an absent parameter has no key.
- body: the raw request body as text; "" when there is no body.

It returns a tuple (status, headers, body): status is an integer HTTP status
code, headers is a dict of header names to string values, body is the
response text. Every response that has a body carries "Content-Type":
"application/json" and its body is the JSON text of the object described
below; JSON whitespace and key order are free. A 204 response is exactly
(204, {}, ""). Errors are JSON objects of the shape {"error": "<code>"}.

## Routes

### POST /snippets

The body must be valid JSON; an empty body is not valid JSON. Invalid JSON
gives 400 with {"error": "invalid json"}.

The JSON must be an object with a "text" member that is a non-empty string;
otherwise 400 with {"error": "invalid text"}. A JSON value that is not an
object has no "text" member, so it gives the same "invalid text" error.

The optional "tags" member, when present, must be a list of strings (the
list may be empty); otherwise 400 with {"error": "invalid tags"}. Tags are
stored as given, in order, without de-duplication. Other members are ignored.

On success: 201 with the header "Location": "/snippets/<id>" and the stored
snippet object as the body. The id of a new snippet is one more than the
greatest id used so far.

### GET /snippets

200 with {"snippets": [<snippet>, ...]}, the snippets ordered by id ascending.

Query parameters:

- "tag" may repeat any number of times. Only snippets whose "tags" list
  contains every listed value are returned. Values are compared as exact
  strings.
- "limit" is optional. When the parameter name is present it must have
  exactly one value, that value must be a non-empty string of decimal digits
  ("0" to "9") with a numeric value of at least 1, and the response then
  holds at most that many snippets, taken from the start of the ordered list
  after tag filtering. Any other "limit" gives 400 with
  {"error": "invalid limit"}.
- Other parameters are ignored.

### GET /snippets/<id>

Matches only paths of the form /snippets/<id> where <id> is a non-empty
string of decimal digits ("0" to "9"). 200 with the snippet object when a
snippet has the id equal to that decimal number, otherwise 404 with
{"error": "not found"}.

### DELETE /snippets/<id>

Same path shape. 204, {}, "" after removing the snippet; 404 with
{"error": "not found"} when no snippet has that id.

### Paths and methods

- /snippets with a method other than GET or POST -> 405 with
  {"error": "method not allowed"} and the header "Allow": "GET, POST".
- /snippets/<id> with a method other than GET or DELETE -> 405 with
  {"error": "method not allowed"} and the header "Allow": "DELETE, GET".
  The Allow header lists the allowed methods in alphabetical order,
  separated by ", ".
- Any other path, whatever the method -> 404 with {"error": "not found"}.
  That includes /snippets/ (trailing slash), /snippets/1/more,
  /snippets/1/, /snippets/abc, /Snippets and /x.

## build_server(port=0)

Returns an http.server.ThreadingHTTPServer instance (a subclass is fine)
bound to ("127.0.0.1", port); port 0 lets the system choose a free port. Its
request handler class subclasses http.server.BaseHTTPRequestHandler and
defines do_GET, do_POST and do_DELETE; each of them reads the path, the query
string (parsed with parse_query) and the body of the request, calls
handle(...) with the request's method, and writes the returned status,
headers and body back to the client. build_server must not call serve_forever
and the handler must not start threads of its own.
"""

with open("SPEC.md", "w", encoding="utf-8", newline="\n") as handle:
    handle.write(SPEC)
