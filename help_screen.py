"""Searchable, spoiler-aware in-game handbook. Article bodies are intentionally empty."""
import re
import time
from dataclasses import dataclass

import tui


def reached(game, quest, step=0):
    q = game.quests[quest]
    return q.state == "done" or (q.state == "active" and q.step >= step)


def opening(game, step=0):
    return reached(game, "opening", step)


def combat_known(game):
    return opening(game, 3) or bool(game.met)


def camp_known(game):
    return opening(game, 2) or bool(game.camps)


def vulnerability_known(game):
    return camp_known(game) and any(
        p.seen and p.explored >= .60
        for area in game.world.areas.values() for row in area.grid for p in row
    )


def travel_known(game):
    return reached(game, "bet")


def explore_known(game):
    return reached(game, "bet", 1)


def lotus_known(game):
    return reached(game, "silver_debt", 2) or bool(getattr(game, "lotus", {}).get("visits", 0))


def consume_known(game):
    return reached(game, "silver_debt", 3) or bool(getattr(game, "lotus", {}).get("consumed"))


def attribute_known(game):
    return reached(game, "silver_debt", 4) or game.pine.level >= 2


def skill_known(game):
    return reached(game, "silver_debt", 5) or bool(game.clest.active_skills)


def loadout_known(game):
    return reached(game, "silver_debt", 6) or bool(game.clest.active_skills)


def star_known(game):
    return bool(getattr(game, "honest_accepted", False)) or any(
        p.star_known for area in game.world.areas.values() for row in area.grid for p in row
    )


def ward_known(game):
    return "Ward" in game.pine.spells or reached(game, "honest_living", 4)


@dataclass(frozen=True)
class Entry:
    name: str
    known: object = lambda game: True
    body: str = ""


# The order is deliberately grouped by related mechanics. Only the unlocked
# names enter the searchable index; neither locked counts nor names are shown.
ENTRIES = (
    Entry("Controls"), Entry("Time of Day"), Entry("Saving"), Entry("Currency"),
    Entry("Inventory"), Entry("Item Rarity"),
    Entry("Foraging", opening),
    Entry("Camping", opening), Entry("Building a Camp", opening),
    Entry("Extending a Campfire", camp_known), Entry("Resting", camp_known),
    Entry("Camp Vulnerability", vulnerability_known), Entry("Sleep Ambushes", vulnerability_known),
    Entry("Equipment", lambda g: opening(g, 2)),
    Entry("Hunting", combat_known), Entry("Attacking", combat_known),
    Entry("Defending", combat_known), Entry("Accuracy", combat_known),
    Entry("Evasion", combat_known), Entry("Speed", combat_known),
    Entry("Extra Turns", combat_known), Entry("Fleeing", combat_known),
    Entry("Defeat", combat_known), Entry("Commanding the Keeper", combat_known),
    Entry("Spells", combat_known), Entry("Regenerate", combat_known),
    Entry("Spell Capacity", combat_known),
    Entry("Cooking", lambda g: opening(g, 4) or bool(g.cooked)),
    Entry("Recipe Discovery", lambda g: bool(g.known_recipes)),
    Entry("Crafting", lambda g: reached(g, "looming", 2) or bool(getattr(g, "crafted", {}))),
    Entry("Enchanting", lambda g: __import__("enchanting").unlocked(g)
          or bool(getattr(g, "enchanted", {}))),
    Entry("Food", lambda g: opening(g, 5) or bool(g.cooked)),
    Entry("Buffs", lambda g: opening(g, 6) or bool(g.eaten)),
    Entry("Travel", travel_known), Entry("Travel Interruptions", travel_known),
    Entry("Map", travel_known), Entry("Exploring", explore_known),
    Entry("Merchandise Trader", lambda g: reached(g, "silver_debt", 1)),
    Entry("Lotus Rental", lotus_known), Entry("Consumption", consume_known),
    Entry("Keeper Leveling", consume_known),
    Entry("Attributes", attribute_known), Entry("Brutality", attribute_known),
    Entry("Dexterity", attribute_known), Entry("Vitality", attribute_known),
    Entry("Tenacity", attribute_known),
    Entry("Skill Points", skill_known), Entry("Skills", skill_known),
    Entry("Loadout", loadout_known),
    Entry("Guild Quests", lambda g: reached(g, "honest_living")),
    Entry("Starred Monsters", star_known), Entry("Tracks", star_known),
    Entry("Claiming a Lotus", lambda g: reached(g, "honest_living", 3) or g.lotus_seen()),
    Entry("Rune Crucible", ward_known), Entry("Rune Synthesis", ward_known),
    Entry("Ward", ward_known),
)


def search(game, query, entries=None):
    """Case-insensitive prefix matching, each query word against any name word."""
    terms = re.findall(r"\w+", query.casefold())
    return [entry for entry in (ENTRIES if entries is None else entries) if entry.known(game)
            and all(any(word.startswith(term)
                        for word in re.findall(r"\w+", entry.name.casefold()))
                    for term in terms)]


class HelpScreen:
    title = "Help"

    def __init__(self, screen, game):
        self.screen, self.game = screen, game
        self.query = ""
        self.cursor = 0
        self.focus = "search"
        self.index = self.top = 0
        self.article = None
        self.results = search(game, "")
        self.done = False
        self.frame = self.field = self.list = self.reader = None

    @staticmethod
    def geometry(cols, rows):
        w, h = min(91, cols-2), min(26, rows-2)
        x, y = (cols-w)//2, (rows-h)//2
        lw = min(34, max(20, (w-3)//2))
        return {
            "frame": (x,y,w,h),
            "field": (x+1,y+1,w-2,3),
            "list": (x+1,y+4,lw,h-6),
            "reader": (x+lw+2,y+4,w-lw-3,h-6),
        }

    def layout(self, name):
        return lambda c,r: self.geometry(c,r)[name]

    def update_results(self):
        self.results = search(self.game, self.query)
        self.index = self.top = 0
        self.article = None

    def handle(self, key):
        if key == "resize":
            return
        if self.focus == "search":
            if key == "esc":
                self.done = True
                tui.sfx("back")
            elif key == "enter":
                if self.results:
                    self.focus = "list"
                    self.index = self.top = 0
                    tui.sfx("select")
                else:
                    tui.sfx("error")
            elif key == "left":
                self.cursor = max(0, self.cursor-1)
            elif key == "right":
                self.cursor = min(len(self.query), self.cursor+1)
            elif key == "home":
                self.cursor = 0
            elif key == "end":
                self.cursor = len(self.query)
            elif key == "backspace" and self.cursor:
                self.query = self.query[:self.cursor-1] + self.query[self.cursor:]
                self.cursor -= 1
                self.update_results()
                tui.sfx("delete")
            elif key == "delete" and self.cursor < len(self.query):
                self.query = self.query[:self.cursor] + self.query[self.cursor+1:]
                self.update_results()
                tui.sfx("delete")
            elif len(key) == 1 and key.isprintable() and len(self.query) < 120:
                self.query = self.query[:self.cursor] + key + self.query[self.cursor:]
                self.cursor += 1
                self.update_results()
                tui.sfx("type")
            return
        if key == "esc":
            self.focus = "search"
            tui.sfx("back")
        elif key in ("up", "w", "down", "s"):
            if self.results:
                self.index = (self.index + (-1 if key in ("up", "w") else 1)) % len(self.results)
                tui.sfx("move")
        elif key == "enter" and self.results:
            self.article = self.results[self.index]
            tui.sfx("select")

    def draw_field(self, panel):
        color = "yellow" if self.focus == "search" else "gray"
        if panel.border_color != color:
            panel.border_color = color
            panel.redraw_frame()
        panel.clear_content()
        # The blinking underlined caret is a real TUI style, never a cursor
        # escape sequence embedded in content.
        width = panel.iw - 2
        offset = max(0, self.cursor - width + 1)
        text = self.query[offset:offset+width]
        panel.write(0, text, col=1, fg=None)
        if self.focus == "search" and int(time.monotonic()*2)%2 == 0:
            position = self.cursor-offset
            panel.write(0, text[position:position+1] or " ", col=1+position,
                        fg="yellow", underline=True)

    def draw_list(self, panel):
        panel.border_color = "yellow" if self.focus == "list" else "gray"
        panel.redraw_frame()
        panel.clear_content()
        if not self.results:
            panel.write(0, "No matches", fg="gray", align="center")
            return
        count = max(1, panel.ih)
        self.top = min(self.top, max(0, len(self.results)-count))
        if self.index < self.top:
            self.top = self.index
        if self.index >= self.top+count:
            self.top = self.index-count+1
        for r, entry in enumerate(self.results[self.top:self.top+count]):
            selected = self.focus == "list" and self.top+r == self.index
            text = ("> " if selected else "  ") + entry.name
            panel.write(r, text.ljust(panel.iw) if selected else text,
                        fg="black" if selected else None,
                        bg="yellow" if selected else None)
        if self.top > 0:
            panel.put(panel.w-1, 1, "\u001e", "yellow")
        if self.top+count < len(self.results):
            panel.put(panel.w-1, panel.h-2, "\u001f", "yellow")

    def draw_reader(self, panel):
        title = self.article.name if self.article else "Entry"
        if panel.title != title:
            panel.set_title(title)
        panel.clear_content()
        if self.article and self.article.body:
            panel.text(self.article.body)

    def draw_frame(self, panel):
        hint = ("Enter: results   Esc: close" if self.focus == "search"
                else "Up/Down: select   Enter: read   Esc: search")
        panel.write(panel.ih-1, " "*panel.iw)
        panel.write(panel.ih-1, hint, fg="gray", align="center")

    def draw(self):
        self.draw_frame(self.frame)
        self.draw_field(self.field)
        self.draw_list(self.list)
        self.draw_reader(self.reader)

    def blink(self, now):
        stamp = int(now*2)%2
        if self.focus != "search" or stamp == getattr(self, "_blink_stamp", None):
            return False
        self._blink_stamp = stamp
        self.draw_field(self.field)
        return True

    def run(self):
        scr = self.screen
        try:
            self.frame = tui.Panel(scr,0,0,1,1,title=self.title,border="double",
                                   border_color="yellow",layout=self.layout("frame"),
                                   on_draw=self.draw_frame)
            self.frame.dim_below = True
            self.field = tui.Panel(scr,0,0,1,1,title="Search",border="round",
                                   border_color="yellow",layout=self.layout("field"),
                                   on_draw=self.draw_field)
            self.list = tui.Panel(scr,0,0,1,1,title="Results",border="round",
                                  layout=self.layout("list"),on_draw=self.draw_list)
            self.reader = tui.Panel(scr,0,0,1,1,title="Entry",border="round",
                                    layout=self.layout("reader"),on_draw=self.draw_reader)
            self.field.add_ticker(self.blink)
            while not self.done:
                with scr.lock:
                    self.draw()
                    scr.render()
                self.handle(tui.read_key())
        finally:
            with scr.lock:
                for panel in (self.reader,self.list,self.field,self.frame):
                    if panel:
                        panel.close()
                scr.invalidate()
                scr.render()


def run(screen, game):
    HelpScreen(screen, game).run()
