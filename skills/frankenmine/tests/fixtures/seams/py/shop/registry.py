import os

HANDLERS = {}
DEBUG = os.environ.get("SHOP_DEBUG", "")


def register(name):
    def wrap(function=None):
        HANDLERS[name] = function
        return function
    return wrap


def reset():
    global DEBUG
    DEBUG = ""
    HANDLERS.clear()
