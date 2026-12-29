"""Bloodbath: a timed Axe enchantment and one world-anchored hit burst."""
import math
from functools import lru_cache

import pygame

from . import attacks, poses, sword_cast, wield

DURATION = 8.
DRAIN = .02
RISE = (0, 9, 15, 19, 21, 22)
COLORS = ("#ff232a", "#ff4545", "#ff242d", "#ff1721", "#f21123", "#bf1020")
MOTES = ((-5, 4, 4, 0), (-2, 1, 3, 1), (0, 5, 4, 0), (3, 2, 4, 1), (5, 3, 3, 0))


def steps(skill, normal, tilt):
    return poses.of("Axe", cast=True).steps


@lru_cache(48)
def tilted(up, n, px, left):
    pose = poses.of("Axe", cast=True).steps[n].pose
    gear = wield.Pixels()
    who, dx, lift = pose(gear)
    room = attacks.SIDE, attacks.TOP, attacks.LOW
    colors = wield.look("Axe")[1]
    out = wield.layer(gear.back, colors, *room)
    hands = wield.layer(gear.over, colors, *room)
    if up:
        out.blit(hands, (0, 0))
    body = sword_cast.rear_body(who) if up else attacks.body(who)
    out.blit(body, (attacks.SIDE-4, attacks.TOP-lift))
    if not up:
        out.blit(hands, (0, 0))
    out.scroll(dx, 0)
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


class Bloodbath:
    def __init__(self):
        self.until = 0.
        self.start = -1.
        self.seed = 0

    def active(self, weapon, now):
        return weapon == "Axe" and now < self.until

    def burst(self, now, x, y):
        # Replace the last burst, even on a multi-target swing.
        self.start, self.x, self.y = now, x, y
        self.seed = self.seed % 3 + 1

    def draw(self, d, x0, y0, px, now, front):
        frame = int((now-self.start+1e-8)/.08)
        if frame >= 7 or not self.seed:
            return
        x, y = x0+round(self.x*px), y0+round(self.y*px)
        for n, (u, v, rate, delay) in enumerate(MOTES):
            j = frame-delay
            if not 0 <= j < len(RISE) or front != (j == 0 or j >= 3):
                continue
            dx = u*(-1 if self.seed == 2 else 1)+round(math.sin(n*3+self.seed+j*.8))
            dy = -v-round(RISE[j]*rate/4)
            size = 2 if j < 4 and (n+self.seed)%3 else 1
            box = pygame.Rect(x+dx*px, y+dy*px, size*px, size*px)
            glow = (62, 0, 3) if j < 4 else (31, 0, 1)
            for pad, light in ((2, (21, 0, 0)), (1, glow)):
                d.fill(light, box.inflate(2*pad*px, 2*pad*px), special_flags=pygame.BLEND_RGB_ADD)
            d.fill(COLORS[j], box)
