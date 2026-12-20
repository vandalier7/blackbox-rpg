"""Entry point for Clest & Pine."""
import os
import sys
import shutil
import time

MIN_COLS, MIN_ROWS = 120, 40   # smallest window the game is drawn for


def _key_pressed():
    """Return a key if one is waiting, else None (never blocks)."""
    if os.name == "nt":
        import msvcrt
        if msvcrt.kbhit():
            return msvcrt.getwch()
    else:
        import select
        if select.select([sys.stdin], [], [], 0)[0]:
            return sys.stdin.read(1)
    return None


def wait_for_big_window():
    """Block until the terminal is at least MIN_COLS x MIN_ROWS."""
    os.system("")  # enables ANSI escape codes in the Windows console
    last = None
    try:
        while True:
            cols, rows = shutil.get_terminal_size()
            if cols >= MIN_COLS and rows >= MIN_ROWS:
                break

            if (cols, rows) != last:  # only redraw when the size changes
                last = (cols, rows)
                lines = [
                    "Please maximize the window",
                    "(or press F11) to continue.",
                    "",
                    "If it is still too small,",
                    "lower the font size (Ctrl + scroll).",
                    "",
                    f"Current size:  {cols} x {rows}",
                    f"Needed:        {MIN_COLS} x {MIN_ROWS}",
                    "",
                    "Press Q to quit.",
                ]
                top = max(0, (rows - len(lines)) // 2)
                out = ["\x1b[2J\x1b[H", "\n" * top]  # clear, cursor home
                for ln in lines:
                    out.append(ln.center(cols)[:cols] + "\n")
                sys.stdout.write("".join(out))
                sys.stdout.flush()

            k = _key_pressed()
            if k and k.lower() == "q":
                sys.exit()
            time.sleep(0.1)
    finally:
        sys.stdout.write("\x1b[2J\x1b[H")  # leave a clean screen
        sys.stdout.flush()


wait_for_big_window()

import game  # noqa: E402  (imported after the size gate on purpose)

if __name__ == "__main__":
    game.main()