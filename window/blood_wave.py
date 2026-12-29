"""Blood Price projectiles. The arc, collision and furrow share a ground axis."""
import math
import random

from . import attacks
from .homeware import W, H

POWER = .6
FRAME = .02
FRONT = (34, 47, 59, 71, 82, 93, 103, 112, 120, 127)
SIZE = (1, 1, 1, 1, 1, 1, .98, .95, .83, .70)
SCALE = H/W


class Wave:
    def __init__(self, now, origin, angle, move, attack, strong, melee):
        self.start = now
        self.x, self.y = origin
        self.ax, self.az = math.cos(angle), math.sin(angle)
        self.move, self.attack = move, attack
        self.sweep = move == "great_round"
        self.lift = move == "great_lift"
        self.power = strong*POWER
        self.hit = set(melee)
        self.frame = -1
        self.back = 32
        self.edge = None
        self.skid = []
        self.ink = {}

    def advance(self, now, room, dirt, chip, puff, earth):
        """Advance even across skipped frames. Return true once per new front."""
        n = int((now-self.start)/FRAME+1e-6)
        last = min(n, len(FRONT)-1)
        moved = self.frame < last
        if moved:
            if self.frame >= 0:
                self.back = FRONT[self.frame]+6
            if not self.sweep:
                for i in range(self.frame+1, last+1):
                    self.dig(i, room, dirt, chip, puff, earth)
            self.frame = last
            self.ink = self.arc(last)
        if n >= len(FRONT):
            self.ink.clear()
        if self.skid:
            self.skid = [pixel for pixel in self.skid if pixel[3] > now]
        return moved

    def crosses(self, x, y):
        dx, dz = x-self.x, (y-self.y)/SCALE
        along = dx*self.ax+dz*self.az
        return self.back < along <= FRONT[self.frame]+6 and abs(dx*self.az-dz*self.ax) <= 20

    def arc(self, n):
        ax, az = self.ax, self.az
        size, front = SIZE[n], FRONT[n]
        thickness = (13 if self.sweep else 10)*size
        height = (14 if self.sweep else 25 if self.lift else 30)*size
        middle = (-10 if self.lift else -13)*size

        def spans(q, full):
            angle = (q-.5)*2.68
            depth = (1-math.cos(angle))*(32 if self.sweep else 23)*size
            dy = math.sin(angle)*height*(-1 if self.lift else 1)
            for j in range(round(full*thickness)+1):
                along = front-depth-j
                if self.sweep:
                    # Flat crescent on the projected ground plane.
                    x = self.x+ax*along-az*dy/SCALE
                    y = self.y+az*along*SCALE+ax*dy-8
                else:
                    if middle+dy > 0:  # the bottom of the blade is underground
                        continue
                    x = self.x+ax*along-math.copysign(j*(1-abs(ax)), ax)
                    y = self.y+az*along*SCALE+middle+dy
                yield j/thickness, (round(x), round(y))

        t = (.04 if self.sweep else .045) if n == 0 else .08
        if self.sweep and n == len(FRONT)-1:
            t = .13
        return attacks.swath(t, spans, .10, .12, .09, skip=.38)

    def dig(self, n, room, dirt, chip, puff, earth):
        mid, tall = (10, 25) if self.lift else (13, 30)
        end = round(FRONT[n]-23*SIZE[n]*(1-math.sqrt(1-(mid/tall)**2)))
        start = self.edge if self.edge is not None else end-7
        self.edge = end
        rng = random.Random(991+n)
        ax, az = self.ax, self.az
        for k in range(start+1, end+1):
            x, y = round(self.x+ax*k), round(self.y+az*k*SCALE)
            if not (0 <= (y/H+x/W)/2 < room[0] and 0 <= (y/H-x/W)/2 < room[1]):
                break
            width = rng.choice((1, 1, 2) if self.lift else (1, 2, 2))
            end_time = self.start+n*FRAME+.23+rng.random()*.61
            for v in range(-width, width+1):
                ink = (51, 28, 27) if v == 0 else (169, 116, 69) if v == width else (94, 55, 35)
                self.skid.append((round(x-az*v*1.45), round(y+ax*v), ink, end_time+rng.random()*.14))
            if k%6 == 0:
                dirt.things.append(chip(x, y, -ax*rng.randint(14, 44), -az*rng.randint(14, 44),
                                        rng.randint(36, 88), 2, rng.choice(earth), .32))
                cloud = puff(x, y, -ax*25, -az*25, rng.uniform(2.5, 4.2), .46, rng.randrange(512))
                cloud.vy = 16
                dirt.things.append(cloud)

    def draw_ground(self, d, x0, y0, px):
        for x, y, ink, _ in self.skid:
            d.fill(ink, (x0+x*px, y0+y*px, px, px))

    def draw(self, d, x0, y0, px):
        for (x, y), color in self.ink.items():
            ink = (248, 43, 29) if color == attacks.WHITE else (139, 11, 23)
            d.fill(ink, (x0+x*px, y0+y*px, px, px))
