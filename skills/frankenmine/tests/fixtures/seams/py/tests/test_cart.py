from shop.cart import Cart


def test_empty_total():
    assert Cart().total() == 0
