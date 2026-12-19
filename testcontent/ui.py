"""
ui.py - [TEST] the UI pass across every screen (owner, 2026-12-19:
"improve every UI aspect across everything. be affordant across all
screens. make good use of space. separate concerns. draw attention to
whats important and ensure everytime i know where the cursor is. make
information grouped").

Part 1, for every menu in the game (tui.Menu and everything built on it):
  - Focus: the menu that has the keys gets a heavy, bright border and a
    "▶" before its title. A menu that opened another one (it's still on
    screen, waiting) goes quiet: thin gray border and a gray cursor bar,
    so only one bright cursor is ever on screen.
  - Key hints: a line on the bottom edge of the frame says which keys do
    what in the menu that has the keys.
  - Disabled options: picking one says why (its desc) instead of only
    beeping.
"""

import tui
from tui import menus as M

_orig = {}
_stack = []                 # menus running, innermost last
_hints = {"layer": None}

FOCUS_BORDER = "heavy"
QUIET_BORDER = "#555555"
QUIET_BAR = "#3c3c3c"


# ================================================================ focus
def _focused(menu):
    return bool(_stack) and _stack[-1] is menu


def _style(menu, focus):
    """Bright (has the keys) or quiet (waiting under another menu)."""
    if not getattr(menu, "border", None):
        return
    if not hasattr(menu, "_ui_base"):
        menu._ui_base = (menu.border, menu.border_color, menu.title)
    border, color, title = menu._ui_base
    if focus:
        menu.border, menu.border_color = FOCUS_BORDER, color or "white"
        menu.title = f"▶ {title}" if title else "▶"
    else:
        menu.border, menu.border_color, menu.title = border, QUIET_BORDER, title
    try:
        menu.redraw_frame()
        menu.draw()
    except Exception:
        pass


def _restore(menu):
    base = getattr(menu, "_ui_base", None)
    if base:
        menu.border, menu.border_color, menu.title = base


def draw_list(self):
    """A menu that isn't the one with the keys shows a quiet cursor."""
    if _focused(self) and _hints.get("err"):
        if _hints.get("keep", 0) > 0:
            _hints["keep"] -= 1
        else:
            _hints["err"] = None
            _show_hints(self)
    if self in _stack and not _focused(self):
        saved = (self.hl_fg, self.hl_bg)
        self.hl_fg, self.hl_bg = "#aaaaaa", QUIET_BAR
        try:
            return _orig["draw_list"](self)
        finally:
            self.hl_fg, self.hl_bg = saved
    return _orig["draw_list"](self)


def run(self):
    if _stack:
        _style(_stack[-1], False)
    _stack.append(self)
    _style(self, True)
    _show_hints(self)
    try:
        return _orig["run"](self)
    finally:
        if self in _stack:
            _stack.remove(self)
        _restore(self)
        if _stack:
            _style(_stack[-1], True)
            _show_hints(_stack[-1])
        else:
            _hide_hints()


# ================================================================ key hints
def hints_for(menu):
    parts = ["↑↓ move", "Enter choose"]
    if isinstance(menu, M.TabbedMenu) and len(getattr(menu, "tabs", ())) > 1:
        parts.append("◄► tabs")
    elif isinstance(menu, M.HMenu):
        parts[0] = "◄► move"
    if getattr(menu, "escape_returns", -1) is not None:
        parts.append("Esc back")
    extra = getattr(menu, "ui_hints", None)
    if extra:
        parts.extend(extra)
    return "   ".join(parts)


def _frame(screen):
    """The dashboard frame's (x, y, w, h), as GameScreen centres it."""
    cols, rows = screen.size()
    gm = _hints.get("module")
    S = getattr(gm, "GameScreen", None) if gm else None
    fw = min(cols, getattr(S, "MAX_W", cols))
    fh = min(rows, getattr(S, "MAX_H", rows))
    return (cols - fw) // 2, (rows - fh) // 2, fw, fh


def _show_text(screen, text, error=False):
    layer = _hints["layer"]
    if layer is not None and _hints.get("screen") is not None:
        _hints["screen"].remove(layer)
    fx, fy, fw, fh = _frame(screen)
    text = f" {text} "[:max(0, fw - 4)]
    layer = tui.core.Layer(fx, fy + fh - 1, fw, 1)
    layer.put(max(1, (fw - len(text)) // 2), 0, text,
              fg="#ff6b6b" if error else "#9a9a9a", bold=error)
    screen.add(layer, 10 ** 5)
    _hints["layer"], _hints["screen"] = layer, screen


PANEL_HINTS = {
    "MapPanel": "Arrows: pick a patch   Enter: go there   Esc: back",
    "MapBrowser": "Arrows: look around   Enter: choose   Esc: back",
    "SkillWebView": "Arrows: move   Enter: zoom in / learn   Esc: back",
    "SkillPanel": "↑↓ pick a skill   Enter: use it   Esc: back",
}


def _panel_run(orig):
    """Hints for screens with their own key loop (maps, skill webs)."""
    def run(self, *a, **kw):
        screen = getattr(self, "screen", None) or getattr(self, "scr", None)
        text = PANEL_HINTS.get(type(self).__name__)
        if screen is None or text is None:
            return orig(self, *a, **kw)
        _show_text(screen, text)
        try:
            return orig(self, *a, **kw)
        finally:
            if _stack:
                _show_hints(_stack[-1])
            else:
                _hide_hints()
    return run


def _show_hints(menu, error=None):
    screen = menu.screen
    layer = _hints["layer"]
    if layer is not None:
        screen.remove(layer)
    fx, fy, fw, fh = _frame(screen)
    text = f" ✗ {error} " if error else f" {hints_for(menu)} "
    text = text[:max(0, fw - 4)]
    layer = tui.core.Layer(fx, fy + fh - 1, fw, 1)
    x = max(1, (fw - len(text)) // 2)
    layer.put(x, 0, text, fg="#ff6b6b" if error else "#9a9a9a", bold=bool(error))
    screen.add(layer, 10 ** 5)
    _hints["layer"], _hints["screen"] = layer, screen


def _hide_hints():
    layer, screen = _hints["layer"], _hints.get("screen")
    if layer is not None and screen is not None:
        screen.remove(layer)
    _hints["layer"] = None


def _close(self):
    """Take the hint line away with the last menu."""
    out = _orig["_close"](self)
    if not [m for m in _stack if m is not self]:
        _hide_hints()
    return out


# ================================================================ disabled options say why
def menu_error_reason(self):
    """Shown in red on the hint line until the next key."""
    opt = self.selected
    if opt is not None and opt.selectable and not opt.enabled:
        why = opt.desc or "Not available right now."
        _hints["err"], _hints["keep"] = why, 1
        _show_hints(self, why)


# ================================================================ party cards
# The main screen's Clest and Pine panels: grouped, top-aligned, and the
# things that need doing stand out (points to spend, a level ready, low HP).
HEAD = "#5f5f5f"


def _head(p, row, name):
    p.write(row, f"─ {name} " + "─" * max(0, p.iw - len(name) - 3), fg=HEAD)
    return row + 1


def _gauge(p, row, label, now, most, fg):
    frac = now / max(1, most)
    if label == "HP":
        fg = "green" if frac > 0.5 else "yellow" if frac > 0.25 else "red"
    p.write(row, label, fg=fg, bold=True)
    val = f"{now}/{most}"
    p.write(row, val, fg="red" if label == "HP" and frac <= 0.25 else "white",
            col=max(0, p.iw - len(val)))
    p.bar(row + 1, now, most, fg=fg, show_value=False, col=0, width=p.iw)
    return row + 2


def _lines(p, row, items, gap=2):
    """Write (text, colour) pieces, wrapping onto new rows."""
    col = 0
    for text, color in items:
        if col and col + len(text) > p.iw:
            row, col = row + 1, 0
        if row >= p.ih:
            return row
        p.write(row, text[:p.iw], fg=color, col=col)
        col += len(text) + gap
    return row + 1 if col else row


def draw_member(self, p, who):
    p.clear_content()
    p.bars = []
    if p.iw < 14 or p.ih < 6:
        return _orig["draw_member"](self, p, who)
    g = self.game
    rows = []                                   # (fn) drawn in order while room

    row = 0
    clest = who is g.clest
    if clest:
        weapon = g.equipment.get("Clest", {}).get("Weapon") or "bare hands"
        p.write(row, f"Seeker · {weapon}"[:p.iw], fg="gray", align="center")
    else:
        p.write(row, f"Keeper · Level {who.level}"[:p.iw], fg="gray", align="center")
    row += 1
    row = _head(p, row, "Vitals")
    for stat, (now, most) in who.stats.items():
        if row + 1 >= p.ih:
            return
        row = _gauge(p, row, stat, now, most,
                     {"HP": "green", "SP": "yellow", "MP": "cyan"}.get(stat, "white"))
    tags = g.buff_tags(who.name)
    if tags and row + 1 < p.ih:
        row = _head(p, row, "Buffs")
        row = _lines(p, row, [(t, "green") for t in tags])
    if clest:
        if row + 2 < p.ih:
            row = _head(p, row, "Build")
            a = who.attrs
            row = _lines(p, row, [(f"{k} {a[k]}", "white") for k in a], gap=3)
            todo = []
            if who.points:
                todo.append((f"! {who.points} point{'s' * (who.points > 1)} to spend",
                             "yellow"))
            try:
                sp = who.skill_points
            except Exception:
                sp = 0
            if sp:
                todo.append((f"! {sp} skill point{'s' * (sp > 1)} to learn", "yellow"))
            for text, color in todo:
                if row < p.ih:
                    p.write(row, text[:p.iw], fg=color, bold=True)
                    row += 1
        if row + 1 < p.ih:
            row = _head(p, row, "Fighting")
            row = _lines(p, row, [(f"ATK {who.atk:g}", "white"), (f"DEF {who.defense:g}", "white"),
                                  (f"SPD {round(who.spd, 1):g}", "white")], gap=3)
            if row < p.ih:
                p.write(row, f"Skills {len(who.equipped())}/{who.skill_slots()} equipped"[:p.iw],
                        fg="gray")
                row += 1
    else:
        import lotus
        if row + 2 < p.ih:
            row = _head(p, row, "Growth")
            xp = lotus.state(g)["xp"]
            need = lotus.xp_to_next(who.level)
            ready = xp >= need
            p.write(row, "XP", fg="magenta", bold=True)
            val = f"{xp:g}/{need}"
            p.write(row, val, fg="yellow" if ready else "white", col=max(0, p.iw - len(val)))
            p.bar(row + 1, min(xp, need), need, fg="magenta", show_value=False, col=0, width=p.iw)
            row += 2
            if ready and row < p.ih:
                p.write(row, "! Ready: feed at a Lotus"[:p.iw], fg="yellow", bold=True)
                row += 1
            try:
                from testcontent import feel
                nxt = feel.next_unlock(who.level)
            except Exception:
                nxt = None
            if nxt and row < p.ih:
                p.write(row, f"Lv {nxt[0]}: {nxt[1]}"[:p.iw], fg="gray")
                row += 1
        if row + 1 < p.ih:
            row = _head(p, row, f"Spells {len(who.spells)}/{who.spell_capacity}")
            row = _lines(p, row, [(f"<{s}>", "cyan") for s in who.spells] or
                         [("none yet", "gray")])
    del rows


# ================================================================ install
_installed = False


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    _hints["module"] = game_module
    _orig.update(draw_list=M.Menu.draw_list, run=M.Menu.run, _close=M.Menu._close)
    M.Menu.draw_list = draw_list
    M.Menu.run = run
    M.Menu._close = _close
    # a disabled option, picked: say why (wraps the "error" beep)
    orig_sfx = M._sfx

    def sfx(name, *a, **kw):
        if name == "error" and _stack:
            menu_error_reason(_stack[-1])
        return orig_sfx(name, *a, **kw)
    M._sfx = sfx
    import worldmap
    import skillweb
    import skill_panel
    for cls in (worldmap.MapPanel, worldmap.MapBrowser, skillweb.SkillWebView,
                skill_panel.SkillPanel):
        if "run" in cls.__dict__:
            cls.run = _panel_run(cls.__dict__["run"])
    _lazy(game_module)


def _lazy(game_module):
    """GameScreen is defined after install runs: patch it with the first
    QuestLog (like the other parts)."""
    if game_module is None:
        return
    import quests as questlib
    orig = questlib.QuestLog.__init__

    def __init__(self, *a, **kw):
        S = getattr(game_module, "GameScreen", None)
        if S is not None and not S.__dict__.get("_ui"):
            S._ui = True
            _orig["draw_member"] = S.draw_member
            S.draw_member = draw_member
        orig(self, *a, **kw)
    questlib.QuestLog.__init__ = __init__
