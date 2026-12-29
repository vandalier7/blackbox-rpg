"""Cross Assault. Six short trail frames on the battle clock, two held body poses."""
from bisect import bisect_right
import math

import pygame

from . import attacks, wield


def twins_cross(p):
    wield.thinblade(p.front, 15, 7, "down")
    wield.thinblade(p.front, 15, 11, "up")
    return "low", 0, 0


def steps(skill, normal, tilt):
    return (attacks.Step("hit", twins_cross, .27*attacks.SPEED-skill.final_stop, land=0.),
            attacks.Step("recover", attacks.twins_land, .11*attacks.SPEED))


class Trails:
    # The X stays on the contact point even when the target starts moving.
    ends = (.05, .10, .14, .18, .22, .27)

    def __init__(self, now, start, end, tilt, left):
        self.start = now
        self.x, self.y = end
        dx = start[0]-self.x
        dy = (start[1]-self.y)/.8
        self.length = max(24., math.hypot(dx, dy))
        if dx or dy:
            self.c, self.s = -dx/math.hypot(dx, dy), dy/math.hypot(dx, dy)
        else:
            self.c = math.cos(math.radians(tilt))*(-1 if left else 1)
            self.s = math.sin(math.radians(tilt))
        self.frame = -1

    def draw(self, d, now, x0, y0, px):
        n = bisect_right(self.ends, now-self.start)
        if n == len(self.ends):
            return
        if n != self.frame:
            self.frame = n
            image = self.render(n)
            self.box = image.get_bounding_rect()
            self.sprite = image.subsurface(self.box)
        x = x0+round(self.x*px)+(self.box.x-self.center)*px
        y = y0+round(self.y*px)+(self.box.y-self.center-7)*px
        d.blit(pygame.transform.scale_by(self.sprite, px), (x, y))

    def render(self, n):
        self.center = center = math.ceil(self.length)+32
        image = pygame.Surface((2*center, 2*center), pygame.SRCALPHA)

        # The original drawing spans 72 pixels before contact and 16 beyond.
        # Shorten only the trailing side when starting in melee range.
        def project(u, v):
            along = (u-103)*(self.length/72 if u < 103 else 1)
            return (center+round(self.c*along+self.s*v),
                    center+round(-.8*self.s*along+self.c*v))

        # Use the same two-color taper as basic swings. The two paths
        # meet at the target, then continue past it to form the X.
        for sign, start in ((-1, 23), (1, 41)):
            def spots(q, full):
                u = start + (119-start)*q
                y = sign*(u-103)*(u-start)*.01
                y += 6*max(0., (103-u)/(103-start))
                for k in range(round(8*full)+1):
                    yield k/8, project(u, y+sign*k/2)

            elapsed = self.ends[n] if not n else self.ends[n-1]+.025
            for pos, color in attacks.swath(elapsed, spots, .05, .22, .05).items():
                image.set_at(pos, color)
        return image
