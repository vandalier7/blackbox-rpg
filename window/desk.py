"""Buttons, fields, lists and pickers for tools that are used with the mouse
(quest_editor.py). The game itself doesn't use them.

Everything is asked for again on every frame, where it is drawn:

    if desk.button((x, y, w, h), "Play"): ...
    text = desk.field("title", box, text)

Rectangles are in pixels; desk.u is the width of a letter, desk.r the height
of a row with a bit of air. A picker (desk.pick) opens over everything else
and answers through its function once something is picked.
"""
import time

import pygame

from .text import Grid

PAPER, PANE, LINE = (12, 12, 12), (22, 21, 26), (62, 60, 70)
INK, SOFT, FAINT = (222, 219, 211), (158, 154, 150), (104, 101, 102)
GOLD, RED, GREEN = (242, 200, 75), (236, 108, 92), (126, 212, 116)
BUTTON, HOVER, FIELD = (38, 36, 44), (56, 53, 64), (8, 8, 10)


class Desk:
    def __init__(self, display):
        self.fit(display)
        self.focus = None                    # the field being typed in
        self.caret = 0
        self.popup = None
        self.mouse, self.down = (0, 0), False
        self.held = None                     # what the mouse holds since it went down: a key of the caller
        self.scrolls, self.lengths = {}, {}
        self.tip = ""
        self.begin([])

    def fit(self, display):
        self.display = display
        w, h = display.get_size()
        self.u = max(6, min(w//165, h//84))
        self.grid = Grid(self.u)
        self.ch = self.grid.ch
        self.r = round(self.ch*1.45)
        self.written = {}

    # ---- a frame
    def begin(self, events):
        self.press = self.press_right = self.up = None
        self.wheel, self.keys, self.typed = 0, [], ""
        for e in events:
            if e.type == pygame.MOUSEMOTION:
                self.mouse = e.pos
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
                self.mouse, self.down = e.pos, True
                if e.button == 1:
                    self.press = e.pos
                else:
                    self.press_right = e.pos
            elif e.type == pygame.MOUSEBUTTONUP and e.button in (1, 3):
                self.mouse, self.down, self.up = e.pos, False, e.pos
            elif e.type == pygame.MOUSEWHEEL:
                self.wheel += e.y
            elif e.type == pygame.KEYDOWN:
                self.keys.append((e.key, e.mod))
            elif e.type == pygame.TEXTINPUT:
                self.typed += e.text
        self.tip = ""
        self.over = self.popup               # (it takes everything while it is open)
        if self.over:
            self.kept = self.press, self.wheel, self.keys, self.typed
            self.press = self.press_right = None
            self.wheel, self.keys, self.typed = 0, [], ""
        elif self.press:
            self.unfocus = True
        self.fields = []

    def end(self):
        if self.over and self.over is self.popup:
            self.press, self.wheel, self.keys, self.typed = self.kept
            self.over = None
            self.popup.draw()
        elif self.press and self.focus and getattr(self, "unfocus", False):
            self.focus = None                # (clicked somewhere else)
        self.unfocus = False
        if not self.down:
            self.held = None

    def key(self, *which, ctrl=False):
        """Whether one of them was pressed, and nobody is typing."""
        return any(k in which and bool(mod & pygame.KMOD_CTRL) == ctrl for k, mod in self.keys) and (ctrl or not self.focus)

    # ---- drawing
    def words(self, text, color=INK, bold=False):
        k = text, color, bold
        s = self.written.get(k)
        if s is None:
            if len(self.written) > 1500:
                self.written.clear()
            s = self.written[k] = self.grid.font(bold).render(text, True, color)
        return s

    def write(self, x, y, text, color=INK, wide=None, bold=False, center=False, right=False):
        """One row; cut with ... if it is wider. Returns its width."""
        text = str(text)
        if wide is not None and len(text)*self.u > wide:
            text = text[:max(0, int(wide//self.u)-3)] + "..."
        s = self.words(text, color, bold)
        x = x + ((wide or 0) - s.get_width())//2 if center else x + (wide or 0) - s.get_width() if right else x
        self.display.blit(s, (x, y))
        return s.get_width()

    def rows(self, text, wide):
        """[(where the row begins in the text, the row)]"""
        most, out, start = max(4, int(wide//self.u)), [], 0
        while len(text)-start > most:
            cut = text.rfind(" ", start, start+most+1)
            cut = start+most if cut <= start else cut+1
            out.append((start, text[start:cut]))
            start = cut
        out.append((start, text[start:]))
        return out

    def note(self, x, y, text, wide, color=SOFT):
        """As many rows as it takes. Returns the y below them."""
        for _, row in self.rows(text, wide):
            self.write(x, y, row, color)
            y += self.ch
        return y

    def pane(self, rect, color=PANE, edge=None):
        pygame.draw.rect(self.display, color, rect)
        if edge:
            pygame.draw.rect(self.display, edge, rect, 1)

    def inside(self, rect):
        clip = self.display.get_clip()
        return pygame.Rect(rect).clip(clip).collidepoint(self.mouse) and not self.over

    def hit(self, rect, right=False):
        at = self.press_right if right else self.press
        return bool(at) and pygame.Rect(rect).clip(self.display.get_clip()).collidepoint(at)

    # ---- things to use
    def button(self, rect, text, on=False, enabled=True, color=None, tip="", align="center"):
        rect = pygame.Rect(rect)
        over = enabled and self.inside(rect)
        self.pane(rect, (74, 62, 26) if on else HOVER if over else BUTTON, GOLD if on else LINE)
        ink = FAINT if not enabled else color or (GOLD if on else INK)
        y = rect.y + (rect.h-self.ch)//2
        self.write(rect.x + self.u//2 + (0 if align == "center" else self.u//2), y, text, ink, rect.w-self.u, center=align == "center")
        if over and tip:
            self.tip = tip
        return enabled and self.hit(rect)

    def steps(self, rect, value, least, most, step=1, tip=""):
        """A number between - and +. The wheel changes it too."""
        rect = pygame.Rect(rect)
        side = self.u*3
        by = self.button((rect.x, rect.y, side, rect.h), "-", tip=tip)*-1 + \
            self.button((rect.right-side, rect.y, side, rect.h), "+", tip=tip)*1
        if self.inside(rect):
            by += self.wheel
            self.wheel = 0
        self.pane((rect.x+side, rect.y, rect.w-2*side, rect.h), FIELD, LINE)
        shown = f"{value:.1f}" if isinstance(step, float) else str(int(value))
        self.write(rect.x+side, rect.y + (rect.h-self.ch)//2, shown, INK, rect.w-2*side, center=True)
        if not by:
            return value
        new = min(most, max(least, value + by*step))
        return round(new, 2) if isinstance(step, float) else int(new)

    def field(self, name, rect, text, hint="", lines=1):
        """Text to type in. Returns it as it is now."""
        rect = pygame.Rect(rect)
        text = text or ""
        self.fields.append(name)
        mine = self.focus == name
        pad = self.u//2
        rows = self.rows(text, rect.w-2*pad-self.u) if lines > 1 else [(0, text)]
        most = max(1, (rect.h-pad)//self.ch) if lines > 1 else 1
        wide = max(1, (rect.w-2*pad)//self.u - 1)
        if self.hit(rect):
            self.focus, self.unfocus, mine = name, False, True
            top = self.scrolls.get(("row", name), 0)
            row = min(len(rows)-1, top + max(0, (self.press[1]-rect.y-pad//2)//self.ch))
            start = rows[row][0]
            shift = self.scrolls.get(("col", name), 0) if lines == 1 else 0
            self.caret = min(start + max(0, round((self.press[0]-rect.x-pad)/self.u)) + shift, start + len(rows[row][1]))
        if mine:
            text = self.typing(text, lines, rows)
            rows = self.rows(text, rect.w-2*pad-self.u) if lines > 1 else [(0, text)]
            self.caret = min(len(text), max(0, self.caret))
        at = next((n for n in range(len(rows)-1, -1, -1) if rows[n][0] <= self.caret), 0) if mine else 0
        top = max(0, min(at, self.scrolls.get(("row", name), 0))) if mine else 0
        top = max(top, at-most+1)
        shift = max(0, self.caret-wide) if mine and lines == 1 else 0
        self.scrolls["row", name], self.scrolls["col", name] = top, shift
        self.pane(rect, FIELD, GOLD if mine else SOFT if self.inside(rect) else LINE)
        if not text and not mine:
            self.write(rect.x+pad, rect.y + ((rect.h-self.ch)//2 if lines == 1 else pad//2), hint, FAINT, rect.w-2*pad)
        for n, (start, row) in enumerate(rows[top:top+most]):
            y = rect.y + ((rect.h-self.ch)//2 if lines == 1 else pad//2 + n*self.ch)
            shown = row[shift:shift+wide+1] if lines == 1 else row
            self.write(rect.x+pad, y, shown.replace("\u00a5", "\u00b7"))
            if mine and n+top == at and time.monotonic() % 1 < .6:
                pygame.draw.rect(self.display, GOLD, (rect.x+pad + (self.caret-start-shift)*self.u, y, max(1, self.u//5), self.ch))
        return text

    def typing(self, text, lines, rows):
        def put(new):
            nonlocal text
            text = text[:self.caret] + new + text[self.caret:]
            self.caret += len(new)
        for k, mod in self.keys:
            ctrl = mod & pygame.KMOD_CTRL
            if k == pygame.K_BACKSPACE and self.caret:
                cut = text.rstrip().rfind(" ", 0, self.caret-1)+1 if ctrl else self.caret-1
                text, self.caret = text[:cut] + text[self.caret:], cut
            elif k == pygame.K_DELETE:
                text = text[:self.caret] + text[self.caret+1:]
            elif k == pygame.K_LEFT:
                self.caret = max(0, self.caret-1)
            elif k == pygame.K_RIGHT:
                self.caret = min(len(text), self.caret+1)
            elif k in (pygame.K_UP, pygame.K_DOWN) and lines > 1:
                n = next(n for n in range(len(rows)-1, -1, -1) if rows[n][0] <= self.caret)
                to = max(0, min(len(rows)-1, n + (1 if k == pygame.K_DOWN else -1)))
                self.caret = min(rows[to][0] + self.caret-rows[n][0], rows[to][0] + len(rows[to][1]))
            elif k == pygame.K_HOME:
                self.caret = 0
            elif k == pygame.K_END:
                self.caret = len(text)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_TAB):
                self.focus = None
            elif ctrl and k == pygame.K_v:
                put(" ".join(pasted().split()))
        if self.typed:
            put(self.typed)
        return text

    def pick(self, rect, options, done, title="", free=False, wide=40):
        """Opens a list next to rect. options: [(value, its words, color or None, picture or None)],
        a shorter tuple will do. free: what is typed may be picked too."""
        self.popup, self.focus = Picker(self, pygame.Rect(rect), options, done, title, free, wide), None

    def choice(self, rect, shown, options, done, title="", free=False, wide=40, color=None, tip="", enabled=True):
        """A button that opens a list."""
        if self.button(rect, (shown or "pick one") + " \u25be", color=color or (None if shown else FAINT), align="left", tip=tip, enabled=enabled):
            self.pick(rect, options() if callable(options) else options, done, title, free, wide)

    def scroll(self, name, rect, long):
        """For a list longer than its place: how far down it is. long: as measured the last time."""
        rect = pygame.Rect(rect)
        most = max(0, long-rect.h)
        at = min(most, self.scrolls.get(name, 0))
        if self.inside(rect) and self.wheel:
            at = max(0, min(most, at - self.wheel*self.r*2))
            self.wheel = 0
        self.scrolls[name] = at
        if most:
            tall = max(self.r, rect.h*rect.h//long)
            pygame.draw.rect(self.display, LINE, (rect.right-self.u//2, rect.y + (rect.h-tall)*at//most, self.u//2, tall))
        return at


def pasted():
    try:
        if hasattr(pygame.scrap, "get_text"):
            return pygame.scrap.get_text()
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        raw = pygame.scrap.get("text/plain;charset=utf-8") or pygame.scrap.get(pygame.SCRAP_TEXT) or b""
        return raw.decode("utf-8", "ignore").replace("\0", "")
    except Exception:                        # (no clipboard: nothing to paste)
        return ""


class Picker:
    """A list to pick from. Typing searches it."""

    def __init__(self, desk, by, options, done, title, free, wide):
        self.desk, self.done, self.title, self.free = desk, done, title, free
        self.options = [(*o, None, None)[:4] if isinstance(o, tuple) else (o, str(o), None, None) for o in options]
        self.search, self.index, self.top = "", 0, 0
        d = desk
        self.row = round(d.r*(1.5 if any(o[3] for o in self.options) else 1))
        W, H = d.display.get_size()
        w = min(W-2*d.u, max(by.w, wide*d.u))
        self.fit = max(3, min(len(self.options) or 1, (H*2//3 - 2*d.r)//self.row))
        h = 2*d.r + self.fit*self.row + d.u
        x, y = max(d.u, min(W-w-d.u, by.x)), by.bottom if by.bottom + h < H else max(d.u, min(by.y-h, H-h-d.u))
        self.rect = pygame.Rect(x, y, w, h)
        self.fresh = True

    def close(self, value=None, picked=False):
        self.desk.popup = None
        if picked:
            self.done(value)

    def draw(self):
        d, rect = self.desk, self.rect
        if d.press and not rect.collidepoint(d.press) and not self.fresh:
            return self.close()
        self.fresh = False
        for k, mod in d.keys:
            if k == pygame.K_ESCAPE:
                return self.close()
            if k == pygame.K_BACKSPACE:
                self.search, self.index = self.search[:-1], 0
            elif k in (pygame.K_UP, pygame.K_DOWN):
                self.index += 1 if k == pygame.K_DOWN else -1
        if d.typed:
            self.search, self.index = self.search + d.typed, 0
        look = self.search.lower()
        found = [o for o in self.options if look in str(o[1]).lower()]
        if self.free and self.search and not any(o[0] == self.search for o in found):
            found.append((self.search, f"\"{self.search}\"", GOLD, None))
        self.index = max(0, min(len(found)-1, self.index))
        if any(k in (pygame.K_RETURN, pygame.K_KP_ENTER) for k, _ in d.keys) and found:
            return self.close(found[self.index][0], True)
        moved = d.wheel or any(k in (pygame.K_UP, pygame.K_DOWN) for k, _ in d.keys)
        self.top = max(0, min(max(0, len(found)-self.fit), self.top - d.wheel))
        if moved and not d.wheel:
            self.top = max(self.index-self.fit+1, min(self.index, self.top))
        pygame.draw.rect(d.display, (0, 0, 0), rect.move(d.u//2, d.u//2))
        d.pane(rect, PANE, GOLD)
        d.write(rect.x+d.u, rect.y+d.u//2, self.title or "Pick one", GOLD, rect.w-2*d.u)
        d.write(rect.x+d.u, rect.y+d.r, f"> {self.search}" if self.search else "> type to search" + (", or anything of your own" if self.free else ""),
                INK if self.search else FAINT, rect.w-2*d.u)
        y = rect.y + 2*d.r
        for n, (value, words, color, picture) in enumerate(found[self.top:self.top+self.fit], self.top):
            box = pygame.Rect(rect.x+1, y, rect.w-2, self.row)
            over = box.collidepoint(d.mouse)
            if over or n == self.index:
                d.pane(box, HOVER if over else BUTTON)
            x = box.x+d.u
            if any(o[3] for o in self.options):
                s = picture() if callable(picture) else picture
                if s:
                    k = min((self.row-4)/s.get_height(), 4*d.u/s.get_width())
                    s = pygame.transform.scale(s, (max(1, round(s.get_width()*k)), max(1, round(s.get_height()*k))))
                    d.display.blit(s, (x + 2*d.u - s.get_width()//2, y + (self.row-s.get_height())//2))
                x += 5*d.u
            d.write(x, y + (self.row-d.ch)//2, words, color or INK, box.right-x-d.u)
            if over and d.press:
                return self.close(value, True)
            y += self.row
        if len(found) > self.fit:
            d.write(rect.x, rect.bottom-d.ch, f"{self.top+1}-{min(len(found), self.top+self.fit)} of {len(found)}", FAINT, rect.w-d.u, right=True)
