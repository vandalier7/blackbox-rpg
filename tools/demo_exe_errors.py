"""Runs first inside ClestAndPineDemo.exe (see ClestAndPineDemo.spec).

The exe has no console, so an error would vanish with the window. This writes
it to crash_log.txt next to the exe and shows a message about it."""
import atexit
import os
import sys

LOG = os.path.join(os.path.dirname(sys.executable), "crash_log.txt")


class ErrorLog:
    """Stands in for the console. The file is only made if something is written."""
    encoding = "utf-8"

    def __init__(self):
        self.text = ""

    def write(self, text):
        mode = "a" if self.text else "w"
        self.text += text
        try:
            with open(LOG, mode, encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False


def tell():
    if "Traceback" in errors.text:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            None, "The game stopped because of an error. It saves after every action,\n"
                  "so you'll be back where the last one ended.\n\n"
                  f"Please send this file:\n{LOG}", "Clest & Pine", 0x10)


errors = ErrorLog()
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = errors
    atexit.register(tell)
