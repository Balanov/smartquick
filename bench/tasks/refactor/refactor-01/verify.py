"""Exit 0 if refactor-01 is solved: sales.py is split into helpers and its tests pass."""
import ast
import inspect
import os
import subprocess
import sys
from pathlib import Path

problems = []


def check(condition, message):
    if not condition:
        problems.append(message)


result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_sales"],
                        capture_output=True, text=True, timeout=60)
output = (result.stdout or "") + (result.stderr or "")
check(result.returncode == 0, "the existing tests fail:\n" + output[-1200:])
check("Ran 6 tests" in output, "test_sales.py no longer runs its original six tests")

HELPERS = ("parse_records", "revenue_by_region", "format_summary")

module = Path("sales.py")
if not module.is_file():
    problems.append("sales.py is missing")
else:
    tree = ast.parse(module.read_text(encoding="utf-8"))
    functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
    for node in functions:
        length = node.end_lineno - node.lineno + 1
        check(length <= 15, "sales.%s is %d lines long, the limit is 15" % (node.name, length))
    main_functions = [node for node in functions if node.name == "summarize_sales"]
    check(len(main_functions) == 1, "sales.py must define summarize_sales exactly once")
    for node in main_functions:
        length = node.end_lineno - node.lineno + 1
        check(length <= 8, "summarize_sales is %d lines long, the limit is 8" % length)
        used = {child.id for child in ast.walk(node) if isinstance(child, ast.Name)}
        used |= {child.attr for child in ast.walk(node) if isinstance(child, ast.Attribute)}
        for helper in HELPERS:
            check(helper in used, "summarize_sales does not call %s" % helper)

sys.path.insert(0, os.getcwd())
sales = None
try:
    import sales
except Exception as exc:
    problems.append("sales.py cannot be imported: %s" % exc)

if sales is not None:
    for name in HELPERS + ("summarize_sales",):
        obj = getattr(sales, name, None)
        check(inspect.isfunction(obj) and getattr(obj, "__module__", None) == "sales",
              "sales.%s is not a function defined in sales.py" % name)
    if all(callable(getattr(sales, name, None)) for name in HELPERS):
        sample = "east,book,3,12.5\n# comment\n\nwest,pen,2,4.25\neast,pen,1,10.0\n"
        expected = [("east", "book", 3, 12.5), ("west", "pen", 2, 4.25), ("east", "pen", 1, 10.0)]
        try:
            records = [tuple(item) for item in sales.parse_records(sample)]
            check(records == expected, "parse_records returned %r, expected %r" % (records, expected))
        except Exception as exc:
            problems.append("parse_records(sample) raised %s: %s" % (type(exc).__name__, exc))
        try:
            sales.parse_records("east,book,1")
        except ValueError:
            pass
        except Exception as exc:
            problems.append("parse_records raised %s for a malformed line" % type(exc).__name__)
        else:
            problems.append("parse_records does not raise ValueError for a malformed line")
        try:
            got = sales.revenue_by_region(expected)
            wanted = {"east": (2, 47.5), "west": (1, 8.5)}
            check(isinstance(got, dict) and sorted(got) == ["east", "west"],
                  "revenue_by_region returned %r" % (got,))
            if isinstance(got, dict):
                for region, pair in wanted.items():
                    value = got.get(region)
                    check(value is not None and tuple(value) == pair,
                          "revenue_by_region gave %r -> %r, expected %r" % (region, value, pair))
        except Exception as exc:
            problems.append("revenue_by_region raised %s: %s" % (type(exc).__name__, exc))
        try:
            lines = list(sales.format_summary({"west": (1, 8.5), "east": (2, 47.5)}))
            wanted_lines = ["east: orders=2 total=47.50", "west: orders=1 total=8.50"]
            check(lines == wanted_lines, "format_summary returned %r, expected %r" % (lines, wanted_lines))
        except Exception as exc:
            problems.append("format_summary raised %s: %s" % (type(exc).__name__, exc))

if problems:
    for problem in problems:
        print("FAIL:", problem)
    raise SystemExit(1)
print("OK: refactor-01")
