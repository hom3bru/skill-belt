from shop import cart


def run():
    return cart.Cart().total()


if __name__ == "__main__":
    print(run())
