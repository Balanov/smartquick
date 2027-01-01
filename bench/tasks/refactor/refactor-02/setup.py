"""Create the initial state of task refactor-02."""
from pathlib import Path

STORE = r'''"""A tiny shopping cart with fixed prices."""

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

TESTS = r'''import unittest

import store


class CartTest(unittest.TestCase):
    def test_add_and_total(self):
        cart = store.Cart()
        cart.add("apple", 2)
        cart.add("banana")
        self.assertEqual(cart.total(), 3.0)

    def test_unknown_item_raises(self):
        cart = store.Cart()
        with self.assertRaises(ValueError):
            cart.add("durian")

    def test_non_positive_quantity_raises(self):
        cart = store.Cart()
        with self.assertRaises(ValueError):
            cart.add("apple", 0)

    def test_quantity_and_remove(self):
        cart = store.Cart()
        cart.add("apple", 2)
        cart.add("apple", 1)
        self.assertEqual(cart.quantity("apple"), 3)
        self.assertEqual(cart.remove("apple"), 2)
        self.assertEqual(cart.quantity("apple"), 1)
        with self.assertRaises(ValueError):
            cart.remove("banana")

    def test_receipt(self):
        cart = store.Cart()
        cart.add("apple", 2)
        cart.add("banana")
        self.assertEqual(cart.receipt(), "apple x2 = 2.50\nbanana x1 = 0.50\ntotal = 3.00")

    def test_parse_order(self):
        cart = store.parse_order("apple x2, cherry x5")
        self.assertEqual(cart.total(), round(2.50 + 1.00, 2))

    def test_empty_receipt(self):
        self.assertEqual(store.Cart().receipt(), "total = 0.00")


if __name__ == "__main__":
    unittest.main()
'''


def write(name, text):
    with open(name, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


write("store.py", STORE)
write("test_store.py", TESTS)
