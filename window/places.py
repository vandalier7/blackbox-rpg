"""The look of every kind of patch beyond the first area's five.

A Place is drawn once and used three times: as a block of the tilted land
(land.py), as the scenery behind that land, on the main screen and in the Info
panel (land.py, scenery), and as a battlefield (arena.py).

  ground  the color of the block and of the ground
  rise    how much higher or lower the block lies than flat land
  props   what stands on the block: ((draw, how many), ...)
  far     fn(p, rng, y): what is far away, down to row y
  near    fn(p, rng, y, k): what lies on the ground from row y down; k: how
          big things are. Fighters stand in the middle, so big things keep to
          the sides, and no water or lava lies under them.
  air     (style, color) of what moves, see moving()
  rough   how patchy the ground is

To add a kind of patch, add a Place to PLACES.
"""
import math
from collections import namedtuple

import pygame

Place = namedtuple("Place", "ground rise props far near air rough", defaults=(.07,))


def dim(color, k):
    return tuple(min(255, max(0, round(v*k))) for v in color)


def mix(a, b, k):
    return tuple(round(x + (y-x)*k) for x, y in zip(a, b))


def hot(p, x, y, color):
    """A pixel with its own light: the hour doesn't darken it."""
    p.put(x, y, color)
    p.lit[int(x), int(y)] = color


# ---------------------------------------------------------------- small things on a block
def small(rows, colors):
    """A thing from a little drawing; its bottom middle stands on the spot."""
    def draw(put, x, y, rng):
        left = len(rows[0]) // 2
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    put(x-left+i, y-len(rows)+1+j, colors[c])
    return draw


def flecks(*colors):
    def draw(put, x, y, rng):
        put(x, y, rng.choice(colors))
        put(x+1, y, dim(rng.choice(colors), .8))
    return draw


def pool(color, shine, wide=4):
    def draw(put, x, y, rng):
        for dy, w in ((-1, wide-2), (0, wide), (1, wide-2)):
            for dx in range(-w, w+1):
                put(x+dx, y+dy, dim(color, .8) if dy < 0 else color)
        put(x-1, y, shine)
        put(x, y, shine)
    return draw


def tufted(*colors):
    def draw(put, x, y, rng):
        color = rng.choice(colors)
        for dx, dy in ((0, 0), (-1, -1), (1, -1), (0, -1)):
            put(x+dx, y+dy, dim(color, .8 if dy == 0 else 1))
    return draw


def reed(put, x, y, rng):
    n = rng.randint(4, 7)
    for i in range(n):
        put(x, y-i, (132, 140, 66) if i else (92, 98, 48))
    put(x, y-n, (122, 84, 52))
    put(x, y-n-1, (122, 84, 52))


def bump(put, x, y, rng):
    """A dune's crest: light side, dark side."""
    for i in range(-5, 6):
        h = round(2.4*(1 - (i/5)**2))
        put(x+i, y-h, (240, 218, 154))
        for j in range(h):
            put(x+i, y-j, (214, 184, 116) if i < 1 else (172, 140, 84))


def bush(put, x, y, rng):
    leaf = mix((66, 98, 40), (86, 116, 52), rng.random())
    for dy, w in ((0, 3), (-1, 4), (-2, 3), (-3, 2)):
        for dx in range(-w, w+1):
            put(x+dx, y+dy, dim(leaf, 1.15 if dx < 0 and dy < -1 else .6 if dx > 1 or dy == 0 else .88))


def boulder(put, x, y, rng):
    n = rng.randint(5, 8)
    lean = rng.choice((-1, 1))
    for j in range(n):
        w = max(0, round((n-j)*.52))
        for i in range(-w, w+1):
            put(x+i+lean*(j//4), y-j, dim((132, 128, 122), 1.15 if i < 0 else .66))


def shard(put, x, y, rng):
    n = rng.randint(4, 8)
    for j in range(n):
        w = 1 if j < n*.6 else 0
        for i in range(-w, w+1):
            put(x+i, y-j, (118, 98, 156) if i < 0 or w == 0 else (52, 42, 70))


HOUSE = small(("...r...", "..rrr..", ".rrrrr.", "rrrrrrr", ".wwwww.", ".wlwdw.", ".wwwdw."),
              {"r": (164, 78, 56), "w": (190, 158, 118), "l": (246, 206, 110), "d": (84, 58, 44)})
STUMP = small((".k.", ".k.", "kkk"), {"k": (30, 26, 26)})
SNAG = small(("k..k", ".k.k", ".kk.", ".k..", ".k.."), {"k": (34, 30, 28)})
SHELL = small((".w", "wp"), {"w": (240, 226, 204), "p": (222, 160, 150)})
SHROOM = small((".pppp.", "ppwppp", "pppppp", "..ss..", "..ss.."),
               {"p": (170, 92, 178), "w": (236, 206, 238), "s": (214, 198, 190)})
CAP = small((".r.", "rrr", ".s."), {"r": (214, 110, 120), "s": (220, 206, 196)})
BLOOM = small((".w.", "wyw", ".w.", ".g."), {"w": (244, 240, 226), "y": (240, 204, 92), "g": (104, 158, 74)})
STONE = small((".aa", "aab", "aab", "aab", "aab", "abb"), {"a": (196, 192, 210), "b": (124, 118, 142)})
CRATER = small((".yyyy.", "yddddy", "yyyyyy"), {"y": (226, 206, 98), "d": (74, 62, 30)})


def crack(put, x, y, rng):
    """Lava between the stones."""
    for _ in range(rng.randint(5, 8)):
        put(x, y, (255, 206, 96))
        put(x, y+1, (240, 112, 40))
        x += 1
        y += rng.choice((-1, 0, 0, 1))


# ---------------------------------------------------------------- far away
def line(p, rng, y, tall, color, waves=(8, 21), edge=1.16):
    """Hills that end at row y."""
    a, b = rng.random()*6, rng.random()*6
    for x in range(p.w):
        k = .5 + .32*math.sin(x/p.w*waves[0] + a) + .18*math.sin(x/p.w*waves[1] + b)
        top = round(y - tall*k)
        pygame.draw.line(p.s, color, (x, top), (x, y))
        p.put(x, top, dim(color, edge))


def peaks(p, rng, y, tall, color, wide, sharp=.75):
    """Jagged rock: every peak has a light and a dark side."""
    x = -rng.randrange(max(1, int(wide)))
    while x < p.w + wide:
        h, w = tall*rng.uniform(.45, 1), wide*rng.uniform(.6, 1.15)
        for i in range(int(-w), int(w) + 1):
            top = round(y - h*(1 - abs(i)/w)**sharp - rng.random()*.8)
            pygame.draw.line(p.s, dim(color, 1.12 if i < w*.1 else .74), (x+i, top), (x+i, y))
        x += max(2, w*rng.uniform(.7, 1.2))


def sea(p, rng, top, y, far, near):
    for row in range(int(top), int(y) + 1):
        pygame.draw.line(p.s, mix(far, near, (row-top)/max(1, y-top)), (0, row), (p.w, row))
    for _ in range(int(p.w*(y-top)/14)):
        x, row, n = rng.randrange(p.w), rng.randint(int(top)+1, max(int(top)+1, int(y))), rng.randint(1, 5)
        pygame.draw.line(p.s, mix(far, (236, 244, 244), .4), (x, row), (x+n, row))


def wood(p, rng, y, colors, back, leaves=True):
    """Trunks behind trunks, darker the nearer they are."""
    pygame.draw.rect(p.s, back, (0, 0, p.w, y+1))
    for n, color in enumerate(colors):
        wide = max(1, round((n+1) * max(1, y/22)))
        for i in range(round(p.w / (wide*4 + 4))):
            x = int((i + rng.uniform(.1, .9)) * (wide*4 + 4))
            pygame.draw.rect(p.s, color, (x, 0, wide, y+1))
            p.put(x-1, y, color)
            p.put(x+wide, y, color)
        if leaves:
            for x in range(p.w):
                n_ = (len(colors)-n)*y*.09 + y*.05*math.sin(x*.3 + n) + rng.random()*y*.09
                pygame.draw.line(p.s, color, (x, 0), (x, n_))


def dead_tree(p, rng, x, foot, tall, color):
    """A bare tree."""
    w = max(1, round(tall*.09))
    for j in range(int(tall)):
        n = max(1, round(w*(1 - j/tall*.7)))
        bend = round(math.sin(j/max(1, tall)*2.4 + x)*tall*.06)
        for i in range(n):
            p.put(x+bend+i, foot-j, color)
        if j > tall*.38 and rng.random() < .24:
            way, up = rng.choice((-1, 1)), rng.uniform(.4, 1.1)
            for i in range(int(tall*rng.uniform(.12, .3))):
                p.put(x+bend+way*(i+1), foot-j-i*up, color)


def ash_far(p, rng, y):
    line(p, rng, y, y*.6, (86, 74, 74))
    line(p, rng, y, y*.34, (62, 54, 54))
    for i in range(max(4, p.w//22)):
        dead_tree(p, rng, rng.randrange(p.w), y, y*rng.uniform(.35, .75), (34, 30, 32))


def village_far(p, rng, y):
    line(p, rng, y, y*.6, (84, 112, 88))
    line(p, rng, y, y*.3, (76, 110, 66))
    n = max(5, round(y*.3))                  # cottages, their windows lit
    for i in range(max(3, p.w // (n*3))):
        x, tone = int((i + rng.uniform(.15, .6)) * n*3), rng.uniform(.85, 1.1)
        wide, high = round(n*rng.uniform(1.1, 1.5)), round(n*.7)
        pygame.draw.rect(p.s, dim((178, 148, 112), tone), (x, y-high, wide, high+1))
        for j in range(high):
            pygame.draw.line(p.s, dim((150, 74, 54), tone*(1.1 - j/high*.3)), (x-1+j, y-high-j), (x+wide-j, y-high-j))
        for at in (.22, .66):
            hot(p, x+wide*at, y-high*.55, (240, 200, 104))
            hot(p, x+wide*at+1, y-high*.55, (240, 200, 104))
        pygame.draw.line(p.s, (96, 70, 54), (x+wide*.45, y-high*.45), (x+wide*.45, y))


def sand_far(p, rng, y):
    sea(p, rng, y*.62, y, (92, 152, 172), (120, 188, 190))
    line(p, rng, round(y*.62), y*.12, (92, 116, 122))
    for x in range(p.w):
        p.put(x, y - (math.sin(x*.15) > .2), (232, 240, 236))


def dunes_far(p, rng, y):
    line(p, rng, y, y*.66, (190, 158, 112), (7, 13))
    line(p, rng, y, y*.44, (208, 174, 116), (5, 11))
    line(p, rng, y, y*.22, (222, 190, 128), (6, 9))


def tidepool_far(p, rng, y):
    sea(p, rng, y*.5, y, (78, 140, 162), (86, 172, 170))
    for i in range(4):                       # rocks out in the water
        peaks_at(p, rng, int(p.w*(.1 + .26*i + rng.uniform(0, .1))), round(y*rng.uniform(.7, .95)), y*.22, (84, 92, 96))


def peaks_at(p, rng, x, foot, r, color):
    for i in range(int(-r), int(r) + 1):
        h = r*.8*(1 - (i/max(1, r))**2)**.5
        pygame.draw.line(p.s, dim(color, 1.15 if i < 0 else .74), (x+i, foot-h), (x+i, foot))


def shroom(p, x, foot, tall, cap, glow=True):
    """A mushroom as big as a tree."""
    w = max(1, round(tall*.12))
    pygame.draw.rect(p.s, (176, 158, 170), (x-w//2, foot-tall, w, tall+1))
    pygame.draw.line(p.s, (124, 106, 126), (x-w//2+w-1, foot-tall), (x-w//2+w-1, foot))
    r = tall*.48
    for j in range(max(2, round(tall*.36))):
        n = round(r*(1 - (j/(tall*.38))**2)**.5)
        pygame.draw.line(p.s, dim(cap, .78 + .4*j/(tall*.38)), (x-n, foot-tall-j+1), (x+n, foot-tall-j+1))
    if glow:
        for a, b in ((-.5, .1), (.2, .2), (.55, .06), (-.1, .08)):
            hot(p, x+r*a, foot-tall-tall*b, mix(cap, (255, 230, 255), .55))


def mushroom_far(p, rng, y):
    wood(p, rng, y, ((66, 52, 88), (46, 36, 66)), (82, 66, 104))
    for i in range(max(4, p.w//20)):
        shroom(p, rng.randrange(p.w), y, round(y*rng.uniform(.22, .6)), rng.choice([(158, 84, 166), (186, 96, 130), (112, 92, 176)]))


def glade_far(p, rng, y):
    wood(p, rng, y, ((104, 146, 88), (72, 116, 70)), (150, 186, 118))
    for x in range(p.w):
        n = y*(.12 + .1*abs(math.sin(x*.21)))
        pygame.draw.line(p.s, (96, 146, 74), (x, y-n), (x, y))
    shafts = pygame.Surface((p.w, y+1), pygame.SRCALPHA)       # sunlight between the trees
    for i in range(4):
        x, w = p.w*(.1 + .25*i), p.w*.06
        pygame.draw.polygon(shafts, (255, 244, 190, 46), ((x, 0), (x+w, 0), (x+w-y*.5, y), (x-w*.6-y*.5, y)))
    p.s.blit(shafts, (0, 0))


def thicket_far(p, rng, y):
    pygame.draw.rect(p.s, (78, 102, 66), (0, 0, p.w, y+1))
    for n, color in enumerate(((62, 86, 50), (48, 70, 38), (36, 54, 30))):
        base = y*(.3 + .24*n)
        for x in range(p.w):
            h = base - y*.12*abs(math.sin(x*(.16-.03*n) + n*2)) - rng.random()*y*.05
            pygame.draw.line(p.s, color, (x, h), (x, y))
            p.put(x, h, dim(color, 1.25))
        for _ in range(p.w//6):
            p.put(rng.randrange(p.w), base + rng.random()*(y-base), dim(color, 1.4))
    for i in range(3):                       # vines hang in arches
        x, w = p.w*(i/3 + rng.uniform(0, .1)), p.w*.3
        for j in range(int(w)):
            k = j/w
            row = y*(.1 + 1.2*k*(1-k))
            p.put(x+j, row, (34, 44, 26))
            if j % 4 == 0:
                p.put(x+j, row-1, (118, 138, 74))


def bog_far(p, rng, y):
    line(p, rng, y, y*.44, (90, 98, 80))
    line(p, rng, y, y*.22, (68, 74, 54))
    for i in range(max(3, p.w//26)):
        dead_tree(p, rng, rng.randrange(p.w), y, y*rng.uniform(.4, .85), (44, 42, 34))


def reeds_far(p, rng, y):
    sea(p, rng, y*.62, y, (128, 152, 138), (92, 118, 110))
    line(p, rng, round(y*.62), y*.16, (104, 118, 84))
    for x in range(p.w):
        if rng.random() < .72:
            n = y*rng.uniform(.16, .46)
            color = rng.choice([(150, 154, 78), (128, 134, 64), (108, 116, 58)])
            pygame.draw.line(p.s, color, (x, y-n), (x, y))
            if rng.random() < .3:
                pygame.draw.line(p.s, (122, 86, 56), (x, y-n-2), (x, y-n))


def heath_far(p, rng, y):
    line(p, rng, y, y*.62, (122, 104, 134))
    line(p, rng, y, y*.42, (136, 100, 128))
    line(p, rng, y, y*.22, (150, 104, 130))


def crag_far(p, rng, y):
    peaks(p, rng, y, y*.95, (124, 124, 134), p.w*.13)
    peaks(p, rng, y, y*.5, (100, 98, 100), p.w*.07)


def stones_far(p, rng, y):
    line(p, rng, y, y*.5, (112, 108, 136))
    line(p, rng, y, y*.24, (108, 112, 104))
    for i in range(7):                       # the old circle
        x, tall = int(p.w*(.08 + .14*i)), round(y*(.34 + .14*math.sin((i//2)*1.9)))
        w = max(2, round(tall*.4))
        for j in range(tall):
            pygame.draw.line(p.s, (182, 178, 198), (x + (j > tall*.8), y-j), (x+w*.6, y-j))
            pygame.draw.line(p.s, (122, 116, 142), (x+w*.6, y-j), (x+w - (j > tall*.7), y-j))
        if i in (2, 4):
            pygame.draw.rect(p.s, (164, 160, 182), (x-1, y-tall-w//2 + 1, int(p.w*.14)+w+1, max(1, w//2)))


def obsidian_far(p, rng, y):
    peaks(p, rng, y, y*.8, (74, 62, 98), p.w*.06, 1.1)
    peaks(p, rng, y, y*.44, (50, 42, 70), p.w*.035, 1.1)


def vent_far(p, rng, y):
    line(p, rng, y, y*.5, (134, 116, 84))
    line(p, rng, y, y*.26, (158, 138, 74))
    for i in range(5):                       # cones that breathe steam
        x, r = int(p.w*(.1 + .2*i + rng.uniform(-.05, .05))), y*rng.uniform(.16, .3)
        for j in range(int(r)):
            n = r*(1.1 - j/r*.75)
            pygame.draw.line(p.s, dim((186, 164, 84), 1.1), (x-n, y-j), (x, y-j))
            pygame.draw.line(p.s, (128, 108, 58), (x, y-j), (x+n, y-j))


def magma_far(p, rng, y):
    peaks(p, rng, y, y*.5, (76, 52, 54), p.w*.09)
    x, tall = int(p.w*.62), y*.86            # the mountain, and its fire
    for j in range(int(tall)):
        n = y*1.1*(1 - j/tall)**1.25 + y*.12
        pygame.draw.line(p.s, (72, 48, 50), (x-n, y-j), (x+n*.1, y-j))
        pygame.draw.line(p.s, (50, 34, 40), (x+n*.1, y-j), (x+n, y-j))
    for i in range(int(-y*.1), int(y*.1) + 1):
        hot(p, x+i, y-tall+1, (255, 190, 86))
    for way in (-1, 1):
        a = x + way
        for j in range(int(tall*.9)):
            hot(p, a, y-tall+1+j, (248, 126, 46))
            a += way*(rng.random() < .55)


# ---------------------------------------------------------------- on the ground
def spread(p, rng, y, count, sides=False):
    """Places on the ground, back to front: [(x, row, depth 0..1)]. sides:
    only left and right of the middle, and along the front."""
    out = []
    for _ in range(int(count)*(6 if sides else 1)):
        k = rng.random() ** .8
        x, row = rng.randrange(p.w), int(y + 1 + k*(p.h-y-2))
        if not sides or not .08 < x/p.w < .92 or k > .9:
            out.append((x, row, k))
        if len(out) >= count:
            break
    return sorted(out, key=lambda spot: spot[1])


def dots(p, rng, y, count, colors):
    for x, row, k in spread(p, rng, y, count):
        color = rng.choice(colors)
        p.put(x, row, color)
        if k > .55:
            p.put(x+1, row, dim(color, .8))


def tufts(p, rng, y, count, colors, size, sides=False):
    for x, row, k in spread(p, rng, y, count, sides):
        color, n = rng.choice(colors), max(1, round((1 + 2*k)*size))
        for i in range(-n, n+1):
            p.put(x+i, row+1, dim(color, .5))
        for i in range(-n, n+1, 2 if n > 1 else 1):
            for j in range(n + 1 - abs(i)//2):
                p.put(x+i, row-j, dim(color, .78 + .14*j))


def puddle(p, x, row, r, color, shine, lit=False):
    """Flat on the ground, with a dark rim."""
    r = max(2, r)
    for j in range(int(-r*.3), int(r*.3) + 1):
        n = r*(1 - (j/(r*.3+.4))**2)**.5
        for i in range(int(-n), int(n) + 1):
            edge = abs(i) >= int(n) or j == int(-r*.3)
            (hot if lit and not edge else lambda q, *a: q.put(*a))(p, x+i, row+j, dim(color, .55) if edge else color)
    for i in range(int(r*.5)):
        (hot if lit else lambda q, *a: q.put(*a))(p, x-r*.4+i, row, shine)


def rocks(p, rng, y, k, color, big=5):
    """Boulders at both sides, small ones behind."""
    for at, deep, r in ((.02, .3, big), (.97, .2, big*.8), (.99, .66, big*1.2), (.3, .04, big*.35),
                        (.7, .03, big*.4), (.05, .92, big)):
        x, foot, r = int(p.w*at), int(y + (p.h-y)*deep), max(1, round(r*k))
        for j in range(r):
            w = r + 1 - j*j//max(1, r)
            for i in range(-w, w+1):
                p.put(x+i, foot-j, dim(color, 1.2 if i < 0 and j >= r-1 else 1 if i < w*.3 else .7))
        for i in range(-r-1, r+3):
            p.put(x+i, foot+1, dim(color, .34))


def edges(p, y):
    """Where something big may stand: [(x, foot, size)] left and right."""
    h = p.h - y
    return [(int(p.w*a), int(y + h*b), c) for a, b, c in
            ((.03, .34, 1), (.95, .26, .85), (.985, .7, 1.15), (.1, .1, .6), (.86, .08, .55))]


def town_far(p, rng, y):
    """Roofs behind roofs, some windows lit."""
    line(p, rng, y, y*.7, (92, 104, 122))
    for n, (tone, size) in enumerate(((.62, .52), (.82, .38), (1, .27))):
        wide = max(6, round(y*(.3 + .05*n)))
        x = -rng.randrange(wide)
        while x < p.w:
            w, top = round(wide*rng.uniform(.7, 1.2)), round(y*(1 - size*rng.uniform(.8, 1.25)))
            wall = dim(rng.choice([(172, 146, 116), (150, 136, 124), (184, 158, 122)]), tone)
            pygame.draw.rect(p.s, wall, (x, top, w, y-top+1))
            for j in range(w//2 + 1):
                pygame.draw.line(p.s, dim((156, 78, 58), tone*(1.12 - j/w*.5)), (x-1+j, top-j), (x+w-j, top-j))
            for row in range(top+2, y-1, 4):
                for col in range(x+2, x+w-1, 4):
                    if rng.random() < .3:
                        hot(p, col, row, dim((242, 202, 108), .5 + .5*tone))
                    else:
                        p.put(col, row, dim(wall, .6))
            x += w + rng.randint(0, 2)


def paved(p, rng, y, k):
    """Cobbles, wider toward the front."""
    row, n = y + 1, 0
    while row < p.h:
        d = (row-y) / max(1, p.h-y)
        wide = max(3, round((3 + 7*d)*max(.7, k)))
        for x in range(-(n % 2)*wide//2, p.w, wide):
            p.put(x, row, (84, 82, 84))
            pygame.draw.line(p.s, (96, 94, 95), (x, row + max(1, wide//3)), (x+wide, row + max(1, wide//3)))
        row, n = row + max(2, wide//3 + 1), n + 1


def planks(p, rng, y, k):
    """Boards laid side by side."""
    row, n = y + 1, 0
    while row < p.h:
        d = (row-y) / max(1, p.h-y)
        pygame.draw.line(p.s, (84, 62, 42), (0, row), (p.w, row))
        for x in range(rng.randrange(20), p.w, 26):
            p.put(x, row+1, (74, 54, 38))
        row, n = row + 2 + round(4*d*k), n + 1


def ash_near(p, rng, y, k):
    dots(p, rng, y, p.w*.9, [(112, 104, 102), (52, 46, 46), (136, 128, 124)])
    for x, row, _ in spread(p, rng, y, p.w*.1):
        hot(p, x, row, (232, 120, 52))
    for x, foot, size in edges(p, y)[:3]:
        dead_tree(p, rng, x, foot, (p.h-y)*.8*size, (30, 26, 28))


def village_near(p, rng, y, k):
    dots(p, rng, y, p.w*.5, [(206, 176, 128), (142, 112, 78)])
    tufts(p, rng, y, p.w*.12, [(110, 142, 72), (92, 126, 62)], k)
    tufts(p, rng, y, p.w*.12, [(104, 138, 68)], k*1.2, True)
    n = max(3, round(6*k))                   # a fence at each side
    for left, right in ((0, .14), (.88, 1)):
        foot = int(y + (p.h-y)*.14)
        for x in range(int(p.w*left), int(p.w*right)):
            for j in range(n):
                if x % 5 == 0 or j in (n//3, n - 2):
                    p.put(x, foot-j, (136, 104, 72) if x % 5 else (164, 128, 90))


def sand_near(p, rng, y, k):
    for x in range(p.w):                     # wet where the waves end
        for row in range(y, y + 1 + round(1.5*k + math.sin(x*.12))):
            p.put(x, row, (176, 156, 116))
    dots(p, rng, y+2, p.w*.6, [(246, 230, 186), (196, 172, 118)])
    for x, row, d in spread(p, rng, y+3, p.w*.07):
        p.put(x, row, (240, 210, 196))
        p.put(x+1, row, (216, 150, 140))
    rocks(p, rng, y, k*.7, (142, 132, 118), 4)


def dunes_near(p, rng, y, k):
    h = p.h - y
    for i in range(7):                       # ripples of the wind
        at, a = y + h*(.1 + .13*i), rng.random()*6
        for x in range(p.w):
            if math.sin(x*.07 + a*3) > -.5:
                row = at + (1 + i*.3)*math.sin(x*.06 + a)
                p.put(x, row, (236, 208, 144))
                p.put(x, row+1, (170, 138, 84))
    tufts(p, rng, y, p.w*.1, [(156, 152, 84), (138, 138, 74)], k*1.3, True)


def tidepool_near(p, rng, y, k):
    dots(p, rng, y, p.w*.6, [(226, 206, 160), (132, 126, 112), (170, 158, 128)])
    for at, deep, r in ((0, .3, 8), (1, .28, 8), (1, .96, 10), (0, .9, 9), (.42, .05, 5), (.66, .06, 6)):
        puddle(p, int(p.w*at), int(y + (p.h-y)*deep), r*k*1.2, (62, 160, 156), (168, 226, 218))
    rocks(p, rng, y, k*.7, (100, 104, 104), 4)
    for x, row, d in spread(p, rng, y+3, p.w*.05):         # starfish
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, -1)):
            p.put(x+dx, row+dy, (226, 128, 92))


def mushroom_near(p, rng, y, k):
    dots(p, rng, y, p.w*.7, [(110, 84, 124), (62, 46, 74), (92, 112, 82)])
    for x, row, d in spread(p, rng, y, p.w*.12):
        cap = rng.choice([(206, 116, 200), (222, 124, 150), (150, 130, 220)])
        n = 1 + (d > .5)
        for i in range(-n, n+1):
            hot(p, x+i, row-2, cap)
        p.put(x, row-1, (212, 196, 200))
        p.put(x, row, (160, 144, 156))
    for i, (x, foot, size) in enumerate(edges(p, y)[:3]):
        shroom(p, x, foot, round((p.h-y)*.6*size), ((158, 84, 166), (186, 96, 130), (112, 92, 176))[i])


def glade_near(p, rng, y, k):
    tufts(p, rng, y, p.w*.3, [(170, 210, 108), (146, 192, 92)], k*.8)
    for x, row, d in spread(p, rng, y, p.w*.4):
        p.put(x, row-1, rng.choice([(246, 242, 228), (246, 214, 110), (190, 170, 232)]))
        p.put(x, row, (112, 160, 76))
    tufts(p, rng, y, p.w*.14, [(134, 180, 84)], k*1.4, True)


def thicket_near(p, rng, y, k):
    dots(p, rng, y, p.w*.6, [(90, 82, 48), (104, 126, 62), (52, 48, 32)])
    tufts(p, rng, y, p.w*.2, [(84, 112, 50), (102, 126, 58)], k)
    for x, foot, size in edges(p, y):        # brambles
        r = max(3, round((p.h-y)*.26*size))
        for j in range(r):
            n = r*(1.1 - (j/r)**2*.8)
            for i in range(int(-n), int(n) + 1):
                tone = 1.25 if j > r*.7 else .62 if i > n*.4 else .9
                p.put(x+i, foot-j, dim((62, 90, 42), tone*rng.uniform(.88, 1.1)))
        for _ in range(r):
            p.put(x + rng.randint(-r, r)*.8, foot - rng.random()*r*.8, (170, 60, 84))


def bog_near(p, rng, y, k):
    dots(p, rng, y, p.w*.7, [(116, 116, 66), (66, 62, 38), (92, 104, 56)])
    for at, deep, r in ((0, .24, 8), (1, .2, 8), (1, .96, 11), (0, .9, 9), (.4, .05, 6), (.68, .07, 7)):
        puddle(p, int(p.w*at), int(y + (p.h-y)*deep), r*k*1.3, (56, 66, 50), (124, 138, 100))
    tufts(p, rng, y, p.w*.16, [(128, 132, 70), (106, 116, 58)], k*1.2)


def reeds_near(p, rng, y, k):
    dots(p, rng, y, p.w*.6, [(172, 168, 98), (118, 112, 60)])
    tufts(p, rng, y, p.w*.2, [(162, 166, 82), (138, 146, 70)], k)
    h = p.h - y
    for side in (0, 1):                      # tall ones frame the place
        for _ in range(16):
            x = round(rng.random()**1.4 * p.w*.11)
            x, foot = (p.w-1-x if side else x), int(y + h*rng.uniform(.1, 1))
            n = round(h*rng.uniform(.4, .75))
            color = rng.choice([(150, 154, 78), (124, 130, 62), (170, 170, 92)])
            for i in range(n):
                p.put(x + (i > n*.7), foot-i, dim(color, .7 + .4*i/n))
            for i in range(max(2, round(3*k))):
                p.put(x+1, foot-n-i, (124, 86, 54))


def heath_near(p, rng, y, k):
    tufts(p, rng, y, p.w*.45, [(176, 116, 156), (152, 98, 138), (120, 126, 78)], k*.8)
    dots(p, rng, y, p.w*.4, [(202, 146, 184), (110, 112, 72)])
    rocks(p, rng, y, k*.8, (136, 130, 134), 4)


def crag_near(p, rng, y, k):
    dots(p, rng, y, p.w*.7, [(156, 150, 142), (82, 78, 74)])
    tufts(p, rng, y, p.w*.06, [(116, 124, 82)], k)
    rocks(p, rng, y, k*1.3, (134, 130, 126), 6)


def stones_near(p, rng, y, k):
    tufts(p, rng, y, p.w*.2, [(130, 138, 112), (112, 122, 98)], k*.8)
    dots(p, rng, y, p.w*.4, [(178, 172, 192), (106, 108, 98)])
    for x, foot, size in edges(p, y)[:3]:
        tall = round((p.h-y)*.62*size)
        w = max(3, round(tall*.36))
        for j in range(tall):
            for i in range(w - (j > tall*.8)):
                p.put(x-w//2+i, foot-j, dim((184, 180, 202), 1.08 if i == 0 else .95 if i < w*.55 else .64))
        for i in range(-w//2-1, w):
            p.put(x+i, foot+1, (60, 58, 70))
        for j in (.35, .5, .65):             # carved signs, still awake
            hot(p, x-w//2+w*.35, foot-tall*j, (150, 140, 232))


def spikes(p, rng, x, foot, tall):
    """Black glass, light on one edge."""
    for a, size in ((-.3, .6), (.32, .72), (0, 1)):
        h = tall*size
        for j in range(int(h)):
            n = max(0, h*.17*(1 - j/h))
            for i in range(int(-n), int(n) + 1):
                p.put(x+a*tall*.6+i+a*j*.3, foot-j, (150, 126, 196) if i == int(-n) else (72, 58, 98) if i < n*.3 else (40, 32, 56))


def obsidian_near(p, rng, y, k):
    dots(p, rng, y, p.w*.6, [(108, 92, 142), (42, 34, 56), (84, 70, 112)])
    for x, row, d in spread(p, rng, y, p.w*.08):
        p.put(x, row, (176, 156, 220))
        p.put(x+1, row-1, (134, 112, 180))
    for x, foot, size in edges(p, y):
        spikes(p, rng, x, foot, (p.h-y)*.56*size)


def vent_near(p, rng, y, k):
    dots(p, rng, y, p.w*.8, [(222, 202, 104), (140, 120, 58), (240, 226, 150)])
    for at, deep, r in ((.02, .3, 4), (.98, .24, 4), (.96, .97, 6), (.36, .05, 3), (.7, .05, 4)):
        x, foot, r = int(p.w*at), int(y + (p.h-y)*deep), r*k*1.2
        puddle(p, x, foot, r*1.5, (214, 190, 92), (244, 230, 150))
        puddle(p, x, foot, r*.8, (70, 56, 34), (98, 80, 44))


def lava(p, rng, y, x, row, n, thick):
    for _ in range(int(n)):
        for j in range(thick + 1):
            hot(p, x, row+j, (255, 204, 96) if j == thick//2 else (238, 104, 38))
        p.put(x, row-1, (52, 30, 32))
        x += 1
        if rng.random() < .34:
            row = max(y+1, row + rng.choice((-1, 1)))


def magma_near(p, rng, y, k):
    dots(p, rng, y, p.w*.6, [(108, 76, 72), (48, 34, 38)])
    h = p.h - y
    for at, deep, wide, thick in ((0, .3, .07, 2), (.93, .24, .07, 2), (.8, .95, .2, 2), (0, .93, .16, 2),
                                  (.2, .05, .22, 1), (.56, .06, .2, 1)):
        lava(p, rng, y, int(p.w*at), int(y + h*deep), p.w*wide, max(1, round(thick*k)))
    for x, row, d in spread(p, rng, y, p.w*.08):
        hot(p, x, row, (214, 92, 40))
    rocks(p, rng, y, k*.8, (88, 64, 64), 4)


# ---------------------------------------------------------------- all of them
PLACES = {
    "ash": Place((88, 80, 78), 1, ((flecks((126, 118, 114), (54, 48, 48)), 8), (STUMP, 2), (SNAG, 1)),
                 ash_far, ash_near, ("ash", (164, 156, 152))),
    "village": Place((158, 132, 88), 1, ((HOUSE, 2), (tufted((112, 142, 74)), 3)),
                     village_far, village_near, ("leaves", (156, 160, 88))),
    "sand": Place((216, 196, 136), 0, ((flecks((240, 226, 180), (188, 166, 112)), 7), (SHELL, 2)),
                  sand_far, sand_near, ("wind", (236, 226, 196))),
    "dunes": Place((196, 164, 100), 2, ((bump, 3),), dunes_far, dunes_near, ("wind", (232, 208, 152)), .05),
    "tidepool": Place((160, 148, 116), -2, ((pool((62, 160, 156), (170, 228, 220)), 3), (flecks((104, 104, 100), (128, 124, 116)), 3)),
                      tidepool_far, tidepool_near, ("wind", (206, 224, 220))),
    "mushroom": Place((94, 72, 106), 2, ((SHROOM, 2), (CAP, 3)),
                      mushroom_far, mushroom_near, ("spores", (218, 166, 226))),
    "glade": Place((142, 188, 92), 1, ((BLOOM, 3), (tufted((176, 214, 116), (160, 204, 104)), 4)),
                   glade_far, glade_near, ("spores", (246, 236, 168)), .05),
    "thicket": Place((72, 90, 44), 3, ((bush, 4),), thicket_far, thicket_near, ("leaves", (124, 138, 64)), .09),
    "bog": Place((88, 86, 52), -2, ((pool((54, 64, 50), (120, 134, 98)), 2), (tufted((126, 130, 72)), 3), (SNAG, 1)),
                 bog_far, bog_near, ("mist", (150, 160, 134)), .09),
    "reeds": Place((136, 132, 72), -1, ((reed, 9),), reeds_far, reeds_near, ("leaves", (196, 184, 122))),
    "heath": Place((126, 104, 104), 2, ((tufted((184, 118, 162), (158, 98, 142), (204, 146, 186)), 9),),
                   heath_far, heath_near, ("leaves", (206, 152, 190)), .08),
    "crag": Place((116, 112, 106), 5, ((boulder, 4),), crag_far, crag_near, ("wind", (176, 176, 178)), .1),
    "stones": Place((124, 128, 112), 2, ((STONE, 3), (tufted((146, 152, 126)), 3)),
                    stones_far, stones_near, ("mist", (186, 182, 208))),
    "obsidian": Place((60, 50, 78), 2, ((shard, 4), (flecks((110, 92, 146), (40, 32, 54)), 4)),
                      obsidian_far, obsidian_near, ("ash", (150, 132, 182)), .1),
    "vent": Place((182, 160, 78), 1, ((CRATER, 2), (flecks((226, 208, 112), (138, 118, 56)), 6)),
                  vent_far, vent_near, ("steam", (214, 210, 190))),
    # a town's kinds
    "road": Place((130, 126, 122), 0, ((flecks((150, 146, 140), (104, 102, 100)), 9),),
                  town_far, paved, ("leaves", (170, 160, 140))),
    "stone": Place((146, 146, 138), 0, ((flecks((168, 168, 158), (120, 120, 114)), 9),),
                   town_far, paved, ("leaves", (170, 160, 140))),
    "house": Place((126, 112, 96), 1, ((HOUSE, 3),), town_far, paved, ("leaves", (170, 160, 140))),
    "dock": Place((128, 98, 62), 0, ((small(("k", "k", "k"), {"k": (78, 58, 40)}), 3),),
                  sand_far, planks, ("wind", (206, 224, 220))),
    "stilts": Place((104, 80, 52), 2, ((HOUSE, 2),), reeds_far, planks, ("leaves", (196, 184, 122))),
    "boardwalk": Place((152, 126, 84), 0, ((flecks((176, 148, 102), (120, 96, 62)), 6),),
                       reeds_far, planks, ("leaves", (196, 184, 122))),
    "magma": Place((84, 58, 56), -1, ((crack, 4), (flecks((112, 80, 76), (52, 36, 38)), 3)),
                   magma_far, magma_near, ("embers", (255, 160, 70)), .1),
}


def moving(p, kind, rng, y, now, paint, count):
    """What moves there. paint: fn(color, strength) -> the color to put."""
    style, color = PLACES[kind].air
    w, h = p.w, p.h
    for i in range(count):
        a, b, c = rng.random(), rng.random(), rng.random()
        if style in ("ash", "leaves"):
            fall = (b + now*(.02 + .025*c)) % 1
            p.put((a*w + now*2 + 4*math.sin(now*.8 + c*9)) % w, fall*h, paint(color, .7 + .3*c))
        elif style in ("embers", "spores"):
            up = (b - now*(.02 + .03*c)) % 1
            k = .5 + .5*math.sin(now*(1 + c) + a*9)
            if k > .15:
                p.put((a*w + 4*math.sin(now*.6 + c*9)) % w, up*h, paint(color, (.4 + .6*k) * (.3 + .7*up if style == "embers" else 1)))
        elif style == "wind":
            x, n = (a*(w+40) + now*(10 + 9*c)) % (w+40) - 20, 3 + int(c*6)
            if math.sin(now*.6 + a*9) > -.2:
                pygame.draw.line(p.s, paint(color, .7), (x, y + (h-y)*b*.95), (x+n, y + (h-y)*b*.95))
        else:                                # mist drifts, steam rises
            n = round(w*(.05 + .07*c))
            if style == "mist":
                x, row = (a*(w+2*n) + now*(1.5 + 2*c)) % (w+2*n) - n, y - h*.05 + h*.3*b
                strength = 46
            else:
                up = (b + now*(.05 + .04*c)) % 1
                x, row = w*(.1 + .2*(i % 5)) + 3*math.sin(now + c*9) + n*(a-.5), y - up*y*.9
                n, strength = max(2, round(n*(.3 + .6*up))), round(80*(1-up))
            veil = pygame.Surface((n*2, max(2, n//2)), pygame.SRCALPHA)
            pygame.draw.ellipse(veil, (*paint(color, .8), strength), veil.get_rect())
            p.s.blit(veil, (round(x-n), round(row)))
