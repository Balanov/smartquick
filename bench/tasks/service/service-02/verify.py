"""Exit 0 if service-02 is solved: toolkit_api.py, its checks and the tests pass."""
import importlib.util
import inspect
import io
import json
import sys
import unittest
from pathlib import Path

MODULE = "toolkit_api"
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


def check_tests():
    if not Path("test_toolkit_api.py").is_file():
        check(False, "test_toolkit_api.py is missing")
        return
    try:
        module = load_fresh("test_toolkit_api", Path("test_toolkit_api.py"))
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    except BaseException as exc:
        check(False, "test_toolkit_api.py could not be loaded by unittest: {}: {}".format(type(exc).__name__, exc))
        return
    stream = io.StringIO()
    try:
        result = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
    except BaseException as exc:
        check(False, "test_toolkit_api.py raised {} while running: {}".format(type(exc).__name__, exc))
        return
    if not result.wasSuccessful():
        check(False, "test_toolkit_api fails when run with unittest: " + stream.getvalue()[-600:])
        return
    if result.testsRun < 6:
        check(False, "test_toolkit_api runs {} test(s), expected at least 6".format(result.testsRun))


def finish():
    if failures:
        print("service-02 is not solved:")
        for item in failures:
            print(" - " + item)
        raise SystemExit(1)
    print("OK: toolkit_api.py implements the API and test_toolkit_api.py passes")


def main():
    mod = load_module()
    if not callable(getattr(mod, "handle", None)):
        abort("handle is missing or not callable")
    if not callable(getattr(mod, "parse_query", None)):
        abort("parse_query is missing or not callable")

    cases = [
        ("", {}),
        ("a=1&b=2", {"a": ["1"], "b": ["2"]}),
        ("part=a&part=b", {"part": ["a", "b"]}),
        ("x=", {"x": [""]}),
        ("flag", {"flag": [""]}),
        ("q=a+b&p=a%2Fb", {"q": ["a b"], "p": ["a/b"]}),
        ("tag=py&tag=web&limit=2", {"tag": ["py", "web"], "limit": ["2"]}),
        ("a=1&a=2&b=3", {"a": ["1", "2"], "b": ["3"]}),
        ("sep=%2D&part=", {"sep": ["-"], "part": [""]}),
    ]
    for raw, wanted in cases:
        try:
            got = mod.parse_query(raw)
        except BaseException as exc:
            check(False, "parse_query({!r}) raised {}: {}".format(raw, type(exc).__name__, exc))
            continue
        if got != wanted:
            check(False, "parse_query({!r}) returned {!r}, expected {!r}".format(raw, got, wanted))

    about = {"name": "toolkit", "routes": ["GET /about", "GET /join", "POST /split"]}
    expect(mod, "GET", "/about", {}, "", 200, about)
    expect(mod, "GET", "/about", {"part": ["x"]}, "", 200, about)

    expect(mod, "GET", "/join", {"part": ["a", "b"]}, "", 200, {"result": "a-b"})
    expect(mod, "GET", "/join", {"part": ["only"]}, "", 200, {"result": "only"})
    expect(mod, "GET", "/join", {"part": ["a", "", "c"]}, "", 200, {"result": "a--c"})
    expect(mod, "GET", "/join", {"part": ["1", "2"], "sep": ["+"]}, "", 200, {"result": "1+2"})
    expect(mod, "GET", "/join", {"part": ["1", "2"], "sep": ["-", "+"]}, "", 200, {"result": "1-2"})
    expect(mod, "GET", "/join", {"part": ["1", "2"], "other": ["x"]}, "", 200, {"result": "1-2"})
    expect(mod, "GET", "/join", {"part": ["a", "b"], "sep": [""]}, "", 400, {"error": "bad sep"})
    expect(mod, "GET", "/join", {}, "", 400, {"error": "missing part"})
    expect(mod, "GET", "/join", {"sep": ["-"]}, "", 400, {"error": "missing part"})
    expect(mod, "GET", "/join", {"part": []}, "", 400, {"error": "missing part"})

    expect(mod, "POST", "/split", {}, '{"text": "a-b-c"}', 200, {"parts": ["a", "b", "c"]})
    expect(mod, "POST", "/split", {}, '{"text": "a::b", "sep": "::"}', 200, {"parts": ["a", "b"]})
    expect(mod, "POST", "/split", {}, '{"text": "abc", "sep": "+"}', 200, {"parts": ["abc"]})
    expect(mod, "POST", "/split", {}, '{"text": ""}', 200, {"parts": [""]})
    expect(mod, "POST", "/split", {}, '{"text": "a-b", "extra": 1}', 200, {"parts": ["a", "b"]})
    expect(mod, "POST", "/split", {}, '{"text": "abc", "sep": ""}', 400, {"error": "bad sep"})
    expect(mod, "POST", "/split", {}, '{"text": "abc", "sep": 5}', 400, {"error": "bad sep"})
    expect(mod, "POST", "/split", {}, '{"sep": "-"}', 400, {"error": "bad text"})
    expect(mod, "POST", "/split", {}, '{"text": 5}', 400, {"error": "bad text"})
    expect(mod, "POST", "/split", {}, "[1]", 400, {"error": "bad text"})
    expect(mod, "POST", "/split", {}, "null", 400, {"error": "bad text"})
    expect(mod, "POST", "/split", {}, "{oops", 400, {"error": "invalid json"})
    expect(mod, "POST", "/split", {}, "", 400, {"error": "invalid json"})

    expect(mod, "GET", "/nope", {}, "", 404, {"error": "not found"})
    expect(mod, "POST", "/nope", {}, "{}", 404, {"error": "not found"})
    expect(mod, "GET", "/About", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/about/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/split/", {}, "", 404, {"error": "not found"})
    expect(mod, "POST", "/about", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})
    expect(mod, "DELETE", "/join", {"part": ["a"]}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET"})
    expect(mod, "GET", "/split", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "POST"})
    expect(mod, "PUT", "/split", {}, "{}", 405, {"error": "method not allowed"}, extra={"Allow": "POST"})

    check_server(mod, ["do_GET", "do_POST"])
    check_tests()
    finish()


if __name__ == "__main__":
    main()
