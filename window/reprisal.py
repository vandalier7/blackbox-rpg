"""Greatsword and Axe Reprisal. Two shoulder poses, a quick pull, then the low hold."""
import math
from functools import lru_cache

import pygame

from . import attacks, wield

REACH = 40
MAX_DAMAGE = 80


def damage(base, hp, maximum):
    return base + (MAX_DAMAGE-base)*min(1., max(0., 2*(1-hp/maximum)))


def inside(axis, dx, dy, scale):
    # Angles are on the ground plane. Reach uses the same pixels as melee seek.
    return math.hypot(dx, dy) <= REACH and dx*math.cos(axis) + dy/scale*math.sin(axis) >= -1e-8


# Grip, degrees, visible length. The left facings mirror the finished layers.
BLADES = {
    0: ((12, 9, 158, 23), (12, 6, 155, 25), (-1, 8, 179, 26), (-2, 9, 193, 26),
        (17, 8, 3, 25), (-2, 11, 187, 25), (9, 9, 170, 22)),
    60: ((12, 9, 158, 23), (12, 6, 155, 25), (-1, 9, 201, 25), (-2, 11, 217, 26),
         (15, 4, 53, 24), (-1, 13, 230, 26), (9, 9, 170, 22)),
    -60: ((12, 9, 158, 23), (12, 6, 155, 25), (-1, 5, 129, 25), (-2, 7, 147, 26),
          (16, 12, -49, 22), (-2, 9, 139, 26), (9, 9, 170, 22)),
}
BODY = ("back", "back", "back", "back", 3, "dip", "back")
DURATION = (.12, .24, .08, .56, .08, .28, .12)
CUT, FOLLOW = 4, 5


def offset(tilt, n):
    dx = 5 if n == CUT else 4 if n == FOLLOW else 0
    return dx, -int(tilt/60)*dx


def tip(tilt, n, axe):
    x, y, angle, length = BLADES[tilt][n]
    dx, dy = offset(tilt, n)
    a = math.radians(angle)
    if axe:
        # Track the outer corner of the cutting edge instead of the shaft.
        return round(x+dx+15*math.cos(a)+6*math.sin(a)), round(y+dy-15*math.sin(a)+6*math.cos(a))
    return round(x+dx+length*math.cos(a)), round(y+dy-length*math.sin(a))


@lru_cache(None)
def held(tilt, n, axe):
    p = wield.Pixels()
    x, y, angle, length = BLADES[tilt][n]
    if axe:
        wield.axehead(p.back, x, y, angle)
    else:
        wield.greatblade(p.back, x, y, angle, length)
    a = math.radians(angle)
    for distance in (0, 4 if axe else 3):
        wield.grip(p, x-(n in (CUT, FOLLOW))-round(distance*math.cos(a)),
                   y+round(distance*math.sin(a)))
    # Both hands travel on the blade's side of the body, including the pullback.
    p.back.update(p.over)
    return p.back


@lru_cache(None)
def pose(tilt, n, axe):
    def place(p):
        layer = p.front if n == FOLLOW else p.back
        layer.update(held(tilt, n, axe))
        dx, dy = offset(tilt, n)
        return BODY[n], dx, -dy
    return place


def diagonal(d, x, y, px, tilt, left, n, body, weapon, enchant=None):
    axe = weapon == "Axe"
    dx, dy = offset(tilt, n)
    blade = wield.layer(held(tilt, n, axe), wield.look(weapon)[1], 36, 32, 28)
    # The follow-through crosses the near side, hands and blade together.
    if n == FOLLOW:
        front = blade
        blade = pygame.Surface(front.get_size(), pygame.SRCALPHA)
        blade.blit(body, (32, 32))
        blade.blit(front, (0, 0))
    else:
        blade.blit(body, (32, 32))
    if enchant:
        blade = enchant(blade, 1)
    d.blit(pygame.transform.scale_by(pygame.transform.flip(blade, left, False), px),
           (x+((-dx if left else dx)-36)*px, y+(dy-32)*px))


def gleam(tilt, axe):
    def draw(s, x, y, t, aim):
        frame = int(max(0, t-attacks.EARLY)/attacks.SPEED/.04 + 1e-6)
        if frame >= 8:
            return
        n = 2 if frame < 2 else 3
        i, j, angle, _ = BLADES[tilt][n]
        a = math.radians(angle)
        along = (6, 10, 13, 17, 20, 21, 21, 21)[frame]
        if axe:
            along = (9, 10, 11, 12, 13, 14, 14, 14)[frame]
            i, j = i+4*math.sin(a), j+4*math.cos(a)
        cx, cy = round(i+along*math.cos(a)), round(j-along*math.sin(a))
        for (u, v), key in held(tilt, n, axe).items():
            if key in ("l", "m", "d"):
                distance = abs(u-cx+(v-cy)*.65)
                if distance < 2.5 and frame < 7:
                    s.set_at((x+u, y+v), attacks.WHITE if distance < 1.45 else (191, 230, 255))
        if frame >= 3:
            u, v = x+cx, y+cy-1
            r = (2, 4, 6, 3, 1)[frame-3]
            for k in range(-r, r+1):
                color = attacks.WHITE if abs(k) < r else (185, 220, 252)
                s.set_at((u, v+k), color)
                s.set_at((u+round(k*.7), v), color)
            if r >= 4:
                pygame.draw.rect(s, attacks.WHITE, (u-1, v-1, 3, 3))
    return attacks.Effect(draw, .32*attacks.SPEED)


def sweep(tilt, near, axe):
    start, strike, end = (tip(tilt, i, axe) for i in (3, CUT, FOLLOW))

    # The tip goes out on the far side and returns on the near side.
    # Each pair of cubic controls follows the ground projection for its facing.
    controls_by_tilt = {
        0: ((-26, -4), (43, -9), (52, 24), (-16, 28)),
        60: ((-38, -10), (5, -37), (62, -5), (23, 43)),
        -60: ((5, -20), (49, 5), (6, 48), (-29, 18)),
    }[tilt]
    outbound, returning = controls_by_tilt[:2], controls_by_tilt[2:]

    def draw(s, x, y, t, aim):
        def points(q, full):
            if q < .5:
                u, a, b, controls = 2*q, start, strike, outbound
            else:
                u, a, b, controls = 2*q-1, strike, end, returning
            v = 1-u
            i, j = (v**3*l + 3*v*v*u*c + 3*v*u*u*d + u**3*h
                    for l, c, d, h in zip(a, *controls, b))
            if (j > 10 if tilt else q >= .5) != near:
                return
            for k in range(round(24*full)+1):
                r = k/24
                yield r, (round(x+i-(i-10)*.39*r), round(y+j-(j-10)*(.39 if tilt else .78)*r))
        elapsed = (t-attacks.EARLY)/attacks.SPEED+.025
        for xy, color in attacks.swath(elapsed, points, .065, .17, .135).items():
            s.set_at(xy, color)
    return attacks.Effect(draw, .24*attacks.SPEED, not near)


def steps(skill, normal, tilt):
    return sequence(tilt)


@lru_cache(None)
def sequence(tilt, axe=False):
    result = []
    for n, seconds in enumerate(DURATION):
        if n == CUT:
            fx = (sweep(tilt, False, axe), sweep(tilt, True, axe))
        elif n == FOLLOW:
            fx = ()
        else:
            start = tip(tilt, n-1, axe) if n else ((21, -4) if axe else (-8, 2))
            turn = 1 if n < 2 or (tilt < 0 and n == 2) or (n == 6 and tilt >= 0) else -1
            if axe:
                end = tip(tilt, n, axe)
                cross = (start[0]-8)*(end[1]-8) - (start[1]-8)*(end[0]-8)
                turn = 1 if cross >= 0 else -1
            arc = attacks.trail(start, tip(tilt, n, axe), turn, 5, (8, 8), .025, .08, .03)
            fx = (attacks.Effect(arc, .08*attacks.SPEED, True),)
            if n == 2:
                fx += (gleam(tilt, axe),)
        what = "prepare" if n < CUT else "hit" if n == CUT else "settle" if n == FOLLOW else "recover"
        result.append(attacks.Step(what, pose(tilt, n, axe), seconds*attacks.SPEED,
                                   .04*attacks.SPEED if n == CUT else None, fx))
    return tuple(result)
