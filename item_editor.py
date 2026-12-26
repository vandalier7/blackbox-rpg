"""Item editor: change the game's items and make new ones. Run python item_editor.py

A tool for making the game, not a part of playing it. Materials for now. It
opens in the game's own window (or in the terminal without pygame) and reads
the items as the game has them. What it saves goes to items/item_edits.json,
which the game lays over its catalogs the next time it starts (items/edits.py).
"""
import contextlib
import copy
import os
import re
import sys
import time

import tui
import screen_sizes

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "images")
NAME_MAX = 24
BAR = "#f2c84b"
SOFT = "#c8c8d0"


# ================================================================ what the game knows
class Data:
    """Everything the screens ask about the game's content."""

    def __init__(self):
        import city
        import combat
        import game
        import rules
        from items import edits
        self.game, self.city, self.enemies, self.edits = game, city, combat.ENEMIES, edits
        self.rules = rules
        self.areas = {}                       # patch kind -> areas that have it
        for area, rule in game.RULES.items():
            for kind in {**rule.patches, **rule.requires}:
                self.areas.setdefault(kind, []).append(area)
        self.places = sorted(k for k, v in game.PATCH_CONTENT.items() if "resources" in v)
        self.uses = {}                        # material -> [(what it makes, how many)]
        for made, (needs, _where, _verb) in game.recipe_catalog().items():
            for item, n in needs.items():
                self.uses.setdefault(item, []).append((made, n))
        self.quest_text = ""
        folder = os.path.join(HERE, "quests")
        for file in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
            if file.endswith(".py"):
                with open(os.path.join(folder, file), encoding="utf-8") as f:
                    self.quest_text += f.read()
        self.records = {}
        self.reload()

    def reload(self):
        self.records = {name: self.edits.record(name) for name in self.edits.names()}
        colors = dict(tui.panel._word_colors)
        colors.update({name: tui.rarity_color(rec["rarity"]) for name, rec in self.records.items()})
        tui.set_word_colors(colors)

    def usual_price(self, rarity):
        return self.city.SELL.get(rarity.lower(), 0)

    def price(self, rec):
        return self.usual_price(rec["rarity"]) if rec["sell"] is None else rec["sell"]

    def regrow(self, rec):
        """(shortest, longest) game hours for one to grow back."""
        return rec["regrow"] or self.rules.REGROW[rec["rarity"]]

    def in_quests(self, name):
        return f'"{name}"' in self.quest_text

    def words(self, name):
        """What a search looks through."""
        rec = self.records[name]
        tags = [self.edits.changed(name)]
        if not rec["found"] and not rec["drops"]:
            tags.append("nowhere")
        if not rec["art"]:
            tags.append("no picture")
        if rec["found"] and not self.regrow(rec)[1]:
            tags.append("never grows back")
        places = [w for kind in rec["found"] for w in (kind, *self.areas.get(kind, ()))]
        return " ".join([name, rec["rarity"], rec["desc"], *tags, *places, *rec["drops"]]).lower()

    def in_a_save(self, name):
        """Whether any save on this computer mentions a material."""
        for folder in ("saves", "saves_test"):
            folder = os.path.join(HERE, folder)
            for file in os.listdir(folder) if os.path.isdir(folder) else ():
                if file.endswith(".json"):
                    with open(os.path.join(folder, file), encoding="utf-8") as f:
                        if f'"{name}"' in f.read():
                            return True
        return False

    def name_problem(self, name):
        """Why a new material can't have this name, or ""."""
        if not re.fullmatch(r"[A-Za-z][A-Za-z' \-]*[A-Za-z]", name):
            return "Use letters, spaces, ' and - only."
        if name.lower() in {n.lower() for n in (*self.game.ITEMS, *self.enemies)}:
            return f"There is already something called {name}."
        return ""


def money(copper):
    return f"{copper} c" if copper else "won't buy"


def span(hours):
    """(24, 72) -> "1 to 3 days"."""
    lo, hi = hours
    if not hi:
        return "never"
    unit = "hour"
    if hi >= 48 and not lo % 24 and not hi % 24:
        lo, hi, unit = lo // 24, hi // 24, "day"
    return (f"{lo} to {hi}" if lo != hi else str(hi)) + f" {unit}" + ("s" if hi != 1 else "")


def percent(chance):
    return f"{chance * 100:g}%"


# ================================================================ pictures
def art_path(art):
    """images/items is home; other folders are written "../skills/Simmer"."""
    return os.path.normpath(os.path.join(IMAGES, "items", art + ".png"))


def picture_art(art, x, y, w=None, h=None):
    """An art item for the window: one row high, or as big as fits in w x h."""
    item = {"kind": "icon_at", "picture": "../items/" + art, "x": x, "y": y}
    return {**item, "w": w, "h": h} if w else item


_cells = {}


def picture_cells(art, size=16):
    """The same picture in half-block pixels, for a terminal."""
    if (art, size) not in _cells:
        import icons
        import pixelart
        try:
            image = icons.fit(pixelart.load_animation(art_path(art)).frames[0], size)
            _cells[art, size] = pixelart.to_cells(image, "color", transparent_bg=tui.INHERIT)
        except Exception:
            _cells[art, size] = None
    return _cells[art, size]


def in_window():
    return tui.core.backend is not None


def all_pictures():
    out = []
    for folder in ("items", "skills"):
        path = os.path.join(IMAGES, folder)
        files = sorted(os.listdir(path), key=str.lower) if os.path.isdir(path) else ()
        out += [(f[:-4] if folder == "items" else f"../{folder}/{f[:-4]}")
                for f in files if f.lower().endswith(".png")]
    return out


# ================================================================ a list you can search
class Finder(tui.Menu):
    """A menu that filters as you type. Letters go to the search line, so
    only the arrows move."""

    prev_keys, next_keys = ("up",), ("down",)
    LINES = 2                                 # the search line and a rule

    def __init__(self, screen, options, **kw):
        self.every = list(options)
        self.query, self.typing = "", False
        self.list_row = self.LINES
        super().__init__(screen, 0, 0, 1, 1, self.every, marker=">", **kw)

    def matches(self, option):
        text = option.search
        return all(word in text for word in self.query.lower().split())

    def arrange(self, options):
        return options

    def refill(self, keep=None):
        keep = keep or getattr(self.selected, "name", None)
        self.options = self.arrange([o for o in self.every if self.matches(o)])
        self.index = next((i for i, o in enumerate(self.options) if getattr(o, "name", None) == keep), 0)
        self.top = 0
        self.draw()

    def seek(self, query):
        self.query = query
        self.refill()
        if query:                             # the best match, not where you were
            self.index = 0
            self.draw()

    def counted(self):
        return f"{len(self.options)} of {len(self.every)}"

    def draw_search(self):
        self.write(0, " " * self.iw)
        self.write(0, "Search", fg="gray", col=1)
        self.write(0, self.query, fg="white", bold=True, col=8)
        self.write(0, "_", fg="yellow" if self.typing or not self.query else "gray", col=8 + len(self.query))
        if not self.query:
            self.write(0, "type to filter", fg=tui.DISABLED, col=10)
        count = self.counted()
        self.write(0, count, fg="gray", col=self.iw - len(count) - 1)

    def draw_list(self):
        super().draw_list()
        self.draw_search()
        self.write(self.LINES - 1, "─" * self.iw, fg=tui.EDGE)
        if not self.options:
            self.write(self.list_row + 1, "Nothing matches.", fg="gray", align="center")

    def handle_key(self, k):
        if len(k) == 1 and k.isprintable() and (k != " " or self.typing):
            if len(self.query) < 28:
                self.typing = True
                self.seek(self.query + k)
            return True
        if k == "backspace":
            if self.query:
                self.typing = True
                self.seek(self.query[:-1])
            return True
        if k == "esc" and self.query:
            self.typing = False
            self.seek("")
            return True
        if k in ("up", "down", "enter"):
            self.typing = False
        return False


class Row(tui.Option):
    """A row of columns: [(column, text, color)]."""

    def __init__(self, name, pieces, fn=None, search="", **kw):
        super().__init__(name, fn, **kw)
        self.name, self.pieces, self.search = name, pieces, search.lower()

    def segments(self, width, name_w, amount_w=0):
        return [(col, text[:max(0, width - col)], color) for col, text, color in self.pieces]


def pick(screen, title, rows, width=60, height=26, color="cyan"):
    """Choose one from a searchable list: its name, or None."""
    got = []
    for row in rows:
        row.fn = lambda name=row.name: (got.append(name), -1)[1]
    def layout(c, r):
        h = min(height, len(rows) + Finder.LINES + 2, r - 4)
        return screen_sizes.centered(c, r, min(width, c - 4), h)
    menu = Finder(screen, rows, title=title, border="round", border_color=color, layout=layout)
    menu.dim_below = True
    menu.ui_hints = ["A-Z: search"]
    menu.run()
    return got[0] if got else None


# ================================================================ small windows
@contextlib.contextmanager
def key_hints(screen, text):
    """The line at the bottom says this while a window with its own keys is open."""
    from testcontent import ui
    ui._show_text(screen, text)
    try:
        yield
    finally:
        if ui._stack:
            ui._show_hints(ui._stack[-1])
        else:
            ui._hide_hints()


class NumberRow(tui.Option):
    """A number changed with Left/Right or by typing it."""

    def __init__(self, label, value, lo, hi, unit=""):
        super().__init__(label)
        self.value, self.lo, self.hi, self.unit = value, lo, hi, unit
        self.fresh = True                     # the first digit replaces what's there

    def segments(self, width, name_w, amount_w=0):
        text = f"< {self.value}{self.unit} >"
        return [(0, self.label, None), (width - len(text), text, "yellow")]

    def key(self, k):
        if k in ("left", "right"):
            self.value = min(self.hi, max(self.lo, self.value + (1 if k == "right" else -1)))
        elif k.isdigit() and len(k) == 1:
            typed = int(k) if self.fresh else self.value * 10 + int(k)
            self.value, self.fresh = min(self.hi, typed), False
        elif k == "backspace":
            self.value, self.fresh = self.value // 10, False
        else:
            return False
        return True


class NumberMenu(tui.Menu):
    prev_keys, next_keys = ("up",), ("down",)

    def handle_key(self, k):
        row = self.selected
        if isinstance(row, NumberRow):
            if row.key(k):
                tui.sfx("move")
                return True
            row.fresh = True
            row.value = max(row.lo, row.value)
            if k == "enter":                  # on to the next one, then Done
                self.move(1)
                return True
        return False


def ask_numbers(screen, title, numbers, remove=None):
    """numbers: NumberRows. Returns their values, None (never mind), or
    "remove" if that was offered and picked."""
    got = []
    done = lambda: (got.append([n.value for n in numbers]), -1)[1]
    options = [*numbers, tui.Separator(), tui.Option("Done", done)]
    if remove:
        options.append(tui.Option(remove, lambda: (got.append("remove"), -1)[1], fg="red"))
    width = max(38, len(title) + 8)
    menu = NumberMenu(screen, 0, 0, 1, 1, options, title=title, border="round", border_color="cyan",
                      layout=lambda c, r: screen_sizes.centered(c, r, width, len(options) + 2))
    menu.ui_hints = ["Left/Right change", "0-9: type it"]
    menu.dim_below = True
    menu.run()
    return got[0] if got else None


def ask_regrow(screen, now, usual=True):
    """How long one takes to grow back: (shortest, longest), "remove" for
    the usual of its rarity, or None."""
    got = ask_numbers(screen, "Hours to grow back (0 and 0: never)",
                      [NumberRow("Shortest", now[0], 0, 9999, " h"), NumberRow("Longest", now[1], 0, 9999, " h")],
                      "The usual for its rarity" if usual else None)
    return (min(got), max(got)) if got and got != "remove" else got


def choose(screen, title, choices, width=None):
    """A short list: [(key, label)] -> the key, or None."""
    got = []
    options = [tui.Option(label, lambda key=key: (got.append(key), -1)[1]) for key, label in choices]
    width = width or max(len(title) + 8, *(len(label) + 6 for _, label in choices))
    menu = tui.Menu(screen, 0, 0, 1, 1, options, title=title, border="round", border_color="yellow",
                    layout=lambda c, r: screen_sizes.centered(c, r, width, len(options) + 2))
    menu.dim_below = True
    menu.run()
    return got[0] if got else None


class TextBox(tui.Panel):
    """A few lines of text with a cursor. Enter keeps it, Tab starts a new
    line, Esc leaves it as it was."""

    LIMIT = 400

    def __init__(self, screen, title, text):
        self.text_, self.at, self.lit = text, len(text), True
        super().__init__(screen, 0, 0, 1, 1, title=title, border="round", border_color="cyan",
                         layout=lambda c, r: screen_sizes.centered(c, r, 56, 14),
                         on_draw=lambda p: p.draw_text())
        self.dim_below = True
        self.add_ticker(self.blink)

    def rows(self):
        """(start, end) of every line as shown."""
        out, start, width = [], 0, self.iw - 4
        for part in self.text_.split("\n"):
            end = start + len(part)
            while end - start > width:
                cut = self.text_.rfind(" ", start, start + width + 1)
                cut = cut + 1 if cut > start else start + width
                out.append((start, cut))
                start = cut
            out.append((start, end))
            start = end + 1
        return out

    def place(self):
        rows = self.rows()
        row = max(i for i, (start, _) in enumerate(rows) if start <= self.at)
        return rows, row, self.at - rows[row][0]

    def draw_text(self):
        self.clear_content()
        rows, row, col = self.place()
        room = self.ih - 2
        top = max(0, row - room + 1)
        for i, (start, end) in enumerate(rows[top:top + room]):
            self.put(self.ix + 2, self.ix + 1 + i, self.text_[start:end].rstrip("\n"), "white", self.bg)
        if self.lit:
            under = self.text_[self.at:self.at + 1]
            self.put(self.ix + 2 + col, self.ix + 1 + row - top,
                     under if under.strip() else " ", "black", BAR)

    def blink(self, now):
        lit = int(now * 2) % 2 == 0
        if lit == self.lit:
            return False
        self.lit = lit
        self.draw_text()
        return True

    def key(self, k):
        text, at = self.text_, self.at
        if k == "tab" or len(k) == 1 and k.isprintable():
            if len(text) < self.LIMIT:
                self.text_, self.at = text[:at] + ("\n" if k == "tab" else k) + text[at:], at + 1
        elif k == "backspace" and at:
            self.text_, self.at = text[:at - 1] + text[at:], at - 1
        elif k == "delete":
            self.text_ = text[:at] + text[at + 1:]
        elif k in ("left", "right"):
            self.at = min(len(text), max(0, at + (1 if k == "right" else -1)))
        elif k in ("up", "down", "home", "end"):
            rows, row, col = self.place()
            if k in ("up", "down"):
                row = min(len(rows) - 1, max(0, row + (1 if k == "down" else -1)))
            start, end = rows[row]
            last = end if row == len(rows) - 1 or self.text_[end:end + 1] == "\n" else end - 1
            self.at = start if k == "home" else last if k == "end" else min(last, start + col)

    def run(self):
        with key_hints(self.screen, "Enter keep   Tab: new line   Arrows move   Esc cancel"):
            return self.read()

    def read(self):
        try:
            while True:
                with self.screen.lock:
                    self.draw_text()
                    self.screen.render()
                k = tui.read_key()
                if k == "enter":
                    return self.text_.strip()
                if k == "esc":
                    return None
                if k != "resize":
                    self.key(k)
        finally:
            self.close()


def above_hints(c, r):
    x, y, w, h = screen_sizes.frame(c, r)
    return x, y, w, h - 1


class PicturePicker(tui.Panel):
    """Every picture in images/items and images/skills, in a grid."""

    TILE_W, TILE_H, HEAD = 10, 6, 2

    def __init__(self, screen, title, now, used):
        self.every, self.query, self.used = all_pictures(), "", used
        self.shown = self.every
        self.index = self.every.index(now) if now in self.every else 0
        self.top = 0
        super().__init__(screen, 0, 0, 1, 1, title=title, border="round", border_color="cyan",
                         layout=above_hints, on_draw=lambda p: p.draw_grid())
        self.dim_below = True

    def across(self):
        return max(1, (self.iw - 2) // self.TILE_W)

    def down(self):
        return max(1, (self.ih - self.HEAD - 1) // self.TILE_H)

    def draw_grid(self):
        self.clear_content()
        across, down = self.across(), self.down()
        line = self.index // across
        self.top = min(max(self.top, line - down + 1), line)
        self.write(0, "Search", fg="gray", col=1)
        self.write(0, self.query, fg="white", bold=True, col=8)
        self.write(0, "_", fg="yellow", col=8 + len(self.query))
        if not self.query:
            self.write(0, "crystal, leaf, fire...", fg=tui.DISABLED, col=10)
        count = f"{len(self.shown)} pictures"
        self.write(0, count, fg="gray", col=self.iw - len(count) - 1)
        self.write(1, "─" * self.iw, fg=tui.EDGE)
        left = (self.iw - across * self.TILE_W) // 2
        self.art = [{"kind": "paper"}] if in_window() else None
        first = self.top * across
        for i, art in enumerate(self.shown[first:first + across * down]):
            x = left + i % across * self.TILE_W
            y = self.HEAD + i // across * self.TILE_H
            if in_window():
                self.art.append(picture_art(art, x + 1, y + 1, self.TILE_W - 2, self.TILE_H - 2))
            else:
                self.image(picture_cells(art, 8) or [], y + 1, x + 1)
            if first + i == self.index:
                w, h = self.TILE_W, self.TILE_H
                self.write(y, "┏" + "━" * (w - 2) + "┓", fg=BAR, col=x)
                self.write(y + h - 1, "┗" + "━" * (w - 2) + "┛", fg=BAR, col=x)
                for row in range(y + 1, y + h - 1):
                    self.write(row, "┃", fg=BAR, col=x)
                    self.write(row, "┃", fg=BAR, col=x + w - 1)
        if self.shown:
            art = self.shown[self.index]
            users = self.used.get(art)
            text = art.split("/")[-1] + (f"   already used by {', '.join(users)}" if users else "")
            self.write(self.ih - 1, text[:self.iw], fg="white", bold=True, align="center")
        else:
            self.write(self.HEAD + 2, "No picture has that in its name.", fg="gray", align="center")

    def filter(self, query):
        now = self.shown[self.index] if self.shown else None
        self.query = query
        words = query.lower().split()
        self.shown = [a for a in self.every if all(w in a.lower() for w in words)]
        self.index = self.shown.index(now) if now in self.shown else 0
        self.top = 0

    def run(self):
        with key_hints(self.screen, "Arrows move   Enter: use it   A-Z: search   Esc back"):
            return self.browse()

    def browse(self):
        try:
            while True:
                with self.screen.lock:
                    self.draw_grid()
                    self.screen.render()
                k = tui.read_key()
                step = {"left": -1, "right": 1, "up": -self.across(), "down": self.across()}.get(k)
                if step and self.shown:
                    self.index = min(len(self.shown) - 1, max(0, self.index + step)) \
                        if abs(step) == 1 or 0 <= self.index + step else self.index
                    tui.sfx("move")
                elif k == "enter" and self.shown:
                    tui.sfx("select")
                    return self.shown[self.index]
                elif k == "esc":
                    if not self.query:
                        return None
                    self.filter("")
                elif k == "backspace":
                    self.filter(self.query[:-1])
                elif len(k) == 1 and k.isprintable() and len(self.query) < 28:
                    self.filter(self.query + k)
        finally:
            self.close()


# ================================================================ the screens
SORTS = ("Name", "Rarity", "Sells", "Found in", "Drops from")
COLUMNS = (5, 28, 38, 49, 64)                 # where each of them starts
NARROW = (5, 24, 34, 41, 53)                  # the same in a small window


def boxes(c, r):
    x, y, w, h = screen_sizes.frame(c, r)
    card = min(54, w * 2 // 5)
    return (x, y, w - card, h - 1), (x + w - card, y, card, h - 1)


class Card(tui.Panel):
    """One material as it stands: picture, words, and where it comes from."""

    TOP = 13                                  # rows the edit form leaves alone

    def __init__(self, screen, data):
        self.data, self.name, self.rec, self.note = data, None, None, ""
        self.brief = False                    # the form covers the lower part
        super().__init__(screen, 0, 0, 1, 1, border="round", border_color="gray",
                         layout=lambda c, r: boxes(c, r)[1], on_draw=lambda p: p.draw_card())

    def show(self, name, rec, note=""):
        self.name, self.rec, self.note = name, rec, note
        self.draw_card()

    def draw_card(self):
        self.clear_content()
        self.art = [{"kind": "paper"}] if in_window() else None
        if self.rec is None:
            self.write(3, "Make a material from scratch.", fg="gray", align="center")
            return
        rec, data = self.rec, self.data
        if rec["art"]:
            if in_window():
                self.art.append(picture_art(rec["art"], 1, 1, 16, 8))
            else:
                self.image(picture_cells(rec["art"]) or [], 1, 1)
        else:
            self.write(4, "no picture", fg=tui.DISABLED, col=4)
        col, row = 19, 1
        room = self.iw - col - 1
        for line in tui.wrap(self.name, room):
            self.write(row, line, fg=tui.rarity_color(rec["rarity"]) or "white", bold=True, col=col)
            row += 1
        self.write(row, rec["rarity"], fg=tui.rarity_color(rec["rarity"]) or SOFT, col=col)
        self.write(row + 2, "Sells for", fg="gray", col=col)
        self.write(row + 2, money(data.price(rec)), fg="yellow", col=col + 10)
        if self.note:
            self.write(row + 4, self.note, fg="cyan", col=col)
        words = rec["desc"] or "No description yet."
        for i, line in enumerate(tui.wrap(words, self.iw - 4)[:self.TOP - 10]):
            self.write(10 + i, line, fg=SOFT if rec["desc"] else tui.DISABLED, col=2)
        if self.brief:
            return
        row = max(self.TOP, 11 + len(tui.wrap(words, self.iw - 4)[:self.TOP - 10]))

        def head(text):
            nonlocal row
            row += 1
            self.write(row, text, fg="white", bold=True, col=2)
            row += 1

        def line(left, right="", color=SOFT):
            nonlocal row
            if row < self.ih:
                self.write(row, left[:self.iw - 5 - len(right)], fg=color, col=2)
                self.write(row, right, fg="gray", col=self.iw - 2 - len(right))
            row += 1
        head("Found in")
        for kind, (lo, hi) in sorted(rec["found"].items()):
            line(kind.capitalize(), f"{lo} to {hi} a patch")
        if rec["found"]:
            line("Each grows back in" if data.regrow(rec)[1] else "Grows back", span(data.regrow(rec)))
        head("Drops from") if rec["drops"] or rec["found"] else None
        for enemy, (chance, most) in sorted(rec["drops"].items()):
            line(enemy, f"{percent(chance)}, up to {most}")
        if not rec["found"] and not rec["drops"]:
            line("No place or enemy gives this.", color="red")
        elif not rec["drops"]:
            line("No enemy", color="gray")
        uses = data.uses.get(self.name, [])
        if uses:
            head("Needed for")
            for made, n in sorted(uses):
                line(made, f"x {n}")
        if data.in_quests(self.name):
            row += 1
            line("A quest names this material.", color="gray")


class Library(Finder):
    """The list of materials."""

    LINES = 3

    def __init__(self, screen, data):
        self.data = data
        self.sort, self.down_ = 0, False
        self.marked = set()
        self.card = Card(screen, data)
        super().__init__(screen, [], title="Materials", border="round", border_color="yellow",
                         layout=lambda c, r: boxes(c, r)[0])
        self.ui_hints = ["Left/Right sort", "Tab flip", "Space mark", "A-Z: search"]
        self.reload()

    # ---- rows
    def reload(self, keep=None):
        self.data.reload()
        self.marked &= set(self.data.records)
        self.every = [self.row(name) for name in self.data.records]
        self.refill(keep)

    def columns(self):
        return COLUMNS if self.iw >= 78 else NARROW

    def row(self, name):
        rec, data = self.data.records[name], self.data
        found = ", ".join(sorted(rec["found"])) or "-"
        drops = ", ".join(sorted(rec["drops"])) or "-"
        at = self.columns()
        ends = (*at[1:], self.iw - 2)
        limit = lambda i, text: (text if len(text) < ends[i] - at[i]
                                 else text[:ends[i] - at[i] - 3] + "..")
        color = tui.rarity_color(rec["rarity"])
        price = data.price(rec)
        pieces = [(at[0], limit(0, name), color), (at[1], rec["rarity"], color),
                  (at[2], f"{price} c" if price else "-", "yellow" if price else tui.DISABLED),
                  (at[3], limit(3, found), SOFT if rec["found"] else tui.DISABLED),
                  (at[4], limit(4, drops), SOFT if rec["drops"] else tui.DISABLED)]
        return Row(name, pieces, lambda: self.open(name), data.words(name))

    def arrange(self, options):
        from items.edits import RARITIES
        recs = self.data.records
        keys = (lambda n: 0, lambda n: RARITIES.index(recs[n]["rarity"]),
                lambda n: self.data.price(recs[n]), lambda n: ", ".join(sorted(recs[n]["found"])),
                lambda n: ", ".join(sorted(recs[n]["drops"])))
        key = keys[self.sort]
        options = sorted(options, key=lambda o: o.name.lower(), reverse=self.down_ and not self.sort)
        options.sort(key=lambda o: key(o.name), reverse=self.down_)
        if self.sort > 2:                     # those that have none go last
            options.sort(key=lambda o: not key(o.name))
        if self.query:                        # names before places and descriptions
            options.sort(key=lambda o: self.query.lower().strip() not in o.name.lower())
        new = Row("+ New material", [(self.columns()[0], "+ New material", "green")], self.create)
        return options if self.query else [new, *options]

    def counted(self):
        n = sum(o.name in self.data.records for o in self.options)
        marks = f"{len(self.marked)} marked   " if self.marked else ""
        return f"{marks}{n} of {len(self.every)}"

    # ---- drawing
    def draw_list(self):
        super().draw_list()
        if not hasattr(self, "card"):
            return
        self.write(1, " " * self.iw)
        for i, title in enumerate(SORTS):
            on = i == self.sort
            mark = (" ▼" if self.down_ else " ▲") if on else ""
            self.write(1, title + mark, fg=BAR if on else "gray", bold=on, col=2 + self.columns()[i])
        self.write(2, "─" * self.iw, fg=tui.EDGE)
        art = [{"kind": "paper"}]
        for r, option in enumerate(self.options[self.top:self.top + self.ih - self.list_row]):
            y = self.list_row + r
            rec = self.data.records.get(option.name)
            if rec is None:
                continue
            here = self.top + r == self.index
            bg = (self.hl_bg if here else None)
            if option.name in self.marked:
                self.write(y, "●", fg=self.hl_fg if here else "cyan", bg=bg, col=2)
            if rec["art"] and in_window():    # (the bar would lie over the picture)
                self.write(y, "  ", col=4, bg=None)
                art.append(picture_art(rec["art"], 4, y))
        self.art = art if in_window() else None

    def resize(self, *box):
        super().resize(*box)
        if hasattr(self, "sort") and self.every:
            self.reload()                     # (the columns are cut to the width)

    def draw_desc(self):
        name = getattr(self.selected, "name", None)
        rec = self.data.records.get(name)
        note = {"new": "Made by you", "edited": "Changed by you"}.get(self.data.edits.changed(name), "") if rec else ""
        self.card.show(name, rec, note)

    # ---- keys
    def handle_key(self, k):
        if k in ("left", "right"):
            self.sort = (self.sort + (1 if k == "right" else -1)) % len(SORTS)
            self.down_ = self.sort in (1, 2)  # rarest and dearest first
            tui.sfx("tab")
            self.refill()
            return True
        if k == "tab":
            self.down_ = not self.down_
            tui.sfx("tab")
            self.refill()
            return True
        if k == " " and not self.typing:
            name = getattr(self.selected, "name", None)
            if name in self.data.records:
                self.marked ^= {name}
                tui.sfx("move")
                self.move(1)
            return True
        if k == "esc" and self.marked and not self.query:
            self.marked.clear()
            return True
        if k == "enter" and self.marked:
            self.typing = False
            many(self)
            return True
        return super().handle_key(k)

    # ---- what a row does
    def open(self, name):
        saved = edit(self, name, copy.deepcopy(self.data.records[name]))
        self.reload(saved or name)

    def create(self, rec=None):
        name = ask_name(self.screen, self.data)
        if name:
            saved = edit(self, name, rec or self.data.edits.blank(), fresh=True)
            if saved:
                self.query = ""
            self.reload(saved)
            return saved

    def close(self):
        self.card.close()
        super().close()


def ask_name(screen, data):
    while True:
        name = tui.text_input(screen, "Name of the new material", max_len=NAME_MAX, title="New material")
        if name is None:
            return None
        name = " ".join(name.split())
        trouble = data.name_problem(name)
        if not trouble:
            return name
        tui.notify(screen, trouble, title="New material")


def store(screen, data, records):
    """Save, or say why it didn't work."""
    try:
        data.edits.save(records)
    except OSError as e:
        tui.notify(screen, f"Not saved. {e}", title="Item editor", width=50)
        return False
    return True


# ---------------------------------------------------------------- one material
class Form(tui.Menu):
    """The fields, under the card's picture and words."""

    prev_keys, next_keys = ("up",), ("down",)

    def __init__(self, library, name, rec, fresh):
        self.lib, self.data, self.card = library, library.data, library.card
        self.name, self.rec, self.fresh = name, rec, fresh
        self.start = copy.deepcopy(rec)
        self.typed = False                    # a price is being typed
        self.saved, self.alone = None, False
        self.card.brief = True

        def layout(c, r):
            x, y, w, h = boxes(c, r)[1]
            return x, y + Card.TOP + 1, w, h - Card.TOP - 1
        super().__init__(library.screen, 0, 0, 1, 1, [], title="Edit", border="round",
                         border_color="cyan", layout=layout)
        self.show_rows()

    @property
    def dirty(self):
        return self.fresh or self.rec != self.start

    # ---- rows
    def show_rows(self, at=None):
        rec, data, edits = self.rec, self.data, self.data.edits
        wide = self.iw - 3

        def field(key, label, value, fn, color=None):
            value = value if len(value) <= wide - 13 else value[:wide - 15] + ".."
            return Row(key, [(0, label, "gray"), (13, value, color)], fn)
        usual = rec["sell"] is None
        price = f"< {data.price(rec)} copper >" + ("  usual" if usual else "")
        rows = [
            field("rarity", "Rarity", f"< {rec['rarity']} >", self.next_rarity, tui.rarity_color(rec["rarity"])),
            field("desc", "Description", rec["desc"].replace("\n", " ") or "write one", self.write_desc),
            field("art", "Picture", (rec["art"] or "choose one").split("/")[-1], self.pick_art),
            field("sell", "Sells for", price, self.usual_price, "yellow"),
            field("regrow", "Grows back", span(data.regrow(rec)) + ("" if rec["regrow"] else "  usual"),
                  self.set_regrow, "yellow"),
            tui.Separator("Found in")]
        for kind, (lo, hi) in sorted(rec["found"].items()):
            rows.append(Row("at " + kind, [(2, kind.capitalize(), None), (24, f"{lo} to {hi} a patch", "yellow")],
                            lambda kind=kind: self.place(kind)))
        rows.append(Row("+ place", [(2, "+ Add a place", "green")], self.add_place))
        rows.append(tui.Separator("Drops from"))
        for enemy, (chance, most) in sorted(rec["drops"].items()):
            rows.append(Row("by " + enemy, [(2, enemy, None), (24, f"{percent(chance)}, up to {most}", "yellow")],
                            lambda enemy=enemy: self.drop(enemy)))
        rows.append(Row("+ enemy", [(2, "+ Add an enemy", "green")], self.add_drop))
        rows.append(tui.Separator())
        save = Row("save", [(0, "Save", "green")], self.keep)
        save.enabled, save.desc = self.dirty, "Nothing to save yet."
        rows.append(save)
        rows.append(Row("copy", [(0, "Make a copy", None)], self.duplicate))
        if not self.fresh and edits.changed(self.name) == "edited":
            rows.append(Row("original", [(0, "Back to the original", None)], self.original))
        if not self.fresh and edits.is_new(self.name):
            rows.append(Row("delete", [(0, "Delete", "red")], self.remove))
        at = at or getattr(self.selected, "name", None)
        self.options = rows
        self.index = next((i for i, o in enumerate(rows) if at and getattr(o, "name", None) == at), 0)
        self.draw()

    def draw_desc(self):
        from testcontent import ui
        if not self.alone and ui._focused(self):
            self.alone = True
            self.lib.draw_list()              # its cursor goes quiet while this has the keys
        self.card.show(self.name, self.rec, "Not saved yet" if self.dirty else "")

    # ---- keys
    def handle_key(self, k):
        at = getattr(self.selected, "name", None)
        if at == "rarity" and k in ("left", "right"):
            self.next_rarity(1 if k == "right" else -1)
            return True
        if at == "sell":
            now = self.data.price(self.rec)
            if k in ("left", "right"):
                now = max(0, now + (1 if k == "right" else -1))
            elif len(k) == 1 and k.isdigit():
                now = min(99999, now * 10 + int(k) if self.typed else int(k))
            elif k == "backspace":
                now //= 10
            else:
                self.typed = False
                return False
            self.typed = k not in ("left", "right")
            self.rec["sell"] = now
            tui.sfx("move")
            self.show_rows()
            return True
        self.typed = False
        if k == "esc" and self.dirty:
            answer = choose(self.screen, "Not saved yet",
                            [("save", "Save"), ("drop", "Throw the changes away"), ("stay", "Keep editing")])
            return self.keep(close=True) if answer == "save" else -1 if answer == "drop" else True
        return False

    # ---- fields
    def next_rarity(self, step=1):
        from items.edits import RARITIES
        self.rec["rarity"] = RARITIES[(RARITIES.index(self.rec["rarity"]) + step) % len(RARITIES)]
        tui.sfx("move")
        self.show_rows()

    def usual_price(self):
        """Enter on the price: back to what the trader pays for the rarity."""
        self.rec["sell"] = None
        self.show_rows()

    def set_regrow(self):
        got = ask_regrow(self.screen, self.data.regrow(self.rec), usual=self.rec["regrow"] is not None)
        if got:
            self.rec["regrow"] = None if got == "remove" else got
        self.show_rows()

    def write_desc(self):
        text = TextBox(self.screen, "Description of " + self.name, self.rec["desc"]).run()
        if text is not None:
            self.rec["desc"] = text
        self.show_rows()

    def pick_art(self):
        used = {}
        for name, rec in self.data.records.items():
            if rec["art"] and name != self.name:
                used.setdefault(rec["art"], []).append(name)
        art = PicturePicker(self.screen, "Picture for " + self.name, self.rec["art"], used).run()
        if art:
            self.rec["art"] = art
        self.show_rows()

    def place(self, kind):
        lo, hi = self.rec["found"].get(kind, (1, 10))
        got = ask_numbers(self.screen, f"{kind.capitalize()} patches",
                          [NumberRow("At least", lo, 0, 999), NumberRow("At most", hi, 1, 999)],
                          "Not found here" if kind in self.rec["found"] else None)
        if got == "remove":
            del self.rec["found"][kind]
        elif got:
            self.rec["found"][kind] = (min(got), max(got))
        self.show_rows("at " + kind if kind in self.rec["found"] else "+ place")

    def drop(self, enemy):
        chance, most = self.rec["drops"].get(enemy, (.25, 1))
        got = ask_numbers(self.screen, enemy, [NumberRow("Chance", round(chance * 100), 1, 100, "%"),
                                               NumberRow("At most", most, 1, 99)],
                          "Doesn't drop this" if enemy in self.rec["drops"] else None)
        if got == "remove":
            del self.rec["drops"][enemy]
        elif got:
            # an untouched chance keeps its exact value (12.5% shows as 12%)
            same = got[0] == round(chance * 100)
            self.rec["drops"][enemy] = (chance if same else got[0] / 100, got[1])
        self.show_rows("by " + enemy if enemy in self.rec["drops"] else "+ enemy")

    def add_place(self):
        kind = pick_place(self.screen, self.data, self.rec["found"])
        if kind:
            self.place(kind)

    def add_drop(self):
        rows = []
        for enemy, e in sorted(self.data.enemies.items()):
            if enemy not in self.rec["drops"]:
                lo, hi = e.get("level", (1, 1))
                rows.append(Row(enemy, [(0, enemy, None), (28, f"level {lo} to {hi}", "gray"),
                                        (46, "boss" if e.get("starred") else "", "yellow")], search=enemy))
        enemy = pick(self.screen, "Which enemy drops it?", rows)
        if enemy:
            self.drop(enemy)

    # ---- the rest
    def keep(self, close=False):
        if not store(self.screen, self.data, {self.name: self.rec}):
            return True
        self.saved, self.fresh = self.name, False
        self.start = copy.deepcopy(self.rec)
        tui.toast(self.screen, "Saved. It's in the game the next time you start it.", title=self.name)
        if close:
            return -1
        self.lib.reload(self.name)
        self.show_rows("save")

    def duplicate(self):
        if self.dirty and not self.fresh:
            tui.notify(self.screen, "Save this one first.", title=self.name)
            return None
        name = ask_name(self.screen, self.data)
        if not name:
            return None
        self.name, self.fresh = name, True
        self.start = copy.deepcopy(self.rec)
        self.show_rows("rarity")

    def original(self):
        if tui.confirm(self.screen, f"Bring back the original {self.name}?", default_no=True):
            return self.gone(lambda: self.data.edits.revert([self.name]))

    def remove(self):
        kept = self.data.in_a_save(self.name)
        note = "One of your saves knows it, so what's in the bag stays there. Nothing will give it any more." \
            if kept else None
        if tui.confirm(self.screen, f"Delete {self.name}?", default_no=True, note=note, width=44):
            return self.gone(lambda: self.data.edits.delete(self.name, keep=kept))

    def gone(self, do):
        try:
            do()
        except OSError as e:
            tui.notify(self.screen, f"Not saved. {e}", title="Item editor", width=50)
            return None
        return -1

    def close(self):
        self.card.brief = False
        super().close()


def edit(library, name, rec, fresh=False):
    """The form for one material. Returns the name it was last saved under."""
    form = Form(library, name, rec, fresh)
    form.ui_hints = ["Left/Right change"]
    form.run()
    return form.saved


def pick_place(screen, data, taken=()):
    def where(kind):
        text = ", ".join(data.areas.get(kind, ())) or "no area yet"
        return text if len(text) <= 60 else text[:58].rsplit(",", 1)[0] + ", .."
    rows = [Row(kind, [(0, kind.capitalize(), None), (12, where(kind), "gray")],
                search=" ".join((kind, *data.areas.get(kind, ()))))
            for kind in data.places if kind not in taken]
    return pick(screen, "Which patches have it?", rows, width=80)


# ---------------------------------------------------------------- several at once
def many(library):
    """Change every marked material in one go."""
    from items.edits import RARITIES
    screen, data = library.screen, library.data
    names_ = sorted(library.marked)
    title = f"{len(names_)} material" + ("s" if len(names_) != 1 else "")
    what = choose(screen, title, [("rarity", "Set the rarity"), ("sell", "Set the price"),
                                  ("scale", "Raise or lower the prices"),
                                  ("regrow", "Set the time to grow back"), ("place", "Add them to a place"),
                                  ("original", "Back to the originals"), ("clear", "Unmark them")])
    records = {n: copy.deepcopy(data.records[n]) for n in names_}
    said = ""
    if what == "clear":
        library.marked.clear()
    if what in (None, "clear"):
        return
    if what == "rarity":
        rarity = choose(screen, "Rarity", [(r, r) for r in RARITIES])
        if rarity:
            said = f"Make {title} {rarity}?"
            for rec in records.values():
                rec["rarity"] = rarity
    elif what == "sell":
        got = ask_numbers(screen, "Price of each", [NumberRow("Copper", 5, 0, 99999)])
        if got:
            said = f"Sell {title} for {got[0]} copper each?"
            for rec in records.values():
                rec["sell"] = got[0]
    elif what == "scale":
        got = ask_numbers(screen, "Prices", [NumberRow("Of today's price", 100, 1, 1000, "%")])
        if got:
            said = f"Set the prices of {title} to {got[0]}%?"
            for rec in records.values():
                now = data.price(rec)
                rec["sell"] = max(1, round(now * got[0] / 100)) if now else rec["sell"]
    elif what == "regrow":
        got = ask_regrow(screen, data.regrow(records[names_[0]]))
        if got:
            hours = None if got == "remove" else got
            said = (f"Give {title} the usual time for their rarity?" if hours is None else
                    f"Let {title} grow back in {span(hours)}?" if hours[1] else
                    f"Let {title} never grow back?")
            for rec in records.values():
                rec["regrow"] = hours
    elif what == "place":
        kind = pick_place(screen, data)
        got = kind and ask_numbers(screen, f"{kind.capitalize()} patches",
                                   [NumberRow("At least", 1, 0, 999), NumberRow("At most", 10, 1, 999)])
        if got:
            said = f"Put {title} in {kind} patches, {min(got)} to {max(got)} each?"
            for rec in records.values():
                rec["found"][kind] = (min(got), max(got))
    elif what == "original":
        said = f"Bring back the originals of {title}? The ones you made stay as they are."
    if not said or not tui.confirm(screen, said, width=44):
        return
    try:
        if what == "original":
            data.edits.revert(names_)
        else:
            data.edits.save(records)
    except OSError as e:
        tui.notify(screen, f"Not saved. {e}", title="Item editor", width=50)
        return
    tui.toast(screen, f"Changed {title}.", title="Saved")
    library.reload()


# ================================================================ run
def play():
    import game
    game.configure_saves()
    try:                                      # the game's own clicks, at its volume
        import saving
        import sound
        sound.set_volume(**saving.load_audio())
        sound.init()
        sound.attach(tui)
    except Exception:
        pass
    with tui.Terminal() as screen:
        data = Data()
        library = Library(screen, data)
        if data.edits.problem:
            tui.notify(screen, data.edits.problem + " Fix or remove it: until then nothing can be saved.",
                       title="Item editor", width=60)
        library.run()


def main():
    try:
        import pygame  # noqa: F401
        from window import app
    except ImportError:
        return play()
    app.TITLE = "Clest & Pine: Item editor"
    app.run(play)


if __name__ == "__main__":
    main()
