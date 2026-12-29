"""Home Run. Freeze the blow, drag one footprint, then tear up the line."""
import math
import random
from dataclasses import replace

from .homeware import W, H

DISTANCE = 114
LINE_DAMAGE = 24
STOP = .34
# Held frames measured from contact, including the pause at either end.
SLIDE = ((.11, .19), (.14, .47), (.17, .81), (.20, .96), (.23, 1.))


def steps(skill, normal, tilt):
    wind, swing, through, land = normal[1]
    return replace(wind, long=.465), swing, through, land


class Drive:
    def __init__(self, me, target, others, room, radius, now):
        self.target = target
        self.age = 0.
        self.start = target.a, target.b
        da, db = target.a-me.a, target.b-me.b
        length = math.hypot(da, db)
        if not length:
            da, db = (-1, 1) if me.left else (1, -1)
            length = math.sqrt(2)
        # Work in tile space to keep the line straight even at a meadow edge.
        da, db = da/length, db/length
        unit = math.sqrt(2)*W
        reach = DISTANCE/unit if now >= target.swordfall_until else 0.
        for p, v, edge in zip(self.start, (da, db), room):
            if v:
                reach = min(reach, ((edge-radius if v > 0 else radius)-p)/v)
        crowd = [m for m in others if m is not target]
        # Cross footprints freely. If the landing is occupied, back up to
        # first contact with that body, which also takes the line hit.
        spans = []
        for mud in crowd:
            a, b = mud.a-target.a, mud.b-target.b
            along, off = a*da+b*db, abs(a*db-b*da)
            if along > 0 and off <= 2*radius:
                half = math.sqrt((2*radius)**2-off**2)
                spans.append((along-half, along+half, mud))
        for near, far, _ in sorted(spans, key=lambda span: span[0], reverse=True):
            if near < reach < far:
                reach = near
        reach = max(0., reach)
        self.delta = da*reach, db*reach
        self.victims = [target]
        if reach:
            self.victims.extend(m for near, _, m in spans if near <= reach+1e-8)
        target.pin(now, 0.)
        target.thrown = None
        target.settle()

    def advance(self, dt):
        self.age += dt
        progress = max((q for t, q in SLIDE if self.age >= t), default=0.)
        self.target.a, self.target.b = (p+v*progress for p, v in zip(self.start, self.delta))
        return self.age >= STOP


class Skid:
    """Opaque clumps of turf disappear independently, revealing the actual yard."""
    def __init__(self, drive, now, dirt=None, chip=None, puff=None, earth=None):
        self.when = now
        a, b = drive.start
        da, db = drive.delta
        x, y = (a-b)*W, (a+b)*H
        dx, dz = (da-db)*W, (da+db)*W
        length = math.hypot(dx, dz)
        self.pixels = []
        if length < 1:
            return
        u, v = dx/length, dz/length
        rng = random.Random(87)
        pixels = {}
        for i in range(round(length)+1):
            cx, cy = x+i*u, y+i*v*H/W
            if i%2 == 0:
                width = rng.randint(3, 6)
                patch = [rng.random() for _ in range(7)]
            for j in range(-width, width+1):
                px, py = round(cx-j*v), round(cy+j*u*H/W)
                ink = (65,42,35) if abs(j)<2 else (115,72,48)
                if j == width and rng.random()<.7:
                    ink = (180,129,72)
                pixels[px, py] = ink, .48+.9*(.75*patch[(j+6)//2]+.25*rng.random())
            if dirt is not None and i%6 == 0:
                for _ in range(2):
                    side = rng.uniform(-55,55)
                    dirt.things.append(chip(cx, cy, 44*u-side*v, 44*v+side*u,
                                            rng.uniform(32,92), 2, rng.choice(earth), rng.uniform(.3,.65)))
                cloud = puff(cx, cy, 36*u, 36*v, rng.uniform(3,5), .85, rng.randrange(512))
                cloud.vy = rng.uniform(10,24)
                dirt.things.append(cloud)
        self.pixels = [(i,j,c,end) for (i,j),(c,end) in pixels.items()]

    def draw(self, d, x0, y0, px, now):
        age = now-self.when
        if age >= 1.38:
            return False
        for x, y, ink, end in self.pixels:
            if age < end:
                d.fill(ink, (x0+x*px, y0+y*px, px, px))
        return True
