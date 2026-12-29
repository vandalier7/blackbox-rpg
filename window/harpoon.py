"""Harpoon, a Spear skill: thrown through somebody, then she pulls them to her
with a jerk of her arm (no rope, the owner), grabs the shaft while it is still
in them and rips it out. Whoever cannot be hooked (Mud.hookable()) keeps
standing, and the spear tears out of them and comes back alone. As far as the Bow (realtime.SHOT)."""
import math
from functools import lru_cache

import pygame

from . import attacks, wield

DAMAGE = 10, 8, 18              # through them, pulled in, ripped out
WINDUP, THROW, HAUL, RIP, RECOVER = .24, .34, .32, .3, .14        # real seconds, the freezes included
STOPS = .06, .04, .08
SHAKES = (2., .5), (1.6, .5), (2.4, 1.6)
FLY, BACK = .13, .1             # how long they are on their way to her, or the spear alone
GAP = {0: (25, 0), 60: (14, -18), -60: (14, 18)}        # where they land, from her feet
HELD = {0: 0, 60: 52, -60: -52}  # the angle of the spear as she grabs it there
HOLD = THROW+HAUL+.1
UP = 7                          # the middle of their body, over their feet

# tilt -> (body, how far it leans that way, her hands)
THROWN = {0: (3, 5, 0, (19, 6), (-2, 11)), 60: (3, 3, -4, (18, -1), (2, 11)), -60: (3, 3, 4, (19, 14), (2, 10))}
# (one arm torn back, that is all she needs)
HAULED = {0: ("low", -7, 0, (-4, 8), (14, 12)), 60: ("low", -3, 4, (-2, 13), (15, 6)), -60: ("low", -3, -4, (-4, 4), (14, 12))}
# (her hands are on the shaft: spear())
GRABBED = {0: ("low", 3, 0), 60: ("low", 2, -2), -60: ("low", 1, 0)}


def harpoon_throw(p):
    """(draw() has her in all directions.)"""
    who, dx, _, *hands = THROWN[0]
    for hand in hands:
        wield.grip(p, *hand)
    return who, dx, 0


def harpoon_haul(p):
    who, dx, _, *hands = HAULED[0]
    for hand in hands:
        wield.grip(p, *hand)
    return who, dx, 0


attacks.IMPACTS.update(
    harpoon_throw=attacks.replace(attacks.IMPACTS["spear_stab"], slam=0, earth=2, dust=.6, cut=(-20, 17, 1.6)),
    harpoon_haul=attacks.Impact((12, 16, 1.4), earth=3, sparks=3, way=150, at=(5, 9), dust=1.),
    impale_rip=attacks.Impact((150, 22, 1.8), earth=4, sparks=5, way=140, at=(5, 9), dust=.8))


def lob(far, low, tilt):
    """The way it flies, to the middle of them: start, end, height. Level it is from
    her shoulder, up and down from her front hand, clear of her face."""
    (x0, y0), x1, y1 = hand(tilt, 1) if tilt else (4, -12), far, low-UP
    return x0, y0, x1, y1, 1.5      # (nearly straight, the owner)


def angle(far, low, tilt):
    """Of the spear as it hits."""
    x0, y0, x1, y1, high = lob(far, low, tilt)
    return math.degrees(math.atan2(-(y1-y0+4*high), x1-x0))


def flight(far, low, tilt):
    x0, y0, x1, y1, high = lob(far, low, tilt)

    def draw(o, x, y, t, aim):
        def spots(q, full):
            i, j = x0+(x1-x0)*q, y0+(y1-y0)*q-4*high*q*(1-q)
            di, dj = x1-x0, y1-y0-4*high*(1-2*q)
            n = math.hypot(di, dj)
            for k in range(-round(5*full), round(5*full)+1):
                yield abs(k)/5, (round(x+8+i-dj/n*k/2), round(y+15+j+di/n*k/2))
        for spot, color in attacks.swath(t, spots, .1, .16, .01).items():
            o.set_at(spot, color)
    return attacks.Effect(draw, .28, tilt > 0)


def drag(far, low, tilt):
    """What they leave behind on their way to her."""
    (x1, y1), y0 = GAP[tilt], low-UP

    def draw(o, x, y, t, aim):
        def spots(q, full):
            i, j = far+(x1-far)*q, y0+(y1-UP-y0)*q-10*q*(1-q)
            n = max(1, math.hypot(x1-far, y1-low))
            u, v = (x1-far)/n, (y1-low)/n
            for k in range(-round(8*full), round(8*full)+1):
                yield abs(k)/8, (round(x+8+i-v*k/2), round(y+15+j+u*k/2))
        for spot, color in attacks.swath(t, spots, .06, .14, .05).items():
            o.set_at(spot, color)
    return attacks.Effect(draw, .22, True)


def steps(rip, rest):
    """rip, rest: her with the spear as it is out of them, and after that."""
    def build(skill, normal, tilt):
        return sequence(normal[0][0], normal[0][-1], rip, rest, tilt)
    return build


def sequence(load, recover, rip, rest, tilt):
    rate, step = attacks.SPEED, attacks.Step
    x, y = GAP[tilt]
    up = attacks.Effect(attacks.trail((8+x, 8+y), (18, -9), -1, 6, (12, 7)), .18, tilt > 0)
    return (attacks.replace(load, pose=attacks.spear_haul, long=WINDUP*rate, fx=()),
            step("hit", harpoon_throw, THROW*rate-STOPS[0]*rate, 0.),
            step("hit", harpoon_haul, HAUL*rate-STOPS[1]*rate, 0.),
            step("hit", rip, RIP*rate-STOPS[2]*rate, 0.),      # (only if they are hooked)
            attacks.replace(recover, what="recover", pose=rest, long=RECOVER*rate, fx=(up,)))


@lru_cache(96)
def spear(deg, back, half, held=False):
    """The spear with its middle at (32, 32). half: only the part on our side.
    held: with both her hands on it."""
    p = wield.Pixels()
    wield.pike(p.back, 0, 0, deg, 9, back)
    s = wield.layer(p.back, wield.look("Spear")[1], 32, 32, 32)
    if held:
        a = math.radians(deg)
        for along in (2-back, 9-back):
            wield.grip(p, round(along*math.cos(a))-1, -round(along*math.sin(a))-1)
        s.blit(wield.layer(p.over, wield.look("Spear")[1], 32, 32, 32), (0, 0))
    if half:
        c, d = math.cos(math.radians(deg)), -math.sin(math.radians(deg))
        for x in range(s.get_width()):
            for y in range(s.get_height()):
                along = (x-32)*c+(y-32)*d
                if along > -1 if d < 0 else along < 1:
                    s.set_at((x, y), (0, 0, 0, 0))
    return s


def her(d, cx, cy, px, tilt, left, keys, body, enchant=None):
    """Her in a pose without the spear (Cast.keys()). body: her in it, as in
    attacks.body."""
    _, dx, dy, *hands = keys[tilt]
    p = wield.Pixels()
    for hand in hands:
        wield.grip(p, *hand)
    s = wield.layer(p.over, wield.look("Spear")[1], 36, 32, 28)
    out = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    out.blit(body, (32, 32))
    out.blit(s, (0, 0))
    if enchant:
        out = enchant(out, 1)
    d.blit(pygame.transform.scale_by(pygame.transform.flip(out, left, False), px),
           (cx+((-dx if left else dx)-36)*px, cy+(dy-32)*px))


def hand(tilt, n):
    """The front one, from her feet."""
    _, dx, dy, one, two = (THROWN if n == 1 else HAULED)[tilt]
    x, y = max(one, two)
    return x+dx-7, y+dy-14


class Cast:
    """One throw: whom it is in, and how."""
    def __init__(self, mud, far, low, tilt, hooked):
        self.mud, self.hooked = mud, hooked
        self.deg = round(angle(far, low, tilt)/3)*3
        self.back = max(3, min(17, round(math.hypot(far, low))-14))
        self.at = far, low
        self.lands = math.inf                # when they are with her

    def keys(self, n, now):
        return THROWN if n == 1 else GRABBED if self.grabbed(now) else HAULED

    def grabbed(self, now):
        return self.hooked and now >= self.lands

    def draw(self, d, x, y, px, tilt, left, n, t, half, look, now):
        """(x, y): her feet. t: real seconds since her pose began. look: where they
        are now, from her feet, None if they are gone. half: only the part of the
        spear on our side of them."""
        way = -1 if left else 1
        if look and (n == 1 or self.hooked):
            self.at = look
        i, j = self.at[0], self.at[1]-UP
        u, v = hand(tilt, n)
        if n == 2 and not self.hooked:       # alone, back to her hand
            q = min(1, t/BACK)
            a = math.radians(self.deg)       # (its near end, so that it never crosses her face)
            u, v = u+self.back*math.cos(a), v-self.back*math.sin(a)
            i, j = i+(u-i)*q, j+(v-j)*q
        held = self.grabbed(now)
        deg, back = (HELD[tilt], 17) if held else (self.deg, self.back)
        s = math.sin(math.radians(deg))
        if half and abs(s) < .6:                   # (level: they are over all of its middle)
            return
        pic = pygame.transform.flip(spear(deg, back, half, held), left, False)
        ox = pic.get_width()-1-32 if left else 32
        d.blit(pygame.transform.scale_by(pic, px), (x+(round(way*i)-ox)*px, y+(round(j)-32)*px))
