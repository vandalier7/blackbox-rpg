"""tui.menus - info panel, number ticker, options and menus (vertical, side, tabbed)."""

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

from .core import DISABLED, EDGE, _color_code, _sfx, read_key, wrap
from .panel import BORDERS, Panel, LetterColors, letter_style

# ---------------------------------------------------------------- info panel

class DetailLine:
    """A styled label with an optional right-aligned value (e.g. stars)."""

    def __init__(self, text, fg=None, bold=False, value="", value_fg="gray", underline=False,
                 center=False):
        self.text, self.fg, self.bold, self.value = text, fg, bold, value
        self.value_fg = value_fg
        self.underline = underline
        self.center = center          # always drawn centered

    def wrap(self, width):
        if self.value and len(self.text) + 1 + len(self.value) <= width:
            return [self]
        rows = [DetailLine(line, self.fg, self.bold, underline=self.underline,
                           center=self.center)
                for line in wrap(self.text, width)]
        if self.value:
            rows.extend(DetailLine("", value=line, value_fg=self.value_fg)
                        for line in wrap(self.value, width))
        return rows

    def draw(self, panel, row, align="left", col=0, width=None):
        width = panel.iw - col if width is None else width
        text = self.text[:width]
        if self.center:
            align = "center"
        if align == "center":
            offset = (width - len(text) + 1) // 2
        elif align == "right":
            offset = width - len(text)
        else:
            offset = 0
        panel.write(row, text, fg=self.fg, bold=self.bold, col=col + offset,
                    underline=self.underline)
        if self.value:
            value = self.value[:width]
            panel.write(row, value, fg=self.value_fg, col=col + width - len(value))


class InfoPanel(Panel):
    """Summary on top, a divider, then details. Menus with this as their
    desc_panel show the selected option's desc (summary) and details.

        info = tui.InfoPanel(scr, x, y, w, h, title="Info")
        info.show("Short summary.", "Longer details...\nMore lines.")
    """

    HOLD, STEP = 3.0, 0.9     # seconds text too long to fit waits, and per row

    def __init__(self, screen, x, y, w, h, title="Info", divider_fg=EDGE,
                 summary_fg="white", details_fg="gray", footer=None,
                 padding=1, center_headings=False, **panel_kw):
        self.divider_fg = divider_fg
        self.summary_fg, self.details_fg = summary_fg, details_fg
        self.summary, self.details = "", ""
        self.footer = footer  # optional callable returning (heading, body)
        self.padding, self.center_headings = padding, center_headings
        self.align = "left"             # or "center"
        self.headroom = 0               # rows left free above the text
        self._text, self._since, self._over = None, 0.0, 0
        self._offset = 0
        panel_kw.setdefault("border", "round")
        panel_kw.setdefault("border_color", "gray")
        super().__init__(screen, x, y, w, h, title=title,
                         on_draw=lambda p: p._draw_info(), **panel_kw)
        self.add_ticker(self._scroll_tick)

    def _scroll_at(self, now):
        """Rows a text too long for the panel has rolled up by: it waits,
        rolls to the end, waits there and starts over."""
        if self._over <= 0:
            return 0
        cycle = 2 * self.HOLD + self._over * self.STEP
        t = (now - self._since) % cycle - self.HOLD
        return max(0, min(self._over, int(t / self.STEP) + 1 if t >= 0 else 0))

    def _scroll_tick(self, now):
        if self._over <= 0 or self._scroll_at(now) == self._offset:
            return False
        self._draw_info()
        return True

    def show(self, summary="", details=""):
        self.summary, self.details = summary or "", details or ""
        self._draw_info()

    def refresh(self):
        """Redraw the current selection and any live footer."""
        self._draw_info()

    def _draw_info(self):
        self.clear_content()
        if self.iw <= 0 or self.ih <= 0:
            return

        pad = min(self.padding, max(0, (self.iw - 18) // 2))
        width = self.iw - 2 * pad
        heading_align = "center" if self.center_headings else "left"

        # Reserve the bottom rows for the footer before drawing menu info.
        limit = self.ih
        if self.footer:
            # one (heading, body), or a list of them (main + side quest)
            sections = self.footer()
            if isinstance(sections, tuple):
                sections = [sections]
            rows = []
            for n, (heading, body) in enumerate(sections):
                if n:
                    rows.append((DetailLine(""), "left"))
                rows += [(DetailLine(line, "yellow", True), heading_align)
                         for line in wrap(heading, width)]
                if body:
                    # The quest title is the first line; its objective stays
                    # left-aligned for readable multi-line instructions.
                    parts = body.split("\n", 1)
                    rows += [(DetailLine(line, None, self.center_headings and len(parts) > 1),
                              heading_align)
                             for line in wrap(parts[0], width)]
                    if len(parts) > 1:
                        rows += [(DetailLine(line), "left") for line in wrap(parts[1], width)]
            if len(rows) > self.ih:
                rows = rows[:self.ih]
                line, align = rows[-1]
                rows[-1] = (DetailLine(line.text[:width - 1] + "…", line.fg, line.bold), align)
            top = self.ih - len(rows)
            for i, (line, align) in enumerate(rows):
                line.draw(self, top + i, align, pad, width)
            if top:
                self.write(top - 1, "─" * width, fg=self.divider_fg, col=pad)
            limit = max(0, top - 1)
        head = min(self.headroom, limit)
        limit -= head

        lines = []
        if self.summary:
            lines.extend((DetailLine(line, self.summary_fg, self.center_headings),
                          heading_align if self.center_headings else self.align)
                         for line in wrap(self.summary, width))
        if self.details:
            if self.summary:
                lines.append((DetailLine("─" * width, self.divider_fg), "left"))
            if isinstance(self.details, str):
                # an empty line of its own keeps the text off the rule
                lines.extend((DetailLine(line, self.details_fg), self.align)
                             for line in wrap(self.details, width))
            else:
                lines.extend((row, heading_align if row.bold else "left")
                             for line in self.details for row in line.wrap(width))
        text = [(line.text, line.value) for line, _ in lines]
        now = time.monotonic()
        if text != self._text:
            self._text, self._since = text, now
        # too long: roll it, with arrows on the right border like a menu
        self._over = len(lines) - limit if len(lines) > limit > 2 else 0
        self._offset = self._scroll_at(now)
        if self.border and limit > 2:
            vt = BORDERS[self.border][5]
            for y, sign, more in ((head + 1, "▲", self._offset > 0),
                                  (head + limit, "▼", self._offset < self._over)):
                self.put(self.w - 1, y, sign if more else vt,
                         "yellow" if more else self.edge_color, self.bg)
        for row, (line, align) in enumerate(lines[self._offset:self._offset + limit]):
            line.draw(self, head + row, align, pad, width)


# ---------------------------------------------------------------- number ticker

class NumberTicker(Panel):
    """Pick a number with up/down. Wraps around both ways.

        ▲
      x  3
        ▼

    up/w adds one, down/s takes one, enter picks, esc backs out.
        n = tui.NumberTicker(scr, x, y, w, h, 1, 10, label="How many?").run()
    run() returns the number, or None on esc."""

    def __init__(self, screen, x, y, w, h, lo, hi, value=None, label="",
                 fg="yellow", style="vertical", **panel_kw):
        self.style = style
        self.lo, self.hi = lo, max(lo, hi)
        self.value = self.hi if value is None else min(self.hi,
                                                       max(lo, value))
        self.label = label
        self.num_fg = fg
        panel_kw.setdefault("border", None)
        super().__init__(screen, x, y, w, h,
                         on_draw=lambda p: p.draw_ticker(), **panel_kw)

    def draw_ticker(self):
        self.clear_content()
        top = max(0, (self.ih - 4) // 2)
        if self.style == "amount":
            self.write(top, self.label, align="center")
            # Each arrow is a 3x5 native pixel image, packed into three cells.
            import pixelart
            patterns = ("001", "011", "111", "011", "001")
            number = f"x {self.value}"
            middle = (self.iw - len(number)) // 2
            for pattern, col in ((patterns, middle - 5),
                                 (tuple(row[::-1] for row in patterns),
                                  middle + len(number) + 2)):
                pixels = [[(220, 220, 220, 255) if p == "1" else (0, 0, 0, 0)
                           for p in row] for row in pattern]
                cells = pixelart.to_cells(pixelart.PixelImage(3, 5, pixels), "color")
                self.image(cells, row=top + 1, col=col)
            self.write(top + 2, number, fg=self.num_fg, bold=True, align="center")
            return
        self.write(top, self.label, align="center")
        self.write(top + 1, "▲", fg="gray", align="center")
        self.write(top + 2, f"x {self.value}", fg=self.num_fg, bold=True,
                   align="center")
        self.write(top + 3, "▼", fg="gray", align="center")

    def step(self, d):
        span = self.hi - self.lo + 1
        self.value = self.lo + (self.value - self.lo + d) % span

    def run(self):
        while True:
            with self.screen.lock:
                self.draw_ticker()
                self.screen.render()
            key = read_key()
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                continue
            if k in ("up", "w") or (self.style == "amount" and k in ("right", "d")):
                self.step(1)
                _sfx("move")
            elif k in ("down", "s") or (self.style == "amount" and k in ("left", "a")):
                self.step(-1)
                _sfx("move")
            elif k in ("enter", " "):
                _sfx("select")
                self.close()
                return self.value
            elif k in ("esc", "q"):
                _sfx("back")
                self.close()
                return None


# ---------------------------------------------------------------- menu

class Option:
    """A menu entry. fn is any callable with no arguments (def or lambda).
    Return a negative number from fn to close the menu.
    desc is the short summary; details is the longer text an InfoPanel
    shows under a divider."""

    selectable = True
    fade = False        # True: highlight fades in/out (menus made with fade=True)

    def __init__(self, label, fn=None, desc="", enabled=True, details="", fg=None):
        self.label = label
        self.fn = fn
        self.desc = desc
        self.details = details
        self.enabled = enabled
        self.fg = fg


    def segments(self, width, name_w, amount_w=0):
        """(column, text, color) pieces for this row. Override for
        custom row layouts. name_w/amount_w are column hints from the menu
        (longest item name / longest amount in the list)."""
        return [(0, self.label, letter_style(self.label) or self.fg)]


# rarity -> color. Pass one of these names as an item's rarity, or pass
# any color directly ("#ff9f43", "red", 208...).
RARITY_COLORS = {
    "trash": "#8f8f7f", "common": None, "uncommon": "bright_green",
    "rare": "cyan", "epic": "magenta", "legendary": "yellow",
}


def rarity_color(rarity):
    if rarity is None:
        return None
    key = str(rarity).lower()
    if key in RARITY_COLORS:
        return RARITY_COLORS[key]
    _color_code(rarity)          # raises if it's not a valid color either
    return rarity


class ItemOption(Option):
    """An inventory row: name, class and amount, lined up in columns.

        tui.ItemOption("Toasted Radish", "Food", 3, fn,
                       rarity="Trash", desc="...")
        ->   Toasted Radish    Food          x 3

    kind:    what the item is for (Food, Material, Weapon...). Any string.
    amount:  a number, or None to leave it blank (gear that doesn't stack).
    rarity:  shown only as color: the name is drawn in it, and the
             selected row gets a ● in that color at its right end.
             A name from RARITY_COLORS or any color.
    Works in Menu and TabbedMenu."""

    def __init__(self, name, kind="", amount=None, fn=None, desc="",
                 enabled=True, rarity=None, kind_fg=None, details=""):
        super().__init__(name, fn, desc, enabled, details)
        self.name = name
        self.kind = str(kind)
        self.amount = amount
        self.rarity = rarity
        self.rarity_fg = rarity_color(rarity)
        self.kind_fg = kind_fg

    def segments(self, width, name_w, amount_w=0):
        amount = "" if self.amount is None else \
            f"x {str(self.amount).rjust(amount_w)}"
        amount_x = width - len(amount)
        kind_x = min(name_w + 2, max(0, amount_x - len(self.kind) - 1))
        if not self.kind:              # no class column: the name can use it
            kind_x = max(0, amount_x - 1)
        name = self.name[:max(0, kind_x - 1)] if kind_x < len(self.name) + 1 \
            else self.name
        out = [(0, name, letter_style(self.name) or self.rarity_fg)]
        if self.kind:
            out.append((kind_x, self.kind[:max(0, amount_x - kind_x - 1)],
                        self.kind_fg))
        if amount:
            out.append((amount_x, amount, None))
        return out


class Separator(Option):
    """A non-selectable row: blank, a line, or a small header."""

    selectable = False

    def __init__(self, label=""):
        super().__init__(label)


PULSE_SECONDS = 0.9                       # one fade cycle of an attention choice
PULSE_FRAME = 0.05                        # redraw spacing while it pulses
FADE_TEXT = "#e0e0e0"                     # a choice's normal white
FADE_DARK = "#2a2a2a"                     # how dark unselected text gets
FADE_BAR = "#d7af00"                      # the yellow highlight


def _mix(a, b, p):
    """Color between hex colors a and b (p 0..1)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * p) for x, y in zip(ca, cb))


class Menu(Panel):
    """Vertical list of Options. up/down (w/s) to move, enter/space to pick,
    esc/q to back out. Moving past either end wraps around (wrap=False to
    stop at the ends)."""

    prev_keys = ("up", "w")
    next_keys = ("down", "s")

    show_cursor = True      # False: no highlighted row (menu not in use)

    def __init__(self, screen, x, y, w, h, options, title=None,
                 hl_fg="black", hl_bg="yellow", marker="›",
                 desc_panel=None, close_on_select=False, escape_returns=-1,
                 close_on_exit=True, wrap=True, fade=False, **panel_kw):
        self.options = list(options)
        self.hotkeys = {}
        self.fade = fade            # options with fade=True pulse (see Option)
        self._pulse_at = 0.0
        self.hl_fg, self.hl_bg = hl_fg, hl_bg
        self.marker = marker
        self.desc_panel = desc_panel
        self.close_on_select = close_on_select
        self.escape_returns = escape_returns
        self.close_on_exit = close_on_exit
        self.wrap = wrap
        self.index = self._first_selectable()
        self.top = 0
        self.list_row = getattr(self, "list_row", 0)   # rows reserved on top
        super().__init__(screen, x, y, w, h, title=title, **panel_kw)
        if fade:
            self.add_ticker(self._pulse_tick)
        self.draw()

    def _pulse(self):
        """0..1..0 wave of the attention pulse."""
        return 0.5 - 0.5 * math.cos(2 * math.pi * time.monotonic() / PULSE_SECONDS)

    def _pulse_tick(self, now):
        if not any(o.fade for o in self.options) or now - self._pulse_at < PULSE_FRAME:
            return False
        self._pulse_at = now
        self.draw_list()
        return True

    def resize(self, x, y, w, h):
        super().resize(x, y, w, h)
        self.draw()

    def _first_selectable(self):
        for i, o in enumerate(self.options):
            if o.selectable:
                return i
        return 0

    @property
    def selected(self):
        if not self.options:
            return None
        return self.options[self.index]

    # dynamic options
    def add_option(self, option, index=None):
        if index is None:
            self.options.append(option)
        else:
            self.options.insert(index, option)
        if not self.selected or not self.selected.selectable:
            self.index = self._first_selectable()
        self.draw()

    def remove_option(self, index):
        if 0 <= index < len(self.options):
            del self.options[index]
        self.index = min(self.index, max(0, len(self.options) - 1))
        if self.options and not self.options[self.index].selectable:
            self.move(1)
        self.draw()

    def move(self, step):
        """Go to the next selectable option in that direction."""
        n = len(self.options)
        i = self.index
        for _ in range(n):
            i += step
            if not 0 <= i < n:
                if not self.wrap:
                    return
                i %= n
            if self.options[i].selectable:
                self.index = i
                return

    # drawing
    def draw_list(self):
        """The vertical option list (below any reserved rows)."""
        for r in range(self.list_row, self.ih):
            self.write(r, " " * self.iw)
        rows = max(1, self.ih - self.list_row)
        if self.index < self.top:
            self.top = self.index
        elif self.index >= self.top + rows:
            self.top = self.index - rows + 1
        self.top = max(0, min(self.top, max(0, len(self.options) - rows)))

        p = self._pulse() if self.fade else 0.0

        # longest item name, so item classes line up in one column
        items = [o for o in self.options if isinstance(o, ItemOption)]
        # lists with items keep the last 2 columns for the rarity dot
        dot_w = 2 if items else 0
        name_w = max((len(o.name) for o in items), default=0)
        amount_w = max((len(str(o.amount)) for o in items
                        if o.amount is not None), default=0)
        for r in range(rows):
            i = self.top + r
            if i >= len(self.options):
                break
            opt = self.options[i]
            row = self.list_row + r
            if not opt.selectable:
                if opt.label:
                    self.write(row, opt.label, fg="gray", bold=True)
                continue
            segs = opt.segments(self.iw - 3 - dot_w, name_w, amount_w)
            if i == self.index and self.show_cursor:
                material = opt.enabled and any(isinstance(color, LetterColors)
                                               for _, _, color in segs)
                fg = "yellow" if material else self.hl_fg if opt.enabled else "gray"
                bg = "#343434" if material else self.hl_bg
                if self.fade and opt.fade and opt.enabled and not material:
                    # the yellow bar stays put; only the text cycles
                    # (black <-> the bar's yellow), even while selected
                    fg = _mix("#000000", FADE_BAR, p * 0.8)
                # Material names remain readable and colored when selected.
                if not opt.enabled:            # here, but nothing to pick
                    fg, bg = "#a4a4ae", "#34343c"
                self.write(row, f"{self.marker} ".ljust(self.iw - dot_w),
                           fg=fg, bg=bg)
                for col, text, color in segs:
                    ink = color if material and isinstance(color, LetterColors) else fg
                    self.write(row, text, fg=ink, bg=bg, col=2 + col)
                if isinstance(opt, ItemOption):
                    # rarity dot outside the highlight, in full color
                    self.write(row, "●", fg=opt.rarity_fg, col=self.iw - 1)
            elif (self.fade and opt.fade and opt.enabled
                  and not any(isinstance(color, LetterColors) for _, _, color in segs)):
                # not selected: the text cycles white <-> dark
                fg = _mix(FADE_TEXT, FADE_DARK, p)
                for col, text, color in segs:
                    self.write(row, text, fg=fg, col=2 + col)
            else:
                for col, text, color in segs:
                    if not opt.enabled:
                        color = DISABLED
                    self.write(row, text, fg=color, col=2 + col)

        # scroll arrows on the right border, bright when there is more
        if self.border and self.h > 3:
            vt = BORDERS[self.border][5]
            for y, sign, more in ((1 + self.list_row, "▲", self.top > 0),
                                  (self.h - 2, "▼", self.top + rows < len(self.options))):
                self.put(self.w - 1, y, sign if more else vt,
                         "yellow" if more else self.edge_color, self.bg)

    def draw_desc(self):
        if self.desc_panel is None:
            return
        opt = self.selected
        if isinstance(self.desc_panel, InfoPanel):
            self.desc_panel.show(opt.desc if opt else "",
                                 opt.details if opt else "")
        else:
            self.desc_panel.clear_content()
            if opt is not None:
                self.desc_panel.text(opt.desc)

    def draw(self):
        self.draw_list()
        self.draw_desc()

    # input
    def handle_key(self, k):
        """Seek to a row without invoking it; subclasses may add keys."""
        if k in self.hotkeys:
            self.index = self.hotkeys[k]
            _sfx("move")
            return True
        return False

    def _close(self):
        if self.close_on_exit:
            self.close()
            self.screen.render()

    def run(self):
        """Loop until an option returns a negative number (or esc/q).
        Returns that value."""
        while True:
            with self.screen.lock:
                self.draw()
                self.screen.render()
            key = read_key()
            k = key.lower() if len(key) == 1 else key

            if k == "resize":
                continue
            used = self.handle_key(k)
            if not isinstance(used, bool) and isinstance(used, int) and used < 0:
                self._close()           # a key handler asked to close
                return used
            if used:
                continue
            if k in self.prev_keys or k in self.next_keys:
                before = self.index
                self.move(-1 if k in self.prev_keys else 1)
                if self.index != before:
                    _sfx("move")
            elif k in ("enter", " "):
                opt = self.selected
                if opt is None or not opt.selectable:
                    continue
                if not opt.enabled:
                    _sfx("error")
                    continue
                _sfx("select")
                result = opt.fn() if opt.fn else None
                closing = isinstance(result, (int, float)) and result < 0
                if closing or self.close_on_select:
                    self._close()
                    return result if result is not None else self.index
            elif k in ("esc", "q") and self.escape_returns is not None:
                _sfx("back")
                self._close()
                return self.escape_returns


class HMenu(Menu):
    """Options side by side in a row. left/right (a/d) to move, wraps
    around. Same Options, same rules as Menu.

        tui.HMenu(scr, x, y, w, 3, [Option("Fight", ...), Option("Run", ...)])

    gap = spaces between options. Shows ‹ › when there are more than fit."""

    prev_keys = ("left", "a")
    next_keys = ("right", "d")

    def __init__(self, screen, x, y, w, h, options, gap=2, align="center",
                 **kw):
        self.gap = gap
        self.align = align
        super().__init__(screen, x, y, w, h, options, **kw)

    def draw_list(self):
        for r in range(self.ih):
            self.write(r, " " * self.iw)
        row = (self.ih - 1) // 2
        items = [f" {o.label} " if o.selectable else f"{o.label}"
                 for o in self.options]
        widths = [len(s) for s in items]

        # pick the window of options that fits, keeping the selected one in
        avail = self.iw - 2                      # room for the ‹ › markers
        if self.index < self.top:
            self.top = self.index
        while True:
            used = sum(widths[self.top:self.index + 1]) + \
                self.gap * (self.index - self.top)
            if used <= avail or self.top >= self.index:
                break
            self.top += 1
        end = self.top
        used = 0
        while end < len(items):
            extra = widths[end] + (self.gap if end > self.top else 0)
            if used + extra > avail:
                break
            used += extra
            end += 1

        x = 1
        if self.align == "center":
            x = max(1, (self.iw - used) // 2)
        for i in range(self.top, end):
            opt = self.options[i]
            if not opt.selectable:
                self.write(row, items[i], fg="gray", col=x)
            elif i == self.index:
                self.write(row, items[i], col=x, bg=self.hl_bg,
                           fg=self.hl_fg if opt.enabled else DISABLED)
            else:                             # a button waiting to be picked
                self.write(row, items[i], col=x, bg="#2c2c34",
                           fg="white" if opt.enabled else DISABLED)
            x += widths[i] + self.gap
        if self.top > 0:
            self.write(row, "‹", fg="gray", col=0)
        if end < len(items):
            self.write(row, "›", fg="gray", col=self.iw - 1)


class Tab:
    """One tab of a TabbedMenu: a name and its options."""

    def __init__(self, name, options):
        self.name = name
        self.options = list(options)
        self.index = 0
        self.top = 0


class TabbedMenu(Menu):
    """Tabs across the top. left/right (a/d) switch tabs, up/down (w/s)
    move inside the current tab. Both wrap around.

        tui.TabbedMenu(scr, x, y, w, h, [
            tui.Tab("Items", [Option(...), ...]),
            tui.Tab("Gear",  [Option(...), ...]),
        ], title="Bag")

    on_tab: optional fn(tab) called when the tab changes."""

    def __init__(self, screen, x, y, w, h, tabs, on_tab=None, **kw):
        self.tabs = list(tabs)
        self.tab = 0
        self.on_tab = on_tab
        self.list_row = 2                       # tab bar + divider
        for tab in self.tabs:
            tab.index = next((i for i, o in enumerate(tab.options)
                              if o.selectable), 0)
        super().__init__(screen, x, y, w, h, self.tabs[0].options, **kw)
        self.index = self.tabs[0].index

    @property
    def current(self):
        return self.tabs[self.tab]

    def switch(self, step):
        cur = self.current
        cur.index, cur.top = self.index, self.top
        self.tab = (self.tab + step) % len(self.tabs)
        cur = self.current
        self.options, self.index, self.top = cur.options, cur.index, cur.top
        if self.on_tab:
            self.on_tab(cur)

    def handle_key(self, k):
        if len(self.tabs) > 1 and k in ("left", "a", "right", "d"):
            self.switch(-1 if k in ("left", "a") else 1)
            _sfx("tab")
            return True
        return False

    def tabs_shown(self):
        """The run of tabs (first, last + 1) that fits, around the open one."""
        size = [len(tab.name) + 3 for tab in self.tabs]
        if sum(size) - 1 <= self.iw:
            return 0, len(self.tabs)
        first = last = self.tab
        room = self.iw - 4 - size[self.tab]        # "< " and " >" at the ends
        while True:
            if last + 1 < len(size) and size[last + 1] <= room:
                last += 1
                room -= size[last]
            elif first > 0 and size[first - 1] <= room:
                first -= 1
                room -= size[first]
            else:
                return first, last + 1

    def draw_tabs(self):
        self.write(0, " " * self.iw)
        first, last = self.tabs_shown()
        x = 2 if first else 0
        for i in range(first, last):
            label = f" {self.tabs[i].name} "
            if i == self.tab:
                style = letter_style(self.tabs[i].name)
                self.write(0, label, fg=self.hl_fg,
                           bg="#343434" if style else self.hl_bg, col=x)
            else:
                # one color for every waiting tab, whatever its name
                self.put(self.ix + x, self.ix, label[:max(0, self.iw - x)],
                         "gray", self.bg)
            x += len(label) + 1
        if first:
            self.write(0, "<", fg="yellow")
        if last < len(self.tabs):
            self.write(0, ">", fg="yellow", col=self.iw - 1)
        hz = "─"
        self.write(1, hz * self.iw, fg=EDGE)
        if self.border:   # join the divider to the side borders
            tees = {"single": "├┤", "round": "├┤", "heavy": "┠┨",
                    "double": "╟╢", "ascii": "++"}[self.border]
            self.put(0, 2, tees[0], self.edge_color, self.bg)
            self.put(self.w - 1, 2, tees[1], self.edge_color, self.bg)

    def draw(self):
        self.draw_tabs()
        self.draw_list()
        self.draw_desc()
