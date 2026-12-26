"""Mini-pixel pictures for every battle status, and the short tags for them.

A picture is 5 x 4 mini pixels: five cells wide, two rows high. The number at
its top right is how many stacks (or how much Ward) there is; the one under it
is how many turns are left. Where there is only one row, a tag stands in: the
first letters of the status on its own color.

The frame color tells good from bad at a glance: green numbers are good
statuses, magenta numbers bad ones.
"""

import os

from statuses import GOOD_STATUSES
import tui

WIDTH, ROWS = 5, 2
SHOWN_TURNS = 20             # longer than this means "the whole battle"

BLOOD, FIRE, VENOM, GOLD = "#ef5454", "#ff9440", "#a6d64a", "#f7d354"
STEEL, SKY, LEAF, PLUM = "#b9c6da", "#5cc8ff", "#5fdc7a", "#d977e6"
SAND, ICE, ROSE = "#c9a06a", "#9adcff", "#ff7fa5"

# Shapes: "#" the color, "+" lighter, "o" darker, "." empty.
SHAPES = {
    "drop":    ("..#..", ".###.", "#+###", ".###."),
    "flame":   ("..#..", ".##.#", "##+##", ".#+#."),
    "skull":   (".###.", "#o#o#", "#####", ".#.#."),
    "star":    ("..#..", "##+##", ".###.", "#...#"),
    "shield":  ("#####", "#+###", ".###.", "..#.."),
    "broken":  ("##.##", "#+.##", ".#.#.", "..#.."),
    "up":      ("..#..", ".###.", "##+##", "..#.."),
    "down":    ("..o..", "#####", ".###.", "..#.."),
    "wings":   ("#..#.", ".#..#", ".#..#", "#..#."),
    "snail":   (".##..", "#+#.#", "#####", "ooooo"),
    "roots":   ("..#..", "#.#.#", ".###.", "#.#.#"),
    "eye":     (".###.", "#+o+#", "#+o+#", ".###."),
    "swords":  ("#...#", ".#.#.", "..#..", "o#.#o"),
    "sword":   ("...##", "..##.", "o##..", "oo..."),
    "heart":   (".#.#.", "#+###", ".###.", "..#.."),
    "plus":    ("..#..", "##+##", "..#..", "....."),
    "zzz":     ("####.", "..#..", ".#...", "####."),
    "bolt":    ("..##.", ".##..", "..##.", ".#..."),
    "cloud":   (".##..", "#+##.", "#####", "ooooo"),
    "thorns":  ("#.#.#", ".###.", ".###.", "#.#.#"),
    "scales":  ("#o#o#", "o#o#o", "#o#o#", ".o#o."),
    "tower":   ("#.#.#", "#####", ".#o#.", ".#o#."),
    "target":  ("#.#.#", ".....", "#.+.#", "..#.."),
    "hand":    ("#.#.#", "#.#.#", "#####", ".###."),
    "claws":   ("#.#.#", "#.#.#", "o.o.o", "o.o.o"),
    "roar":    ("#..#.", "##..#", "##..#", "#..#."),
    "sun":     ("#.#.#", ".#+#.", ".#+#.", "#.#.#"),
    "leaf":    ("..###", ".##+#", "##+#.", "o##.."),
    "dig":     ("..#..", ".###.", "oo#oo", "ooooo"),
    "turn":    (".###.", "#...#", "#.###", "...#."),
    "sweat":   ("..#.#", "#...#", "#.#..", "..#.."),
}

# name: (shape, color, tag)
ICONS = {
    # what hurts
    "Bleeding": ("drop", BLOOD, "BLE"),
    "Burning": ("flame", FIRE, "BUR"),
    "Poisoned": ("skull", VENOM, "POI"),
    # what stops someone
    "Stunned": ("star", GOLD, "STU"),
    "Exhausted": ("zzz", STEEL, "EXH"),
    "Hesitant": ("sweat", ICE, "HES"),
    "Rooted": ("roots", SAND, "ROO"),
    "Gripped": ("hand", SAND, "GRI"),
    # what makes someone worse
    "Exposed": ("broken", ROSE, "EXP"),
    "Dazzled": ("eye", GOLD, "DAZ"),
    "Slowed": ("snail", SKY, "SLO"),
    "Sapped": ("bolt", PLUM, "SAP"),
    "Weakened": ("down", PLUM, "WEA"),
    "Blunted": ("sword", PLUM, "BLU"),
    "Marked": ("target", BLOOD, "MAR"),
    # what protects
    "Ward": ("shield", SKY, "WAR"),
    "Guarded": ("shield", STEEL, "GUA"),
    "Braced": ("shield", GOLD, "BRA"),
    "Steadfast": ("tower", GOLD, "STE"),
    "Fortress": ("tower", STEEL, "FOR"),
    "Sanctuary": ("sun", GOLD, "SAN"),
    "Hardened": ("scales", STEEL, "HAR"),
    "Iron Skin": ("scales", ICE, "IRO"),
    "Scale Ward": ("scales", SKY, "SCA"),
    "Barkhide": ("scales", SAND, "BAR"),
    "Bark Skin": ("scales", LEAF, "BKS"),
    "Cinder Guard": ("shield", FIRE, "CIN"),
    "Burrowed": ("dig", SAND, "BRW"),
    "Smoke": ("cloud", STEEL, "SMO"),
    "Evasive": ("wings", ICE, "EVA"),
    "Endure": ("bolt", GOLD, "END"),
    "Unbroken": ("heart", GOLD, "UNB"),
    "Defiance": ("up", BLOOD, "DFY"),
    # what answers a hit
    "Riposte": ("swords", ICE, "RIP"),
    "Counter": ("swords", GOLD, "COU"),
    "Counterguard": ("swords", GOLD, "COU"),
    "Deflect": ("turn", ICE, "DFL"),
    "Thorn Coat": ("thorns", LEAF, "THO"),
    "Thorn Armor": ("thorns", SAND, "THA"),
    # what makes someone better
    "Regen": ("plus", LEAF, "REG"),
    "Regrowth": ("leaf", LEAF, "RGR"),
    "Hasted": ("wings", GOLD, "HAS"),
    "Kindled": ("flame", GOLD, "KIN"),
    "Flame Edge": ("sword", FIRE, "FLA"),
    "Hawk Eye": ("eye", FIRE, "HAW"),
    "Roar": ("roar", FIRE, "ROA"),
    "Berserk": ("claws", BLOOD, "BER"),
    "Enraged": ("claws", FIRE, "ENR"),
    "Last Stand": ("heart", BLOOD, "LAS"),
}
# The 32 x 32 pictures a window shows (images/statuses). A status without one
# shows its mini pixels there too.
PICTURES = {
    "Bleeding": "Status Effects/bleed_v1", "Burning": "Status Effects/Burn_v1",
    "Poisoned": "Status Effects/Poison", "Stunned": "Status Effects/Stun",
    "Exhausted": "Status Effects/Sleep_v1", "Hesitant": "Status Effects/Fear",
    "Rooted": "Debuff/Bind", "Gripped": "Debuff/Seal",
    "Exposed": "Debuff/Defense Down", "Dazzled": "Status Effects/Darkness_v1",
    "Slowed": "Debuff/Slow", "Sapped": "Status Effects/Hunger",
    "Weakened": "Status Effects/Weaken", "Blunted": "Debuff/Attack Down",
    "Marked": "Buff/Focus_v1",
    "Ward": "Buff/Barrier", "Guarded": "Buff/Defense Up", "Steadfast": "Buff/Super Armor",
    "Hardened": "Status Effects/Petrify", "Sanctuary": "Buff/Bless",
    "Evasive": "Buff/Lightness", "Unbroken": "Buff/Lucky", "Defiance": "Buff/Critical",
    "Riposte": "Buff/Attack Speed up", "Deflect": "Status Effects/Damage Reflection",
    "Thorn Coat": "Status Effects/Damage Reflection",
    "Thorn Armor": "Status Effects/Damage Reflection",
    "Regen": "Buff/HP Recovery", "Regrowth": "Buff/HP Recovery",
    "Hasted": "Buff/Movement Speed up", "Kindled": "Status Effects/Burn_v2",
    "Flame Edge": "Buff/Magic Attack up", "Hawk Eye": "Buff/Focus_v2",
    "Roar": "Buff/Attack up", "Enraged": "Buff/Attack up", "Berserk": "Buff/Critical Attack",
}
PICTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images", "statuses")


def picture(name):
    """The status's picture file, or None."""
    return picture_file(PICTURES[name]) if name in PICTURES else None


def picture_file(name):
    path = os.path.join(PICTURE_DIR, *f"{name}.png".split("/"))
    return path if os.path.exists(path) else None


# Good ones that the shared list leaves out.
GOOD = GOOD_STATUSES | {"Ward", "Regen", "Guarded", "Steadfast", "Fortress", "Defiance",
                        "Roar", "Last Stand", "Endure", "Evasive", "Thorn Armor"}


class Mark:
    """One status as the battle shows it."""

    def __init__(self, name, amount=None, turns=None):
        self.name, self.amount = name, amount
        self.turns = turns if turns and turns <= SHOWN_TURNS else None
        # A status nobody drew yet still shows: its letters and a plain dot.
        self.shape, self.color, self.tag = ICONS.get(
            name, ("target", STEEL, name[:3].upper()))
        self.good = name in GOOD

    @property
    def fg(self):
        return "green" if self.good else "magenta"

    @property
    def top(self):
        return "" if self.amount is None else f"{self.amount:g}"

    @property
    def bottom(self):
        return "" if self.turns is None else str(self.turns)

    @property
    def number(self):
        """The one that matters most: stacks or Ward, else turns left."""
        return int(self.amount) if self.amount is not None else self.turns

    @property
    def width(self):
        return WIDTH + max(len(self.top), len(self.bottom))

    @property
    def chip(self):
        """The one-row form."""
        return self.tag + (self.top or self.bottom)


def marks(statuses):
    """[Mark] for Status objects (a StatusBook's of())."""
    return [Mark(s.name, s.data.get("stacks"), s.turns) for s in statuses]


def shades(color):
    r, g, b = (int(color[i:i+2], 16) for i in (1, 3, 5))
    return {"#": color,
            "+": "#%02x%02x%02x" % tuple(v + (255-v)*6//10 for v in (r, g, b)),
            "o": "#%02x%02x%02x" % tuple(v*55//100 for v in (r, g, b))}


def draw_icon(panel, row, col, mark):
    shade, art = shades(mark.color), SHAPES[mark.shape]
    for y in range(ROWS):
        for x in range(WIDTH):
            top, low = shade.get(art[2*y][x]), shade.get(art[2*y+1][x])
            if top and low:
                panel.write(row+y, "▀", fg=top, bg=low, col=col+x)
            elif top or low:
                panel.write(row+y, "▀" if top else "▄", fg=top or low, col=col+x)


def draw_icons(panel, row, col, width, marks, now=0.0, spell_out=True):
    """Pictures over two rows. One or two get their name beside them; more
    get numbers only; more than fit take turns."""
    if not marks:
        return
    named = [WIDTH + 1 + max(len(m.name), len(note(m))) for m in marks]
    if spell_out and sum(named) + 2*(len(marks)-1) <= width:
        for m, w in zip(marks, named):
            draw_icon(panel, row, col, m)
            panel.write(row, m.name, fg=m.fg, col=col+WIDTH+1)
            panel.write(row+1, note(m), fg="gray", col=col+WIDTH+1)
            col += w + 2
        return
    shown, count = page([m.width for m in marks], width, now)
    for m in marks[shown]:
        draw_icon(panel, row, col, m)
        panel.write(row, m.top, fg="white", bold=True, col=col+WIDTH)
        panel.write(row+1, m.bottom, fg=m.fg, col=col+WIDTH)
        col += m.width + 1
    if count > 1:
        panel.write(row, f"+{len(marks)-(shown.stop-shown.start)}", fg="gray",
                    col=panel.iw-2)


def draw_chips(panel, row, col, width, marks, now=0.0):
    """One-row tags."""
    if width < 4 or not marks:
        return
    shown, count = page([len(m.chip) for m in marks], width, now)
    for m in marks[shown]:
        panel.write(row, m.chip, fg="black", bg=m.color, bold=True, col=col)
        col += len(m.chip) + 1
    if count > 1:
        panel.write(row, f"+{len(marks)-(shown.stop-shown.start)}", fg="gray",
                    col=panel.iw-2)


def note(mark):
    turns = f"{mark.turns} turn{'s' if mark.turns != 1 else ''}" if mark.turns else ""
    if mark.amount is None:
        return turns
    amount = mark.top if mark.name == "Ward" else "x" + mark.top
    return f"{amount}  {turns}".strip()


PAGE_TIME = 2.0


def page(widths, room, now):
    """(slice on show, number of pages) when things take turns in `room`."""
    def split(room):
        pages, start, used = [], 0, 0
        for i, w in enumerate(widths):
            if i > start and used + w > room:
                pages.append(slice(start, i))
                start, used = i, 0
            used += w + 1
        return pages + [slice(start, len(widths))]
    pages = split(room)
    if len(pages) > 1:
        pages = split(room - 3)          # leave space for "+n"
    return pages[int(now / PAGE_TIME) % len(pages)], len(pages)
