"""
chapters.py - [TEST] Cheat console (owner, 2026-12-19).

Pick a main quest; the run is rebuilt as a fresh game (same world seed,
same starting weapon) with every main quest before it finished via quest skipping
(each step's skip=, so the state is what playing them leaves). The chosen
quest then starts as it would in play, with its own opening talk. The
last entry skips the whole story (free roam).

The current run is REPLACED (the save is overwritten), after a confirm.
Works on the main screen and in a city.
"""

from unittest.mock import patch

import tui
from items import cheats
from help_screen import Entry, HelpScreen, search

_gm = {"module": None, "screen": None}


class _Jump(Exception):
    """Raised out of the menus to restart the GameScreen on the new run."""


def chain(game):
    """Main quest ids in story order (the test build's gate included)."""
    gm = _gm["module"]
    out, qid, seen = [], gm.story.FIRST_QUEST, set()
    while qid and qid not in seen and qid in game.quests.quests:
        out.append(qid)
        seen.add(qid)
        qid = game.quests[qid].next
    return out


def build(seed, weapon, target):
    """A fresh Game with every main quest before `target` done (None:
    all of them). `target` is left for the GameScreen to start."""
    gm = _gm["module"]
    tui = gm.tui
    g = gm.Game(seed, weapon=weapon)
    ids = chain(g)
    if target == ids[0]:
        return g                         # chapter 1: a plain new game
    g.started = True
    quiet = [patch.object(tui, name) for name in ("sfx", "toast", "report", "notify")]
    for p in quiet:
        p.start()
    try:
        g.quests.start(ids[0], g)
        while True:
            active = [q for q in g.quests.active() if q.id in ids]
            if not active:
                break
            q = g.quests.skip(active[0].id, g)
            g.quests.heard(q.title, q.convo)
            if not q.next or q.next == target:
                break
            g.quests.start(q.next, g)
    finally:
        for p in quiet:
            p.stop()
    return g


def jump(screen, target):
    """Rebuild the run at `target` and restart the screen on it."""
    old = screen.game
    new = build(old.world.seed, getattr(old, "starting_weapon", None)
                or _gm["module"].STARTING_WEAPON, target)
    # the GameScreen, the city and main()'s audio all hold the old Game
    # object: give it the new run's state (one shared __dict__, so the new
    # fighters' and mods' references to their Game stay right too)
    old.__dict__ = new.__dict__
    old._autosave = screen.autosave
    old._bag_overflow = screen.bag_overflow
    old.save_now()
    raise _Jump()


class CheatConsole(HelpScreen):
    title = "Cheat Console"

    def __init__(self, screen, game):
        super().__init__(screen, game)
        self.ids = chain(game) + [None]
        self.chapters = [Entry(f"{i}. {game.quests[q].title if q else 'Free roam'}")
                         for i, q in enumerate(self.ids, 1)]
        self.items = [Entry(name) for name in cheats.ITEMS]
        self.items.extend(Entry(name) for name in sorted(_gm["module"].ITEMS, key=str.casefold)
                          if name not in cheats.BAG)
        self.destinations = None
        self.results = self.chapters
        self.focus = "list"
        self.granting = False
        self.chapter_index = 0
        self.picked = False
        self.message = ""

    def update_results(self):
        entries = self.items if self.destinations is None else self.destinations
        self.results = search(self.game, self.query, entries)
        self.index = self.top = 0

    def choose_destination(self, title, choices):
        self.destination_title = title
        self.choices = choices
        self.destinations = [Entry(name) for name in choices]
        self.query, self.cursor, self.focus = "", 0, "list"
        self.update_results()

    def use_cheat(self, name):
        g = self.game
        if name == cheats.LEVEL:
            g.bag.add(name, force=True)
            g.save_now()
            self.message = f"Added 1 {name}"
            return
        self.item_state = self.query, self.cursor, self.index, self.top
        if name == cheats.LOTUS:
            choices = cheats.revealed_lotuses(g.world)
            if choices:
                self.choose_destination("Revealed Lotuses", choices)
            else:
                self.message = "No Lotuses revealed yet."
        else:
            self.choose_destination("Wild areas", {n: n for n in sorted(g.world.rules)})

    def handle_destination(self, key):
        if key == "esc":
            self.destinations = None
            self.query, self.cursor, index, top = self.item_state
            self.update_results()
            self.index, self.top, self.focus = index, top, "list"
            tui.sfx("back")
        elif key == "enter" and self.focus == "list" and self.results:
            choice = self.choices[self.results[self.index].name]
            tui.sfx("select")
            if isinstance(choice, str):
                self.choose_destination(choice, cheats.tiles(self.game.world.get(choice)))
            else:
                self.game.go_to_patch(*choice)
                self.game.save_now()
                raise _Jump()
        else:
            if self.focus == "list" and len(key) == 1 and key.isprintable():
                self.focus = "search"
            super().handle(key)

    def handle(self, key):
        if key == "resize":
            return
        self.message = ""
        if self.destinations is not None:
            return self.handle_destination(key)
        if key == "tab" or (self.focus == "list" and key in ("left", "right")):
            self.granting = not self.granting
            if self.granting:
                self.chapter_index = self.index
                self.focus = "search"
                self.update_results()
            else:
                self.results = self.chapters
                self.focus = "list"
                self.index, self.top = self.chapter_index, 0
            tui.sfx("tab")
        elif key == "esc" and not self.granting:
            self.done = True
            tui.sfx("back")
        elif key == "enter" and self.focus == "list" and self.results:
            if self.granting:
                name = self.results[self.index].name
                if name in cheats.ITEMS:
                    self.use_cheat(name)
                else:
                    self.game.bag.add(name, force=True)
                    self.game.save_now()
                    self.message = f"Added 1 {name}"
            else:
                self.picked = self.done = True
            tui.sfx("select")
        else:
            super().handle(key)

    def draw_frame(self, panel):
        self.draw_tabs(panel)
        panel.write(panel.ih-1, " " * panel.iw)
        if self.destinations is not None:
            panel.write(panel.ih-1, "Type to filter   Arrows: move   Enter: select   Esc: cancel",
                        align="center", fg="gray")
            return
        hint = ("Enter: jump   Esc: close" if not self.granting else
                "Enter: results   Esc: close" if self.focus == "search" else
                "Up/Down: select   Enter: add/use   Esc: search")
        panel.write(panel.ih-1, ("Tab: switch   " + hint).center(panel.iw), fg="gray")

    def draw_field(self, panel):
        if self.granting:
            panel.set_title("Search")
            super().draw_field(panel)
        else:
            panel.set_title("Story")
            panel.border_color = "gray"
            panel.redraw_frame()
            panel.clear_content()
            panel.write(0, "Choose a starting chapter or free roam.", align="center")
    def draw_tabs(self, panel):
        tabs = " [ Chapters ]    Items " if not self.granting else " Chapters    [ Items ] "
        panel.set_title(f"{self.title}  |  {tabs}")

    def draw_list(self, panel):
        super().draw_list(panel)
        if self.granting and self.destinations is None:
            for row, entry in enumerate(self.results[self.top:self.top + panel.ih]):
                if entry.name in cheats.ITEMS:
                    selected = self.focus == "list" and self.top + row == self.index
                    text = ("> " if selected else "  ") + entry.name
                    panel.write(row, text.ljust(panel.iw), fg="black" if selected else "red",
                                bg="red" if selected else None)

    def draw_reader(self, panel):
        panel.clear_content()
        if not self.results:
            panel.set_title("Item")
            return
        name = self.results[self.index].name
        if self.destinations is not None:
            panel.set_title(self.destination_title)
            panel.text(name + "\n\n" + ("Enter to choose a tile." if isinstance(self.choices[name], str)
                                       else "Enter to teleport here."))
            return
        if self.granting and name in cheats.ITEMS:
            kind, color, desc = cheats.ITEMS[name]
            panel.set_title("Item")
            panel.write(0, name, fg=color)
            panel.write(1, kind, fg=color)
            panel.text(desc, start_row=4)
            panel.write(panel.ih-1, self.message, fg="green")
            return
        if self.granting:
            kind, rarity, desc = _gm["module"].ITEMS[name]
            panel.set_title("Item")
            panel.write(0, name, fg=tui.rarity_color(rarity))
            panel.write(1, f"{kind} / {rarity}", fg="gray")
            panel.write(2, f"In bag: {self.game.bag.count(name)}", align="right")
            panel.text(desc, start_row=4)
            panel.write(panel.ih-1, self.message.ljust(panel.iw), fg="green")
        else:
            panel.set_title("Chapter")
            qid = self.ids[self.index]
            q = self.game.quests[qid] if qid else None
            detail = (q.desc or q.title) if q else "All main quests completed."
            state = {"done": "Done", "active": "In progress"}.get(q.state, "") if q else ""
            panel.text(f"{name}  {state}\n\n{detail}\n\nStarts a fresh run with all "
                       "earlier chapters completed. Replaces your save after confirmation.")


def menu(screen):
    g = screen.game
    console = CheatConsole(screen.scr, g)
    console.run()
    if not console.picked:
        return False
    qid = console.ids[console.index]
    name = g.quests[qid].title if qid else "Free roam"
    if not tui.confirm(screen.scr, f"Jump to {name}? The current run is "
                                   "replaced (the save is overwritten)."):
        return False
    jump(screen, qid)


# ---------------------------------------------------------------- hooks

def _hotkey(orig):
    def hotkey(self, k, menu_):
        if k == "f1":
            menu(self)
            return True
        return orig(self, k, menu_)
    return hotkey


def _run(orig):
    def run(self):
        _gm["screen"] = self
        try:
            return orig(self)
        except _Jump:
            scr = self.scr
            with scr.lock:
                scr.layers.clear()
                scr.invalidate()
            return _gm["module"].GameScreen(scr, self.game).run()
    return run


def _city_run(orig):
    def run(scr, game, *a, **kw):
        keys = dict(kw.get("hotkeys") or {})
        if _gm["screen"] is not None:
            screen = _gm["screen"]

            def chapters(game_):
                "Cheat console"
                menu(screen)
            keys["f1"] = chapters
        kw["hotkeys"] = keys
        return orig(scr, game, *a, **kw)
    return run


_installed = False


def install(game_module=None):
    """Hooks GameScreen once testing.py has defined it (lazily, like the
    other parts: the first QuestLog)."""
    global _installed
    if _installed or game_module is None:
        return
    _installed = True
    _gm["module"] = game_module
    import city
    import quests as questlib
    city.run = _city_run(city.run)
    orig = questlib.QuestLog.__init__

    def __init__(self, *a, **kw):
        S = getattr(game_module, "GameScreen", None)
        if S is not None and not S.__dict__.get("_chapters"):
            S._chapters = True
            S.hotkey = _hotkey(S.hotkey)
            S.run = _run(S.run)
        orig(self, *a, **kw)
    questlib.QuestLog.__init__ = __init__
