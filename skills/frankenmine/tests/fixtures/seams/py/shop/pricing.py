from decimal import Decimal

import requests

from shop.cart import Cart


def total(items):
    return sum((Decimal(i.price) for i in items), Decimal(0))


def fetch_rates():
    return requests.get("https://example.invalid/rates", timeout=5)


def empty():
    return Cart()
