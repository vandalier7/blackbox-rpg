"""Clest with the weapon she has equipped: a look for each class of weapon.

Her picture in the window (images/clest/stand.png, icons.WINDOW) holds nothing:
no helm, no shield. dressed(name, s) takes that picture, 16x16 and facing
right, and gives a bigger one with the weapon in her hands: SIDE more columns
left and right, TOP more rows above, so that her feet stay on the lowest row
and her middle stays in the middle. How she fights with it is in attacks.py.

To give a new weapon its own look: a line in LOOKS (its shape and its colors).
Without one it looks like all others of its class.

A shape puts pixels in p.back (behind her), p.front and p.over (hands), in her
picture's own coordinates: her feet are on row 15. Nobody here has arms, their
hands float, and they are always to be seen. The rule: a weapon on her right
(where she looks) is behind her, one on her left is in front. (The special
ones in LATER are older and still go FAR away from her, in front.)
"""
import math
from contextlib import contextmanager

import pygame

SIDE, TOP = 16, 12
FAR = 3                                      # how far in front of her the hand floats
INK = (13, 13, 13)
SKIN = (255, 216, 192)                       # (of every hand that floats)
# her picture without the weapon
BARE = {**{(x, y): (0, 0, 0, 0) for x in (13, 14, 15) for y in (12, 13, 14, 15)},
        (10, 11): (200, 208, 216), (12, 11): (136, 91, 73), (12, 12): INK, (10, 13): (80, 24, 32), (11, 13): (136, 91, 73)}
HAND = {(11, 11): (75, 38, 41)}              # and without the hand, which floats
LEFT = {(6, 12): (96, 120, 192), (7, 12): (96, 120, 192), (6, 13): (160, 48, 64), (7, 13): (160, 48, 64)}    # and the other one
THIN = ("s",)                                # no outline: a string

STEEL = {"m": (150, 162, 186), "l": (226, 232, 240), "d": (98, 108, 138), "g": (247, 211, 62), "h": (138, 92, 72), "k": (92, 58, 48), "s": (214, 214, 220), "e": (255, 192, 173),
         # the thin blade of her first picture: 1 its edge, 2 its point, 3 and 4 the hilt
         "1": (140, 140, 173), "2": (200, 208, 216), "3": (173, 82, 8), "4": (247, 211, 62)}


class Pixels:
    def __init__(self):
        self.back, self.front, self.over = {}, {}, {}
        self.far = FAR                       # (a shape can be closer to her)


def line(to, x, y, n, dx, dy, *keys):
    """A stroke n long, a key for every pixel of its thickness. Slanted ones
    get their thickness sideways."""
    side = (1, 0) if dy else (0, 1)
    for i in range(n):
        for j, key in enumerate(keys):
            to[x + i*dx + j*side[0], y + i*dy + j*side[1]] = key


def rows(to, x, y, *art):
    for j, row in enumerate(art):
        for i, key in enumerate(row):
            if key != ".":
                to[x+i, y+j] = key


def grip(p, x, y):
    """Her hand, over what it holds. No arm: it floats."""
    rows(p.over, x, y, "ff", "ff")


# ---------------------------------------------------------------- each at any angle
def turned(to, x, y, deg, paint, reach=30, flip=False):
    """A weapon held at (x, y) that points to deg: 0 is ahead, 90 is up.
    paint(u, v) says the key of a pixel: u is how far from the hand it is, v
    how far beside the middle. flip: its upper side stays up past 90."""
    c, s = math.cos(math.radians(deg)), -math.sin(math.radians(deg))
    for px in range(x-reach, x+reach+1):
        for py in range(y-reach, y+reach+1):
            u, v = (px-x)*c + (py-y)*s, -(px-x)*s + (py-y)*c
            key = paint(u, -v if flip and deg > 90 else v)
            if key:
                to[px, py] = key


def greatblade(to, x, y, deg, long=21):
    def paint(u, v):
        if -4.5 <= u < 1.6 and abs(v) < .75:
            return "g" if u < -3.4 else "h"
        if 1.6 <= u < 3.2 and abs(v) < 3.3:
            return "g"
        if 3.2 <= u <= long and abs(v) < min(2.1, (long-u)*.6 + .3):
            return "l" if v < -.9 else "d" if v > 1.1 else "m"
    turned(to, x, y, deg, paint, flip=True)


def longblade(to, x, y, deg, long=15):
    def paint(u, v):
        if -2.6 <= u < 1.4 and abs(v) < .75:
            return "g" if u < -1.8 else "h"
        if 1.4 <= u < 2.6 and abs(v) < 2.4:
            return "g"
        if 2.6 <= u <= long and abs(v) < min(1.2, (long-u)*.6 + .2):
            return "l" if v < -.35 else "d" if v > .5 else "m"
    turned(to, x, y, deg, paint, flip=True)


def axehead(to, x, y, deg, edge=1, near=5):
    """edge: 1 cuts clockwise, -1 the other way."""
    def paint(u, v):
        v *= edge
        if -2.4 <= v <= -.7 and abs(u-11.5) < 1.6:
            return "d"
        if .7 <= v <= 6.4 and abs(u-11.5) <= (1.6 if v < 2 else 1.4 + (v-1)*.62):
            return "l" if v > 5.4 else "m" if v > 1.6 else "d"
        if -near <= u <= 15.3 and abs(v) < .75:
            return "h" if u < 8.5 or u > 14.6 else "k"
    turned(to, x, y, deg, paint)


def pike(to, x, y, deg, front, back):
    """front, back: how far the shaft goes from the hand."""
    def paint(u, v):
        far = u-front
        if 1 <= far <= 7 and abs(v) < min(1.6, (7.3-far)*.45):
            return "l" if v < -.5 or far > 5.4 else "d" if v > .5 else "m"
        if 0 <= far < 1 and abs(v) < 1.6:
            return "g"
        if -back <= u < front and abs(v) < .6:
            return "h"
    turned(to, x, y, deg, paint, 34)


def warhammer(to, x, y, deg, near=4, long=16):
    def paint(u, v):
        v = abs(v)
        if long-6.2 <= u <= long and v <= 5.2:
            return "d" if v > 4.2 or u < long-5.2 else "g" if v > 3.2 else "l" if u > long-1.2 else "m"
        if -near <= u <= long-6 and v < .7:
            return "h"
    turned(to, x, y, deg, paint)


# The hammer as a solid block, for when it comes down up or down the screen.
def block(to, cx, cy, yaw, long=7, wide=7, high=11):
    """A hammer's head around (cx, cy): its top and the two sides that face us."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ahead, right = (c, -.5*s), (s, .5*c)     # one pixel along u and v on the screen

    def put(u, v, h, key):
        to[round(cx + u*ahead[0] + v*right[0]), round(cy + u*ahead[1] + v*right[1] - .88*h)] = key

    steps = [i/24 for i in range(-12, 13)]
    front, side = (1 if s < 0 else -1)*long/2, (1 if c > 0 else -1)*wide/2
    for i in steps:
        for j in range(4*high+1):
            h = j/4 - high/2
            band = "g" if 1.2 < abs(h) - high/2 + 3.6 < 2.5 else None        # its two rings
            put(front, i*wide, h, band or "d")
            put(i*long, side, h, band or "m")
    for i in steps:
        for k in steps:
            put(i*long, k*wide, high/2, "l")


def crushing(to, x, y, cx, cy, yaw):
    """The hammer from a hand at (x, y) to its head around (cx, cy)."""
    shaft = {}
    long = math.hypot(cx-x, cy-y)
    for i in range(round(4*long)+20):
        q = (i/4 - 4)/long
        px, py = x + (cx-x)*q, y + (cy-y)*q
        shaft[round(px), round(py)] = "h"
        if q > .3:                           # (thicker where it is closer to the head)
            shaft[round(px), round(py)+1] = "h"
    away = math.sin(math.radians(yaw)) > 0   # it goes away from us: the shaft is on our side of the head
    if not away:
        to.update(shaft)
    block(to, cx, cy, yaw)
    if away:
        to.update({spot: key for spot, key in shaft.items() if math.hypot(spot[0]-cx, spot[1]-cy) > 3})


THINBLADE = {"down": (0, 0, ("ff3..", "ff...", ".41..", "...1.", "....2")), "front": (0, -1, ("..3..", "ff...", "ff112", "..4..")),
             "up": (0, -3, ("....2", "...1.", ".31..", "ff...", "ff4..")), "back": (-3, 0, ("...ff", "..3ff", "..14.", ".1...", "2...."))}


def thinblade(to, x, y, way):
    """One of her two blades, with its hand at (x, y)."""
    dx, dy, art = THINBLADE[way]
    rows(to, x+dx, y+dy, *art)


def quiver(p, x, y):
    rows(p.back, x, y, "w.w.", "rwrw", ".kkk", ".kkk", "..kk", "..kk")


# ---------------------------------------------------------------- one for each class
def twins(p):
    p.far = 0
    thinblade(p.back, 14, 10, "down")
    thinblade(p.front, 3, 10, "back")


def sword(p):
    p.far = 0
    longblade(p.back, 15, 11, 45)
    grip(p, 14, 10)


def greatsword(p):
    """Over her shoulder, most of it behind her."""
    p.far = 0
    greatblade(p.back, 15, 11, 158, 25)
    grip(p, 14, 10)


def axe(p):
    p.far = 0
    axehead(p.back, 15, 11, 90)
    grip(p, 14, 10)


def spear(p):
    p.far = 0
    pike(p.back, 15, 11, 90, 12, 4)
    grip(p, 14, 10)


def bow(p):
    """At rest: low and tilted, the string to her side."""
    p.far = 0
    for i in range(8):
        p.back[11+i, 13-i] = "s"
    half = {(21, 5): "h", (22, 6): "h", (22, 7): "h", (22, 8): "h", (22, 9): "h", (21, 10): "h", (21, 11): "g",
            (20, 12): "h", (21, 7): "k", (21, 8): "k", (21, 9): "k", (20, 10): "k", (20, 11): "k"}
    for (x, y), key in half.items():         # (one half of it is the other's mirror picture)
        p.back[x-2, y] = p.back[y+5, x-7] = key
    rows(p.back, 17, 12, "ff", "ff")
    quiver(p, -2, 4)


def hammer(p):
    p.far = 0
    warhammer(p.back, 16, 11, 90)
    grip(p, 15, 10)


def fists(p):
    pass


# ---------------------------------------------------------------- special ones (LATER)
def thorns(p):
    sword(p)
    for spot in ((18, 5), (21, 8), (21, 2), (24, 5)):
        p.back[spot] = "t"


def lily(p):
    line(p.front, 15, 0, 16, 0, 1, "h")
    rows(p.front, 12, -5, "...l...", "l.lcl.l", "clccclc", ".cclcc.", "..cyc..", "...y...")
    rows(p.front, 16, 4, "vv", "v.")
    p.front[14, 7] = "v"
    grip(p, 14, 10)


def maul(p):
    line(p.front, 15, 2, 13, 0, 1, "h")
    rows(p.front, 11, -4, ".lllllll.", "lmmdmmmdc", "lmdmmdmdc", "mmmmdmmdc", "mdmmmmmdc", ".ddddddd.")
    grip(p, 14, 10)


def golem(p):
    line(p.front, 15, 2, 13, 0, 1, "h")
    rows(p.front, 11, -5, ".lllllll.", "lmmmmmmmd", "lmmcccmmd", "mmmcwcmmd", "mmmcccmmd", "mmmmmmmmd", ".ddddddd.")
    grip(p, 14, 10)


# weapon class -> its shape and what is not plain steel about it
LOOKS = {
    "Barehanded": (fists, {}),
    "Sword": (sword, {}),
    "Greatsword": (greatsword, {}),
    "Axe": (axe, {}),
    "Dual Blades": (twins, {}),
    "Spear": (spear, {}),
    "Bow": (bow, {}),
    "Hammer": (hammer, {}),
}
# Drawn, but not used for now: one look for each class is what the owner wants.
# To use one, move its line to LOOKS.
LATER = {
    "Bandit's Knife": (twins, {"g": (120, 44, 48), "l": (206, 200, 190), "m": (140, 132, 128), "h": (70, 40, 40)}),
    "Obsidian Fang": (twins, {"m": (62, 44, 92), "l": (164, 128, 226), "g": (150, 120, 70)}),
    "Bog Iron Sword": (sword, {"m": (92, 112, 100), "l": (158, 182, 156), "g": (140, 96, 58)}),
    "Thornbrand": (thorns, {"m": (128, 146, 122), "g": (74, 126, 62), "t": (126, 186, 84), "h": (72, 92, 52)}),
    "Bog Iron Greatsword": (greatsword, {"m": (92, 112, 100), "l": (158, 182, 156), "d": (62, 78, 72), "g": (140, 96, 58)}),
    "Magma Cleaver": (greatsword, {"m": (204, 74, 32), "l": (255, 200, 84), "d": (74, 40, 44), "g": (110, 60, 58), "h": (70, 44, 46)}),
    "Ember Hatchet": (axe, {"m": (206, 82, 40), "l": (255, 206, 92), "d": (110, 48, 44)}),
    "Dewsilk Twins": (twins, {"m": (120, 196, 206), "l": (224, 250, 250), "g": (226, 232, 244), "h": (160, 170, 206)}),
    "Reed Pike": (spear, {"h": (162, 164, 84), "g": (214, 200, 130), "m": (104, 104, 112), "l": (170, 170, 176), "d": (70, 70, 80)}),
    "Heartwood Longbow": (bow, {"h": (190, 74, 60), "k": (118, 40, 48), "s": (214, 240, 240), "g": (246, 196, 92)}),
    "Sprite-Glass Spear": (spear, {"m": (112, 206, 132), "l": (232, 255, 226), "d": (70, 150, 104), "g": (190, 220, 214)}),
    "Lily Spear": (lily, {"c": (244, 160, 200), "l": (255, 226, 238), "y": (250, 210, 110), "v": (96, 164, 84), "h": (94, 132, 72)}),
    "Ironbark Maul": (maul, {"m": (126, 88, 62), "l": (170, 126, 88), "d": (82, 56, 46), "c": (196, 158, 110)}),
    "Golemfist": (golem, {"m": (120, 118, 124), "l": (168, 168, 172), "d": (78, 76, 86), "c": (84, 190, 220), "w": (226, 250, 255)}),
}
COLORS = {**STEEL, "w": (240, 240, 244), "r": (206, 74, 60), "f": SKIN}
_made = {}
game = None                                  # whose Clest it is (mainhud.setup)


def held():
    """What she has equipped now."""
    try:
        return game.clest.weapon.name
    except AttributeError:                   # (no game yet, or something that only looks like one)
        return "Dual Blades"


def kind(name):
    """The class of a weapon."""
    from items.weapons import weapon_for
    return weapon_for(name).cls


def look(name):
    """The shape and colors of a weapon; an unknown one has those of its class."""
    shape, colors = LOOKS.get(name) or LOOKS.get(kind(name)) or LOOKS["Barehanded"]
    return shape, {**COLORS, **colors}


def layer(spots, colors, side=SIDE, top=TOP, low=0):
    """Pixels with an outline, on a picture that much bigger than hers."""
    s = pygame.Surface((16 + 2*side, 16 + top + low), pygame.SRCALPHA)
    for (x, y), key in spots.items():
        if key not in THIN:
            for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                s.set_at((x+i+side, y+j+top), INK)
    for (x, y), key in spots.items():
        s.set_at((x+side, y+top), colors[key] if isinstance(key, str) else key)
    return s


def layers(name, far=FAR, shape=None, room=(SIDE, TOP, 0)):
    """What is behind her and what is in front.
    far: 0 is close to her, for where there is no room.
    shape: another way to hold it than at rest (moves.py); room: around her
    picture, at the sides, above and below."""
    key = name, far, shape, room
    if key not in _made:
        rest, colors = look(name)
        p = Pixels()
        (shape or rest)(p)
        off = 0 if shape else min(far, p.far)
        front, over = ({(x+off, y): key for (x, y), key in spots.items()} for spots in (p.front, p.over))
        front = layer(front, colors, *room)
        front.blit(layer(over, colors, *room), (0, 0))
        _made[key] = layer(p.back, colors, *room), front
    return _made[key]


def reach_of(name):
    """How many pixels it sticks out in front of her picture."""
    return max(0, *(s.get_bounding_rect().right - SIDE - 16 for s in layers(name)))


def room(_found=[]):
    """How wide and how high a box must be for her with any weapon, in pixels
    of her picture."""
    if not _found:
        boxes = [pygame.Rect(SIDE, TOP, 16, 16).unionall([s.get_bounding_rect() for s in layers(name)
                                                          if s.get_bounding_rect()]) for name in LOOKS]
        _found += max(b.w for b in boxes), max(b.h for b in boxes)
    return tuple(_found)


def body(name, s):
    """Her 16x16 picture without the hands that float now, and (in the
    picture for the terminal) without the weapon."""
    s = s.copy()
    shape = look(name)[0]
    for spot, color in {**BARE, **({} if shape is fists else HAND), **(LEFT if shape is twins else {})}.items():
        s.set_at(spot, color)
    return s


def dressed(name, s, far=FAR, shape=None):
    """All of it in one picture: SIDE wider on both sides, TOP higher.
    shape: one that leaves her own hands free (moves.rest)."""
    back, front = layers(name, far, shape)
    out = pygame.Surface((s.get_width() + 2*SIDE, s.get_height() + TOP), pygame.SRCALPHA)
    for one, at in ((back, (0, 0)), (body("Barehanded" if shape else name, s), (SIDE, TOP)), (front, (0, 0))):
        out.blit(one, at)
    return out


def part(name, which, px, left, light, thin, shape=None, room=(SIDE, TOP, 0), _big={}):
    key = name, which, px, left, light, thin, shape, room
    if key not in _big:
        s = layers(name, FAR, shape, room)[which]
        if s:
            s = pygame.transform.flip(s, left, False)
            if light:
                s.fill([round(255*min(1, v)) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
            s = pygame.transform.scale(s, (s.get_width()*px*thin//4, s.get_height()*px))
        if len(_big) > 200:
            _big.clear()
        _big[key] = s
    return _big[key]


@contextmanager
def around(target, name, x, y, px=1, left=False, light=None, thin=4, seen=1., shape=None, room=(SIDE, TOP, 0)):
    """Whatever is drawn inside of it gets the weapon behind and before it:
    with around(...): draw her. (x, y) is where the corner of her own 16x16
    picture goes, px how big a pixel is. name None: no weapon. shape, room: see
    layers()."""
    light = light and tuple(round(v, 2) for v in light)
    for which in (0, 1):
        if which:
            yield
        s = name and part(name, which, px, bool(left), light, thin, shape, room)
        if s:
            s.set_alpha(round(255*seen))
            target.blit(s, (x + 8*px - s.get_width()//2, y - room[1]*px))
