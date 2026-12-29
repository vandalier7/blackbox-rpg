"""Blindside. Clest has six facings, but the fan follows the exact target bearing."""
import math
import random

import pygame

from . import attacks, wield

HALF_ANGLE = math.radians(52)
DURATION = 3.
MISS = .5
TIP = {60: (9, -6), 0: (14, 2), -60: (9, 9)}
ENDS = {60: ((11, -29), (18, -24)), 0: ((12, -26), (21, -24)), -60: ((17, -16), (23, -11))}
FLING = {60: ((11, -4), (17, -1)), 0: ((15, 0), (20, 4)), -60: ((17, 6), (21, 10))}


def steps(skill, normal, tilt):
    return (attacks.Step("prepare", attacks.twins_down, .09*attacks.SPEED),
            attacks.Step("hit", attacks.twins_up, .27*attacks.SPEED, land=.18*attacks.SPEED),
            attacks.Step("recover", attacks.twins_land, .13*attacks.SPEED))


def tip(origin, tilt, left):
    x, y = TIP[tilt]
    return origin[0]+(-x if left else x), origin[1]+y


def direction(dx, dy, scale):
    return math.atan2(dy/scale, dx)


def inside(axis, dx, dy, scale, reach):
    # Project the ground plane back to a circle for the angle test.
    angle = direction(dx, dy, scale)
    return math.hypot(dx, dy) <= reach+1e-9 and math.cos(angle-axis) >= math.cos(HALF_ANGLE)-1e-9


def scatter(dirt, x, y, axis, chip, puff, earth):
    rng = random.Random()  # Particles must not consume combat rolls.
    for i in range(45):
        angle = axis + HALF_ANGLE*(2*(i % 12)/11-1) + rng.uniform(-.05, .05)
        speed = rng.uniform(210, 265)*(1-.24*(i//12))
        dust = puff(x, y, speed*math.cos(angle), speed*math.sin(angle),
                    rng.uniform(3, 5.6), rng.uniform(.54, .86), rng.randrange(800))
        dust.vy = rng.uniform(21, 45)
        dirt.things.append(dust)
    for _ in range(32):
        angle = axis + rng.uniform(-HALF_ANGLE, HALF_ANGLE)
        speed = rng.uniform(58, 130)
        dirt.things.append(chip(x, y, speed*math.cos(angle), speed*math.sin(angle),
                                rng.uniform(35, 99), rng.choice((2, 2, 3)), rng.choice(earth), .24))


def draw(d, x, y, px, tilt, left, n, elapsed, body):
    # Draw the right-facing keyframe on the native grid before mirroring it.
    s = pygame.Surface((80, 80), pygame.SRCALPHA)
    tx, ty = TIP[tilt]
    pair = {}
    if n == 0:
        s.blit(body, (30, 38), (0, 13, 28, 3))
        for row, src in enumerate((2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15)):
            lean = (6, 6, 6, 5, 5, 5, 4, 4, 3, 2, 1, 0)[row]
            s.blit(body, (28+(lean//2 if tilt else lean), 29+row), (0, src, 28, 1))
        for u in (tx-4, tx):
            wield.rows(pair, u+8, ty+10, "ff.", "ff.", "341", ".1.", ".1.", ".2.")
    else:
        s.blit(body, (28, 25))
        for u, v in FLING[tilt]:
            wield.thinblade(pair, u, v, "up")
    s.blit(wield.layer(pair, wield.look("Dual Blades")[1], 32, 25, 39), (0, 0))
    if n == 0:
        arc = attacks.trail((tx+2, ty-13), (tx+1, ty), 1, 3, (tx-5, ty-6))
        arc(s, 40, 40, .054 if elapsed < .05 else .143, None)
    elif elapsed < .13:
        for j, end in enumerate(ENDS[tilt]):
            arc = attacks.trail((tx-3+4*j, ty), end, -1, 3+j, (1, -8))
            arc(s, 40, 40, .058 if elapsed < .07 else .13, None)
    if left:
        s = pygame.transform.flip(s, True, False)
    d.blit(pygame.transform.scale_by(s, px), (x-(39 if left else 40)*px, y-40*px))


def blind_icon(d, x, y, px):
    """A crossed-out eye above the victim."""
    for j, row in enumerate(("......x", ".ooooX.", "o..X..o", ".oXooo.", "x......")):
        for i, mark in enumerate(row):
            if mark != ".":
                color = (255, 215, 112) if mark != "o" else (49, 32, 25)
                d.fill(color, (x+(i-3)*px, y+(j-22)*px, px, px))
