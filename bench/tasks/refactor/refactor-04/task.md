`accounts.py` and `bank.py` in the working directory model two account kinds that share most of their code. Pull the shared part out into a base class.

1. Create `accounts_base.py` with the class `Account` at module level, holding what both kinds share: `__init__(self, owner, balance_cents=0)`, `deposit(self, cents)`, `statement(self)` and `add_interest(self, rate_bp)`. On `Account`, `add_interest` changes nothing and returns `self.balance_cents`. `Account` must not define `withdraw`.
2. In `accounts.py`, make `CheckingAccount` and `SavingsAccount` direct subclasses of `Account`. `CheckingAccount` defines only its own `withdraw`; `SavingsAccount` defines its own `withdraw` and `add_interest(self, rate_bp)`, which adds `(balance_cents * rate_bp) // 10000` cents to the balance and returns the new balance. Neither subclass may define `__init__`, `deposit` or `statement`. `FEE_CENTS` stays in `accounts.py`.
3. In `bank.py`, `year_end(accounts, rate_bp)` must make `rate_bp` a required parameter (no default), must call `add_interest(rate_bp)` on every account, and `bank.py` must no longer contain the number 10000.

Behaviour must stay the same. Do not change `test_bank.py`: `python -m unittest test_bank` must still pass its seven tests.
