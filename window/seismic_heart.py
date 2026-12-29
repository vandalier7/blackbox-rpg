"""Seismic Heart. A Hammer enchantment that leaves delayed ground impacts."""
import math
import random
from functools import lru_cache
from types import SimpleNamespace

import pygame

from . import attacks, fault_line, home_run, sword_cast, wield
from .homeware import W, H

DURATION = 8.
DELAY = .45
CLUSTERS = (
    ((-11,2,15,-4), (3,-7,23,2), (10,6,17,4)),
    ((-10,5,15,-4), (-5,-6,23,2), (13,1,17,4)),
    ((-13,-3,15,-4), (8,-6,23,2), (5,7,17,4)),
    ((-24,-3,21,-6), (-12,8,33,-4), (1,-11,40,3), (14,5,27,6), (25,-5,20,5)),
)


def hold(p):
    wield.warhammer(p.front, 18, 3, 90, 12, 15)
    wield.grip(p, 17, 5)
    wield.grip(p, 16, 10)
    return 0, 0, 0


def cock(p):
    wield.warhammer(p.front, 19, 2, 90, 13, 16)
    wield.grip(p, 18, 4)
    wield.grip(p, -3, -2)
    return "low", 0, 0


def strike(p):
    wield.warhammer(p.front, 19, 2, 90, 13, 16)
    wield.grip(p, 18, 5)
    wield.grip(p, 15, -7)
    return 3, 0, 0


def spark(o, x, y, t, aim):
    f = int(t/.06)
    if f > 3:
        return
    for i, j in ((-1,-1), (0,-1), (1,0), (1,-1), (-1,0)):
        k = 3+f*3
        pygame.draw.line(o, "#fff6bd" if f < 2 else "#ff9039", (x+15+i*k, y-8+j*k),
                         (x+15+i*(k+4-f), y-8+j*(k+4-f)), 2 if f == 0 else 1)


def steps(skill, normal, tilt):
    arc = attacks.trail((-3,-2), (16,-7), 1, 5, (8,5))
    return (attacks.Step("prepare", hold, .17), attacks.Step("prepare", cock, .29),
            attacks.Step("hit", strike, .24, None, (attacks.Effect(arc, .15), attacks.Effect(spark, .25))),
            attacks.Step("recover", hold, .14))


@lru_cache(48)
def tilted(up, n, px, left):
    gear = wield.Pixels()
    who, _, _ = (hold, cock, strike, hold)[n](gear)
    colors = wield.look("Hammer")[1]
    room = attacks.SIDE, attacks.TOP, attacks.LOW
    tool = wield.layer(gear.front, colors, *room)
    tool.blit(wield.layer(gear.over, colors, *room), (0, 0))
    body = sword_cast.rear_body("dip" if n == 1 else who) if up else attacks.body(who)
    out = pygame.Surface(tool.get_size(), pygame.SRCALPHA)
    layers = ((tool, (-3, -2 if up else 2)), (body, (attacks.SIDE-4, attacks.TOP)))
    for layer, pos in layers if up else reversed(layers):
        out.blit(layer, pos)
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def hot(sprite, px, beat):
    o = pygame.transform.scale(sprite, (sprite.get_width()//px, sprite.get_height()//px))
    mask = pygame.mask.Mask(o.get_size())
    colors = dict(zip((wield.STEEL[k] for k in "mldg"),
                      ("#ef8a39" if beat else "#e77a30", "#ffdd93", "#973f22", "#ffc15b")))
    for key in colors:
        mask.draw(pygame.mask.from_threshold(o, key, (1,1,1,255)), (0,0))
    for rect in mask.get_bounding_rects():
        if rect.w < 5 or rect.h < 5:
            continue
        for x in range(rect.left, rect.right):
            for y in range(rect.top, rect.bottom):
                key = o.get_at((x,y))[:3]
                if mask.get_at((x,y)) and key in colors:
                    o.set_at((x,y), colors[key])
    return pygame.transform.scale_by(o, px)


class Pulse:
    def __init__(self, now, x, y, damage, nth, attack):
        self.start, self.x, self.y = now, x, y
        self.damage, self.attack = round(damage*.5), attack
        self.big, self.done = nth == 3, False
        self.radius = 32 if self.big else 17
        angle = (.21, -.18, .13, -.16)[nth]
        dx, dy = math.cos(angle)*self.radius, math.sin(angle)*self.radius*H/W

        def tile(i, j):
            return (j/H+i/W)/2, (j/H-i/W)/2

        drive = SimpleNamespace(start=tile(x-dx, y-dy), delta=tile(2*dx, 2*dy))
        self.scar = home_run.Skid(drive, now)
        self.scar.pixels = [(i, j, c, DELAY+(end-.48)*.52) for i,j,c,end in self.scar.pixels]
        self.rocks = CLUSTERS[nth]

    def erupt(self, dirt, chip, puff, earth):
        self.done = True
        for i, j, height, tip in self.rocks:
            dirt.things.append(fault_line.Rock(round(self.x+i), round(self.y+j), height, tip))
        rng = random.Random(118)
        for k in range(15 if self.big else 7):
            x = self.x+rng.uniform(-.7,.7)*self.radius
            y = self.y+rng.uniform(-3,3)
            lateral = rng.uniform(-20,20)
            speed = rng.uniform(75,155) if self.big else rng.uniform(46,95)
            dirt.things.append(chip(x, y, (x-self.x)*1.8, lateral, speed,
                                    rng.choice((3,4,5) if self.big else (3,4)), rng.choice(earth), .25))
            if k%2 == 0:
                cloud = puff(x, y, (x-self.x)*2, 0, 4.5 if self.big else 3, .45, k*61)
                cloud.vy = 40 if self.big else 19
                dirt.things.append(cloud)
