"""Free walking on tilted tiles (the Lotus home). Positions are in tiles: a runs
to the lower right, b to the lower left. No drawing in here.

A diagonal (two arrows) follows the lines of the tiles, since on the floor it
is exactly one of its sides.

What stands in the way is a Box or a Round; they say where they end, and the
walker's BODY keeps its distance."""
import heapq
import math
from collections import namedtuple

SPEED = 3.2                     # tiles a second
START, STOP = .09, .07          # seconds to full speed, and to stand still
BODY = .3                       # how much floor a person takes around the middle
STEP = .55                      # tiles from one footfall to the next
NEAR = .2                       # how close to a thing a person gets


class Box(namedtuple("Box", "a0 a1 b0 b1")):
    def hits(self, a, b, near=NEAR):
        return self.a0-near < a < self.a1+near and self.b0-near < b < self.b1+near

    def nearest(self, a, b):
        """The spot of it that is closest to (a, b)."""
        return min(self.a1, max(self.a0, a)), min(self.b1, max(self.b0, b))


class Round(namedtuple("Round", "a b r")):
    def hits(self, a, b, near=NEAR):
        return math.hypot(a-self.a, b-self.b) < self.r+near

    def nearest(self, a, b):
        d = math.hypot(a-self.a, b-self.b)
        k = min(1, self.r/d) if d else 0
        return self.a + (a-self.a)*k, self.b + (b-self.b)*k

    def beside(self, a, b, near=NEAR):
        """(a, b), or where it is pushed out to."""
        d = math.hypot(a-self.a, b-self.b)
        k = (self.r+near+.001)/d if d else 0
        return (a, b) if not 0 < d < self.r+near else (self.a + (a-self.a)*k, self.b + (b-self.b)*k)


class Flower(Round):
    """The Lotus outside: round, with a way up to the hut's door at the
    lower right. HUT: how far from the middle the wall is; LANE: half the
    way's width."""
    HUT, LANE = 1.42, .5

    def lane(self, a, b, wide=0.):
        return a > self.a and abs(b-self.b) <= self.LANE+wide

    def hits(self, a, b, near=NEAR):
        if self.lane(a, b, .001):
            return a < self.a+self.HUT-.001
        return super().hits(a, b, near)

    def beside(self, a, b, near=NEAR):
        if self.lane(a, b, .12) and super().hits(a, b, near):
            return max(a, self.a+self.HUT), min(self.b+self.LANE, max(self.b-self.LANE, b))
        return super().beside(a, b, near)

    def height(self, a, b):
        """How far up the petals somebody stands, 0 to 1."""
        return min(1, max(0, (self.a+self.r-a)/.7)) if self.lane(a, b, .01) else 0


def blocked(a, b, room, solids):
    return (any(s.hits(a, b) for s in solids) or
            not (BODY <= a <= room[0]-BODY and BODY <= b <= room[1]-BODY))


def clear(p, q, room, solids):
    """Whether nothing stands on the straight line from p to q."""
    n = max(1, math.ceil(math.dist(p, q)/.1))
    return not any(s.hits(p[0] + (q[0]-p[0])*i/n, p[1] + (q[1]-p[1])*i/n, NEAR+.03) for i in range(1, n) for s in solids)


def way(start, end, room, solids, grid=.25):
    """Spots to walk to one after the other, from start to end and around
    whatever stands between them."""
    if clear(start, end, room, solids):
        return [end]
    first = round(start[0]/grid), round(start[1]/grid)
    goal = min(((i, j) for i in range(round(room[0]/grid)) for j in range(round(room[1]/grid))
                if not any(s.hits(i*grid, j*grid, NEAR+.03) for s in solids)),
               key=lambda p: math.dist((p[0]*grid, p[1]*grid), end))
    came, line = {first: None}, [(0, 0, first)]
    while line:
        _, gone, at = heapq.heappop(line)
        if at == goal:
            break
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                to = at[0]+i, at[1]+j
                a, b = to[0]*grid, to[1]*grid
                if (to in came or not (BODY <= a <= room[0]-BODY and BODY <= b <= room[1]-BODY)
                        or any(s.hits(a, b, NEAR+.03) for s in solids)):
                    continue
                came[to] = at
                far = gone + math.hypot(i, j)
                heapq.heappush(line, (far + math.dist(to, goal), far, to))
    else:
        return [end]                         # (walled in: the best they can do)
    spots, at = [end], goal
    while at is not None:
        spots.append((at[0]*grid, at[1]*grid))
        at = came[at]
    spots.append(start)
    spots.reverse()
    out, i = [], 0
    while i < len(spots)-1:                  # and cut the corners
        i = next((j for j in range(len(spots)-1, i+1, -1) if clear(spots[i], spots[j], room, solids)), i+1)
        out.append(spots[i])
    return out


class Walker:
    def __init__(self, name, a, b, left=False):
        self.name, self.a, self.b, self.left = name, a, b, left
        self.va = self.vb = 0.
        self.facing = (0., 1.) if left else (1., 0.)     # the last way they went
        self.walked = 0.                         # for the bobbing
        self.goal, self.rest = None, 1.          # where to stroll, or the pause before
        self.z, self.pose = 0., None             # how high up, and how they sit (together.py)
        self.shown = 1.                          # less than 1: they fade, on their way through a door
        self.squish = 0                          # rows of them that a hand presses down

    @property
    def moving(self):
        return math.hypot(self.va, self.vb) > .25

    def lift(self):
        """How far a step is off the ground, 0 to 1."""
        return abs(math.sin(math.pi * self.walked/STEP)) if self.moving else 0.

    def move(self, dt, right, down, room, others=(), speed=SPEED, solids=()):
        """One frame. right, down: the way on the screen, -1 to 1 each."""
        a, b = right + down, down - right
        far = math.hypot(a, b)
        if far:
            self.facing = a/far, b/far
        a, b = (a/far*speed, b/far*speed) if far else (0., 0.)
        k = min(1, dt/(START if far else STOP))
        self.va += (a-self.va)*k
        self.vb += (b-self.vb)*k
        if right:
            self.left = right < 0
        if not far and math.hypot(self.va, self.vb) < .05:
            self.va = self.vb = 0.
        gone = self.push(dt, room, solids, others)
        self.walked = self.walked + gone if self.moving else 0.
        return gone

    def push(self, dt, room, solids=(), others=()):
        """Go on at their speed as far as they can. Returns how far that was."""
        was = self.a, self.b
        # one way at a time, so that they slide along whatever stops them
        self.a = min(room[0]-BODY, max(BODY, self.a + self.va*dt))
        if any(isinstance(s, Box) and s.hits(self.a, self.b) for s in solids):
            self.a = was[0]
        self.b = min(room[1]-BODY, max(BODY, self.b + self.vb*dt))
        if any(isinstance(s, Box) and s.hits(self.a, self.b) for s in solids):
            self.b = was[1]
        for s in solids:
            if isinstance(s, Round):
                self.a, self.b = s.beside(self.a, self.b)
        if (self.a, self.b) != was and self.stuck(room, solids):
            self.a, self.b = was                 # (pushed from one thing into the next)
        for other in others:
            self.around(other, room, solids)
        return math.hypot(self.a-was[0], self.b-was[1])

    def stuck(self, room, solids):
        return blocked(self.a, self.b, room, solids)

    def around(self, other, room, solids=()):
        """Nobody walks through anybody: step aside, along the other one."""
        was = self.a, self.b
        da, db = self.a-other.a, self.b-other.b
        d = math.hypot(da, db)
        near = BODY*2
        if d >= near:
            return
        if d < .001:
            da, db, d = 1., 0., 1.
        self.a = min(room[0]-BODY, max(BODY, other.a + da/d*near))
        self.b = min(room[1]-BODY, max(BODY, other.b + db/d*near))
        if solids and self.stuck(room, solids):  # no room to step aside: squeeze past
            self.a, self.b = was

    def stroll(self, dt, rng, room, others=(), solids=()):
        """What the one you don't play does: stand a while, then wander off."""
        if self.goal is None:
            self.rest -= dt
            self.move(dt, 0, 0, room, others, solids=solids)
            if self.rest <= 0:
                for _ in range(20):
                    self.goal = [rng.uniform(BODY, side-BODY) for side in room]
                    if not any(s.hits(*self.goal) for s in solids):
                        break
                self.rest = 4.                   # give up on a goal after this long
            return
        da, db = self.goal[0]-self.a, self.goal[1]-self.b
        self.rest -= dt
        if math.hypot(da, db) < .15 or self.rest <= 0:
            self.goal, self.rest = None, rng.uniform(1.5, 4)
            return
        if self.move(dt, (da-db)/2, (da+db)/2, room, others, SPEED*.55, solids) < SPEED*.1*dt:
            self.rest -= 8*dt                    # something is in the way
