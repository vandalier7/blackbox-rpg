"""
feel.py - [TEST] player-facing fun (owner, 2026-12-19): enemy intents,
notifications, bestiary and completion, next-unlock hints, less friction,
road surprises. Built in steps; each section says which.
"""

import combat
import battle_skills

from testcontent import enemies as E

_orig = {}


# ================================================== 1. ENEMY INTENTS
# Every enemy picks its next move ahead of time and the battle screen
# shows it ("Next: Dive"), so Defend, Brace, Ward, Sap and the throwables
# become real decisions. Emergency moves (weight 99: Burst, Rekindle,
# Enrage...) can still cut in when their condition comes true.
EMERGENCY_WEIGHT = 99


def _enemies(b):
    return list(getattr(b, "enemies", None) or [b.enemy])


def intent_name(b, e=None):
    e = e if e is not None else b.enemy
    k = getattr(e, "intent", None)
    if k is None:
        return None
    if k == "attack":
        return "Attack"
    if k == "rest":
        return "Rest"
    return E.SKILLS[k].name if k in E.SKILLS else str(k)


def plan(b):
    """Pick b.enemy's next move, and who it's aimed at (squads.py)."""
    _plan_move(b)
    from testcontent import squads
    squads.aim(b, b.enemy)


def _plan_move(b):
    """Pick b.enemy's next move now (as it would on its next turn)."""
    e = b.enemy
    if not e.alive or b.result is not None:
        e.intent = None
        return
    sp = e.stats.get("SP")
    saved = sp[0] if sp else None
    if sp:                                 # the round ends before its next turn
        sp[0] = min(sp[1], sp[0] + combat.SP_REGEN)
    st = E._state(b) if E._kit(e) else None
    try:
        if st is not None:
            st["turn"] += 1                # as on its next turn
            try:
                key = _orig["choose"](b)
            finally:
                st["turn"] -= 1
            if key is not None:
                e.intent = key
                return
        e.intent = "attack" if e.now("SP") >= combat.ENEMY_ATTACK_SP else "rest"
    finally:
        if sp:
            sp[0] = saved


def plan_all(b):
    from testcontent import squads
    for e in _enemies(b):
        with squads.focus(b, e):
            plan(b)


def choose(b):
    """enemies.choose: follow the shown intent when it still works."""
    forced = getattr(b, "_forced", "none")
    b._forced = "none"
    kit = [k for k in (E._kit(b.enemy) or ()) if E.usable(b, k)]
    urgent = [k for k in kit if E.SKILLS[k].weight >= EMERGENCY_WEIGHT]
    if urgent:
        return urgent[0]
    if forced in kit:
        return forced
    if forced in ("attack", "rest"):
        return None
    return _orig["choose"](b)


def enemy_turn(self):
    self._forced = getattr(self.enemy, "intent", None) or "none"
    try:
        return _orig["enemy_turn"](self)
    finally:
        self._forced = "none"
        plan(self)


def battle_init(self, *a, **kw):
    _orig["battle_init"](self, *a, **kw)
    plan_all(self)


def status_line(b, fighter, width=None):
    text = _orig["status_line"](b, fighter, width)
    if any(fighter is e for e in _enemies(b)):
        name = intent_name(b, fighter)
        if name:
            nxt = f"Next: {name}"
            if getattr(fighter, "intent_target", None) is b.pine:
                nxt += " -> Pine"
            joined = f"{nxt}  {text}" if text else nxt
            if width is None or len(joined) <= width:
                return joined
            return nxt if width is None or len(nxt) <= width else text
    return text


# ================================================== 5. NEXT UNLOCK
# The Lotus status box shows what Pine's next level milestone brings.
def next_unlock(level):
    """(level, text) of the next slot milestone above `level`, or None."""
    from testcontent import fatten as FAT
    gains = {}
    for lv in FAT.CLEST_SLOTS_AT:
        gains.setdefault(lv, []).append("Skill slot")
    for lv in FAT.PINE_SLOTS_AT:
        gains.setdefault(lv, []).append("Spell slot")
    ahead = sorted(lv for lv in gains if lv > level)
    if not ahead:
        return None
    return ahead[0], " + ".join(gains[ahead[0]])


def _status_panel(real_panel, game):
    """Pine's status box in the Lotus, with the next unlock on its free row."""
    class Status(real_panel):
        def clear_content(self):
            super().clear_content()
            nxt = next_unlock(game.pine.level)
            if nxt:
                text = f"Lv {nxt[0]}: {nxt[1]}"
                self.write(2, text[:max(0, self.iw)], fg="magenta")
    return Status


def lotus_panel(self, scr, *a, **kw):
    from testcontent import fatten as FAT
    ctx = FAT._crucible.get("ctx")
    if kw.get("title") == "Pine" and ctx:
        return _status_panel(self._real.Panel, ctx[1])(scr, *a, **kw)
    return self._real.Panel(scr, *a, **kw)


# ================================================== 6. LESS FRICTION
# Using something in the bag (eat, drink, equip, learn a rune...) used to
# close the bag. Now the bag opens again right where you were.
_bag = {"on": False, "acted": False, "tab": None, "index": 0}


def _wrap_fn(menu, fn):
    def run(*a, **kw):
        r = fn(*a, **kw)
        if r == -1:
            _bag.update(acted=True, tab=menu.current.name, index=menu.index)
        return r
    return run


def tabbed_init(self, screen, x, y, w, h, tabs, *a, **kw):
    _orig["tabbed_init"](self, screen, x, y, w, h, tabs, *a, **kw)
    if not _bag["on"]:
        return
    _bag["on"] = False                     # only the bag itself, not popups
    from .inventory import decorate
    for tab in self.tabs:
        for o in tab.options:
            decorate(_bag["screen"], o)
            if getattr(o, "fn", None):
                o.fn = _wrap_fn(self, o.fn)
    want = _bag.get("tab")
    if want:
        for i, tab in enumerate(self.tabs):
            if tab.name == want:
                tab.index = min(_bag["index"], max(0, len(tab.options) - 1))
                self.tab = i
                self.options, self.index = tab.options, tab.index
                break


def inventory(self, drop_only=False, incoming=None):
    if drop_only:
        return _orig["inventory"](self, drop_only, incoming)
    _bag.update(tab=None, index=0)
    while True:
        _bag.update(on=True, acted=False, screen=self)
        try:
            r = _orig["inventory"](self)
        finally:
            _bag.update(on=False, screen=None)
        if not _bag["acted"] or not self.game.clest.alive:
            return r


# ================================================================ install
_installed = False


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    # 1. intents
    _orig.update(choose=E.choose, enemy_turn=combat.Battle.enemy_turn,
                 battle_init=combat.Battle.__init__, status_line=battle_skills.status_line)
    E.choose = choose
    combat.Battle.enemy_turn = enemy_turn
    combat.Battle.__init__ = battle_init
    battle_skills.status_line = status_line
    # 5. next unlock (inside fatten's Lotus stand-in for tui)
    from testcontent import fatten as FAT
    FAT._LotusTui.Panel = lotus_panel
    # 6. less friction
    import tui
    _orig["tabbed_init"] = tui.TabbedMenu.__init__
    tui.TabbedMenu.__init__ = tabbed_init
    _lazy(game_module)


def _patch_screen(S):
    """GameScreen patches (testing.py defines it after install runs)."""
    _orig["inventory"] = S.inventory
    S.inventory = inventory
    original_window = S.member_window

    def member_window(self, who, color, preferred=None):
        if who is self.game.pine:
            from .inventory import pine_status
            return pine_status(self, preferred)
        return original_window(self, who, color)
    S.member_window = member_window


def _lazy(game_module):
    if game_module is None:
        return
    import quests as questlib
    orig = questlib.QuestLog.__init__

    def __init__(self, *a, **kw):
        S = getattr(game_module, "GameScreen", None)
        if S is not None and not S.__dict__.get("_feel"):
            S._feel = True
            _patch_screen(S)
        orig(self, *a, **kw)
    questlib.QuestLog.__init__ = __init__
