"""Create the initial state of task refactor-04."""
from pathlib import Path

ACCOUNTS = r'''"""Bank accounts."""

FEE_CENTS = 100


class CheckingAccount:
    """An account that cannot go below zero."""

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

    def withdraw(self, cents):
        if cents <= 0:
            raise ValueError("withdrawal must be positive")
        if cents > self.balance_cents:
            raise ValueError("insufficient funds")
        self.balance_cents -= cents
        return self.balance_cents

    def statement(self):
        whole, rest = divmod(self.balance_cents, 100)
        return "%s: $%d.%02d" % (self.owner, whole, rest)


class SavingsAccount:
    """An account that charges a fee on every withdrawal."""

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

    def withdraw(self, cents):
        if cents <= 0:
            raise ValueError("withdrawal must be positive")
        total = cents + FEE_CENTS
        if total > self.balance_cents:
            raise ValueError("insufficient funds")
        self.balance_cents -= total
        return self.balance_cents

    def statement(self):
        whole, rest = divmod(self.balance_cents, 100)
        return "%s: $%d.%02d" % (self.owner, whole, rest)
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


def year_end(accounts, rate_bp=0):
    """Add interest to every savings account and return the new total."""
    for account in accounts:
        if isinstance(account, SavingsAccount):
            interest = (account.balance_cents * rate_bp) // 10000
            account.balance_cents += interest
    return total_balance(accounts)


def statements(accounts):
    """Return the statement line of every account."""
    return [account.statement() for account in accounts]
'''

TESTS = r'''import unittest

import accounts
import bank


class BankTest(unittest.TestCase):
    def test_build_accounts_and_total(self):
        accts = bank.build_accounts([("ann", "checking", 500), ("bob", "savings", 10000)])
        self.assertEqual(bank.total_balance(accts), 10500)
        self.assertIsInstance(accts[1], accounts.SavingsAccount)

    def test_unknown_kind_raises(self):
        with self.assertRaises(ValueError):
            bank.build_accounts([("cy", "wallet", 100)])

    def test_checking_deposit_and_withdraw(self):
        acct = accounts.CheckingAccount("ann", 1000)
        self.assertEqual(acct.deposit(500), 1500)
        self.assertEqual(acct.withdraw(1500), 0)
        with self.assertRaises(ValueError):
            acct.withdraw(1)

    def test_savings_withdraw_charges_a_fee(self):
        acct = accounts.SavingsAccount("bob", 1000)
        self.assertEqual(acct.withdraw(400), 500)
        with self.assertRaises(ValueError):
            acct.withdraw(500)

    def test_negative_balance_raises(self):
        with self.assertRaises(ValueError):
            accounts.CheckingAccount("ann", -1)

    def test_statements(self):
        accts = bank.build_accounts([("ann", "checking", 1234), ("bob", "savings", 5)])
        self.assertEqual(bank.statements(accts), ["ann: $12.34", "bob: $0.05"])

    def test_year_end_adds_interest_to_savings_only(self):
        accts = bank.build_accounts([("ann", "checking", 500), ("bob", "savings", 10000)])
        self.assertEqual(bank.year_end(accts, 250), 10750)


if __name__ == "__main__":
    unittest.main()
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("accounts.py", ACCOUNTS)
write("bank.py", BANK)
write("test_bank.py", TESTS)
