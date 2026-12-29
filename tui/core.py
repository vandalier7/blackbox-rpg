"""tui.core - colours, text wrapping, layers, the screen, the terminal and key input."""

from functools import lru_cache
from dataclasses import dataclass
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


# Voice hooks, the same way: voices.attach(tui) sets them.
on_voice = None     # (name, chars, times, end) -> something with stop(), or None
on_cast = None      # (names): who is about to talk


def say(name, chars, times, end):
    """Say a line out loud. None if nobody has a voice for it."""
    if on_voice is not None:
        try:
            return on_voice(name, chars, times, end)
        except Exception:
            pass
    return None


def cast(names):
    if on_cast is not None:
        try:
            on_cast(names)
        except Exception:
            pass


sfx = _sfx   # public: tui.sfx("error") plays a UI sound from game code

# Profiler hooks (profiler.py sets them when enabled):
# frame_hook(build_s, write_s, chars) after every render, and
# thread_hook() once per background tick.
frame_hook = None
thread_hook = None


# Where the game shows itself. None: the terminal. window/app.py puts its
# Window here, which takes over the size, the frames and the keys.
backend = None

_size_cache = [0.0, (80, 24)]


def terminal_size(max_age=0.25):
    """The terminal's (cols, rows), checked at most every max_age seconds:
    on Windows asking the console costs about half a millisecond."""
    if backend is not None:
        return backend.size()
    now = time.monotonic()
    if now - _size_cache[0] >= max_age:
        _size_cache[1] = tuple(shutil.get_terminal_size((80, 24)))
        _size_cache[0] = now
    return _size_cache[1]


def _toggle_profiler():
    """Start/stop profiler.py (if the game ships it)."""
    global frame_hook, thread_hook
    try:
        import profiler
    except ImportError:
        return
    frame_hook = profiler.record_frame
    thread_hook = profiler.thread_tick
    profiler.toggle(_current_screen)


# ---------------------------------------------------------------- colors

_NAMED = {"black": 0, "red": 1, "green": 2, "yellow": 3,
          "blue": 4, "magenta": 5, "cyan": 6, "white": 7}


INHERIT = "inherit"   # bg only: take the background of whatever is below


# The game's own shades for the named colors, so it looks the same in every
# terminal. "gray" is readable secondary text; DISABLED is what can't be
# picked, EDGE the quiet lines around and between things.
PALETTE = {
    "red": "#e0564f", "green": "#4fc47f", "yellow": "#f2c84b",
    "blue": "#4f8fe6", "magenta": "#c678dd", "cyan": "#4db8d9",
    "white": "#e8e8ea", "gray": "#9c9ca6", "grey": "#9c9ca6",
    "bright_red": "#ff7a70", "bright_green": "#6fe39b",
    "bright_yellow": "#ffe07a", "bright_blue": "#7ab0ff",
    "bright_magenta": "#e09cf2", "bright_cyan": "#7fd8f2",
    "bright_white": "#ffffff",
}
DISABLED = "#62626c"
EDGE = "#4a4a54"


@dataclass(frozen=True)
class PulseColor:
    """A smooth grayscale sheen, with a phase offset per character."""
    offset: int = 0
    low: int = 165
    high: int = 255
    period: float = 1.4

    def at(self, now):
        phase = now / self.period - self.offset / 12.0
        k = (1.0 + math.cos(2.0 * math.pi * phase)) / 2.0
        v = round(self.low + (self.high - self.low) * k)
        return f"#{v:02x}{v:02x}{v:02x}"


@dataclass(frozen=True)
class GlowColor(PulseColor):
    """One color that slowly fades down and back up. It asks for attention
    (points to spend, low HP) or marks what has the keys."""
    color: str = "#f2c84b"
    dim: float = 0.45           # brightness at the bottom of the cycle
    period: float = 2.4

    def at(self, now):
        # few steps, so a glow costs few terminal writes
        k = round(4 + 4 * math.cos(2.0 * math.pi * now / self.period)) / 8
        return _dim_color(self.color, factor=self.dim + (1 - self.dim) * k)


def glow(color, dim=0.45, period=2.4):
    return color if isinstance(color, PulseColor) else \
        GlowColor(color=color or "white", dim=dim, period=period)


def soft(color, k=0.55):
    """A color toned down, for frames that shouldn't outshine their content."""
    if color is None or isinstance(color, PulseColor):
        return color
    if color in ("gray", "grey"):
        return EDGE
    return _dim_color(color, factor=k)



def _color_code(color, bg=False):
    if isinstance(color, PulseColor):
        color = color.at(0.0)  # validate; composition resolves live colors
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
        if name in PALETTE:
            return _color_code(PALETTE[name], bg)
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


_ANSI_RGB = ((0,0,0), (205,49,49), (13,188,121), (229,229,16),
             (36,114,200), (188,63,188), (17,168,205), (229,229,229),
             (102,102,102), (241,76,76), (35,209,139), (245,245,67),
             (59,142,234), (214,112,214), (41,184,219), (255,255,255))

FADE_SECONDS = 0            # how long a popup or a new screen fades in
FADE_STEPS = 5


@lru_cache(maxsize=4096)
def _dim_color(color, background=False, factor=None):
    if isinstance(color, PulseColor):    # caught between two frames of its glow
        color = color.at(0.0)
    if color is None or color == INHERIT:
        if background:
            return color if factor is None else "#000000"
        rgb = _ANSI_RGB[7]
    elif isinstance(color, int):
        if color < 16:
            rgb = _ANSI_RGB[color]
        elif color < 232:
            n = color - 16
            levels = (0, 95, 135, 175, 215, 255)
            rgb = (levels[n // 36], levels[n // 6 % 6], levels[n % 6])
        else:
            rgb = (8 + (color - 232) * 10,) * 3
    elif color.startswith('#'):
        rgb = tuple(int(color[i:i+2], 16) for i in (1, 3, 5))
    else:
        name = color.lower()
        if name in PALETTE:
            rgb = tuple(int(PALETTE[name][i:i+2], 16) for i in (1, 3, 5))
        else:
            bright = name.startswith('bright')
            if bright:
                name = name[6:].lstrip('_')
            rgb = _ANSI_RGB[_NAMED[name] + 8 * bright]
    factor = 0.35 if factor is None else factor
    return '#%02x%02x%02x' % tuple(round(c * factor) for c in rgb)

@lru_cache(maxsize=8192)
def _dim_cell(cell):
    ch, style = cell
    fg, bg = style[:2]
    return ch, (_dim_color(fg), _dim_color(bg, True), *style[2:])


def _sgr(style):
    """Style tuple -> ANSI escape string. Also validates the colors."""
    s = _sgr_cache.get(style)
    if s is None:
        fg, bg, bold = style[:3]
        parts = ["0"]
        if bold:
            parts.append("1")
        if len(style) > 3 and style[3]:
            parts.append("4")
        code = _color_code(fg)
        if code:
            parts.append(code)
        code = _color_code(bg, bg=True)
        if code:
            parts.append(code)
        s = f"{ESC}[{';'.join(parts)}m"
        _sgr_cache[style] = s
    return s


# Optional named entities registered by the panel text highlighter.
_wrap_words = None


def wrap(text, width):
    """Word-wrap text, keeping explicit newlines and fitting named entities intact."""
    from .censor import clean          # (censor needs core: import late)
    lines = []
    for para in clean(str(text)).split("\n"):
        if _wrap_words:
            para = _wrap_words.sub(
                lambda m: m.group().replace(" ", "\u00a0")
                if len(m.group()) <= width else m.group(), para)
        lines.extend(line.replace("\u00a0", " ")
                     for line in (textwrap.wrap(para, max(1, width)) or [""]))
    return lines


# ---------------------------------------------------------------- layer

class Layer:
    """A rectangle of cells. None = transparent, shows what's below."""

    def __init__(self, x, y, w, h, visible=True):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.z = 0
        self.visible = visible
        self.dim_below = False
        self.spotlight = None  # (x, y, width, height, outside brightness)
        self.layout = None
        self.art = None        # high-res art for a window (window/art.py)
        self.terminal_only = False     # a window over its own art leaves it out
        self.glass = None      # there: 0 see-through .. 1 solid (None: solid)
        self._pulse_cells = set()
        self._sheen = False        # a fast pulse, not only slow glows?
        self._shown_at = None      # when dim_below was first drawn (fade in)
        self._inherit = False      # any cell with an INHERIT background?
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
        self._pulse_cells.clear()
        self._sheen = False
        self._inherit = False
        self.grid = [[None] * self.w for _ in range(self.h)]

    def fill(self, ch=" ", fg=None, bg=None, bold=False, underline=False):
        """Make the whole layer opaque with one char/style."""
        style = (fg, bg, bold, True) if underline else (fg, bg, bold)
        _sgr(style)
        cell = (ch, style)
        self._pulse_cells.clear()
        self._sheen = False
        self._inherit = bg == INHERIT
        self.grid = [[cell] * self.w for _ in range(self.h)]

    def put(self, x, y, text, fg=None, bg=None, bold=False, underline=False):
        """Write text at local (x, y). Clipped to the layer."""
        if not 0 <= y < self.h:
            return
        style = (fg, bg, bold, True) if underline else (fg, bg, bold)
        if style not in _sgr_cache:
            _sgr(style)
        text = str(text)
        start, end = max(0, x), min(self.w, x + len(text))
        if start >= end:
            return
        if bg == INHERIT:
            self._inherit = True
        # one slice assignment instead of a cell at a time
        self.grid[y][start:end] = [(ch, style) for ch in text[start - x:end - x]]
        pulse = self._pulse_cells
        if isinstance(fg, PulseColor):
            self._sheen = self._sheen or not isinstance(fg, GlowColor)
            pulse.update((cx, y) for cx in range(start, end))
        elif pulse:
            pulse.difference_update((cx, y) for cx in range(start, end))

    def blit(self, x, y, cells, clip=None):
        """Copy a grid of cells (e.g. pixelart.to_cells) onto this layer
        at (x, y). None cells are skipped so what's already here shows.
        clip: optional (x1, y1, x2, y2) area to stay inside."""
        x1, y1, x2, y2 = clip or (0, 0, self.w, self.h)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(self.w, x2), min(self.h, y2)
        pulse = self._pulse_cells
        cache = _sgr_cache
        grid = self.grid
        for r in range(max(0, y1 - y), min(len(cells), y2 - y)):
            row = cells[r]
            ty = y + r
            dest = grid[ty]
            for c in range(max(0, x1 - x), min(len(row), x2 - x)):
                cell = row[c]
                if cell is None:
                    continue
                tx = x + c
                st = cell[1]
                bg = st[1]
                if bg is None or bg == INHERIT:
                    under = dest[tx]
                    bg = under[1][1] if under else INHERIT
                    st = (st[0], bg, *st[2:])
                    if bg == INHERIT:
                        self._inherit = True
                    cell = (cell[0], st)
                if st not in cache:
                    _sgr(st)
                dest[tx] = cell
                if isinstance(st[0], PulseColor):
                    self._sheen = self._sheen or not isinstance(st[0], GlowColor)
                    pulse.add((tx, ty))
                elif pulse:
                    pulse.discard((tx, ty))

    def erase(self, x, y, length=1):
        """Make cells transparent again."""
        if not 0 <= y < self.h:
            return
        start, end = max(0, x), min(self.w, x + length)
        if start < end:
            self.grid[y][start:end] = [None] * (end - start)
            if self._pulse_cells:
                self._pulse_cells.difference_update((cx, y) for cx in range(start, end))

    def move_to(self, x, y):
        self.x, self.y = x, y

    def animate(self, now):
        """Override to animate. Return True if anything changed."""
        return False


# A terminal cell has two vertical mini pixels. An overlay stores only
# the pixels it paints; untouched halves are sampled during composition.
_UNPAINTED = object()


def _pixel_mix(base, ink, opacity, now):
    if opacity >= 1:
        return ink
    def rgb(color):
        if isinstance(color, PulseColor):
            color = color.at(now)
        value = _dim_color(color, background=True, factor=1)
        return [int(value[i:i+2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(a + (b-a)*opacity)
                                   for a, b in zip(rgb(base), rgb(ink)))


class PixelOverlay(Layer):
    """Sparse mini-pixel layer. Coordinates are (column, doubled row).

    paint() and stamp() leave holes transparent, including a hole in the
    same character cell as a painted pixel. Ordinary text is protected.
    """

    def __init__(self, x, y, w, h, visible=True):
        super().__init__(x, y, w, h, visible)
        self.pixels = {}
        self.opacity = 1.0
        self.cover_glyphs = frozenset()  # decorative (character, foreground) pairs

    def clear(self):
        self.pixels.clear()

    def paint(self, x, y, color):
        if not (0 <= x < self.w and 0 <= y < self.h * 2):
            return
        if color is None:
            raise ValueError("A particle needs an explicit color")
        key = (x, y // 2)
        pair = self.pixels.setdefault(key, [_UNPAINTED, _UNPAINTED])
        pair[y % 2] = color

    def stamp(self, x, y, pattern, color):
        """Draw a mini-pixel mask of '1's; all other positions are holes."""
        for dy, row in enumerate(pattern):
            for dx, pixel in enumerate(row):
                if pixel == "1":
                    self.paint(x + dx, y + dy, color)

    def _composite(self, back, w, h, now):
        if self.opacity <= 0:
            return
        for (x, row), pair in self.pixels.items():
            sx, sy = self.x + x, self.y + row
            if not (0 <= sx < w and 0 <= sy < h):
                continue
            ch, style = back[sy][sx]
            fg, bg = style[:2]
            # A missing background denotes the terminal background, not
            # the default foreground. Keep it in the background channel.
            if ch == "\u2580":
                top, bottom = (fg if fg is not None else "white"), bg
            elif ch == "\u2584":
                top, bottom = bg, (fg if fg is not None else "white")
            elif ch == "\u2588":
                top = bottom = fg if fg is not None else "white"
            elif ch == " " or (ch, fg) in self.cover_glyphs:
                top = bottom = bg
            else:
                # Text cannot be represented by two solid mini pixels.
                continue
            if pair[0] is not _UNPAINTED:
                top = _pixel_mix(top, pair[0], self.opacity, now)
            if pair[1] is not _UNPAINTED:
                bottom = _pixel_mix(bottom, pair[1], self.opacity, now)
            if isinstance(top, PulseColor):
                top = top.at(now)
            if isinstance(bottom, PulseColor):
                bottom = bottom.at(now)
            if top is None:
                cell = ("\u2584", (bottom, None, False))
            elif top == bottom:
                cell = ("\u2588", (top, None, False))
            else:
                cell = ("\u2580", (top, bottom, False))
            back[sy][sx] = cell


def _darken(cells, factor):
    """Composed cells at a lower brightness."""
    dimmed = {}                       # each style dims once per frame

    def dim(cell):
        ch, st = cell
        new = dimmed.get(st)
        if new is None:
            new = dimmed[st] = (_dim_color(st[0], factor=factor),
                                _dim_color(st[1], True, factor=factor),
                                *st[2:])
        return ch, new
    return [list(map(dim, row)) for row in cells]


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
        self.on_tick = None
        self._pulse_frame = None
        self._size_at = 0.0
        self.frame_effect = None
        self.brightness = 1.0
        self._fade_at = None      # a new screen started fading in then
        self._fading = False      # the last frame was part of a fade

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
        if self._front is None or backend is not None:
            return                   # (a window shows only what we draw)
        for yy in range(max(0, y), min(self.h, y + h)):
            row = self._front[yy]
            for xx in range(max(0, x), min(self.w, x + w)):
                row[xx] = None

    def invalidate(self):
        """Wipe the whole terminal and redraw everything on the next
        render (use when switching to a completely different screen).
        The new screen fades in quickly."""
        self._front = None
        self._fade_at = time.monotonic()

    def _fade(self, since, now):
        """0..1 progress of a fade in, in FADE_STEPS steps. Only the
        background thread can finish one, so without it there is none."""
        if not self.background or since is None or now - since >= FADE_SECONDS:
            return 1.0
        self._fading = True
        return (1 + int((now - since) / FADE_SECONDS * FADE_STEPS)) / (FADE_STEPS + 1)

    def raise_layer(self, layer):
        """Put a layer (and anything attached to it) on top of everything."""
        self.add(layer)
        for child in getattr(layer, "children", []):
            self.add(child)

    def size(self):
        return terminal_size()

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
            if self.on_tick is not None:
                self.on_tick(now)
            changed = [layer.animate(now) for layer in list(self.layers)
                       if layer.visible]
            # glows are slow: a third of the frames a sheen gets will do
            sheen = any(layer.visible and layer._pulse_cells and layer._sheen
                        for layer in self.layers)
            frame = int(now * 16) if sheen else int(now * 6)
            pulsing = (frame != self._pulse_frame and
                       any(layer.visible and layer._pulse_cells for layer in self.layers))
            self._pulse_frame = frame
            resized = (self._front is not None
                       and self.size() != (self.w, self.h))
            if any(changed) or pulsing or resized or self._fading:
                self.render()

    # drawing
    def _compose(self, W, H):
        back = [[BLANK] * W for _ in range(H)]
        now = time.monotonic()
        self._fading = False
        # A window draws the effects itself when they play over its art.
        art = backend is not None and any(l.visible and l.art for l in self.layers)
        for layer in self.layers:
            if not layer.visible or art and layer.terminal_only:
                continue
            if layer.dim_below:
                if layer._shown_at is None:
                    layer._shown_at = now
                k = self._fade(layer._shown_at, now)
                if k >= 1:
                    back = [list(map(_dim_cell, row)) for row in back]
                else:
                    back = _darken(back, 1 - 0.65 * k)
            if layer.spotlight is not None:
                x, y, w, h, factor = layer.spotlight
                for r, row in enumerate(back):
                    for c, cell in enumerate(row):
                        if x <= c < x + w and y <= r < y + h:
                            continue
                        ch, st = cell
                        row[c] = (" ", ("black", "black", False)) if factor <= 0 else (ch, (_dim_color(st[0], factor=factor), st[1] if art and st[1] is None else _dim_color(st[1], True, factor=factor), *st[2:]))
            if isinstance(layer, PixelOverlay):
                if not art:
                    layer._composite(back, W, H, now)
                continue
            x0 = layer.x
            c0, c1 = max(0, -x0), min(layer.w, W - x0)
            if c0 >= c1:
                continue
            plain = not layer._pulse_cells and not layer._inherit
            for r in range(max(0, -layer.y), min(layer.h, H - layer.y)):
                sy = layer.y + r
                brow = back[sy]
                lrow = layer.grid[r]
                if plain:
                    seg = lrow[c0:c1]
                    if None not in seg:          # opaque: copy the whole run
                        brow[x0 + c0:x0 + c1] = seg
                        continue
                    for c, cell in enumerate(seg, c0):
                        if cell is not None:
                            brow[x0 + c] = cell
                    continue
                for c in range(c0, c1):
                    cell = lrow[c]
                    if cell is None:
                        continue
                    sx = x0 + c
                    if 0 <= sx < W:
                        st = cell[1]
                        if isinstance(st[0], PulseColor):
                            st = (st[0].at(now), *st[1:])
                            cell = (cell[0], st)
                        if st[1] == INHERIT:
                            cell = (cell[0], (st[0], brow[sx][1][1], *st[2:]))
                        brow[sx] = cell
        if self.frame_effect and W and H and not (
                art and hasattr(self.frame_effect, "shift")):   # (the window moves it all)
            back = self.frame_effect(back)
        if self.brightness <= 0:
            return [[(" ", ("black", "black", False))] * W for _ in range(H)]
        factor = self.brightness * self._fade(self._fade_at, now)
        return _darken(back, factor) if factor < 1 else back

    def fade_from_black(self, seconds=1.2, frames=24):
        """Fade the composed scene, including art and all panel backgrounds."""
        for step in range(1, frames + 1):
            with self.lock:
                self.brightness = step / frames
                self.render()
            time.sleep(seconds / frames)

    def render(self):
        with self.lock:
            self._render()

    def _render(self):
        t0 = time.perf_counter() if frame_hook else 0.0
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
        if backend is not None:
            self._front = back
            backend.present(self, back)
            return
        current = None
        front = self._front
        add = out.append
        sgr = _sgr_cache
        for y in range(H):
            frow, brow = front[y], back[y]
            if frow == brow:
                continue
            x = 0
            while x < W:
                if brow[x] == frow[x]:
                    x += 1
                    continue
                add(f"{ESC}[{y + 1};{x + 1}H")
                while x < W and brow[x] != frow[x]:
                    ch, style = brow[x]
                    if style != current:
                        add(sgr.get(style) or _sgr(style))
                        current = style
                    add(ch)
                    x += 1
            front[y] = brow

        if out:
            out.append(f"{ESC}[0m{ESC}[H")   # cursor back to 0, 0
            text = "".join(out)
            if frame_hook:
                t1 = time.perf_counter()
            self.out.write(text)
            self.out.flush()
            if frame_hook:
                frame_hook(t1 - t0, time.perf_counter() - t1, len(text))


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
        if backend is not None:
            pass
        elif IS_WIN:
            _enable_windows_vt()
        else:
            self._fd = sys.stdin.fileno()
            self._old = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
        # alt screen, hide cursor, no autowrap
        if backend is None:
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
                if thread_hook:
                    thread_hook()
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
        if backend is None:
            sys.stdout.write(f"{ESC}[0m{ESC}[?7h{ESC}[?25h{ESC}[?1049l")
            sys.stdout.flush()
        if self._old is not None:
            termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old)
        return False


# ---------------------------------------------------------------- input

# The game as others get it (an .exe; android/main.py sets it for the phone):
# without the function keys, which are for testing, and without the cutscenes
# on the first menu.
BUILT = getattr(sys, "frozen", False)
FUNCTION_KEYS = {f"f{i}" for i in range(1, 13)}

_COMMON = {"\r": "enter", "\n": "enter", "\x7f": "backspace",
           "\x08": "backspace", "\t": "tab", "\x1b": "esc"}

_WIN_SPECIAL = {"H": "up", "P": "down", "K": "left", "M": "right",
                "G": "home", "O": "end", "S": "delete",
                ";": "f1", "<": "f2", "=": "f3", ">": "f4", "?": "f5",
                "@": "f6", "A": "f7", "B": "f8", "C": "f9", "D": "f10",
                "\x85": "f11", "\x86": "f12"}

_UNIX_SEQ = {"[A": "up", "[B": "down", "[C": "right", "[D": "left",
             "OA": "up", "OB": "down", "OC": "right", "OD": "left",
             "[H": "home", "[F": "end", "OH": "home", "OF": "end",
             "[1~": "home", "[4~": "end", "[3~": "delete",
             "OP": "f1", "OQ": "f2", "OR": "f3", "OS": "f4", "[15~": "f5",
             "[17~": "f6", "[18~": "f7", "[19~": "f8", "[20~": "f9",
             "[21~": "f10", "[23~": "f11", "[24~": "f12"}

if BUILT:
    _WIN_SPECIAL = {code: key for code, key in _WIN_SPECIAL.items() if key not in FUNCTION_KEYS}
    _UNIX_SEQ = {code: key for code, key in _UNIX_SEQ.items() if key not in FUNCTION_KEYS}


def poll_key():
    """Read one already-pending terminal key, or None."""
    if backend is not None:
        return read_key(resize=False) if backend.key_ready() else None
    try:
        ready = msvcrt.kbhit() if IS_WIN else select.select([sys.stdin.fileno()], [], [], 0)[0]
        return read_key(resize=False) if ready else None
    except (OSError, ValueError):
        return None


def new_place(loading=False):
    """Another place comes next. The game's window fades to it; a terminal
    shows it right away. `loading`: it's a whole game, which may take longer."""
    if hasattr(backend, "new_place"):
        backend.new_place(loading)


def read_key(resize=True):
    """Wait for one key (see _read_key). The reserved shortcut toggles
    the profiler and is never returned."""
    while True:
        key = _read_key(resize)
        if key != "f12":
            return key
        _toggle_profiler()


def _read_key(resize=True):
    """Wait for one key. Returns a single character, or a name:
    'up' 'down' 'left' 'right' 'enter' 'backspace' 'tab' 'esc'
    'home' 'end' 'delete'.
    Also returns 'resize' if the terminal size changes while waiting
    (turn off with resize=False)."""
    size = terminal_size()
    if backend is not None:
        while not backend.key_ready():
            if resize and terminal_size() != size:
                return "resize"
            if _current_screen is not None and not _current_screen.background:
                _current_screen.tick()
            time.sleep(0.01)
        return backend.next_key()
    if IS_WIN:
        while not msvcrt.kbhit():
            if resize and terminal_size() != size:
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
        if resize and terminal_size() != size:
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
