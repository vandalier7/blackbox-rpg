"""Where the Android app starts (python-for-android runs main.py).

The same game as demo.py. Saves go to the app's own folder, outside the game's
files, so that installing a newer version over this one keeps them."""

import os
import sys
import traceback

HOME = os.environ.get("ANDROID_PRIVATE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "phone_home")
HOME = os.path.join(HOME, "clest_and_pine")
os.makedirs(HOME, exist_ok=True)


def note(words):
    """Write to the log file (LogActivity.java makes it), as well as Android's own log."""
    print(words, file=sys.stderr)
    try:
        with open(os.environ["CLEST_LOG"], "a", encoding="utf-8") as f:
            f.write(words + "\n")
    except (KeyError, OSError):
        pass


os.environ.setdefault("SDL_ANDROID_TRAP_BACK_BUTTON", "1")
os.environ.setdefault("SDL_IOS_ORIENTATIONS", "LandscapeLeft LandscapeRight")     # (SDL's hint for Android too)
os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "1")


def play():
    import saving
    saving._BASE = HOME
    import game
    game.main()


def fight():
    """The real-time fight, with the touch controls."""
    import saving
    saving.DIR = os.path.join(HOME, "saves")
    import realtime
    from window import touch_controls
    realtime.Fight(full=True, controls=touch_controls.Touch(phone=True)).run()


def start():
    note(f"game: Python {sys.version}")
    import faulthandler
    if "CLEST_LOG" in os.environ:           # a crash below Python says where, too
        faulthandler.enable(open(os.environ["CLEST_LOG"], "a", encoding="utf-8"))
    import pygame
    note(f"game: pygame {pygame.version.ver}, SDL {pygame.version.SDL}")
    from tui import core
    core.BUILT = True                       # (no function keys, no cutscenes on the first menu)
    from window import app
    import phone
    which = phone.choose(("Clest & Pine", "Real-time fight"))
    if which is None:
        return
    note(f"game: loaded, opening the window for choice {which}")
    if which == 1:
        fight()
        return
    app.Window = phone.Phone
    app.run(play)


if __name__ == "__main__":
    try:
        start()
    except (KeyboardInterrupt, SystemExit):
        pass
    except BaseException:
        words = traceback.format_exc()
        note(words)
        try:
            import phone
            phone.show_error(words)
        except BaseException:
            note(traceback.format_exc())
    sys.exit(0)
