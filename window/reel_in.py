"""Reel In (Axe): it is thrown into somebody, she pulls herself to it by the
shaft and rams them, then rips it out. Three held poses, no frames between."""
import math
from functools import lru_cache

import pygame

from . import attacks, wield

REACH = 80                      # art pixels
DAMAGE = 8, 8, 20               # stuck, rammed, ripped out
THROW, RAM, RIP, RECOVER = .36, .30, .32, .12       # real seconds, the freezes included
STOPS = .05, .08, .10
SHAKES = (1.4, .8), (2.4, .4), (2., 2.2)
GAP = {0: (23, 0), 60: (15, -17), -60: (19, 15)}        # from her to them as she rams
HOLD = THROW+RAM+.1             # they are stuck on it at most so long
ANGLE = {0: 18, 60: 65, -60: -80}       # of the shaft, its head in the middle of their body
HANDS = {0: (0, 5), 60: (-5, -1), -60: (-2, 3)}         # along it, as she rams
FROM = {0: (-9, -13), 60: (-9, -8), -60: (13, -13)}     # where the axe was before, from her feet

# Up and down. With the axe: as in realtime.AXE_KEYS. Without it: her body, how
# far it leans that way, and her hands.
KEYS = {60: dict(reel_rip=(-3, 20, 226, 1, "low", -4, 4), reel_rest=(15, 9, 90, 1, "dip", -1, 1)),
        -60: dict(reel_rip=(-3, -1, 142, 1, "low", -4, -5), reel_rest=(16, 11, 90, 1, "dip", -1, -1))}
BARE = {60: dict(reel_throw=(3, 3, -4, (18, -1), (2, 11)), reel_ram=(3, 3, -4)),
        -60: dict(reel_throw=(3, 3, 4, (19, 14), (2, 10)), reel_ram=(3, 3, 4))}


def reel_throw(p):
    """Her arm flung out after it."""
    attacks.grip(p, 19, 7)
    attacks.grip(p, -2, 11)
    return 3, 5, 0


def reel_ram(p):
    """The shoulder first. The axe and her hands on it are in stuck()."""
    return 3, 6, 0


def reel_rip(p):
    """Out of them, up and over her shoulder."""
    attacks.axehead(p.back, 3, 0, 150, 1, 4)
    attacks.grip(p, 2, -1)
    attacks.grip(p, -2, -3)
    return "low", -7, 0


def reel_rest(p):
    """Upright again, not in them a second time."""
    attacks.axehead(p.back, 15, 11, 90)
    attacks.grip(p, 14, 10)
    return "dip", -2, 0


# Bitten into, a dull push, torn up and back. No cracks: nothing hits the ground.
attacks.IMPACTS.update(
    reel_throw=attacks.replace(attacks.IMPACTS["axe_chop"], slam=0, earth=2),
    reel_ram=attacks.Impact(earth=6, sparks=3, way=15, at=(4, 9), dust=1.2),
    reel_rip=attacks.replace(attacks.IMPACTS["axe_rip"], slam=0, way=80, dust=.6))


def steps(skill, normal, tilt):
    s = attacks.SPEED
    x, y = GAP[tilt]
    end = (-18, -9)
    if tilt:
        i, j, deg, *_ = KEYS[tilt]["reel_rip"]
        a = math.radians(deg)
        end = i+15*math.cos(a)+5*math.sin(a), j-15*math.sin(a)+5*math.cos(a)
    rip = attacks.trail((8+x-(not tilt and 2), 8+y), end, -1, 8, (8, 8), .06, .13, .02)
    return (attacks.Step("hit", reel_throw, (THROW-STOPS[0])*s, land=0.),
            attacks.Step("hit", reel_ram, (RAM-STOPS[1])*s, land=0.),
            attacks.Step("hit", reel_rip, (RIP-STOPS[2])*s, land=0., fx=(attacks.Effect(rip, .2, tilt > 0),)),
            attacks.Step("recover", reel_rest, RECOVER*s))


@lru_cache(None)
def stuck(rammed, tilt):
    """The axe around the middle of whom it is in, its edge inside of them.
    rammed: with both her hands on it."""
    p = wield.Pixels()
    a = math.radians(ANGLE[tilt])
    x, y = -round(11.5*math.cos(a)), round(11.5*math.sin(a))
    wield.axehead(p.back, x, y, ANGLE[tilt])
    p.back = {at: key for at, key in p.back.items() if key != "l"}
    colors = wield.look("Axe")[1]
    out = wield.layer(p.back, colors, 32, 32, 16)
    if rammed:
        for along in HANDS[tilt]:
            attacks.grip(p, x+round(along*math.cos(a))-1, y-round(along*math.sin(a))-1)
        out.blit(wield.layer(p.over, colors, 32, 32, 16), (0, 0))
    return out


def draw(d, x, y, px, rammed, tilt, left, glow=None):
    """(x, y): the feet of whom it is in."""
    s = stuck(rammed, tilt)
    if glow is not None:
        s = glow(s, 1)
    s = pygame.transform.flip(s, left, False)
    d.blit(pygame.transform.scale_by(s, px), (x-(s.get_width()-32 if left else 32)*px, y-(32+7)*px))


def flight(far, low, tilt):
    """The way it took, in a wide arc past her and into them."""
    x0, y0 = FROM[tilt]
    x1, y1 = far, low-9
    long = max(1, math.hypot(x1-x0, y1-y0))
    high = 10+.2*long
    u, v = ((y1-y0)/long, -(x1-x0)/long) if tilt else (0, -1)       # the side it swings out to

    def draw(o, x, y, t, aim):
        def spots(q, full):
            i, j = x0+(x1-x0)*q+u*4*high*q*(1-q), y0+(y1-y0)*q+v*4*high*q*(1-q)
            di, dj = x1-x0+u*4*high*(1-2*q), y1-y0+v*4*high*(1-2*q)
            n = math.hypot(di, dj)
            for k in range(round(16*full)+1):       # (half pixels, inwards)
                yield k/16, (round(x+8+i-dj/n*k/2), round(y+15+j+di/n*k/2))
        for spot, color in attacks.swath(t, spots, .13, .2, .01).items():
            o.set_at(spot, color)
    return attacks.Effect(draw, .34, tilt > 0)
