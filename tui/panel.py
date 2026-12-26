"""tui.panel - Panel (bordered layer with content helpers), bars and wait bars."""

import math
import re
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

from .core import EDGE, Layer, PulseColor, _sfx, soft, wrap

# Optional application-defined word highlighting. Keep this toolkit generic.
_word_colors = {}
_word_pattern = None


class LetterColors:
    """Application-supplied color pattern for an entire word or item name."""
    def __init__(self, *colors, sheen=False):
        self.colors = colors
        self.sheen = sheen

    def at(self, index):
        if self.sheen:
            return PulseColor(index)
        return self.colors[index % len(self.colors)]


def letter_style(word):
    color = _word_colors.get(word)
    return color if isinstance(color, LetterColors) else None


def set_word_colors(colors):
    global _word_pattern
    _word_colors.clear()
    _word_colors.update(colors)
    _word_pattern = (re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(colors, key=len, reverse=True))) + r")(?!\w)")
                     if colors else None)
    from . import core
    core._wrap_words = _word_pattern


# ---------------------------------------------------------------- panel

BORDERS = {
    "single": "┌┐└┘─│",
    "round":  "╭╮╰╯─│",
    "double": "╔╗╚╝═║",
    "heavy":  "┏┓┗┛━┃",
    "ascii":  "++++-|",
}


class Panel(Layer):
    """A bordered box. Content coordinates start inside the border."""

    def __init__(self, screen, x, y, w, h, title=None, border="single",
                 border_color=None, title_color=None, fg=None, bg=None,
                 z=None, add=True, layout=None, on_draw=None):
        """layout: optional (cols, rows) -> (x, y, w, h), re-run on resize.
        on_draw: optional fn(panel) that writes the content. It runs after
        every resize so the content comes back."""
        super().__init__(x, y, w, h)
        self.screen = screen
        self.on_draw = on_draw
        self.anim = None
        self.bars = []
        self.children = []      # overlay layers that belong to this panel
        self._tickers = []      # fn(now) -> bool, run while waiting for keys
        self.title = title
        self.border = border
        self.border_color = border_color
        self.title_color = title_color
        self.fg, self.bg = fg, bg
        if layout:
            self.layout = layout
            cols, rows = screen.size()
            self.x, self.y, self.w, self.h = layout(cols, rows)
            self.clear()
        self.redraw_frame()
        if on_draw:
            on_draw(self)
        if add:
            screen.add(self, z)

    def resize(self, x, y, w, h):
        super().resize(x, y, w, h)
        self.redraw_frame()
        if self.on_draw:
            self.on_draw(self)
        if self.anim:
            self._show_frame(self.anim["index"])
        for bar in self.bars:
            bar.draw()

    # content area
    @property
    def ix(self):
        return 1 if self.border else 0

    @property
    def iw(self):
        return self.w - 2 if self.border else self.w

    @property
    def ih(self):
        return self.h - 2 if self.border else self.h

    @property
    def edge_color(self):
        """The border's color on screen. Gray borders are thin and dark, and
        a double one (the frame around a whole screen) is toned down: the
        content should be what stands out."""
        if self.border == "double" or self.border_color in ("gray", "grey"):
            return soft(self.border_color)
        return self.border_color

    def redraw_frame(self):
        self.fill(" ", self.fg, self.bg)
        if self.border:
            tl, tr, bl, br, hz, vt = BORDERS[self.border]
            c, bg = self.edge_color, self.bg
            self.put(0, 0, tl + hz * (self.w - 2) + tr, c, bg)
            self.put(0, self.h - 1, bl + hz * (self.w - 2) + br, c, bg)
            for r in range(1, self.h - 1):
                self.put(0, r, vt, c, bg)
                self.put(self.w - 1, r, vt, c, bg)
        if self.title:
            t = f" {self.title} "[: max(0, self.w - 2)]
            tx = max(1, (self.w - len(t)) // 2)
            self.put(tx, 0, t, self.title_color or self.border_color,
                     self.bg, bold=True)
            self._highlight_words(tx, 0, t, self.bg, True, False, material_only=True)

    def set_title(self, title):
        self.title = title
        self.redraw_frame()

    def clear_content(self):
        for r in range(self.ih):
            self.put(self.ix, r + self.ix, " " * self.iw, self.fg, self.bg)

    def write(self, row, text, fg=None, bg=None, bold=False, align="left",
              col=0, underline=False):
        """Write one line inside the border. Clipped to the content area."""
        if not 0 <= row < self.ih:
            return
        text = str(text)[: max(0, self.iw - col)]
        if align == "center":
            col = max(0, (self.iw - len(text)) // 2)
        elif align == "right":
            col = max(0, self.iw - len(text))
        foreground = self.fg if fg is None else fg
        background = self.bg if bg is None else bg
        x, y = self.ix + col, self.ix + row
        self._styled_put(x, y, text, foreground, background, bold, underline)
        # Preserve normal selection contrast; material selections use a dark
        # background and preserve their distinctive per-letter colors.
        if background in (None, "black", "#343434") and not isinstance(foreground, LetterColors):
            self._highlight_words(x, y, text, background, bold, underline,
                                  material_only=background == "#343434")

    def _styled_put(self, x, y, text, fg, bg, bold, underline):
        if isinstance(fg, LetterColors):
            for i, ch in enumerate(text):
                self.put(x+i, y, ch, fg.at(i), bg, bold, underline)
        else:
            self.put(x, y, text, fg, bg, bold, underline)

    def _highlight_words(self, x, y, text, bg, bold, underline, material_only=False):
        if _word_pattern:
            for match in _word_pattern.finditer(text):
                color = _word_colors[match.group()]
                if material_only and not isinstance(color, LetterColors):
                    continue
                self._styled_put(x + match.start(), y, match.group(),
                                 color, bg, bold, underline)

    def text(self, text, start_row=0, fg=None, bg=None, bold=False,
             align="left", underline=False):
        """Word-wrapped text. Returns how many rows it used."""
        lines = wrap(text, self.iw)
        for i, line in enumerate(lines):
            self.write(start_row + i, line, fg, bg, bold, align, underline=underline)
        return len(lines)

    def _image_pos(self, cells, row, col, align):
        width = max((len(r) for r in cells), default=0)
        height = len(cells)
        if align == "center":
            col += (self.iw - width) // 2
            row += (self.ih - height) // 2
        elif align == "bottom":              # centered, sitting on the bottom
            col += (self.iw - width) // 2
            row += self.ih - height
        elif align == "top":                 # centered, hanging from the top
            col += (self.iw - width) // 2
        return row, col, width, height

    def image(self, cells, row=0, col=0, align="left"):
        """Draw a cell grid (e.g. pixelart.to_cells(img)) inside the border.
        align 'center' centers it in the content area (row/col then offset).
        Anything past the border is cut off."""
        row, col, _, _ = self._image_pos(cells, row, col, align)
        i = self.ix
        self.blit(i + col, i + row, cells,
                  clip=(i, i, i + self.iw, i + self.ih))

    # ---- animation plumbing
    def add_ticker(self, fn):
        """fn(now) runs about every 20 ms while the UI waits for a key.
        Return True from it when it changed something on screen."""
        if fn not in self._tickers:
            self._tickers.append(fn)

    def remove_ticker(self, fn):
        if fn in self._tickers:
            self._tickers.remove(fn)

    def animate(self, now):
        changed = False
        for fn in list(self._tickers):
            if fn(now):
                changed = True
        return changed

    def move_to(self, x, y):
        dx, dy = x - self.x, y - self.y
        super().move_to(x, y)
        for child in self.children:
            child.move_to(child.x + dx, child.y + dy)

    def shake(self, duration=0.35, max_x=2, max_y=1):
        """Jolt the whole panel (e.g. when hit). Strongest and fastest the
        moment it starts, then it fades out to nothing by the end.
        It never moves more than max_x cells left/right or max_y up/down
        from where it rests. Calling it again mid-shake restarts it."""
        old = getattr(self, "_shake", None)
        if old:
            base = old["base"]
            self.remove_ticker(old["tick"])
        else:
            base = (self.x, self.y)
        start = time.monotonic()
        state = {"next": start}

        def tick(now):
            k = 1 - (now - start) / duration          # 1 -> 0 over time
            if k <= 0:
                self.move_to(*base)
                self.remove_ticker(tick)
                self._shake = None
                return True
            if now < state["next"]:
                return False
            # every ~20 ms at first, ~100 ms near the end
            state["next"] = now + 0.02 + 0.08 * (1 - k)
            reach_x = max(1, round(max_x * k))        # shrinks as it fades
            dx = random.randint(-reach_x, reach_x) if random.random() < k else 0
            dy = random.randint(-max_y, max_y) if random.random() < 0.3 * k else 0
            self.move_to(base[0] + dx, base[1] + dy)
            return True

        self._shake = {"base": base, "tick": tick}
        self.add_ticker(tick)
        _sfx("shake")

    # ---- bars
    def bar(self, row, value, maximum, **kw):
        """Add a colored bar on a content row. See Bar for options.
        Keep the returned Bar and call bar.set(new_value) to change it."""
        b = Bar(self, row, value, maximum, **kw)
        self.bars.append(b)
        b.draw()
        return b

    def wait_bar(self, row, word, **kw):
        """A 3-row wait bar starting at a content row. See WaitBar."""
        w = WaitBar(self, row, word, **kw)
        self.bars.append(w)
        w.draw()
        return w

    # ---- image animation
    def play(self, frames, frame_ms=100, row=0, col=0, align="left",
             loop=True):
        """Animate a list of cell grids inside the panel. It keeps playing
        while the UI waits for keys. frame_ms defaults to Aseprite's 100."""
        self.anim = {"frames": frames, "ms": frame_ms, "row": row,
                     "col": col, "align": align, "loop": loop,
                     "start": time.monotonic(), "index": 0}
        self._show_frame(0)
        self.add_ticker(self._anim_tick)

    def stop(self):
        """Stop animating (the current frame stays)."""
        self.anim = None
        self.remove_ticker(self._anim_tick)

    def _show_frame(self, index):
        a = self.anim
        a["index"] = index
        frames = a["frames"]
        # wipe the area every frame can cover, then draw the new one
        for cells in frames:
            row, col, w, h = self._image_pos(cells, a["row"], a["col"],
                                             a["align"])
            for r in range(h):
                if 0 <= row + r < self.ih:
                    self.put(self.ix + max(0, col), self.ix + row + r,
                             " " * max(0, min(w + min(0, col),
                                              self.iw - max(0, col))),
                             self.fg, self.bg)
        self.image(frames[index], a["row"], a["col"], a["align"])

    def _anim_tick(self, now):
        a = self.anim
        if not a or len(a["frames"]) < 2:
            return False
        i = int((now - a["start"]) * 1000 // a["ms"])
        n = len(a["frames"])
        i = i % n if a["loop"] else min(i, n - 1)
        if i == a["index"]:
            return False
        self._show_frame(i)
        return True

    def close(self):
        for child in self.children:
            self.screen.remove(child)
        self.screen.remove(self)

    def show(self):
        self.screen.render()


# ---------------------------------------------------------------- bars

class Bar:
    """A horizontal bar inside a panel, e.g. HP.

    panel.bar(row, value, maximum,
              fg="green",        fill color
              trail="white",     color of the part that was just lost/gained
              empty="#333333",   color of the unfilled part
              label="HP",        text before the bar (optional)
              label_fg=None,
              show_value=True,   "40/100" after the bar
              style="solid",     "solid", "blocks" (empty part as ░) or
                                 "slim" (half a row high)
              col=0, width=None) width None = fill the rest of the row

    bar.set(value): on a drop, the fill drops at once and the lost chunk
    stays in the trail color for a moment, then shrinks away. On a gain,
    the trail shows the new amount first and the fill catches up.
    animate=False jumps straight there.
    """

    def __init__(self, panel, row, value, maximum, fg="green",
                 trail="white", empty="#333333", label=None, label_fg=None,
                 show_value=True, style="solid", col=0, width=None,
                 delay=0.35, duration=0.35):
        self.panel = panel
        self.row, self.col, self.width = row, col, width
        self.maximum = max(1e-9, maximum)
        self.value = value
        self.fill = self.ghost = value     # main fill, and the trail edge
        self.fg, self.trail, self.empty = fg, trail, empty
        self.label, self.label_fg = label, label_fg
        self.show_value = show_value
        self.style = style
        self.delay, self.duration = delay, duration
        self._tween = None

    def set(self, value, maximum=None, animate=True):
        if maximum is not None:
            self.maximum = max(1e-9, maximum)
        value = max(0, min(value, self.maximum))
        self.value = value
        if not animate:
            self.fill = self.ghost = value
            self._tween = None
            self.panel.remove_ticker(self._tick)
            self.draw()
            return
        now = time.monotonic()
        if value < self.fill:
            # damage: fill drops now, trail stays where it was then follows
            self.ghost = max(self.ghost, self.fill)
            self.fill = value
            self._tween = ("ghost", self.ghost, value, now + self.delay)
        else:
            # heal: trail jumps ahead, fill catches up
            if value > self.fill:
                _sfx("bar_up")
            self.ghost = value
            self._tween = ("fill", self.fill, value, now + self.delay)
        self.panel.add_ticker(self._tick)
        self.draw()

    def _tick(self, now):
        which, a, b, t0 = self._tween
        if now < t0:
            return False
        k = min(1.0, (now - t0) / self.duration)
        v = a + (b - a) * (1 - (1 - k) ** 3)          # ease out
        if which == "ghost":
            self.ghost = v
        else:
            self.fill = v
        if k >= 1:
            self.fill = self.ghost = self.value
            self._tween = None
            self.panel.remove_ticker(self._tick)
        self.draw()
        return True

    def draw(self):
        p = self.panel
        x = self.col
        if self.label:
            text = f"{self.label} "
            p.write(self.row, text, fg=self.label_fg, col=x)
            x += len(text)
        suffix = ""
        if self.show_value:
            m = self.maximum
            m_txt = str(int(m)) if float(m).is_integer() else f"{m:g}"
            suffix = f" {round(self.value)}/{m_txt}".rjust(len(m_txt) * 2 + 2)
        w = self.width or (p.iw - x - len(suffix))
        if w <= 0:
            return
        cells = lambda v: round(max(0.0, min(1.0, v / self.maximum)) * w)
        low = cells(min(self.fill, self.ghost))
        high = cells(max(self.fill, self.ghost))
        full = "▀" if self.style == "slim" else "█"
        p.write(self.row, full * low, fg=self.fg, col=x)
        p.write(self.row, full * (high - low), fg=self.trail, col=x + low)
        if self.style == "slim":
            p.write(self.row, full * (w - high), fg=self.empty, col=x + high)
        elif self.style == "blocks":
            p.write(self.row, "░" * (w - high), fg=self.empty, col=x + high)
        else:
            p.write(self.row, " " * (w - high), bg=self.empty, col=x + high)
        if suffix:
            p.write(self.row, suffix, fg=self.label_fg, col=x + w)


# ---------------------------------------------------------------- wait bars

class WaitBar:
    """A loading bar made of symbols around a word:

        ───────────────────────────
          ● ● • ·  building
        ───────────────────────────

    Every slot starts empty and steps through `stages` one at a time
    (nothing, dot, small, big): the left side fills
    first, then the right side, then it's done.

    panel.wait_bar(row, "building",
                   slots=5,                       symbols on each side
                   stages=(" ", "·", "•", "●"),   empty -> full
                   fg="gray",        empty symbols
                   fill_fg="yellow", symbols that have started filling
                   word_fg=None, done_fg="green",
                   done_text=None,   e.g. "done!" to swap the word at the end
                   line_fg="gray", line="─", align="center")

    .set(0.0 .. 1.0)       show a progress amount
    .fill(seconds)         fill by itself; empty -> full takes `seconds`
    .fill(seconds, start=0.4)          resume from 40% (takes 60% of the time)
    .fill(seconds, started_at=stamp)   resume from a time.time() stamp saved
                                       earlier, e.g. a build started last
                                       session keeps counting while away
    .pause() / .resume()   stop and continue at the same speed
    .remaining             seconds left at the current speed
    .done                  True when full
    job=some_job           follow a background Job (see start_job)
    """

    def __init__(self, panel, row, word, slots=5,
                 stages=(" ", "·", "•", "●"), fg="gray", fill_fg="yellow",
                 word_fg=None, done_fg="green", done_text=None,
                 line_fg="gray", line="─", align="center", on_done=None,
                 job=None, framed=True, show_percent=False):
        self.panel = panel
        self.row = row
        self.word = str(word)
        self.slots = slots
        self.stages = stages
        self.fg, self.fill_fg = fg, fill_fg
        self.word_fg, self.done_fg, self.done_text = word_fg, done_fg, done_text
        self.line_fg, self.line = line_fg, line
        self.align = align
        self.framed, self.show_percent = framed, show_percent
        self.on_done = on_done
        self.progress = 0.0
        self.seconds = None          # full-bar duration of the current fill
        self.stop_at = 1.0
        self._timer = None
        self._done_fired = False
        self.job = None
        if job is not None:
            self.follow(job)

    def follow(self, job):
        """Show a background Job's progress. The job keeps running when
        this bar (or its panel) is gone; a new bar can follow it later."""
        self.pause()
        self.job = job
        self.progress = job.progress
        self._done_fired = job.done

        def tick(now):
            before = self._step()
            self.set(job.progress)
            return self._step() != before

        self._timer = tick
        self.panel.add_ticker(tick)

    @property
    def steps(self):
        return self.slots * 2 * (len(self.stages) - 1)

    @property
    def done(self):
        return self.progress >= 1.0

    def set(self, progress):
        old_step = self._step()
        self.progress = max(0.0, min(1.0, progress))
        if not self.done:
            self._done_fired = False
        if self._step() != old_step:
            self.draw()
        if self.done and not self._done_fired:
            self._done_fired = True
            _sfx("wait_done")
            if self.on_done:
                self.on_done()

    def fill(self, seconds, start=None, started_at=None, stop_at=1.0):
        """Fill by itself at a steady speed where empty -> full takes
        `seconds`. Resume with start=fraction, or started_at=a time.time()
        stamp from when the whole wait began (works across saves)."""
        self.seconds = max(1e-6, seconds)
        self.stop_at = max(0.0, min(1.0, stop_at))
        if started_at is not None:
            start = (time.time() - started_at) / self.seconds
        if start is not None:
            self.set(min(start, self.stop_at))
        self.resume()

    def resume(self):
        """Continue filling from the current progress at the same speed."""
        if self.seconds is None or self.progress >= self.stop_at:
            return
        self.pause()
        p0, t0 = self.progress, time.monotonic()

        def tick(now):
            before = self._step()
            self.set(min(self.stop_at, p0 + (now - t0) / self.seconds))
            if self.progress >= self.stop_at:
                self.pause()
                return True
            return self._step() != before

        self._timer = tick
        self.panel.add_ticker(tick)

    def pause(self):
        """Stop filling (progress stays where it is)."""
        if self._timer:
            self.panel.remove_ticker(self._timer)
            self._timer = None

    @property
    def remaining(self):
        """Seconds left at the current speed (None if never filled)."""
        if self.seconds is None:
            return None
        return (1 - self.progress) * self.seconds

    def _step(self):
        return int(self.progress * self.steps + 1e-9)

    def _symbols(self, slots=None):
        """(char, color) for every slot, left side then right side."""
        slots = self.slots if slots is None else slots
        per = len(self.stages) - 1
        step = int(self.progress * slots * 2 * per + 1e-9)
        out = []
        for i in range(slots * 2):
            level = max(0, min(per, step - i * per))
            color = self.fg if level == 0 else self.fill_fg
            out.append((self.stages[level], color))
        return out

    def draw(self):
        p = self.panel
        word = self.done_text if self.done and self.done_text else (
            f"{round(self.progress * 100)}%" if self.show_percent else self.word)
        # Reserve a stable label width so the bar does not jump at 10/100%
        # or leave remnants behind when the completion text changes.
        word_w = max(4 if self.show_percent else len(self.word),
                     len(self.done_text or ""))
        word_w = min(word_w, max(1, p.iw - (4 if self.framed else 2)))
        slots = min(self.slots, max(0, (p.iw - word_w - 4) // 4))
        syms = self._symbols(slots)
        left, right = syms[:slots], syms[slots:]
        middle_w = slots * 4 + word_w + 2
        line_w = min(p.iw, middle_w + 2)
        x = max(0, (p.iw - line_w) // 2) if self.align == "center" else 0
        for r in (self.row, self.row + 1, self.row + 2):
            p.write(r, " " * line_w, col=x)
        if self.framed and line_w >= 2:
            p.write(self.row, "╭" + self.line * (line_w - 2) + "╮",
                    fg=self.line_fg, col=x)
            p.write(self.row + 2, "╰" + self.line * (line_w - 2) + "╯",
                    fg=self.line_fg, col=x)
            p.write(self.row + 1, "│", fg=self.line_fg, col=x)
            p.write(self.row + 1, "│", fg=self.line_fg, col=x + line_w - 1)
        cx = x + 2
        for ch, color in left:
            p.write(self.row + 1, ch, fg=color, col=cx)
            cx += 2
        word_color = self.done_fg if self.done else self.word_fg
        p.write(self.row + 1, word[:word_w].center(word_w), fg=word_color,
                bold=self.done, col=cx)
        cx += word_w + 1
        for ch, color in right:
            p.write(self.row + 1, ch, fg=color, col=cx)
            cx += 2
