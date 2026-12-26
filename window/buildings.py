"""The buildings and street things of a tilted city (town.py puts them there).

Every service of a city has a building of its own shape: BUILDINGS, by place
key (city.PLACES). To give a new service one, write a function and add it
there; until then it gets a plain house with a blank sign.

A building is drawn once per time of day by a function on a Site, which knows
where things are: a runs to the lower right, b to the lower left, both from
-.5 to .5 across the lot, z is the height in pixels. Walls show on the side
of the greatest a ("right") and of the greatest b ("left").
"""
import math
import random
from collections import namedtuple

import pygame

from .land import Pixels, dim, mix, tinted
from .land import tree as land_tree

W, H = 18, 9                                 # half a city patch (town.py)
OX, OY = 32, 46                              # where a lot's middle is on its picture
SIZE = OX*2 + 1, OY + 24
WARM, EMBER = (250, 206, 116), (244, 132, 54)
DARK_GLASS, SHUT = (66, 84, 104), (54, 46, 44)
WOOD, STONE, PLASTER = (122, 88, 58), (138, 136, 136), (206, 190, 158)

# How the houses of a city are built: (walls, texture, roofs, on stilts)
Style = namedtuple("Style", "wall texture roofs stilts", defaults=(False,))
STYLES = {"The City": Style(PLASTER, "timber", ((164, 84, 60), (150, 92, 62), (142, 74, 58))),
          "Gullhaven": Style((196, 200, 196), "boards", ((92, 118, 138), (108, 126, 134), (82, 104, 124))),
          "Reedhollow": Style((132, 98, 64), "boards", ((164, 142, 82), (150, 128, 74), (172, 150, 92)), True),
          "Cairnmoor": Style((142, 142, 138), "brick", ((92, 98, 112), (104, 104, 112), (84, 92, 104)))}
Picture = namedtuple("Picture", "surface lights smokes")


class Site:
    """One lot. k: how much of the patch it takes; tall: of the full height."""

    def __init__(self, look, is_open, k=.66, tall=1, style=STYLES["The City"], seed=0):
        self.p = Pixels(*SIZE, True)
        self.look, self.open, self.k, self.tall, self.style = look, is_open, k, tall, style
        self.dark = look != "day"
        self.rng = random.Random(f"{seed}")
        self.lights, self.smokes = [], []    # (x, y, size, color), (x, y, color)

    def put(self, x, y, color):
        self.p.put(x, y, tinted(color, self.look))

    def lit(self, x, y, color):
        """A pixel with its own light."""
        self.p.put(x, y, color)

    def glow(self, x, y, size=9, color=WARM):
        self.lights.append((round(x - OX), round(y - OY), size, color))

    def smoke(self, a, b, z, color=(176, 172, 170)):
        x, y = self.at(a, b, z)
        self.smokes.append((round(x - OX), round(y - OY), color))

    def at(self, a, b, z=0):
        return OX + (a-b)*W*self.k, OY + (a+b)*H*self.k - z*self.tall

    # ---- solid shapes
    def ground(self, a0, a1, b0, b1, color, rough=.06, z=0):
        """A flat piece of ground, or a slab's top."""
        step = .45 / (W*self.k)
        a = a0
        while a <= a1:
            b = b0
            while b <= b1:
                c = color(a, b) if callable(color) else color
                self.put(*self.at(a, b, z), dim(c, 1 + self.rng.uniform(-rough, rough)))
                b += step
            a += step

    def wall(self, side, a, b0, b1, z0, z1, color, texture):
        """The face at a (right) or b (left) from b0 to b1."""
        right = side == "right"
        ends = [self.at(a, b, z0) if right else self.at(b, a, z0) for b in (b0, b1)]
        x0, x1 = sorted(round(e[0]) for e in ends)
        ya, yb = (e[1] for e in sorted(ends))
        tall = max(1, round((z1-z0)*self.tall))
        shade = 1 if right else .74
        for x in range(x0, x1 + 1):
            foot = round(ya + (yb-ya)*(x-x0)/max(1, x1-x0))
            for j in range(tall + 1):
                k = shade * (1 if j else .8)
                if texture == "brick":
                    k *= .84 if j % 3 == 0 or (x + (j//3)*2) % 4 == 0 else 1.04
                elif texture == "boards":
                    k *= .86 if x % 3 == 0 else 1
                elif texture == "timber":
                    k *= .52 if j in (0, tall) or x in (x0, x1) or (x-x0) % 6 == 0 else 1
                elif texture == "logs":
                    k *= .8 if j % 2 else 1.05
                self.put(x, foot - j, dim(color, k))
        return x0, x1, ya, yb, tall

    def box(self, a0, a1, b0, b1, z0, z1, color, texture=None, top=None):
        self.wall("left", b1, a0, a1, z0, z1, color, texture)
        self.wall("right", a1, b0, b1, z0, z1, color, texture)
        self.ground(a0, a1, b0, b1, top or dim(color, 1.12), .04, z1)

    def shape(self, a0, a1, b0, b1, z0, height, color, rows=2):
        """Anything with a height at every spot (roofs, domes, tents, heaps),
        lit from the right. color: one, or fn(a, b, z)."""
        step = .4 / (W*self.k)
        n, m = max(2, math.ceil((a1-a0)/step)), max(2, math.ceil((b1-b0)/step))
        for total in range(n + m + 1):
            for i in range(max(0, total-m), min(n, total) + 1):
                a, b = a0 + (a1-a0)*i/n, b0 + (b1-b0)*(total-i)/m
                z = height(a, b)
                if z is None:
                    continue
                near = [height(min(a1, a+.03), b), height(a, min(b1, b+.03))]
                da, db = ((z - v)*self.tall/(.03*W*self.k) if v is not None else 1.2 for v in near)
                light = max(.5, min(1.18, .92 + .16*max(-1, min(1, da)) - .26*max(-1, min(1, db))))
                c = color(a, b, z) if callable(color) else color
                if rows and round(z*self.tall) % rows == 0:
                    light *= .9
                c = dim(c, light * self.rng.uniform(.96, 1.04))
                x, y = self.at(a, b, z0 + z)
                self.put(x, y, c)
                self.put(x, y+1, dim(c, .92))

    def gable(self, a0, a1, b0, b1, z0, tall, color, along="a", wall=None, over=.05, rows=2):
        """A roof with its ridge along a or b; wall: fills the gable end."""
        lo, hi = (b0, b1) if along == "a" else (a0, a1)
        half = (hi-lo)/2 + over
        mid = (lo+hi)/2

        def height(a, b):
            return tall * (1 - abs((b if along == "a" else a) - mid)/half)
        if wall:
            end = a1 if along == "a" else b1
            for i in range(41):
                v = lo + (hi-lo)*i/40
                top = height(0, v) if along == "a" else height(v, 0)
                x, y = self.at(end, v, z0) if along == "a" else self.at(v, end, z0)
                for j in range(round(top*self.tall) + 1):
                    self.put(x, y-j, dim(wall, 1 if along == "a" else .74))
        self.shape(a0-over, a1+over, b0-over, b1+over, z0, height, color, rows)

    def hip(self, a0, a1, b0, b1, z0, tall, color, over=.05, rows=2):
        ma, mb, ha, hb = (a0+a1)/2, (b0+b1)/2, (a1-a0)/2 + over, (b1-b0)/2 + over
        self.shape(a0-over, a1+over, b0-over, b1+over, z0,
                   lambda a, b: tall * (1 - max(abs(a-ma)/ha, abs(b-mb)/hb)), color, rows)

    def cone(self, a, b, r, z0, tall, color, power=1., rows=2):
        def height(u, v):
            d = math.hypot(u-a, v-b) / r
            return tall * (1 - d**power) if d <= 1 else None
        self.shape(a-r, a+r, b-r, b+r, z0, height, color, rows)

    def drum(self, a, b, r, z0, z1, color, texture=None):
        """A round wall."""
        x, y = self.at(a, b, z0)
        rx, ry, tall = r*W*self.k*1.41, r*H*self.k*1.41, round((z1-z0)*self.tall)
        for dx in range(-round(rx), round(rx)+1):
            foot = y + ry*math.sqrt(max(0, 1 - (dx/rx)**2))
            for j in range(tall + 1):
                k = .74 + .34*(dx/rx + 1)/2
                if texture == "brick":
                    k *= .84 if j % 3 == 0 or (dx + (j//3)*2) % 4 == 0 else 1.04
                elif texture == "boards":
                    k *= .86 if dx % 3 == 0 else 1
                self.put(x+dx, round(foot)-j, dim(color, k))

    # ---- details
    def spot(self, side, edge, v, z):
        """A place on a wall: v along it, z up."""
        return self.at(edge, v, z) if side == "right" else self.at(v, edge, z)

    def window(self, side, edge, v, z, wide=2, tall=3, shines=None):
        """Lit when it's dark out and somebody is up: all of them in an open
        place, one in a closed one."""
        x, y = self.spot(side, edge, v, z)
        x, y = round(x), round(y)
        warm = WARM
        if shines is None:
            shines = self.open                   # a closed place is dark
        slope = .5 if side == "left" else -.5
        for i in range(-1, wide + 1):
            for j in range(-1, tall + 1):
                yy = y + round((i - wide/2)*slope) - j
                if i in (-1, wide) or j in (-1, tall):
                    self.put(x+i, yy, dim(WOOD, .62))
                elif self.dark and shines:
                    self.lit(x+i, yy, warm if j else dim(warm, .84))
                else:
                    self.put(x+i, yy, DARK_GLASS if j < tall-1 else dim(DARK_GLASS, 1.5))
        if self.dark and shines:
            self.glow(x + wide/2, y - tall/2, 4, dim(WARM, .7))

    def door(self, side, edge, v, wide=4, tall=6, color=(96, 62, 42), z=0):
        x, y = (round(c) for c in self.spot(side, edge, v, z))
        slope = .5 if side == "left" else -.5
        for i in range(-1, wide+1):
            for j in range(tall + 1):
                yy = y + round((i - wide/2)*slope) - j
                edgy = i in (-1, wide) or j == tall
                if self.open and self.dark and not edgy:
                    self.lit(x+i, yy, dim(WARM, .62 + .06*j))
                else:
                    self.put(x+i, yy, dim(WOOD, .55) if edgy else dim(color, .8 if i % 2 else 1))
        if self.open and self.dark:
            self.glow(x + wide/2, y - 1, 7, dim(WARM, .8))

    def chimney(self, a, b, z0, z1, color=(120, 104, 98), size=.07, smoke=True):
        self.box(a-size, a+size, b-size, b+size, z0, z1, color, "brick", (52, 46, 46))
        if smoke and self.open:
            self.smoke(a, b, z1 + 1)

    def drawing(self, rows, colors, x, y, lit=()):
        """A little drawing; (x, y) is its bottom middle."""
        x, y = round(x) - len(rows[0])//2, round(y) - len(rows) + 1
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    (self.lit if c in lit else self.put)(x+i, y+j, colors[c])

    def sign(self, name, a, b, z=0, post=5):
        """A board on a post with the picture of the trade."""
        x, y = (round(c) for c in self.at(a, b, z))
        rows = EMBLEMS[name]
        w, h = len(rows[0]) + 2, len(rows) + 2
        for j in range(post):
            self.put(x, y-j, dim(WOOD, .7))
        top = y - post - h + 1
        for j in range(h):
            for i in range(w):
                edge = i in (0, w-1) or j in (0, h-1)
                self.put(x - w//2 + i, top + j, WOOD if edge else (44, 38, 40))
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    color = INK[c]
                    self.p.put(x - w//2 + 1 + i, top + 1 + j,
                               mix(tinted(color, self.look), color, .5) if self.dark else color)

    def made(self):
        return Picture(self.p.s, self.lights, self.smokes)


INK = {"w": (240, 240, 236), "s": (178, 194, 208), "g": (242, 194, 72), "b": (88, 134, 216), "r": (216, 78, 66),
       "o": (232, 146, 62), "n": (150, 102, 58), "l": (98, 184, 88), "t": (78, 200, 202), "p": (166, 108, 206),
       "k": (78, 80, 92), "m": (150, 152, 162)}
EMBLEMS = {
    "weaponsmith": ("....ss", "...ss.", "g.ss..", ".gs...", "n.g..."),
    "armorsmith": ("bbwbb", "bbwbb", "wwwww", "bbwbb", ".bwb.", "..b.."),
    "goldsmith": ("..t..", ".tw..", ".ggg.", "g...g", "g...g", ".ggg."),
    "exotic": (".pp.", "p..p", "..p.", ".p..", "....", ".p.."),
    "apothecary": ("..w..", "..w..", ".wlw.", "wlllw", "wlwlw", ".www."),
    "informant": (".wwww.", "wwppww", "wpkkpw", "wwppww", ".wwww."),
    "trader": (".o.o.", "..r..", ".ooo.", "ooooo", "ooooo", ".ooo."),
    "guild": ("wwwww", "wkkkw", "wwwww", "wkkww", "wwwww", "..r.."),
    "cookshop": (".w.w..", "..w.w.", "mmmmmm", ".kkkk.", ".kkkk.", ".r.or."),
    "inn": ("n.....", "nww...", "nwbbbn", "nnnnnn", "n....n"),
    "harbor": ("..m..", ".mmm.", "..m..", "m.m.m", "mmmmm", "..m.."),
    "fishmonger": ("......", "s.sss.", "sssswk", "s.sss.", "......"),
    "saltworks": ("..w..", ".www.", ".wsw.", "wwwsw", "wwsww"),
    "peatcutter": (".nn.nn", ".nn.nn", "......", "nn.nn.", "nn.nn."),
    "herbalist": ("..l..", ".ll.l", "..lll", "l.l..", "lll..", "..n.."),
    "smeltery": ("..o..", ".oo..", ".ogo.", "ooggo", "oggoo", ".ooo."),
    "runewright": ("t...t", "tt.t.", "t.t..", "tt.t.", "t...t"),
}


# ---------------------------------------------------------------- shared parts
def body(s, a0=-.5, a1=.5, b0=-.5, b1=.5, tall=9, wall=None, texture=None):
    """The walls of a house, on legs in a city on stilts."""
    wall, texture = wall or s.style.wall, texture or s.style.texture
    s.ground(a0-.12, a1+.16, b0-.12, b1+.16, lambda a, b: (60, 54, 50), .03)      # its shadow
    s.box(a0, a1, b0, b1, 0, tall, wall, texture)


def crate(s, a, b, size=.09, color=(150, 112, 70), z=0, tall=3):
    s.box(a-size, a+size, b-size, b+size, z, z+tall, color, "logs")


def barrel(s, a, b, z=0):
    x, y = (round(c) for c in s.at(a, b, z))
    for j, row in enumerate((".dd.", "bbll", "kkkk", "bbll", "bbll")):
        for i, c in enumerate(row):
            if c != ".":
                s.put(x-2+i, y-4+j, {"d": (92, 66, 44), "b": (118, 82, 52), "l": (152, 108, 68), "k": (84, 82, 84)}[c])


def awning(s, a0, a1, b0, b1, z, colors, front=3):
    """A striped cloth on posts, sloping to the lower left."""
    for a, b in ((a0, b1), (a1, b1), (a1, b0)):
        x, y = s.at(a, b)
        for j in range(round((z - front*(b > b0))*s.tall)):
            s.put(x, y-j, dim(WOOD, .8))
    wide = (a1-a0)/6
    s.shape(a0, a1, b0, b1, z-front, lambda a, b: front*(b1-b)/(b1-b0),
            lambda a, b, z: colors[int((a-a0)/wide) % 2], 0)
    for i in range(round((a1-a0)*W*s.k)+1):              # its fringe
        a = a0 + i/(W*s.k)
        x, y = s.at(a, b1, z-front)
        for j in range(1, 3):
            s.put(x, y+j, dim(colors[int((a-a0)/wide) % 2], .74 if j == 1 else .62))


# ---------------------------------------------------------------- houses and services
def house(s):
    roof = s.rng.choice(s.style.roofs)
    along = s.rng.choice("ab")
    a1, b1 = (.5, .36) if along == "a" else (.36, .5)
    body(s, -.5, a1, -.5, b1, 8)
    s.door("right", a1, 0, 3, 5)
    s.window("left", b1, .1, 3, shines=True)
    s.window("left", b1, -.28, 3, shines=False)
    s.gable(-.5, a1, -.5, b1, 8, 8, roof, along, s.style.wall)
    s.chimney(-.2, -.2, 10, 19, smoke=False)


def weaponsmith(s):
    """A dark forge under a slate roof, its fire open to the street."""
    body(s, -.5, .5, -.5, .5, 9, (116, 112, 116), "brick")
    s.chimney(-.3, -.36, 0, 27, (104, 96, 98), .13)
    s.window("right", .5, -.25, 3)
    x, y = (round(c) for c in s.at(-.02, .5))
    for i in range(-3, 4):                               # the forge's mouth
        for j in range(7 - (abs(i) == 3)):
            yy = y + round(i*.5) - j
            if s.open and j < 4 - abs(i)//2:
                s.lit(x+i, yy, (255, 206, 104) if j < 2 and abs(i) < 2 else EMBER)
            else:
                s.put(x+i, yy, (40, 34, 36))
    if s.open:
        s.glow(x, y-1, 11 if s.dark else 6, EMBER)
    s.gable(-.5, .5, -.5, .5, 9, 8, (82, 88, 104), "a", (116, 112, 116))
    s.drawing(("aaaa", ".aa.", "aaaa"), {"a": (74, 78, 90)}, *s.at(.1, .8))        # an anvil
    s.sign("weaponsmith", .72, .26)


def armorsmith(s):
    """Blue roof and a suit of plate by the door."""
    body(s, -.5, .5, -.5, .5, 11, (150, 146, 142), "brick")
    s.door("right", .5, .1, 3, 6)
    s.window("left", .5, .16, 5, 3)
    s.window("left", .5, -.24, 5, 3)
    s.hip(-.5, .5, -.5, .5, 11, 9, (66, 104, 172))
    s.drawing((".mm.", "mwwm", "bmmb", ".mm.", ".kk."), {"m": (164, 172, 184), "w": (52, 56, 66),
              "b": (74, 118, 196), "k": (104, 108, 118)}, *s.at(.68, -.34))
    s.sign("armorsmith", .74, .4)


def goldsmith(s):
    """Small and rich: white walls under a golden dome."""
    body(s, -.44, .44, -.44, .44, 11, (222, 214, 196), "plain")
    s.ground(-.46, .46, -.46, .46, (190, 146, 66), .05, 11)
    s.door("right", .44, 0, 3, 7, (60, 92, 102))
    for v in (-.2, .2):
        s.window("left", .44, v, 4, 2, 4)
    s.drum(0, 0, .3, 11, 14, (212, 200, 176))
    s.cone(0, 0, .36, 14, 9, (222, 172, 70), 2.2, 3)
    x, y = s.at(0, 0, 23)
    for j in range(4):
        s.put(x, y-j, (250, 216, 120))
    s.put(x, y-4, (110, 220, 220))
    s.sign("goldsmith", .74, .3)


def exotic(s):
    """A striped tent."""
    s.ground(-.56, .6, -.56, .6, (92, 70, 74), .06)
    stripe = lambda a, b, *z: ((124, 76, 158), (226, 192, 112))[int((math.atan2(b, a) + 7)/math.pi*7) % 2]
    s.drum(0, 0, .44, 0, 7, (124, 76, 158))
    x, y = (round(c) for c in s.at(0, 0))
    r = .44*W*s.k*1.41
    for dx in range(-round(r), round(r)+1):              # stripes on its side
        if int((math.asin(max(-1, min(1, dx/r))) + 2)*4) % 2:
            foot = y + r/2*math.sqrt(max(0, 1-(dx/r)**2))
            for j in range(round(7*s.tall)+1):
                s.put(x+dx, round(foot)-j, dim((226, 192, 112), .74 + .3*(dx/r+1)/2))
    s.cone(0, 0, .56, 7, 16, stripe, .8, 0)
    foot = y + r/2
    for i in range(-3, 4):                               # the way in
        for j in range(8 - abs(i)*2):
            (s.lit if s.dark and s.open else s.put)(x+i, foot-j, dim(WARM, .7) if s.dark and s.open else (46, 30, 52))
    if s.dark and s.open:
        s.glow(x, foot-2, 9)
    x, y = s.at(0, 0, 22)
    for j, row in enumerate(("k..", "krr", "krr", "k..")):
        for i, c in enumerate(row):
            if c != ".":
                s.put(x+i, y-3+j, {"k": (92, 70, 50), "r": (214, 78, 70)}[c])
    barrel(s, .62, -.36)
    s.sign("exotic", .62, .5)


def apothecary(s):
    """Green roof with a huge bottle on it."""
    body(s, -.5, .5, -.5, .4, 9, (190, 196, 170), "timber")
    s.door("right", .5, 0, 3, 6, (62, 104, 70))
    s.window("left", .4, .1, 4)
    s.window("left", .4, -.28, 4)
    s.gable(-.5, .5, -.5, .4, 9, 7, (74, 134, 80), "a", (190, 196, 170))
    s.drawing(("..nn..", "..ww..", "..ww..", ".wllw.", "wllllw", "wlwllw", "wlllww", ".wwww."),
              {"n": (134, 92, 56), "w": (212, 228, 220), "l": (92, 196, 96)}, *s.at(-.05, 0, 14))
    for b in (-.3, .3):
        s.drawing(("l.r", "lll", "nnn"), {"l": (92, 152, 74), "r": (204, 112, 142), "n": (142, 86, 58)}, *s.at(.66, b))
    s.sign("apothecary", .5, .66)


def informant(s):
    """A thin crooked tower with one round window."""
    body(s, -.3, .3, -.3, .3, 20, (112, 100, 118), "boards")
    s.door("right", .3, 0, 3, 6, (58, 44, 66))
    x, y = (round(c) for c in s.at(0, .3, 13))
    for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (1, 1), (0, -1), (-1, -1), (2, 1), (1, 2), (0, -2), (-2, -1)):
        if s.dark and s.open:
            s.lit(x+dx, y+dy, (206, 160, 240))
        else:
            s.put(x+dx, y+dy, (176, 160, 206))
    s.put(x, y, (44, 36, 56))
    if s.dark and s.open:
        s.glow(x, y, 8, (190, 140, 236))
    s.hip(-.3, .3, -.3, .3, 20, 13, (98, 66, 138), .1)
    crate(s, .5, -.2)
    s.sign("informant", .52, .4)


def trader(s):
    """A stall with a striped awning, sacks and crates."""
    s.ground(-.56, .6, -.56, .6, (96, 78, 62), .06)
    s.box(-.5, .5, -.5, -.1, 0, 11, (150, 116, 78), "boards")
    s.box(-.4, .4, .06, .24, 0, 4, (134, 96, 60), "logs", (170, 128, 82))
    for a, color in ((-.3, (206, 82, 62)), (-.05, (232, 178, 74)), (.2, (118, 168, 84))):
        s.drawing((".aa.", "aaaa"), {"a": color}, *s.at(a, .15, 5))
    awning(s, -.56, .56, -.5, .42, 15, ((222, 132, 58), (232, 220, 196)), 5)
    if s.dark and s.open:
        s.glow(*s.at(0, .3, 4), 10)
    for a, b in ((.66, -.3), (.72, -.02)):
        s.drawing((".n.", "aaa", "aaaa", "aaaa"), {"n": (150, 70, 50), "a": (204, 156, 96)}, *s.at(a, b))
    crate(s, .6, .5)
    s.sign("trader", -.34, .7)


def guild(s):
    """The biggest: a hall with a tower, banners and its board outside."""
    body(s, -.56, .56, -.42, .5, 12, (182, 160, 126), "timber")
    s.box(-.56, -.16, -.6, -.2, 0, 24, (166, 146, 118), "brick")
    s.hip(-.56, -.16, -.6, -.2, 24, 10, (176, 62, 56), .06)
    s.window("right", -.16, -.4, 17, 2, 3)
    s.door("right", .56, .04, 5, 8, (112, 66, 40))
    for v in (-.36, .36):
        s.window("left", .5, v, 5, 2, 4)
    s.gable(-.56, .56, -.42, .5, 12, 10, (176, 62, 56), "a", (182, 160, 126))
    for v in (-.16, .14):                                # banners
        x, y = (round(c) for c in s.at(v, .52, 11))
        for j in range(8):
            for i in range(3):
                if j < 7 or i != 1:
                    s.put(x+i, y+j+i//2, (236, 190, 84) if i == 1 and j in (2, 3) else (58, 84, 152))
    s.drawing(("nnnnnnn", "nwwnwwn", "nwwnnwn", "nnwwnnn", "nnnnnnn", ".n...n."),
              {"n": (118, 80, 48), "w": (232, 226, 206)}, *s.at(.7, .5))
    x, y = s.at(-.36, -.4, 33)
    for j in range(6):
        s.put(x, y-j, (120, 100, 80))
    for i in range(1, 6):
        for j in range(3 - i//3):
            s.put(x+i, y-5+j+i//3, (236, 190, 84))


def cookshop(s):
    """A cauldron smoking outside a red-brown kitchen."""
    body(s, -.5, .4, -.5, .4, 9, (196, 156, 116), "plain")
    s.door("right", .4, -.1, 3, 6)
    s.window("left", .4, .02, 3, 4, 3)
    s.gable(-.5, .4, -.5, .4, 9, 8, (190, 108, 56), "b", (196, 156, 116))
    s.chimney(-.3, -.1, 8, 23)
    x, y = (round(c) for c in s.at(.2, .72))
    s.drawing(("mmmmmmm", ".kkkkk.", ".kkkkk.", "..kkk.."), {"m": (142, 144, 154), "k": (72, 74, 84)}, x, y-1)
    if s.open:
        for i, c in ((-2, EMBER), (0, (255, 206, 104)), (2, EMBER), (-1, (214, 70, 44)), (1, (214, 70, 44))):
            s.lit(x+i, y, c)
        s.glow(x, y, 9 if s.dark else 5, EMBER)
        s.smoke(.2, .72, 7, (214, 212, 208))
    s.box(.56, .8, -.42, -.1, 0, 3, (146, 104, 66), "logs")                       # a table
    s.sign("cookshop", .76, .3)


def inn(s):
    """Two floors, the upper one wider, with many warm windows."""
    body(s, -.46, .46, -.46, .46, 8, (156, 140, 124), "brick")
    s.door("right", .46, .06, 4, 7)
    s.window("left", .46, -.2, 3, 3, 3)
    s.window("left", .46, .2, 3, 3, 3)
    s.box(-.52, .52, -.52, .52, 8, 17, (222, 204, 166), "timber")
    for v in (-.28, .1):
        s.window("left", .52, v, 11, 2, 3)
        s.window("right", .52, v, 11, 2, 3)
    s.gable(-.52, .52, -.52, .52, 17, 9, (134, 70, 78), "b", (222, 204, 166))
    s.chimney(-.2, .1, 19, 29)
    barrel(s, .66, -.4)
    s.sign("inn", .74, .42, post=6)


def harbor(s):
    """A boat with its sail up beside the harbor master's crane."""
    s.ground(-.62, .7, .02, .72, lambda a, b: mix((44, 102, 130), (66, 134, 156), .5 + .5*math.sin(a*30 + b*9)), .05, -1)
    s.box(-.56, -.1, -.56, -.14, 0, 9, (170, 104, 84), "boards")
    s.door("right", -.1, -.34, 3, 6)
    s.window("left", -.14, -.34, 3)
    s.gable(-.56, -.1, -.56, -.14, 9, 7, (74, 96, 122), "b", (170, 104, 84))
    s.shape(-.42, .52, .16, .56, -1, lambda a, b: 5 + 3*abs(a-.05)**1.5*3 if abs(b-.36) < .2*math.sqrt(max(0, 1-((a-.05)/.48)**2)) else None,
            lambda a, b, z: (146, 96, 58) if abs(b-.36) > .1 else (104, 70, 46), 0)
    x, y = (round(c) for c in s.at(.05, .36, 4))
    for j in range(24):
        s.put(x, y-j, (110, 80, 54))
    for j in range(17):
        for i in range(1, 2 + round((17-j)*.58)):
            s.put(x+i, y-5-j, dim((232, 224, 202), 1 if i % 4 else .86))
    for i in range(-3, 0):
        s.put(x+i, y-23+abs(i)//2, (206, 72, 62))
    for j in range(16):                                  # the crane
        s.put(s.at(.5, -.4)[0], s.at(.5, -.4)[1]-j, (128, 94, 60))
    for i in range(9):
        s.put(s.at(.5, -.4)[0]-i, s.at(.5, -.4)[1]-15-i//3, (128, 94, 60))
    for j in range(6):
        s.put(s.at(.5, -.4)[0]-8, s.at(.5, -.4)[1]-16+j, (188, 176, 150))
    crate(s, .32, -.3)
    s.sign("harbor", .74, -.1)


def fishmonger(s):
    """A sea-green awning over a counter of fish."""
    s.ground(-.56, .6, -.56, .6, (104, 88, 72), .06)
    s.box(-.5, .5, -.5, -.1, 0, 11, (176, 184, 180), "boards")
    s.box(-.44, .44, .04, .26, 0, 4, (130, 148, 154), "logs", (206, 224, 230))
    for a in (-.3, -.06, .18, .36):
        s.drawing(("s.ss", "ssss"), {"s": (142, 172, 196) if a < 0 else (220, 148, 116)}, *s.at(a, .15, 5))
    awning(s, -.56, .56, -.5, .42, 15, ((60, 150, 150), (228, 232, 222)), 5)
    if s.dark and s.open:
        s.glow(*s.at(0, .3, 4), 10)
    barrel(s, .72, -.2)
    barrel(s, .7, .06)
    s.sign("fishmonger", -.3, .74)


def saltworks(s):
    """White heaps beside flat pans of sea water."""
    s.ground(-.6, .64, -.6, .64, (150, 136, 112), .06)
    s.box(-.56, -.04, -.56, -.1, 0, 8, (190, 194, 190), "boards")
    s.door("right", -.04, -.32, 3, 5)
    s.gable(-.56, -.04, -.56, -.1, 8, 6, (104, 124, 138), "a", (190, 194, 190))
    for a, b in ((-.5, .1), (-.08, .1), (-.5, .44), (-.08, .44)):
        s.ground(a, a+.34, b, b+.26, (236, 236, 230), .02, 1)
        s.ground(a+.05, a+.29, b+.05, b+.21, (112, 178, 192), .08, 1)
    s.cone(.42, -.34, .24, 0, 12, (238, 238, 232), 1, 0)
    s.cone(.5, .06, .17, 0, 8, (230, 232, 228), 1, 0)
    s.sign("saltworks", .62, .5)


def peatcutter(s):
    """Dark bricks of peat stacked to dry in front of a hut."""
    body(s, -.5, .2, -.5, .1, 7, (126, 92, 60), "logs")
    s.door("right", .2, -.2, 3, 5)
    s.window("left", .1, -.16, 2)
    s.gable(-.5, .2, -.5, .1, 7, 10, (150, 130, 76), "a", (126, 92, 60), .08)
    for a, b, n in ((-.36, .46, 3), (.02, .5, 4), (.54, -.3, 3)):
        for i in range(n):
            size = .17 - i*.035
            s.box(a-size, a+size, b-size, b+size, i*3, i*3+3, (84, 60, 46), "brick", (104, 76, 58))
    s.sign("peatcutter", .62, .3)


def herbalist(s):
    """A round hut overgrown with green, herbs drying on a line."""
    s.ground(-.56, .6, -.56, .6, (84, 82, 52), .08)
    s.drum(-.08, -.08, .4, 0, 8, (172, 146, 102), "boards")
    s.cone(-.08, -.08, .54, 8, 12, lambda a, b, z: s.rng.choice(((92, 142, 70), (108, 160, 80), (78, 122, 62), (148, 142, 78))), .9, 0)
    x, y = (round(c) for c in s.at(.24, .24))
    for i in range(-1, 3):
        for j in range(6):
            (s.lit if s.dark and s.open else s.put)(x+i-1, y-j, dim(WARM, .72) if s.dark and s.open else (74, 52, 38))
    if s.dark and s.open:
        s.glow(x, y-2, 9)
    for dx, dy in ((-5, -18), (3, -20), (7, -14), (-9, -13)):
        s.put(OX+dx, OY+dy, (222, 134, 170))
        s.put(OX+dx+1, OY+dy, (240, 196, 206))
    (x0, y0), (x1, y1) = s.at(-.5, .62), s.at(.3, .74)
    for i in range(round(x1-x0)+1):
        k = i / max(1, x1-x0)
        y = y0 + (y1-y0)*k - 8 + round(2*math.sin(math.pi*k))
        s.put(x0+i, y, (176, 160, 126))
        if i % 3 == 1:
            for j in range(1, 4):
                s.put(x0+i, y+j, ((108, 164, 82), (168, 120, 176))[i//3 % 2])
    for x, y in ((x0, y0), (x1, y1)):
        for j in range(9):
            s.put(x, y-j, dim(WOOD, .8))
    s.sign("herbalist", .72, .1)


def smeltery(s):
    """A great stone furnace with a glowing mouth."""
    s.ground(-.56, .6, -.56, .6, (92, 84, 80), .08)
    s.box(-.56, -.02, -.5, .1, 0, 9, (128, 124, 122), "brick")
    s.gable(-.56, -.02, -.5, .1, 9, 6, (92, 98, 112), "a", (128, 124, 122))
    s.drum(.16, .1, .38, 0, 7, (134, 116, 108), "brick")
    s.cone(.16, .1, .4, 7, 34, lambda a, b, z: (138, 118, 108) if round(z) % 3 else (96, 82, 78), .62, 0)
    x, y = (round(c) for c in s.at(.16, .1, 24))
    for i in range(-3, 4):
        for j in range(3):
            s.put(x+i, y-j, (84, 74, 74))
    for i in range(-2, 3):
        (s.lit if s.open else s.put)(x+i, y-3, EMBER if s.open else (44, 38, 40))
    if s.open:
        s.smoke(.16, .1, 28, (150, 140, 138))
        s.glow(x, y-3, 7, EMBER)
    x, y = (round(c) for c in s.at(.44, .4))
    for i in range(-4, 5):
        for j in range(8 - abs(i)*3//2):
            if s.open and abs(i) < 4:
                s.lit(x+i, y-j, (255, 214, 112) if abs(i) + j < 4 else EMBER if abs(i) + j < 6 else (190, 66, 40))
            else:
                s.put(x+i, y-j, (42, 36, 38))
    if s.open:
        s.glow(x, y-2, 13 if s.dark else 7, EMBER)
    for a, b in ((-.4, .5), (-.24, .56)):
        s.drawing(("aaaa", "bbbb"), {"a": (176, 184, 194), "b": (120, 126, 138)}, *s.at(a, b))
    s.sign("smeltery", .76, -.24)


def runewright(s):
    """A round stone hut among standing stones with shining runes."""
    s.ground(-.56, .6, -.56, .6, (110, 112, 100), .08)
    for a, b, tall in ((-.46, -.5, 20), (.5, -.44, 17)):
        stone(s, a, b, tall)
    s.drum(0, 0, .34, 0, 9, (142, 142, 146), "brick")
    s.cone(0, 0, .46, 9, 11, (76, 84, 116), 1)
    s.door("right", .3, .12, 3, 6, (70, 78, 116))
    s.window("left", .3, 0, 4)
    stone(s, -.46, .52, 14)
    s.sign("runewright", .64, .44)


def stone(s, a, b, tall):
    x, y = (round(c) for c in s.at(a, b))
    for j in range(tall):
        w = 2 if j < tall - 2 else 1
        for i in range(-w, w+1):
            s.put(x+i, y-j, (118, 122, 130) if i < 0 else (160, 164, 170))
    for j in range(3, tall-3, 3):
        (s.lit if s.dark else s.put)(x + (j//3 % 2), y-j, (110, 206, 214))
        (s.lit if s.dark else s.put)(x, y-j-1, (84, 160, 176))
    if s.dark:
        s.glow(x, y - tall//2, 8, (90, 190, 206))


def gate(s, side="west"):
    """Two towers and an arch over the road that leaves the city."""
    across = "a" if side in ("north", "south") else "b"
    edge = {"west": -.4, "north": -.4, "east": .4, "south": .4}.get(side, 0)
    color = mix(s.style.wall, STONE, .7)

    def tower(v):
        a, b = (edge, v) if across == "b" else (v, edge)
        s.box(a-.11, a+.11, b-.11, b+.11, 0, 21, color, "brick")
        for da, db in ((-.08, -.08), (.08, -.08), (-.08, .08), (.08, .08)):
            s.box(a+da-.03, a+da+.03, b+db-.03, b+db+.03, 21, 23, color)
        x, y = (round(c) for c in s.at(a + .12, b + .12, 13))
        s.put(x, y+1, WOOD)                              # its torch
        if s.dark:
            s.lit(x, y, EMBER)
            s.lit(x, y-1, (255, 214, 112))
            s.glow(x, y, 6, dim(EMBER, .8))
    tower(-.36)
    if across == "b":
        s.box(edge-.07, edge+.07, -.26, .26, 14, 19, color, "brick")
    else:
        s.box(-.26, .26, edge-.07, edge+.07, 14, 19, color, "brick")
    tower(.36)


# ---------------------------------------------------------------- the Lotus of each city
FLOWER = ("......p......", ".....ppp.....", "p...ppppp...p", "pp.pplllpp.pp", "ppppplllppppp", "pdpppplppppdp",
          ".pddpppppddp.", "..ppddydddp..", "gggg.yyy.gggg", ".gggggggggg..")
PETALS = {"p": (226, 124, 172), "l": (246, 190, 214), "d": (190, 88, 142), "y": (246, 204, 92), "g": (58, 124, 66)}


def flower(s, a, b, z=0):
    x, y = s.at(a, b, z)
    night = {k: mix(tinted(c, s.look), c, .55) for k, c in PETALS.items()} if s.dark else PETALS
    s.drawing(FLOWER, night, x, y, lit="pldyg" if s.dark else "")
    if s.dark:
        s.glow(x, y-4, 14, (226, 110, 170))


def pool(s, r, rim, water=(66, 130, 160)):
    for z, size, color in ((0, r+.1, dim(rim, .7)), (2, r+.1, rim), (1, r, water)):
        s.shape(-size, size, -size, size, z, lambda a, b: 0 if math.hypot(a, b) <= size else None, color, 0)


def lotus(s, city="The City"):
    """The flower is always the same; what it stands in belongs to the city."""
    if city == "Gullhaven":                              # an open shed, crusted with salt
        s.ground(-.6, .6, -.6, .6, (150, 136, 112), .06)
        for a, b in ((-.5, -.5), (.5, -.5), (-.5, .5)):
            s.box(a-.05, a+.05, b-.05, b+.05, 0, 17, (186, 190, 186), "boards")
        s.box(-.55, .55, -.56, -.5, 0, 17, (176, 180, 178), "boards")
        s.gable(-.54, .54, -.54, -.1, 17, 7, (92, 118, 138), "a", (176, 180, 178))
        pool(s, .4, (232, 232, 226), (84, 150, 164))
        flower(s, .06, .1, 2)
    elif city == "Reedhollow":                           # a hole in the deck over the swamp
        s.shape(-.62, .62, -.62, .62, 0, lambda a, b: 0 if math.hypot(a, b) < .62 else None, (44, 74, 70), 0)
        for a, b, r in ((-.36, .2, .13), (.34, -.28, .11), (.1, .44, .1), (-.2, -.4, .1)):
            s.shape(a-r, a+r, b-r, b+r, 0, lambda u, v: 0 if math.hypot(u-a, v-b) < r else None, (86, 134, 70), 0)
        for a, b, tall in ((-.56, -.2, 13), (-.5, -.34, 10), (.3, -.56, 12), (.46, -.44, 9)):
            x, y = s.at(a, b)
            for j in range(tall):
                s.put(x, y-j, (116, 132, 68) if j < tall-3 else (124, 82, 50))
        flower(s, 0, 0)
    elif city == "Cairnmoor":                            # the old chapel's last arch
        s.ground(-.6, .6, -.6, .6, (132, 132, 126), .1)
        s.box(-.56, -.44, -.56, .5, 0, 5, STONE, "brick")
        for b in (-.42, .34):
            s.box(-.58, -.42, b-.08, b+.08, 0, 17, STONE, "brick")
        for i in range(81):
            b = -.42 + .76*i/80
            z = 16 + 9*math.sqrt(max(0, 1 - ((i-40)/40)**2))
            x, y = s.at(-.44, b, z)
            for j in range(-2, 3):
                s.put(x, y+j, dim(STONE, 1.1 if j < 0 else .8))
        pool(s, .4, (158, 158, 154))
        flower(s, .06, .06, 2)
        for a, b in ((-.3, .56), (.56, -.3)):
            x, y = s.at(a, b)
            s.put(x, y, (226, 220, 200))
            s.put(x, y-1, (226, 220, 200))
            s.lit(x, y-2, (255, 206, 104))
            if s.dark:
                s.glow(x, y-2, 6)
    else:                                                # a round basin in a garden
        s.ground(-.6, .6, -.6, .6, (92, 132, 70), .08)
        pool(s, .46, (176, 172, 164))
        for a, b in ((-.58, .3), (.3, -.58), (-.56, -.1), (-.1, -.56), (.56, .4), (.4, .56)):
            s.drawing((".l.", "lll", "dld"), {"l": (86, 142, 72), "d": (58, 104, 56)}, *s.at(a, b))
        flower(s, 0, 0, 2)


BUILDINGS = {f.__name__: f for f in (weaponsmith, armorsmith, goldsmith, exotic, apothecary, informant, trader, guild,
                                     cookshop, inn, harbor, fishmonger, saltworks, peatcutter, herbalist, smeltery,
                                     runewright, lotus, gate)}


def unknown(s):
    """A service without a building yet."""
    house(s)
    x, y = s.at(.66, .4)
    s.drawing(("nnnnn", "nwwwn", "nnnnn", "..n..", "..n.."), {"n": WOOD, "w": (226, 220, 200)}, x, y)


# ---------------------------------------------------------------- street things
def lamp(s):
    x, y = OX, OY
    for j in range(11):
        s.put(x, y-j, (62, 62, 72))
    for i in (-1, 0, 1):
        s.put(x+i, y, (52, 52, 60))
        s.put(x+i, y-14, (62, 62, 72))
        for j in (11, 12, 13):
            if s.dark:
                s.lit(x+i, y-j, (226, 178, 98) if i == 0 and j < 13 else (138, 100, 58))
            else:
                s.put(x+i, y-j, (190, 196, 196) if i == 0 else (150, 156, 160))
    s.put(x, y-15, (62, 62, 72))
    if s.dark:
        s.glow(x, y-12, 8, dim(WARM, .7))


def tree(s):
    land_tree(s.put, OX, OY, s.rng)


def barrels(s):
    barrel(s, -.1, 0)
    barrel(s, .14, .1)


def bench(s):
    s.drawing(("nnnnnn", "k....k"), {"n": (150, 108, 70), "k": (84, 62, 44)}, OX, OY)


def planter(s):
    s.drawing(("l.r.l", "lylwl", "nnnnn", "nnnnn"), {"l": (94, 152, 76), "r": (214, 108, 128), "y": (236, 200, 96),
              "w": (232, 230, 220), "n": (128, 84, 56)}, OX, OY)


def lilies(s):
    for dx, dy, bloom in ((-5, -1, 0), (3, 1, 1), (-1, 3, 0)):
        s.drawing((".ll.", "lldl", ".ll."), {"l": (86, 138, 74), "d": (62, 108, 58)}, OX+dx, OY+dy)
        if bloom:
            s.put(OX+dx, OY+dy-2, (232, 160, 190))


def reeds(s):
    for i in range(7):
        x, tall = OX - 5 + i*2 + s.rng.choice((-1, 0)), s.rng.randint(6, 12)
        for j in range(tall):
            s.put(x, OY - j - i % 2, (112, 132, 70) if j < tall-3 else (122, 82, 50))


def rowboat(s):
    s.shape(-.24, .24, -.1, .1, -1, lambda a, b: 3 + 5*abs(a) if abs(b) < .1*math.sqrt(1-(a/.25)**2) else None,
            lambda a, b, z: (150, 100, 62) if abs(b) > .05 else (92, 62, 42), 0)


def flowers(s):
    for _ in range(9):
        x, y = OX + s.rng.randint(-6, 6), OY + s.rng.randint(-3, 3)
        s.put(x, y, (74, 122, 62))
        s.put(x, y-1, s.rng.choice(((226, 200, 96), (218, 122, 140), (232, 230, 220), (150, 128, 206))))


def basin(s):
    pool(s, .24, (166, 160, 152), (70, 134, 164))


def crates(s):
    crate(s, 0, 0, .13)
    crate(s, .02, .02, .1, (170, 130, 84), 3)


def nets(s):
    s.drawing(("n....n", "nxxxxn", "nx.x.n", "n.x.xn", "n....n"), {"n": (122, 90, 60), "x": (196, 186, 156)}, OX, OY)


def cairn(s):
    s.drawing((".aa.", ".bb.", "aaaa", "bbbbb"), {"a": (164, 162, 156), "b": (122, 120, 118)}, OX, OY)


def well(s):
    s.drum(0, 0, .16, 0, 4, (150, 148, 146), "brick")
    s.shape(-.12, .12, -.12, .12, 4, lambda a, b: 0 if math.hypot(a, b) < .12 else None, (40, 70, 92), 0)
    for a, b in ((-.15, .15), (.15, -.15)):
        x, y = s.at(a, b, 3)
        for j in range(8):
            s.put(x, y-j, WOOD)
    s.hip(-.16, .16, -.16, .16, 11, 6, (150, 84, 62), .05)


THINGS = {f.__name__: f for f in (house, lamp, tree, barrels, bench, planter, crates, nets, cairn, well, lilies, reeds, rowboat,
                                   flowers, basin, unknown)}
