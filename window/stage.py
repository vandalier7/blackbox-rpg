"""What every cutscene shares: who stands where, the places, and the things in
their hands. How they move is in gestures.py; what they do, line by line, is in
opening.py, starting.py, bet.py, silver.py, pearls.py, honest.py, eastroad.py, looming.py, strangers.py, steel.py and mire.py.

x is counted from the middle of the picture, y from the ground under their feet
(up is less), all in art pixels. shot(act, play, now) says what the stage shows
for the line that is being said. A line is a function that gets a Line: it
changes how they look with x.pose(name, ...) and puts things in x.s.props (in
front of them) or x.s.behind.
"""
import functools
import math
import os
import random
from collections import namedtuple
from types import SimpleNamespace

import pygame

from . import figures, moves
from .home import ICONS
from .land import Pixels, dim, mix
from .scenes import during, upright
from .text import PAPER

TRAVEL = 84                                  # how far they walk down the street, unless a line cuts them short
PACE = 15.                                   # how fast
HIS, HERS = -11, 11                          # where they stand
HEAD = -23                                   # their bubbles
PAIR = {"pine": HIS, "clest": HERS}

# what they talk about, in their bubbles
ICONS.update({
    "boar": (("..bbbb...", ".bbbbbbb.", "bbbbbbkbb", "bbbbbbbbw", ".bbbbbb..", ".b.b.b.b."),
             {"b": (110, 74, 54), "k": (20, 16, 18), "w": (226, 220, 200)}),
    "stuck boar": (("...y.....", "...s.....", "..bsbb...", "bbbbbbkb.", "bbbbbbbbw", ".b.b.b.b."),
                   {"b": (110, 74, 54), "k": (20, 16, 18), "w": (226, 220, 200), "y": (196, 140, 40), "s": (120, 134, 160)}),
    "smoke": ((".g..g", "..g..", ".g.g.", "..r..", ".ror.", "royor"),
              {"g": (128, 128, 138), "r": (206, 74, 40), "o": (246, 134, 44), "y": (250, 206, 92)}),
    "tree": (("..g..", ".ggg.", "ggggg", ".ggg.", "..b..", "..b.."), {"g": (72, 136, 74), "b": (110, 74, 54)}),
    "no pond": (("......rr.", "..wwrrw..", ".wwrrwwsw", "wsrrwwwww", ".rrwwsww.", "rr.www..."), {"w": (92, 156, 206), "s": (170, 212, 236), "r": (206, 56, 56)}),
    "sprite": (("..g.g..", ".ggggg.", "ggkgkgg", "ggggggg", ".ggggg.", ".g...g."), {"g": (96, 158, 78), "k": (24, 30, 24)}),
    "mushroom": ((".rrwr.", "rwrrrr", "rrrwrr", "..cc..", "..cc..", ".cccc."), {"r": (206, 74, 60), "w": (240, 232, 214), "c": (216, 190, 150)}),
    "blue mushroom": ((".bbwb.", "bwbbbb", "bbbwbb", "..cc..", "..cc..", ".cccc."), {"b": (84, 120, 206), "w": (240, 232, 214), "c": (216, 190, 150)}),
    "raw bulb": (("..g.g", "...g.", ".www.", "wwwww", "wwwwp", ".wpp."), {"g": (92, 146, 70), "w": (196, 176, 140), "p": (158, 134, 104)}),
    "cake": ((".sssss.", "sbbsbbs", "bbbbbbb", "bdbbdbb", "ddddddd"), {"s": (226, 170, 96), "b": (128, 84, 60), "d": (92, 58, 48)}),
    "mud sprite": (("...mmm...", ".mllmmmm.", "mlmmmmmmm", "mmkmmmkmm", "mmmmmmmmm", ".ddddddd."),     # (a slime)
                   {"m": (146, 98, 62), "l": (222, 178, 128), "d": (100, 64, 46), "k": (24, 18, 18)}),
    "silver": ((".www.", "wwwwg", "wwgwg", "wwwwg", ".ggg."), {"w": (206, 214, 228), "g": (128, 138, 162)}),
    "sun": (("y..y..y", "..yyy..", ".yyyyy.", "yyyyyyy", ".yyyyy.", "..yyy..", "y..y..y"), {"y": (240, 168, 50)}),
})

# A cutscene: a function for each line, {line: sounds}, the places it needs;
# since: the line from which on she has her weapon; armed: the lines that begin
# with it in her hands. In all others she carries it and has both hands free;
# whatever she does with it makes her draw it first (gestures.py). stare: lines he doesn't
# blink in; cast: {who is in it: where they stand}. Less than 0 is left, and
# they look at the middle. Somebody who comes later starts out of sight (AWAY),
# and a line of theirs changes x.s.marks: they walk there by themselves.
# patch: the kind of patch it usually happens on. In a game, OUTSIDE looks like the patch they are on
# (False: never; they walk, and it has to go on and on).
# A sound: (word it falls on, or None for the line's start; seconds after it, or
# a function of the Play that says so; sound; how loud). Voices, bubbles, hops, steps and cuts are heard by
# themselves (cutscene.py, Ear).
Act = namedtuple("Act", "lines cues sets since armed stare cast patch", defaults=(0, (), (), PAIR, None))
AWAY = 80
BLINK = {"pine": 1., "clest": 2.6}           # when in their 3.7 seconds, so that nobody blinks together


class Line:
    """One line while it is being said: what its function has to work with."""

    def __init__(self, s, play, now, sides):
        self.s, self.play, self.now, self.t, self.sides = s, play, now, now - play.began, sides
        self.at = play.when                  # at("word"): the second at which the typing reaches it
        self.weapon = play.weapon            # the one Clest has
        self.out = False                     # whether she has it in her hands

    # ---- somebody
    def pose(self, who, **how):
        self.s.poses[who] = self.s.poses[who]._replace(**how)

    def his(self, **how):
        self.pose("pine", **how)

    def hers(self, **how):
        self.pose("clest", **how)

    def ready(self, out=True):
        """Clest has her weapon in her hands, as in a battle, or carries it."""
        self.out = out
        self.hers(armed=out, hold=None if out else moves.rest(self.weapon))

    def way(self, who):
        """1: they look to the right, -1: to the left (before they turn)."""
        return self.sides[who]

    def front(self, who, far):
        """x of a place that far in front of them."""
        return self.s.marks[who] + self.way(who)*far

    def other(self, who):
        """Whoever stands in front of them."""
        ahead = {name: self.way(who)*(mark-self.s.marks[who]) for name, mark in self.s.marks.items() if name != who}
        return min(ahead, key=lambda name: (ahead[name] < 0, abs(ahead[name])))

    def turned(self, who, yes=True):
        """yes: with their back to where they usually look."""
        self.pose(who, left=(self.way(who) < 0) != bool(yes))

    # ---- and what is around them
    def says(self, who, what, *spans):
        """A bubble over somebody."""
        if during(self.t, *spans):
            self.s.props.append(("bubble", self.s.marks[who] - self.way(who), HEAD + self.s.poses[who].dy, what))

    def put(self, *props):
        self.s.props += props


def shot(act, play, now):
    sides = {name: -1 if mark > 0 else 1 for name, mark in act.cast.items()}
    s = SimpleNamespace(set=act.sets[0], walk=False, haste=44., spot=None, dark=False, behind=[], props=[],
                        marks=dict(act.cast), poses={name: upright(left=side < 0) for name, side in sides.items()})
    x = Line(s, play, now, sides)
    talks = play.mouth(now)
    for name in s.poses:                     # (whoever isn't her has what they hold in their picture)
        x.pose(name, armed=name != "clest", shape=figures.RESTS.get(name))
    if "clest" in s.poses and play.line >= act.since:
        x.ready(play.line in act.armed)
    act.lines[play.line](x)
    if talks in s.poses:
        x.pose(talks, mouth=True)
    for n, name in enumerate(s.poses):
        when = BLINK.get(name, .4 + 1.3*n % 3)
        if when < now % 3.7 < when+.12 and s.poses[name].eyes is True and not s.spot:
            x.pose(name, eyes=name == "pine" and play.line in act.stare)     # (not now)
    return s


# ---------------------------------------------------------------- what they hold
INK = (13, 13, 13)


def weapon(name, way):
    """A weapon alone, pointing left, right, or up."""
    return moves.arm(name, 90 if way == "up" else 0, way == "left")[0]


def grip(name, way):
    """Where in its picture the hand is."""
    return moves.arm(name, 90 if way == "up" else 0, way == "left")[1]


def coin():
    """Copper, seen from the side."""
    s = pygame.Surface((4, 2))
    s.fill((244, 172, 108))
    s.fill((142, 72, 42), (0, 1, 4, 1))
    return s


FLAME = {"r": (226, 84, 40), "o": (250, 146, 48), "y": (255, 214, 96), "w": (255, 250, 214), "D": (110, 74, 54), "d": (150, 104, 70)}
THINGS = {                                   # what they hold and put down: with an outline
    "log": (("ldddddddcc", "ddDddDddcC", "DDDDDDDDcc"),
            {"l": (164, 116, 78), "d": (136, 92, 62), "D": (102, 68, 50), "c": (214, 172, 120), "C": (164, 116, 78)}),
    "seat": (("lddddddddddddddddddcc", "ddDdddDddddDdddDdddcC", "DDDDDDDDDDDDDDDDDDDcc"),
             {"l": (124, 90, 70), "d": (102, 72, 56), "D": (76, 54, 46), "c": (164, 132, 98), "C": (124, 90, 70)}),
    "bulb": (("..gg", ".ww.", "wwwp", "wwpp"), {"g": (104, 160, 78), "w": (214, 192, 152), "p": (166, 138, 106)}),
    "toasted": ((".gob.", "goobk", "ookbk", ".bkk."), {"g": (248, 206, 112), "o": (222, 146, 62), "b": (140, 78, 44), "k": (62, 40, 38)}),
    "pack": ((".hhh....", "rrrrrrrr", "rRRRRRRr", "rrryyrrr", "dRRyyRRd", "dRRRRRRd", "dddddddd"),
             {"h": (164, 132, 98), "r": (146, 92, 130), "R": (178, 120, 156), "d": (104, 64, 96), "y": (247, 211, 62)}),
    "pot": (("kkkkkkkkkk", "kccccCccck", "dkkkkkkkkd", ".ddddddDd.", ".ddddddDd.", "..dddddd.."),
            {"k": (92, 94, 110), "d": (58, 60, 76), "D": (92, 94, 110), "c": (110, 66, 44), "C": (190, 126, 74)}),
    "ladle": (("....w", "...w.", "...w.", "..w..", "..w..", ".w..."), {"w": (178, 134, 92)}),
    "mudcake": ((".glcc.", "gccccc", "cccccd", "dcddcd"), {"g": (222, 160, 98), "l": (246, 206, 146), "c": (134, 82, 54), "d": (92, 54, 42)}),
    "mudcake bitten": ((".gl...", "gccc..", "ccccc.", "dcddcd"), {"g": (222, 160, 98), "l": (246, 206, 146), "c": (134, 82, 54), "d": (92, 54, 42)}),
    "half cake": ((".gl", "gcc", "ccc", "dcd"), {"g": (222, 160, 98), "l": (246, 206, 146), "c": (134, 82, 54), "d": (92, 54, 42)}),
    "wood": (("lddddcc", "dDddDcC", "DDDDDcc"),
             {"l": (164, 116, 78), "d": (136, 92, 62), "D": (102, 68, 50), "c": (214, 172, 120), "C": (164, 116, 78)}),
    "bag": (("...hh...", "..h..h..", ".bbbbbb.", "bBBbbBBb", "bbbyybbb", "dbbbbbbd", ".dddddd."),
            {"h": (110, 74, 54), "b": (136, 91, 73), "B": (164, 116, 88), "y": (232, 206, 120), "d": (92, 58, 48)}),
    "silver coin": (("www", "wwg", "ggg"), {"w": (222, 228, 240), "g": (138, 148, 172)}),
    "flask": ((".c.", ".b.", "xxz", "yxx", "yyx"), {"c": (164, 116, 78), "b": (200, 208, 216), "x": (150, 232, 178), "y": (82, 176, 128), "z": (232, 255, 236)}),
    "crate": (("aaaaaaaaaa", "abbbbbbbba", "abcccccaba", "abbbbbbbba", "abcccccaba", "abbbbbbbba", "aaaaaaaaaa"),
              {"a": (110, 78, 54), "b": (168, 126, 82), "c": (142, 102, 68)}),
    "papers": (("wwwww.", "wggwww", "wwwggw", ".wwwww"), {"w": (232, 222, 196), "g": (150, 138, 122)}),
    "boot": (("bbb.", "bbb.", "bBbb", "BBBB"), {"b": (136, 91, 73), "B": (75, 38, 41)}),
    "knife": ((".s.", "ssl", "sul", "sul", "sul", "ggg", ".h.", ".h."), {"s": (200, 208, 216), "l": (140, 140, 173), "u": (150, 110, 216), "g": (92, 70, 60), "h": (136, 91, 73)}),
    "seed": ((".v.", "vVv", "wvv", ".v."), {"v": (126, 92, 158), "V": (178, 142, 206), "w": (232, 214, 240)}),
    "strand": (("kk....", ".kk.k.", "..kkkk"), {"k": (66, 48, 66)}),
    "bell": ((".y.", "yyy", "yyY", "kkk"), {"y": (250, 214, 110), "Y": (196, 146, 58), "k": (92, 70, 60)}),
    "ley vine": (("..gg...p", ".g..g.pp", "g.gg.gp.", "g...g...", ".ggg...."), {"g": (104, 182, 96), "p": (244, 140, 190)}),
    "boulder": (("....llllll....", "..lllllldddd..", ".llldddddddDDd", "lldddddddDDDDd", "ddddDDDDDDDDDD"),
                {"l": (160, 158, 160), "d": (126, 124, 130), "D": (94, 92, 102)}),
    "loaf": (("..lll....", ".lcclcll.", "lcclcclcb", "ccccccccb", ".bbbbbbb."), {"l": (244, 196, 122), "c": (214, 148, 80), "b": (150, 94, 56)}),
    "loaf bitten": (("....l....", ".w.lclll.", "wwwcclccb", "wwcccccbb", ".wbbbbbb."),
                    {"l": (244, 196, 122), "c": (214, 148, 80), "b": (150, 94, 56), "w": (252, 236, 200)}),
    "loaf end": (("w.ll.", "wwclb", "wccbb", ".bbb."), {"l": (244, 196, 122), "c": (214, 148, 80), "b": (150, 94, 56), "w": (252, 236, 200)}),
    "stump": ((".lcccCcccccl.", "ldccCcCccccdD", "ddddddddddddD", "dDddDdddDddDD", "ddDddddDdddDD", "dDddddDddDdDDD"),
              {"l": (164, 116, 78), "c": (214, 172, 120), "C": (178, 134, 92), "d": (124, 86, 60), "D": (92, 62, 48)}),
    "resin": ((".oy", "ooo", "Doo"), {"o": (246, 156, 44), "y": (255, 228, 140), "D": (190, 100, 30)}),
    "stick": (("d.d", "ddD", ".d.", ".D.", ".d.", ".d.", ".D."), {"d": (150, 104, 70), "D": (110, 74, 54)}),
    "torch": ((".oy.", "ooyo", "Dooo", ".DD.", ".dd.", ".dD.", ".dd.", ".dD.", ".dd."),
              {"o": (246, 156, 44), "y": (255, 228, 140), "D": (150, 86, 40), "d": (150, 104, 70)}),
    "torch lit": (("..r..", ".rr..", ".ror.", "royor", "oywyo", ".oyo.", "..D..", "..d..", "..D..", "..d..", "..d.."), FLAME),
    "torch lit 2": (("...r.", "..rr.", ".ror.", "royor", "oywyo", ".oyo.", "..D..", "..d..", "..D..", "..d..", "..d.."), FLAME),
    "bitten": (("..ob.", "..obk", ".okbk", ".bkk."), {"o": (244, 214, 150), "b": (140, 78, 44), "k": (62, 40, 38)}),
}


def outlined(s):
    """With a dark line around it."""
    out, shape = pygame.Surface((s.get_width()+2, s.get_height()+2), pygame.SRCALPHA), pygame.mask.from_surface(s)
    ink = shape.to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
    for a, b in ((0, 1), (2, 1), (1, 0), (1, 2)):
        out.blit(ink, (a, b))
    out.blit(s, (1, 1))
    return out


COUNTER = 40, 7                              # its size


def counter():
    """A shop's: whoever stands behind it is seen from the chest up."""
    w, h = COUNTER
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    s.fill((150, 108, 72), (1, 2, w-2, h-2))
    for x in range(1, w-1, 5):
        s.fill((118, 82, 58), (x, 3, 1, h-3))
    s.fill((118, 82, 58), (1, h-1, w-2, 1))
    s.fill((198, 150, 100), (0, 0, w, 2))
    s.fill((164, 118, 78), (0, 2, w, 1))
    return outlined(s)


def awning():
    """Over the counter, on two poles, as on the trader's stall in the city."""
    w, tall = COUNTER[0]+6, 32
    s = pygame.Surface((w, tall), pygame.SRCALPHA)
    for x in (3, w-5):
        s.fill((128, 90, 62), (x, 5, 2, tall-5))
        s.fill((160, 116, 78), (x, 5, 1, tall-5))
    for x in range(w):
        color = ((222, 132, 58), (232, 220, 196))[x//5 % 2]
        s.fill(color, (x, 1, 1, 5))
        s.fill(dim(color, .8), (x, 5, 1, 2 if 0 < x % 5 < 4 else 1))
    s.fill((244, 168, 92), (1, 0, w-2, 1))
    return outlined(s)


def hearth():
    """The flower in the middle of every Lotus, from the side."""
    s = pygame.Surface((21, 13), pygame.SRCALPHA)
    s.fill((104, 76, 88), (3, 11, 15, 2))
    s.fill((134, 98, 108), (4, 10, 13, 1))
    for reach, high, color in ((10, 5, (196, 88, 134)), (8, 8, (228, 116, 160)), (5, 10, (246, 158, 190)), (2, 11, (255, 206, 220))):
        for side in (-1, 1):
            for i in range(reach+1):         # a petal, up and out
                y = 10 - round(high*(i/reach)**.7) if reach > 2 else 10-high+i
                s.fill(color, (10 + side*i, y, 1, max(1, min(3+reach//4, 11-y))))
    s.fill((255, 206, 220), (9, 2, 3, 2))    # no gaps between the petals, over the glow and under it
    s.fill((246, 158, 190), (10, 4, 1, 7))
    s.fill((255, 240, 176), (8, 4, 5, 3))
    s.fill((255, 252, 226), (9, 4, 3, 2))
    return outlined(s)


def hearth_shut():
    """The same flower, closed over something."""
    s = pygame.Surface((21, 13), pygame.SRCALPHA)
    s.fill((104, 76, 88), (3, 11, 15, 2))
    s.fill((134, 98, 108), (4, 10, 13, 1))
    for y, reach in enumerate((0, 1, 2, 3, 4, 5, 5, 5, 5, 4)):
        for i in range(-reach, reach+1):     # petals side by side, up to the tip
            s.set_at((10+i, y+1), (196, 88, 134) if abs(i) == reach and y else ((255, 206, 220), (246, 158, 190), (228, 116, 160))[min(2, abs(i)//2)])
    return outlined(s)


def hearth_seed():
    """And with a seed in it that has taken root: two small leaves, and its color in the glow."""
    s = pygame.Surface((23, 19), pygame.SRCALPHA)
    s.blit(hearth(), (0, 4))
    s.fill((178, 142, 206), (9, 8, 5, 3))
    s.fill((232, 214, 240), (10, 8, 3, 2))
    s.fill((92, 146, 70), (11, 4, 1, 5))
    for x, y in ((9, 3), (10, 4), (12, 3), (13, 2)):
        s.set_at((x, y), (148, 200, 104))
    return s


def board():
    """The guild's, with what there is to do pinned to it. The one with the star hangs where Clest can reach it."""
    s = pygame.Surface((28, 26), pygame.SRCALPHA)
    for x in (3, 23):
        s.fill((96, 68, 52), (x, 2, 2, 24))
    s.fill((128, 90, 62), (0, 1, 28, 18))
    s.fill((168, 126, 82), (1, 2, 26, 16))
    for x, y, w, h in ((3, 4, 5, 6), (10, 3, 5, 5), (4, 12, 6, 4), (12, 10, 4, 6)):
        s.fill((222, 210, 180), (x, y, w, h))
        s.fill((150, 138, 122), (x+1, y+2, w-2, 1))
        s.fill((196, 70, 60), (x+w//2, y, 1, 1))
    s.fill((244, 236, 210), (18, 5, 7, 10))
    s.fill((250, 200, 70), (21, 6, 1, 3))    # the star
    s.fill((250, 200, 70), (20, 7, 3, 1))
    for y in (10, 12):
        s.fill((150, 138, 122), (19, y, 5, 1))
    return outlined(s)


def wagon():
    """Upside down, its wheels in the air. There is room for one between them."""
    s = pygame.Surface((50, 25), pygame.SRCALPHA)
    s.fill((92, 66, 52), (9, 9, 32, 2))      # the axle
    for x in (8, 41):
        pygame.draw.circle(s, (110, 76, 54), (x, 9), 8, 2)
        s.fill((150, 108, 72), (x-6, 9, 13, 1))
        s.fill((150, 108, 72), (x, 3, 1, 13))
        s.fill((196, 146, 98), (x-1, 8, 3, 3))
    s.fill((150, 108, 72), (0, 12, 50, 13))
    s.fill((186, 140, 94), (0, 12, 50, 1))
    for y in (16, 20, 24):
        s.fill((118, 82, 58), (0, y, 50, 1))
    for x in (5, 43):
        s.fill((96, 68, 52), (x, 12, 2, 13))
    return outlined(s)


def flower_boss():
    """The Flower Overgrowth itself: the enemy's own picture, looking at whoever comes."""
    import icons
    for path in icons.portrait_paths("Flower Overgrowth"):
        try:
            return pygame.transform.flip(pygame.image.load(path), True, False)
        except (OSError, pygame.error):
            continue
    return pygame.Surface((1, 1), pygame.SRCALPHA)


def drawn(name):
    """A picture that is a file."""
    return pygame.image.load(os.path.join(os.path.dirname(os.path.dirname(__file__)), "images", "cutscenes", f"{name}.png"))


def clothesline():
    """A cord between two posts, a little too low."""
    s = pygame.Surface((42, 19), pygame.SRCALPHA)
    for x in (1, 38):
        s.fill((128, 90, 62), (x, 1, 3, 18))
        s.fill((160, 116, 78), (x, 1, 1, 18))
    for x in range(4, 38):
        s.set_at((x, 3 + round(3*math.sin(math.pi*(x-4)/34))), (222, 208, 176))
    return outlined(s)


BED = 46                                     # how wide it is


def headboard():
    """The head end of the bed in their Lotus (homeware.nest), from the front: roots, grown together. With the pillow."""
    from .homeware import BARK, BERRY
    w, h = BED, 24
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for i, x in enumerate(range(1, w-2, 3)):
        tall = round(14 + 6*math.sin(math.pi*x/(w-3))) + i*5 % 4
        color = dim(BARK, (.8, 1.05, .92)[i % 3])
        s.fill(color, (x, h-tall, 3, tall))
        s.fill(dim(color, 1.25), (x, h-tall, 1, tall))
        s.fill((0, 0, 0, 0), (x + 2*(i % 2), h-tall, 1, 1))
    s.fill((244, 232, 220), (6, h-13, w-12, 11))
    s.fill((252, 244, 236), (7, h-14, w-14, 1))
    s.fill((214, 196, 190), (6, h-4, w-12, 2))
    for x, y in ((w-5, h-12), (w-9, h-8)):   # its mushrooms
        s.fill(BERRY, (x, y, 5, 2))
        s.fill(BERRY, (x+1, y-1, 3, 1))
        s.fill((236, 222, 206), (x+2, y+2, 1, 3))
    return outlined(s)


def bedding():
    """The rest of it, in front of them: a petal for a blanket, between logs."""
    from .homeware import BARK, HEART
    w, h = BED, 12
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for x in range(3, w-3):
        top = round(1.2 - 1.2*math.sin(math.pi*(x-3)/(w-7)) + .6*math.sin(x*.7))
        s.fill(dim((206, 82, 136), .86 if (x + 2) % 8 < 1 else 1), (x, top, 1, h-top))
        s.fill((250, 196, 216), (x, top, 1, 3))
        s.fill((226, 160, 186), (x, top+3, 1, 1))
    for y in (h-3, h-6):                     # two logs along the foot end
        s.fill(BARK, (3, y, w-6, 3))
        s.fill(dim(BARK, 1.25), (3, y, w-6, 1))
        s.fill(dim(BARK, .6), (3, y+2, w-6, 1))
        for x in (0, w-4):                   # and the cut ends of those at its sides
            s.fill(dim(BARK, .8), (x, y, 4, 3))
            s.fill(HEART, (x+1, y, 2, 2))
    return outlined(s)


def tracks(*spots):
    """In the mud. spots: (x, y, whether the boot was on it)."""
    s = pygame.Surface((max(x for x, *_ in spots)+4, 6), pygame.SRCALPHA)
    for x, y, boot in spots:
        s.fill((40, 34, 30), (x, y, 4 if boot else 3, 2))
        if not boot:                         # (toes)
            s.set_at((x+3, y), (40, 34, 30))
    return s


def ripples():
    """Around somebody who sits in shallow water."""
    s = pygame.Surface((21, 4), pygame.SRCALPHA)
    for x, y, w in ((3, 0, 15), (0, 2, 9), (12, 2, 8), (6, 3, 8)):
        s.fill((132, 160, 180), (x, y, w, 1))
    return s


def lump():
    """Something under the shirt."""
    s = pygame.Surface((5, 3), pygame.SRCALPHA)
    s.fill((172, 184, 166), (1, 0, 3, 1))
    s.fill((146, 158, 144), (0, 1, 5, 1))
    s.fill((78, 86, 86), (0, 2, 5, 1))
    return s


BUILT = {"ori": lambda: drawn("oriSitting"), "ori lying": lambda: drawn("oriLying"), "ori wrapped": lambda: drawn("oriWrapped"), "ori wrapped right": lambda: pygame.transform.flip(drawn("oriWrapped"), True, False),
         "clothesline": clothesline, "headboard": headboard, "bedding": bedding, "ripples": ripples, "lump": lump,
         "prints": lambda: tracks((0, 3, True), (6, 1, False), (12, 3, True), (18, 1, False)),
         "running": lambda: tracks(*((9*n, 1 + 2*(n % 2), False) for n in range(5))),
         "counter": counter, "awning": awning, "hearth": hearth, "hearth shut": hearth_shut, "hearth seed": hearth_seed, "board": board, "wagon": wagon, "flower boss": flower_boss}       # things too big to be spelled out


@functools.cache
def thing(name):
    """Its picture, drawn once: don't draw on it."""
    if name in BUILT:
        return BUILT[name]()
    rows, colors = THINGS[name]
    s = pygame.Surface((len(rows[0])+2, len(rows)+2), pygame.SRCALPHA)
    for ink in (True, False):
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if ink else ((0, 0),):
                        s.set_at((i+1+a, j+1+b), INK if ink else colors[c])
    return s


# ---------------------------------------------------------------- the places
# Only a mood: a sky, what stands before it as flat shapes, and flat ground.
def sky(w, h, horizon, colors):
    p = Pixels(w, h)
    for row in range(h):
        k = min(1, (row//3*3)/horizon)*2
        pygame.draw.line(p.s, mix(colors[0], colors[1], k) if k < 1 else mix(colors[1], colors[2], k-1), (0, row), (w, row))
    return p


def ground(p, foot, color):
    p.s.fill(color, (0, foot, p.w, p.h-foot))
    p.s.fill(dim(color, 1.14), (0, foot, p.w, 1))
    p.s.fill(dim(color, .88), (0, foot+13, p.w, p.h))


def roofs(p, rng, foot, low, high, color):
    """The outline of a town in one color."""
    x = -4
    while x < p.w:
        wide, tall = rng.randint(12, 20), rng.randint(low, high)
        p.s.fill(color, (x, foot-tall, wide, tall))
        for i in range(wide//2 + 1):
            p.s.fill(color, (x+i-1, foot-tall-i-1, wide+2-2*i, 1))
        x += wide + rng.randint(-1, 5)


# the city at each time of day: sky from top to horizon, sun, its middle, far roofs, near roofs, ground
TOWN = {
    "dusk": (((104, 54, 88), (190, 88, 74), (236, 150, 82)), (244, 176, 98), (252, 206, 130), (146, 72, 76), (88, 48, 62), (92, 62, 62)),
    "day": (((82, 128, 172), (124, 166, 188), (184, 196, 180)), (232, 226, 186), (248, 244, 214), (132, 142, 156), (92, 92, 112), (128, 114, 98)),
}


def town(w, h, feet, look="dusk"):
    """The city, in the last sun or by day: (what is far, what is near)."""
    colors, sunny, middle, roofs_far, roofs_near, street = TOWN[look]
    rng = random.Random("street")
    foot = feet - 6
    far = sky(w + TRAVEL//4 + 2, h, foot, colors)
    sun = (round(w*.5), round(foot*.3))
    pygame.draw.circle(far.s, sunny, sun, 6)
    pygame.draw.circle(far.s, middle, sun, 4)
    roofs(far, rng, foot, 9, 15, roofs_far)
    near = Pixels(w + TRAVEL + 2, h, True)
    roofs(near, rng, foot, 4, 9, roofs_near)
    ground(near, foot, street)
    return far.s, near.s


# the open land at each time of day: sky from top to horizon, hills, trees, ground
LAND = {
    "day": (((70, 116, 158), (108, 150, 172), (156, 172, 160)), (92, 124, 114), (62, 92, 78), (92, 110, 74)),
    "afternoon": (((84, 116, 158), (164, 158, 156), (226, 188, 136)), (120, 118, 108), (76, 88, 70), (104, 108, 68)),
    "dawn": (((56, 62, 108), (128, 98, 136), (204, 146, 134)), (112, 88, 116), (64, 58, 78), (88, 90, 80)),
    "dusk": (((36, 30, 74), (96, 54, 98), (196, 100, 82)), (84, 50, 82), (48, 42, 58), (70, 72, 60)),
    "night": (((10, 12, 30), (20, 24, 54), (46, 42, 80)), (28, 28, 56), (18, 20, 36), (42, 46, 48)),
}
HILLS = 240                                  # art pixels until the far hills repeat
STARS = {"dusk": (12, (150, 130, 160)), "night": (30, (130, 136, 170)), "dawn": (5, (150, 130, 160))}


def meadow(w, h, feet, look="dusk"):
    """The open land. Both parts repeat after their extra width, so that they can walk on and on."""
    rng = random.Random("meadow")
    foot, more = feet - 6, 120
    span = HILLS * -(-w//HILLS)            # (never the same star twice in the picture)
    colors, hills, trees, grass = LAND[look]
    far = sky(w + span, h, foot, colors)
    count, color = STARS.get(look, (0, None))
    for _ in range(round(count*span/(w + 32))):
        x, row = rng.randrange(span), rng.randrange(foot//2)
        far.put(x, row, color)
        far.put(x + span, row, color)
    for x in range(far.w):
        k = math.tau*x/HILLS                 # (whole waves: the last hill runs into the first)
        top = foot - 12*(.55 + .3*math.sin(2*k + 1) + .15*math.sin(5*k + 1))
        pygame.draw.line(far.s, hills, (x, round(top)), (x, h))
    near = Pixels(w + more, h, True)
    for copy in range(-1, near.w//more + 1):
        for x, r in ((14, 5), (52, 4), (91, 6)):         # trees, far off
            x += copy*more
            near.s.fill(trees, (x, foot-6, 1, 6))
            pygame.draw.circle(near.s, trees, (x, foot-5-r), r)
    ground(near, foot, grass)
    return far.s, near.s


WATER = {"day": ((104, 164, 190), (150, 200, 214), (74, 124, 156)), "afternoon": ((124, 152, 170), (226, 200, 154), (88, 116, 144)),
         "dawn": ((130, 112, 146), (204, 158, 160), (88, 82, 118)),
         "dusk": ((108, 74, 112), (196, 116, 100), (70, 52, 90)), "night": ((34, 42, 78), (74, 84, 130), (22, 28, 56))}
SHORE = 5                                    # rows of water behind them


def pond(w, h, feet, look="day"):
    """The open land, with water right behind them, from bank to bank."""
    far, near = meadow(w, h, feet, look)
    rng, foot = random.Random("pond"), feet-6
    color, light, deep = WATER[look]
    grass = LAND[look][3]
    x0, x1 = w//2 - 56, w//2 + 50            # (nobody walks along here: it is in one place)
    for row in range(SHORE):
        inset = (6, 3, 1, 0, 2)[row]
        near.fill(deep if row == 0 else color, (x0+inset, foot-1+row, x1-x0-2*inset, 1))
    for _ in range(16):                      # the sky in it
        x, row = rng.randrange(x0+8, x1-14), rng.randrange(1, SHORE)
        near.fill(light, (x, foot-1+row, rng.randint(3, 8), 1))
    near.fill(dim(grass, .8), (x0+2, foot-1+SHORE, x1-x0-4, 1))
    for x, n in ((x0+2, 7), (x0+5, 10), (x0+8, 6), (x1-4, 9), (x1-8, 6), (x1-1, 7)):     # reeds
        near.fill(dim(grass, .62), (x, foot+2-n, 1, n))
        if n > 6:
            near.fill((126, 88, 62) if look in ("day", "afternoon") else dim(grass, .45), (x, foot+1-n, 1, 3))
    return far, near


def hut(w, h, feet, look="day"):
    """Inside a Lotus: walls of petals, thatch above, moss on the floor, two round windows."""
    rng, foot = random.Random("hut"), feet-6
    p = Pixels(w + 2, h)
    top = max(4, foot-44)
    x = 0
    while x < p.w:                           # petals, darker where the wall comes around
        wide = rng.randint(4, 8)
        k = 1 - .5*min(1, abs(x + wide/2 - w/2)/(w*.5))**2
        color = dim((186, 142, 162), k*(.95 + .1*rng.random()))
        p.s.fill(color, (x, top, wide, foot-top))
        p.s.fill(dim(color, .8), (x, top, 1, foot-top))
        p.s.fill(dim(color, 1.08), (x+1, top, 1, foot-top))
        x += wide
    for x in range(p.w):                     # thatch, with moss in it
        moss = math.sin(x*.21) + math.sin(x*.083+2) > .5
        color = (88, 104, 58) if moss else (150, 106, 62)
        low = top + rng.randint(0, 3) + (3 if moss else 0)
        p.s.fill(dim(color, .55 + .1*rng.random()), (x, 0, 1, low))
        p.s.fill(dim(color, .8 + .3*rng.random()), (x, max(0, low-3), 1, 3))
    colors = LAND[look][0]
    for x in (w//2 - 14, w//2 + 38):         # round windows
        y = foot-26
        pygame.draw.circle(p.s, (104, 72, 62), (x, y), 8)
        pygame.draw.circle(p.s, (146, 102, 78), (x, y), 7)
        pygame.draw.circle(p.s, colors[1], (x, y), 5)
        pygame.draw.circle(p.s, colors[2], (x, y+1), 4, draw_bottom_left=True, draw_bottom_right=True)
        p.s.fill((126, 88, 70), (x, y-5, 1, 11))
        p.s.fill((126, 88, 70), (x-5, y, 11, 1))
    ground(p, foot, (72, 92, 64))
    p.s.fill((92, 70, 84), (0, foot-1, p.w, 1))
    for _ in range(26):
        x, y = rng.randrange(p.w), rng.randrange(foot+2, h)
        p.s.fill((86, 106, 70) if rng.random() < .6 else (62, 80, 56), (x, y, rng.randint(2, 5), 1))
    return p.s, pygame.Surface((w + 2, h), pygame.SRCALPHA)


def lotus(reach, high):
    """A flower on the water, twice as wide as its reach."""
    s = pygame.Surface((2*reach + 1, high + 2), pygame.SRCALPHA)
    for r, tall, color in ((reach, high*.5, (186, 88, 144)), (reach*.76, high*.76, (222, 122, 170)), (reach*.46, high*.95, (242, 166, 198)),
                           (reach*.2, high, (253, 214, 226))):
        r = max(1, round(r))
        for i in range(-r, r+1):             # petals, up and out
            y = high - round(tall*(abs(i)/r)**.7) if r > 2 else high - round(tall) + 2*abs(i)
            s.fill(color, (reach+i, y, 1, max(1, min(2 + round(tall*.45), high+1-y))))
    s.fill((253, 214, 226), (reach-reach//8, high//2, 2*(reach//8)+1, high//2+1))                    # (nothing shows through its heart)
    s.fill((250, 214, 118), (reach-reach//4, high, 2*(reach//4)+1, 1))
    return s


# from the middle, rows below the far bank, half as wide as the pad is, and its flower's reach (0: none)
LILIES = (-38, 4, 6, 4), (22, 5, 7, 0), (4, 11, 10, 0), (45, 13, 13, 8), (-55, 15, 12, 0), (34, 25, 17, 12), (-84, 9, 12, 7), (90, 23, 17, 0)
PAD = (82, 142, 88), (108, 168, 102), (44, 92, 92)                           # a leaf, its light, its shadow on the water


MOSS, MOSS_LIGHT, MOSS_DARK = (92, 134, 98), (122, 160, 110), (66, 106, 88)
BANK = 10                                    # rows of water behind the dry ground


def lotuses(w, h, feet, look="day", dry=False):
    """Around a wild Lotus: shallow water, a few big lily pads and lotuses, hills like petals.
    dry: they stand on a mossy bank, and the water is behind it."""
    rng = random.Random("lotuses")
    shore = feet - 18                        # where the water begins, far off
    p = sky(w + 2, h, shore, LAND[look][0])
    for step, tall, color in ((58, 25, (176, 150, 188)), (46, 14, (172, 122, 164))):             # the hills, two rows of them
        mids = [(mid, tall + rng.randint(-4, 2)) for mid in range(w//2 - 5*step + tall, p.w+step, step)]
        for x in range(p.w):
            high = max(tall_*max(0, 1 - ((x-mid)/(step*.7))**2)**.6 for mid, tall_ in mids)
            p.s.fill(color, (x, shore-round(high), 1, round(high)))
            p.s.fill(dim(color, 1.1), (x, shore-round(high), 1, 1))
    for x in range(p.w):                     # the far bank
        p.s.fill((62, 108, 92), (x, shore - 2 - round(1.2*math.sin(x*.21) + math.sin(x*.47)), 1, 5))
    for row in range(shore, h):              # clearer the nearer it is
        p.s.fill(mix((126, 146, 178), (62, 142, 152), min(1, ((row-shore)//3*3)/18)), (0, row, p.w, 1))
    p.s.fill((172, 196, 200), (0, shore, p.w, 1))
    for _ in range(p.w//9):                  # the light on it
        x, row = rng.randrange(p.w), rng.randrange(shore+3, h)
        p.s.fill((132, 184, 192), (x, row, round(3 + 8*(row-shore)/(h-shore)), 1))
    if dry:
        bank(p, rng, w, shore+BANK, feet)
        return p.s, pygame.Surface((w + 2, h), pygame.SRCALPHA)
    for x, down, r, flower in sorted(LILIES, key=lambda lily: lily[1]):
        x, y, tall = x + w//2, shore+down, max(2, r//3)
        for color, dy in ((PAD[2], 1), (PAD[0], 0)):
            pygame.draw.ellipse(p.s, color, (x-r, y-tall+dy, 2*r+1, 2*tall))
        p.s.fill(PAD[1], (x-r//2, y-tall, r, 1))
        if flower:
            bloom = lotus(flower, round(flower*1.05))
            p.s.blit(bloom, (x-flower, y-bloom.get_height()+tall//2))
    return p.s, pygame.Surface((w + 2, h), pygame.SRCALPHA)


SPECKS = (-49, 4, 2), (-22, 6, 3), (31, 3, 2), (55, 6, 3), (-88, 5, 3), (84, 4, 2)    # from the middle, rows below the far bank, reach


def bank(p, rng, w, top, feet):
    """Dry ground from row `top` on: moss and fallen petals. A few lotuses float far off."""
    for x, down, r in SPECKS:
        x, y, bloom = x + w//2, top-BANK+down, lotus(r, r)
        p.s.fill(PAD[0], (x-r-1, y, 2*r+3, 1))
        p.s.blit(bloom, (x-r, y-bloom.get_height()+1))
    for x in range(p.w):
        y = top - round(1.3*math.sin(x*.09) + .8*math.sin(x*.23 + 1))
        p.s.fill(MOSS, (x, y, 1, p.h-y))
        p.s.fill(MOSS_LIGHT, (x, y, 1, 1))
        p.s.fill(MOSS_DARK, (x, y-1, 1, 1))
    for _ in range(p.w//5):                  # longer patches toward the front
        x, row = rng.randrange(p.w), rng.randrange(top+3, p.h)
        p.s.fill(rng.choice((MOSS_LIGHT, MOSS_DARK)), (x, row, 2 + (row-top)//4, 1))
    for _ in range(p.w//11):                 # petals
        x, row = rng.randrange(p.w), rng.randrange(top+4, p.h)
        p.s.fill(rng.choice(((244, 158, 190), (228, 116, 160))), (x, row, 2, 1))


def vine(s, points, thick, color, thorns=0):
    """A long one through these points, thinner towards its end. thorns: every so many pixels."""
    points = [points[0], *points, points[-1]]
    way = []
    for a, b, c, d in zip(points, points[1:], points[2:], points[3:]):
        for n in range(48):                  # (a smooth line through all of them)
            t = n/48
            way.append(tuple(.5*(2*b[i] + (c[i]-a[i])*t + (2*a[i]-5*b[i]+4*c[i]-d[i])*t*t + (3*b[i]-a[i]-3*c[i]+d[i])*t**3) for i in (0, 1)))
    size = [thick*(1 - .62*n/len(way)) for n in range(len(way))]
    for more, tone, up in ((1, .55, 0), (0, 1, 0), (-.55, 1.22, .3)):                              # its edge, itself, the light on it
        for (x, y), r in zip(way, size):
            if (r := r/2 + (more if more > 0 else more*r/2)) >= .5:
                pygame.draw.circle(s, dim(color, tone), (round(x), round(y - up*r*2)), max(1, round(r)))
    far = 0
    for n in range(1, len(way)-1):
        far += math.dist(way[n], way[n-1])
        if thorns and far > thorns:
            far, side = 0, 1 if n % 2 else -1
            dx, dy = way[n+1][0]-way[n-1][0], way[n+1][1]-way[n-1][1]
            long = math.hypot(dx, dy) or 1
            (dx, dy), (x, y), out = (dx/long, dy/long), way[n], side*(size[n]/2 + 4)
            pygame.draw.polygon(s, dim(mix(color, (214, 198, 160), .6), .95),
                                [(round(x-dy*i+dx*j), round(y+dx*i+dy*j)) for i, j in ((side*size[n]/2, -1.5), (side*size[n]/2, 1.5), (out, 0))])


def blossom(s, x, y, r, color, heart):
    """A wild one, wide open."""
    for tone, big in ((.5, r+1), (1, r)):
        for n in range(5):
            way = n*math.tau/5 - math.pi/2
            pygame.draw.circle(s, dim(color, tone), (round(x + math.cos(way)*r*.8), round(y + math.sin(way)*r*.8)), round(big*.62))
    pygame.draw.circle(s, heart, (x, y), max(1, round(r*.4)))


def overgrowth(w, h, feet, look="day", dead=False):
    """The Flower Overgrowth is as big as the land: vines and roots from one side to the other. dead: they lie down, dry."""
    foot, mid = feet-6, w//2
    far, near = meadow(w, h, feet, look)
    colors, hills, _, grass = LAND[look]
    p = Pixels(w + 2, h, True)
    p.s.blit(far, (0, 0))
    sag = .42 if dead else 1

    def line(*points):
        return [(mid+x, foot - y*(sag if y > 6 else 1)) for x, y in points]
    haze, green = ((128, 112, 96), (120, 100, 74)) if dead else ((62, 98, 88), (62, 106, 66))
    haze, green = mix(haze, hills, .5), mix(green, hills, .15)
    for points, thick in (((( -100, -4), (-66, 34), (-20, 46), (24, 30), (52, -4)), 9), (((-30, -4), (-6, 26), (40, 48), (84, 40), (110, 8)), 11),
                          (((-84, 60), (-60, 28), (-42, 14), (-46, -4)), 7), (((104, 66), (70, 40), (62, 16), (74, -4)), 9)):
        vine(p.s, line(*points), thick, haze)                                 # far behind, in the haze
    for points, thick in (((( 108, -6), (92, 30), (58, 42), (18, 38), (-14, 28), (-24, 20)), 11),       # it looms over them
                          (((-112, 8), (-84, 24), (-58, 22), (-44, 8), (-50, -3)), 8),
                          (((16, -3), (30, 18), (50, 22), (68, 12), (78, -4)), 7)):
        vine(p.s, line(*points), thick, green, 9)
    ground(p, foot, dim(mix(grass, (98, 84, 66), .5 if dead else .25), .86))
    for points, thick in ((((-104, 1), (-70, 3), (-36, 0), (0, 3), (34, 1), (70, 4), (108, 0)), 5),        # roots
                          (((112, -10), (78, -7), (44, -12), (14, -10)), 6), (((-110, -11), (-76, -9), (-50, -13), (-34, -12)), 5)):
        vine(p.s, line(*points), thick, dim(mix(green, (112, 84, 62), .55), .92), 13)
    for x, y, r in ((58, 32, 6), (-52, 21, 5), (12, 36, 4)):
        blossom(p.s, mid+x, round(foot - y*sag), r, (112, 104, 116) if dead else (74, 128, 204), (88, 72, 84) if dead else (104, 40, 150))
    return p.s, pygame.Surface((w + 2, h), pygame.SRCALPHA)


def rocks(w, h, feet, look="day"):
    """The open land where it is mostly stone."""
    far, near = meadow(w, h, feet, look)
    rng, foot = random.Random("rocks"), feet-6
    grass = LAND[look][3]
    stone = mix(grass, (128, 124, 128), .6)
    near.fill(mix(grass, stone, .5), (0, foot, near.get_width(), h-foot))
    near.fill(dim(stone, 1.1), (0, foot, near.get_width(), 1))
    for x in range(-4, near.get_width(), 17):                 # boulders, behind them
        x, r = x + rng.randint(-4, 4), rng.randint(3, 7)
        color = dim(stone, rng.uniform(.62, .85))
        pygame.draw.circle(near, color, (x, foot), r, draw_top_left=True, draw_top_right=True)
        near.fill(dim(color, 1.2), (x-r//2, foot-r+1, r, 1))
    for _ in range(near.get_width()//4):                      # and what broke off
        x, y = rng.randrange(near.get_width()), rng.randrange(foot+2, h)
        near.fill(dim(stone, rng.choice((.8, 1.12))), (x, y, rng.randint(1, 3), 1))
    return far, near


def guild(w, h, feet, look="day"):
    """The guild's hall: planks, beams, two windows, a banner."""
    rng, foot = random.Random("guild"), feet-6
    p = Pixels(w + 2, h)
    for x in range(0, p.w, 6):               # the wall
        color = dim((116, 84, 66), rng.uniform(.88, 1.04))
        p.s.fill(color, (x, 0, 6, foot))
        p.s.fill(dim(color, .78), (x, 0, 1, foot))
    top = max(3, foot-40)
    p.s.fill((74, 52, 46), (0, top, p.w, 3))                  # beams
    for x in range(w//2 - 75, p.w, 50):
        p.s.fill((82, 58, 50), (x, top, 4, foot-top))
        p.s.fill((104, 74, 60), (x, top, 1, foot-top))
    colors = LAND[look][0]
    for x in (w//2 - 8, w//2 + 38):          # windows
        p.s.fill((74, 52, 46), (x-1, foot-31, 14, 15))
        p.s.fill(colors[1], (x, foot-30, 12, 7))
        p.s.fill(colors[2], (x, foot-23, 12, 6))
        p.s.fill((74, 52, 46), (x+5, foot-30, 1, 13))
        p.s.fill((74, 52, 46), (x, foot-24, 12, 1))
    x = w//2 + 16                            # the banner
    p.s.fill((150, 58, 62), (x, foot-34, 10, 17))
    p.s.fill((226, 186, 96), (x, foot-34, 10, 1))
    p.s.fill((226, 186, 96), (x+4, foot-30, 2, 8))
    p.s.fill((226, 186, 96), (x+2, foot-28, 6, 1))
    ground(p, foot, (124, 90, 68))
    p.s.fill((78, 54, 48), (0, foot-1, p.w, 1))
    for y in range(foot+4, h, 4):            # floor boards
        p.s.fill((106, 76, 60), (0, y, p.w, 1))
    return p.s, pygame.Surface((w + 2, h), pygame.SRCALPHA)


FIELD_LIGHT = 1.5                            # next to a fight
OUTSIDE = "meadow", "camp"                   # sets that are wherever they are


def field(w, h, feet, look, kind):
    """A patch of the map: its battlefield (arena.py), a little lighter."""
    from .arena import arena
    tint = (1, .93, .84) if look == "afternoon" else None
    return (arena(kind, look, LAND[look][0], STARS.get(look, (0, None))[1], w + 2, h, feet-8, FIELD_LIGHT, tint),
            pygame.Surface((w + 2, h), pygame.SRCALPHA))


def nothing(w, h, feet, look):
    """Black all around, as in the bars."""
    s = pygame.Surface((w + 2, h))
    s.fill(PAPER)
    return s, pygame.Surface((w + 2, h), pygame.SRCALPHA)


SETS = {"black": nothing, "street": lambda w, h, feet, look: town(w, h, feet), "meadow": meadow, "camp": meadow, "pond": pond,
        "city": town, "hut": hut, "rocks": rocks, "lotuses": lotuses, "lotus bank": lambda w, h, feet, look: lotuses(w, h, feet, look, True), "overgrowth": overgrowth,
        "withered": lambda w, h, feet, look: overgrowth(w, h, feet, look, True), "guild": guild}
