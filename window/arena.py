"""The battlefields: one drawing for each kind of patch, made for fights.
What is far away ends where the ground begins, and the ground begins behind
everyone's feet, so nobody floats. Its pixels are as big as the fighters'.

An item: {"kind": "arena", "patch": kind, "look": time of day,
  "top": first row, "rows": how many, "horizon": the row the ground begins,
  "light": how much brighter than a fight (1; the camp is a picture, not a stage),
  "fire": (column, row, strength) of a campfire that lights the ground}

The first area's battlefields are drawn here, all others in places.py.
"""
import math
import random

import pygame

from .land import Pixels, TINT, dim, mix, tinted
from .loading import Shelf
from .places import PLACES, moving as drift
from .text import PAPER

FAR_LIGHT, GROUND_LIGHT = .42, .56           # both stay behind the fighters
FIRE_LIGHT, FIRE_TINT = 1.5, (1.5, .84, .5)
FIRE_RINGS = ((46, 15, 40), (36, 12, 85), (27, 9, 135), (18, 6, 185))     # half width, half height, strength


# ---------------------------------------------------------------- pieces
def ridge(p, rng, y, tall, color, flat=False):
    """Hills (or flat topped rocks) that end at row y."""
    a, b = rng.random()*6, rng.random()*6
    for x in range(p.w):
        k = .5 + .32*math.sin(x/p.w*8 + a) + .18*math.sin(x/p.w*21 + b)
        if flat:
            k = (0, .4, .8, 1)[min(3, max(0, int(k*4)))]
        top = round(y - tall*k)
        pygame.draw.line(p.s, color, (x, top), (x, y))
        p.put(x, top, dim(color, 1.18))


def floor(p, rng, y, base, rough=.07, edge=None):
    """Ground seen from the side and a little above: patches that grow wider
    and taller toward the front, lightest where they fight."""
    row, n = y, 0
    while row < p.h:
        k = (row-y) / max(1, p.h-y)
        tall, x = 1 + int(k*2.6), -rng.randrange(6)
        while x < p.w:
            wide = rng.randint(3, 6) + int(k*9)
            tone = 1 + rng.uniform(-rough, rough)
            for i in range(x, min(p.w, x+wide)):
                for j in range(row, min(p.h, row+tall)):
                    out = ((i - p.w/2) / (p.w*.56))**2 + ((j - (y + (p.h-y)*.55)) / ((p.h-y)*.95))**2
                    lit = 1.06 if out < .42 else .95 if out < .8 else .82 if out < 1.15 else .7
                    p.put(i, j, dim(base, tone*lit))
            x += wide
        row += tall
        n += 1
    for x in range(p.w):                     # its far edge is not a ruler line
        if edge and rng.random() < .55:
            p.put(x, y-1, dim(edge, rng.uniform(.8, 1)))
            if rng.random() < .25:
                p.put(x, y-2, dim(edge, .8))


def spread(p, rng, y, count, sides=False):
    """Places for things on the ground, back to front: [(x, row, size 0..1)].
    sides: only left and right of the fighters, and in front."""
    out = []
    for _ in range(count*4):
        k = rng.random() ** .8
        x, row = rng.randrange(p.w), int(y + 1 + k*(p.h-y-2))
        if sides and .07 < x/p.w < .93 and k < .86:
            continue
        out.append((x, row, k))
        if len(out) == count:
            break
    return sorted(out, key=lambda spot: spot[1])


def grass(p, rng, x, row, k, color):
    """A tuft, with its shadow on the ground."""
    n = 1 + round(k*2)
    for i in range(-n, n+1):
        p.put(x+i, row+1, dim(color, .5))
    for i in range(-n, n+1, 2 if n > 1 else 1):
        for j in range(n + 1 - abs(i)//2):
            p.put(x + i + (i > 0 and j > 1) - (i < 0 and j > 1), row-j, dim(color, .8 + .14*j))


def stone(p, x, row, r, color):
    for j in range(r):
        w = r + 1 - (j*j) // max(1, r)
        for i in range(-w, w+1):
            p.put(x+i, row-j, dim(color, 1.2 if i < 0 and j == r-1 else 1 if i < w*.3 else .72))
    for i in range(-r-1, r+3):
        p.put(x+i, row+1, dim(color, .36))


def trunk(p, rng, x, foot, w, color):
    """A tree trunk whose roots grip the ground."""
    for i in range(w):
        pygame.draw.line(p.s, dim(color, 1.25 if i == 0 else .75 if i >= w*.7 else 1), (x+i, 0), (x+i, foot))
    for i in range(1, max(2, w//2) + 1):
        for j in range(max(1, w//2 + 1 - i)):
            p.put(x-i, foot-j, color)
            p.put(x+w-1+i, foot-j, dim(color, .75))
    for i in range(-w//2 - 1, w + w//2 + 2):
        p.put(x+i, foot+1, dim(color, .5))


# ---------------------------------------------------------------- the five fields
def grass_far(p, rng, y):
    ridge(p, rng, y, y*.62, (70, 108, 96))
    ridge(p, rng, y, y*.36, (54, 100, 64))


def grass_near(p, rng, y):
    floor(p, rng, y, (78, 128, 66), .07, (84, 134, 70))
    for x, row, k in spread(p, rng, y, p.w//3):
        grass(p, rng, x, row, k*.8, mix((90, 146, 74), (112, 160, 82), rng.random()))
    for x, row, k in spread(p, rng, y, p.w//8, True):
        grass(p, rng, x, row, 1.3, (86, 140, 72))


def meadow_far(p, rng, y):
    ridge(p, rng, y, y*.5, (124, 120, 92))
    ridge(p, rng, y, y*.26, (122, 130, 74))


def meadow_near(p, rng, y):
    floor(p, rng, y, (122, 136, 70), .06, (128, 144, 74))
    middle = y + (p.h-y)*.62                 # a worn path that everyone stands on
    for x in range(p.w):
        bend = 1.5*math.sin(x*.05 + 1)
        half = (p.h-y) * .27
        for row in range(round(middle+bend-half), round(middle+bend+half) + 1):
            near = 1 - abs(row-middle-bend) / half
            if near > .22 or rng.random() < .5:
                p.put(x, row, dim((148, 126, 84), rng.choice((.94, 1, 1, 1.04))))
    for x, row, k in spread(p, rng, y, p.w):
        if abs(row-middle) < (p.h-y)*.29:
            continue
        color = rng.choice([(224, 192, 96), (208, 124, 136), (216, 214, 200)])
        p.put(x, row, (84, 110, 52))
        p.put(x, row-1, color)
        if k > .7:
            p.put(x, row-1, (84, 110, 52))
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, -1), (0, 1)):
                p.put(x+dx, row-3+dy, color if dx or dy else (158, 108, 54))


def trees_far(p, rng, y):
    p.s.fill((58, 98, 84))
    for color, count, wide in (((44, 82, 70), 19, 2), ((32, 62, 52), 12, 4)):
        for i in range(count):
            x = int((i + rng.uniform(.1, .9)) * p.w/count)
            pygame.draw.rect(p.s, color, (x, 0, wide + rng.randint(-1, 1), y+1))
        for x in range(p.w):
            pygame.draw.line(p.s, color, (x, 0), (x, (5-wide)*2 + 2*math.sin(x*.3 + wide) + rng.randint(0, 2)))
    for x in range(p.w):                     # bushes where the wood begins
        n = 2 + int(2*abs(math.sin(x*.27)) + 2*abs(math.sin(x*.09 + 1)))
        pygame.draw.line(p.s, (38, 72, 50), (x, y-n), (x, y))
        p.put(x, y-n, (50, 90, 60))


def trees_near(p, rng, y):
    floor(p, rng, y, (70, 92, 58), .09, (52, 88, 54))
    for x, row, k in spread(p, rng, y, p.w):             # fallen leaves
        color = rng.choice([(128, 106, 60), (112, 82, 50), (92, 118, 66)])
        p.put(x, row, color)
        if k > .5:
            p.put(x+1, row, dim(color, .8))
    trunks = [(int(y + 1 + (p.h-y)*deep), int(p.w*at), w) for at, w, deep in
              ((.005, 9, .5), (.93, 10, .42), (.28, 5, .04), (.52, 6, .06), (.83, 4, .03))]
    tufts = [(row, x, 0) for x, row, k in spread(p, rng, y, p.w//9, True)]
    for row, x, w in sorted(tufts + trunks):             # back to front: the nearer covers the farther
        if w:
            trunk(p, rng, x, row, w, (66, 60, 50))
        else:
            grass(p, rng, x, row, 1.1, (74, 118, 70))


def pond_far(p, rng, y):
    water = round(y*.52)
    ridge(p, rng, water, y*.4, (62, 98, 104))
    for x in range(p.w):
        n = 2 + int(2*abs(math.sin(x*.37)) + 2*abs(math.sin(x*.11)))
        pygame.draw.line(p.s, (38, 72, 70), (x, water-n), (x, water))
    for row in range(water+1, y+4):
        k = (row-water) / max(1, y+3-water)
        pygame.draw.line(p.s, mix((106, 156, 178), (48, 92, 138), k), (0, row), (p.w, row))
    for _ in range(p.w//2):
        row = rng.randint(water+1, y+2)
        x, n = rng.randrange(p.w), rng.randint(2, 6)
        pygame.draw.line(p.s, (124, 172, 192), (x, row), (x+n, row))


def pond_near(p, rng, y):
    """The bank: they stand on sand and grass, the water stays behind."""
    whole = Pixels(p.w, p.h, True)
    floor(whole, rng, y, (134, 124, 88), .05)
    for x in range(p.w):
        shore = y + round(1.1 + 1.1*math.sin(x*.09) + .5*math.sin(x*.31))
        for row in range(y, p.h):
            if row == shore:
                p.put(x, row, (176, 200, 204))           # foam
            elif row > shore:
                color = whole.s.get_at((x, row))[:3]
                p.put(x, row, dim(color, .66) if row <= shore+2 else color)
    for x, row, k in spread(p, rng, y+5, p.w//4):
        p.put(x, row, (166, 158, 128))
        p.put(x+1, row, (102, 96, 74))
    for x in range(p.w):                                 # grass takes over in front
        for row in range(round(p.h - 4 - 2*math.sin(x*.07) - rng.randint(0, 1)), p.h):
            p.put(x, row, dim((84, 118, 66), rng.uniform(.8, 1)))
    for x, row, k in spread(p, rng, y+4, p.w//7, True):
        grass(p, rng, x, row, 1, (92, 132, 74))
    for side in (0, 1):                                  # reeds in the shallows
        for _ in range(9):
            x, n = rng.randint(0, 9), rng.randint(7, 14)
            x = p.w-1-x if side else x
            foot = y + 3 + rng.randint(0, 3)
            for i in range(n):
                p.put(x, foot-i, (74, 108, 66))
            for i in range(3):
                p.put(x, foot-n-i, (124, 88, 58))


def dirt_far(p, rng, y):
    ridge(p, rng, y, y*.86, (122, 94, 90), True)
    ridge(p, rng, y, y*.5, (126, 90, 68), True)


def dirt_near(p, rng, y):
    floor(p, rng, y, (134, 102, 72), .06, (118, 90, 64))
    for _ in range(9):                                   # cracks, flat on the ground
        x, row = rng.randrange(p.w), rng.randint(y+4, max(y+4, p.h-2))
        for _ in range(rng.randint(6, 16)):
            p.put(x, row, (84, 62, 46))
            x += 1
            if rng.random() < .25:
                row += rng.choice((-1, 1))
    for x, row, k in spread(p, rng, y, p.w//4):
        p.put(x, row, (168, 136, 100))
        p.put(x+1, row, (92, 68, 50))
    for at, deep, r in ((.02, .3, 5), (.965, .2, 4), (.99, .62, 6), (.33, .05, 2), (.72, .03, 2), (.05, .92, 5)):
        stone(p, int(p.w*at), int(y + (p.h-y)*deep), r, (124, 108, 96))


ARENAS = {"grass": (grass_far, grass_near), "meadow": (meadow_far, meadow_near),
          "trees": (trees_far, trees_near), "pond": (pond_far, pond_near),
          "dirt": (dirt_far, dirt_near)}


def place_near(kind):
    def draw(p, rng, y):
        place = PLACES[kind]
        base = dim(place.ground, min(1, 150 / max(place.ground)))      # pale sand is not to dazzle
        floor(p, rng, y, base, place.rough, dim(base, 1.05))
        place.near(p, rng, y, 1)
    return draw


ARENAS.update({kind: (place.far, place_near(kind)) for kind, place in PLACES.items()})


# ---------------------------------------------------------------- the picture
def arena(kind, look, sky, stars, w, h, y, bright=1, tint=None):
    p = Pixels(w, h)
    for row in range(h):
        k = min(1, (row // 3 * 3) / max(1, y)) * 2
        pygame.draw.line(p.s, mix(sky[0], sky[1], k) if k < 1 else mix(sky[1], sky[2], k-1), (0, row), (w, row))
    rng = random.Random(kind)
    if stars:
        for _ in range(w // 9):
            p.put(rng.randrange(w), rng.randrange(max(1, y-3)), stars)
    p.s.fill((min(255, round(255*FAR_LIGHT*bright)),)*3, special_flags=pygame.BLEND_RGB_MULT)
    for draw, light in zip(ARENAS[kind], (FAR_LIGHT, GROUND_LIGHT)):
        part = Pixels(w, h, True)
        draw(part, rng, y)
        light *= bright
        part.s.fill(tuple(min(255, round(255*light*k)) for k in tint or TINT[look]) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        p.s.blit(part.s, (0, 0))
        for (x, row), color in part.lit.items():
            p.put(x, row, dim(color, light*1.25))
    return p.s


def firelight(warm, x, y):
    """The same place lit by a fire at (x, y): brightest beside it, in steps."""
    w, h = warm.get_size()
    lit = pygame.Surface((w, h), pygame.SRCALPHA)
    lit.blit(warm, (0, 0))
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    mask.fill((255, 255, 255, 0))
    for wide, tall, alpha in FIRE_RINGS:
        pygame.draw.ellipse(mask, (255, 255, 255, alpha), (x-wide, y-tall, wide*2, tall*2))
    lit.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return lit


def moving(p, kind, look, y, now, bright=1):
    """A little life, all of it in the air or on the water."""
    rng = random.Random(f"{kind} fight")
    light = GROUND_LIGHT * bright
    paint = lambda color, k=1: dim(tinted(color, look), light*k)
    if kind in PLACES:
        glows = PLACES[kind].air[0] in ("embers", "spores")
        drift(p, kind, rng, y, now, lambda c, k: dim(c if glows else tinted(c, look), light*k), 9)
        return
    for i in range(9):
        a, b, c = rng.random(), rng.random(), rng.random()
        if kind == "pond":
            k = math.sin(now*(.6 + .6*c) + a*20)
            if k > 0:
                row, n = int(y*.56 + b*(y*.42)), 1 + int(3*k)
                pygame.draw.line(p.s, paint((130, 178, 198)), (a*p.w-n, row), (a*p.w+n, row))
        elif kind == "trees" and look == "night":
            k = math.sin(now*(.8+c) + a*9)
            if k > .1:
                p.put(a*p.w + 3*math.sin(now*.5 + b*9), p.h*(.1+.7*b), dim(mix((60, 84, 40), (196, 206, 96), k), .7))
        elif kind == "dirt":
            x = (a*(p.w+30) + now*(9 + 6*c)) % (p.w+30) - 15
            pygame.draw.line(p.s, paint((160, 130, 98), .9), (x, y-2+b*5), (x+3+c*4, y-2+b*5))
        else:
            fall = (b + now*(.03 + .03*c)) % 1
            color = {"trees": (146, 116, 56), "meadow": (212, 160, 168)}.get(kind, (120, 160, 90))
            p.put((a*p.w + now*3 + 4*math.sin(now + c*9)) % p.w, fall*p.h, paint(color))


class Arenas:
    def __init__(self, painter):
        self.painter, self.made, self.warm = painter, Shelf(12), Shelf(3)

    def sign(self, item, size):
        """What the ground is made from: (patch, look, width, height, horizon, light)."""
        grid = self.painter.grid
        px = grid.cw
        w, h = size[0], -(-item["rows"]*grid.ch // px)
        y = max(4, min(h-4, round((item["horizon"]-item["top"]) * grid.ch / px)))
        return item["patch"], item["look"], w, h, y, item.get("light", 1), item.get("fire", ())[:2]

    def grounds(self, item, size):
        """The battlefield, and the same one lit by the fire if it has one."""
        from .art import FIELDS
        patch, look, w, h, y, bright, fire = key = self.sign(item, size)
        field = {**FIELDS[look], **FIELDS[look].get("bright", {})}
        sky = field["sky"], field["stars"] and field["stars"][1]
        s = self.made.get(key[:-1]) or self.made.put(key[:-1], arena(patch, look, *sky, w, h, y, bright))
        yield s
        if fire:
            grid = self.painter.grid
            yield self.warm.get(key) or self.warm.put(key, firelight(
                arena(patch, look, *sky, w, h, y, FIRE_LIGHT, FIRE_TINT),
                round(fire[0]), round((fire[1]-item["top"]) * grid.ch / grid.cw)))

    def draw(self, target, area, item, now):
        grid = self.painter.grid
        px = grid.cw
        target.fill(PAPER, area)
        spot = pygame.Rect(area.x, area.y + item["top"]*grid.ch, area.w, item["rows"]*grid.ch)
        size = area.w // px, area.h // grid.ch
        _, _, w, h, y, bright, _ = self.sign(item, size)
        s, *lit = self.grounds(item, size)
        p = Pixels(w, h)
        p.s.blit(s, (0, 0))
        if lit:
            lit, k = lit[0], item["fire"][2]
            lit.set_alpha(round(255 * k * (1 + .1*math.sin(now*7) + .07*math.sin(now*11.3))))
            p.s.blit(lit, (0, 0))
        moving(p, item["patch"], item["look"], y, now, bright)
        target.blit(pygame.transform.scale(p.s, (w*px, h*px)), spot, (0, 0, *spot.size))
