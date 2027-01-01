Create the module `ping_api.py` in the working directory. It implements the small JSON API described in `SPEC.md`, which is also in the working directory: a pure request router `handle(method, path, query, body)` that returns `(status, headers, body)`, and `build_server(port=0)` that returns an `http.server.ThreadingHTTPServer` wired to that router.

Follow `SPEC.md` exactly: route matching, status codes, headers and response bodies must be as written there. Use only the Python standard library. The module must be importable without starting a server.

Do not change `SPEC.md` or `test_ping_api.py`. The file `test_ping_api.py` already holds checks; all of them must pass.
