"""
ui.py - [TEST] the UI pass across every screen (owner, 2026-12-19:
"improve every UI aspect across everything. be affordant across all
screens. make good use of space. separate concerns. draw attention to
whats important and ensure everytime i know where the cursor is. make
information grouped").

Part 1, for every menu in the game (tui.Menu and everything built on it):
  - Focus: the menu that has the keys gets a heavy, bright border and a
    ">" before its title. A menu that opened another one (it's still on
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
        menu.title = f"> {title}" if title else ">"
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


def draw_tabs(self):
    """Keep the selected category visible even with a full bag at 80 columns."""
    _orig["tabs"](self)
    if sum(len(t.name) + 3 for t in self.tabs) - 1 <= self.iw:
        return
    self.write(0, " " * self.iw)
    label = f"< {self.current.name} >"
    self.write(0, label, col=max(0, (self.iw - len(label)) // 2),
               fg=self.hl_fg, bg=self.hl_bg if _focused(self) else QUIET_BAR)


def hide_declaration_menus(view):
    # A committed battle choice is closing every level of its menu.
    # Hide them together before any nested Menu._close() renders.
    for menu in _stack:
        if getattr(menu, "view", None) is view:
            menu.visible = False
    _hide_hints()


def run(self):
    if getattr(self, "marker", None) == "\u203a":
        self.marker = ">"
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
        if _stack and _stack[-1].visible:
            _style(_stack[-1], True)
            _show_hints(_stack[-1])
        else:
            _hide_hints()


# ================================================================ key hints
def hints_for(menu):
    title = getattr(menu, "_ui_base", (None, None, menu.title))[2] or ""
    action = {"Recipes": "select recipe", "Offers": "select offer",
              "Services": "open service", "Camp": "choose activity",
              "Pine": "manage supplies", "Journal": "read", "Learned": "select skill",
              "Materials": "select material"}.get(title, "choose")
    if title.startswith("Bag "):
        action = "select item"
    parts = ["Up/Down move", "Enter " + action]
    if isinstance(menu, M.TabbedMenu) and len(getattr(menu, "tabs", ())) > 1:
        parts.append("Left/Right tabs")
    elif isinstance(menu, M.HMenu):
        parts[0] = "Left/Right move"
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


def _show_text(screen, text, error=False, full=False):
    """full: the screen fills the whole window, not just the dashboard."""
    layer = _hints["layer"]
    if layer is not None and _hints.get("screen") is not None:
        _hints["screen"].remove(layer)
    fx, fy, fw, fh = (0, 0, *screen.size()) if full else _frame(screen)
    text = f" {text} "[:max(0, fw - 4)]
    layer = tui.core.Layer(fx, fy + fh - 1, fw, 1)
    layer.put(max(1, (fw - len(text)) // 2), 0, text,
              fg="#ff6b6b" if error else "#9a9a9a", bold=error)
    screen.add(layer, 10 ** 5)
    _hints["layer"], _hints["screen"] = layer, screen


PANEL_HINTS = {
    "MapPanel": "Arrows: pick a patch   Enter: go there   Esc: back",
    "MapBrowser": "Arrows: look around   Esc: back",
    "SkillWebView": "Arrows: move   Enter: zoom in / learn   Esc: back",
    "SkillPanel": "Up/Down move   1-9/0 seek   Enter use   Esc back   F speed",
    "StatusScreen": "Arrows move   Right edge: next tab   Esc back",
}


def _panel_run(orig):
    """Hints for screens with their own key loop (maps, skill webs)."""
    def run(self, *a, **kw):
        screen = getattr(self, "screen", None) or getattr(self, "scr", None)
        text = PANEL_HINTS.get(type(self).__name__)
        if screen is None or text is None:
            return orig(self, *a, **kw)
        _show_text(screen, text, full=type(self).__name__ == "SkillWebView")
        try:
            return orig(self, *a, **kw)
        finally:
            if _stack and _stack[-1].visible:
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
    text = f" ! {error} " if error else f" {hints_for(menu)} "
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
        if not getattr(self, "show_error_hint", True):
            return
        why = " ".join((opt.desc or "Not available right now.").splitlines())
        _hints["err"], _hints["keep"] = why, 1
        _show_hints(self, why)


# ================================================================ party cards
# The main screen's Clest and Pine panels: grouped, top-aligned, and the
# things that need doing stand out (points to spend, a level ready, low HP).
MUTED = "#ababab"


def draw_member(self, p, who):
    """A common gauge block, then a fixed stat grid or a spell list."""
    import lotus
    from testcontent import feel
    p.clear_content()
    p.bars = []
    if p.iw < 12 or p.ih < 7:
        return _orig["draw_member"](self, p, who)
    g = self.game
    clest = who is g.clest
    pad = int(p.iw >= 18)
    width = p.iw - pad * 2
    tags = g.buff_tags(who.name)
    notices = []
    if clest:
        subtitle = g.equipment.get("Clest", {}).get("Weapon") or "Bare hands"
        if who.points:
            notices.append(f"{who.points} point{'s' if who.points != 1 else ''} to spend")
        if getattr(who, "skill_points", 0):
            n = who.skill_points
            notices.append(f"{n} skill point{'s' if n != 1 else ''}")
    else:
        subtitle = f"Level {who.level}"
        xp, need = lotus.state(g)["xp"], lotus.xp_to_next(who.level)
        if xp >= need:
            notices.append("Level up at Lotus")
    p.write(0, subtitle if len(subtitle) <= width else subtitle[:width-3] + "...",
            fg=MUTED, align="center")

    def pair(row, key, value, color=MUTED, left=0, span=width):
        # Keep labels neutral even when the keyword highlighter knows the stat.
        p.put(p.ix + pad + left, p.ix + row, key, color, p.bg)
        p.write(row, value, col=pad + left + span - len(value), fg="white")

    def gauge(row, key, now, most, color):
        pair(row, key, f"{now:g}/{most:g}", color)
        p.bar(row + 1, min(now, most), most, fg=color, show_value=False,
              col=pad, width=width)
        return row + 2

    full = width >= 19 and p.ih >= 13
    if clest and len(notices) == 2 and (not full or p.ih < 14):
        notices = [f"Pts {who.points}  SPt {who.skill_points}" if width >= 14 else "Points ready"]
    spare = p.ih - 12 - len(notices) - bool(tags)
    row = 1 + int(full and spare >= 2)
    for key, (now, most) in who.stats.items():
        color = {"HP": "green", "SP": "yellow", "MP": "cyan"}.get(key, "white")
        if key == "HP" and now <= most / 2:
            color = "red" if now <= most / 4 else "yellow"
        row = gauge(row, key, now, most, color)
    if clest:
        slots = f"{len(who.equipped())}/{who.skill_slots()}"
        if full:
            row += int(spare >= 1)
            span = (width - 3) // 2
            right = width - span
            for x, title in ((0, "Build"), (right, "Fighting")):
                p.write(row, title, col=pad + x, fg="white", bold=True)
            row += 1
            for i, key in enumerate(("BRU", "DEX", "VIT", "TEN")):
                pair(row+i, key, str(who.attrs[key]), span=span)
            for i, (key, value) in enumerate((("ATK", who.atk), ("DEF", who.defense),
                                               ("SPD", round(who.spd, 1)))):
                pair(row+i, key, f"{value:g}", left=right, span=span)
            row += 4
            row += int(spare >= 3)
        pair(row, "Skills", slots)
        row += 1
    else:
        if full:
            row += int(spare >= 1)
            p.write(row, "Growth", col=pad, bold=True)
            row += 1
        row = gauge(row, "XP", xp, need, "magenta")
        nxt = feel.next_unlock(who.level)
        if full and nxt and not notices:
            for line in tui.wrap(f"Lv {nxt[0]}  {nxt[1]}", width):
                if row >= p.ih - 3 - bool(tags):
                    break
                p.write(row, line, col=pad, fg=MUTED)
                row += 1
    for message in notices:
        if row >= p.ih:
            break
        if len(message) > width:
            message = ("Points ready" if clest else "Level ready")
        p.write(row, message, col=pad, fg="yellow", bold=True)
        row += 1
    if tags and row < p.ih:
        text = "  ".join(tags)
        p.write(row, text if len(text) <= width else f"Buffs +{len(tags)}",
                col=pad, fg="green")
        row += 1
    if not clest and row < p.ih:
        equipped = who.equipped_spells()
        row += int(full and p.ih - row > len(equipped) + 1)
        pair(row, "Spells equipped", f"{len(equipped)}/{who.spell_slots()}", "white")
        row += 1
        for i, spell in enumerate(equipped):
            if row >= p.ih:
                break
            if row == p.ih - 1 and i + 1 < len(equipped):
                p.write(row, f"+{len(equipped)-i} more", col=pad, fg=MUTED)
                break
            p.put(p.ix + pad, p.ix + row, spell[:width], "cyan", p.bg)
            row += 1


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
    _orig["tabs"] = M.TabbedMenu.draw_tabs
    M.TabbedMenu.draw_tabs = draw_tabs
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
    import status_tabs
    for cls in (worldmap.MapPanel, worldmap.MapBrowser, skillweb.SkillWebView,
                skill_panel.SkillPanel, status_tabs.StatusScreen):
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
