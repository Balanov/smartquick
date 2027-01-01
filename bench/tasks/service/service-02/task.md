Create the module `toolkit_api.py` in the working directory. It implements the small JSON API described in `API.md`, which is in the working directory: a pure query parser `parse_query(qs)`, a pure request router `handle(method, path, query, body)` that returns `(status, headers, body)`, and `build_server(port=0)` that returns an `http.server.ThreadingHTTPServer` wired to that router.

Also write `test_toolkit_api.py`, a unittest module with at least six test methods that import `toolkit_api` and exercise `parse_query` and `handle`; it must pass from the working directory with `python -m unittest -q test_toolkit_api`.

Follow `API.md` exactly. Use only the Python standard library. Do not change `API.md`. The module must be importable without starting a server.
