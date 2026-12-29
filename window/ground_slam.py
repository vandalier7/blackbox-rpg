"""Ground Slam. Damage and debris on contact, then a two-frame stun wave after hitstop."""
import math
import random
from functools import lru_cache

import pygame

from . import attacks, wield

FRAME = .04
HITSTOP = .10
RADIUS = 29.5
GREAT = {0: (36, 0), 60: (17, -20), -60: (17, 20)}
# Where the weapon comes down, from her feet. The Axe and the Hammer are shorter.
CENTER = {"Greatsword": GREAT, "Axe": {**GREAT, 0: (28, 0)}, "Hammer": {**GREAT, 0: (31, 0)}}
CONTACT = attacks.replace(attacks.IMPACTS["great_slam"], slam=0, earth=0, dust=0, cut=(70, 15, 1.4))
BODY = ("back", "back", 3, "dip", "back")


def inside(dx, dy, scale):
    return math.hypot(dx, dy/scale) <= RADIUS + 1e-8


def catch(p):
    wield.greatblade(p.back, 14, 1, 145, 24)
    wield.grip(p, 14, 1)
    wield.grip(p, 17, 3)
    return "back", 0, 0


def pulled_back(p):
    # Drop the tip almost to the ground before the overhead chop.
    wield.greatblade(p.back, -2, 8, 191, 26)
    wield.grip(p, -2, 8)
    wield.grip(p, 1, 7)
    p.back.update(p.over)
    p.over.clear()
    return "back", 0, 0


def sunk(p):
    wield.greatblade(p.back, 17, 12, -9, 23)
    wield.grip(p, 16, 12)
    wield.grip(p, 13, 12)
    return "dip", 5, 0


POSES = (catch, pulled_back, attacks.great_slam, sunk, catch)

# The same with the Axe and the Hammer, a pose each: hand, degrees.
HANDS = {"Axe": ((14, 1, 145), (-2, 8, 191), (18, 7, -15), (17, 9, -21), (14, 1, 145)),
         "Hammer": ((14, 1, 145), (-2, 6, 187), (18, 6, -8), (17, 9, -14), (14, 1, 145))}
LEAN = (0, 0, 6, 5, 0)
HEAD = 12                                # of the Axe, from the hand to what hits the ground
YAW = {60: 60, -60: -52}                 # how the Hammer's block is turned, as in its last combo hit


def swung(p, weapon, x, y, deg):
    """The weapon with both hands on its handle."""
    if weapon == "Axe":
        wield.axehead(p.back, x, y, deg)
    else:
        wield.warhammer(p.back, x, y, deg, 5, 17)
    a = math.radians(deg)
    for distance in (0, 4):
        wield.grip(p, round(x-distance*math.cos(a))-1, round(y+distance*math.sin(a))-1)
    p.back.update(p.over)
    p.over.clear()


@lru_cache(None)
def pose(n, weapon):
    if weapon == "Greatsword":
        return POSES[n]

    def place(p):
        swung(p, weapon, *HANDS[weapon][n])
        return BODY[n], LEAN[n], 0
    return place


@lru_cache(None)
def tip(n, weapon):
    """Where the head of the Axe or the Hammer is in a pose."""
    x, y, deg = HANDS[weapon][n]
    a = math.radians(deg)
    return x+15*math.cos(a), y-15*math.sin(a)


def steps(skill, normal, tilt):
    return sequence(tilt)


@lru_cache(None)
def sequence(tilt, weapon="Greatsword"):
    x, y = CENTER[weapon][tilt]
    tips = ((-8, 2), (-6, -13), (-28, 13), (8+x, 15+y), (8+x, 15+y), (-6, -13))
    if weapon != "Greatsword":
        lifted, low = tip(0, weapon), tip(1, weapon)
        tips = ((15, -2), lifted, low, *tips[3:5], lifted)
    result = []
    for n, (kind, seconds) in enumerate(zip(("prepare", "prepare", "hit", "settle", "recover"),
                                            (.12, .32, .08, .16, .12))):
        fx = ()
        if n != 3:
            trail = attacks.trail(tips[n], tips[n+1], 1 if n == 2 or n == 0 and weapon == "Greatsword" else -1,
                                  13 if n == 2 else 7 if n == 4 else 5, (12, 9), .055, .13, .039)

            def draw(s, x, y, t, aim, paint=trail):
                elapsed = max(0., (t-attacks.EARLY)/attacks.SPEED)
                paint(s, x, y, int(elapsed/FRAME+1e-6)*FRAME+.032, aim)

            fx = (attacks.Effect(draw, .12*attacks.SPEED, True),)
        land = 0. if n == 2 else None
        result.append(attacks.Step(kind, pose(n, weapon), seconds*attacks.SPEED, land, fx))
    return tuple(result)


def recovery(weapon):
    start, end = ((-6, -13), (-8, 2)) if weapon == "Greatsword" else (tip(4, weapon), (15, -2))
    return attacks.Effect(attacks.trail(start, end, -1 if weapon == "Greatsword" else 1, 4, (12, 9), .055, .13, .039),
                          .12*attacks.SPEED, True)


def offset(tilt, n):
    return (3, -4 if tilt > 0 else 4) if n in (2, 3) else (0, 0)


def diagonal(d, cx, cy, px, tilt, left, n, body, weapon, enchant=None):
    p = wield.Pixels()
    dx, dy = offset(tilt, n)
    if n in (2, 3):
        x, y = (13, 4+n-2) if tilt > 0 else (14, 12+n-2)
        i, j = CENTER[weapon][tilt]
        u, v = 8+i-x-dx, 15+j-y-dy
        angle = math.atan2(-v, u)
        if weapon == "Greatsword":
            wield.greatblade(p.back, x, y, math.degrees(angle), round(math.hypot(u, v)))
            for distance in (0, 3):
                wield.grip(p, x-round(distance*math.cos(angle)), y+round(distance*math.sin(angle)))
        elif weapon == "Hammer":         # (a solid block that stands on the ground)
            wield.crushing(p.back, x, y, x+u, y+v-5, YAW[tilt])
            angle = math.atan2(5-v, u)
            for distance in (0, 4):
                wield.grip(p, round(x-distance*math.cos(angle))-1, round(y+distance*math.sin(angle))-1)
        else:                            # (it keeps its length: the head goes to the center)
            far = math.hypot(u, v)-HEAD
            swung(p, weapon, round(x+far*math.cos(angle)), round(y-far*math.sin(angle)), math.degrees(angle))
    else:
        pose(n, weapon)(p)
    # The two hands stay on the same side as the hilt.
    p.back.update(p.over)
    gear = wield.layer(p.back, wield.look(weapon)[1], 36, 32, 28)
    gear.blit(body, (32, 32))
    if enchant:
        gear = enchant(gear, 1)
    d.blit(pygame.transform.scale_by(pygame.transform.flip(gear, left, False), px),
           (cx+((-dx if left else dx)-36)*px, cy+(dy-32)*px))


def erupt(dirt, x, y, feet, left, chip, puff, earth):
    rng = random.Random()
    dirt.begin(x, y, attacks.IMPACTS["great_slam"], left, feet, 1.)
    for k in range(36):
        vx = rng.uniform(-60, 60)
        dirt.things.append(chip(x+rng.uniform(-4, 4), y, vx, rng.uniform(-18, 18),
                                rng.uniform(145, 228), rng.choice((2, 2, 3, 4)), earth[k%3], .24))
    for k in range(19):
        cloud = puff(x+rng.uniform(-5, 5), y, rng.uniform(-65, 65), rng.uniform(-12, 12),
                     rng.uniform(4, 8), rng.uniform(.35, .66), k*13)
        cloud.vy = rng.uniform(85, 205)
        dirt.things.append(cloud)


@lru_cache(8)
def wave(broken, scale, px):
    s = pygame.Surface((72, 72), pygame.SRCALPHA)
    for j in range(12):
        pts = []
        for i in range(29):
            angle = (j+i/28*(.54 if broken else .98)+.02)*math.tau/12
            radius = RADIUS + (3 if broken else 0) + .9*math.sin(9*angle)
            pts.append((round(36+radius*math.cos(angle)), round(36+radius*scale*math.sin(angle))))
        if not broken:
            pygame.draw.lines(s, attacks.BLUE, False, [(x, y+1) for x, y in pts], 3)
        pygame.draw.lines(s, attacks.WHITE, False, pts, 1 if broken else 2)
    return pygame.transform.scale_by(s, px)

