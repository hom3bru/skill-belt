import json

from . import pricing
from .models import Item


class Cart:
    def __init__(self):
        self.items = []

    def add(self, item: Item):
        self.items.append(item)

    def total(self):
        return pricing.total(self.items)

    def dump(self):
        return json.dumps([i.name for i in self.items])
