"""The tilted land of the maps: patches as blocks, over the scenery of the
patch you are on. Everything is painted on a small picture that is then
enlarged, so all its pixels are as big as those of the small portraits.

An item: {"kind": "land", "area": name, "look": time of day,
  "cells": {(x, y): (patch kind, explored 0..1, "lotus"/"camp"/None)},
  "you": (x, y) or None, "hero": cells of the sprite standing there,
  "picked": (x, y) or None, "at": the patch whose scenery shows,
  "exits": [(x, y, side, name, color, picked)], "keys": [side, ...],
  "marks": {(x, y): color},
  "hop": {"from": (area, x, y), "to": (x, y), "start", "stop": 0..1 of the way,
          "since": time.monotonic(), "seconds", "minutes"} while Clest travels}

The first area's kinds of patch are drawn here (GROUND, RISE, PROPS, SCENERY),
all others in places.py. A city is town.py's.
"""
import math
import random

import pygame

from . import moves, wield
from .front import Backdrop
from .loading import Shelf
from .places import PLACES, moving
from .text import PAPER

HALF_W, HALF_H, DEPTH, HEAD = 15, 8, 8, 14   # half a tile, its side, room for trees above
STEP = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
GROUND = {"grass": (72, 142, 64), "meadow": (118, 166, 74), "trees": (42, 92, 50),
          "pond": (48, 100, 166), "dirt": (124, 96, 62)}
RISE = {"trees": 3, "pond": -3, "dirt": 1, "grass": 1}
GROUND.update({kind: place.ground for kind, place in PLACES.items()})
RISE.update({kind: place.rise for kind, place in PLACES.items()})
TINT = {"day": (1, 1, 1), "dusk": (1, .82, .74), "dawn": (.96, .86, .96), "night": (.58, .64, .88)}
SCENERY_LIGHT = .62          # the scenery stays behind the land
HORIZON = .36                # where the ground of a scenery begins
FULL = 90                    # rows of ground at which things have their full size
LEGEND_H = 4                 # rows under the picture
FADE = 2.4                   # how fast one scenery turns into the next
DONE = (152, 236, 150)       # a patch that is fully explored
HOPS, HOP_H = 2, 7           # hops from one patch to the next, and how high
LINGER = .9                  # the time a trip took stays this long after it
WHITE, PICK, TRAIL = (240, 240, 240), (242, 200, 74), (206, 186, 136)


def dim(color, k):
    return tuple(min(255, max(0, round(v*k))) for v in color)


def mix(a, b, k):
    return tuple(round(x + (y-x)*k) for x, y in zip(a, b))


def tinted(color, look):
    return tuple(min(255, round(v*k)) for v, k in zip(color, TINT[look]))


class Pixels:
    """A small surface that ignores what falls outside of it."""

    def __init__(self, w, h, alpha=False):
        self.w, self.h = w, h
        self.s = pygame.Surface((w, h), pygame.SRCALPHA if alpha else 0)
        self.lit = {}                        # what shines by itself (places.hot)
        self.u = 1                           # how big things are drawn in a small scene

    def put(self, x, y, color):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.s.set_at((x, y), color)


# ---------------------------------------------------------------- small things on a patch
def tree(put, x, y, rng):
    leaf = mix((58, 128, 70), (78, 146, 78), rng.random())
    put(x, y, (110, 78, 56))
    put(x, y-1, (110, 78, 56))
    for i, w in enumerate((3, 2, 3, 2, 1, 1, 0)):
        for dx in range(-w, w+1):
            k = (.55 if dx > 0 else .8) if i in (0, 2) else .62 if dx > 0 else 1
            put(x+dx, y-2-i, dim(leaf, k))
    put(x-1, y-5, mix(leaf, (170, 200, 120), .4))


def flower(put, x, y, rng):
    put(x, y, (70, 120, 54))
    put(x, y-1, rng.choice([(226, 200, 96), (214, 132, 142), (220, 220, 210)]))


def tuft(put, x, y, rng):
    color = mix((124, 178, 100), (100, 158, 82), rng.random())
    for dx, dy in ((0, 0), (-1, -1), (1, -1)):
        put(x+dx, y+dy, color)


def rock(put, x, y, rng):
    for dx in (-1, 0, 1, 2):
        put(x+dx, y, (88, 84, 82))
    for dx in (0, 1):
        put(x+dx, y-1, (134, 130, 126))


def wave(put, x, y, rng):
    for dx, dy in ((0, 0), (1, 0), (2, 0), (3, -1)):
        put(x+dx, y+dy, (98, 152, 210))


PROPS = {"trees": ((tree, 5),), "grass": ((tuft, 7),), "meadow": ((flower, 6), (tuft, 3)),
         "pond": ((wave, 3),), "dirt": ((rock, 4),)}


PROPS.update({kind: place.props for kind, place in PLACES.items()})


def spots(kind, rng):
    """Where a patch's things stand, back to front: [(draw, u, v)], 0 to 1."""
    out = []
    for draw, count in PROPS[kind]:
        apart = .34 if draw is tree else .24
        for _ in range(count*30):
            if count <= 0:
                break
            u, v = rng.uniform(.1, .86), rng.uniform(.1, .86)
            if all(abs(u-a) + abs(v-b) > apart for _, a, b in out):
                out.append((draw, u, v))
                count -= 1
    return sorted(out, key=lambda spot: spot[1] + spot[2])


def make_tile(kind, seed, explored, look, bare):
    """One block. Its top's far corner is at (HALF_W, HEAD)."""
    p = Pixels(HALF_W*2 + 1, HEAD + HALF_H*2 + DEPTH + 5, True)
    light, color = .62 + .38*explored, .45 + .55*explored    # known land has more color

    def put(x, y, c):
        grey = sum(c) / 3
        p.put(x, y, tinted(dim(mix((grey,)*3, c, color), light), look))

    rng = random.Random(f"{seed}")
    rise = RISE.get(kind, 0)
    top, base = HEAD + HALF_H - rise, GROUND[kind]
    for a in range(-HALF_W, HALF_W + 1):
        e = round(HALF_H * (1 - abs(a)/HALF_W))
        for q in range(DEPTH + rise):
            put(HALF_W + a, top + e + q, dim((96, 72, 52) if q > 1 else base, .5 if a < 0 else .72))
        for q in range(-e, e + 1):
            r = rng.random()
            put(HALF_W + a, top + q, dim(base, 1.13 if q == -e else .94 if r < .3 else 1.07 if r > .84 else 1))
    things = random.Random(f"{seed} things")
    if not bare:
        for draw, u, v in spots(kind, things):
            draw(put, HALF_W + (u-v)*HALF_W*.86, top - HALF_H + (u+v)*HALF_H*.94 + 2, things)
    return p.s


# ---------------------------------------------------------------- scenery behind the land
def hills(p, rng, y, tall, color, edge=1.18, flat=False, step=1):
    """A line of hills (or flat topped rocks) filled down to the bottom."""
    a, b, c = (rng.random()*6 for _ in range(3))
    for x in range(p.w):
        k = .5 + .32*math.sin(x/p.w*7 + a) + .18*math.sin(x/p.w*17 + b)
        if flat:
            k = (0, .45, .8, 1)[min(3, max(0, int(k*4)))] + (.04 if math.sin(x*.23 + c) > .3 else 0)
        top = round(y - tall*k)
        pygame.draw.line(p.s, color, (x, top), (x, p.h))
        p.put(x, top, dim(color, edge))


def ground(p, y, far, near):
    for row in range(int(y), p.h):
        pygame.draw.line(p.s, mix(far, near, (max(0, row-y)/max(1, p.h-y)) ** .7), (0, row), (p.w, row))


def speckle(p, rng, y, count, colors):
    """Little dots on the ground, closer together toward the horizon."""
    for _ in range(count):
        k = rng.random() ** 1.6
        x, row = rng.randrange(p.w), y + 2 + k*(p.h-y-3)
        color = rng.choice(colors)
        p.put(x, row, color)
        if k > .3:
            p.put(x, row+1, dim(color, .6))


def blades(p, rng, color, tall=9, every=2):
    """Grass in front, along the bottom."""
    for x in range(-2, p.w, every):
        n = rng.randint(tall//3, tall)
        lean = rng.choice((-1, 0, 1))
        for i in range(n):
            p.put(x + lean*(i*2//max(1, n)), p.h-1-i, dim(color, .7 + .5*i/n))


def grass_scene(p, rng, y):
    u = p.u
    hills(p, rng, y, 20*u, (62, 98, 84))
    hills(p, rng, y+8*u, 17*u, (54, 100, 64))
    hills(p, rng, y+22*u, 14*u, (48, 92, 54))
    ground(p, y+24*u, (52, 98, 56), (24, 52, 34))
    speckle(p, rng, y+24*u, p.w*2, [(74, 126, 72), (40, 80, 48)])
    blades(p, rng, (44, 92, 50), max(5, round(13*u)))


def meadow_scene(p, rng, y):
    u = p.u
    hills(p, rng, y, 15*u, (120, 116, 88))
    hills(p, rng, y+7*u, 10*u, (126, 132, 70))
    ground(p, y+8*u, (134, 144, 72), (62, 82, 40))
    speckle(p, rng, y+8*u, round(p.w*(1 + 4*u)), [(224, 192, 96), (208, 124, 136), (216, 214, 200), (98, 122, 56), (98, 122, 56)])
    blades(p, rng, (92, 116, 52), max(4, round(8*u)), 3)
    for x in range(3, p.w, 9):
        x += rng.randint(-3, 3)
        n = round(rng.randint(6, 14) * max(.45, u))
        color = rng.choice([(224, 192, 96), (208, 124, 136), (216, 214, 200)])
        for i in range(n):
            p.put(x, p.h-1-i, (70, 98, 46))
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            p.put(x+dx, p.h-1-n+dy, color if dx or dy else (150, 104, 52))


def trees_scene(p, rng, y):
    ground(p, 0, (62, 104, 90), (40, 76, 62))
    u = p.u
    ground(p, y+26*u, (38, 72, 50), (16, 34, 26))
    for color, count, wide, foot in (((46, 84, 72), 17, 3, 24), ((32, 62, 52), 11, 5, 34), ((20, 42, 36), 6, 8, 52)):
        wide, count = max(1, round(wide * max(.6, u))), round(count * (.7 if u < .7 and wide > 3 else 1))
        for i in range(count):
            x = int((i + rng.uniform(.1, .9)) * p.w / count)
            w, end = max(2, wide + rng.randint(-1, 1)), int(y + (foot + rng.randint(-3, 3))*u)
            pygame.draw.rect(p.s, color, (x, 0, w, end))
            pygame.draw.line(p.s, dim(color, 1.2), (x, 0), (x, end))
            for j in range(3):
                pygame.draw.line(p.s, color, (x-3+j, end+j-2), (x+w+2-j, end+j-2))
            if wide > 3:
                b = rng.randint(int(y*.3), int(y))
                for j in range(6):
                    p.put(x-1-j, b-j//2, color)
                    p.put(x+w+j, b-5-j//2, color)
        for x in range(0, p.w, 2):                       # leaves above
            low = (9 - wide) * 4 * u + 3*u*math.sin(x*.21 + wide) + rng.randint(0, 5) * u
            pygame.draw.line(p.s, color, (x, 0), (x, low))
            pygame.draw.line(p.s, dim(color, .92), (x+1, 0), (x+1, low - 2))
    speckle(p, rng, y+40*u, p.w, [(54, 92, 60), (28, 52, 38)])


def pond_scene(p, rng, y):
    u = p.u
    hills(p, rng, y, 12*u, (48, 84, 92))
    for x in range(p.w):                                 # trees on the far shore
        n = 2 + int((1 + 4*abs(math.sin(x*.37)) + 3*abs(math.sin(x*.11))) * max(.5, u))
        pygame.draw.line(p.s, (34, 66, 66), (x, y+2-n), (x, y+2))
    ground(p, y+3, (92, 146, 172), (22, 50, 92))
    for x in range(p.w):                                 # and in the water
        n = 2 + int((1 + 4*abs(math.sin(x*.37)) + 3*abs(math.sin(x*.11))) * max(.5, u))
        for i in range(0, n+2, 2):
            p.put(x, y+4+i, (48, 90, 108))
    for _ in range(p.w):
        k = rng.random() ** 1.4
        x, row, n = rng.randrange(p.w), int(y + 6 + k*(p.h-y-8)), 2 + int(k*8*u)
        pygame.draw.line(p.s, mix((128, 176, 196), (52, 92, 140), k), (x, row), (x+n, row))
    for x, row, r in ((p.w*.08, p.h*.8, 7), (p.w*.17, p.h*.9, 9), (p.w*.9, p.h*.84, 8), (p.w*.8, p.h*.93, 9), (p.w*.95, p.h*.68, 5)):
        r = max(3, r * u)
        pygame.draw.ellipse(p.s, (26, 62, 54), (x-r, row-r*.3+1, r*2, r*.8))
        pygame.draw.ellipse(p.s, (62, 122, 82), (x-r, row-r*.3, r*2, r*.8))
        p.put(x+r*.3, row-1, (226, 150, 176))
        p.put(x+r*.3+1, row-1, (240, 196, 206))
    for side in (0, 1):                                  # reeds in the corners
        for _ in range(round(5 + 6*u)):
            x = round(rng.randint(0, 20) * max(.5, u))
            x, n = (p.w-1-x if side else x), round(rng.randint(14, 34) * u)
            for i in range(n):
                p.put(x, p.h-1-i, (58, 92, 58))
            for i in range(round(2 + 3*u)):
                p.put(x, p.h-1-n-i, (118, 84, 56))


def dirt_scene(p, rng, y):
    u = p.u
    hills(p, rng, y+2*u, 34*u, (120, 92, 88), flat=True)
    hills(p, rng, y+8*u, 24*u, (122, 86, 64), flat=True)
    ground(p, y+9*u, (134, 100, 68), (58, 42, 34))
    speckle(p, rng, y+9*u, p.w*2, [(156, 122, 86), (96, 70, 52)])
    for _ in range(13):                                  # cracks
        x, row = rng.randrange(p.w), y + 16*u + rng.random()*(p.h-y-20*u)
        for _ in range(rng.randint(5, 14)):
            p.put(x, row, (70, 50, 40))
            x, row = x + rng.choice((-1, 1, 1)), row + rng.choice((0, 0, 1))
    for x, row, r in ((.07, .74, 9), (.16, .93, 15), (.88, .8, 12), (.97, .95, 16), (.76, .96, 8)):
        x, row, r = p.w*x, p.h*row, r*max(.4, u)
        for dy in range(int(r)):
            w = r * (1 - (1 - dy/r) ** 2.4)
            pygame.draw.line(p.s, (92, 80, 74), (x-w, row-r+dy), (x+w, row-r+dy))
            pygame.draw.line(p.s, (134, 118, 106), (x-w, row-r+dy), (x-w*.1, row-r+dy))


SCENERY = {"grass": grass_scene, "meadow": meadow_scene, "trees": trees_scene,
           "pond": pond_scene, "dirt": dirt_scene}


def scene_of(kind):
    """The scenery of a kind from places.py."""
    def draw(p, rng, y):
        place = PLACES[kind]
        place.far(p, rng, y)
        ground(p, y, dim(place.ground, 1.1), dim(place.ground, .5))
        place.near(p, rng, y, max(.5, p.u*1.5))
    return draw


SCENERY.update({kind: scene_of(kind) for kind in PLACES})


def knows(kind):
    return kind in GROUND and kind in SCENERY


def scenery(kind, look, sky, stars, w, h, light=SCENERY_LIGHT):
    """The picture of a patch kind."""
    p = Pixels(w, h)
    y = int(h * HORIZON)
    for row in range(h):                                 # the sky, in bands
        k = min(1, (row // 5 * 5) / max(1, y)) * 2
        pygame.draw.line(p.s, mix(sky[0], sky[1], k) if k < 1 else mix(sky[1], sky[2], k-1),
                         (0, row), (w, row))
    rng = random.Random(kind)
    if stars:
        for _ in range(w // 3):
            p.put(rng.randrange(w), rng.randrange(max(1, y-10)), stars)
    own = Pixels(w, h, True)
    own.u = min(1, max(.25, (h-y) / FULL))
    SCENERY[kind](own, random.Random(kind), y)
    own.s.fill(tuple(round(255*k) for k in TINT[look]) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    p.s.blit(own.s, (0, 0))
    for (x, y), color in own.lit.items():
        p.put(x, y, color)
    k = round(255 * light)
    p.s.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
    return p.s


def drifting(p, kind, look, now, light=1):
    """What moves in the scenery: wind, petals, leaves, ripples, dust."""
    rng = random.Random(f"{kind} air")
    w, h, night = p.w, p.h, look == "night"
    y = h * HORIZON
    paint = lambda c: dim(tinted(c, look), light)
    if kind in PLACES:
        glows = PLACES[kind].air[0] in ("embers", "spores")
        moving(p, kind, rng, y, now, lambda c, k: dim(c if glows else tinted(c, look), light*k*(.8 if glows else .7)),
               round(22 * min(1, max(.35, w*(h-y) / 14000))))
        return
    many = {"pond": 26, "meadow": 22, "trees": 20}.get(kind, 13)
    for i in range(round(many * min(1, max(.35, w*(h-y) / 14000)))):
        a, b, c = rng.random(), rng.random(), rng.random()
        if kind == "trees" and night:                    # fireflies
            k = math.sin(now*(.8+c) + a*9)
            if k > .1:
                p.put(a*w + 5*math.sin(now*.5 + b*9), y + (h-y)*b*.95 + 3*math.sin(now*.7 + c*9),
                      dim(mix((60, 84, 40), (196, 206, 96), k), light))
        elif kind == "trees":                            # falling leaves
            fall = (b + now*(.03 + .03*c)) % 1
            p.put((a*w + 6*math.sin(now + c*9)) % w, fall*h, paint(((112, 140, 62), (146, 116, 56))[i % 2]))
        elif kind == "meadow":
            x, row = (a*w + now*(4 + 4*c)) % w, y + (h-y)*b*.95 + 3*math.sin(now*1.3 + c*9)
            p.put(x, row, paint(((206, 150, 160), (212, 192, 120), (200, 198, 188))[i % 3]))
        elif kind == "pond":
            k = math.sin(now*(.7 + c*.6) + a*20)
            if k > 0:
                depth = b ** 1.3
                n = 1 + int((2 + depth*7) * k)
                x, row = a*w, int(y + 6 + depth*(h-y-8))
                pygame.draw.line(p.s, paint(mix((66, 108, 134), (96, 142, 168), k)), (x-n, row), (x+n, row))
        else:                                            # wind: short streaks
            x = (a*(w+40) + now*(16 + 12*c)) % (w+40) - 20
            row, n = y + (h-y)*b*.95, 4 + int(c*7)
            color = (84, 124, 80) if kind == "grass" else (126, 100, 76)
            k = .5 + .5*math.sin(now*.6 + a*9)
            if k > .35:
                pygame.draw.line(p.s, paint(color), (x, row), (x+n, row))


# ---------------------------------------------------------------- the picture
LOTUS = (".....p.....", "....ppp....", "p..pplpp..p", "pp.plllp.pp", ".ppplllppp.", "..ddpyppd..", ".gggdydggg.", "...ggggg...")
LOTUS_COLORS = {"p": (226, 124, 172), "l": (246, 190, 214), "d": (190, 88, 142), "y": (246, 204, 92), "g": (58, 124, 66)}
ARROWS = {"north": ("..#..", ".###.", "#.#.#", "..#..", "..#.."),
          "south": ("..#..", "..#..", "#.#.#", ".###.", "..#.."),
          "west": ("..#..", ".#...", "#####", ".#...", "..#.."),
          "east": ("..#..", "...#.", "#####", "...#.", "..#..")}


class Land:
    """Paints land items and remembers what glides or fades between frames."""

    W, H = HALF_W, HALF_H                    # half a patch
    LEGEND = LEGEND_H
    MARGIN = 14                              # room beside the land

    def __init__(self, painter):
        self.painter = painter
        self.tiles, self.scenes, self.heroes = Shelf(900), Shelf(30), {}
        self.facing = {}                     # where Clest last went
        self.trip = None                     # the last hop, for the time in the strip
        self.showing = {}                    # which scenery, and the one before it
        self.backdrop = Backdrop()           # what the main menu adds to a scenery

    def top(self, x, y):
        """The far corner of a patch's top, before the camera."""
        return (x-y)*self.W, (x+y)*self.H

    def tile(self, area, cell, info, look, bare):
        kind, explored, _ = info
        key = area, cell, kind, round(explored*8), look, bare
        s = self.tiles.get(key)
        if s is None:
            s = self.tiles.put(key, make_tile(kind, f"{area}{cell}", round(explored*8)/8, look, bare))
        return s

    def camera(self, item, w, h, dt):
        """Where the land's (0, 0) goes: centered, or following you if it is
        too big for the panel."""
        spots = [self.top(*cell) for cell in item["cells"]]
        fx, fy = self.top(*item.get("focus") or (item.get("picked") if item.get("browse") else item.get("you")) or item["at"])
        out = []
        for values, size, focus, before, after in (
                ([s[0] for s in spots], w, fx, self.W + self.MARGIN, self.W + self.MARGIN),
                ([s[1] for s in spots], h, fy, 20, self.H*2 + 18)):
            low, high = min(values) - before, max(values) + after
            if high - low <= size:
                out.append((size - high - low) / 2)
            else:
                out.append(min(-low, max(size - high, size/2 - focus)))
        name = "land", item["area"]
        return [round(self.painter.ease((*name, axis), v, dt, 5)) for axis, v in zip("xy", out)]

    def scene(self, kind, item, w, h, light=SCENERY_LIGHT):
        from .art import FIELDS
        look = item["look"]
        key = kind, look, w, h, light
        s = self.scenes.get(key)
        if s is None:
            field = {**FIELDS[look], **FIELDS[look].get("bright", {})}
            s = self.scenes.put(key, scenery(kind, look, field["sky"], field["stars"] and field["stars"][1], w, h,
                                             light))
        return s

    # ---- ahead of time (loading.py)
    def room(self, size, rows=0):
        """The picture's own size in a panel of size (columns, rows)."""
        grid = self.painter.grid
        px = max(1, grid.cw // 2)
        return size[0]*grid.cw // px + 1, (size[1]-rows)*grid.ch // px + 1

    def sign(self, item, size):
        """Everything that prepare() makes pictures from."""
        return ("land", item["area"], item["look"], frozenset(item["cells"].items()), item.get("you"),
                self.behind(item), item.get("kinds"), size)

    def behind(self, item):
        return item.get("backdrop") or item["cells"][item["at"]][0]

    def prepare(self, item, size):
        """Make what draw() will ask for, one piece after the other. "kinds":
        more kinds of patch whose scenery may be next."""
        w, h = self.room(size, self.LEGEND)
        self.scene(self.behind(item), item, w, h)
        yield
        for cell, info in item["cells"].items():
            self.tile(item["area"], cell, info, item["look"], cell == item.get("you"))
            yield
        for kind in item.get("kinds") or ():
            self.scene(kind, item, w, h)
            yield

    def view_sign(self, item, size):
        places = item.get("places")
        return ("scene", item["patch"], item["look"], item.get("light"), size[0], item.get("rows") or size[1],
                (tuple(places), item["city"], frozenset(item["open"])) if places else None)

    def prepare_view(self, item, size):
        grid = self.painter.grid
        px = max(1, grid.cw // 2)
        w, h = -(-size[0]*grid.cw // px), -(-(item.get("rows") or size[1])*grid.ch // px)
        self.scene(item["patch"], item, w, h, item.get("light", SCENERY_LIGHT))
        yield
        for key in item.get("places") or ():
            self.painter.town().lot(key, dict(item, gate=None))
            yield

    def view(self, target, area, item, now):
        """Only the scenery of a patch, as a picture on a panel: {"kind":
        "scene", "patch": kind, "look": ..., "light": 0..1,
        "rows": how many rows of the panel it takes (all of them); "front": it
        lies behind the main menu, with a "fire" or a "lotus" on it}"""
        grid = self.painter.grid
        px = max(1, grid.cw // 2)
        if item.get("rows"):
            target.fill(PAPER, area)
            area = pygame.Rect(area.x, area.y, area.w, item["rows"]*grid.ch)
        p = Pixels(-(-area.w // px), -(-area.h // px))
        light = item.get("light", SCENERY_LIGHT)
        p.s.blit(self.scene(item["patch"], item, p.w, p.h, light), (0, 0))
        drifting(p, item["patch"], item["look"], now, light / SCENERY_LIGHT)
        if item.get("places"):               # a city's buildings (town.py)
            self.painter.town().shown(p, item, now)
        if item.get("front"):                # behind the main menu (front.py)
            self.backdrop.draw(self, p, item, now)
        if item.get("cards"):                # behind Explore's cards (cards.py)
            self.painter.deck().under(p, area, item["cards"], now)
        big = pygame.transform.scale(p.s, (p.w*px, p.h*px))
        target.blit(big, area, (0, 0, *area.size))

    def back(self, p, item, now, dt):
        kind = self.behind(item)
        was = self.showing
        if was.get("kind") != kind or was.get("area") != item["area"]:
            old = was.get("kind") if was.get("area") == item["area"] else None
            was = self.showing = {"kind": kind, "area": item["area"], "old": old, "k": 0 if old else 1}
        was["k"] = min(1, was["k"] + dt*FADE)
        p.s.blit(self.scene(kind, item, p.w, p.h), (0, 0))
        drifting(p, kind, item["look"], now)
        if was["k"] < 1 and was["old"]:
            old = self.scene(was["old"], item, p.w, p.h)
            old.set_alpha(round(255*(1 - was["k"])))
            p.s.blit(old, (0, 0))
            old.set_alpha(None)

    def hidden(self, cells, cell, up=0):
        """How much of a patch's lower left and lower right edge the higher
        patches in front of it cover."""
        x, y = cell
        own = RISE.get(cells[cell][0], 0) + up
        return [max(0, RISE.get(cells[c][0], 0) - own) if c in cells else 0 for c in ((x, y+1), (x+1, y))]

    def outline(self, p, x, y, color, hidden, every=1):
        """Around what can be seen of a patch."""
        for a in range(-self.W, self.W + 1, every):
            e = round(self.H * (1 - abs(a)/self.W))
            p.put(x+a, y+self.H-e, color)
            p.put(x+a, y+self.H+max(-e, e - hidden[a > 0]), color)

    def draw(self, target, area, item, now, dt):
        px, strip = max(1, self.painter.grid.cw // 2), self.LEGEND*self.painter.grid.ch
        below = pygame.Rect(area.x, area.bottom - strip, area.w, strip)
        area = pygame.Rect(area.x, area.y, area.w, area.h - strip)
        p = Pixels(area.w // px + 1, area.h // px + 1)
        w, h = area.w // px, area.h // px
        self.back(p, item, now, dt)
        ox, oy = self.camera(item, w, h, dt)
        cells, you, picked, look = item["cells"], item.get("you"), item.get("picked"), item["look"]
        ease = self.painter.ease

        def at(cell):
            x, y = self.top(*cell)
            return ox + x, oy + y - RISE.get(cells[cell][0] if cell in cells else "", 0)
        # One shadow in the shape of the land: it floats above the scenery.
        shade = pygame.Surface((p.w, p.h), pygame.SRCALPHA)
        for cell in cells:
            x, y = self.top(*cell)
            x, y = ox + x, oy + y + DEPTH + 12
            pygame.draw.polygon(shade, (0, 0, 0, 84), ((x-self.W-2, y+self.H), (x, y-1), (x+self.W+2, y+self.H),
                                                      (x, y+self.H*2+1)))
        p.s.blit(shade, (0, 0))
        for cell in sorted(cells, key=lambda c: (c[0]+c[1], c[0])):
            x, y = self.top(*cell)
            up = round(ease(("land up", item["area"], cell), 2 if cell == picked else 0, dt, 16))
            s = self.tile(item["area"], cell, cells[cell], look, cell == you)
            p.s.blit(s, (ox + x - self.W, oy + y - HEAD - up))
        for cell, color in ((you, WHITE), (picked, PICK)):
            if cell in cells and (cell != you or cell != picked or color == PICK):
                up = round(ease(("land up", item["area"], cell), 2 if cell == picked else 0, 0, 16))
                x, y = at(cell)
                self.outline(p, x, y - up, color, self.hidden(cells, cell, up))
        for cell, (_, _, thing) in cells.items():
            x, y = at(cell)
            if thing == "lotus":
                self.big_lotus(p, x + (10 if cell == you else 0), y + self.H + 3, look, now)
            elif thing == "camp":
                self.fire(p, x + (9 if cell == you else 0), y + self.H + (1 if cell == you else 3), now)
        for cell, color in item.get("marks", {}).items():
            if cell in cells:
                x, y = at(cell)
                self.mark(p, x, y - 2 - (14 if cell == you else 0) + round(math.sin(now*3)), color)
        labels = [self.way_out(p, at, way) for way in item.get("exits", ()) if 0 <= at(way[:2])[0] <= w]
        if you in cells:
            self.hero(p, item, at, now, dt)
        big = pygame.transform.scale(p.s, (p.w*px, p.h*px))
        target.blit(big, area)
        for text, color, x, y in labels:
            s = self.painter.words(text, color, 1, shadow=True)
            left = min(max(area.x + x*px - s.get_width()//2, area.x + 6), area.right - s.get_width() - 6)
            target.blit(s, (left, min(area.y + y*px, area.bottom - s.get_height() - 4)))
        if item.get("percent"):
            self.percents(target, area, px, cells, at, you)
        self.legend(target, below, item, now)

    def percents(self, target, area, px, cells, at, you):
        """How much of each patch is explored, written on its top; at the
        front of it where something stands in the middle."""
        from rules import exploration_percent
        for cell, (_, explored, thing) in cells.items():
            x, y = at(cell)
            done = exploration_percent(explored)
            s = self.painter.words(f"{done}%", DONE if done >= 100 else WHITE, 1, shadow=True)
            low = self.H*2 - 5 if thing or cell == you else self.H
            target.blit(s, s.get_rect(center=(area.x + x*px, area.y + (y + low)*px)))

    def hero(self, p, item, at, now, dt):
        """Clest hops from patch to patch."""
        if item.get("hop"):
            self.travel(p, item, at, now)
            return
        key = "land hero", item["area"]
        ease = self.painter.ease
        gx, gy = cell = item["you"]
        a, b = ease((*key, "x"), gx, dt, 9), ease((*key, "y"), gy, dt, 9)
        was = self.facing.get("at", cell)
        turn = (gx-was[0]) - (gy-was[1])     # to the right of the picture, or left
        if self.facing.get("area") == item["area"] and turn:
            self.facing["left"] = turn < 0
        self.facing.update(area=item["area"], at=cell)
        off = (a-gx-(b-gy))*self.W, (a-gx+b-gy)*self.H
        far = min(1, abs(a-gx) + abs(b-gy))
        hop = round(6*math.sin(math.pi*far)) if far > .02 else 0
        # The ground is uneven: stand on this patch's own height, in the
        # middle of what the patches in front leave of it.
        x, y = at(cell)
        rise = RISE.get(item["cells"][cell][0], 0)
        high = ease((*key, "high"), rise + max(self.hidden(item["cells"], cell))/2
                    + (2 if cell == item.get("picked") else 0), dt, 12)
        self.stand(p, item, x + off[0], y + rise + off[1] + self.H - high, hop, now)

    def travel(self, p, item, at, now):
        """On the way to the next patch: small hops that end on the ground,
        in time with the clock. Through an exit she fades from view."""
        way, cells = item["hop"], item["cells"]
        a, b = item["you"], way["to"]
        done = min(1, max(0, (now-way["since"]) / max(.001, way["seconds"])))
        k = way["start"] + (way["stop"]-way["start"])*done
        hops = max(1, round(HOPS*(way["stop"]-way["start"])))
        hop = round(HOP_H * abs(math.sin(math.pi*hops*done))) if done < 1 else 0
        turn = (b[0]-a[0]) - (b[1]-a[1])
        self.facing.update(area=item["area"], at=a, left=turn < 0)
        # The height of the ground changes halfway, while she's in the air.
        up = [RISE.get(cells[cell][0], 0) + max(self.hidden(cells, cell))/2 + (2 if cell == item.get("picked") else 0)
              if cell in cells else None for cell in (a, b)]
        leaves = up[1] is None
        up = up[0] if leaves else up[0] + (up[1]-up[0]) * min(1, max(0, (k-.5)*4 + .5))
        x, y = at(a)
        y += RISE.get(cells[a][0], 0)
        gx, gy = (b[0]-a[0])*k, (b[1]-a[1])*k
        if not leaves:                       # from here she stands on the new patch
            key = "land hero", item["area"]
            self.painter.state.update({(*key, "x"): a[0]+gx, (*key, "y"): a[1]+gy, (*key, "high"): up})
        self.stand(p, item, x + (gx-gy)*self.W, y + (gx+gy)*self.H + self.H - up, hop, now,
                   1 - max(0, k-.55)/.45 if leaves else 1)

    def stand(self, p, item, x, y, hop, now, seen=1):
        """Clest with her feet at (x, y), or `hop` above it."""
        x, y = round(x), round(y)
        s = self.figure(item)
        feet = s.get_bounding_rect().bottom
        shade = pygame.Surface((17, 7), pygame.SRCALPHA)
        pygame.draw.ellipse(shade, (0, 0, 0, 110), shade.get_rect())
        if seen < 1:
            s.set_alpha(round(255*seen))
            shade.set_alpha(round(255*seen))
        p.s.blit(shade, (x - 8, y - 2))
        w = s.get_width()
        x, y = x - w//2, y + 3 - feet - hop
        with self.weapon(p, item, x, y, seen):
            if math.sin(now*2.2) > .3 and not hop:       # breathing: only the head moves
                p.s.blit(s, (x, y - 1), (0, 0, w, feet - 3))
                p.s.blit(s, (x, y + feet - 4), (0, feet - 4, w, 4))
            else:
                p.s.blit(s, (x, y))

    def figure(self, item):
        """Clest as she looks now: the way she goes, in the light of the
        hour, but only half as much of it as the land, to stand out."""
        s, _ = self.painter.picture(item["hero"], 1)
        s = wield.body("Barehanded", s)      # (both hands are free, whatever she carries)
        s = pygame.transform.flip(s, bool(self.facing.get("left")), False)
        s.fill([round(255*(1+k)/2) for k in TINT[item["look"]]] + [255], special_flags=pygame.BLEND_RGBA_MULT)
        return s

    def weapon(self, p, item, x, y, seen=1.):
        """What she has equipped, carried, around figure() at (x, y)."""
        name, shape = moves.rest(wield.held()) or (None, None)
        return wield.around(p.s, name, x, y, 1, self.facing.get("left"),
                            [(1+k)/2 for k in TINT[item["look"]]], seen=seen, shape=shape, room=moves.ROOM)

    def way_out(self, p, at, way):
        """A trail off the edge, and the name of the place it leads to."""
        gx, gy, side, name, color, picked = way
        dx, dy = STEP[side]
        x, y = at((gx, gy))
        sx, sy = (dx-dy)*self.W, (dx+dy)*self.H
        for i in range(4):
            k = .56 + i*.13
            for j in (0, 1):
                p.put(x + sx*k + j, y + self.H + sy*k, PICK if picked else TRAIL)
        return name, color, x + sx*1.25, y + self.H + sy*1.1 + (6 if sy > 0 else -8)

    def legend(self, target, area, item, now):
        """Its own strip under the picture, so it hides none of the land:
        which way each arrow key goes, and what the things on the land are."""
        grid = self.painter.grid
        px = max(1, grid.cw // 2)
        cells, picked = item["cells"], item.get("picked")
        here = picked if item.get("browse") else item.get("you")
        p = Pixels(area.w // px + 1, area.h // px + 1)
        p.s.fill(PAPER)
        mx, my = 20, area.h // px // 2
        for side, (dx, dy) in STEP.items():
            cell = here and (here[0]+dx, here[1]+dy)
            on = side in item["keys"] if "keys" in item else True
            chosen = "keys" in item and (cell == picked or any(
                way[2] == side and way[:2] == here and way[5] for way in item.get("exits", ())))
            x, y = mx + (dx-dy)*8, my + (dx+dy)*4
            for a in range(-7, 8):
                e = round(3 * (1 - abs(a)/7))
                pygame.draw.line(p.s, (50, 52, 62) if on else (24, 24, 30), (x+a, y-e), (x+a, y+e))
            color = PICK if chosen else (232, 232, 236) if on else (62, 62, 72)
            for b, row in enumerate(ARROWS[side]):
                for a, bit in enumerate(row):
                    if bit == "#":
                        p.put(x-2+a, y-2+b, color)
        things = {thing for _, _, thing in cells.values()}
        marks = [color for cell, color in item.get("marks", {}).items() if cell in cells]
        rows = [(name, draw) for name, on, draw in (
            ("Camp", "camp" in things, lambda x: self.fire(p, x, my+2, now)),
            ("Lotus", "lotus" in things, lambda x: self.big_lotus(p, x-2, my+3, "day", 0)),
            (item.get("mark_name", "Quest"), marks, lambda x: self.mark(p, x, my, marks[0]))) if on]
        self.strip(target, area, p, px, rows, 46)
        self.clock(target, area, item, now)
        if "percent" in item:                # the key that shows how much is explored
            s = self.painter.words("Explored %", (200, 200, 206), 1)
            key = self.painter.words("E", (20, 20, 24) if item["percent"] else (240, 240, 240), 1)
            x, y = area.right - s.get_width() - 2*grid.cw, area.y + area.h//2 + px//2 - s.get_height()//2
            box = pygame.Rect(x - 4*grid.cw, y, 3*grid.cw, s.get_height())
            pygame.draw.rect(target, PICK if item["percent"] else (52, 52, 60), box)
            target.blit(key, key.get_rect(center=box.center))
            target.blit(s, (x, y))

    def clock(self, target, area, item, now):
        """The time a trip takes: the strip's upper edge fills up, and the
        minutes count along. It stays a moment after she has arrived."""
        way = self.trip = item.get("hop") or self.trip
        if not way or way["from"][0] != item["area"]:
            return
        since = now - way["since"] - way["seconds"]
        light = min(1, max(0, (LINGER-since) / .3))
        if light <= 0:
            return
        k = way["start"] + (way["stop"]-way["start"]) * min(1, max(0, 1 + since/max(.001, way["seconds"])))
        px = max(1, self.painter.grid.cw // 2)
        pygame.draw.rect(target, mix(PAPER, PICK, light), (area.x, area.y, round(area.w*k), px))
        s = self.painter.words(f"+{round(way['minutes']*k)} min", PICK, 1).copy()
        s.set_alpha(round(255*light))
        target.blit(s, s.get_rect(midright=self.clock_at(area, px)))

    def clock_at(self, area, px):
        """Where the minutes end: beside the key at the right."""
        return area.right - 18*self.painter.grid.cw, area.y + area.h//2 + px//2

    def strip(self, target, area, p, px, rows, x):
        """Write the strip's words after their pictures, and show it."""
        words = []
        for name, draw in rows:
            draw(x)
            words.append((name, x + 6))
            x += 6 + math.ceil(len(name)*self.painter.grid.cw / px) + 10
        target.blit(pygame.transform.scale(p.s, (p.w*px, p.h*px)), area)
        pygame.draw.line(target, (74, 74, 84), area.topleft, (area.right, area.y))
        for text, x in words:
            s = self.painter.words(text, (200, 200, 206), 1)
            target.blit(s, (area.x + x*px, area.y + area.h//2 + px//2 - s.get_height()//2))

    def mark(self, p, x, y, color):
        """Something to do here: a small diamond over the patch."""
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                n = abs(dx) + abs(dy)
                if n <= 3:
                    p.put(x+dx, y+dy, (18, 18, 24) if n == 3 else color)

    def fire(self, p, x, y, now):
        for dx in range(-3, 4):
            p.put(x+dx, y, (102, 57, 49))
        flames = (((-1, 1, 0), (0, 1, 1), (1, 1, 0), (-1, 2, 0), (0, 2, 1), (1, 2, 0), (0, 3, 0), (0, 4, 0)),
                  ((-1, 1, 0), (0, 1, 1), (1, 1, 0), (0, 2, 1), (1, 2, 0), (1, 3, 0)),
                  ((-1, 1, 0), (0, 1, 1), (1, 1, 1), (-1, 2, 0), (0, 2, 0), (0, 3, 0), (-1, 4, 0)))
        for dx, dy, hot in flames[int(now*6) % 3]:
            p.put(x+dx, y-dy, (246, 222, 65) if hot else (223, 78, 38))

    def big_lotus(self, p, x, y, look, now):
        """The flower on its leaves, with a light of its own in the dark."""
        x, y = round(x), round(y)
        if look != "day":
            glow = pygame.Surface((31, 17))
            for i in range(3):
                pygame.draw.ellipse(glow, dim((226, 110, 170), .06 + .07*i), glow.get_rect().inflate(-i*9, -i*5))
            p.s.blit(glow, (x-15, y-11), special_flags=pygame.BLEND_RGB_ADD)
        up = round(.6*math.sin(now*1.6))
        for j, row in enumerate(LOTUS):
            for i, c in enumerate(row):
                if c != ".":
                    color = LOTUS_COLORS[c]
                    p.put(x-5+i, y-7+j - (up if c != "g" else 0), mix(tinted(color, look), color, .4 if c == "g" else .6))

    def lotus(self, p, x, y, now):
        y += round(.6*math.sin(now*1.6))
        for dx, dy, c in ((0, 0, 1), (-1, 1, 0), (1, 1, 0), (0, 1, 1), (-2, 2, 0), (2, 2, 0), (0, 2, 0),
                          (-1, 2, 1), (1, 2, 1), (0, 3, 0), (-3, 3, 0), (3, 3, 0)):
            p.put(x+dx, y-dy, ((226, 110, 166), (246, 176, 206))[c])
