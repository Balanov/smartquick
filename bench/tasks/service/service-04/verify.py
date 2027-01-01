"""Exit 0 if service-04 is solved: kv_api.py implements the key-value API."""
import importlib.util
import inspect
import json
import sys
from pathlib import Path

MODULE = "kv_api"
MISSING = object()
failures = []


def check(condition, message):
    if not condition:
        failures.append(message)


def abort(message):
    print(message)
    raise SystemExit(1)


def load_fresh(name, path):
    """Run the current source of a module, ignoring cached bytecode."""
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    source = path.read_text(encoding="utf-8")
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def load_module():
    path = Path(MODULE + ".py")
    if not path.is_file():
        abort(MODULE + ".py is missing")
    sys.path.insert(0, str(Path.cwd()))
    try:
        return load_fresh(MODULE, path)
    except BaseException as exc:
        abort("{} could not be imported: {}: {}".format(MODULE, type(exc).__name__, exc))


def header(headers, name):
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return None


def call(mod, method, path, query, body):
    label = "handle({!r}, {!r}, {!r}, {!r})".format(method, path, query, body)
    try:
        result = mod.handle(method, path, query, body)
    except BaseException as exc:
        check(False, "{} raised {}: {}".format(label, type(exc).__name__, exc))
        return None
    if not isinstance(result, tuple) or len(result) != 3:
        check(False, "{} returned {!r}, expected a (status, headers, body) tuple".format(label, result))
        return None
    status, headers, body_text = result
    if not isinstance(status, int) or isinstance(status, bool):
        check(False, "{} returned status {!r}, expected an int".format(label, status))
        return None
    if not isinstance(headers, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in headers.items()
    ):
        check(False, "{} returned headers {!r}, expected a dict of strings".format(label, headers))
        return None
    if not isinstance(body_text, str):
        check(False, "{} returned body {!r}, expected a string".format(label, body_text))
        return None
    return status, headers, body_text


def expect(mod, method, path, query, body, status, value=MISSING, extra=None):
    label = "handle({!r}, {!r}, {!r}, {!r})".format(method, path, query, body)
    result = call(mod, method, path, query, body)
    if result is None:
        return
    got_status, headers, body_text = result
    if got_status != status:
        check(False, "{} returned status {}, expected {}".format(label, got_status, status))
        return
    if status == 204:
        if headers != {}:
            check(False, "{} returned headers {!r}, expected an empty dict".format(label, headers))
        if body_text != "":
            check(False, "{} returned body {!r}, expected an empty string".format(label, body_text))
        return
    content_type = header(headers, "Content-Type")
    if content_type is None or "application/json" not in content_type.lower():
        check(False, "{} returned Content-Type {!r}, expected application/json".format(label, content_type))
    try:
        parsed = json.loads(body_text)
    except ValueError:
        check(False, "{} returned body {!r}, which is not JSON".format(label, body_text))
        return
    if value is not MISSING and parsed != value:
        check(False, "{} returned body {!r}, expected {!r}".format(label, parsed, value))
    for name, wanted in (extra or {}).items():
        got = header(headers, name)
        if got != wanted:
            check(False, "{} returned header {} {!r}, expected {!r}".format(label, name, got, wanted))


def check_server(mod, methods):
    builder = getattr(mod, "build_server", None)
    if not callable(builder):
        check(False, "build_server is missing or not callable")
        return
    try:
        parameter = inspect.signature(builder).parameters.get("port")
    except (TypeError, ValueError):
        parameter = None
    if parameter is None or parameter.default != 0:
        check(False, "build_server must take a parameter named port whose default is 0")
    server = None
    try:
        server = builder(0)
        names = [cls.__name__ for cls in type(server).__mro__]
        if "ThreadingHTTPServer" not in names:
            check(False, "build_server(0) returned a {}, expected an http.server.ThreadingHTTPServer".format(type(server).__name__))
        address = getattr(server, "server_address", None)
        good_address = (
            isinstance(address, tuple)
            and len(address) >= 2
            and address[0] == "127.0.0.1"
            and isinstance(address[1], int)
            and not isinstance(address[1], bool)
            and 0 < address[1] < 65536
        )
        if not good_address:
            check(False, "the server address is {!r}, expected ('127.0.0.1', a port chosen by the system)".format(address))
        handler = getattr(server, "RequestHandlerClass", None)
        if handler is None:
            check(False, "the server has no RequestHandlerClass")
        else:
            bases = [cls.__name__ for cls in getattr(handler, "__mro__", [])]
            if "BaseHTTPRequestHandler" not in bases:
                check(False, "RequestHandlerClass {} does not subclass http.server.BaseHTTPRequestHandler".format(getattr(handler, "__name__", handler)))
            for name in methods:
                if name not in vars(handler):
                    check(False, "RequestHandlerClass does not define {}".format(name))
    except BaseException as exc:
        check(False, "build_server(0) raised {}: {}".format(type(exc).__name__, exc))
    finally:
        if server is not None:
            try:
                server.server_close()
            except BaseException:
                pass


def finish():
    if failures:
        print("service-04 is not solved:")
        for item in failures:
            print(" - " + item)
        raise SystemExit(1)
    print("OK: kv_api.py implements the key-value API")


def main():
    mod = load_module()
    for name in ("handle", "reset"):
        if not callable(getattr(mod, name, None)):
            abort("{} is missing or not callable".format(name))
    # The store of a freshly imported module is empty; reset() itself is
    # checked further down.
    expect(mod, "GET", "/kv", {}, "", 200, {"keys": []})
    expect(mod, "GET", "/kv/a", {}, "", 404, {"error": "not found"})
    expect(mod, "DELETE", "/kv/a", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/exists", {}, "", 200, {"key": "a", "exists": False})
    expect(mod, "DELETE", "/kv/a/exists", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})

    expect(mod, "PUT", "/kv/a", {}, "", 400, {"error": "invalid json"})
    expect(mod, "PUT", "/kv/a", {}, "{", 400, {"error": "invalid json"})
    expect(mod, "PUT", "/kv/a", {}, "   ", 400, {"error": "invalid json"})
    expect(mod, "GET", "/kv", {}, "", 200, {"keys": []})
    expect(mod, "GET", "/kv/a", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/exists", {}, "", 200, {"key": "a", "exists": False})

    expect(mod, "PUT", "/kv/a", {}, '{"n": [1, 2]}', 201, {"key": "a", "value": {"n": [1, 2]}})
    expect(mod, "GET", "/kv/a", {}, "", 200, {"key": "a", "value": {"n": [1, 2]}})
    expect(mod, "GET", "/kv/a/exists", {}, "", 200, {"key": "a", "exists": True})
    expect(mod, "PUT", "/kv/a", {}, '"plain"', 200, {"key": "a", "value": "plain"})
    expect(mod, "GET", "/kv/a", {}, "", 200, {"key": "a", "value": "plain"})
    expect(mod, "PUT", "/kv/b", {}, "null", 201, {"key": "b", "value": None})
    expect(mod, "GET", "/kv/b", {}, "", 200, {"key": "b", "value": None})
    expect(mod, "PUT", "/kv/c", {}, "true", 201, {"key": "c", "value": True})
    expect(mod, "GET", "/kv/c", {}, "", 200, {"key": "c", "value": True})
    expect(mod, "PUT", "/kv/d", {}, '[1, "x", {"y": 0}]', 201, {"key": "d", "value": [1, "x", {"y": 0}]})
    expect(mod, "PUT", "/kv/a-b_c.d", {}, "7", 201, {"key": "a-b_c.d", "value": 7})
    expect(mod, "PUT", "/kv/a%20b", {}, "0", 201, {"key": "a%20b", "value": 0})
    expect(mod, "GET", "/kv/a%20b", {}, "", 200, {"key": "a%20b", "value": 0})
    expect(mod, "PUT", "/kv/exists", {}, "1", 201, {"key": "exists", "value": 1})
    expect(mod, "GET", "/kv/exists", {}, "", 200, {"key": "exists", "value": 1})
    expect(mod, "GET", "/kv/exists/exists", {}, "", 200, {"key": "exists", "exists": True})

    all_keys = ["a", "a%20b", "a-b_c.d", "b", "c", "d", "exists"]
    prefix_a = ["a", "a%20b", "a-b_c.d"]
    expect(mod, "GET", "/kv", {}, "", 200, {"keys": all_keys})
    expect(mod, "GET", "/kv", {"prefix": "a"}, "", 200, {"keys": prefix_a})
    expect(mod, "GET", "/kv", {"prefix": "a-"}, "", 200, {"keys": ["a-b_c.d"]})
    expect(mod, "GET", "/kv", {"prefix": "ex"}, "", 200, {"keys": ["exists"]})
    expect(mod, "GET", "/kv", {"prefix": "A"}, "", 200, {"keys": []})
    expect(mod, "GET", "/kv", {"prefix": ""}, "", 200, {"keys": all_keys})
    expect(mod, "GET", "/kv", {"sort": "asc"}, "", 200, {"keys": all_keys})
    expect(mod, "GET", "/kv", {"sort": "desc"}, "", 200, {"keys": list(reversed(all_keys))})
    expect(mod, "GET", "/kv", {"sort": "desc", "prefix": "a"}, "", 200, {"keys": list(reversed(prefix_a))})
    expect(mod, "GET", "/kv", {"sort": "asc", "other": "x"}, "", 200, {"keys": all_keys})
    expect(mod, "GET", "/kv", {"sort": "down"}, "", 400, {"error": "invalid sort"})
    expect(mod, "GET", "/kv", {"sort": ""}, "", 400, {"error": "invalid sort"})
    expect(mod, "GET", "/kv", {"sort": "DESC"}, "", 400, {"error": "invalid sort"})

    expect(mod, "get", "/kv/a", {}, "", 200, {"key": "a", "value": "plain"})
    expect(mod, "Get", "/kv", {}, "", 200, {"keys": all_keys})
    expect(mod, "put", "/kv/z", {}, "3", 201, {"key": "z", "value": 3})
    expect(mod, "get", "/kv/z", {}, "", 200, {"key": "z", "value": 3})
    expect(mod, "delete", "/kv/z", {}, "", 204)
    expect(mod, "get", "/kv/z", {}, "", 404, {"error": "not found"})
    expect(mod, "delete", "/kv/z", {}, "", 404, {"error": "not found"})
    expect(mod, "post", "/kv", {}, "1", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})
    expect(mod, "post", "/kv/a", {}, "1", 405, {"error": "method not allowed"}, extra={"Allow": "DELETE, GET, PUT"})
    expect(mod, "Patch", "/kv/a", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "DELETE, GET, PUT"})
    expect(mod, "put", "/kv/a/exists", {}, "1", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})
    expect(mod, "POST", "/kv/b/exists", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})

    expect(mod, "GET", "/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/b", {}, "", 404, {"error": "not found"})
    expect(mod, "POST", "/kv/a/b", {}, "1", 404, {"error": "not found"})
    expect(mod, "GET", "/kv//exists", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/exists/more", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/exist", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/a/exists/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/KV/x", {}, "", 404, {"error": "not found"})
    expect(mod, "PUT", "/kva", {}, "1", 404, {"error": "not found"})

    expect(mod, "DELETE", "/kv/b", {}, "", 204)
    expect(mod, "GET", "/kv/b", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv/b/exists", {}, "", 200, {"key": "b", "exists": False})
    expect(mod, "DELETE", "/kv/b", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv", {"sort": "desc"}, "", 200, {"keys": ["exists", "d", "c", "a-b_c.d", "a%20b", "a"]})

    try:
        result = mod.reset()
        check(result is None, "reset() returned {!r}, expected None".format(result))
    except BaseException as exc:
        check(False, "reset() raised {}: {}".format(type(exc).__name__, exc))
    expect(mod, "GET", "/kv", {}, "", 200, {"keys": []})
    expect(mod, "GET", "/kv/a", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/kv", {"prefix": "a"}, "", 200, {"keys": []})

    check_server(mod, ["do_GET", "do_PUT", "do_DELETE"])
    finish()


if __name__ == "__main__":
    main()
