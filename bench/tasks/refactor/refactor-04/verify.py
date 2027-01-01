"""Exit 0 if refactor-04 is solved: the shared account code lives in accounts_base.Account."""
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


def expect_error(exception, label, action):
    try:
        action()
    except exception:
        return
    except Exception as exc:
        problems.append("%s raised %s instead of %s" % (label, type(exc).__name__, exception.__name__))
        return
    problems.append("%s does not raise %s" % (label, exception.__name__))


result = subprocess.run([sys.executable, "-m", "unittest", "-q", "test_bank"],
                        capture_output=True, text=True, timeout=60)
output = (result.stdout or "") + (result.stderr or "")
check(result.returncode == 0, "the existing tests fail:\n" + output[-1200:])
check("Ran 7 tests" in output, "test_bank.py no longer runs its original seven tests")

base_file = Path("accounts_base.py")
if not base_file.is_file():
    problems.append("accounts_base.py is missing")
else:
    tree = ast.parse(base_file.read_text(encoding="utf-8"))
    classes = [node.name for node in tree.body if isinstance(node, ast.ClassDef)]
    check("Account" in classes, "accounts_base.py does not define the class Account at module level")

bank_file = Path("bank.py")
if not bank_file.is_file():
    problems.append("bank.py is missing")
else:
    tree = ast.parse(bank_file.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool) and node.value == 10000:
            problems.append("bank.py still contains the interest arithmetic constant 10000")
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    node = functions.get("year_end")
    if node is None:
        problems.append("bank.py no longer defines year_end at module level")
    else:
        used = {child.id for child in ast.walk(node) if isinstance(child, ast.Name)}
        used |= {child.attr for child in ast.walk(node) if isinstance(child, ast.Attribute)}
        check("add_interest" in used, "bank.year_end does not call add_interest")

sys.path.insert(0, os.getcwd())
accounts_base = accounts = bank = None
try:
    import accounts_base
    import accounts
    import bank
except Exception as exc:
    problems.append("cannot import accounts_base, accounts and bank: %s" % exc)

if accounts_base is not None and accounts is not None and bank is not None:
    account = getattr(accounts_base, "Account", None)
    checking = getattr(accounts, "CheckingAccount", None)
    savings = getattr(accounts, "SavingsAccount", None)
    check(inspect.isclass(account), "accounts_base.Account is not a class")
    check(inspect.isclass(checking), "accounts.CheckingAccount is not a class")
    check(inspect.isclass(savings), "accounts.SavingsAccount is not a class")
    check(getattr(accounts, "FEE_CENTS", None) == 100, "accounts.FEE_CENTS is missing or changed")

    if inspect.isclass(account):
        check(account.__module__ == "accounts_base", "Account is not defined in accounts_base.py")
        for name in ("__init__", "deposit", "statement", "add_interest"):
            check(name in account.__dict__, "Account does not define %s" % name)
        check("withdraw" not in account.__dict__, "Account must not define withdraw")
        for cls, own, shared in (
            (checking, ("withdraw",), ("__init__", "deposit", "statement")),
            (savings, ("withdraw", "add_interest"), ("__init__", "deposit", "statement")),
        ):
            if not inspect.isclass(cls):
                continue
            check(cls.__bases__ == (account,), "%s is not a direct subclass of Account" % cls.__name__)
            check(cls.__module__ == "accounts", "%s is not defined in accounts.py" % cls.__name__)
            for name in own:
                check(name in cls.__dict__, "%s does not define its own %s" % (cls.__name__, name))
            for name in shared:
                check(name not in cls.__dict__, "%s must not define %s" % (cls.__name__, name))

        try:
            base_account = account("ann", 500)
            added = base_account.deposit(100)
            check(added == 600, "Account.deposit(100) returned %r, expected 600" % (added,))
            statement = base_account.statement()
            check(statement == "ann: $6.00", "Account.statement() returned %r, expected 'ann: $6.00'" % (statement,))
            interest = base_account.add_interest(500)
            check(interest == 600, "Account.add_interest(500) returned %r, expected 600" % (interest,))
            check(base_account.balance_cents == 600,
                  "Account.add_interest changed the balance to %r, expected 600" % (base_account.balance_cents,))
        except Exception as exc:
            problems.append("using Account raised %s: %s" % (type(exc).__name__, exc))
        expect_error(ValueError, "Account('x', -5)", lambda: account("x", -5))
        lose = guarded("Account('x', 100)", lambda: account("x", 100))
        if lose is not MISSING:
            expect_error(ValueError, "Account.deposit(0)", lambda: lose.deposit(0))

        if inspect.isclass(checking):
            try:
                current = checking("ann", 1000)
                left = current.withdraw(400)
                check(left == 600, "CheckingAccount.withdraw(400) returned %r, expected 600" % (left,))
                expect_error(ValueError, "CheckingAccount.withdraw(601)", lambda current=current: current.withdraw(601))
                added = current.deposit(50)
                check(added == 650, "CheckingAccount.deposit(50) returned %r, expected 650" % (added,))
                statement = current.statement()
                check(statement == "ann: $6.50", "CheckingAccount.statement() returned %r, expected 'ann: $6.50'" % (statement,))
            except Exception as exc:
                problems.append("using CheckingAccount raised %s: %s" % (type(exc).__name__, exc))

        if inspect.isclass(savings):
            try:
                current = savings("bob", 1000)
                left = current.withdraw(400)
                check(left == 500, "SavingsAccount.withdraw(400) returned %r, expected 500" % (left,))
                expect_error(ValueError, "SavingsAccount.withdraw(500)", lambda current=current: current.withdraw(500))
                earned = current.add_interest(250)
                check(earned == 512, "SavingsAccount.add_interest(250) returned %r, expected 512" % (earned,))
                statement = current.statement()
                check(statement == "bob: $5.12", "SavingsAccount.statement() returned %r, expected 'bob: $5.12'" % (statement,))
            except Exception as exc:
                problems.append("using SavingsAccount raised %s: %s" % (type(exc).__name__, exc))

    if callable(getattr(bank, "year_end", None)):
        signature = guarded("inspect.signature(bank.year_end)", lambda: inspect.signature(bank.year_end))
        if signature is not MISSING:
            check(list(signature.parameters) == ["accounts", "rate_bp"],
                  "bank.year_end takes %r, expected ['accounts', 'rate_bp']" % (list(signature.parameters),))
            if "rate_bp" in signature.parameters:
                check(signature.parameters["rate_bp"].default is inspect.Parameter.empty,
                      "bank.year_end no longer makes rate_bp a required parameter")
        expect_error(TypeError, "bank.year_end([])", lambda: bank.year_end([]))
        built = guarded("bank.build_accounts", lambda: bank.build_accounts([("ann", "checking", 500), ("bob", "savings", 10000)]))
        if built is not MISSING:
            total = guarded("bank.year_end(..., 250)", lambda: bank.year_end(built, 250))
            if total is not MISSING:
                check(total == 10750, "bank.year_end(..., 250) returned %r, expected 10750" % (total,))

if problems:
    for problem in problems:
        print("FAIL:", problem)
    raise SystemExit(1)
print("OK: refactor-04")
