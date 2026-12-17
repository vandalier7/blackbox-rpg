"""tui.core - colours, text wrapping, layers, the screen, the terminal and key input."""

import math
import os
import random
import shutil
import sys
import textwrap
import threading
import time

IS_WIN = os.name == "nt"
if IS_WIN:
    import msvcrt
else:
    import select
    import termios
    import tty


ESC = "\033"
_current_screen = None   # set by Terminal; read_key ticks its animations

# Sound hook. tui never needs an audio library: it just calls
# on_sound(event) if you set it. sound.attach(tui) sets it for you.
# Events: move tab select back error type delete open close shake bar_up
#         wait_done job_done talk
on_sound = None


def _sfx(event):
    if on_sound is not None:
        try:
            on_sound(event)
        except Exception:
            pass


sfx = _sfx   # public: tui.sfx("error") plays a UI sound from game code


# ---------------------------------------------------------------- colors

_NAMED = {"black": 0, "red": 1, "green": 2, "yellow": 3,
          "blue": 4, "magenta": 5, "cyan": 6, "white": 7}


INHERIT = "inherit"   # bg only: take the background of whatever is below


def _color_code(color, bg=False):
    if color is None or color == INHERIT:
        return None
    if isinstance(color, int):
        if not 0 <= color <= 255:
            raise ValueError(f"256-color value out of range: {color}")
        return f"{48 if bg else 38};5;{color}"
    if isinstance(color, str):
        if color.startswith("#") and len(color) == 7:
            r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
            return f"{48 if bg else 38};2;{r};{g};{b}"
        name = color.lower()
        bright = False
        if name in ("gray", "grey"):
            name, bright = "black", True
        elif name.startswith("bright"):
            name, bright = name[6:].lstrip("_"), True
        if name in _NAMED:
            if bg:
                base = 100 if bright else 40
            else:
                base = 90 if bright else 30
            return str(base + _NAMED[name])
    raise ValueError(f"Unknown color: {color!r}")


DEFAULT = (None, None, False)
BLANK = (" ", DEFAULT)
_sgr_cache = {}


def _sgr(style):
    """Style tuple -> ANSI escape string. Also validates the colors."""
    s = _sgr_cache.get(style)
    if s is None:
        fg, bg, bold = style
        parts = ["0"]
        if bold:
            parts.append("1")
        code = _color_code(fg)
        if code:
            parts.append(code)
        code = _color_code(bg, bg=True)
        if code:
            parts.append(code)
        s = f"{ESC}[{';'.join(parts)}m"
        _sgr_cache[style] = s
    return s


def wrap(text, width):
    """Word-wrap text, keeping explicit newlines."""
    lines = []
    for para in str(text).split("\n"):
        lines.extend(textwrap.wrap(para, max(1, width)) or [""])
    return lines


# ---------------------------------------------------------------- layer

class Layer:
    """A rectangle of cells. None = transparent, shows what's below."""

    def __init__(self, x, y, w, h, visible=True):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.z = 0
        self.visible = visible
        self.layout = None
        self.grid = [[None] * w for _ in range(h)]

    def resize(self, x, y, w, h):
        """Move/resize. The contents are cleared (made transparent)."""
        self.x, self.y = x, y
        self.w, self.h = max(1, w), max(1, h)
        self.clear()

    def apply_layout(self, cols, rows):
        """Called by the Screen when the terminal size changes.
        layout is a function (cols, rows) -> (x, y, w, h)."""
        if self.layout:
            self.resize(*self.layout(cols, rows))

    def clear(self):
        """Make the whole layer transparent."""
        self.grid = [[None] * self.w for _ in range(self.h)]

    def fill(self, ch=" ", fg=None, bg=None, bold=False):
        """Make the whole layer opaque with one char/style."""
        style = (fg, bg, bold)
        _sgr(style)
        cell = (ch, style)
        self.grid = [[cell] * self.w for _ in range(self.h)]

    def put(self, x, y, text, fg=None, bg=None, bold=False):
        """Write text at local (x, y). Clipped to the layer."""
        if not 0 <= y < self.h:
            return
        style = (fg, bg, bold)
        _sgr(style)
        row = self.grid[y]
        for i, ch in enumerate(str(text)):
            cx = x + i
            if cx >= self.w:
                break
            if cx >= 0:
                row[cx] = (ch, style)

    def blit(self, x, y, cells, clip=None):
        """Copy a grid of cells (e.g. pixelart.to_cells) onto this layer
        at (x, y). None cells are skipped so what's already here shows.
        clip: optional (x1, y1, x2, y2) area to stay inside."""
        x1, y1, x2, y2 = clip or (0, 0, self.w, self.h)
        for r, row in enumerate(cells):
            ty = y + r
            if not (y1 <= ty < y2):
                continue
            dest = self.grid[ty]
            for c, cell in enumerate(row):
                tx = x + c
                if cell is None or not (x1 <= tx < x2):
                    continue
                ch, st = cell
                if st[1] is None or st[1] == INHERIT:
                    under = dest[tx]
                    st = (st[0], under[1][1] if under else INHERIT, st[2])
                _sgr(st)
                dest[tx] = (ch, st)

    def erase(self, x, y, length=1):
        """Make cells transparent again."""
        if not 0 <= y < self.h:
            return
        for cx in range(max(0, x), min(self.w, x + length)):
            self.grid[y][cx] = None

    def move_to(self, x, y):
        self.x, self.y = x, y

    def animate(self, now):
        """Override to animate. Return True if anything changed."""
        return False


# ---------------------------------------------------------------- screen

class Screen:
    """Holds the layers, composes them and writes only what changed."""

    def __init__(self, out=None):
        self.out = out or sys.stdout
        self.layers = []
        self._front = None
        self._z = 0
        self.w = self.h = 0
        # The background thread renders under this lock. Hold it
        # ("with scr.lock:") around a big multi-step change if you don't
        # want a half-finished frame to flash for one tick.
        self.lock = threading.RLock()
        self.background = False   # True while the background thread runs
        self.last_error = None    # an error from a background tick, if any

    # layer management
    def add(self, layer, z=None):
        if z is None:
            self._z += 1
            z = self._z
        layer.z = z
        if layer not in self.layers:
            self.layers.append(layer)
        self.layers.sort(key=lambda l: l.z)
        self.touch(layer.x, layer.y, layer.w, layer.h)
        return layer

    def remove(self, layer):
        if layer in self.layers:
            self.layers.remove(layer)
            self.touch(layer.x, layer.y, layer.w, layer.h)

    def touch(self, x, y, w, h):
        """Force every cell in this rectangle to be written on the next
        render, even blank ones. A panel's empty inside then really
        overwrites whatever the terminal shows there (stray text from
        another program, a warning, etc.)."""
        if self._front is None:
            return
        for yy in range(max(0, y), min(self.h, y + h)):
            row = self._front[yy]
            for xx in range(max(0, x), min(self.w, x + w)):
                row[xx] = None

    def invalidate(self):
        """Wipe the whole terminal and redraw everything on the next
        render (use when switching to a completely different screen)."""
        self._front = None

    def raise_layer(self, layer):
        """Put a layer (and anything attached to it) on top of everything."""
        self.add(layer)
        for child in getattr(layer, "children", []):
            self.add(child)

    def size(self):
        cols, rows = shutil.get_terminal_size((80, 24))
        return cols, rows

    def center(self, w, h):
        """Top-left (x, y) that centers a w*h box on screen."""
        cols, rows = self.size()
        return max(0, (cols - w) // 2), max(0, (rows - h) // 2)

    def tick(self):
        """Advance jobs and animations; render only if something changed."""
        from .clock import _tick_jobs      # (clock needs core: import late)
        with self.lock:
            _tick_jobs()
            now = time.monotonic()
            changed = [layer.animate(now) for layer in list(self.layers)
                       if layer.visible]
            if any(changed) or (self._front is not None
                                and self.size() != (self.w, self.h)):
                self.render()

    # drawing
    def _compose(self, W, H):
        back = [[BLANK] * W for _ in range(H)]
        for layer in self.layers:
            if not layer.visible:
                continue
            for r in range(layer.h):
                sy = layer.y + r
                if not 0 <= sy < H:
                    continue
                brow = back[sy]
                lrow = layer.grid[r]
                x0 = layer.x
                for c in range(layer.w):
                    cell = lrow[c]
                    if cell is None:
                        continue
                    sx = x0 + c
                    if 0 <= sx < W:
                        st = cell[1]
                        if st[1] == INHERIT:
                            cell = (cell[0], (st[0], brow[sx][1][1], st[2]))
                        brow[sx] = cell
        return back

    def render(self):
        with self.lock:
            self._render()

    def _render(self):
        W, H = self.size()
        out = []
        if self._front is None or (W, H) != (self.w, self.h):
            # first frame or terminal resized: the only full clear
            resized = self._front is not None
            self.w, self.h = W, H
            if resized:
                for layer in list(self.layers):
                    layer.apply_layout(W, H)
            out.append(f"{ESC}[0m{ESC}[2J")
            self._front = [[BLANK] * W for _ in range(H)]

        back = self._compose(W, H)
        current = None
        for y in range(H):
            frow, brow = self._front[y], back[y]
            if frow == brow:
                continue
            x = 0
            while x < W:
                if brow[x] == frow[x]:
                    x += 1
                    continue
                out.append(f"{ESC}[{y + 1};{x + 1}H")
                while x < W and brow[x] != frow[x]:
                    ch, style = brow[x]
                    if style != current:
                        out.append(_sgr(style))
                        current = style
                    out.append(ch)
                    x += 1
            self._front[y] = brow

        if out:
            out.append(f"{ESC}[0m{ESC}[H")   # cursor back to 0, 0
            self.out.write("".join(out))
            self.out.flush()


# ---------------------------------------------------------------- terminal

def _enable_windows_vt():
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(handle, ctypes.byref(mode)):
            k32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        os.system("")


class Terminal:
    """Context manager: sets the terminal up, gives you a Screen,
    and always restores the terminal on exit (even on errors/Ctrl+C)."""

    def __enter__(self):
        self._old = None
        if IS_WIN:
            _enable_windows_vt()
        else:
            self._fd = sys.stdin.fileno()
            self._old = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
        # alt screen, hide cursor, no autowrap
        sys.stdout.write(f"{ESC}[?1049h{ESC}[?25l{ESC}[?7l")
        sys.stdout.flush()
        global _current_screen
        self.screen = Screen()
        _current_screen = self.screen
        if self.background:
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self.screen.background = True
            self._thread.start()
        return self.screen

    def __init__(self, background=True, fps=50):
        """background=True: a thread keeps animations, jobs, toasts and
        resizing going even while your game code is busy (sleeping,
        loading, typing out text...). fps = how often it checks."""
        self.background = background
        self.interval = 1 / max(1, fps)

    def _run(self):
        while not self._stop.wait(self.interval):
            try:
                self.screen.tick()
            except Exception as e:      # never let a tick kill the thread
                self.screen.last_error = e

    def __exit__(self, *exc):
        global _current_screen
        if self.background:
            self._stop.set()
            self._thread.join(timeout=1)
            self.screen.background = False
        _current_screen = None
        sys.stdout.write(f"{ESC}[0m{ESC}[?7h{ESC}[?25h{ESC}[?1049l")
        sys.stdout.flush()
        if self._old is not None:
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old)
        return False


# ---------------------------------------------------------------- input

_COMMON = {"\r": "enter", "\n": "enter", "\x7f": "backspace",
           "\x08": "backspace", "\t": "tab", "\x1b": "esc"}

_WIN_SPECIAL = {"H": "up", "P": "down", "K": "left", "M": "right",
                "G": "home", "O": "end", "S": "delete",
                ";": "f1", "<": "f2", "=": "f3", ">": "f4", "?": "f5",
                "@": "f6", "A": "f7", "B": "f8", "C": "f9", "D": "f10"}

_UNIX_SEQ = {"[A": "up", "[B": "down", "[C": "right", "[D": "left",
             "OA": "up", "OB": "down", "OC": "right", "OD": "left",
             "[H": "home", "[F": "end", "OH": "home", "OF": "end",
             "[1~": "home", "[4~": "end", "[3~": "delete",
             "OP": "f1", "OQ": "f2", "OR": "f3", "OS": "f4", "[15~": "f5",
             "[17~": "f6", "[18~": "f7", "[19~": "f8", "[20~": "f9",
             "[21~": "f10"}


def read_key(resize=True):
    """Wait for one key. Returns a single character, or a name:
    'up' 'down' 'left' 'right' 'enter' 'backspace' 'tab' 'esc'
    'home' 'end' 'delete'.
    Also returns 'resize' if the terminal size changes while waiting
    (turn off with resize=False)."""
    size = shutil.get_terminal_size((80, 24))
    if IS_WIN:
        while not msvcrt.kbhit():
            if resize and shutil.get_terminal_size((80, 24)) != size:
                return "resize"
            if _current_screen is not None and not _current_screen.background:
                _current_screen.tick()
            time.sleep(0.02)
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return _WIN_SPECIAL.get(msvcrt.getwch(), "")
        return _COMMON.get(ch, ch)

    fd = sys.stdin.fileno()
    while not select.select([fd], [], [], 0.02)[0]:
        if resize and shutil.get_terminal_size((80, 24)) != size:
            return "resize"
        if _current_screen is not None and not _current_screen.background:
            _current_screen.tick()
    raw = os.read(fd, 1)
    b0 = raw[0]
    extra = 3 if b0 >= 0xF0 else 2 if b0 >= 0xE0 else 1 if b0 >= 0xC0 else 0
    if extra:
        raw += os.read(fd, extra)
    ch = raw.decode("utf-8", errors="ignore")

    if ch == "\x1b":
        seq = ""
        while select.select([fd], [], [], 0.03)[0]:
            seq += os.read(fd, 1).decode("utf-8", errors="ignore")
            if len(seq) >= 2 and (seq[-1].isalpha() or seq[-1] == "~"):
                break
        if not seq:
            return "esc"
        return _UNIX_SEQ.get(seq, "")
    return _COMMON.get(ch, ch)



def _centered(cols, rows, w, h):
    return max(0, (cols - w) // 2), max(0, (rows - h) // 2)
