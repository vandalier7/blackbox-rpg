"""Ricochet. The arrow owns its travel and pauses after Clest releases it."""
import math

import pygame

from . import attacks
from .homeware import H, W

HITS = 6
RADIUS = 120  # ground pixels from the previous impact, separate from opening range
PAUSE, DECREMENT, MIN_PAUSE = .200, .020, .080
FLIGHT = attacks.FAST / attacks.SPEED
TRAIL = .51
POWER = .75


def delay(index):
    return max(MIN_PAUSE, PAUSE-DECREMENT*index)


def steps(skill, normal, tilt):
    draw, release, *_ = normal[1]
    return (draw, attacks.Step("hit", release.pose, .09),
            attacks.Step("recover", attacks.bow_land, .09))


def point(mud):
    return round((mud.a-mud.b)*W), round((mud.a+mud.b)*H-7)


class Shot:
    def __init__(self, start, origin, target, attack, hits, reach):
        self.start, self.origin, self.head = start, origin, origin
        self.target, self.attack = target, attack
        self.hits, self.reach = hits, reach
        self.seen, self.segments = [], []
        self.done = False

    def pick(self, alive):
        x, y = self.origin
        def distance(mud):
            i, j = point(mud)
            return math.hypot(i-x, (j-y)*W/H)

        last = self.seen[-1]
        choices = (m for m in alive if m is not last and distance(m) <= self.reach)
        return min(choices, key=lambda m: (m in self.seen, distance(m)), default=None)

    def advance(self, now, alive):
        """Return each contact once, keeping the flight clock independent of frame rounding."""
        if self.done or now < self.start:
            return None
        if self.target not in alive:
            self.target = self.pick(alive) if self.seen else None
            if self.target is None:
                self.done = True
                return None
        end = point(self.target)
        t = min(1., (now-self.start)/FLIGHT)
        self.head = tuple(round(x+(y-x)*round(t*5)/5) for x, y in zip(self.origin, end))
        if t < 1.:
            return None
        self.segments.append((self.origin, end, now))
        self.seen.append(self.target)
        return self.target

    def bounce(self, alive):
        self.origin = self.head
        self.target = self.pick(alive) if len(self.seen) < self.hits else None
        self.done = self.target is None
        self.start += FLIGHT+delay(len(self.seen)-1)

    def expired(self, now):
        return self.done and (not self.segments or now-self.segments[-1][2] >= TRAIL)

    def draw(self, d, x0, y0, px, now):
        o = pygame.Surface((d.get_width()//px+2, d.get_height()//px+2), pygame.SRCALPHA)
        def xy(p):
            return x0//px+p[0], y0//px+p[1]

        for p, q, when in self.segments:
            age = now-when
            if age > TRAIL:
                continue
            u = max(0, (age-.28)/.23)
            origin = tuple(round(x+(y-x)*u) for x, y in zip(p, q))
            pygame.draw.line(o, (255,182,52,210 if age < .23 else 138), xy(origin), xy(q))
        if not self.done and now >= self.start and self.origin != self.head:
            p, q = xy(self.origin), xy(self.head)
            pygame.draw.line(o, "#ffbc2e", p, q)
            angle = math.atan2(q[1]-p[1], q[0]-p[0])
            c, s = math.cos(angle), math.sin(angle)

            def at(i, j=0):
                return round(q[0]+i*c-j*s), round(q[1]+i*s+j*c)

            pygame.draw.line(o, "#fff7a8", at(-12), q, 2)
            pygame.draw.polygon(o, "white", [at(2), at(-4,-2), at(-3), at(-4,2)])
            for side in (-1, 1):
                pygame.draw.line(o, "#ffc533", at(-9), at(-13,side*2))
        for _, q, when in self.segments:
            n = int((now-when)/.04)
            if n >= 4:
                continue
            x, y = xy(q)
            size = (6,10,7,4)[n]
            for dx, dy in ((0,-1), (1,0), (0,1), (-1,0)):
                pygame.draw.polygon(o, "white" if n < 2 else "#ffe080",
                                    [(x+dy,y-dx), (x+dx*size,y+dy*size), (x-dy,y+dx)])
            for u in (-1,1):
                for v in (-1,1):
                    o.fill("#ffc136", (x+u*(3+n), y+v*(3+n), 2, 2))
        d.blit(pygame.transform.scale_by(o, px), (x0%px, y0%px))
