"""Kroy, Pine and Mia in the main frames that Clest has: stand, dip (the crouch),
low (the lean back that loads), back (planted, feet apart) and a lean forwards.

Their own pictures are images/portraits/*.png. Here they are without what they
hold, because shield, sword, bag and hands float around them, as Clest's do:
a pose(p) puts those in p.back, p.front and p.over (window/wield.py) and gives
(frame, dx, up, face). face: "" or some of "shut", "tight", "open".

ACTIONS is the list of what they can do so far. The cutscenes show them with
show(): gestures.py has pose_as and action for that. RESTS is how somebody
stands there while nothing else is said about them.
"""
import math
import os
from functools import lru_cache

import pygame

from . import attacks as A
from . import wield
from .attacks import BLUE, WHITE, Effect, Step
from .home import CLOSED, OPEN, TIGHT, gloom
from .wield import INK, SKIN, longblade, rows

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images", "portraits")
# the body from the neck down, without anything in or on the hands: rows 10 to 13
KROY = {".": None, "#": INK, "g": (82, 90, 132), "b": (200, 208, 216), "o": (247, 247, 222)}
PINE = {".": None, "#": INK, "i": (82, 90, 132), "f": (200, 208, 216), "g": (255, 255, 255), "h": (222, 140, 123),
        "d": (255, 192, 173), "j": (75, 38, 41), "k": (136, 91, 73), "n": (58, 64, 98)}
WHO = {
    "kroy": (KROY, ("....#g##g#g#....", "....#oggggog#...", "....#boboobg#...", "....#bgbbgb#...."), (82, 90, 132)),
    "pine": (PINE, (".....#ihddj#....", "....#iifggin#...", "....#ijfggjn#...", "....#jjjkkj#...."), (76, 70, 76)),
    "mia": (None, (), (76, 70, 76)),         # (holds nothing in her picture)
}
KEEP = {"kroy": (11, 13), "pine": (11, 13), "mia": (11, 13)}  # the two rows of the body that are left in a crouch
# how far each row of the head and the body goes over: from the top of the hair to the belt
LEAN = {"stand": (0,)*14, "dip": (0,)*14,
        "low": (-3, -3, -3, -2, -2, -2, -2, -2, -2, -1, -1, -1, 0, 0),
        "back": (-2, -2, -2, -2, -2, -2, -2, -2, -2, -1, -1, -1, -1, 0),
        "forward": (3, 3, 3, 3, 3, 3, 2, 2, 2, 2, 1, 1, 1, 0)}


@lru_cache(None)
def picture(name):
    return pygame.image.load(os.path.join(HERE, name + ".png")).convert_alpha()


@lru_cache(None)
def bare(name, face=""):
    """Their picture without what they hold, and with that face."""
    s = picture(name).copy()
    colors, body, _ = WHO[name]
    if name == "kroy":                       # (the rim of his shield is over his chin)
        for x in range(0, 4):
            s.set_at((x, 9), (0, 0, 0, 0))
    if body:
        s.fill((0, 0, 0, 0), (0, 10, 16, 4))
    for j, row in enumerate(body):
        for x, key in enumerate(row):
            if colors[key]:
                s.set_at((x, 10+j), colors[key])
    for word, spots in (("shut", CLOSED), ("tight", TIGHT), ("gone", gloom(s)), ("open", OPEN)):
        if word in face:
            for spot, color in spots.items():
                s.set_at(spot, color)
    return s


@lru_cache(None)
def body(name, frame="stand", face=""):
    """28x16, the corner of their own picture at (4, 0)."""
    s, out = bare(name, face), pygame.Surface((28, 16), pygame.SRCALPHA)
    low = frame in ("dip", "low")
    lean, chosen = LEAN[frame], [*range(10), *KEEP[name]] if low else range(14)
    for n, y in enumerate(chosen):
        out.blit(s, (4 + lean[y], n + 2*low), (0, y, 16, 1))
    if name == "mia":                        # the ends of her long hair hang where they are
        for x in (1, 2, 13, 14):
            out.set_at((4+x, 14), INK)
    boot, wide = WHO[name][2], frame in ("back", "forward")
    first = 2 if frame == "back" else 3 if wide else 5
    last = 9 if frame != "forward" else 11
    out.fill(INK, (4+first, 14, last+3-first, 1))
    out.set_at((4+first+1, 14), boot)
    out.set_at((4+last+1, 14), boot)
    for x in (first + (not wide), last):
        out.fill(INK, (4+x, 15, 2, 1))
    return out


# ---------------------------------------------------------------- what they hold
COLORS = {**wield.STEEL, "f": SKIN, "w": (247, 247, 222), "u": (82, 90, 132), "b": (200, 208, 216), "B": (140, 140, 173),
          "r": (160, 48, 64), "R": (211, 86, 104), "j": (75, 38, 41), "q": (136, 91, 73), "t": (102, 68, 58),
          "o": (247, 247, 222), "h": (160, 48, 64), "g": (247, 247, 222),
          "p": (82, 57, 115), "P": (140, 140, 173), "l": (226, 232, 240),
          "x": (150, 232, 178), "y": (82, 176, 128), "z": (232, 255, 236), "c": (164, 116, 78)}


def glove(p, x, y):
    """Kroy's hand."""
    rows(p.over, x, y, "bb", "bB")


def hand(p, x, y):
    """Pine's hand."""
    rows(p.over, x, y, "ff", "ff")


def shield(to, x, y):
    """As in his picture, seen from the side. (x, y): its corner without the outline."""
    rows(to, x, y, "ooo", "ubb", "uub", "uub", ".u.")


def shield_wide(to, x, y):
    """Turned to whoever stands in front of him."""
    rows(to, x, y, ".ooo.", "obbbu", "obrbu", "orrru", "obrbu", "obbbu", ".bbu.", "..u..")


def blade(to, x, y, deg, long=14):
    longblade(to, x, y, deg, long)


def bag(to, x, y):
    """Pine's, with the flap."""
    rows(to, x, y, "qqq", "jbq", "jjj")


def bag_wide(to, x, y):
    rows(to, x, y, ".qqqqqqq.", "qqqqqqqqq", "jjjjbjjjj", "tjjjjjjjt")


def flask(to, x, y):
    rows(to, x, y, ".c.", ".b.", "xxz", "yxx", "yyx")


def book(to, x, y):
    """Mia's, shut. (x, y): its corner without the outline."""
    rows(to, x, y, "rrro", "rwro", "rrro", "rrro", "jjjo")


def book_open(to, x, y):
    rows(to, x, y, "ooo.ooo", "oPojoPo", "oPojoPo", "ooojooo", "rrrjrrr")


# ---------------------------------------------------------------- the main frames, with what they hold
def kroy_stand(p):
    shield(p.front, 1, 10); glove(p, 14, 10); blade(p.back, 15, 11, 48)
    return "stand", 0, 0, ""


def on_his_back(p):
    """Kroy's sword: the hilt over his shoulder."""
    blade(p.back, 0, 2, -52, 17)


def kroy_rest(p):
    """The sword on his back, a hand free."""
    on_his_back(p); shield(p.front, 1, 10); glove(p, 14, 11)
    return "stand", 0, 0, ""


def kroy_crouch(p):
    on_his_back(p); shield(p.front, 0, 11); glove(p, 15, 12)
    return "dip", 0, 0, ""


def kroy_reach(p):
    """A hand at the hilt."""
    on_his_back(p); shield(p.front, 0, 10); glove(p, 0, 0)
    return "stand", 0, 0, ""


def kroy_bonked(p):
    """Under a book."""
    on_his_back(p); shield(p.front, 0, 11); glove(p, 14, 13)
    return "dip", 0, 0, "tight"


def kroy_dip(p):
    shield(p.front, 0, 10); blade(p.back, 16, 11, -10); glove(p, 15, 11)
    return "dip", 0, 0, ""


def kroy_low(p):
    shield(p.front, -3, 9); blade(p.back, 13, 3, 128); glove(p, 12, 3)
    return "low", 0, 0, ""


def kroy_back(p):
    shield(p.front, -2, 9); blade(p.back, 17, 8, 0); glove(p, 16, 7)
    return "back", 0, 0, ""


def kroy_forward(p):
    shield(p.front, -2, 10); blade(p.back, 19, 9, -14); glove(p, 18, 9)
    return "forward", 0, 0, ""


def pine_stand(p):
    bag(p.front, 2, 11); hand(p, 13, 11)
    return "stand", 0, 0, ""


def pine_dip(p):
    bag(p.front, 1, 11); hand(p, 14, 12)
    return "dip", 0, 0, ""


def pine_low(p):
    bag(p.front, 0, 11); hand(p, 13, 9)
    return "low", 0, 0, ""


def pine_back(p):
    bag(p.front, 0, 10); hand(p, 16, 7)
    return "back", 0, 0, ""


def pine_forward(p):
    bag(p.front, 1, 10); hand(p, 18, 9)
    return "forward", 0, 0, ""


def mia_stand(p):
    book(p.front, 2, 10)                    # (tucked under her arm: no hands to be seen)
    return "stand", 0, 0, ""


def mia_dip(p):
    book(p.front, 1, 10); hand(p, 0, 13); hand(p, 15, 12)
    return "dip", 0, 0, ""


def mia_low(p):
    book(p.front, 0, 11); hand(p, -1, 13); hand(p, 14, 9)
    return "low", 0, 0, ""


def mia_back(p):
    book(p.front, 1, 10); hand(p, 0, 13); hand(p, 17, 7)
    return "back", 0, 0, ""


def mia_forward(p):
    book(p.front, 3, 10); hand(p, 2, 13); hand(p, 19, 9)
    return "forward", 0, 0, ""


# ---------------------------------------------------------------- a few actions: Steps, like Clest's attacks
import math

from . import attacks as A
from .attacks import BLUE, WHITE, Effect, Step

VIOLETS = (164, 128, 226), (238, 228, 255), (112, 84, 176)
GREENS = (150, 232, 178), (232, 255, 236), (82, 176, 128)


# ---- Kroy: a cut from behind his shield
def slash_ready(p):
    """Low, the shield out in front, the sword far back over his head."""
    blade(p.back, 6, 0, 156); glove(p, 5, -1)
    shield_wide(p.front, 15, 6)
    return "low", -3, 0, ""


def slash_cut(p):
    blade(p.back, 19, 9, -14); glove(p, 18, 9)
    shield(p.front, -4, 9)
    return "forward", 6, 0, "open"


def slash_land(p):
    blade(p.back, 17, 11, -14); glove(p, 16, 11)
    shield(p.front, -1, 10)
    return "dip", 3, 0, ""


# ---- Kroy: takes it on the shield, then hits with the shield
def block_brace(p):
    blade(p.front, -2, 11, 188); glove(p, -3, 11)
    shield_wide(p.front, 15, 6)
    return "dip", 0, 0, ""


def block_struck(p):
    blade(p.front, -3, 11, 196); glove(p, -4, 11)
    shield_wide(p.front, 13, 5)
    return "low", -4, 0, "tight"


def block_bash(p):
    blade(p.front, -4, 9, 172); glove(p, -5, 9)
    shield_wide(p.front, 19, 4)
    return "forward", 8, 0, "open"


def block_land(p):
    blade(p.back, 17, 11, 10); glove(p, 16, 11)
    shield(p.front, -1, 10)
    return "dip", 4, 0, ""


# ---- Kroy: very pleased with himself
def boast_load(p):
    blade(p.back, 16, 12, 12); glove(p, 15, 12)
    shield(p.front, -1, 11)
    return "dip", 0, 0, "shut"


def boast_hop(up):
    def pose(p):
        blade(p.back, 16, 1, 84); glove(p, 15, 1)
        shield(p.front, -2, 7)
        return "stand", 0, up, "open"
    return pose


def boast_crow(p):
    blade(p.back, 16, 1, 78); glove(p, 15, 1)
    shield(p.front, -2, 9)
    return "back", 0, 0, "shut open"


# ---- Pine: a spell
def cast_gather(p):
    bag(p.front, 1, 11); hand(p, 12, 12); hand(p, 17, 12)
    return "dip", 0, 0, "shut"


def cast_raise(p):
    bag(p.front, 1, 11); hand(p, 15, 0); hand(p, -1, 1)
    return "back", 0, 0, "open"


def cast_land(p):
    bag(p.front, 1, 12); hand(p, 15, 11); hand(p, -2, 9)
    return "dip", 0, 0, ""


# ---- Pine: throws somebody a flask
def toss_dig(p):
    """A hand in the bag."""
    bag(p.front, 0, 11); hand(p, 2, 9)
    return "dip", 0, 0, ""


def toss_back(p):
    bag(p.front, -1, 11); flask(p.front, -5, -2); hand(p, -4, 2); hand(p, 16, 8)
    return "low", -2, 0, ""


def toss_throw(p):
    bag(p.front, 1, 10); hand(p, 19, 5)
    return "forward", 4, 0, "open"


# ---- Pine: under his bag
def duck_hop(up):
    def pose(p):
        bag(p.front, 1, 10-up//2); hand(p, 15, 6)
        return "stand", -1, up, "open"
    return pose


def duck_hide(shiver, low=0):
    def pose(p):
        bag_wide(p.front, 3, -1+low); hand(p, 1, 1+low); hand(p, 12, 1+low)
        return "dip", shiver, 0, "tight"
    return pose


def duck_peek(p):
    bag_wide(p.front, 2, -3); hand(p, 0, -1); hand(p, 11, -1)
    return "dip", 0, 0, ""


# ---- Mia: any spell of hers (see spell() below)
def spell_gather(p):
    """The light grows over one hand, the book stays under her arm."""
    book(p.front, 1, 10); hand(p, 15, 12)
    return "dip", 0, 0, "shut"


def spell_cast(p):
    book(p.front, 1, 10); hand(p, 0, 13); hand(p, 18, 5)
    return "back", 0, 0, "open"


def spell_hold(p):
    book(p.front, 1, 10); hand(p, 0, 13); hand(p, 17, 6)
    return "back", 0, 0, ""


# ---- Mia: writes it down, and shuts the book on it
def note(n, up=0):
    """n: how far along the line her pen is."""
    def pose(p):
        book_open(p.front, 13, 8)
        for i in range(4):                   # a white quill
            p.over[17+n+i//2, 7-i-up] = "l"
        hand(p, 16+n, 8-up); hand(p, 12, 12)
        return "stand", 0, 0, ""
    return pose


def note_shut(p):
    book(p.front, 16, 8); hand(p, 14, 10); hand(p, 19, 10)
    return "dip", 0, 0, "tight"


def note_done(p):
    book(p.front, 2, 10)                    # (tucked under her arm: no hands to be seen)
    return "stand", 0, 0, "shut"


# ---- Mia: "Be quiet, Kroy."
def bonk_ready(p):
    book(p.front, -3, -4); hand(p, -3, 0); hand(p, 15, 10)
    return "low", -1, 0, ""


def bonk_hit(p):
    rows(p.front, 21, 0, "ooooo", "rrrrj", "rwrrj", "rrrrj"); hand(p, 19, 2); hand(p, -1, 11)
    return "forward", 6, 0, "tight"


def bonked(shiver):
    """Whoever it is, under it (Kroy)."""
    def pose(p):
        shield(p.front, 14, 10); blade(p.front, -2, 12, 186); glove(p, -3, 11)
        return "dip", shiver, 0, "tight"
    return pose


# ---------------------------------------------------------------- effects
def dots(o, spots, color):
    for x, y in spots:
        o.set_at((round(x), round(y)), color)


def ball(o, x, y, r, colors=GREENS):
    for color, k in ((colors[2], 1), (colors[0], .72), (colors[1], .4)):
        if r*k >= .5:
            pygame.draw.circle(o, color, (round(x), round(y)), round(r*k))


def gathering(o, x, y, t, aim, colors=GREENS):
    """Lights run into two hands."""
    for i in range(20):
        k = (t*2.1 + i*i*.37) % 1
        w, r = math.pi*(i*.618 % 1) - .1, 19*(1-k)**1.3 + 2
        o.set_at((round(x+15.5+r*math.cos(w)), round(y+10-r*math.sin(w))), colors[i % 2])
    ball(o, x+15.5, y+10, 1 + 2.2*min(1, t/.5) + .4*math.sin(t*30), colors)


def released(o, x, y, t, aim, colors=GREENS, at=(7, -7)):
    """Over a head, or a hand: it bursts into a ring, and the lights come down slowly."""
    x, y, floor = x+at[0]-7, y+at[1]+7, y+15
    k = min(1, t/.4)
    if t < .16:
        ball(o, x+7, y-7, 6*math.sin(math.pi*min(1, .35+t/.24)), colors)
    if t < .4:
        rx, ry = 6+24*k**.55, 2+7*k**.55
        for i in range(140):
            w = i*math.tau/140
            for n in range(max(1, round(2.4*(1-k)))):
                o.set_at((round(x+7+(rx-n)*math.cos(w)), round(y-6+(ry-n)*math.sin(w))), colors[1] if n == 0 else colors[0])
    for i in range(16):
        w, r = i*2.4, (8 + i*7 % 15)*min(1, t/.18)**.6
        down = 26*max(0, t-.1)**1.5*(1 + .3*(i % 3))
        if t < .5+.02*i and y-8+r*.5*math.sin(w)+down < floor:
            o.fill(colors[i % 3], (round(x+7+r*1.4*math.cos(w)), round(y-8+r*.5*math.sin(w)+down), 1, 1 + (i % 4 == 0)))


def ward(long):
    """A dome comes up around her, a light runs over it, and it goes out from the top."""
    def draw(o, x, y, t, aim):
        k = min(1, t/.14)
        k = k*(2-k)
        rx, ry, cx, foot = 5+18*k, 6+20*k, x+8, y+15
        gone = max(0, (t-long+.25)/.25)
        for i in range(260):
            w = math.pi*i/259
            c, s = math.cos(w), math.sin(w)
            if s > 1-gone*1.05:
                continue
            shine = abs((i/259 - (t*1.5-.25)) % 1) < .09
            for n in range(3 if shine or t < .1 else 2):
                o.set_at((round(cx-(rx-n)*c), round(foot-(ry-n)*s)), VIOLETS[1] if n == 0 or t < .1 or shine else VIOLETS[0])
        if .1 < t and not gone:              # a net of runes on it, very thin
            for i in range(7):
                a = (i+.5)/7*math.pi
                for r in (.62, .82):
                    px, py = round(cx-rx*r*math.cos(a)), round(foot-ry*r*math.sin(a))
                    if (i + int(t*6) + (r > .7)) % 3 == 0 and py < foot-1:
                        dots(o, ((px, py), (px+1, py), (px, py+1), (px-1, py), (px, py-1)), VIOLETS[2])
                        o.set_at((px, py), VIOLETS[1])
        if t < .22:                          # and a push along the ground
            A.waves(o, cx, foot, t, .9)
    return draw


def snap(o, x, y, t, aim):
    """A book shuts."""
    if t < .13:
        for i, j in ((-1, -.8), (1, -.8), (0, -1.1), (1.2, 0)):
            for r in range(2+round(t*20), 5+round(t*30)):
                o.set_at((round(x+18+i*(r+2)), round(y+9+j*(r+2))), WHITE)


def bonk(o, x, y, t, aim):
    """The book on a helmet."""
    if t < .08:
        for i, j in ((1, 0), (-1, 0), (0, -1), (.7, -.7), (-.7, -.7)):
            for r in range(3, 8):
                o.set_at((round(x+30+i*r*1.3), round(y+3+j*r)), WHITE)
    A.sparks(o, x+30, y+3, t, 8, 6, 90, 70)


def giddy(x0, y0):
    """Stars go around a head."""
    def draw(o, x, y, t, aim):
        for i in range(3):
            w = t*7 + i*math.tau/3
            px, py = round(x+x0+8*math.cos(w)), round(y+y0+2.4*math.sin(w))
            dots(o, ((px-1, py), (px+1, py), (px, py-1), (px, py+1)), (247, 211, 62))
            o.set_at((px, py), WHITE)
    return draw


def incoming(at, reach):
    """An arrow from our right, and what is left of it on the shield."""
    def draw(o, x, y, t, aim):
        if t < at:
            head = round(x+reach+(at-t)*560)
            for i in range(16):
                o.set_at((head+i, y+9), A.WOOD if i < 10 else BLUE)
            for i in (9, 10):
                o.fill(A.FLETCH, (head+i, y+8, 1, 3))
            o.fill(WHITE, (head-1, y+9, 2, 1))
        else:
            u, x = t-at, x-6                 # (it pushes him back)
            A.sparks(o, x+reach, y+9, u, 5, 9, 20, 70)
            if u < .07:
                for i, j in ((1, 0), (0, 1), (0, -1), (.7, .7), (.7, -.7)):
                    for r in range(7):
                        o.set_at((round(x+reach+i*r), round(y+9+j*r)), WHITE)
            if u < .32:                      # the arrow spins away
                w, cx, cy = u*22, x+reach+4+34*u, y+7-70*u+230*u*u
                if cy < y+15:
                    for r in range(-4, 5):
                        o.set_at((round(cx+r*math.cos(w)), round(cy+r*math.sin(w))), A.FLETCH if r > 2 else A.WOOD)
    return draw


def bashed(o, x, y, t, aim):
    """The air in front of the shield."""
    q = min(1, t/.18)
    for n, back in ((3.4, 0), (1.6, 5)):
        for i in range(120):
            w = math.radians(-78+156*i/119)
            fat = n*(1-q)*math.cos(w*.9)
            for r in range(max(0, round(fat))+1):
                j = round(y+7-(8+4*q-.3*r)*math.sin(w))
                if j < y+16:
                    o.set_at((round(x+27+q*9-back+(5-r)*math.cos(w)), j), WHITE if r < fat*.6 else BLUE)


def thrown(long, x1, y1):
    """The flask, over to whoever it is for, and what it does there."""
    def draw(o, x, y, t, aim):
        k = t/long
        if k < 1:
            cx, cy, w = x+20+(x1-20)*k, y+4+(y1-4)*k-15*math.sin(math.pi*k), int(k*8) % 4
            s = pygame.Surface((5, 7), pygame.SRCALPHA)
            q = {}
            flask(q, 1, 1)
            for (i, j) in q:
                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    s.set_at((i+a, j+b), INK)
            for spot, key in q.items():
                s.set_at(spot, COLORS[key])
            s = pygame.transform.rotate(s, -90*w)
            o.blit(s, (round(cx)-s.get_width()//2, round(cy)-s.get_height()//2))
            return
        u = t-long
        if u < .1:
            ball(o, x+x1, y+y1, 7*(1-u/.14))
        for i in range(18):
            w = i*2.4
            r = (5 + i*5 % 9)*min(1, u/.12)**.5
            up = 26*max(0, u-.08)*(.6+.2*(i % 3))
            if u < .45+.02*i:
                o.fill(GREENS[i % 3], (round(x+x1+r*math.cos(w)), round(y+y1+3+r*.7*math.sin(w)-up), 1, 1+(i % 3 == 0)))
    return draw


def stone(hit, top):
    """Falls on his bag at `hit`, and rolls off."""
    def draw(o, x, y, t, aim):
        u = t-hit
        cy = y+top-4-(240*(hit-t)*(.5+(hit-t))) if u < 0 else y+top-4-60*u+260*u*u
        cx = x+8 if u < 0 else x+8+38*u
        if cy < y+13:
            cx, cy = round(cx), round(cy)
            o.fill(INK, (cx-2, cy-1, 6, 4)); o.fill(INK, (cx-1, cy-2, 4, 6))
            o.fill((150, 146, 150), (cx-1, cy-1, 4, 4)); o.fill((190, 186, 188), (cx-1, cy-1, 2, 2)); o.fill((112, 108, 118), (cx+1, cy+2, 2, 1))
        if 0 < u < .1:
            for i, j in ((-1, -.5), (1, -.5), (-.6, -1), (.6, -1)):
                for r in range(3, 7):
                    o.set_at((round(x+8+i*(r+4)), round(y+top+j*r)), WHITE)
    return draw


def star(o, x, y, t):
    """A glint on a point."""
    n = 6*math.sin(math.pi*min(1, t/.28))
    for i in range(-round(n), round(n)+1):
        o.set_at((x+i, y), WHITE if abs(i) < n*.6 else BLUE)
        o.set_at((x, y+i), WHITE if abs(i) < n*.6 else BLUE)


def spell(fx, long=1.3, colors=VIOLETS, gather=.6):
    """Mia casts: how she looks for every spell. The lights gather over her hand
    in its colors, then she throws the hand out and fx (an Effect's draw, long
    seconds) is the spell itself."""
    return (Step("prepare", spell_gather, gather, fx=(Effect(lambda *a: gathering(*a, colors), gather),)),
            Step("hit", spell_cast, .22, fx=(Effect(fx, long),)),
            Step("hit", spell_hold, max(.1, long-.22)),
            Step("recover", mia_dip, .16))


# who -> action -> its Steps. Seconds are real ones here: attacks.SPEED doesn't touch them.
ACTIONS = {
    "kroy": {
        "slash": (Step("prepare", slash_ready, .3),
                  Step("hit", slash_cut, .3, .06, (Effect(A.trail((-14, -6), (33, 13), 1, 8, (12, 8)), .19),)),
                  Step("recover", slash_land, .22)),
        "block": (Step("prepare", block_brace, .5, fx=(Effect(incoming(.5, 20), 1.),)),
                  Step("prepare", block_struck, .3),
                  Step("hit", block_bash, .3, .03, (Effect(bashed, .18),)),
                  Step("recover", block_land, .24)),
        "boast": (Step("prepare", boast_load, .2),
                  *(Step("prepare", boast_hop(up), .05) for up in (3, 6, 7, 6, 3)),
                  Step("prepare", boast_load, .1),
                  Step("hit", boast_crow, .95, fx=(Effect(lambda o, x, y, t, aim: 0 < t-.08 < .3 and star(o, x+19, y-13, t-.08), .4),)),),
        # the same with the sword from his back, and there again
        "cheer": (Step("prepare", kroy_reach, .2),
                  *(Step("prepare", boast_hop(up), .05) for up in (3, 6, 7, 6, 3)),
                  Step("hit", boast_crow, .95, fx=(Effect(lambda o, x, y, t, aim: 0 < t-.08 < .3 and star(o, x+19, y-13, t-.08), .4),)),
                  Step("recover", kroy_reach, .2)),
    },
    "pine": {
        "cast": (Step("prepare", cast_gather, .75, fx=(Effect(gathering, .75),)),
                 Step("hit", cast_raise, .8, fx=(Effect(released, .8),)),
                 Step("recover", cast_land, .18)),
        "toss": (Step("prepare", toss_dig, .3),
                 Step("prepare", toss_back, .32),
                 Step("hit", toss_throw, .42, fx=(Effect(thrown(.4, 50, 3), 1.25),)),),
        "duck": (*(Step("prepare", duck_hop(up), .05) for up in (3, 5, 5, 3)),
                 *(Step("hit", duck_hide(n % 2), .06, fx=(Effect(stone(.4, -2), 1.),) if n == 0 else ()) for n in range(7)),
                 Step("hit", duck_hide(0, 1), .1),
                 *(Step("hit", duck_hide(n % 2), .06) for n in range(8)),
                 Step("recover", duck_peek, .5)),
    },
    "mia": {
        "ward": spell(ward(1.3)),
        "notes": (*(Step("prepare", note(n % 4, n % 2), .09) for n in range(12)),
                  Step("prepare", note(3, 2), .3),
                  Step("hit", note_shut, .2, fx=(Effect(snap, .13),)),
                  Step("recover", note_done, .6)),
        "bonk": (Step("prepare", bonk_ready, .34),
                 Step("hit", bonk_hit, .42, .02, (Effect(bonk, .2), Effect(giddy(30, 1), 1.3))),
                 Step("recover", mia_dip, .16),
                 Step("recover", note_done, .75)),
    },
}


# ---------------------------------------------------------------- in a cutscene
RESTS = {"kroy": kroy_rest, "mia": mia_stand}
NECK = 11                                    # rows of the head


def looks(pose, own):
    """The face for a stage's pose: its own, unless somebody shuts their eyes or talks."""
    eyes = {True: " ".join(word for word in own.split() if word != "open"), False: "shut", "tight": "tight", "gone": "gone"}[pose.eyes]
    return (eyes + " open").strip() if pose.mouth or "open" in own else eyes


@lru_cache(256)
def drawn(who, shape, pose, nod, px, light):
    """The picture of one of them, as attacks.posed(): with SIDE, TOP and LOW around it."""
    p = wield.Pixels()
    frame, _, _, own = shape(p)
    s, head = body(who, frame, looks(pose, own)), pygame.Surface((28, 16), pygame.SRCALPHA)
    down = nod or pose.dip or abs(pose.lean) > 1
    head.blit(s, (0, NECK), (0, NECK, 28, 16-NECK))
    for y in range(NECK):
        head.blit(s, (round(pose.lean*(1 - y/NECK*.6)), y+down), (0, y, 28, 1))
    out = wield.layer(p.back, COLORS, A.SIDE, A.TOP, A.LOW)
    out.blit(head, (A.SIDE-4, A.TOP))
    for spots in (p.front, *(() if pose.away else (p.over,))):       # (their hands float somewhere else)
        out.blit(wield.layer(spots, COLORS, A.SIDE, A.TOP, A.LOW), (0, 0))
    out = pygame.transform.flip(out, bool(pose.left), False)
    out.fill([round(255*min(1, v)) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
    wide = out.get_width()*px*pose.thin//4
    return pygame.transform.scale(out, (wide, out.get_height()*px))


def now(pose):
    """(the shape they are in, the effects of what they do) at this moment."""
    going = pose.act and A.moment(A.Attack(pose.act[0]), pose.act[1])
    return (going[0].pose, going[1]) if going else (pose.shape, [])


def ahead(pose):
    """How far from their place that is, and how high."""
    _, dx, up, _ = now(pose)[0](wield.Pixels())
    return -dx if pose.left else dx, up


def show(target, who, pose, x, y, px, light, nod=False):
    """(x, y): where the corner of their own picture would be, in that pose's place."""
    shape, effects = now(pose)
    dx, up = ahead(pose)
    s = drawn(who, shape, pose._replace(act=None, up=0, dx=0, left=bool(pose.left)), nod, px, tuple(round(v, 2) for v in light))
    target.blit(s, (x + (8+dx)*px - s.get_width()//2, y - (A.TOP+up)*px))
    for fx, t in effects:
        A.glare(target, fx, t + A.EARLY, x, y, px, None, bool(pose.left))


if __name__ == "__main__":
    for name, all_ in ACTIONS.items():
        print(f"{name:6}{', '.join(all_)}")
