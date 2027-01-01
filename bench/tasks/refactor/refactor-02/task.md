`store.py` in the working directory holds a small shopping cart: the price table `PRICES`, the class `Cart` and the helper `parse_order`. Move the cart into a package of its own without changing behaviour.

1. Create the package `billing` with `billing/__init__.py` and `billing/cart.py`.
2. `billing/cart.py` must define `PRICES` and the class `Cart` at module level, with its current methods (`add`, `remove`, `quantity`, `total`, `receipt`) unchanged in behaviour.
3. `billing/__init__.py` must re-export both names, so that `billing.Cart` is the class from `billing.cart` and `billing.PRICES` is the same dict.
4. `store.py` must import `Cart` and `PRICES` from `billing.cart` and keep `parse_order` working. It must no longer define any class, and `store.Cart` must still be the same class object as `billing.cart.Cart`.

Do not change `test_store.py`: `python -m unittest test_store` must still pass all seven tests.
