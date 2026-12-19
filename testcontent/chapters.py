"""
chapters.py - [TEST] F1: the chapter selector (owner, 2026-12-19).

Pick a main quest; the run is rebuilt as a fresh game (same world seed,
same starting weapon) with every main quest before it finished the F8 way
(each step's skip=, so the state is what playing them leaves). The chosen
quest then starts as it would in play, with its own opening talk. The
last entry skips the whole story (free roam).

The current run is REPLACED (the save is overwritten), after a confirm.
Works on the main screen and in a city.
"""

from unittest.mock import patch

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


def menu(screen):
    gm = _gm["module"]
    tui = gm.tui
    g = screen.game
    ids = chain(g)
    picked = []

    def pick(qid):
        def run():
            picked.append(qid)
            return -1
        return run

    opts = []
    for i, qid in enumerate(ids, 1):
        q = g.quests[qid]
        state = {"done": "done", "active": "in progress"}.get(q.state, "")
        opts.append(tui.Option(f"{i}. {q.title}", pick(qid),
                               desc=q.desc or q.title,
                               details=(f"Now: {state}.\n\n" if state else "")
                               + "Start a fresh run here: every main quest before "
                                 "it is finished as if played (F8)."))
    opts.append(tui.Option(f"{len(ids) + 1}. Free roam", pick(None),
                           desc="After the last main quest.",
                           details="Every main quest finished as if played (F8)."))
    opts.append(tui.Option("Back", lambda: -1, desc="Never mind."))
    w, h = 34, len(opts) + 2
    tui.Menu(screen.scr, 6, 4, w, h, opts, title="Chapters (F1)", border_color="magenta",
             layout=lambda c, r: ((c - w) // 2, max(0, (r - h) // 2), w, h),
             desc_panel=screen.info).run()
    if not picked:
        return False
    qid = picked[0]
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
                "F1: chapters"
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
