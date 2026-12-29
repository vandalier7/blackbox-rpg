"""tui.talk - conversations: speakers, lines and the chat panel."""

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
from .censor import clean
from .core import _sfx, read_key, wrap
from .panel import BORDERS, Panel

# ---------------------------------------------------------------- conversations

SCROLL_STEP = 3          # rows per up/down press in a finished conversation
SCROLL_DELAY = 0.03      # seconds between those rows (fast, but visible)
ELLIPSIS_SPEEDUP = 2     # the dots of "..." type this many times faster
AUTO_DELAY = 0.15        # a line ending in "--" is cut off: the next one
                         # starts this many seconds after it, no key needed

class Speaker:
    """Who's talking. side: "left", "right" or "center" (narration).
    In Clest & Pine: the Seeker sits right, the Keeper left. In NPC talks,
    the main characters sit right and NPCs left."""

    def __init__(self, name, side="left", color=None):
        self.name = name
        self.side = side
        self.color = color


NARRATOR = Speaker(None, "center", "gray")


class Conversation:
    """A list of (Speaker, text) lines. Remembers how much has been seen:
    unseen lines play out message by message, seen ones open fully
    written. add() continues a conversation later: next time it opens,
    the old part is already there and only the new lines play out.

    In text, "¥" is a pause (not shown). . , ! ? also pause a little."""

    def __init__(self, lines, seen=False):
        self.lines = []
        self.heard = 0              # how many lines have been seen
        self.add(lines)
        self.seen = seen

    def add(self, lines):
        """Append more lines (strings are narration)."""
        self.lines += [(NARRATOR, l) if isinstance(l, str) else l
                       for l in lines]

    @property
    def seen(self):
        return self.heard >= len(self.lines)

    @seen.setter
    def seen(self, value):
        self.heard = len(self.lines) if value else 0


def _typed(text):
    """Text -> (visible chars, seconds to wait after each char, fast flags).
    The dots of an ellipsis ("...") are flagged fast: they type, and wait,
    ELLIPSIS_SPEEDUP times quicker. A "¥" pause is never sped up."""
    chars, waits = [], []
    for ch in clean(text):
        if ch == "\u00a5":
            if waits:
                waits[-1] += 0.45
            continue
        chars.append(ch)
        waits.append(0.32 if ch in ".!?" else 0.12 if ch in ",;:" else 0.0)
    fast = [False] * len(chars)
    i = 0
    while i < len(chars):
        if chars[i] != ".":
            i += 1
            continue
        j = i
        while j < len(chars) and chars[j] == ".":
            j += 1
        if j - i >= 3:                       # "..." (not a lone full stop)
            for k in range(i, j):
                fast[k] = True
                waits[k] -= 0.32 - 0.32 / ELLIPSIS_SPEEDUP
        i = j
    return "".join(chars), waits, fast


def timeline(waits, fast, speed):
    """Seconds into a line at which each letter appears, and when it's over."""
    at, times = 0.0, []
    for wait, quick in zip(waits, fast):
        times.append(at)
        at += (1 / speed) / (ELLIPSIS_SPEEDUP if quick else 1) + wait
    return times, at


def _cut_off(text):
    """True if the line ends in "--": the next speaker cuts in at once."""
    return text.replace("\u00a5", "").rstrip().endswith("--")


MAX_LINE = 100      # longest message line, however wide the window is


class ConversationPanel(Panel):
    """A chat-style conversation. Left/right speakers get their own side,
    narration sits in the middle.

    First time (conversation not seen): messages type out one by one.
    enter/space finishes the current message right away and starts the
    next one. esc skips to the end.
    After that (or when revisiting): the whole conversation is shown,
    up/down (w/s) scrolls, enter/esc closes.

        tui.ConversationPanel(scr, convo, x, y, w, h, title="...").run()

    portraits: optional {speaker name: (cells, dim_cells)} - cell grids
    (e.g. from pixelart.to_cells). Each message gets its speaker's
    picture beside it, on that speaker's side. The message being said is
    bright, older ones dim (all bright once the talk is finished).
    """

    def __init__(self, screen, conversation, x, y, w, h, title=None,
                 speed=45, bubble=0.72, portraits=None, **panel_kw):
        self.convo = conversation
        self.portraits = portraits or {}
        self.speed = speed              # characters per second
        self.bubble = bubble            # max message width (fraction)
        self.finished = conversation.seen
        self.index = len(conversation.lines) - 1 if self.finished else 0
        self.shown = 0                  # chars visible in the current message
        self.scroll = 0                 # first visible row when finished
        self._next_at = 0.0
        self._talk = 0
        panel_kw.setdefault("border", "round")
        super().__init__(screen, x, y, w, h, title=title,
                         on_draw=lambda p: p.draw_convo(), **panel_kw)
        self._voice = None              # the line being said out loud
        if not self.finished:
            core.cast({s.name for s, _ in conversation.lines if s.name})
            self._start(conversation.heard)   # earlier lines already shown
        self.add_ticker(self._type_tick)

    # ---- typing
    def _start(self, i):
        self.index = i
        self.shown = 0
        text = self.convo.lines[i][1]
        self._chars, self._waits, self._fast = _typed(text)
        self._auto = _cut_off(text) and i + 1 < len(self.convo.lines)
        self._next_at = time.monotonic()
        self._voice = core.say(self.convo.lines[i][0].name, self._chars,
                               *timeline(self._waits, self._fast, self.speed))

    @property
    def typing(self):
        return not self.finished and self.shown < len(self._chars)

    def _type_tick(self, now):
        if self.finished:
            return False
        if not self.typing:
            # a line that ends in "--" is cut off: go on without a key
            if self._auto and now >= self._next_at + AUTO_DELAY:
                self._start(self.index + 1)
                _sfx("move")
                self.draw_convo()
                return True
            return False
        if now < self._next_at:
            return False
        while self.typing and now >= self._next_at:
            ch = self._chars[self.shown]
            fast = self._fast[self.shown]
            self.shown += 1
            self._next_at += ((1 / self.speed) / (ELLIPSIS_SPEEDUP if fast else 1)
                              + self._waits[self.shown - 1])
            if not ch.isspace() and self._voice is None:
                self._talk += 1
                if self._talk % 2:
                    _sfx("talk")
        self.draw_convo()
        return True

    def _finish(self):
        self.finished = True
        if self._voice is not None:
            self._voice.stop()
        self.convo.seen = True
        self.index = len(self.convo.lines) - 1
        rows = self._rows()
        self.scroll = max(0, len(rows) - self._view_h())

    # ---- layout
    def _view_h(self):
        return self.ih - 1               # last row is the hint

    def _pic(self, speaker, i):
        """The picture for message i (bright while it's being said, dim
        for older ones), or None."""
        # a picture per side if given ((name, side) keys), else per name
        pair = self.portraits.get((speaker.name, speaker.side)) or \
            self.portraits.get(speaker.name)
        if not pair or not pair[0]:
            return None
        cells, dim = pair
        bright = self.finished or i == self.index or not dim
        return cells if bright else dim

    def _rows(self):
        """Every row to draw:
        (text, color, col, gutter_col, gutter_color, pic_col, pic_row)
        pic_row is one row of cells of the speaker's picture, drawn at
        pic_col. A picture runs down beside its message and keeps going
        beside narration or more lines from the same person; only a
        message from someone else waits for it to end."""
        rows = []
        aw = self.iw
        last = self.index if not self.finished else len(self.convo.lines) - 1
        prev = None              # last speaker (narration doesn't count)
        spill = {"rows": [], "col": 0, "side": None, "w": 0}

        def add(row):
            pic_row = spill["rows"].pop(0) if spill["rows"] else None
            rows.append(row + (spill["col"], pic_row))

        def flush():
            while spill["rows"]:
                add(("", None, 0, None, None))

        for i in range(last + 1):
            speaker, raw = self.convo.lines[i]
            pic = None if speaker.side == "center" else self._pic(speaker, i)
            pw = max((len(r) for r in pic), default=0) + 1 if pic else 0
            if speaker.side != "center":
                if speaker is prev:
                    pic = None       # same person again: no second picture
                else:
                    flush()          # someone else: let the picture finish
                prev = speaker
            full = _typed(raw)[0]
            # room left beside a picture that's still running
            busy = spill["w"] if spill["rows"] else 0
            busy_side = spill["side"] if spill["rows"] else None
            if speaker.side == "center":
                width = max(10, min(MAX_LINE, int((aw - busy) * self.bubble)))
            else:
                width = max(10, min(MAX_LINE, int((aw - pw) * self.bubble)))
            whole = wrap(full, width - 2)
            lines = whole
            if not self.finished and i == self.index:
                left = self.shown          # reveal across the wrapped lines
                lines = []
                for line in whole:
                    if left <= 0 and lines:
                        break              # don't show lines not started yet
                    lines.append(line[:max(0, left)])
                    left -= len(line) + 1
            if rows:
                add(("", None, 0, None, None))
            if speaker.side == "center":
                x0 = busy if busy_side == "left" else 0
                room = aw - busy
                for line, full_line in zip(lines, whole):
                    # center on the finished line so typing doesn't shift it
                    add((line, speaker.color or "gray",
                         x0 + max(0, (room - len(full_line)) // 2),
                         None, None))
                continue
            block = max((len(l) for l in whole), default=0)
            body = []
            if speaker.side == "left":
                if speaker.name:
                    body.append((speaker.name, speaker.color, pw, None, None))
                for line in lines:
                    body.append((line, None, pw + 2, pw, speaker.color))
                pic_col = 0
            else:
                edge = aw - pw                  # text ends before the picture
                if speaker.name:
                    body.append((speaker.name, speaker.color,
                                 edge - len(speaker.name), None, None))
                x = max(0, edge - 2 - block)
                for line in lines:
                    body.append((line, None, x, edge - 1, speaker.color))
                pic_col = aw - pw + 1
            if pic:
                spill.update(rows=list(pic), col=pic_col,
                             side=speaker.side, w=pw)
            for row in body:
                add(row)
        flush()                  # show the last picture whole
        return rows

    def draw_convo(self):
        self.clear_content()
        rows = self._rows()
        view = self._view_h()
        if self.finished:
            self.scroll = max(0, min(self.scroll, len(rows) - view))
            top = self.scroll
        else:
            top = max(0, len(rows) - view)   # follow the newest message
        i = self.ix
        for r, (text, color, col, gutter, gcolor, pcol, prow) in enumerate(
                rows[top:top + view]):
            if gutter is not None:
                self.write(r, "│", fg=gcolor or "gray", col=gutter)
            self.write(r, text, fg=color, col=col)
            if prow:
                self.blit(i + pcol, i + r, [prow],
                          clip=(i, i, i + self.iw, i + self.ih - 1))
        hint = ("↑↓ scroll   enter: close" if self.finished
                else "enter: next   hold esc: skip" if hasattr(core.backend, "skippable")
                else "enter: next   esc: skip")
        self.write(self.ih - 1, hint, fg="gray", align="center")
        if self.border and self.h > 3:
            vt = BORDERS[self.border][5]
            self.put(self.w - 1, 1, "▲" if top > 0 else vt,
                     self.border_color, self.bg)
            self.put(self.w - 1, self.h - 2,
                     "▼" if top + view < len(rows) else vt,
                     self.border_color, self.bg)

    # ---- input
    def run(self):
        while True:
            with self.screen.lock:
                self.draw_convo()
                self.screen.render()
            if hasattr(core.backend, "skippable"):   # (a stray Esc must not end a talk)
                core.backend.skippable = not self.finished
            key = read_key()
            if key == "skip":
                key = "esc"
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                continue
            with self.screen.lock:
                if not self.finished:
                    if k in ("enter", " "):
                        if self.index + 1 < len(self.convo.lines):
                            self._start(self.index + 1)   # finish + next
                            _sfx("move")
                        else:
                            self._finish()
                    elif k in ("esc", "q"):
                        self._finish()
                        _sfx("back")
                else:
                    if k in ("up", "w", "down", "s"):
                        self._scroll_by(-SCROLL_STEP if k in ("up", "w")
                                        else SCROLL_STEP)
                        continue
                    elif k in ("enter", " ", "esc", "q"):
                        _sfx("back")
                        self.close()
                        self.screen.render()
                        return

    def _scroll_by(self, lines):
        """Scroll a few rows, one row at a time, quickly, so it still
        looks like scrolling rather than a jump. Called holding the
        screen lock; lets go of it between rows."""
        most = max(0, len(self._rows()) - self._view_h())
        target = max(0, min(most, self.scroll + lines))
        step = 1 if target > self.scroll else -1
        while self.scroll != target:
            self.scroll += step
            self.draw_convo()
            self.screen.render()
            if self.scroll != target:
                self.screen.lock.release()
                try:
                    time.sleep(SCROLL_DELAY)
                finally:
                    self.screen.lock.acquire()
