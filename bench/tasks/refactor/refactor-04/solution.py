"""Reference solution for refactor-04: move the shared account code into accounts_base.Account."""

ACCOUNTS_BASE = r'''"""The part every account kind shares."""


class Account:
    """Behaviour shared by all account kinds."""

    def __init__(self, owner, balance_cents=0):
        if balance_cents < 0:
            raise ValueError("balance must not be negative")
        self.owner = owner
        self.balance_cents = balance_cents

    def deposit(self, cents):
        if cents <= 0:
            raise ValueError("deposit must be positive")
        self.balance_cents += cents
        return self.balance_cents

    def add_interest(self, rate_bp):
        """Plain accounts earn nothing."""
        return self.balance_cents

    def statement(self):
        whole, rest = divmod(self.balance_cents, 100)
        return "%s: $%d.%02d" % (self.owner, whole, rest)
'''

ACCOUNTS = r'''"""Bank accounts."""
from accounts_base import Account

FEE_CENTS = 100


class CheckingAccount(Account):
    """An account that cannot go below zero."""

    def withdraw(self, cents):
        if cents <= 0:
            raise ValueError("withdrawal must be positive")
        if cents > self.balance_cents:
            raise ValueError("insufficient funds")
        self.balance_cents -= cents
        return self.balance_cents


class SavingsAccount(Account):
    """An account that charges a fee on every withdrawal."""

    def withdraw(self, cents):
        if cents <= 0:
            raise ValueError("withdrawal must be positive")
        total = cents + FEE_CENTS
        if total > self.balance_cents:
            raise ValueError("insufficient funds")
        self.balance_cents -= total
        return self.balance_cents

    def add_interest(self, rate_bp):
        interest = (self.balance_cents * rate_bp) // 10000
        self.balance_cents += interest
        return self.balance_cents
'''

BANK = r'''"""Helpers that work with collections of accounts."""

from accounts import CheckingAccount, SavingsAccount


def build_accounts(rows):
    """Build accounts from (owner, kind, balance_cents) rows."""
    result = []
    for owner, kind, balance_cents in rows:
        if kind == "checking":
            result.append(CheckingAccount(owner, balance_cents))
        elif kind == "savings":
            result.append(SavingsAccount(owner, balance_cents))
        else:
            raise ValueError("unknown kind: " + kind)
    return result


def total_balance(accounts):
    """Sum the balances of all accounts."""
    return sum(account.balance_cents for account in accounts)


def year_end(accounts, rate_bp):
    """Let every account earn its interest and return the new total."""
    for account in accounts:
        account.add_interest(rate_bp)
    return total_balance(accounts)


def statements(accounts):
    """Return the statement line of every account."""
    return [account.statement() for account in accounts]
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("accounts_base.py", ACCOUNTS_BASE)
write("accounts.py", ACCOUNTS)
write("bank.py", BANK)
