"""
chapters.py - [TEST] F1: cheat console (owner, 2026-12-19).

Pick a main quest; the run is rebuilt as a fresh game (same world seed,
same starting weapon) with every main quest before it finished the F8 way
(each step's skip=, so the state is what playing them leaves). The chosen
quest then starts as it would in play, with its own opening talk. The
last entry skips the whole story (free roam).

The current run is REPLACED (the save is overwritten), after a confirm.
Works on the main screen and in a city.
"""

from unittest.mock import patch

import tui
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
    title = "Cheat Console (F1)"

    def __init__(self, screen, game):
        super().__init__(screen, game)
        self.ids = chain(game) + [None]
        self.chapters = [Entry(f"{i}. {game.quests[q].title if q else 'Free roam'}")
                         for i, q in enumerate(self.ids, 1)]
        self.items = [Entry(name) for name in sorted(_gm["module"].ITEMS, key=str.casefold)]
        self.results = self.chapters
        self.focus = "list"
        self.granting = False
        self.chapter_index = 0
        self.picked = False
        self.message = ""

    def update_results(self):
        self.results = search(self.game, self.query, self.items)
        self.index = self.top = 0

    def handle(self, key):
        if key == "resize":
            return
        self.message = ""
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
        hint = ("Enter: jump   Esc: close" if not self.granting else
                "Enter: results   Esc: close" if self.focus == "search" else
                "Up/Down: select   Enter: add 1   Esc: search")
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

    def draw_reader(self, panel):
        panel.clear_content()
        if not self.results:
            panel.set_title("Item")
            return
        name = self.results[self.index].name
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
                "F1: cheat console"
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
