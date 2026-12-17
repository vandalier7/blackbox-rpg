"""tui.popups - toasts, reports, wait popups and dialogs (notify, confirm, text input)."""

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

from .core import _centered, _sfx, read_key, wrap
from .menus import HMenu, Option
from .panel import Panel

# ---------------------------------------------------------------- toasts

_toasts = []


_NAMED_RGB = {"black": (0, 0, 0), "red": (220, 80, 80),
              "green": (80, 200, 120), "yellow": (230, 200, 60),
              "blue": (70, 120, 220), "magenta": (190, 80, 190),
              "cyan": (60, 180, 220), "white": (229, 229, 229),
              "gray": (128, 128, 128), "grey": (128, 128, 128)}


def _rgb_of(color, default=(229, 229, 229)):
    if isinstance(color, str) and color.startswith("#") and len(color) == 7:
        return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    if isinstance(color, str):
        name = color.lower().replace("bright_", "").replace("bright", "")
        return _NAMED_RGB.get(name, default)
    return default


def _faded(rgb, k):
    """Colour at brightness k (1 = full, 0 = black) as hex."""
    return "#%02x%02x%02x" % tuple(round(c * k) for c in rgb)


def toast(screen, message, seconds=3.0, border_color="green", width=None,
          title=None, blink=3.0, slide=0.25):
    """A small message in the bottom-right corner that goes away by itself.
    It slides in from the right, stays for `seconds`, then blinks (fades to
    black and back, once a second) for `blink` seconds, and slides back out
    still blinking. Doesn't wait for a key, so it's safe to use from a
    job's on_done."""
    lines = wrap(message, (width or 30) - 4)
    w = width or max(len(l) for l in lines) + 4
    w = max(w, len(title or "") + 6)
    h = len(lines) + 2
    border_rgb = _rgb_of(border_color)
    text_rgb = _rgb_of(None)
    state = {"dx": None, "k": None}

    def base(c, r):
        # stack upward from the bottom-right corner
        below = 0
        for other in _toasts:
            if other is p:
                break
            below += other.h
        return max(0, c - w - 2), max(0, r - 2 - h - below)

    def layout(c, r):
        x, y = base(c, r)
        return x + (state["dx"] or 0), y, w, h

    def paint(k):
        """Draw everything at brightness k."""
        if k == state["k"]:
            return False
        state["k"] = k
        p.border_color = _faded(border_rgb, k)
        p.redraw_frame()
        for i, line in enumerate(lines):
            p.write(i, line, fg=_faded(text_rgb, k))
        return True

    p = Panel(screen, 0, 0, w, h, title=title, border_color=border_color,
              border="round", layout=lambda c, r: (max(0, c - w - 2), 1, w, h))
    _toasts.append(p)
    p.layout = layout
    p.on_draw = lambda p: (state.update(k=None), paint(state["k"] or 1.0))

    def restack():
        cols, rows = screen.size()
        for t in _toasts:
            t.resize(*t.layout(cols, rows))

    start = time.monotonic()
    hold_end = start + slide + seconds
    blink_end = hold_end + blink
    end = blink_end + slide
    cols, _ = screen.size()
    state["dx"] = cols                   # start off the right edge
    restack()
    paint(1.0)

    def tick(now):
        changed = False
        cols, rows = screen.size()
        # sliding: in at the start, out at the end (eased)
        if now < start + slide:
            u = (now - start) / slide
            dx = round((cols - base(cols, rows)[0]) * (1 - u) ** 2)
        elif now >= blink_end:
            u = min(1.0, (now - blink_end) / slide)
            dx = round((cols - base(cols, rows)[0]) * u * u)
        else:
            dx = 0
        if dx != state["dx"]:
            state["dx"] = dx
            x, y = base(cols, rows)
            p.move_to(x + dx, y)
            changed = True
        # blinking: full colour -> black -> full colour, once a second
        if now >= hold_end:
            t = now - hold_end
            k = 0.5 + 0.5 * math.cos(2 * math.pi * t)
            changed |= paint(round(k, 2))
        if now >= end:
            p.remove_ticker(tick)
            p.close()
            if p in _toasts:
                _toasts.remove(p)
            restack()
            return True
        return changed

    p.add_ticker(tick)
    screen.render()
    return p


# ---------------------------------------------------------------- reports

def report(screen, lines, title="Report", seconds=3.0, width=None,
           border_color="green", timer_fg="green", place=None):
    """A popup you have to dismiss. A timer runs down over `seconds`; once
    it's empty any key closes it. A key while it's still running empties
    it right away, so two quick presses always get you out."""
    lines = [str(l) for l in lines]
    w = width or max(30, max((len(l) for l in lines), default=0) + 6,
                     len(title or "") + 6)
    body = []
    for l in lines:
        body += wrap(l, w - 4)
    h = len(body) + 6
    where = place or _centered            # place(cols, rows, w, h) -> x, y
    p = Panel(screen, 0, 0, w, h, title=title, border="round",
              border_color=border_color,
              layout=lambda c, r: (*where(c, r, w, h), w, h))
    state = {"start": time.monotonic(), "full": False, "drawn": -1}

    def draw(now):
        # the timer runs down from full to empty
        k = 1.0 if state["full"] else min(1.0, (now - state["start"]) / seconds)
        if k >= 1.0:
            state["full"] = True
        left = round((1 - k) * (p.iw - 2))
        if left == state["drawn"]:
            return False
        state["drawn"] = left
        p.write(p.ih - 2, "━" * left, fg=timer_fg, col=1)
        p.write(p.ih - 2, "─" * (p.iw - 2 - left), fg="#444444",
                col=1 + left)
        return True

    for i, line in enumerate(body):
        p.write(i + 1, line, align="center")
    p.write(p.ih - 1, "any key: close", fg="gray", align="center")
    draw(time.monotonic())
    p.add_ticker(draw)
    _sfx("open")
    while True:
        screen.render()
        key = read_key()
        if key == "resize":
            continue
        if not state["full"]:
            with screen.lock:
                state["full"] = True
                draw(time.monotonic())
            continue
        break
    _sfx("close")
    p.close()
    screen.render()


def report_choice(screen, lines, question, yes="Yes", no="No",
                  title="Report", width=None, border_color="green", **_):
    """A report and a yes/no question in one panel, answerable right away:
    left/right picks, enter confirms. Returns True for yes, False for no
    (esc counts as no)."""
    lines = [str(l) for l in lines]
    w = width or max(32, max((len(l) for l in lines + [question]),
                             default=0) + 6, len(title or "") + 6)
    body = []
    for l in lines:
        body += wrap(l, w - 4)
    q_lines = wrap(question, w - 4)
    h = len(body) + len(q_lines) + 6
    p = Panel(screen, 0, 0, w, h, title=title, border="round",
              border_color=border_color,
              layout=lambda c, r: (*_centered(c, r, w, h), w, h))
    for i, line in enumerate(body):
        p.write(i + 1, line, align="center")
    q_row = len(body) + 2
    for i, line in enumerate(q_lines):
        p.write(q_row + i, line, fg="yellow", align="center")
    menu_layout = (lambda c, r: (p.x + 1, p.y + 1 + q_row + len(q_lines),
                                 w - 2, 1))
    menu = HMenu(screen, 0, 0, w - 2, 1, [Option(yes), Option(no)],
                 border=None, close_on_select=True, escape_returns=1, gap=4,
                 layout=menu_layout)
    _sfx("open")
    choice = menu.run()
    p.close()
    screen.render()
    return choice == 0


def wait(screen, word, seconds=1.5, slots=5, title=None, hold=0.35,
         border_color="gray", start=None, started_at=None, status=None,
         after=None, after_hold=0.9, until=1.0, place=None, **bar_kw):
    """Popup wait bar that fills over `seconds`, holds a moment, and closes.
    start=0.4 resumes from 40%; started_at=a time.time() stamp resumes from
    the clock. Keys pressed while it runs are thrown away.

    status: optional fn(progress 0..1) -> text shown under the bar while
            it fills (e.g. minutes passing).
    after:  optional text (or fn() -> text) shown under the bar once it's
            full, for after_hold seconds (e.g. the new time).
    until:  stop at this progress instead of full (e.g. 0.4 when something
            interrupts). With start, it shows one piece of a longer task;
            `seconds` is still the time for the whole bar."""
    probe = len(word) + slots * 4 + 3
    extra = 1 if (status or after) else 0
    w = max(probe + 4, len(title or "") + 6)
    h = 5 + extra
    where = place or _centered            # place(cols, rows, w, h) -> x, y
    p = Panel(screen, 0, 0, w, h, title=title, border=None if not title
              else "single", border_color=border_color,
              layout=lambda c, r: (*where(c, r, w, h), w, h))
    top = 0 if title else 1
    bar = p.wait_bar(top, word, slots=slots, **bar_kw)
    line = {"text": None}

    def show(text, fg="gray"):
        if text != line["text"]:
            line["text"] = text
            p.write(top + 3, " " * p.iw)
            p.write(top + 3, text, fg=fg, align="center")
            return True
        return False

    def status_tick(now):
        return show(status(bar.progress))

    if status:
        show(status(0.0))
        p.add_ticker(status_tick)
    bar.fill(seconds, start=start, started_at=started_at)
    end = None
    while True:
        if not screen.background:
            screen.tick()
        screen.render()
        now = time.monotonic()
        if until < 1.0 and bar.progress >= until and end is None:
            with screen.lock:
                bar.pause()
                bar.set(until)
        stopped = bar.done or (until < 1.0 and bar.progress >= until)
        if stopped and end is None:
            with screen.lock:
                p.remove_ticker(status_tick)
                if after:
                    show(after() if callable(after) else after, fg=None)
                elif status:
                    show(status(1.0))
            end = now + (after_hold if after else hold)
            if end <= now:
                break            # no hold: close at once, no "done" frame
        if end is not None and now >= end:
            break
        time.sleep(0.02)
    _flush_input()
    p.close()
    screen.render()


def _flush_input():
    """Drop keys typed while the game was busy."""
    try:
        if IS_WIN:
            while msvcrt.kbhit():
                msvcrt.getwch()
        else:
            fd = sys.stdin.fileno()
            while select.select([fd], [], [], 0)[0]:
                os.read(fd, 1024)
    except Exception:
        pass


# ---------------------------------------------------------------- dialogs
def notify(screen, message, title=None, width=34, border_color="yellow",
           hint="press any key", **panel_kw):
    """Popup message. Waits for a key, then disappears."""
    lines = wrap(message, width - 4)
    h = len(lines) + 4 + (1 if hint else 0)

    def content(p):
        for i, line in enumerate(lines):
            p.write(i + 1, line, align="center")
        if hint:
            p.write(p.ih - 1, f"· {hint} ·", fg="gray", align="center")

    p = Panel(screen, 0, 0, width, h, title=title, border_color=border_color,
              layout=lambda c, r: (*_centered(c, r, width, h), width, h),
              on_draw=content, **panel_kw)
    _sfx("open")
    while True:
        screen.render()
        if read_key() != "resize":
            break
    _sfx("close")
    p.close()
    screen.render()


def confirm(screen, question, yes="Yes", no="No", width=30,
            border_color="cyan", **panel_kw):
    """Yes/no popup with the choices side by side (left/right).
    Returns True or False (esc counts as no)."""
    lines = wrap(question, width - 4)
    h = len(lines) + 5

    def box_layout(c, r):
        x, y = _centered(c, r, width, h)
        return x, y, width, h

    def menu_layout(c, r):
        x, y = _centered(c, r, width, h)
        return x + 1, y + len(lines) + 2, width - 2, 2

    def content(p):
        for i, line in enumerate(lines):
            p.write(i + 1, line, align="center")

    box = Panel(screen, 0, 0, width, h, border_color=border_color,
                layout=box_layout, on_draw=content, **panel_kw)
    menu = HMenu(screen, 0, 0, width - 2, 2, [Option(yes), Option(no)],
                 border=None, close_on_select=True, escape_returns=1,
                 gap=4, layout=menu_layout)
    choice = menu.run()
    box.close()
    screen.render()
    return choice == 0


def text_input(screen, prompt, max_len=12, kind="str", width=None,
               border_color="cyan", title=None, caret_color="yellow",
               blink_ms=500, **panel_kw):
    """Typed input popup. kind: 'str', 'int' or 'float'.
    The typing spot is a blinking colored underline (the real cursor
    stays hidden at 0,0). Returns the value, or None if cancelled (esc)."""
    width = width or max(len(prompt) + 4, max_len + 6, 24)
    h = 7

    def content(p):
        p.write(0, prompt, align="center")
        p.write(4, "enter: ok   esc: cancel", fg="gray", align="center")

    p = Panel(screen, 0, 0, width, h, title=title, border_color=border_color,
              layout=lambda c, r: (*_centered(c, r, width, h), width, h),
              on_draw=content, **panel_kw)
    field_x = max(0, (p.iw - max_len) // 2)
    text = ""
    caret = {"on": True, "since": time.monotonic()}

    def draw_field():
        p.write(2, text + "_" * (max_len - len(text)), col=field_x)
        if len(text) < max_len:
            p.write(2, "_" if caret["on"] else " ", fg=caret_color,
                    bold=True, col=field_x + len(text))

    def blink(now):
        # called by the screen while waiting for keys
        if (now - caret["since"]) * 1000 >= blink_ms:
            caret["on"] = not caret["on"]
            caret["since"] = now
            draw_field()
            return True
        return False

    p.add_ticker(blink)

    def allowed(ch):
        if kind == "int":
            return ch.isdigit() or (ch == "-" and not text)
        if kind == "float":
            return (ch.isdigit() or (ch == "-" and not text)
                    or (ch == "." and "." not in text))
        return ch.isprintable()

    while True:
        with screen.lock:
            draw_field()
            screen.render()

        key = read_key()
        if key == "resize":
            continue
        caret["on"], caret["since"] = True, time.monotonic()  # show on typing
        if key == "esc":
            _sfx("back")
            p.close()
            screen.render()
            return None
        if key == "backspace":
            if text:
                text = text[:-1]
                _sfx("delete")
        elif key == "enter":
            if not text:
                _sfx("error")
                continue
            try:
                value = int(text) if kind == "int" else \
                    float(text) if kind == "float" else text
            except ValueError:
                _sfx("error")
                continue
            _sfx("select")
            p.close()
            screen.render()
            return value
        elif len(key) == 1:
            if len(text) < max_len and allowed(key):
                text += key
                _sfx("type")
            else:
                _sfx("error")
