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

from . import core
from .core import EDGE, PALETTE, _centered, _sfx, read_key, wrap
from .menus import HMenu, Option, DetailLine
from .panel import Panel

def _draw_timer_bar(p, w, left, timer_fg):
    p.write(p.ih - 2, "━" * left, fg=timer_fg, col=1)
    p.write(p.ih - 2, "─" * (w - left), fg=EDGE, col=1 + left)


def focuser(target, title, message, region=None):
    """Highlight a panel or a live (col, row, width, height) content region."""
    screen = target.screen
    duration = 3.0
    deadline = time.monotonic() + duration
    ready = False
    drawn = None

    def bounds():
        rect = region() if region else None
        if not rect:
            return target.x, target.y, target.w, target.h
        col, row, w, h = rect
        return target.x + target.ix + col, target.y + target.ix + row, w, h

    def layout(cols, rows):
        left, right = target.x, cols - target.x - target.w
        width = max(6, min(42, max(left, right) - 2))
        height = len(textwrap.wrap(message, width - 4)) + 4
        x = left - width - 1 if left >= right else target.x + target.w + 1
        _, top, _, span = bounds()
        y = max(0, min(rows - height, top + (span - height) // 2))
        return x, y, width, height

    def draw(panel):
        panel.spotlight = (*bounds(), 0.3)
        for row, line in enumerate(textwrap.wrap(message, panel.iw - 2)):
            panel.write(row, line, col=1)
        footer(panel, time.monotonic(), force=True)

    def footer(panel, now, force=False):
        nonlocal ready, drawn
        ready = ready or now >= deadline
        width = max(0, panel.iw - 2)
        left = 0 if ready else round(width * min(1.0, (deadline - now) / duration))
        marker = (width, left, ready)
        if not force and marker == drawn:
            return False
        drawn = marker
        _draw_timer_bar(panel, width, left, "yellow")
        hint = "Enter to continue" if ready else "Any key to skip timer"
        panel.write(panel.ih - 1, hint.center(panel.iw), fg="yellow")
        return True

    card = Panel(screen, 0, 0, 1, 1, title=title, border_color="yellow",
                 layout=layout, on_draw=draw)
    card.add_ticker(lambda now: footer(card, now))
    try:
        _flush_input()
        while True:
            screen.render()
            key = read_key()
            if key == "resize":
                continue
            with screen.lock:
                if not ready and time.monotonic() < deadline:
                    footer(card, deadline)
                    _flush_input()
                    continue
            if key == "enter":
                break
    finally:
        card.close()
        screen.render()


# ---------------------------------------------------------------- toasts

_toasts = []


_NAMED_RGB = {"black": (0, 0, 0),
              **{name: tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
                 for name, value in PALETTE.items() if "_" not in name}}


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
        # stack upward from the bottom-right corner, over what the screen keeps there
        below = getattr(screen, "toast_room", 0)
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
        x, y = base(cols, rows)
        if dx != state["dx"] or y != p.y:
            state["dx"] = dx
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

class ReportLine(str):
    """A report string with optional display styling and an aligned value.
    It remains a string for logs, tests and automated playtest reporting."""
    def __new__(cls, text, fg=None, *, value="", heading=False, underline=False):
        obj = super().__new__(cls, text + ("  " + value if value else ""))
        obj.detail = DetailLine(text, fg, heading, value, underline=underline)
        obj.heading = heading
        return obj


def report_groups(*groups):
    """Turn (heading, rows) groups into a readable report, omitting empties."""
    out = []
    for title, rows in groups:
        rows = list(rows)
        if not rows:
            continue
        if out:
            out.append("")
        if title:
            out.append(ReportLine(title, "yellow", heading=True))
        out.extend(rows)
    return out


def _report_rows(lines, width):
    rows = []
    for line in lines:
        detail = line.detail if isinstance(line, ReportLine) else DetailLine(str(line))
        centered = isinstance(line, ReportLine) and line.heading
        rows.extend((part, "center" if centered else "left") for part in detail.wrap(width))
    return rows


class _ReportPanel(Panel):
    """A padded result card with a scrollable body and a reserved footer."""
    def __init__(self, screen, lines, title, border_color, width, place,
                 footer_rows=3, footer_draw=None, question=None):
        self.question = question
        self.lines = list(lines)
        self.preferred_w = width or min(48, max(34, len(title or "") + 6,
                           max((len(str(l)) + 4 for l in self.lines), default=0)))
        self.place = place or _centered
        self.footer_rows, self.footer_draw = footer_rows, footer_draw
        self.scroll = 0
        super().__init__(screen, 0, 0, 1, 1, title=title, border="round",
                         border_color=border_color, layout=self._layout,
                         on_draw=lambda p: p.draw_report())
        self.dim_below = True

    def _layout(self, cols, rows):
        w = min(self.preferred_w, max(6, cols - 2))
        body = _report_rows(self.lines, w - 4)
        if self.question is not None:
            self.footer_rows = len(wrap(self.question, w - 4)) + 3
        h = min(max(5, rows - 2), len(body) + self.footer_rows + 3)
        x, y = self.place(cols, rows, w, h)
        return max(0, min(x, cols - w)), max(0, min(y, rows - h)), w, h

    @property
    def body_rows(self):
        return _report_rows(self.lines, max(1, self.iw - 2))

    @property
    def capacity(self):
        return max(1, self.ih - self.footer_rows - 1)

    @property
    def max_scroll(self):
        return max(0, len(self.body_rows) - self.capacity)

    def move_scroll(self, step):
        self.scroll = min(self.max_scroll, max(0, self.scroll + step))
        self.draw_report()

    def draw_report(self):
        self.clear_content()
        rows = self.body_rows
        self.scroll = min(self.scroll, self.max_scroll)
        for i, (line, align) in enumerate(rows[self.scroll:self.scroll + self.capacity]):
            line.draw(self, i + 1, align, 1, self.iw - 2)
        if self.footer_draw:
            self.footer_draw(self)


def report(screen, lines, title="Report", seconds=3.0, width=None,
           border_color="green", timer_fg="green", place=None):
    """A scrollable result card. A key skips the timer, another closes it."""
    state = {"start": time.monotonic(), "full": False, "drawn": None}

    def footer(p):
        elapsed = time.monotonic() - state["start"]
        k = 1.0 if state["full"] or seconds <= 0 else min(1.0, elapsed / seconds)
        if k >= 1.0:
            state["full"] = True
        w = max(0, p.iw - 2)
        left = round((1 - k) * w)
        marker = (left, w, p.scroll, p.max_scroll, state["full"])
        changed = marker != state["drawn"]
        state["drawn"] = marker
        _draw_timer_bar(p, w, left, timer_fg)
        hint = ("↑/↓ scroll  ·  key: close" if p.max_scroll else
                "Any key: close") if state["full"] else (
                "↑/↓ scroll  ·  key: skip" if p.max_scroll else "Any key: skip")
        p.write(p.ih - 1, " " * p.iw)
        p.write(p.ih - 1, hint, fg="gray", align="center")
        return changed

    p = _ReportPanel(screen, lines, title, border_color, width, place,
                     footer_draw=footer)
    p.add_ticker(lambda now: footer(p))
    _sfx("open")
    try:
        while True:
            screen.render()
            key = read_key()
            if key == "resize":
                continue
            if key in ("up", "down", "w", "s") and p.max_scroll:
                p.move_scroll(-1 if key in ("up", "w") else 1)
                continue
            with screen.lock:
                footer(p)
            if not state["full"]:
                with screen.lock:
                    state["full"] = True
                    footer(p)
                continue
            break
    finally:
        _sfx("close")
        p.close()
        screen.render()


def report_choice(screen, lines, question, yes="Yes", no="No",
                  title="Report", width=None, border_color="green", place=None, **_):
    """A result card and a yes/no question; scroll longer battle reports."""
    def footer(p):
        p.write(p.ih - p.footer_rows, "─" * (p.iw - 2), fg=EDGE, col=1)
        q = wrap(question, p.iw - 2)
        for i, line in enumerate(q[:p.footer_rows - 3]):
            p.write(p.ih - p.footer_rows + 1 + i, line, fg="yellow", align="center")
        if p.max_scroll:
            p.write(p.ih - 2, "↑/↓ scroll", fg="gray", align="center")

    lines = list(lines)
    preferred = width or min(48, max(34, len(question) + 4,
                       max((len(str(l)) + 4 for l in lines), default=0)))
    p = _ReportPanel(screen, lines, title, border_color, preferred, place,
                     footer_draw=footer, question=question)

    class ChoiceMenu(HMenu):
        def handle_key(self, k):
            if k in ("up", "down", "w", "s") and p.max_scroll:
                p.move_scroll(-1 if k in ("up", "w") else 1)
                return True
            return False

    menu = ChoiceMenu(screen, 0, 0, p.iw, 1, [Option(yes), Option(no)],
                      border=None, close_on_select=True, escape_returns=1, gap=4,
                      layout=lambda c, r: (p.x + 1, p.y + p.h - 2, p.iw, 1))
    _sfx("open")
    try:
        return menu.run() == 0
    finally:
        menu.close()
        p.close()
        screen.render()


def wait(screen, word, seconds=1.5, slots=5, title=None, hold=0.35,
         border_color="gray", start=None, started_at=None, status=None,
         after=None, after_hold=0.9, until=1.0, place=None, dim_below=True, **bar_kw):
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
    default_title = title is None
    title = title or str(word).capitalize()
    extra = 1 if (status or after) else 0
    w = max(30, len(title) + 6, len(word) + slots * 4 + 8,
            len(bar_kw.get("done_text") or "") + slots * 4 + 8)
    h = 5 + extra
    where = place or _centered

    def layout(c, r):
        width = min(w, max(6, c - 2))
        x, y = where(c, r, width, h)
        return max(0, min(x, c - width)), max(0, min(y, r - h)), width, h

    p = Panel(screen, 0, 0, w, h, title=title, border="round",
              border_color=border_color, layout=layout)
    p.dim_below = dim_below
    top = 0
    bar_kw.setdefault("show_percent", default_title)
    bar_kw.setdefault("stages", (" ", "·", "•", "●"))
    bar_kw["framed"] = False  # one outer border, not two nested boxes
    bar = p.wait_bar(top, word, slots=slots, **bar_kw)
    line = {"text": None, "fg": "gray"}

    def redraw(panel):
        if line["text"] is not None:
            panel.write(top + 3, line["text"], fg=line["fg"], align="center")

    p.on_draw = redraw

    def show(text, fg="gray"):
        if text != line["text"] or fg != line["fg"]:
            line["text"], line["fg"] = text, fg
            p.write(top + 3, " " * p.iw)
            p.write(top + 3, text, fg=fg, align="center")
            return True
        return False

    def status_tick(now):
        return show(status(bar.progress))

    bar.fill(seconds, start=start, started_at=started_at, stop_at=until)
    if status:
        show(status(bar.progress))
        p.add_ticker(status_tick)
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
                    show(status(bar.progress))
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
        if core.backend is not None:
            core.backend.flush_keys()
        elif IS_WIN:
            while msvcrt.kbhit():
                msvcrt.getwch()
        else:
            fd = sys.stdin.fileno()
            while select.select([fd], [], [], 0)[0]:
                if not os.read(fd, 1024):     # end of input (a pipe, a test)
                    break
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
    p.dim_below = True
    _sfx("open")
    while True:
        screen.render()
        if read_key() != "resize":
            break
    _sfx("close")
    p.close()
    screen.render()


def confirm(screen, question, yes="Yes", no="No", width=30,
            border_color="cyan", spacing=0, default_no=False, note=None,
            **panel_kw):
    """Yes/no popup with the choices side by side (left/right).
    Returns True or False (esc counts as no). default_no starts the
    cursor on No. note: a gray line under the question, then a blank
    line before the choices."""
    lines = wrap(question, width - 4)
    notes = wrap(note, width - 4) if note else []
    gap = len(notes) + 1 if notes else 0
    h = len(lines) + 5 + 3 * spacing + gap

    def box_layout(c, r):
        x, y = _centered(c, r, width, h)
        return x, y, width, h

    def menu_layout(c, r):
        x, y = _centered(c, r, width, h)
        return x + 1, y + len(lines) + 2 + 2 * spacing + gap, width - 2, 2

    def content(p):
        for i, line in enumerate(lines):
            p.write(i + 1 + spacing, line, align="center")
        for i, line in enumerate(notes):
            p.write(len(lines) + 1 + spacing + i, line, fg="gray", align="center")

    box = Panel(screen, 0, 0, width, h, border_color=border_color,
                layout=box_layout, on_draw=content, **panel_kw)
    box.dim_below = True
    menu = HMenu(screen, 0, 0, width - 2, 2, [Option(yes), Option(no)],
                 border=None, close_on_select=True, escape_returns=1,
                 gap=4, layout=menu_layout)
    if default_no:
        menu.index = 1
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
    p.dim_below = True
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
