"""Aftermath, a Spear skill. Time stops and the spear's
point is dragged through the ground all around her. When time goes on, everybody
in the circle is hit at once and the dust and dirt race around it."""
import math
import random
from functools import lru_cache

import pygame

from . import attacks, poses, wield

RADIUS = 40                     # of the circle the point draws, in art pixels
REACH = 48                      # who is hit
FLAT = .5                       # how flat the ground looks
# SPIN: the spear turns over her head first (.6 was good), 0 leaves that out.
SPIN, SET, HALF, STILL, HIT, RECOVER = 0, .16, .05, .34, .42, .2       # real seconds
RACE = .13                      # how long the dirt needs for the whole circle
SPOTS = 44
SHAKE = (2.6, 2.6)
# Where the point is, in degrees around her: 0 ahead, 90 away from us.
# One picture on the way round, no more: the arc shows the rest.
WAY = (30, -165, -345)
FIRST = 1 if SPIN else 0        # the step in which the point goes into the ground
WHOOSH = {0, 2} if SPIN else {1}         # the steps with that sound
FORCE = attacks.replace(attacks.IMPACTS["spear_stab"], slam=0, earth=2, sparks=7, way=80, dust=0, cut=(-24, 17, 1.6))


def ground(deg, far=RADIUS):
    """From the corner of her picture."""
    a = math.radians(deg)
    return 8+far*math.cos(a), 15-FLAT*far*math.sin(a)


def drag(p):
    """(draw() has the real ones.)"""
    wield.pike(p.back, 16, 10, -9, 15, 15)
    return "dip", 0, 0


def done(p):
    """The spear upright again: it is over."""
    wield.pike(p.back, 17, 5, 90, 12, 10)
    wield.grip(p, 16, 4)
    wield.grip(p, 16, 9)
    return "back", 0, 0


def sweep(start, end, near):
    """The edge of the circle between two poses, the half on our side or the other."""
    def draw(o, x, y, t, aim):
        def spots(q, full):
            deg = start+(end-start)*q
            if (math.sin(math.radians(deg)) < 0) != near:
                return
            for k in range(round(11*full)+1):
                i, j = ground(deg, RADIUS+3-k/2)
                yield k/11, (round(x+i), round(y+j))
        for spot, color in attacks.swath(t, spots, .06, .13, .03).items():
            o.set_at(spot, color)
    return attacks.Effect(draw, .2, not near)


def steps(skill, normal, tilt):
    return sequence()


@lru_cache(None)
def sequence():
    Step, Effect = attacks.Step, attacks.Effect
    # (from over her head, or from how she carries it)
    down = Effect(attacks.trail((-6, -8) if SPIN else (17, -10), ground(WAY[0]), 1, 7, (9, 4) if SPIN else (13, 9)), .2)
    result = [Step("settle", drag, SET, fx=(down,))]
    if SPIN:
        result.insert(0, Step("raise", poses.spear_over, SPIN, fx=(Effect(poses.rotor(SPIN+attacks.EARLY), SPIN),)))
    for start, end in zip(WAY, WAY[1:]):
        result.append(Step("settle", drag, STILL if end == WAY[-1] else HALF,
                           fx=(sweep(start, end, True), sweep(start, end, False))))
    up = Effect(attacks.trail(ground(WAY[-1]), (17, -13), -1, 7, (13, 6)), .2)
    return (*result, Step("hit", done, HIT*attacks.SPEED, 0., (up,)),
            Step("recover", done, RECOVER*attacks.SPEED))


def angle(n):
    """Of the point in her n-th step, None if the spear is not on the ground."""
    return WAY[n-FIRST] if FIRST <= n < FIRST+len(WAY) else None


def body(n):
    """How she stands then: whether she looks away from us, whether turned around."""
    a = math.radians(angle(n))
    return math.sin(a) > .6, math.cos(a) < -.2


@lru_cache(None)
def spear(deg):
    p = wield.Pixels()
    a = math.radians(deg)
    x, y = 8+9*math.cos(a), 13-6*math.sin(a) if math.sin(a) > 0 else 13-2*math.sin(a)      # (below her face)
    i, j = ground(deg)
    u, v = i-x, j-y
    long = math.hypot(u, v)
    turn = math.degrees(math.atan2(-v, u))
    wield.pike(p.back, round(x), round(y), turn, max(2, long-7), 3)
    for k in (0, 3+2*abs(math.cos(a))):
        wield.grip(p, round(x+k*u/long)-1, round(y+k*v/long)-1)
    colors = wield.look("Spear")[1]
    return wield.layer(p.back, colors, 48, 32, 32), wield.layer(p.over, colors, 48, 32, 32)


def draw(d, cx, cy, px, n, left, her, enchant=None):
    """cx, cy: the corner of her picture. her: her body, already turned."""
    a = math.radians(angle(n))
    shaft, hands = spear(angle(n))
    out = pygame.Surface(shaft.get_size(), pygame.SRCALPHA)
    lean = round(2*math.cos(a)), 0
    if math.sin(a) > .2:
        out.blit(shaft, (0, 0))
        out.blit(hands, (0, 0))
        out.blit(her, (44+lean[0], 32))
    else:
        out.blit(her, (44+lean[0], 32))
        out.blit(shaft, (0, 0))
        out.blit(hands, (0, 0))
    if enchant:
        out = enchant(out, 1)
    d.blit(pygame.transform.scale_by(pygame.transform.flip(out, left, False), px), (cx-48*px, cy-32*px))


class Wake:
    """What the point left on the ground: a scratch, and then all the dirt at once."""
    def __init__(self, x, y, left):
        self.x, self.y, self.way = x, y, -1 if left else 1
        self.upto, self.burst, self.thrown = WAY[0], None, 0
        self.rng = random.Random()

    def at(self, deg, far=RADIUS):
        i, j = ground(deg, far)
        return self.x+self.way*(i-8), self.y+j-15

    def run(self, now, dirt, chip, puff, earth):
        """The dirt of the circle, in the order the point went."""
        if self.burst is None:
            return
        rng = self.rng
        while self.thrown < SPOTS and now >= self.burst+RACE*self.thrown/SPOTS:
            q = self.thrown/SPOTS
            self.thrown += 1
            deg = WAY[0]+(WAY[-1]-WAY[0])*q
            x, y = self.at(deg)
            a = math.radians(deg)
            # outward, and along with the point
            out, on = rng.uniform(8, 42), rng.uniform(25, 70)
            vx = self.way*(out*math.cos(a)+on*math.sin(a))
            vz = -out*math.sin(a)+on*math.cos(a)
            for _ in range(2):
                dirt.things.append(chip(x+rng.uniform(-2, 2), y, vx*rng.uniform(.5, 1.2), vz*rng.uniform(.5, 1.2),
                                        rng.uniform(55, 150), rng.choice((2, 2, 3)), rng.choice(earth), rng.uniform(.3, .6)))
            cloud = puff(x, y, vx*.6, vz*.6, rng.uniform(3, 5.4), rng.uniform(.34, .6), rng.randrange(512))
            cloud.vy = rng.uniform(20, 75)
            dirt.things.append(cloud)

    def draw(self, d, x0, y0, px, now):
        """The scratch. Returns whether there is still something to come."""
        fade = 0 if self.burst is None else (now-self.burst)/.9
        if fade >= 1:
            return False
        s = pygame.Surface(((2*RADIUS+8)*px, (RADIUS+8)*px), pygame.SRCALPHA)
        for deg in range(round(self.upto), WAY[0]+1, 1):
            if fade and (deg*37) % 100 < fade*100:
                continue
            i, j = self.at(deg)
            u, v = round(i-self.x)+RADIUS+4, round(j-self.y)+RADIUS//2+4
            s.fill((38, 26, 30), (u*px, v*px, px, px))
            s.fill((150, 118, 88), (u*px, (v+1)*px, px, px))
        d.blit(s, (x0+(round(self.x)-RADIUS-4)*px, y0+(round(self.y)-RADIUS//2-4)*px))
        return True
