"""Launch the current base game with isolated test saves.

Compatibility imports expose game.py's classes and tables without reinstalling
content or global combat/UI hooks a second time.
"""
import game as _game


def __getattr__(name):
    return getattr(_game, name)


def use_test_saves():
    _game.configure_saves(test_mode=True)


def main():
    _game.main(test_mode=True)


if __name__ == "__main__":
    main()
