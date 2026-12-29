"""Fault Line grows in world space, independent of Clest after impact."""
import math
import random

import pygame

from .homeware import W, H

DELAY = 2.
DAMAGE = 39
SCALE = H/W
STEPS = (4, 13, 15, 15, 23, 29, 30, 43, 46, 46, 55, 58, 66, 66, 74, 81, 83, 83, 89, 92, 96)
BENDS = (0, 7, -4, -10, 4, -1, 10, 6, -6, 3, -11, -7, 6, -2, 9, 0, -4)
SHAKES = ((0,0), (.3,-.9), (-.8,.6), (.55,0), (-.4,-1), (.7,.6), (-.8,0), (0,.7), (.5,-.6), (-.4,.3),
          (.8,.95), (-.8,-.8), (.5,.6), (0,0), (-.3,.9), (.6,-1), (-.7,.2), (0,.7), (.5,-.5), (-.6,.4))


class Line:
    def __init__(self, x, y, angle, now, room):
        self.x, self.y = x, y
        self.u, self.v = math.cos(angle), math.sin(angle)
        self.start, self.release = now, now+DELAY
        self.burst = False
        self.pixels, self.pillars = {}, []
        rng = random.Random(24)

        def inside(i, j):
            return 0 <= (j/H+i/W)/2 < room[0] and 0 <= (j/H-i/W)/2 < room[1]

        def put(i, j, color, k):
            if inside(i, j):
                self.pixels[round(i), round(j)] = color, k, rng.uniform(.22, 1.02)

        def point(k, side):
            return x+self.u*k-self.v*side, y+SCALE*(self.v*k+self.u*side)

        # Clip the centerline first so even a short crack takes the full delay.
        self.length = 0
        for k in range(STEPS[-1]+1):
            if not inside(*point(k, 0)):
                break
            self.length = k
        last = x, y
        for k in range(self.length+1):
            base, rem = divmod(k, 6)
            a = BENDS[base] if not rem else BENDS[base]+(BENDS[base+1]-BENDS[base])*rem/6
            i, j = point(k, a)
            width = rng.choice((1, 1, 1, 2))
            if k in (12, 23, 35, 49, 60, 72, 86):
                for h in range(1, rng.randint(8, 15)):
                    side = math.copysign(h*.72 if h < 6 else 4-(h-6)*.46, a)
                    xx, yy = point(k+h*.72, a+side/SCALE)
                    put(xx, yy, (40,24,26), k)
                    if h < 5:
                        put(xx, yy+1, (161,110,67), k)
            if k%12 == 6:
                for h in range(1, rng.randint(6, 12)):
                    xx, yy = point(k-h*.68, a+(-1 if k%24 == 6 else 1)*h*.66/SCALE)
                    put(xx, yy, (51,32,32), k)
            if k:
                for n in range(1, 5):
                    xx, yy = last[0]+(i-last[0])*n/5, last[1]+(j-last[1])*n/5
                    put(xx, yy, (30,17,21), k)
                    put(xx, yy+1, (76,44,32), k)
            last = i, j
            for b in range(-width, width+2):
                color = (201,151,89) if b > width else (31,18,26) if abs(b) < width else (95,55,37)
                put(i-self.v*b, j+self.u*b, color, k)
            if k%9 == 2 and inside(i, j):
                side = (-6, 11, -11, 6, -10, 10, -9, 9, -11, 7, -7)[len(self.pillars)]
                xx, yy = point(k, side+.38*a)
                if not inside(xx, yy):
                    xx, yy = i, j
                self.pillars.append((round(xx), round(yy), rng.randint(14, 30), rng.randint(-5, 5)))

    def contains(self, x, y):
        a, b = x-self.x, (y-self.y)/SCALE
        return -10 <= a*self.u+b*self.v <= self.length+10 and abs(a*self.v-b*self.u) <= 15

    def shake(self, now):
        age = now-self.start
        if .12 < age < DELAY and not self.burst:
            return SHAKES[int(age*20)%len(SHAKES)]

    def erupt(self, dirt, chip, puff, earth):
        self.burst = True
        rng = random.Random(189)
        for x, y, height, tip in self.pillars:
            dirt.things.append(Rock(x, y, height, tip))
            for _ in range(3):
                dirt.things.append(chip(x, y, rng.uniform(-42,42), rng.uniform(-32,32), rng.uniform(66,144),
                                        rng.choice((2,3)), rng.choice(earth), .35))
            cloud = puff(x, y, rng.uniform(-22,22), rng.uniform(-30,30), 4, .75, rng.randrange(512))
            cloud.vy = 25
            dirt.things.append(cloud)

    def draw(self, d, x0, y0, px, now):
        t = now-self.release
        index = min(len(STEPS)-1, int((now-self.start)*10+1e-6))
        end = STEPS[index]*self.length/STEPS[-1]
        for (x, y), (color, k, life) in self.pixels.items():
            if k <= end and t < life:
                d.fill(color, (x0+x*px, y0+y*px, px, px))


class Rock:
    """One solid block. Only the soil mask changes how much is visible."""
    DROP = (.35, 0, 0, .28, .67, .9)

    def __init__(self, x, y, height, tip):
        self.x, self.depth, self.floor = x, y, y
        self.height, self.tip = height, tip
        self.age = self.y = 0.
        self.reach = max(20, height+5)

    def move(self, dt):
        self.age += dt

    def gone(self):
        return self.age >= .36

    def draw(self, o, left, top):
        n = min(5, int(self.age/.06))
        x, base = self.x-left, self.floor-top
        h = round(self.height*.85)
        w = min(11, 7+self.height//10)
        rng = random.Random(self.x*179+self.floor*31)
        rim = [rng.choice((-1, 0, 0, 1, 2)) for _ in range(w+2)]
        drop = round(h*self.DROP[n])
        sprite = pygame.Surface((33, h+7), pygame.SRCALPHA)
        a = 16+round(self.tip*.55)
        b = h+5
        l, r = a-w+1, a+w-1
        corner = a+rng.choice((-2, 0, 2))
        cut = rng.choice((1, 2, 3))
        cap = [(l,5), (a-2,1), (r-cut,3), (r,3+cut), (corner,9), (l+2,7)]

        def face(color, pts):
            pygame.draw.polygon(sprite, color, pts)
            pygame.draw.lines(sprite, (56,34,33), True, pts)

        face((154,95,60), [(l,5), (corner,9), (16+corner-a,b), (16-w,b), (l,8)])
        face((94,56,43), [(corner,9), (r,3+cut), (16+w,b), (16+corner-a,b)])
        pygame.draw.polygon(sprite, (124,73,48), [(l+2,8), (l+4,9), (16-w+5,b), (16-w+2,b)])
        pygame.draw.line(sprite, (202,139,81), (l+1,7), (17-w,b-2))
        face((201,146,88), cap)
        pygame.draw.lines(sprite, (255,235,182) if n == 0 else (237,187,116), False,
                          [(l+1,5), (a-2,2), (r-cut-1,4)])
        pygame.draw.polygon(sprite, (127,79,52), [(r-cut,4), (r-1,3+cut), (r-cut-2,6)])
        for k, dy in enumerate(rim):
            dx = 2*k-w-2
            edge = base+dy
            if 0 < k < w+1:
                o.fill((54,32,27), (x+dx, edge-1, 2, 3))
            count = h+2+dy-drop
            if count > 0:
                o.blit(sprite, (x+dx, base-h-2+drop), (16+dx, 0, 2, count))
            if k in (0, w+1) or rng.random() < .22:
                continue
            size = rng.choice((2, 3, 4))
            xx, yy = x+dx, edge+rng.choice((-1, 0, 1))
            o.fill((74,43,32), (xx, yy, size, 2))
            o.fill((146,91,56), (xx, yy-1, size-1, 2))
            o.fill((203,149,88), (xx, yy-1, 1, 1))
        for side in (-1, 1):
            for b in range(2):
                xx = x+side*(rng.randint(3,5)+(0,3,5,6,7,8)[n]+b*2)
                yy = base+rng.randint(-1,1)-(1,4,2,0,1,0)[n]*(b+1)
                o.fill((76,46,35), (xx, yy, 3, 2))
                o.fill((181,120,72), (xx, yy, 2, 1))
