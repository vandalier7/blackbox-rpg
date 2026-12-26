"""What hits leave behind on the battlefield: flying earth, dust and cracks.

They have a layer and a clock of their own. An attack only starts them
(burst); after that they fall, bounce, roll and settle by themselves, long
after its white flashes are gone, and the next hit kicks around whatever still
lies there.

The game's thread calls burst(), the window's thread draws. Everything is
counted in art pixels from the corner of the stage; a height goes up from the
floor a piece belongs to. That floor is its place in depth: a piece whose floor
is above somebody's feet is behind them, one below their feet is in front.
"""
import math
import random

import pygame

EARTH = (146, 110, 78), (104, 76, 58), (186, 156, 112)
DUST = (212, 198, 174), (178, 160, 136), (140, 122, 104)          # light from above
CRACK = (22, 18, 22)
FADE = .5                                    # seconds a piece takes to fade, once it has lain there
DEPTHS = -6, -5, -4, -3, -2, -1, 0, 1, 2, 3    # how far behind (or in front of) the hit a piece comes down
FALL, TICK = 310, 1/120                      # pixels per second squared; seconds
HOLES = [random.Random(5).random() for _ in range(1024)]           # in what order a cloud gets thin


class Bit:
    def __init__(self, x, y, vx, vy, floor, size, color, rest):
        self.x, self.y, self.vx, self.vy, self.floor = x, y, vx, vy, floor
        self.depth = floor
        self.size, self.color, self.rest, self.lain, self.reach = size, color, rest, 0., size+1         # how long it lies, and has lain

    def gone(self):
        return self.lain >= self.rest+FADE

    def move(self, dt):
        if self.y == 0 and self.vy == 0 and abs(self.vx) < 7:
            self.lain += dt
        self.x += self.vx*dt
        if self.y > 0 or self.vy > 0:
            self.vy -= FALL*dt
            self.y += self.vy*dt
            if self.y <= 0:                  # it bounces, lower every time, and then rolls
                self.y, self.vx = 0, self.vx*.62
                self.vy = -self.vy*.45 if self.vy < -34 else 0
        else:
            self.vx *= math.exp(-5*dt)

    def draw(self, o, left, top):
        seen = round(255*min(1, max(0, 1-(self.lain-self.rest)/FADE)))
        o.fill((*self.color, seen), (round(self.x)-left, round(self.floor-self.y)-self.size+1-top, self.size, self.size))


class Cloud:
    def __init__(self, x, y, vx, vy, floor, size, life, seed):
        self.x, self.y, self.vx, self.vy, self.floor = x, y, vx, vy, floor
        self.depth = floor
        self.size, self.life, self.seed, self.age = size, life, seed, 0.
        self.reach = size*1.3+2

    def gone(self):
        return self.age >= self.life

    def move(self, dt):
        self.age += dt
        self.x += self.vx*dt
        self.y += self.vy*dt
        self.vx *= math.exp(-4.2*dt)
        self.vy += (4-self.vy)*min(1, 3*dt)  # (it only just rises)

    def draw(self, o, left, top):
        q = self.age/self.life
        r = self.size*(.55 + .75*math.sqrt(q))
        thin = max(0, (q-.45)/.55)
        n, seen = math.ceil(r), round(175*(1-q)**.6)
        for a in range(-n, n+1):
            for b in range(-n, n+1):
                d = (a*a + b*b*1.7)/(r*r)    # (flatter than wide)
                if d < 1 and HOLES[(a*31+b*57+self.seed*13) % 1024]*(1.25-d*.6) > thin:
                    j = round(self.floor-self.y+b)
                    if j <= self.floor+1:
                        o.set_at((round(self.x+a)-left, j-top), (*DUST[0 if b < -r*.25 else 1 if b < r*.3 else 2], seen))


class Crack:
    y, depth = 0, -math.inf                  # (it is in the ground: everyone stands on it)
    ROWS = 0, 0, 1, 1, 2, 1, 1, 2, 2, 1, 1, 2, 2, 1

    def __init__(self, x, floor, long, life):
        self.x, self.floor, self.long, self.life, self.age = x, floor, long, life, 0.
        self.reach = long+3

    def gone(self):
        return self.age >= self.life

    def move(self, dt):
        self.age += dt

    def draw(self, o, left, top):
        long = self.long*min(1, self.age/.05)*min(1, (self.life-self.age)/.35)        # (it closes from its ends)
        for way in (-1, 1):
            for i in range(round(long)):
                for j in (0, 1) if i in (3, 7) else (0,):
                    o.set_at((round(self.x+way*i)-left, self.floor+self.ROWS[i % 14]+j-top), CRACK)


class Debris:
    def __init__(self):
        self.coming = []                     # bursts of the game's thread: (when, what)
        self.things, self.now = [], None
        self.count = 0

    def burst(self, when, x, floor, slam=0., earth=0, way=90, spread=50, feet=None, dust=0., much=1.):
        """A hit at (x, floor): slam is how hard the ground takes it, earth how
        many pieces fly, towards `way` degrees. feet, dust: where Clest kicks
        some up, and how much. much: how many of all these pieces there are, 1 for
        all. when: a time that may still be ahead (a freeze)."""
        self.coming.append((when, (x, floor, slam, earth, way, spread, feet, dust, much)))

    def begin(self, x, floor, slam, earth, way, spread, feet, dust, much):
        self.count += 1
        rng = random.Random(self.count*7919)
        reach = 12 + 12*slam + .8*earth
        for thing in self.things:            # what still lies around is kicked away
            far = thing.x-x
            if isinstance(thing, Crack) or abs(far) > reach or abs(thing.floor-floor) > 12:
                continue
            push, side = 1-abs(far)/reach, 1 if far >= 0 else -1
            if isinstance(thing, Bit):
                thing.vx += side*(20+70*push)*rng.uniform(.6, 1.2)
                thing.vy, thing.y = max(thing.vy, 0) + (35+75*push)*rng.uniform(.6, 1.2), max(thing.y, .1)
                thing.lain = 0.
            else:
                thing.vx += side*70*push
                thing.vy += 14*push
        if slam:
            self.things.append(Crack(x, floor, 11*slam, .8+.5*slam))
        earth = math.ceil(earth*much)
        for i in range(earth):
            w = math.radians((90 if slam else way) + (62 if slam else spread)*(2*(i+rng.random())/earth - 1))
            v = (95+30*slam)*rng.uniform(.5, 1.15)
            self.things.append(Bit(x+rng.uniform(-3, 3), 1, v*math.cos(w), max(12, v*math.sin(w)), floor+rng.choice(DEPTHS),
                                   3 if i % 3 == 0 else 2, EARTH[i % 3], rng.uniform(.35, .8)))
        big = .8 + .5*slam
        for i in range(round(earth*.4 + 2*slam*much)):                  # clouds: both ways, or the way of the hit
            side = (-1, 1)[i % 2] if slam or way > 45 else 1
            self.things.append(Cloud(x+side*rng.uniform(0, 4), rng.uniform(.5, 2), side*rng.uniform(18, 75)*big, rng.uniform(2, 22),
                                     floor+rng.choice(DEPTHS[2:-1]), rng.uniform(2., 3.6)*big, rng.uniform(.7, 1.25), rng.randrange(1024)))
        for i in range(math.ceil(1.7*dust*much)):     # and behind her feet
            self.things.append(Cloud(feet-2*i, rng.uniform(.3, 1.5), -rng.uniform(25, 75)*dust, rng.uniform(1, 12),
                                     floor+rng.choice(DEPTHS[2:-1]), rng.uniform(1.8, 3)*(.7+.3*dust), rng.uniform(.6, 1.05), rng.randrange(1024)))

    def move(self, now):
        if self.now is None or now-self.now > .5:
            self.now = now-TICK
        while self.now+TICK <= now:
            self.now += TICK
            for burst in [b for b in list(self.coming) if b[0] <= self.now]:
                self.coming.remove(burst)
                self.begin(*burst[1])
            for thing in self.things:
                thing.move(TICK)
            self.things = [t for t in self.things if not t.gone()]

    def draw(self, target, left, top, px, now, pick=lambda thing: True):
        """(left, top): where the stage's corner is on the target, px: how big
        an art pixel is. pick: which of the pieces, by their depth and x:
        whoever draws the characters goes from the back to the front, and has
        what lies between two of them drawn in between."""
        self.move(now)
        things = sorted(filter(pick, self.things), key=lambda t: (t.depth, isinstance(t, Bit)))
        if not things:
            return
        x0, y0 = (min(math.floor(f(t)) for t in things) for f in (lambda t: t.x-t.reach, lambda t: t.floor-t.y-t.reach))
        x1, y1 = (max(math.ceil(f(t)) for t in things) for f in (lambda t: t.x+t.reach, lambda t: t.floor-t.y+t.reach))
        o = pygame.Surface((x1-x0+1, y1-y0+1), pygame.SRCALPHA)
        for thing in things:
            thing.draw(o, x0, y0)
        target.blit(pygame.transform.scale_by(o, px), (left+x0*px, top+y0*px))
