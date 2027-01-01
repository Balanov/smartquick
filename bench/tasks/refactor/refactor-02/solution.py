"""Reference solution for refactor-02: move Cart and PRICES into the billing package."""
from pathlib import Path

CART = r'''"""The shopping cart."""

PRICES = {"apple": 1.25, "banana": 0.5, "cherry": 0.2}


class Cart:
    def __init__(self):
        self._items = []

    def add(self, name, quantity=1):
        if name not in PRICES:
            raise ValueError("unknown item: " + name)
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self._items.append((name, quantity))

    def remove(self, name):
        for index, (item, quantity) in enumerate(self._items):
            if item == name:
                del self._items[index]
                return quantity
        raise ValueError("not in cart: " + name)

    def quantity(self, name):
        return sum(count for item, count in self._items if item == name)

    def total(self):
        return round(sum(PRICES[item] * count for item, count in self._items), 2)

    def receipt(self):
        lines = []
        for item, count in self._items:
            lines.append("%s x%d = %.2f" % (item, count, round(PRICES[item] * count, 2)))
        lines.append("total = %.2f" % self.total())
        return "\n".join(lines)
'''

INIT = r'''"""Shopping cart package."""

from billing.cart import PRICES, Cart

__all__ = ["Cart", "PRICES"]
'''

STORE = r'''"""Shopping helpers; the cart itself lives in the billing package."""

from billing.cart import PRICES, Cart


def parse_order(text):
    """Build a Cart from a string like 'apple x2, banana x1'."""
    cart = Cart()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        name, _, count = part.partition("x")
        cart.add(name.strip(), int(count))
    return cart
'''


def write(name, text):
    folder = Path(name).parent
    if str(folder) != "." and not folder.is_dir():
        folder.mkdir(parents=True, exist_ok=True)
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("billing/__init__.py", INIT)
write("billing/cart.py", CART)
write("store.py", STORE)
