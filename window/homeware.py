"""What stands in the Lotus home, inside and out: one drawing per thing.

The home is rough, dark and a little magical: logs, field stones, roots and
mushrooms, nothing sawn straight, and light only from fire and what glows.

Each thing is a function on a Spot (a buildings.Site whose (0, 0) is the middle
of the thing's first tile; a runs to the lower right, b to the lower left, one
tile is 1 long). WARES says how many tiles a thing takes; round: it stands in
the middle of its tile and leaves room around it. Colors are those of full
daylight: window/home.py puts the dark and the lamps over them. What a function
draws with s.lit() shines by itself, s.glow() is a lamp, s.fire() burns.
To add furniture: write a function, add it to WARES, and give it a place in
testcontent/homehud.py.
"""
import math
import random
from collections import namedtuple

import pygame

from . import buildings
from .buildings import Site
from .land import Pixels, dim, mix

W, H = 12, 6                                 # half a tile of the home, in art pixels
MUSHROOM, THATCH, MOSS = (226, 214, 200), (170, 134, 78), (92, 134, 70)
BARK, WOOD, HEART = (104, 76, 56), (138, 100, 66), (178, 138, 92)
STONE, ROPE, STRAW = (128, 124, 128), (190, 160, 108), (190, 158, 92)
LEAF, LEAF_SHADE = (84, 132, 82), (44, 72, 50)
FIRE, CANDLE, TEAL = (255, 150, 74), (255, 186, 104), (70, 214, 196)
PINK, VIOLET, BERRY = (244, 110, 178), (166, 88, 240), (255, 206, 110)
HUT_R, HUT_H, LIFT = 1.12, 21, 6             # the hut, and how high the flower carries it

# A finished drawing: its surface, the part that shines by itself, where its
# corner lies from the middle of the thing's first tile, and from there too its
# lamps [(x, y, reach, color)] and its fires [(x, y)]. fore: what of it stands
# before those fires, a picture of the same size, or None.
Piece = namedtuple("Piece", "surface own x y lights fires fore")


class Spot(Site):
    def __init__(self, seed=0, size=(110, 110), origin=(55, 70), shade=LEAF_SHADE):
        super().__init__("day", True, k=2/3, seed=seed)
        self.p, self.shining = Pixels(*size, True), Pixels(*size, True)
        self.origin, self.floor, self.lift, self.fires = origin, shade, 0, []
        self.fore = None                     # from s.before_fire() on: what covers the flames

    def at(self, a, b, z=0):
        return self.origin[0] + (a-b)*W, self.origin[1] + (a+b)*H - z - self.lift

    def put(self, x, y, color):
        self.p.put(x, y, color)
        self.shining.put(x, y, (0, 0, 0, 0))     # (what it covers shines no more)
        if self.fore:
            self.fore.put(x, y, color)

    def lit(self, x, y, color):
        self.p.put(x, y, color)
        self.shining.put(x, y, color)
        if self.fore:                        # (it shines from under there)
            self.fore.put(x, y, (0, 0, 0, 0))

    def glow(self, x, y, size=30, color=CANDLE):
        self.lights.append((round(x - self.origin[0]), round(y - self.origin[1]), size, color))

    def fire(self, x, y):
        self.fires.append((round(x - self.origin[0]), round(y - self.origin[1])))

    def before_fire(self):
        """Whatever is put down from here on stands before the flames."""
        self.fore = Pixels(self.p.w, self.p.h, True)

    def shade(self, r=.44, wide=1., long=1.):
        """The dark under a thing, thin at its edge."""
        self.shape(-r*wide, r*wide, -r*long, r*long, 0,
                   lambda u, v: 0 if math.hypot(u/wide, v/long) < r*self.rng.uniform(.86, 1) else None, self.floor, 0)

    def rough(self, color, much=.14):
        return dim(color, self.rng.uniform(1-much, 1+much))

    # ---- what grows and lies about
    def rock(self, a, b, r, tall, color=STONE, z=0, moss=.0):
        """A field stone: no two alike."""
        p, q, n = (self.rng.uniform(0, 6) for _ in range(3))

        def height(u, v):
            way = math.atan2(v-b, u-a)
            d = math.hypot(u-a, v-b) / (r*(1 + .13*math.sin(way*3+p) + .07*math.sin(way*5+q)))
            return tall*(1 - d**2.6)*(1 + .1*math.sin(u*13+n)) if d < 1 else None
        tone = self.rough(color, .1)
        self.shape(a-r*1.2, a+r*1.2, b-r*1.2, b+r*1.2, z, height,
                   lambda u, v, h: MOSS if h > tall*.7 and self.rng.random() < moss else self.rough(tone, .06), 0)

    def stump(self, a, b, r, z0, z1, top=HEART):
        """A round of a tree with its bark on."""
        x, y = self.at(a, b, z0)
        rx, ry = r*W*1.41, r*H*1.41
        for dx in range(-round(rx), round(rx)+1):
            k = (.62 + .4*(dx/rx + 1)/2) * self.rng.choice((.78, .94, 1, 1.1))
            foot = round(y + ry*math.sqrt(max(0, 1 - (dx/rx)**2)))
            for j in range(round(z1-z0) + 1):
                self.put(x+dx, foot-j, self.rough(dim(BARK, k), .07))
        x, y = self.at(a, b, z1)
        for dy in range(-math.ceil(ry), math.ceil(ry)+1):
            for dx in range(-math.ceil(rx), math.ceil(rx)+1):
                d = math.hypot(dx/rx, dy/ry)
                if d <= 1:
                    ring = d < .84 and int(d*rx/1.7) % 2
                    self.put(x+dx, y+dy, self.rough(BARK if d > .84 else dim(top, .84) if ring else top, .05))

    def stick(self, x0, y0, x1, y1, color=BARK, thick=2, bend=0.):
        """A branch between two pixels."""
        n = max(2, round(math.hypot(x1-x0, y1-y0)*1.3))
        for i in range(n+1):
            t = i/n
            x = x0 + (x1-x0)*t + bend*math.sin(math.pi*t)
            y = y0 + (y1-y0)*t
            for j in range(thick):
                self.put(x+j, y, self.rough(color, .1) if j else dim(color, .72))

    def shroom(self, x, y, tall, wide, color=TEAL):
        """A mushroom that glows."""
        x, y = round(x), round(y)
        for j in range(tall):
            self.put(x, y-j, dim((206, 214, 206), .7 + .3*j/tall))
        for row in range(wide//2 + 2):       # a cap, brighter at the top left
            w = round(wide*math.sqrt(1 - (row/(wide//2 + 2))**2))
            for i in range(-w, w+1):
                k = row/(wide//2 + 2)
                self.lit(x+i, y-tall-row, mix(dim(color, .62 + .3*k), (255, 255, 255), .3 if i == -w//2 and row else 0))

    def piece(self):
        box = self.p.s.get_bounding_rect()
        return Piece(self.p.s.subsurface(box).copy(), self.shining.s.subsurface(box).copy(),
                     box.x - self.origin[0], box.y - self.origin[1], self.lights, self.fires,
                     self.fore and self.fore.s.subsurface(box).copy())


# ---------------------------------------------------------------- furniture
def cookfire(s):
    """Field stones around a fire, a pot over it on three branches."""
    s.shade(.5)
    for a, b, r, tall in ((-.3, -.3, .2, 13), (0, -.34, .19, 11), (-.34, 0, .19, 11), (.3, -.26, .17, 8), (-.26, .3, .17, 8)):
        s.rock(a, b, r, tall, moss=.12)
    s.shape(-.24, .24, -.24, .24, 0, lambda u, v: 1 if math.hypot(u, v) < .24 else None, (58, 46, 44), 0)
    x, y = s.at(.02, .02)
    for dx, dy in ((-4, 1), (-1, 2), (2, 2), (4, 0)):
        s.lit(x+dx, y+dy, (214, 84, 40))
    s.fire(x, y)
    top = y-27
    for dx, dy in ((-12, 3), (12, 2)):
        s.stick(x+dx, y+dy, x+dx*.02, top, BARK, 2, 1)
    for a, b, r, tall in ((.36, .06, .13, 5), (.05, .38, .14, 5), (.28, .3, .13, 4)):
        s.rock(a, b, r, tall)
    s.before_fire()
    s.glow(x, y-4, 60, dim(FIRE, .7))
    s.glow(x, y+8, 92, FIRE)
    for dy in range(2, 9):
        s.put(x, top+dy, dim(ROPE, .8))
    for j, w in enumerate((4, 5, 5, 5, 4, 2)):
        for i in range(-w, w+1):
            s.put(x+i, y-18+j, dim((74, 72, 82), .7 + .5*(i+w)/(2*w+1)) if j else (136, 156, 92) if abs(i) < 4 else (92, 90, 100))
    s.stick(x+6, y+8, x, top, BARK, 2, 1)            # the third branch, nearest to us


def workbench(s, back=False):
    """Half a log over two stumps."""
    way = -1 if back else 1
    s.shade(.5)
    s.stump(-.28, .02, .17, 0, 6)
    s.stump(.3, .02, .17, 0, 6)
    edge = [s.rng.uniform(-.05, .05) for _ in range(12)]
    s.shape(-.5, .5, -.4, .4, 6, lambda u, v: 3 if abs(v) < .3+edge[int(u*10+5) % 12] and abs(u) < .47 else None,
            lambda u, v, z: s.rough(BARK if abs(v) > .25 else dim(HEART, .82) if int((v+math.sin(u*5)*.06)*17) % 3 == 0 else HEART, .07), 0)
    x, y = s.at(.2*way, -.08*way, 9)
    s.rock(.2*way, -.08*way, .16, 5, (112, 110, 120), 9)     # the anvil is a stone
    if not back:
        s.stick(x-12, y+1, x-5, y-1, WOOD, 1)
        s.drawing(("kk", "kk", "kk"), {"k": (120, 122, 134)}, x-5, y+1)
    x, y = s.at(-.36*way, -.16*way, 9)                # an axe, left where it struck
    s.stick(x+1, y, x+5, y-10, WOOD, 1)
    s.drawing((".kk", "kkk", "kk."), {"k": (146, 150, 162)}, x+1, y)


def mold(s):
    """A clay pot tilted over embers pours a melt into a stone mold."""
    s.shade(.5)
    for a, b, r, tall in ((-.34, -.28, .15, 5), (-.36, .02, .13, 4), (-.06, -.38, .14, 5)):
        s.rock(a, b, r, tall)
    x, y = s.at(-.2, -.2)
    for dx, dy in ((-4, 1), (-2, 2), (0, 1), (2, 2), (3, 0), (-1, 0)):
        s.lit(x+dx, y+dy, FIRE if dx % 2 else (214, 84, 40))
    s.glow(x, y, 40, dim(FIRE, .7))
    s.stick(x-11, y+3, x-7, y-22, BARK, 2, -1)       # the frame it hangs in
    s.stick(x+11, y-1, x+8, y-23, BARK, 2, 1)
    s.stick(x-9, y-20, x+10, y-22, BARK, 2)
    for dy in range(1, 5):
        s.put(x-3, y-20+dy, ROPE)
        s.put(x+4, y-21+dy, ROPE)
    lean, cy = .42, y-10                             # the pot, tipped to the lower right
    for dy in range(-9, 10):
        for dx in range(-10, 11):
            u, v = dx*math.cos(lean) + dy*math.sin(lean), dy*math.cos(lean) - dx*math.sin(lean)
            wide = 7.5*math.sqrt(max(0, 1 - ((v-1)/7.5)**2)) if v > -4 else 6.8 if v > -6.4 else 0
            if abs(u) > wide or v > 7.5:
                continue
            if -6.4 < v < -4.4 and abs(u) < 5.4:
                s.lit(x+dx, cy+dy, mix((224, 170, 255), (150, 76, 230), min(1, abs(u)/5)))
            else:
                s.put(x+dx, cy+dy, s.rough(dim((98, 72, 70), 1.2 if v <= -4 else .7 + .45*(u+wide)/(2*wide)), .1))
    s.shape(-.12, .48, -.12, .48, 0, lambda u, v: 4, lambda u, v, z: s.rough((132, 126, 134), .07), 0)
    mx, my = (round(v) for v in s.at(.18, .18, 4))   # the slab, a rune cut into it
    for dx, dy in ((0, -3), (0, -2), (0, -1), (0, 0), (0, 1), (0, 2), (1, -2), (2, -1), (3, -1), (-1, 1), (-2, 1), (-3, 0),
                   (1, -3), (-1, 2), (2, 1), (-2, -1)):
        s.lit(mx+dx, my+dy, (232, 190, 255) if abs(dx) < 2 else (176, 104, 244))
    px, py = x+7, cy-3
    for j in range(round(my-py)):                    # what runs from one to the other
        t = j/max(1, my-py)
        s.lit(px + (mx-px)*t**1.6 + 1.5*math.sin(math.pi*t), py+j, mix((236, 200, 255), (186, 112, 250), t))
    s.glow(mx, my-3, 38, dim(VIOLET, .8))


GLASS_RIM, FIRE_SAP = (176, 206, 200), (255, 176, 66)


def gourd(s, x, y, r, color, full=.6, neck=3):
    """A round bottle with something in it that shines; (x, y) is its middle."""
    level = r - 2*r*full
    for dy in range(-r, r+1):
        for dx in range(-r, r+1):
            d = math.hypot(dx, dy)
            if d > r+.35:
                continue
            if d > r-.75:
                s.put(x+dx, y+dy, dim(GLASS_RIM, .55 + .3*(dx-dy)/(2*r)))
            elif dy > level:
                s.lit(x+dx, y+dy, mix(color, (255, 255, 255), .45) if dy < level+1 else
                      dim(color, 1.02 - .4*math.hypot(dx-r*.2, dy-r*.3)/r))
            else:
                s.put(x+dx, y+dy, mix((40, 56, 56), GLASS_RIM, .18))
    s.put(x-round(r*.45), y-round(r*.45), (250, 255, 250))
    for j in range(neck):
        for dx, c in ((-1, dim(GLASS_RIM, .7)), (0, (52, 70, 70)), (1, dim(GLASS_RIM, .9))):
            s.put(x+dx, y-r-j, c)


def mold_back(s):
    """The same from behind: the pot tips away from us, over the slab."""
    s.shade(.5)
    s.shape(-.48, .12, -.48, .12, 0, lambda u, v: 4, lambda u, v, z: s.rough((132, 126, 134), .07), 0)
    mx, my = (round(v) for v in s.at(-.3, -.06, 4))
    for dx, dy in ((0, -1), (0, 0), (0, 1), (-1, 0), (-2, 1), (-3, 0), (-1, -2), (-4, 1), (-5, 0), (1, 1)):
        s.lit(mx+dx, my+dy, (232, 190, 255) if abs(dx) < 2 else (176, 104, 244))
    x, y = s.at(.16, .16)
    px, py = x-8, y-14
    for j in range(round(my-py)):
        t = j/max(1, my-py)
        s.lit(px + (mx-px)*t**1.6 - 1.5*math.sin(math.pi*t), py+j, mix((236, 200, 255), (186, 112, 250), t))
        s.lit(px + 1 + (mx-px)*t**1.6 - 1.5*math.sin(math.pi*t), py+j, mix((236, 200, 255), (186, 112, 250), t))
    s.glow(mx, my-3, 38, dim(VIOLET, .8))
    for dx, dy in ((-4, 1), (-2, 2), (0, 1), (2, 2), (3, 0), (-1, 0)):
        s.lit(x+dx, y+dy, FIRE if dx % 2 else (214, 84, 40))
    s.glow(x, y, 40, dim(FIRE, .7))
    lean, cy = -.42, y-10                            # the pot: all we see is its round back
    for dy in range(-9, 10):
        for dx in range(-10, 11):
            u, v = dx*math.cos(lean) + dy*math.sin(lean), dy*math.cos(lean) - dx*math.sin(lean)
            wide = 7.5*math.sqrt(max(0, 1 - ((v-1)/7.5)**2)) if v > -4 else 6.8 if v > -6 else 0
            if abs(u) <= wide and v <= 7.5:
                soot = v > 3 and s.rng.random() < .5
                s.put(x+dx, cy+dy, s.rough(dim((70, 54, 56) if soot else (98, 72, 70), 1.2 if v <= -4 else .7 + .45*(u+wide)/(2*wide)), .1))
    s.stick(x-11, y+3, x-7, y-22, BARK, 2, -1)       # the frame is nearer to us than the pot
    s.stick(x+11, y-1, x+8, y-23, BARK, 2, 1)
    s.stick(x-9, y-20, x+10, y-22, BARK, 2)
    for dy in range(1, 5):
        s.put(x-3, y-20+dy, ROPE)
        s.put(x+4, y-21+dy, ROPE)
    for a, b, r, tall in ((.38, .0, .13, 4), (.04, .42, .14, 5), (.36, .34, .15, 5)):
        s.rock(a, b, r, tall)


def still(s, back=False):
    """Alchemy: a brew on a stump, and a hollow root that carries its steam
    over, drop by drop. Herbs hang above it to dry. back: seen from behind,
    where the herbs hang in front (and its left is its right: see make)."""
    s.shade(.5)
    x, y = (round(v) for v in s.at(-.05, -.05))

    def herbs(low):
        s.stick(x-9, y-2+low, x-8, y-31+low, BARK, 2, -1)
        s.stick(x-8, y-30+low, x+9, y-33+low, BARK, 2, 1)
        for dx, c in ((-3, (112, 150, 86)), (1, (190, 120, 150)), (5, (120, 160, 96))):
            for j in range(6):
                for i in range(-(j//2), j//2 + 1):
                    s.put(x+dx+i, y-30+j+low, s.rough(c, .2))
            s.put(x+dx, y-31+low, ROPE)
    if not back:
        herbs(0)
    s.stump(-.05, -.05, .36, 0, 9)
    gourd(s, x-3, y-16, 6, TEAL, neck=4)
    for i in range(41):                              # the root
        t = i/40
        px, py = round(x-3 + 15*t), round(y-26 - 5*math.sin(math.pi*min(1, t*1.15)) + 13*t**2.2)
        s.put(px, py, dim(WOOD, 1.1))
        s.put(px, py+1, dim(BARK, .8))
    s.rock(.42, -.2, .16, 3)
    gourd(s, x+12, y-4, 4, FIRE_SAP, .55, 2)
    for up in (8, 11):
        s.lit(x+12, y-up, FIRE_SAP)
    if back:
        herbs(4)
    else:
        x_, y_ = (round(v) for v in s.at(-.1, .42))  # what is done, at its foot
        gourd(s, x_-3, y_-2, 2, (236, 96, 120), .7, 2)
        gourd(s, x_+3, y_-1, 2, TEAL, .7, 2)
    s.shroom(x-11, y+3, 4, 2, BERRY)
    s.glow(x-3, y-16, 40, dim(TEAL, .75))
    s.glow(x+12, y-4, 26, dim(FIRE_SAP, .7))


def maw(s, back=False):
    """Enchanting: a snapping plant. It eats what you give it, and its sap
    runs down to the blade that stands in its roots."""
    s.shade(.5)
    x, y = (round(v) for v in s.at(*(.1, .1) if back else (-.12, -.12)))
    bx, by = (round(v) for v in s.at(*(-.42, 0) if back else (.2, .3)))      # where the blade is
    if back:
        blade(s, x, y, bx, by)
    for tip, up, wide in ((-15, 5, 3), (14, 7, 3), (-11, -5, 2.6), (12, -4, 2.6)):    # leaves on the ground
        petal(s, x, y, x+tip, y-up, wide, (70, 128, 68), (150, 190, 96))
    s.rock(0, 0, .34, 6, (104, 100, 98), moss=.8)
    hx, hy = x+1, y-27                               # where its head is
    for i in range(40):                              # the stem, bent like a neck
        t = i/39
        px, py = x-1 + 7*math.sin(math.pi*t) + 2*t, y-4 - 19*t
        for j in range(3):
            s.put(px+j, py, s.rough(dim((84, 146, 78), (1.1, .95, .7)[j]), .06))
        if i in (12, 24):
            petal(s, px+2, py, px+8, py-3, 1.6, (84, 146, 78), (150, 200, 100))
    for dy in range(-10, 11):                        # the head: two halves, open to the lower left
        for dx in range(-11, 12):
            d = math.hypot(dx/10.5, dy/9.5)
            way = (math.atan2(dy, dx) - 2.85 + math.pi) % (2*math.pi) - math.pi
            if d > 1:
                continue
            if back and abs(way) < .82:              # (only the edge of its lips)
                if d > .62:
                    s.put(hx+dx, hy+dy, s.rough((240, 118, 160) if d < .84 else (190, 66, 116), .05))
                else:
                    s.put(hx+dx, hy+dy, s.rough(dim((82, 150, 82), .9), .05))
            elif abs(way) < .5:                      # its throat
                if d < .86:
                    s.put(hx+dx, hy+dy, mix((92, 22, 52), (44, 12, 34), max(0, 1-d*1.2)))
            elif abs(way) < .82:                       # its lips
                s.put(hx+dx, hy+dy, s.rough((240, 118, 160) if abs(way) < .68 else (190, 66, 116), .05))
            else:
                spot = math.sin(dx*1.1+1)*math.sin(dy*1.2+dx*.4) > .62
                light = 1.12 - .4*(dx+dy+10)/20
                s.put(hx+dx, hy+dy, s.rough(dim((220, 116, 150) if spot else (82, 150, 82), light), .05))
    for side in (-1, 1):                             # its teeth
        for r in (4, 6.5, 9):
            if back and r < 9:
                continue
            tx, ty = hx + r*math.cos(2.85+side*.52)*1.05, hy + r*math.sin(2.85+side*.52)*.95
            for j in range(3 if r > 4 else 2):
                s.lit(tx + j*.3, ty + side*-j, (232, 226, 204))
    if back:
        s.glow(hx-4, hy, 24, dim((120, 236, 140), .4))
        return
    for dx, dy in ((-3, -1), (-4, -1), (-3, 0), (-4, 0), (-5, 0), (-4, 1)):          # what it chews on
        s.lit(hx+dx, hy+dy, (190, 255, 160))
    s.glow(hx-4, hy, 30, dim((120, 236, 140), .45))
    blade(s, x, y, bx, by)
    s.rock(.3, .36, .13, 3, (110, 106, 104), moss=.6)


def blade(s, x, y, bx, by):
    """It is stuck in the ground, and a root of the plant at (x, y) holds it."""
    for j in range(17):
        s.put(bx, by-j, (222, 232, 240) if j < 12 else (120, 82, 54))
        s.put(bx+1, by-j, (140, 154, 170) if j < 12 else (92, 62, 44))
    for i in range(-3, 5):
        s.put(bx+i, by-12, (226, 180, 88))
    s.put(bx, by-17, (226, 180, 88))
    s.put(bx+1, by-17, (190, 146, 70))
    s.stick(x-2, y-1, bx-3, by+1, (88, 122, 62), 2, -2)                              # a root winds up around it
    for j in range(22):
        t = j/21
        px, py = bx + .5 + 3*math.sin(t*10), by + 1 - t*10
        if math.cos(t*10) > -.25:
            s.lit(px, py, (150, 246, 140))
    s.glow(bx, by-5, 26, dim((120, 236, 140), .8))


def nest(s):
    """The bed: moss between logs, with a petal for a blanket."""
    s.shape(-.5, .5, -.5, 1.5, 0, lambda u, v: 0 if abs(u) < .5 and -.5 < v < 1.5 else None, s.floor, 0)

    def bed(u, v):                                   # soft, and round at its sides
        return 6 + 2*math.sqrt(max(0, 1 - (u/.44)**2)) if abs(u) < .42 and -.44 < v < 1.4 else None
    for i in range(17):                              # the head end: roots, grown together
        u = -.5 + i/16
        x, y = s.at(u, -.48)
        s.stick(x, y, x + (i % 3 - 1)*.6, y - 13 - 5*math.sin(math.pi*i/16) - (i*5 % 4), dim(BARK, (.8, 1.05, .92)[i % 3]), 2, (i % 2)*2-1)
    s.shape(-.42, .42, -.44, 1.4, 0, bed, lambda u, v, z: s.rough((132, 168, 104), .1), 0)

    def pillow(u, v):
        d = math.hypot(u/.34, (v+.2)/.2)
        return 8 + 3.4*math.sqrt(1-d*d) if d < 1 else None

    def blanket(u, v):
        fold = .3 + .05*math.sin(u*9)
        return 8.4 + 2*math.sqrt(max(0, 1 - (u/.5)**2)) + (1 if v < fold+.16 else 0) if abs(u) < .46 and fold < v < 1.44 else None
    s.shape(-.34, .34, -.4, 0, 0, pillow, (244, 232, 220), 0)
    s.shape(-.46, .46, .2, 1.44, 0, blanket,
            lambda u, v, z: s.rough((250, 196, 216) if v < .46 + .05*math.sin(u*9) else
                                    dim((206, 82, 136), .86 if abs(u*4 + math.sin(v*3)*.3) % 1 < .16 else 1), .04), 0)
    for (a0, b0), (a1, b1), side in (((.46, -.44), (.46, 1.44), 1), ((-.44, 1.46), (.46, 1.46), .8)):
        for low in (0, 4):                           # two logs lie along each side
            for i in range(81):
                x, y = s.at(a0+(a1-a0)*i/80, b0+(b1-b0)*i/80, low)
                for j, k in enumerate((.5, .86, 1.16, .96)):
                    s.put(x, y-j, s.rough(dim(MOSS if j == 3 and math.sin(i*.31+low) > .72 else BARK, k*side), .09))
    for low in (0, 4):                               # and show their cut ends at the corner
        x, y = (round(v) for v in s.at(.46, 1.46, low))
        s.drawing((".oo.", "ohho", "ohho", ".oo."), {"o": dim(BARK, .8), "h": HEART}, x, y+1)
    x, y = s.at(.46, -.5, 8)
    s.shroom(x, y, 4, 2, BERRY)
    s.shroom(x-4, y-1, 6, 2, BERRY)
    s.glow(x-2, y-6, 28, BERRY)


def heap(s, a0, a1, b0, b1, z0, height, color):
    """Like s.shape, but solid: its sides go down to z0."""
    n, m = math.ceil((a1-a0)*30), math.ceil((b1-b0)*30)
    for total in range(n+m+1):
        for i in range(max(0, total-m), min(n, total)+1):
            u, v = a0 + (a1-a0)*i/n, b0 + (b1-b0)*(total-i)/m
            z = height(u, v)
            if z is None:
                continue
            ahead, below = height(u+.04, v), height(u, v+.04)
            light = 1 + .05*max(-3, min(3, z - (z if ahead is None else ahead))) - .07*max(-3, min(3, z - (z if below is None else below)))
            side = .78 if ahead is None else .56
            x, y = s.at(u, v, z0+z)
            c = color(u, v, z)
            s.put(x, y, dim(c, light))
            for j in range(1, round(z)+1):           # (what is before it covers most of this)
                s.put(x, y+j, dim(c, side*(1 - .02*j)*s.rng.uniform(.93, 1.05)))


def nest_back(s):
    """The bed with its head end towards us."""
    s.shape(-.5, .5, -.5, 1.5, 0, lambda u, v: 0 if abs(u) < .5 and -.5 < v < 1.5 else None, s.floor, 0)

    def log(a0, b0, a1, b1, side):
        for low in (0, 4):
            for i in range(81):
                x, y = s.at(a0+(a1-a0)*i/80, b0+(b1-b0)*i/80, low)
                for j, k in enumerate((.5, .86, 1.16, .96)):
                    s.put(x, y-j, s.rough(dim(MOSS if j == 3 and math.sin(i*.31+low) > .72 else BARK, k*side), .09))
    log(-.44, -.46, .46, -.46, .8)
    s.shape(-.42, .42, -.4, 1.44, 0, lambda u, v: 6 + 2*math.sqrt(max(0, 1 - (u/.44)**2)) if abs(u) < .42 else None,
            lambda u, v, z: s.rough((132, 168, 104), .1), 0)

    def blanket(u, v):
        fold = .7 + .05*math.sin(u*9)
        return 8.4 + 2*math.sqrt(max(0, 1 - (u/.5)**2)) + (1 if v > fold-.16 else 0) if abs(u) < .46 and -.44 < v < fold else None
    s.shape(-.46, .46, -.44, .8, 0, blanket,
            lambda u, v, z: s.rough((250, 196, 216) if v > .54 + .05*math.sin(u*9) else
                                    dim((206, 82, 136), .86 if abs(u*4 + math.sin(v*3)*.3) % 1 < .16 else 1), .04), 0)

    def pillow(u, v):
        d = math.hypot(u/.34, (v-1.12)/.2)
        return 8 + 3.4*math.sqrt(1-d*d) if d < 1 else None
    s.shape(-.34, .34, .9, 1.34, 0, pillow, (244, 232, 220), 0)
    log(.46, -.44, .46, 1.44, 1)
    for i in range(23):                              # the roots of the head end, nearest to us
        u = -.5 + i/22
        x, y = s.at(u, 1.48)
        s.stick(x, y, x + (i % 3 - 1)*.6, y - 12 - 4*math.sin(math.pi*i/22) - (i*5 % 4), dim(BARK, (.72, .98, .84)[i % 3]), 2, (i % 2)*2-1)
        if i % 5 == 1:
            for j in range(3):
                s.put(x + j % 2, y-1-j, s.rough(MOSS, .15))
    x, y = s.at(-.5, 1.52)
    s.shroom(x+2, y, 6, 2, BERRY)
    s.shroom(x+6, y+3, 4, 2, BERRY)
    s.glow(x+3, y-6, 28, BERRY)


PILLOW = ("..aa..", ".abbb.", "abbbbc", "abbbbc", "bbbbbc", "bbbbcc", ".bccc.")


def couch(s, pillows=True):
    """For two: moss grown thick over a hollow log, with its back to the wall."""
    s.shape(-.5, .62, -.56, 1.62, 0, lambda u, v: 0, s.floor, 0)

    def soft(u, v):                                  # moss lies in heaps
        return .9*math.sin(v*7+1)*math.cos(u*6) + .6*math.sin(v*15+u*9)

    def moss(u, v, z):
        spot = math.sin(u*17+v*5) + math.sin(v*13-u*7)
        c = dim((112, 152, 84), 1.16 if spot > 1.2 else .86 if spot < -1.2 else 1)
        return s.rough(c, .07)

    def bark(u, v, z):
        return s.rough(dim(MOSS if math.sin(u*9+v*14) > .45 else BARK, 1.05), .1)

    def back(u, v):
        d = abs(u+.33)/.17
        return 17 + 2.2*math.sin(math.pi*(v+.5)/2) + 2*math.sqrt(1-d*d) + soft(u, v) if d < 1 else None

    def arm(b0):
        def height(u, v):
            d = abs(v-b0-.13)/.13
            return 10.5 + 2.5*math.sqrt(1-d*d) if d < 1 and u < .5 - .06*d*d else None
        heap(s, -.45, .5, b0, b0+.26, 0, height, bark)

    def cushion(u, v):
        d = max(0, (u-.3)/.2)
        return 6.6 + 1.6*math.sqrt(1-min(1, d*d)) + .5*soft(u, v) - (1.2 if abs(v-.5) < .03 else 0)
    heap(s, -.5, -.16, -.5, 1.5, 0, back, moss)
    arm(-.54)
    heap(s, -.2, .5, -.29, 1.29, 0, cushion, moss)

    for v, color in ((0, (200, 84, 134)), (1.02, (226, 204, 176))) if pillows else ():       # one for each
        x, y = (round(c) for c in s.at(-.08, v, 8))
        for j, row in enumerate(PILLOW):
            for i, c in enumerate(row):
                if c != ".":
                    s.put(x-3+i, y-7+j, dim(color, {"a": 1.12, "b": 1, "c": .76}[c]))
    for i in range(61):                              # roots hold it together along the front
        v = -.3 + 1.6*i/60
        x, y = s.at(.52, v)
        for j, k in enumerate((.55, .8, 1.05)):
            s.put(x, y-j, s.rough(dim(MOSS if j == 2 and math.sin(i*.5) > .4 else BARK, k), .1))
    s.before_fire()                                  # (what is in front of who sits there)
    arm(1.28)
    x, y = s.at(.5, 1.41, 9)
    s.drawing((".ooo.", "ohhho", "ohOho", "ohhho", ".ooo."), {"o": dim(BARK, .8), "h": HEART, "O": dim(HEART, .7)}, x, y-1)
    x, y = s.at(-.3, 1.64)
    s.shroom(x, y, 7, 3, BERRY)
    s.shroom(x-4, y+2, 4, 2, BERRY)
    s.glow(x-1, y-8, 40, BERRY)
    x, y = s.at(-.3, -.36, 18)                       # and one grows out of its back
    s.shroom(x, y, 4, 3, BERRY)
    s.glow(x, y-4, 84, dim(BERRY, .85))


def couch_back(s, pillows=True):
    """For two, from behind: the log that it grew on, and over it whoever
    sits there."""
    s.shape(-.62, .5, -.56, 1.62, 0, lambda u, v: 0, s.floor, 0)

    def soft(u, v):
        return .9*math.sin(v*7+1)*math.cos(u*6) + .6*math.sin(v*15+u*9)

    def moss(u, v, z):
        spot = math.sin(u*17+v*5) + math.sin(v*13-u*7)
        return s.rough(dim((112, 152, 84), 1.16 if spot > 1.2 else .86 if spot < -1.2 else 1), .07)

    def bark(u, v, z):
        return s.rough(dim(MOSS if math.sin(u*9+v*14) > .45 else BARK, 1.05), .1)

    def arm(b0):
        def height(u, v):
            d = abs(v-b0-.13)/.13
            return 10.5 + 2.5*math.sqrt(1-d*d) if d < 1 and u > -.5 + .06*d*d else None
        heap(s, -.5, .45, b0, b0+.26, 0, height, bark)

    def cushion(u, v):
        return 6.6 + 1.6*math.sqrt(1-min(1, max(0, (-u-.3)/.2)**2)) + .5*soft(u, v) - (1.2 if abs(v-.5) < .03 else 0)

    def back(u, v):
        d = abs(u-.33)/.17
        return 17 + 2.2*math.sin(math.pi*(v+.5)/2) + 2*math.sqrt(1-d*d) + soft(u, v) if d < 1 else None
    arm(-.54)
    heap(s, -.5, .2, -.29, 1.29, 0, cushion, moss)
    for v, color in ((0, (200, 84, 134)), (1.02, (226, 204, 176))) if pillows else ():
        x, y = (round(c) for c in s.at(.02, v, 11))
        for j, row in enumerate(PILLOW):
            for i, c in enumerate(row):
                if c != ".":
                    s.put(x-3+i, y-7+j, dim(color, {"a": 1.12, "b": 1, "c": .76}[c]))
    s.before_fire()
    arm(1.28)
    heap(s, .16, .5, -.5, 1.5, 0, back, moss)
    for i in range(97):                              # its bark, where the moss doesn't reach
        v = -.48 + 1.96*i/96
        x, y = s.at(.5, v)
        high = 8 + 3*math.sin(v*5+1) + 2*math.sin(v*13)
        for j in range(round(high)):
            groove = math.sin(i*.9 + math.sin(j*.5)) > .55
            s.put(x, y-j, s.rough(dim(BARK, .62 if groove else 1.02 - .02*j), .09))
    for v, z in ((.1, 5), (.86, 6)):                 # two knots
        x, y = (round(c) for c in s.at(.5, v, z))
        s.drawing((".oo.", "ohho", ".oo."), {"o": dim(BARK, .6), "h": dim(HEART, .8)}, x, y)
    x, y = s.at(.5, 1.41, 6)
    s.drawing((".ooo.", "ohhho", "ohOho", "ohhho", ".ooo."), {"o": dim(BARK, .8), "h": HEART, "O": dim(HEART, .7)}, x-5, y+1)
    x, y = s.at(.6, .42)
    s.shroom(x, y, 7, 3, BERRY)
    s.shroom(x+5, y-1, 4, 2, BERRY)
    s.glow(x+1, y-8, 40, BERRY)
    x, y = s.at(.33, 1.3, 19)
    s.shroom(x, y, 4, 3, BERRY)
    s.glow(x, y-4, 84, dim(BERRY, .85))


def table(s):
    """A slab of an old tree close to the floor, a cushion on each far side."""
    s.shape(-.5, 1.5, -.5, 1.5, 0,
            lambda u, v: 0 if math.hypot(u-.5, v-.5) < .98 + .03*math.sin(9*math.atan2(v-.5, u-.5)) else None,
            lambda u, v, z: s.rough((150, 96, 104) if .84 < math.hypot(u-.5, v-.5) < .9 else (112, 66, 84)
                                    if math.hypot(u-.5, v-.5) > .3 else (92, 56, 74), .08), 0)       # a woven mat
    for a, b, color in ((1.02, -.12, (96, 128, 170)), (-.12, 1.02, (214, 150, 74))):
        def height(u, v):
            d = math.hypot(u-a, v-b)/.42
            return 1 + 3*math.sqrt(1-d*d) if d < 1 else None
        s.shape(a-.44, a+.44, b-.44, b+.44, 0, height,
                lambda u, v, z: s.rough(dim(color, .8 if abs(math.hypot(u-a, v-b)-.3) < .035 else 1), .05), 0)
    s.before_fire()
    for dx, dy in ((-6, 0), (5, 1), (0, 4)):         # three stubby feet
        x, y = s.at(.75, .75)
        for j in range(4):
            for i in range(3):
                s.put(x+dx+i, y+dy-j, s.rough(dim(BARK, .7), .1))
    s.stump(.75, .75, .66, 4, 6)
    x, y = (round(v) for v in s.at(.42, .42, 6))     # a candle, half burnt down
    for j in range(3):
        for i in range(2):
            s.put(x+i, y-j, dim((240, 226, 200), 1 - .12*(1-i)))
    s.lit(x, y-3, (255, 206, 92))
    s.lit(x, y-4, (255, 244, 200))
    s.glow(x, y-3, 78, CANDLE)


def bath(s, back=False):
    """Half a barrel to sit in, for two: warm water, and hot stones at its foot."""
    if back:
        x, y = s.at(-.7, .5, 3)
        s.glow(x, y, 46, FIRE)
        for v in (-.42, 1.3):
            x, y = s.at(-.62, v)
            s.shroom(x, y, 14 if v > 0 else 6, 3, BERRY)
            s.glow(x, y-9, 40, BERRY)
    s.shape(-.75, .8, -.6, 1.75, 0, lambda u, v: 0 if math.hypot(u/.7, (v-.5)/1.12) < 1 else None, s.floor, 0)
    ru, rv, rim, water = .56, 1.02, 12, 9

    def far(u, v):
        return math.hypot(u/ru, (v-.5)/rv)

    def stave(u, v, z):
        way = math.atan2((v-.5)/rv, u/ru)
        n = math.floor(way*26/(2*math.pi))
        gap = (way*26/(2*math.pi)) % 1 < .14
        return s.rough(dim((156, 104, 70), .62 if gap else (1.04, .9, 1.12, .96)[n % 4]), .06)

    def wall(front):
        return lambda u, v: rim if .87 < far(u, v) < 1 and (u/ru + (v-.5)/rv > 0) == front else None
    heap(s, -.6, .6, -.56, 1.56, 0, wall(False), stave)
    s.shape(-.6, .6, -.56, 1.56, water, lambda u, v: 0 if far(u, v) < .9 else None,
            lambda u, v, z: s.rough(mix((150, 222, 214), (70, 160, 170), min(1, far(u, v)*1.05)) if math.sin(u*9+v*13) < .8
                                    else (206, 244, 236), .03), 0)
    s.before_fire()                                  # (what is in front of who sits in it)
    heap(s, -.6, .6, -.56, 1.56, 0, wall(True), stave)
    for low in (2, 8):                               # two hoops of rope
        for i in range(140):
            way = -math.pi/4 + math.pi*i/139
            x, y = s.at(ru*math.cos(way), .5 + rv*math.sin(way), low)
            s.put(x, y, s.rough(dim(ROPE, .75 if i % 5 else .5), .06))
            s.put(x, y-1, s.rough(dim(ROPE, 1.05 if i % 5 else .7), .06))
    if back:                                         # a towel over the rim, on the side without the stones
        for i in range(9):
            x, y = s.at(ru*math.cos(-.1+i*.05), .5 + rv*math.sin(-.1+i*.05), rim)
            for j in range(-1, 8 + (i % 3 == 0)):
                s.put(x, y+j, s.rough((214, 126, 160) if j in (5, 6) else (238, 226, 214), .04))
                s.put(x-1, y+j, s.rough((214, 126, 160) if j in (5, 6) else (238, 226, 214), .04))
        return
    for a, b, hot in ((.68, .02, 1), (.74, .5, 0), (.66, .9, 1)):    # hot stones
        x, y = (round(v) for v in s.at(a, b))
        s.drawing(("..aaa..", ".abbbc.", "abbbbcc", "bbbcccc", ".ccccd."), {"a": (168, 160, 164), "b": (134, 126, 132), "c": (104, 96, 104), "d": (74, 68, 78)}, x-3, y-3)
        for i, j in ((-1, -1), (0, 0), (1, 0), (2, -1)) if hot else ((0, -1), (1, 0)):
            s.lit(x+i, y+j, (255, 150, 84) if i % 2 else (236, 98, 62))
    x, y = s.at(.7, .5, 3)
    s.glow(x, y, 40, FIRE)
    x, y = s.at(-.35, 1.62)
    s.shroom(x, y, 6, 3, BERRY)
    s.shroom(x-4, y+1, 3, 2, BERRY)
    s.glow(x, y-7, 44, BERRY)


def stool(s, low=0, turn=0):
    """A mushroom to sit on; its cap is a circle as the floor shows it, half
    as high as it is wide. low: how far it is pressed down, in pixels; turn:
    0 to 7, which way its spots are."""
    x, y = (round(v) for v in s.at(0, 0))
    rx = 7.5 + min(1, low*.2)
    ry, tall, thick = rx/2, max(0, 5-low), 2 if low < 4 else 1

    def disc(i, j, wide=0.):
        return (i/(rx+wide))**2 + (j/(ry+wide/2))**2 < 1
    for j in range(-6, 7):                           # its shadow
        for i in range(-10, 11):
            if disc(i, j-1, .5):
                s.put(x+i, y+j, s.rough(s.floor, .08))
    for z in range(tall+3):                          # its foot: round too, and wider where it stands
        r = (4.9, 4.3, 3.7, 3.4)[min(z, 3)]
        for j in range(-3, 4):
            for i in range(-6, 7):
                if (i/r)**2 + (j/(r/2))**2 < 1:
                    s.put(x+i, y+j-z, s.rough(dim((232, 216, 192), 1.02 - .045*(i+3) - (.2 if z == 0 else .08 if z == 1 else 0)), .02))
    top = y - tall - thick
    for j in range(-6, 7):                           # the side of the cap, and what is under it
        for i in range(-10, 11):
            if disc(i, j):
                for k in range(thick, 0, -1):
                    s.put(x+i, top+j+k, s.rough(dim((150, 48, 76), 1.08 - .035*(i+9) - (.18 if k == thick else 0)), .03))
    for j in range(-6, 7):
        for i in range(-10, 11):
            if disc(i, j):
                edge = not disc(i, j+1) or not disc(i-1, j) or not disc(i, j-1)
                s.put(x+i, top+j, s.rough(dim((214, 82, 106), (1.14 if j < 0 or i < 0 else 1.04) if edge else 1 - .012*i), .02))
    for n in range(4):                               # its spots go around with it
        way = 2*math.pi*(n/4 + turn/8/4 + .07)
        i, j = round(math.cos(way)*rx*.64), round(math.sin(way)*ry*.62)
        for more in range(2):
            s.put(x+i+more-(i > 0), top+j, (252, 232, 218))


def moving(kind, *how):
    """What together.py moves: the same drawings, some other way."""
    s = Spot(kind, (110, 110), (55, 70))
    {"stool": stool}[kind](s, *how)
    return s.piece()


def hearth(s):
    """The heart of the home: a small Lotus, wide awake, in a ring of stones."""
    s.shape(-.86, .86, -.86, .86, 0, lambda u, v: 1 if math.hypot(u, v) < .84 else None,
            lambda u, v, z: s.rough(mix((70, 170, 178), (30, 84, 108), min(1, math.hypot(u, v)/.8)), .08), 0)
    ring = sorted((2*math.pi*i/15 for i in range(15)), key=lambda w: math.cos(w)+math.sin(w))

    def stones(ways):
        for way in ways:
            s.rock(.86*math.cos(way), .86*math.sin(way), s.rng.uniform(.13, .19), s.rng.uniform(3.5, 6.5), moss=.3)
    stones(ring[:7])
    fx, fy = s.at(0, 0, 2)
    for a, b in ((-.5, .3), (.42, -.4), (.42, .42), (-.1, .62)):                 # its pads
        x, y = s.at(a, b, 1)
        for dy in (-1, 0, 1, 2):
            for dx in range(-5, 6):
                if math.hypot(dx/5, dy/2.2) <= 1 and not (dx > 1 and dy == 0):
                    s.put(x+dx, y+dy, s.rough((70, 136, 78), .1))
    for off, tip, wide, color, rise in ((.5, 17, 3.6, (206, 84, 148), 2), (0, 13, 3.4, (236, 124, 178), 7),
                                        (.5, 8, 3, (252, 172, 208), 11)):
        for way in sorted((2*math.pi*(i+off)/9 for i in range(9)), key=math.sin):
            sx, sy = math.cos(way), math.sin(way)
            petal(s, fx + sx*3, fy + sy*1.5 - 1, fx + sx*tip, fy + sy*tip*.5 - rise, wide, color, (255, 226, 238), bend=-1)
    for dy in range(-3, 3):                          # and the light in it
        for dx in range(-5, 6):
            d = math.hypot(dx/5, dy/3)
            if d < 1:
                s.lit(fx+dx, fy-8+dy, mix((255, 250, 214), (255, 196, 120), d))
    for dx, dy in ((-3, 13), (2, 16), (0, 21), (4, 11), (-5, 18)):
        s.lit(fx+dx, fy-dy, (255, 214, 170))
    stones(ring[7:])
    s.glow(fx, fy-8, 100, dim(PINK, .62))
    s.glow(fx, fy-8, 52, dim((255, 200, 160), .7))


def mirror(s):
    """Skills: water that stands upright in a ring of roots, stars in it.
    It hangs on the wall to the left; its tile lies behind that wall."""
    x, y = (round(v) for v in s.at(.5, 0))
    for dx in range(-13, 14):
        for dy in range(-20, 21):
            d = math.hypot(dx/8.5, dy/12.5)
            way = math.atan2(dy/12.5, dx/8.5)
            rim = 1.24 + .07*math.sin(way*5) + .05*math.sin(way*11+1)
            px, py = x+dx, y - 16 + dy - math.floor(dx/2)
            if d < 1:
                wave = .5 + .5*math.sin(d*9 - dx*.2)
                s.lit(px, py, mix((38, 48, 116), (22, 24, 66), min(1, d*.7 + .3*wave)))
                if d > .86 and dy < 0:
                    s.lit(px, py, (112, 176, 226))
            elif d < rim:
                s.put(px, py, s.rough(dim((116, 88, 62), 1.15 if math.sin(way*13 + d*16) > 0 else .7), .1))
    stars = ((0, -9), (-4, -4), (4, -5), (-1, -1), (-5, 4), (3, 3), (0, 8), (6, 0))
    spot = [(x+dx, y - 16 + dy - math.floor(dx/2)) for dx, dy in stars]
    for i, j in ((0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (3, 5), (5, 6), (2, 7)):
        (x0, y0), (x1, y1) = spot[i], spot[j]
        n = max(abs(x1-x0), abs(y1-y0))
        for k in range(1, n):
            s.lit(x0 + (x1-x0)*k/n, y0 + (y1-y0)*k/n, (78, 96, 172))
    for i, (sx, sy) in enumerate(spot):
        s.lit(sx, sy, (240, 248, 255))
        if i in (0, 3, 5):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                s.lit(sx+dx, sy+dy, (134, 176, 240))
    for dx, dy in ((-9, -2), (8, 8), (-6, 12), (3, -16)):                        # moss and buds on the roots
        for k in range(3):
            s.put(x+dx+k-1, y - 16 + dy - math.floor(dx/2) + k % 2, s.rough(MOSS, .15))
    s.glow(x, y-16, 44, (110, 150, 255))


def rack(s):
    """Two forked branches along the left wall, a third across them."""
    s.shade(.44, .5)
    ends = []
    for v in (-.36, .36):
        x, y = s.at(-.04, v)
        s.stick(x, y, x+s.rng.choice((-1, 1)), y-16, BARK, 2, 1)
        s.stick(x, y-13, x-3, y-18, BARK, 1)
        s.stick(x+1, y-13, x+4, y-18, BARK, 1)
        ends.append((x, y-13))
    s.stick(ends[1][0]-2, ends[1][1]+1, ends[0][0]+2, ends[0][1]-1, WOOD, 2)
    for v, c, tall in ((-.2, (150, 158, 172), 13), (.02, (176, 140, 78), 15), (.22, (132, 142, 158), 12)):
        x, y = s.at(.16, v)
        for j in range(tall):
            s.put(x - j//6, y-j, s.rough(c if j > 4 else (92, 64, 46), .1))
            if 6 < j < tall-1:
                s.put(x+1 - j//6, y-j, dim(c, .7))
        for dx in (-1, 1, 2):
            s.put(x+dx, y-5, dim(ROPE, .8))


def rack_back(s):
    """The same from the wall's side: the blades hang behind the branches."""
    s.shade(.44, .5)
    for v, c, tall in ((-.22, (132, 142, 158), 14), (-.02, (176, 140, 78), 17), (.2, (150, 158, 172), 15)):
        x, y = s.at(-.12, v)
        for j in range(tall):
            s.put(x + j//6, y-j, s.rough(c if j > 4 else (92, 64, 46), .1))
            if 6 < j < tall-1:
                s.put(x+1 + j//6, y-j, dim(c, .7))
    ends = []
    for v in (-.36, .36):
        x, y = s.at(.08, v)
        s.stick(x, y, x+s.rng.choice((-1, 1)), y-16, BARK, 2, 1)
        s.stick(x, y-13, x-3, y-18, BARK, 1)
        s.stick(x+1, y-13, x+4, y-18, BARK, 1)
        ends.append((x, y-13))
    s.stick(ends[1][0]-2, ends[1][1]+1, ends[0][0]+2, ends[0][1]-1, WOOD, 2)
    for k in (.25, .5, .75):                         # the loops that hold them
        x, y = (ends[1][i] + (ends[0][i]-ends[1][i])*k for i in (0, 1))
        for j in range(3):
            s.put(x, y-1+j, ROPE)


def dummy(s, back=False):
    """A sack of straw on a crooked stick."""
    s.shade(.3)
    x, y = s.at(0, 0)
    s.stick(x, y, x, y-9, BARK, 2)
    s.stick(x-7, y-11, x+8, y-13, BARK, 2)
    for j in range(9):
        w = (3, 4, 4, 4, 4, 4, 3, 3, 2)[j]
        for i in range(-w, w+1):
            s.put(x+i, y-6-j, s.rough(dim(STRAW, .8 if i < 0 else 1), .16))
        if j == 3:
            for i in range(-w, w+1):
                s.put(x+i, y-6-j, (112, 76, 52))
    for i, j in ((-6, -9), (-7, -8), (8, -10), (9, -11), (-3, -5), (3, -5), (0, -4)):
        s.put(x+i, y+j, STRAW)
    s.drawing((".hhhh.", "hhhhhh", "hxhhxh" if not back else "hhhshh", "hhhhhh", ".hsshh" if not back else ".hhhh.", "..rr.."), {"h": (164, 134, 96), "x": (60, 44, 40), "s": (92, 62, 48), "r": ROPE}, x+1, y-14)
    if back:                                 # laced up with rope
        for j in (0, 2, 4, 6):
            for dx, dy in ((-1, 0), (0, 1), (1, 0)):
                s.put(x+dx, y-13+j+dy, dim(ROPE, .9))
        return
    for dx, dy in ((-1, 10), (0, 9), (1, 8), (2, 7)):        # where she keeps hitting it
        s.put(x+dx, y-dy, (96, 60, 48))


def threshold(s):
    """The way out: a woven carpet, half a tile deep, adrift at the floor's edge."""
    def weave(u, v, z):
        end = .5-abs(v)                              # (stripes at both ends, a row of petals between)
        if end < .06 or .12 < end < .16:
            return s.rough((232, 188, 120), .05)
        if .06 <= end <= .12:
            return s.rough((96, 38, 84), .06)
        if abs(abs(v*4) % 1 - .5) + abs(u+.19)*3.4 < .42:
            return s.rough((255, 184, 212), .05)
        return s.rough((168, 54, 108) if abs(u+.19) < .2 else (122, 40, 92), .06)
    s.shape(-.44, .06, -.5, .5, 0, lambda u, v: .6*math.sin(v*9), weave, 0)      # (it hangs in soft waves)
    for i in range(6):                               # fringe at both ends
        u = -.42 + i*.09
        for v, dx, dy in ((.5, -1, 1), (-.5, 1, -1)):
            x, y = s.at(u, v, .6*math.sin(v*9))
            s.put(x+dx, y+dy, (240, 206, 150))
            s.put(x+dx*2, y+dy+1, (196, 154, 104))
    s.glow(*s.at(-.19, 0, 3), 34, dim((255, 150, 190), .5))


# ---------------------------------------------------------------- outside
def lantern(s):
    """At the shore: a glowing bud on a crooked branch, and a board."""
    x, y = (round(v) for v in s.at(0, 0))
    s.stick(x-1, y, x-2, y-15, BARK, 2, 1.5)
    s.stick(x-2, y-15, x+5, y-17, BARK, 1)
    s.put(x+5, y-16, ROPE)
    s.drawing((".p.", "plp", "pwp", ".p."), {"p": (250, 130, 190), "l": (255, 206, 226), "w": (255, 240, 200)}, x+5, y-12, lit="plw")
    s.drawing(("bbbb.", "bddbb", "bbbb."), {"b": (150, 108, 72), "d": (74, 52, 40)}, x+1, y-6)
    s.glow(x+5, y-13, 44, (255, 150, 170))


def toadstool(s):
    x, y = (round(v) for v in s.at(0, 0))
    s.shroom(x+5, y+1, 3, 1, PINK)
    s.shroom(x, y, 6, 4, PINK)
    s.glow(x, y-6, 26, PINK)


CROPS = {"radish": ("l.l", ".l.", ".r."), "herb": ("l.l", "lll", ".l."), "flowers": (".p.", "pyp", ".l.")}


def plot(kind):
    """Dug earth between branches."""
    def draw(s):
        s.shape(-.44, .44, -.44, .44, 0, lambda u, v: 1.5 + .6*math.sin(v*22),
                lambda u, v, z: s.rough((78, 58, 54), .16), 0)
        for (a0, b0), (a1, b1) in (((-.46, -.46), (.46, -.46)), ((-.46, -.46), (-.46, .46))):
            s.stick(*s.at(a0, b0, 2), *s.at(a1, b1, 2), BARK, 2)
        for u in (-.25, .05, .32):
            for v in (-.2, .2):
                s.drawing(CROPS[kind], {"l": (104, 168, 92), "r": (214, 84, 116), "p": (250, 176, 212), "y": (246, 204, 92)},
                          *s.at(u + s.rng.uniform(-.05, .05), v, 2))
        for (a0, b0), (a1, b1) in (((.46, -.46), (.46, .46)), ((-.46, .46), (.46, .46))):
            s.stick(*s.at(a0, b0, 2), *s.at(a1, b1, 2), BARK, 2)
    return draw


def blossom(tall, wide):
    """A crooked tree, all pink."""
    def draw(s):
        x, y = (round(v) for v in s.at(0, 0))
        for dx in range(-wide, wide+1):
            for dy in (-1, 0, 1, 2):
                if abs(dx) + abs(dy)*3 < wide + 2:
                    s.put(x+dx, y+dy, s.floor)
        lean = s.rng.choice((-3, 3))
        for dx, thick in ((-2, 2), (2, 2), (0, 4)):
            s.stick(x+dx*2, y+1, x+lean, y - tall*.55, (98, 70, 72), thick, -lean)
        puffs = [(lean, tall*.72, wide), (lean-wide*.62, tall*.56, wide*.62), (lean+wide*.62, tall*.54, wide*.66), (lean*1.4, tall*.93, wide*.58)]
        for px, py, r in puffs:
            for dy in range(-round(r*.8), round(r*.8)+1):
                for dx in range(-round(r), round(r)+1):
                    d = math.hypot(dx/r, dy/(r*.8))
                    if d < s.rng.uniform(.84, 1.08):
                        light = .5 + .5*(-dy/(r*.8)) * .7 + .15*dx/r + s.rng.uniform(-.16, .16)
                        c = mix((158, 62, 118), (255, 176, 212), min(1, max(0, light)))
                        s.put(x+px+dx, y-py+dy, c if s.rng.random() > .05 else (112, 158, 92))
        for _ in range(5):                   # and what it has let fall
            s.put(x + s.rng.randint(-wide-3, wide+3), y + s.rng.randint(0, 4), (240, 150, 194))
    return draw


def bush(color, spots):
    def draw(s):
        def height(u, v):
            d = (u*u + v*v)/.17
            return 8*math.sqrt(1-d)*(1 + .16*math.sin(u*17)*math.cos(v*15)) if d < 1 else None
        s.shape(-.42, .42, -.42, .42, 0, height, lambda u, v, z: spots if s.rng.random() < .1 else s.rough(color, .12), 0)
    return draw


def boulder(s):
    s.shade(.3)
    s.rock(0, 0, .25, 6, moss=.4)


def reeds(s):
    for k in range(7):
        x, y = s.at(s.rng.uniform(-.3, .3), s.rng.uniform(-.3, .3))
        h = s.rng.randint(8, 14)
        for j in range(h):
            s.put(x + (j > h*.6), y-j, (84, 132, 76) if j < h-3 or k % 2 else (228, 112, 168))


def tuft(color):
    def draw(s):
        for _ in range(6):
            x, y = s.at(s.rng.uniform(-.4, .4), s.rng.uniform(-.4, .4))
            for dx, n in ((-2, 2), (-1, 4), (0, 5), (1, 3), (2, 2)):
                for j in range(n):
                    s.put(x+dx + (j > 2)*(dx > 0) - (j > 2)*(dx < 0), y-j, s.rough(mix(dim(color, .6), color, j/4), .08))
    return draw


def buds(s):
    """Flowers, some of them awake."""
    for k in range(5):
        x, y = s.at(s.rng.uniform(-.38, .38), s.rng.uniform(-.38, .38))
        s.put(x, y, (74, 122, 70))
        s.put(x, y-1, (74, 122, 70))
        for dx, dy in ((-1, 2), (1, 2), (0, 3), (0, 1)):
            s.put(x+dx, y-dy, (244, 140, 190))
        (s.lit if k < 2 else s.put)(x, y-2, (255, 232, 170))


def lily(r, bloom, turn):
    """A pad to stand on; it lies flat on the water."""
    def draw(s):
        x, y = (round(v) for v in s.at(0, 0))
        rx, ry = r*18, r*9
        for dy in range(-math.ceil(ry)-1, math.ceil(ry)+3):
            for dx in range(-math.ceil(rx)-1, math.ceil(rx)+2):
                way = math.atan2(dy/ry, dx/rx)
                d = math.hypot(dx/rx, dy/ry) * (1 + .05*math.sin(way*5 + turn))
                off = abs((way - turn + math.pi) % (2*math.pi) - math.pi)
                if d <= 1 and (off > .38 or d < .12):
                    vein = d > .15 and abs(((way-turn)/(math.pi/3.5) + .5) % 1 - .5)*d*rx*.9 < .55
                    s.put(x+dx, y+dy, s.rough((116, 172, 96) if vein else (82, 144, 80) if d < .84 else
                                              (206, 122, 160) if dy < 0 else (142, 74, 112), .06))
                elif math.hypot(dx/rx, (dy-1.6)/ry) <= 1 < d:
                    s.put(x+dx, y+dy, (30, 76, 84))              # its shadow
        if bloom:
            x, y = s.at(-r*.35, -r*.35, 2)
            s.drawing(("..p..", "p.l.p", "pplpp", ".dyd."), buildings.PETALS, x, y, lit="ly")
            s.glow(x, y-2, 18, PINK)
    return draw


def petal(s, x0, y0, x1, y1, wide, color, pale=(255, 210, 230), bend=0.):
    """One big petal from its foot to its tip, with veins and torn edges."""
    nx, ny, n = y0-y1, x1-x0, 90
    far = math.hypot(nx, ny) or 1
    for i in range(n+1):
        t = i/n
        w = wide*math.sin(math.pi*min(1, .28 + t*.72)) * (1 + .06*math.sin(t*23 + x1))
        px, py = x0 + (x1-x0)*t, y0 + (y1-y0)*t - bend*math.sin(math.pi*t)
        c = mix(dim(color, .62), mix(color, pale, .6), t)
        for j in range(-int(w*2), int(w*2)+1):
            e = abs(j)/(w*2 + .01)
            k = .72 if e > .82 else 1.08 if e < .1 else .92 if abs(j) % 4 == 0 else 1
            s.put(px + nx/far*j/2, py + ny/far*j/2, s.rough(dim(c, k), .04))


def flower(s):
    """The Lotus itself, with the hut on it. Its (0, 0) is its middle."""
    def leaf(u, v):
        return 1 if math.hypot(u, v) < 2.25 and not .55 < math.atan2(v, u) - 1.9 < .8 else None
    s.shape(-2.3, 2.3, -2.3, 2.3, 0, leaf, lambda u, v, z: s.rough(dim((62, 116, 70), 1.1 if int(math.atan2(v, u)*5) % 2 else 1), .07), 0)
    fx, fy = s.at(0, 0)
    for off, tip, wide, color, rise in ((.5, 45, 8.5, (196, 78, 142), 4), (0, 38, 8, (224, 112, 168), 7)):
        for way in sorted((2*math.pi*(i+off)/12 for i in range(12)), key=math.sin):
            sx, sy = math.cos(way), math.sin(way)
            petal(s, fx + sx*8, fy + sy*4 - 3, fx + sx*tip, fy + sy*tip*.5 - rise - max(0, -sy)*15, wide, color,
                  bend=1.2 if sy < 0 else -1.8)
    s.lift = LIFT
    s.shape(-1.45, 1.45, -1.45, 1.45, 0, lambda u, v: 0 if math.hypot(u, v) < 1.42 else None,
            lambda u, v, z: s.rough((226, 178, 86) if math.hypot(u, v) > 1.28 else (150, 134, 78), .12), 0)
    hut(s)
    s.lift = 0
    s.glow(fx, fy+8, 60, dim(PINK, .55))


def hut_foot(s, d):
    """The lowest row of the round wall, d pixels right of its middle."""
    x, y = (round(v) for v in s.at(0, 0))
    return x+d, round(y + HUT_R*8.5*math.sqrt(max(0, 1 - (d/(HUT_R*17))**2)))


def door(s):
    """Only the hut's door: what lights up when you stand before it."""
    s.lift = LIFT
    for d in range(8, 19):
        tall = round(15*math.sqrt(max(0, 1 - abs((d-13)/5.6)**3))) + (d % 3 == 0)
        x, foot = hut_foot(s, d)
        for j in range(tall+1):
            rim = j >= tall-1 or d in (8, 18)
            s.put(x, foot-j, s.rough(BARK if rim else dim(WOOD, .58) if d in (11, 14) else dim(WOOD, .82), .12))
    for d in range(9, 18):                   # two straps hold the boards
        for z in (4, 10):
            x, foot = hut_foot(s, d)
            s.put(x, foot-z, dim(ROPE, .72))
    x, foot = hut_foot(s, 16)
    s.lit(x, foot-7, (255, 214, 120))
    s.lift = 0


def hut(s):
    x, y = (round(v) for v in s.at(0, 0))
    for d in range(-19, 20):                 # an old mushroom's stem: grooves, stains, moss below
        x_, foot = hut_foot(s, d)
        groove = s.rng.choice((.8, .92, 1, 1, 1.06))
        moss = s.rng.randint(0, 5)
        for j in range(HUT_H+1):
            k = (.7 + .36*(d/19 + 1)/2) * groove
            s.put(x_, foot-j, s.rough(dim(MOSS, .8) if j < moss else dim(MUSHROOM, k), .06))
    for d, r in ((-11, 3), (2, 4)):          # knotholes with light in them
        for i in range(-r-2, r+3):
            x_, foot = hut_foot(s, d+i)
            for j in range(-6, 7):
                q = math.hypot(i*4/r, j*(1 + .1*math.sin(i*2 + d)))
                if q <= 5.6:
                    if q > 4:
                        s.put(x_, foot-11-j, s.rough(BARK, .16))
                    else:
                        s.lit(x_, foot-11-j, mix((255, 226, 140), (232, 132, 62), min(1, max(0, q/4 - .1))))
        x_, foot = hut_foot(s, d)
        s.glow(x_, foot-7, 32, dim(CANDLE, .62))
    lift = s.lift
    door(s)
    s.lift = lift

    def skin(u, v, z):
        d = math.hypot(u, v)/(HUT_R + .3)
        n = math.sin(u*5.1 + 1.3)*math.cos(v*4.3) + .5*math.sin(u*11 + v*7) + .75*(d-.62)
        if n > .3:
            return s.rough(MOSS, .16)
        return s.rough(THATCH if int(math.atan2(v, u)*11) % 2 else dim(THATCH, .78), .14)
    s.cone(0, 0, HUT_R+.32, HUT_H-1, 24, skin, .85, 0)
    for dx in range(-24, 25):                # straw and moss hang from the edge, no two the same
        low = y - 20 + 10*math.sqrt(1 - (dx/26)**2)*.98
        for j in range(s.rng.choice((0, 1, 2, 2, 3, 6))):
            s.put(x+dx, low+j, s.rough(MOSS if dx % 5 else THATCH, .14))
    for dx, dy, glows in ((-17, -5, 0), (-9, 1, 1), (3, 3, 0), (14, -3, 1), (-6, -13, 1), (9, -12, 0), (19, -7, 0)):
        for i, j in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            s.put(x+dx+i, y-20+dy+j, (240, 140, 188))
        (s.lit if glows else s.put)(x+dx, y-20+dy, (255, 226, 140))
    s.stick(*s.at(.44, -.2, 26), *s.at(.54, -.2, 41), (112, 104, 104), 4)       # a crooked flue
    for k in range(9):                       # a vine up the wall
        x_, foot = hut_foot(s, -17 + k//3)
        for j in range(2):
            s.put(x_ + (k+j) % 2, foot-k*2-j, (78, 126, 70))
        if k in (4, 7):
            s.lit(x_+1, foot-k*2, PINK)


# ---------------------------------------------------------------- all of them
Ware = namedtuple("Ware", "draw wide long flat round", defaults=(1, 1, False, False))
WARES = {"hearth": Ware(hearth, round=True), "cookfire": Ware(cookfire), "workbench": Ware(workbench),
         "mold": Ware(mold), "still": Ware(still), "maw": Ware(maw), "nest": Ware(nest, 1, 2), "couch": Ware(couch, 1, 2),
         "bare couch": Ware(lambda s: couch(s, False), 1, 2), "table": Ware(table, 2, 2), "bath": Ware(bath, 1, 2),
         "stool": Ware(stool), "bare stool": Ware(lambda s: s.shade(.4)), "mirror": Ware(mirror),
         "rack": Ware(rack), "dummy": Ware(dummy),
         "threshold": Ware(threshold, round=True),
         "flower": Ware(flower, round=True), "door": Ware(door, round=True),
         "lantern": Ware(lantern, round=True), "toadstool": Ware(toadstool, round=True),
         "radish": Ware(plot("radish")), "herb": Ware(plot("herb")), "flowers": Ware(plot("flowers")),
         "blossom": Ware(blossom(34, 12), round=True),
         "young blossom": Ware(blossom(20, 7), round=True),
         "bush": Ware(bush((74, 126, 76), (240, 132, 184)), round=True),
         "pink bush": Ware(bush((206, 96, 150), (255, 190, 218)), round=True),
         "stone": Ware(boulder, round=True), "reeds": Ware(reeds, round=True),
         "grass": Ware(tuft((112, 172, 96)), round=True), "pink grass": Ware(tuft((236, 128, 178)), round=True),
         "buds": Ware(buds, round=True)}
for _i, (_r, _bloom) in enumerate(((.5, 0), (.42, 1), (.46, 0), (.46, 1), (.4, 1), (.28, 0), (.44, 0), (.3, 0), (.36, 1),
                                   (.3, 0), (.36, 0), (.36, 1), (.34, 0), (.26, 0), (.42, 1), (.34, 0),
                                   (.4, 1), (.32, 0), (.3, 1))):
    WARES[f"pad {_i}"] = Ware(lily(_r, _bloom, (_i*2.4) % 6.28), flat=True)


# Furniture that can be moved looks the same wherever it stands: its seed, and
# how it looks from behind (None: it is round, so that it has only two turns).
BACKS = {"couch": ("-0.56.5", couch_back), "bare couch": ("-0.56.5", lambda s: couch_back(s, False)), "table": ("6.51.5", None),
         "stool": ("6.54.5", None), "bare stool": ("6.54.5", None), "bath": ("8.50.5", lambda s: bath(s, True)),
         "nest": ("0.50.5", nest_back), "rack": ("0.55.5", rack_back), "dummy": ("2.56.5", lambda s: dummy(s, True)),
         "mold": ("4.56.5", mold_back), "maw": ("6.50.5", lambda s: maw(s, True)), "workbench": ("4.50.5", lambda s: workbench(s, True)),
         "cookfire": ("2.50.5", None), "still": ("6.56.5", lambda s: still(s, True))}
# A turned piece is a ware of its own, "couch@1": 0 looks to the lower right,
# 1 to the lower left, 2 to the upper left, 3 to the upper right. 1 and 3 are
# 0 and 2 in the mirror, their tiles too.
for _name, (_, _back) in BACKS.items():
    _ware = WARES[_name]
    for _turn in (1, 2, 3) if _back else (1,):
        _w, _l = (_ware.long, _ware.wide) if _turn % 2 else (_ware.wide, _ware.long)
        WARES[f"{_name}@{_turn}"] = _ware._replace(draw=_back if _turn > 1 else _ware.draw, wide=_w, long=_l)


def base(name):
    """What a piece is, however it is turned."""
    return name.partition("@")[0]


def turn(name):
    return int(name.partition("@")[2] or 0)


def turned(name, way):
    """The name of a piece that is turned that way."""
    return f"{base(name)}@{way}" if way else base(name)


# The owner wants only the front sides for now, and the drawings from behind
# kept for later: True, and R turns the pieces through those too.
BACK_SIDES = False


def turns(name):
    """How many ways there are to turn it."""
    return 4 if BACK_SIDES and BACKS[name][1] else 2


def mirror_image(piece):
    """A drawing with its right and left swapped."""
    def flip(s):
        return s and pygame.transform.flip(s, True, False)
    return Piece(flip(piece.surface), flip(piece.own), 1 - piece.x - piece.surface.get_width(), piece.y,
                 [(-x, *rest) for x, *rest in piece.lights], [(-x, y) for x, y in piece.fires], flip(piece.fore))


def make(name, seed=0):
    """The drawing of one thing, before the dark lies on it."""
    big = name in ("flower", "door")
    s = Spot(f"{base(name).removeprefix('bare ')}{seed}", (130, 130) if big else (110, 110), (65, 84) if big else (55, 70))
    WARES[name].draw(s)
    return s.piece()


# ---------------------------------------------------------------- the floors
GRAIN = 210, 106                             # the largest floor's half width and height, in art pixels
GLASS = {"day": (150, 176, 176), "dawn": (196, 140, 170), "dusk": (214, 112, 96), "night": (70, 84, 160)}


def hollow(s, x, y, r, color):
    """A knothole in the wall; the sky shines through."""
    for i in range(-r-2, r+3):
        for j in range(-r-2, r+3):
            d = math.hypot(i, j) * (1 + .1*math.sin(math.atan2(j, i)*3 + x))
            if d < r-.6:
                s.lit(x+i, y+j, mix(color, dim(color, .55), min(1, max(0, (j+r)/(2*r)))))
            elif d < r+1.4:
                s.put(x+i, y+j, s.rough(BARK, .2))


def grain():
    """What is random about a floor's pixels, by where they are from its
    middle: a floor that grows keeps the look of the part it had."""
    rng, wide, high = random.Random("floor"), 2*GRAIN[0]+1, 2*GRAIN[1]+1
    return [[(rng.random(), rng.random(), rng.random()) for _ in range(wide)] for _ in range(high)]


def room(n, look):
    """The inside: n x n tiles of leaf and the two far walls, all grown.
    Returns a Piece like every other; its (0, 0) is the floor's far corner."""
    cx, cy, half = n*W + 5, 38, n*W
    s = Spot("room", (half*2 + 11, 38 + n*H*2 + 20), (cx, cy))
    rng, low = s.rng, cy + n*H*2
    droop = [rng.randint(0, 2) for _ in range(half*2 + 1)]
    for x in range(cx-half, cx+half+1):      # the leaf's thick, torn edge, with roots under it
        i = x-cx+half
        root = rng.random() < .14 and rng.randint(1, 4)
        for z in range(7 + droop[i] + root):
            c = dim(LEAF, 1.2) if z == 0 else dim(LEAF, 1.05 - .06*z) if z < 7 + droop[i] else BARK
            s.put(x, low - abs(x-cx)/2 + z, s.rough(dim(c, 1 if x > cx else .8), .1))
    middle, grown, grains = n/2, (n-7)/2, grain()
    for y in range(cy-1, low+1):
        for x in range(cx-half, cx+half+1):
            u, v = (x-cx)/W, (y-cy)/H
            a, b = (u+v)/2, (v-u)/2
            if not (0 <= a < n and 0 <= b < n):
                continue
            way, far = math.atan2(b-middle, a-middle), math.hypot(a-middle, b-middle)
            one, two, _ = grains[y-cy-n*H+GRAIN[1]][x-cx+GRAIN[0]]
            c = dim(LEAF, .92 + .16*one)
            a, b = a-grown, b-grown
            patch = math.sin(a*2.3+1)*math.cos(b*2.9) + .5*math.sin(a*6.1+b*4.7)
            if patch > .55:                  # moss has come in
                c = dim(MOSS, .82*(.84 + .32*one))
            elif patch < -.7:
                c = dim(c, .86)
            if (a % 1 < .08 or b % 1 < .08) and two < .62:
                c = dim(c, .72)              # the tiles, half grown over
            vein = abs((way/(math.pi/5) + .06*math.sin(far*5) + .5) % 1 - .5)*far*.63
            if far > .5 and vein < .035:
                c = dim(c, 1.3)
            s.put(x, y, c)
    grooves = [rng.choice((.78, .9, .96, 1, 1, 1.05)) for _ in range(half*2 + 1)]
    for x in range(cx-half, cx+half+1):      # the walls, cut from one old mushroom
        i = x-cx+half
        foot, k = cy + abs(x-cx)/2, 1. if x > cx else .86
        k *= min(1, .72 + .05*abs(x-cx))
        top = 28 + round(1.6*math.sin(i*.21) + 1.2*math.sin(i*.5 + 1))
        moss = max(0, round(3 + 3*math.sin(i*.17 + 2) + rng.uniform(-1, 1)))
        for j in range(top):
            stain = math.sin(i*.13 + j*.21) + math.sin(i*.31 - j*.17)
            c = dim(MUSHROOM, k*grooves[i]*(.86 if stain > 1.15 else 1)*(1 - .012*max(0, j-14)))
            s.put(x, foot-j, s.rough(dim(MOSS, .7*k) if j < moss else c, .045))
        for j in range(top, top + 5 + (i*7) % 3):    # thatch over it, never even
            s.put(x, foot-j, s.rough(dim(MOSS if math.sin(i*.31) + .6*math.sin(i*.83+2) > .1 else THATCH, k), .2))
        if rng.random() < .12:
            for j in range(rng.randint(1, 5)):
                s.put(x, foot-top+j, s.rough(MOSS if i % 3 else THATCH, .15))
    for x0, r in ((round(half*.5), 5),):
        y0 = cy + abs(x0)//2 - 17
        hollow(s, cx+x0, y0, r, GLASS[look])
        s.glow(cx+x0, y0+4, 30, dim(GLASS[look], .7))
    return s


GROUND, WATER, SHORE = (88, 144, 82), (46, 116, 128), (150, 142, 118)
GLINTS = 6                                   # pictures of the moving light on the water


def yard(rows):
    """The outside: rows of "L" (land) and "W" (water), rows[b][a]. All of it
    grows on one great lotus: green above, and its petals around the edge.
    It looks the same wherever the home is. Returns it and the glints."""
    n = len(rows)
    cx, cy, half = n*W + 10, 26, n*W
    s = Spot("yard", (half*2 + 21, cy + n*H*2 + 24), (cx, cy))
    rng = s.rng
    glints = [Pixels(s.p.w, s.p.h, True) for _ in range(GLINTS)]

    def wet(i, j):
        return rows[j][i] == "W" if 0 <= i < n and 0 <= j < n else None
    low, grown, grains = cy + n*H*2, (n-9)/2, grain()
    for color, tall, off in (((160, 58, 114), 17, 0), ((214, 100, 156), 13, .5)):      # two rows of petals
        for side in (-1, 1):
            for i in range(n+1):
                t = (i+off)/n
                if t > 1:
                    continue
                x, y = cx + side*half*t, low - half*t/2
                petal(s, x, y-1, x + side*3, y+tall-2, 7.5, color if side > 0 else dim(color, .82), (255, 186, 214))
    for i in range(half*2 + 1):              # the rim, water where the pool runs out
        x = cx-half+i
        k = min(n-1, i//W) if x <= cx else min(n-1, max(0, (half*2-i)//W))
        w = wet(k, n-1) if x <= cx else wet(n-1, k)
        for z in range(4 + rng.randint(0, 2) + (2 if w else 0)):
            c = dim(WATER, .95 if z else 1.4) if w else dim(GROUND, 1.1 if z < 1 else .7)
            s.put(x, low - abs(x-cx)/2 + z, s.rough(dim(c, .9 if x > cx else .72), .1))
    for y in range(cy-1, low+1):
        for x in range(cx-half, cx+half+1):
            u, v = (x-cx)/W, (y-cy)/H
            a, b = (u+v)/2, (v-u)/2
            if not (0 <= a < n and 0 <= b < n):
                continue
            ti, tj, fa, fb = int(a), int(b), a % 1, b % 1
            one, two, three = grains[y-cy-n*H+GRAIN[1]][x-cx+GRAIN[0]]
            a, b, left, down = a-grown, b-grown, x-cx+9*W+10, y-cy-n*H+26+9*H     # (as in the first yard)
            if not wet(ti, tj):
                patch = math.sin(a*2.1+b)*math.cos(b*1.7-a*.6)
                c = GROUND if patch < .45 else (112, 150, 86)
                r = one
                if r < .05 + .07*(patch < -.4):              # fallen petals
                    c = (232, 136, 182) if r < .05 else (196, 96, 146)
                elif (fa < .07 or fb < .07) and two < .5:
                    c = dim(c, .8)
                s.put(x, y, dim(c, .9 + .2*three))
                continue
            la, lb, ra, rb = (wet(*t) is False for t in ((ti-1, tj), (ti, tj-1), (ti+1, tj), (ti, tj+1)))
            ragged = .2 + .07*math.sin(left*.9)
            if la and fa < ragged or lb and fb < ragged:     # the bank: moss over roots
                s.put(x, y, dim(*((MOSS, .5) if two < .6 else (BARK, .7))) if one < .5 else dim(*((MOSS, .57) if two < .6 else (BARK, .8))))
                continue
            shore = min([1] + [d for d, on in ((fa, la), (fb, lb), (1-fa, ra), (1-fb, rb)) if on])
            c = mix(SHORE, WATER, min(1, .7 + shore*.5))
            pebble = ((left//2)*7919 + down*104729 + (left//2)*down*31) % 997 / 997
            c = dim(c, .84) if pebble < .035 else (196, 104, 150) if pebble > .992 else c    # a petal drifts
            if ra and fa > .93 or rb and fb > .93:
                c = mix(c, (226, 200, 214), .4)
            s.put(x, y, c)
            for i, sheet in enumerate(glints):
                turn = 2*math.pi*i/GLINTS
                if math.sin(left/5 + down*1.7 + turn) + math.sin(left/9 - down*1.1 - turn) > 1.68:
                    sheet.put(x, y, mix(c, (255, 190, 220) if (left//9 + down//5) % 3 == 0 else (190, 236, 226), .4))
    return s, [g.s for g in glints]
