"""Exit 0 if service-01 is solved: ping_api.py implements the JSON API."""
import importlib.util
import inspect
import json
import sys
from pathlib import Path

MODULE = "ping_api"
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
        print("service-01 is not solved:")
        for item in failures:
            print(" - " + item)
        raise SystemExit(1)
    print("OK: ping_api.py implements the API")


def main():
    mod = load_module()
    if not callable(getattr(mod, "handle", None)):
        abort("handle is missing or not callable")
    expect(mod, "GET", "/health", {}, "", 200, {"status": "ok"})
    expect(mod, "GET", "/health", {"debug": "1"}, "", 200, {"status": "ok"})
    expect(mod, "GET", "/greet", {"name": "Ann"}, "", 200, {"message": "Hello, Ann!"})
    expect(mod, "GET", "/greet", {"name": "Ann Lee", "lang": "en"}, "", 200, {"message": "Hello, Ann Lee!"})
    expect(mod, "GET", "/greet", {"name": "\u0416\u0435\u043d\u044f"}, "", 200, {"message": "Hello, \u0416\u0435\u043d\u044f!"})
    expect(mod, "GET", "/greet", {}, "", 400, {"error": "missing name"})
    expect(mod, "GET", "/greet", {"name": ""}, "", 400, {"error": "missing name"})
    expect(mod, "POST", "/echo", {}, '{"a": 1, "b": [true, null]}', 200, {"a": 1, "b": [True, None]})
    expect(mod, "POST", "/echo", {}, '  [1, 2, 3]  ', 200, [1, 2, 3])
    expect(mod, "POST", "/echo", {}, '"text"', 200, "text")
    expect(mod, "POST", "/echo", {}, "42", 200, 42)
    expect(mod, "POST", "/echo", {}, "null", 200, None)
    expect(mod, "POST", "/echo", {}, "false", 200, False)
    expect(mod, "POST", "/echo", {}, "{oops", 400, {"error": "invalid json"})
    expect(mod, "POST", "/echo", {}, "", 400, {"error": "invalid json"})
    expect(mod, "POST", "/echo", {}, "   ", 400, {"error": "invalid json"})
    expect(mod, "GET", "/missing", {}, "", 404, {"error": "not found"})
    expect(mod, "POST", "/missing", {"a": "b"}, '{"x": 1}', 404, {"error": "not found"})
    expect(mod, "GET", "/health/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/Health", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/greet/Ann", {}, "", 404, {"error": "not found"})
    expect(mod, "POST", "/health", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})
    expect(mod, "DELETE", "/greet", {"name": "Ann"}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})
    expect(mod, "GET", "/echo", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "POST"})
    expect(mod, "PUT", "/echo", {}, "1", 405, {"error": "method not allowed"}, extra={"Allow": "POST"})
    check_server(mod, ["do_GET", "do_POST"])
    finish()


if __name__ == "__main__":
    main()
