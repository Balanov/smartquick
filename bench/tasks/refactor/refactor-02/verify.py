"""Exit 0 if refactor-02 is solved: Cart lives in billing.cart and store re-exports it."""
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


result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_store"],
                        capture_output=True, text=True, timeout=60)
output = (result.stdout or "") + (result.stderr or "")
check(result.returncode == 0, "the existing tests fail:\n" + output[-1200:])
check("Ran 7 tests" in output, "test_store.py no longer runs its original seven tests")

check(Path("billing/__init__.py").is_file(), "billing/__init__.py is missing")
check(Path("billing/cart.py").is_file(), "billing/cart.py is missing")

store_file = Path("store.py")
if not store_file.is_file():
    problems.append("store.py is missing")
else:
    tree = ast.parse(store_file.read_text(encoding="utf-8"))
    classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    check(not classes, "store.py still defines classes: %s" % ", ".join(classes))

cart_file = Path("billing/cart.py")
if cart_file.is_file():
    tree = ast.parse(cart_file.read_text(encoding="utf-8"))
    classes = [node.name for node in tree.body if isinstance(node, ast.ClassDef)]
    check("Cart" in classes, "billing/cart.py does not define the class Cart at module level")
    assigned = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned.add(target.id)
    check("PRICES" in assigned, "billing/cart.py does not define PRICES at module level")

sys.path.insert(0, os.getcwd())
billing = store = None
try:
    import billing
    import billing.cart
    import store
except Exception as exc:
    problems.append("cannot import billing, billing.cart and store: %s" % exc)

if billing is not None and store is not None:
    cart_class = getattr(billing.cart, "Cart", None)
    check(inspect.isclass(cart_class), "billing.cart.Cart is not a class")
    if inspect.isclass(cart_class):
        check(cart_class.__module__ == "billing.cart", "Cart is not defined in billing/cart.py")
        check(getattr(billing, "Cart", None) is cart_class, "billing/__init__.py does not re-export Cart")
        check(getattr(store, "Cart", None) is cart_class, "store.Cart is not the class billing.cart.Cart")
        missing = object()
        prices = getattr(billing.cart, "PRICES", missing)
        check(prices == {"apple": 1.25, "banana": 0.5, "cherry": 0.2},
              "billing.cart.PRICES is %r" % (None if prices is missing else prices,))
        check(getattr(billing, "PRICES", missing) is prices,
              "billing/__init__.py does not re-export PRICES from billing.cart")
        check(getattr(store, "PRICES", missing) is prices,
              "store.PRICES is not billing.cart.PRICES")
        for method in ("add", "remove", "quantity", "total", "receipt"):
            check(callable(getattr(cart_class, method, None)), "Cart.%s is missing" % method)
        try:
            cart = cart_class()
            cart.add("apple", 2)
            cart.add("banana")
            check(cart.total() == 3.0, "Cart.total() returned %r, expected 3.0" % (cart.total(),))
            check(cart.receipt() == "apple x2 = 2.50\nbanana x1 = 0.50\ntotal = 3.00",
                  "Cart.receipt() returned %r" % (cart.receipt(),))
            check(cart.quantity("apple") == 2, "Cart.quantity('apple') returned %r" % (cart.quantity("apple"),))
            remove_item = getattr(cart, "remove")
            removed = remove_item("apple")
            check(removed == 2, "Cart.remove('apple') returned %r" % (removed,))
            try:
                cart.add("durian")
            except ValueError:
                pass
            else:
                problems.append("Cart.add('durian') does not raise ValueError")
        except Exception as exc:
            problems.append("using Cart raised %s: %s" % (type(exc).__name__, exc))
        try:
            order = store.parse_order("apple x2, cherry x5")
            check(isinstance(order, cart_class), "store.parse_order does not return a Cart")
            check(order.total() == 3.5, "store.parse_order('apple x2, cherry x5').total() returned %r, expected 3.5" % (order.total(),))
        except Exception as exc:
            problems.append("store.parse_order raised %s: %s" % (type(exc).__name__, exc))

if problems:
    for problem in problems:
        print("FAIL:", problem)
    raise SystemExit(1)
print("OK: refactor-02")
