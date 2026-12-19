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
import station
import weapons

# attribute -> (name, what it does). PLACEHOLDER wording.
TEXT = {
    "BRU": ("Brutality", "PLACEHOLDER. Raw force. Feeds the damage of most "
                         "weapons."),
    "DEX": ("Dexterity", "PLACEHOLDER. Precision and quickness. Feeds "
                         "ACC, EVA, base speed and some weapons' damage.\nBase EVA = DEX."),
    "VIT": ("Vitality", "PLACEHOLDER. Toughness.\nMax HP = 50 + VIT x 5.\nDEF = VIT x 0.2."),
    "TEN": ("Tenacity", "PLACEHOLDER. Staying power.\nMax SP = 50 + TEN x 5.\nRES = TEN x 0.5%."),
}


class _AttrOption(tui.Option):
    """One attribute row: name on the left, value (and pending change) on
    the right."""

    def __init__(self, key, pending, base):
        super().__init__(TEXT[key][0])
        self.key, self.pending, self.base = key, pending, base

    def segments(self, width, name_w, amount_w=0):
        add = self.pending[self.key]
        now = self.base[self.key] + add
        text = f"{now}"
        reserved = len(text) + (len(f"+{add} ") if add else 0) + 1
        out = [(0, self.label[:max(0, width - reserved)], weapons.ATTR_COLORS[self.key])]
        out.append((width - len(text), text, weapons.ATTR_COLORS[self.key]))
        if add:
            plus = f"+{add} "
            out.append((width - len(text) - len(plus), plus, "green"))
        return out


def _change(was, now, suffix=""):
    """'100 -> 115 (+15)', or just the number when nothing changes."""
    fmt = lambda v: (f"{v:g}" if isinstance(v, float) else str(v)) + suffix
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

    def at(name):
        return station.at(name, service=True)

    frame = tui.Panel(scr, 0, 0, 1, 1, title="Attributes", border="double",
                      border_color="green", layout=at("frame"))
    frame.dim_below = True
    left = tui.Panel(scr, 0, 0, 1, 1, title="Clest", border="round",
                     border_color="green", layout=at("mid"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                         center_headings=True, layout=at("info"))

    rows = [_AttrOption(a, pending, base) for a in weapons.ATTRS]

    def draw_left():
        left.clear_content()
        left.write(0, "Points", fg="gray")
        n = left_points()
        left.write(0, str(n), fg="yellow" if n else "gray", align="right")
        left.write(1, "Weapon", fg="gray")
        left.write(1, clest.weapon.name, align="right")
        width = left.iw
        left.write(3, "─" * width, fg="gray")
        left.write(4, "Stat Preview", align="center", bold=True)
        attrs = {a: base[a] + pending[a] for a in base}
        was, now = clest.derived(base), clest.derived(attrs)
        for r, (label, stat) in enumerate((("Max HP", "HP"), ("Max SP", "SP"),
                                           ("Speed", "SPD"), ("Attack", "ATK"),
                                           ("DEF", "DEF"), ("RES", "RES"),
                                           ("ACC", "ACC"), ("EVA", "EVA")), 5):
            left.write(r, label)
            suffix = "%" if stat == "RES" else ""
            value = _change(was[stat], now[stat], suffix)
            if len(label) + len(value) + 1 > width:
                value = f"{now[stat]:g}{suffix}"
            left.write(r, value, fg="green" if was[stat] != now[stat] else "gray", align="right")
        left.write(left.ih - 3, "Left / Right: adjust", fg="gray", align="center")
        left.write(left.ih - 2, "Enter: select", fg="gray", align="center")

    def preview_text(key):
        color = weapons.ATTR_COLORS[key]
        return [
            tui.DetailLine(TEXT[key][0], fg=color, value=key, value_fg=color),
            station.Divider(),
            tui.DetailLine("Current", value=str(base[key])),
            tui.DetailLine("Pending", value=f"+{pending[key]}", value_fg="green" if pending[key] else "gray"),
            tui.DetailLine("Total", value=str(base[key] + pending[key]), value_fg=color),
            station.Divider(),
            tui.DetailLine(TEXT[key][1], fg="gray"),
        ]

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
    menu = _Menu(scr, 0, 0, 1, 1, options=options, title="Allocate",
                 border_color="green", desc_panel=info, layout=at("list"),
                 hl_bg="black", hl_fg="white")
    try:
        menu.run()
    finally:
        for p in (info, left, frame):
            p.close()
        scr.invalidate()
        scr.render()
