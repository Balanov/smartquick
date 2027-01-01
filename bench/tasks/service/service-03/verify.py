"""Exit 0 if service-03 is solved: snippets_api.py implements the snippet store API."""
import importlib.util
import inspect
import json
import sys
from pathlib import Path

MODULE = "snippets_api"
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
        print("service-03 is not solved:")
        for item in failures:
            print(" - " + item)
        raise SystemExit(1)
    print("OK: snippets_api.py implements the snippet store API")


def main():
    mod = load_module()
    for name in ("handle", "parse_query", "reset"):
        if not callable(getattr(mod, name, None)):
            abort("{} is missing or not callable".format(name))

    cases = [
        ("", {}),
        ("tag=py&tag=web&limit=2", {"tag": ["py", "web"], "limit": ["2"]}),
        ("tag=", {"tag": [""]}),
        ("q=a+b&p=a%2Fb", {"q": ["a b"], "p": ["a/b"]}),
        ("flag", {"flag": [""]}),
    ]
    for raw, wanted in cases:
        try:
            got = mod.parse_query(raw)
        except Exception as exc:
            check(False, "parse_query({!r}) raised {}: {}".format(raw, type(exc).__name__, exc))
            continue
        if got != wanted:
            check(False, "parse_query({!r}) returned {!r}, expected {!r}".format(raw, got, wanted))

    # The store of a freshly imported module is empty and the first id is 1;
    # reset() itself is checked further down.
    expect(mod, "GET", "/snippets", {}, "", 200, {"snippets": []})
    expect(mod, "GET", "/snippets/1", {}, "", 404, {"error": "not found"})
    expect(mod, "DELETE", "/snippets/1", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/snippets/0", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/snippets/abc", {}, "", 404, {"error": "not found"})
    expect(mod, "DELETE", "/snippets/abc", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/snippets/", {}, "", 404, {"error": "not found"})
    expect(mod, "DELETE", "/snippets/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/snippets/1/more", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/snippets/1/", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/Snippets", {}, "", 404, {"error": "not found"})
    expect(mod, "POST", "/x", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/", {}, "", 404, {"error": "not found"})

    expect(mod, "POST", "/snippets", {}, "", 400, {"error": "invalid json"})
    expect(mod, "POST", "/snippets", {}, "{", 400, {"error": "invalid json"})
    expect(mod, "POST", "/snippets", {}, "[]", 400, {"error": "invalid text"})
    expect(mod, "POST", "/snippets", {}, "null", 400, {"error": "invalid text"})
    expect(mod, "POST", "/snippets", {}, '{"text": ""}', 400, {"error": "invalid text"})
    expect(mod, "POST", "/snippets", {}, '{"text": 5}', 400, {"error": "invalid text"})
    expect(mod, "POST", "/snippets", {}, '{"tags": ["a"]}', 400, {"error": "invalid text"})
    expect(mod, "POST", "/snippets", {}, '{"text": "a", "tags": "x"}', 400, {"error": "invalid tags"})
    expect(mod, "POST", "/snippets", {}, '{"text": "a", "tags": ["x", 1]}', 400, {"error": "invalid tags"})
    expect(mod, "POST", "/snippets", {}, '{"text": "a", "tags": {"a": 1}}', 400, {"error": "invalid tags"})
    expect(mod, "GET", "/snippets", {}, "", 200, {"snippets": []})

    first = {"id": 1, "text": "first", "tags": []}
    second = {"id": 2, "text": "second", "tags": ["py", "web"]}
    third = {"id": 3, "text": "third", "tags": ["py", "py"]}
    fourth = {"id": 4, "text": "fourth", "tags": ["web"]}
    expect(mod, "POST", "/snippets", {}, '{"text": "first"}', 201, first, extra={"Location": "/snippets/1"})
    expect(mod, "POST", "/snippets", {}, '{"text": "second", "tags": ["py", "web"], "author": "ann"}', 201, second, extra={"Location": "/snippets/2"})
    expect(mod, "POST", "/snippets", {}, '{"text": "third", "tags": ["py", "py"]}', 201, third, extra={"Location": "/snippets/3"})
    expect(mod, "POST", "/snippets", {}, '{"text": "fourth", "tags": ["web"]}', 201, fourth, extra={"Location": "/snippets/4"})

    expect(mod, "GET", "/snippets", {}, "", 200, {"snippets": [first, second, third, fourth]})
    expect(mod, "GET", "/snippets/2", {}, "", 200, second)
    expect(mod, "GET", "/snippets/4", {}, "", 200, fourth)

    expect(mod, "GET", "/snippets", {"tag": ["py"]}, "", 200, {"snippets": [second, third]})
    expect(mod, "GET", "/snippets", {"tag": ["py", "web"]}, "", 200, {"snippets": [second]})
    expect(mod, "GET", "/snippets", {"tag": ["web"]}, "", 200, {"snippets": [second, fourth]})
    expect(mod, "GET", "/snippets", {"tag": ["go"]}, "", 200, {"snippets": []})
    expect(mod, "GET", "/snippets", {"tag": [""]}, "", 200, {"snippets": []})

    expect(mod, "GET", "/snippets", {"limit": ["3"]}, "", 200, {"snippets": [first, second, third]})
    expect(mod, "GET", "/snippets", {"limit": ["10"]}, "", 200, {"snippets": [first, second, third, fourth]})
    expect(mod, "GET", "/snippets", {"tag": ["py"], "limit": ["1"]}, "", 200, {"snippets": [second]})
    expect(mod, "GET", "/snippets", {"tag": ["web"], "limit": ["1"]}, "", 200, {"snippets": [second]})
    expect(mod, "GET", "/snippets", {"other": ["x"]}, "", 200, {"snippets": [first, second, third, fourth]})
    expect(mod, "GET", "/snippets", {"limit": ["0"]}, "", 400, {"error": "invalid limit"})
    expect(mod, "GET", "/snippets", {"limit": ["abc"]}, "", 400, {"error": "invalid limit"})
    expect(mod, "GET", "/snippets", {"limit": ["-1"]}, "", 400, {"error": "invalid limit"})
    expect(mod, "GET", "/snippets", {"limit": [""]}, "", 400, {"error": "invalid limit"})
    expect(mod, "GET", "/snippets", {"limit": ["1", "2"]}, "", 400, {"error": "invalid limit"})
    expect(mod, "GET", "/snippets", {"limit": []}, "", 400, {"error": "invalid limit"})
    expect(mod, "GET", "/snippets", {"tag": ["py"], "limit": ["0"]}, "", 400, {"error": "invalid limit"})

    expect(mod, "DELETE", "/snippets/2", {}, "", 204)
    expect(mod, "GET", "/snippets/2", {}, "", 404, {"error": "not found"})
    expect(mod, "DELETE", "/snippets/2", {}, "", 404, {"error": "not found"})
    expect(mod, "GET", "/snippets", {}, "", 200, {"snippets": [first, third, fourth]})
    fifth = {"id": 5, "text": "fifth", "tags": []}
    expect(mod, "POST", "/snippets", {}, '{"text": "fifth"}', 201, fifth, extra={"Location": "/snippets/5"})
    expect(mod, "GET", "/snippets/5", {}, "", 200, fifth)

    expect(mod, "DELETE", "/snippets", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "GET, POST"})
    expect(mod, "PUT", "/snippets", {}, '{"text": "x"}', 405, {"error": "method not allowed"}, extra={"Allow": "GET, POST"})
    expect(mod, "POST", "/snippets/1", {}, '{"text": "x"}', 405, {"error": "method not allowed"}, extra={"Allow": "DELETE, GET"})
    expect(mod, "PUT", "/snippets/1", {}, '{"text": "x"}', 405, {"error": "method not allowed"}, extra={"Allow": "DELETE, GET"})
    expect(mod, "PATCH", "/snippets/3", {}, "", 405, {"error": "method not allowed"}, extra={"Allow": "DELETE, GET"})
    expect(mod, "DELETE", "/snippets/abc", {}, "", 404, {"error": "not found"})

    try:
        result = mod.reset()
        check(result is None, "reset() returned {!r}, expected None".format(result))
    except BaseException as exc:
        check(False, "reset() raised {}: {}".format(type(exc).__name__, exc))
    expect(mod, "GET", "/snippets", {}, "", 200, {"snippets": []})
    expect(mod, "GET", "/snippets/1", {}, "", 404, {"error": "not found"})
    again = {"id": 1, "text": "again", "tags": []}
    expect(mod, "POST", "/snippets", {}, '{"text": "again"}', 201, again, extra={"Location": "/snippets/1"})

    check_server(mod, ["do_GET", "do_POST", "do_DELETE"])
    finish()


if __name__ == "__main__":
    main()
