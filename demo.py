"""Clest & Pine in its own window (window/): run python demo.py

The same game and the same saves as main.py, which still runs it in the
terminal. Needs pygame. The old menu of experiments is demo_menu.py."""

import sys
import traceback

try:
    import pygame  # noqa: F401
except ImportError:
    sys.exit("The window needs pygame. Install it once with:\n\n"
             f"    \"{sys.executable}\" -m pip install pygame\n")

from window.app import run


def play():
    import game
    game.main()


if __name__ == "__main__":
    try:
        run(play)
    except KeyboardInterrupt:
        pass
    except Exception:
        traceback.print_exc()
        sys.exit("\nThe game stopped because of the error above. It saves after every action,\n"
                 "so you'll be back where the last one ended. Please send the text above.")
