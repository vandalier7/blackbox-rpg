"""
attributes.py - the screen where Clest spends her attribute points.

    attributes.spend_screen(scr, game)

Pine's level-ups give Clest 3 points each (see lotus.py). Up/down pick an
attribute, left/right move points into it (nothing is spent until
Confirm), and the Info panel shows what the change does to her HP, SP,
speed and attack with the weapon she has equipped.

The numbers come from weapons.py / combat.Seeker.derived (the owner's
formulas in COMBAT_DESIGN.md). The attribute descriptions below are
PLACEHOLDER text.
"""

import tui
import weapons

# attribute -> (name, what it does). PLACEHOLDER wording.
TEXT = {
    "BRU": ("Brutality", "PLACEHOLDER. Raw force. Feeds the damage of most "
                         "weapons."),
    "DEX": ("Dexterity", "PLACEHOLDER. Precision and quickness. Feeds "
                         "accuracy, base speed and some weapons' damage."),
    "VIT": ("Vitality", "PLACEHOLDER. Toughness.\nMax HP = 50 + VIT x 5."),
    "TEN": ("Tenacity", "PLACEHOLDER. Staying power.\nMax SP = 50 + TEN x 5."),
}


class _AttrOption(tui.Option):
    """One attribute row: name on the left, value (and pending change) on
    the right."""

    def __init__(self, key, pending, base):
        super().__init__(TEXT[key][0], desc=TEXT[key][0])
        self.key, self.pending, self.base = key, pending, base

    def segments(self, width, name_w, amount_w=0):
        add = self.pending[self.key]
        now = self.base[self.key] + add
        out = [(0, self.label[:max(0, width - 12)], weapons.ATTR_COLORS[self.key])]
        text = f"{now}"
        out.append((width - len(text), text, weapons.ATTR_COLORS[self.key]))
        if add:
            plus = f"+{add} "
            out.append((width - len(text) - len(plus), plus, "green"))
        return out


def _change(was, now):
    """'100 -> 115 (+15)', or just the number when nothing changes."""
    fmt = lambda v: f"{v:g}" if isinstance(v, float) else str(v)
    if was == now:
        return fmt(now)
    sign = "+" if now > was else ""
    return f"{fmt(was)} -> {fmt(now)} ({sign}{fmt(round(now - was, 2))})"


def spend_screen(scr, game):
    clest = game.clest
    base = dict(clest.attrs)
    pending = {a: 0 for a in weapons.ATTRS}

    def left_points():
        return clest.points - sum(pending.values())

    def geom(c, r):
        side = max(23, min(30, (c - 4) // 4))
        x, y, w, h = 1, 1, c - 2, r - 2
        mid_w = w - 2 - 2 * side
        mx = x + 1 + side
        return {"frame": (x, y, w, h),
                "left": (x + 1, y + 1, side, h - 2),
                "list": (mx, y + 1, mid_w, 11),
                "info": (x + w - 1 - side, y + 1, side, h - 2)}

    at = lambda name: (lambda c, r: geom(c, r)[name])
    frame = tui.Panel(scr, 0, 0, 1, 1, title="Clest", border="double",
                      border_color="green", layout=at("frame"))
    left = tui.Panel(scr, 0, 0, 1, 1, title="Seeker", border="round",
                     border_color="green", layout=at("left"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                         footer=game.main_quest_info, layout=at("info"))

    rows = [_AttrOption(a, pending, base) for a in weapons.ATTRS]

    def draw_left():
        left.clear_content()
        left.write(0, f"Level {clest.level}", fg="cyan", bold=True)
        left.write(2, "Points", fg="gray")
        n = left_points()
        left.write(2, str(n), fg="yellow" if n else "gray", align="right")
        left.write(3, "Weapon", fg="gray")
        left.write(3, clest.weapon.name, align="right")
        left.write(left.ih - 3, "left/right: move a point", fg="gray")
        left.write(left.ih - 2, "enter: pick  esc: cancel", fg="gray")

    def preview_text(key):
        attrs = {a: base[a] + pending[a] for a in base}
        was, now = clest.derived(base), clest.derived(attrs)
        lines = [TEXT[key][1], "",
                 f"Max HP   {_change(was['HP'], now['HP'])}",
                 f"Max SP   {_change(was['SP'], now['SP'])}",
                 f"Speed    {_change(was['SPD'], now['SPD'])}",
                 f"Attack   {_change(was['ATK'], now['ATK'])}"]
        return "\n".join(lines)

    def refresh_info():
        for o in rows:
            o.details = preview_text(o.key)

    def confirm():
        total = sum(pending.values())
        if not total:
            tui.sfx("error")
            tui.toast(scr, "Nothing to spend.", border_color="yellow")
            return None
        for a, n in pending.items():
            for _ in range(n):
                clest.add_point(a)
        tui.sfx("quest")
        tui.toast(scr, f"Spent {total} point{'s' if total != 1 else ''}.",
                  border_color="green")
        return -1

    def on_key(k):
        opt = menu.selected
        if not isinstance(opt, _AttrOption) or k not in (
                "left", "a", "right", "d"):
            return False
        key = opt.key
        if k in ("right", "d"):
            if left_points() < 1:
                tui.sfx("error")
                return True
            pending[key] += 1
        else:
            if pending[key] < 1:
                tui.sfx("error")
                return True
            pending[key] -= 1
        tui.sfx("move")
        refresh_info()
        draw_left()
        return True

    class _Menu(tui.Menu):
        def handle_key(self, k):
            return on_key(k)

        def draw(self):
            refresh_info()
            draw_left()
            super().draw()

    options = rows + [
        tui.Separator(),
        tui.Option("Confirm", confirm, desc="Spend the points.",
                   details="Nothing is spent until you confirm."),
        tui.Option("Cancel", lambda: -1, desc="Leave without spending.",
                   details="Nothing changes."),
    ]
    menu = _Menu(scr, 0, 0, 1, 1, options=options, title="Attributes",
                 border_color="green", desc_panel=info, layout=at("list"),
                 hl_bg="black", hl_fg="white")
    try:
        menu.run()
    finally:
        for p in (info, left, frame):
            p.close()
        scr.invalidate()
        scr.render()
