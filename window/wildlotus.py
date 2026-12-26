"""A Lotus that belongs to nobody, seen from the ground: the house of
homeware.flower(), low enough for a cutscene's stage. Nobody is home: no
light in the windows, no smoke, moss up the walls."""

import math

from .homeware import BARK, MOSS, MUSHROOM, ROPE, THATCH, WOOD, Spot, petal
from .land import dim, mix

WIDE, TALL = 92, 50
MID, FOOT = 46, 38                           # the middle of the house, and the front of its floor
WALL, HIGH, EAVES = 18, 17, 24               # half as wide as the wall is, how high, half the roof
DEEP, PALE = (196, 78, 142), (224, 112, 168)


def round_foot(d, r=WALL, bulge=3):
    """The lowest row of something round, d pixels from its middle."""
    return FOOT - bulge + round(bulge*math.sqrt(max(0, 1 - (d/(r+.5))**2)))


def petals(s, rows):
    for x0, y0, x1, y1, wide, color, bend in rows:
        for side in (-1, 1) if x1 else (1,):
            petal(s, MID + side*x0, FOOT+y0, MID + side*x1, FOOT+y1, wide, color, bend=bend)


def wall(s):
    for d in range(-WALL, WALL+1):           # an old mushroom's stem: grooves, stains, moss below
        foot = round_foot(d)
        groove, moss = s.rng.choice((.8, .92, 1, 1, 1.06)), s.rng.randint(1, 7)
        for j in range(HIGH+5):
            k = (.72 + .34*(d/WALL + 1)/2) * groove
            s.put(MID+d, foot-j, s.rough(dim(MOSS, .8) if j < moss else dim(MUSHROOM, k), .06))


def window(s, d, r):
    x, y = MID+d, round_foot(d) - 9
    for i in range(-r-1, r+2):
        for j in range(-r-1, r+2):
            q = math.hypot(i, j)
            if q <= r+.4:
                s.put(x+i, y+j, s.rough(BARK, .16) if q > r-.8 else mix((58, 50, 70), (92, 88, 108), max(0, (-i-j)/(2*r))))


def door(s, middle=6):
    for d in range(-5, 6):
        foot = round_foot(middle+d)
        tall = round(14*math.sqrt(1 - abs(d/5.7)**3))
        for j in range(tall+1):
            rim = j >= tall-1 or abs(d) == 5
            strap = j in (4, 10)
            s.put(MID+middle+d, foot-j, s.rough(dim(BARK, .9) if rim else dim(ROPE, .72) if strap else
                                                dim(WOOD, .58 if d in (-2, 1) else .82), .12))
    s.put(MID+middle+3, round_foot(middle+3)-7, (236, 196, 110))


def roof(s, high=15):
    eaves = FOOT-HIGH-3
    for j in range(high+4):
        k = min(1, j/high)
        reach = round(1 + (EAVES-1)*k**.8)
        for d in range(-reach, reach+1):
            if j > high + 3*math.sqrt(1 - (d/(EAVES+.5))**2) - 1:
                continue                     # (it is round there too)
            u, v = d/EAVES, j/high
            moss = math.sin(u*5.1 + 1.3)*math.cos(v*4.3 + .8) + .5*math.sin(u*9 + v*7) + .55*(v-.6) > .22
            c = MOSS if moss else THATCH if int(d/(k+.15)/2.6) % 2 else dim(THATCH, .78)
            s.put(MID+d, eaves-high+j, s.rough(dim(c, .78 + .3*(u+1)/2 + .06*(1-v)), .14))
    for j in range(3):                       # a tuft on the very top
        s.put(MID + (j == 0), eaves-high-1-j, s.rough(MOSS, .16))
        s.put(MID-1, eaves-high-1+min(j, 1), s.rough(MOSS, .16))
    for d in range(-EAVES+1, EAVES):         # straw and moss hang from the edge, no two the same
        low = eaves + round(3*math.sqrt(1 - (d/(EAVES+.5))**2)) - 1
        for j in range(s.rng.choice((0, 1, 1, 2, 2, 4))):
            s.put(MID+d, low+j, s.rough(MOSS if d % 5 else THATCH, .14))
    for d, j in ((-15, 11), (-6, 6), (2, 13), (9, 8), (17, 14)):                  # blossoms
        for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            s.put(MID+d+a, eaves-high+j+b, (240, 140, 188))
        s.put(MID+d, eaves-high+j, (255, 226, 140))


def picture():
    s = Spot("wild lotus", (WIDE, TALL), (MID, FOOT))
    for x in range(-37, 38):                 # its leaves on the ground
        for y in range(round(5*math.sqrt(1 - (x/38)**2)) + 1):
            s.put(MID+x, FOOT+5+y, s.rough(dim((62, 116, 70), .85 if (x+y) % 7 else 1.1), .07))
    petals(s, ((12, -4, 34, -22, 6, DEEP, 1.2), (14, -2, 41, -14, 6, DEEP, 1.)))  # behind the house
    for x in range(-25, 26):                 # the floor
        for y in range(-3, 4):
            q = math.hypot(x/25, y/3.6)
            if q <= 1:
                s.put(MID+x, FOOT-1+y, s.rough((226, 178, 86) if q > .8 else (150, 134, 78), .12))
    for x in range(-24, 25):                 # the heart of the flower: nothing shows through between the petals
        for y in range(3, 7):
            s.put(MID+x, FOOT+y, s.rough(dim(DEEP, .55), .08))
    wall(s)
    window(s, -9, 4)
    door(s)
    for k in range(8):                       # a vine up the wall
        for j in range(2):
            s.put(MID+15 + (k+j) % 2, round_foot(15)-k*2-j, (78, 126, 70))
    roof(s)
    petals(s, ((22, 3, 44, -4, 5.5, DEEP, 1.4), (17, 5, 37, 5, 4.5, PALE, -.6), (8, 6, 23, 9, 4, PALE, -1.), (0, 4, 0, 10, 4.5, PALE, 0)))
    return s.p.s
