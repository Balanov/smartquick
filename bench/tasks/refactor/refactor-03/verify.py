"""Exit 0 if refactor-03 is solved: money.py holds the shared code and both modules use it."""
import ast
import inspect
import os
import subprocess
import sys
from pathlib import Path

problems = []
MISSING = object()


def check(condition, message):
    if not condition:
        problems.append(message)


def guarded(label, action):
    try:
        return action()
    except Exception as exc:
        problems.append("%s raised %s: %s" % (label, type(exc).__name__, exc))
        return MISSING


result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_invoices", "test_reports"],
                        capture_output=True, text=True, timeout=60)
output = (result.stdout or "") + (result.stderr or "")
check(result.returncode == 0, "the existing tests fail:\n" + output[-1200:])
check("Ran 12 tests" in output, "test_invoices.py and test_reports.py no longer run their original twelve tests")


def docstrings_of(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                found.add(id(body[0].value))
    return found


def imports_money(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(alias.name.split(".")[0] == "money" for alias in node.names):
                return True
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "money":
            return True
    return False


def names_used(node):
    used = {child.id for child in ast.walk(node) if isinstance(child, ast.Name)}
    used |= {child.attr for child in ast.walk(node) if isinstance(child, ast.Attribute)}
    return used


def check_module(path, required):
    file = Path(path)
    if not file.is_file():
        problems.append("%s is missing" % path)
        return
    tree = ast.parse(file.read_text(encoding="utf-8"))
    check(imports_money(tree), "%s does not import money" % path)
    skip = docstrings_of(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            if "$" in node.value or "{:," in node.value:
                problems.append("%s still formats or parses money itself with the literal %r" % (path, node.value))
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    for name, helpers in required.items():
        node = functions.get(name)
        if node is None:
            problems.append("%s no longer defines %s at module level" % (path, name))
            continue
        used = names_used(node)
        for helper in helpers:
            check(helper in used, "%s.%s does not call %s from money" % (path, name, helper))


check_module("invoices.py", {"invoice_total": ("to_cents", "tax_of", "from_cents")})
check_module("reports.py", {"report_total": ("to_cents", "tax_of", "from_cents"),
                            "largest": ("to_cents", "from_cents")})

if not Path("money.py").is_file():
    problems.append("money.py is missing")

sys.path.insert(0, os.getcwd())
money = invoices = reports = None
try:
    import money
    import invoices
    import reports
except Exception as exc:
    problems.append("cannot import money, invoices and reports: %s" % exc)

if money is not None and invoices is not None and reports is not None:
    for name, params in (("to_cents", ["text"]), ("from_cents", ["cents"]), ("tax_of", ["cents", "basis_points"])):
        function = getattr(money, name, None)
        if not callable(function):
            problems.append("money.%s is missing" % name)
            continue
        actual = list(inspect.signature(function).parameters)
        check(actual == params, "money.%s takes %r, expected %r" % (name, actual, params))

    to_cents = getattr(money, "to_cents", None)
    if callable(to_cents):
        for text, cents in (("$1,234.50", 123450), ("12.5", 1250), ("7", 700), ("-$10.00", -1000), ("$0.07", 7)):
            value = guarded("money.to_cents(%r)" % text, lambda text=text: to_cents(text))
            if value is not MISSING:
                check(value == cents and isinstance(value, int),
                      "money.to_cents(%r) returned %r, expected %r" % (text, value, cents))
        for text in ("twelve", ""):
            try:
                to_cents(text)
            except ValueError:
                pass
            except Exception as exc:
                problems.append("money.to_cents(%r) raised %s" % (text, type(exc).__name__))
            else:
                problems.append("money.to_cents(%r) does not raise ValueError" % text)

    from_cents = getattr(money, "from_cents", None)
    if callable(from_cents):
        for cents, text in ((123450, "$1,234.50"), (0, "$0.00"), (-1250, "-$12.50"), (7, "$0.07"), (100000, "$1,000.00")):
            value = guarded("money.from_cents(%r)" % cents, lambda cents=cents: from_cents(cents))
            if value is not MISSING:
                check(value == text, "money.from_cents(%r) returned %r, expected %r" % (cents, value, text))

    tax_of = getattr(money, "tax_of", None)
    if callable(tax_of):
        for cents, basis_points, wanted in ((100000, 2000, 20000), (6, 2000, 1), (1999, 500, 100), (10000, 0, 0)):
            value = guarded("money.tax_of(%r, %r)" % (cents, basis_points),
                            lambda cents=cents, bp=basis_points: tax_of(cents, bp))
            if value is not MISSING:
                check(value == wanted, "money.tax_of(%r, %r) returned %r, expected %r" % (cents, basis_points, value, wanted))

    check(getattr(invoices, "TAX_BASIS_POINTS", None) == 2000, "invoices.TAX_BASIS_POINTS is missing or changed")

    signature = guarded("inspect.signature", lambda: inspect.signature(invoices.invoice_total))
    if signature is not MISSING:
        check(list(signature.parameters) == ["lines", "tax_bp"], "invoices.invoice_total takes %r" % (list(signature.parameters),))
        check(signature.parameters["tax_bp"].default == 2000, "invoices.invoice_total no longer defaults tax_bp to 2000")
    signature = guarded("inspect.signature", lambda: inspect.signature(reports.report_total))
    if signature is not MISSING:
        check(list(signature.parameters) == ["rows", "rate_bp"], "reports.report_total takes %r" % (list(signature.parameters),))
        check(signature.parameters["rate_bp"].default == 0, "reports.report_total no longer defaults rate_bp to 0")
    signature = guarded("inspect.signature", lambda: inspect.signature(reports.largest))
    if signature is not MISSING:
        check(list(signature.parameters) == ["rows"], "reports.largest takes %r" % (list(signature.parameters),))

    value = guarded("invoices.invoice_total", lambda: invoices.invoice_total([("a", "$10.00")], 1000))
    if value is not MISSING:
        check(value == "$11.00", "invoices.invoice_total([('a', '$10.00')], 1000) returned %r, expected '$11.00'" % (value,))
    value = guarded("reports.report_total", lambda: reports.report_total([("jan", "1,000.00")], 250))
    if value is not MISSING:
        check(value == "$1,025.00", "reports.report_total([('jan', '1,000.00')], 250) returned %r, expected '$1,025.00'" % (value,))
    value = guarded("reports.largest([])", lambda: reports.largest([]))
    if value is not MISSING:
        check(value is None, "reports.largest([]) returned %r, expected None" % (value,))
    value = guarded("reports.largest", lambda: reports.largest([("a", "$3.00"), ("b", "12.5")]))
    if value is not MISSING:
        check(value == "$12.50", "reports.largest([('a', '$3.00'), ('b', '12.5')]) returned %r, expected '$12.50'" % (value,))

if problems:
    for problem in problems:
        print("FAIL:", problem)
    raise SystemExit(1)
print("OK: refactor-03")
