"""The first menu of the game's own window: the three saves as pictures.

Each shows Clest as that save left her (weapon and headgear) in the scenery of
the patch she is on, at that hour, with the level of the Lotus. The files are
only read, never written, and no Game is built for it. window/slots.py paints it.
"""
import json
import os
import time
from types import SimpleNamespace

import saving
import tui
from testcontent import cityhud, mainhud
from window.slots import FOOT

TALLEST, WIDEST, GAP = 26, 46, 2             # a card, in cells, and the room between two
TOP, BELOW = 6, 7                            # rows over the cards; under them
BUTTON_H, BUTTON_PAD = 2.6, 6

_read = {}                                   # slot -> (when its files changed, its card)


# ---------------------------------------------------------------- what a save looks like
def stamps(paths):
    return tuple((path, os.stat(path).st_mtime_ns, os.stat(path).st_size) for path in paths)


def base(name, enchanted):
    """An item's plain name: the picture knows no enchants, and old names are gone."""
    from items.weapons import RENAMED
    name = enchanted.get(name, {}).get("base", name)
    return RENAMED.get(name, name)


def preview(run_path, progress_path):
    """What the card shows of a save, from its two files."""
    import game
    from window import hats, land
    with open(run_path, encoding="utf-8") as f:
        run = json.load(f)
    with open(progress_path, encoding="utf-8") as f:
        prog = json.load(f)
    g, world = prog["game"], prog["world"]
    then = game.Game.__new__(game.Game)      # (only asked what time it is)
    then.clock = SimpleNamespace(now=lambda: prog["clock"])
    gear, enchanted = g["equipment"].get("Clest", {}), g.get("enchanted", {})
    area, city = world["area"], g.get("city")
    kind = run["world"]["areas"][area]["grid"][world["y"]][world["x"]]["kind"]
    if city:
        kind = cityhud.BACKDROPS.get(city, "road")
    day, clock = [part.strip() for part in then.time_text().split("·")][:2]
    return {"patch": kind if land.knows(kind) else "grass", "look": mainhud.LOOKS.get(then.stage(), "day"),
            "city": city, "place": city or area, "time": f"{day} · {clock}",
            "lotus": prog["pine"]["level"],
            "weapon": base(gear.get("Weapon"), enchanted) or "Barehanded",
            "hat": hats.folder(base(gear.get("Headgear"), enchanted))}


def card(slot):
    """{"slot", "state": "saved", "empty" or "broken", "saved": when, ...}"""
    paths = saving.slot_paths(slot)
    there = [os.path.exists(path) for path in paths]
    if not any(there):
        return {"slot": slot, "state": "empty"}
    if not all(there):
        return {"slot": slot, "state": "broken"}
    try:
        key = stamps(paths)
        if _read.get(slot, (None,))[0] != key:
            saved = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(paths[1])))
            _read[slot] = key, {"slot": slot, "state": "saved", "saved": saved, **preview(*paths)}
        return _read[slot][1]
    except Exception:                        # (picking it still says what is wrong with it)
        return {"slot": slot, "state": "broken"}


# ---------------------------------------------------------------- the menu
class SlotMenu:
    """Stays on the screen while the small menus of a slot open over it."""

    def __init__(self, scr, title):
        self.scr, self.title = scr, title
        self.cards, self.buttons, self.at = [], [], (0, 0)
        self.waiting = False                 # it has the keys, not a menu over it
        self.panel = tui.Panel(scr, 0, 0, 1, 1, border=None,
                               layout=lambda c, r: (0, 0, c, r), on_draw=lambda p: self.draw())

    def close(self):
        self.panel.close()

    def draw(self):
        p = getattr(self, "panel", None)
        if p is None:
            return
        with self.scr.lock:
            p.clear_content()
            p.art = [self.item(p.w, p.h)]

    def item(self, cols, rows):
        n = max(1, len(self.cards))
        wide = min(WIDEST, (cols - 4 - (n-1)*GAP) / n)
        tall = min(TALLEST, rows - TOP - BELOW)
        left = (cols - n*wide - (n-1)*GAP) / 2
        top = TOP + (rows - TOP - BELOW - tall) / 2
        row, col = self.at
        widths = [len(label) + BUTTON_PAD for _, label in self.buttons]
        x, buttons = (cols - sum(widths) - GAP*(len(widths)-1)) / 2, []
        for i, ((_, label), w) in enumerate(zip(self.buttons, widths)):
            buttons.append({"box": (x, top + tall + 1.7, w, BUTTON_H), "label": label, "picked": row == 1 and i == col})
            x += w + GAP
        return {"kind": "slots", "title": self.title, "title_at": (cols/2, top/2), "waiting": self.waiting,
                "cards": [{**card, "box": (left + i*(wide+GAP), top, wide, tall), "picked": row == 0 and i == col}
                          for i, card in enumerate(self.cards)],
                "buttons": buttons, "keys_at": (cols/2, top + tall + 5.6)}

    def words(self):
        """The middle of the picked card's words: its small menu opens there,
        and Clest stays in view."""
        x, y, w, h = self.item(self.panel.w, self.panel.h)["cards"][self.at[1]]["box"]
        return x + w/2, y + h - FOOT/2

    def go(self, dx, dy):
        row, col = self.at
        if dy:
            if not 0 <= row + dy <= 1 or not self.buttons:
                return
            here, there = (len(self.cards), len(self.buttons)) if row == 0 else (len(self.buttons), len(self.cards))
            row, col = row + dy, min(there-1, int((col+.5) * there/here))
        else:
            col = min(max(0, col + dx), len(self.cards if row == 0 else self.buttons) - 1)
        if (row, col) != self.at:
            self.at = row, col
            tui.sfx("move")

    def pick(self, buttons, at=None):
        """The slot's number, the key of one of the `buttons` [(key, label)],
        or None. at: what the cursor starts on."""
        self.cards = [card(slot) for slot in saving.SLOTS]
        self.buttons = list(buttons)
        keys = list(saving.SLOTS), [key for key, _ in buttons]
        self.at = next(((row, line.index(at)) for row, line in enumerate(keys) if at is not None and at in line), (0, 0))
        self.waiting = True
        try:
            while True:
                self.draw()
                self.scr.render()
                k = tui.menus.read_key()
                k = k.lower() if len(k) == 1 else k
                way = {"left": (-1, 0), "a": (-1, 0), "right": (1, 0), "d": (1, 0),
                       "up": (0, -1), "w": (0, -1), "down": (0, 1), "s": (0, 1)}.get(k)
                if way:
                    self.go(*way)
                elif k in ("enter", " "):
                    tui.sfx("select")
                    return keys[self.at[0]][self.at[1]]
                elif k in ("esc", "q"):
                    tui.sfx("back")
                    return None
        finally:
            self.waiting = False
            self.draw()
