"""Clest's attacks, one for each class of weapon: battle and cutscenes.

An Attack is a few held poses, its Steps, and an effect that moves on every
frame (an arc, an arrow). The first pose loads it (the low lean back), the last
one lands it (the low crouch): the two squishes carry all of them.

    Step(what, pose, seconds, land=.., fx=..)
        what     "prepare", "hit" or "recover"
        pose     a function pose(p) that puts the weapon and the hands around
                 her (as in wield.py) and returns (body, dx, up): which picture
                 of her, how far ahead and how high it is, in art pixels
        land     when it hits, in seconds from the start of the step
        fx       Effect(draw, seconds): may go on into the next steps

COMBOS: a combo adds to the front. The attack of a weapon in ATTACKS is always
the final hit, alone or at the end of a combo; what a class has in COMBOS leads
up to it, in order, the last one right before the final hit. With fewer hits
than that she starts further in, with more it begins again. string() makes the
list. Two words of an opener say how the next one joins it:
    joins    "recover": the next one waits for its last pose;
             "hit": the next one cuts in right after its hit, without the recovery
    loads    False: the next one starts from that pose, without its own "prepare";
             or a Step: it loads with that one instead (a longer pull, say),
             and if that has effects, its hit has those instead of its own
             (and its `land`, if it has one)
So a cut that leads into the Greatsword's slam would be
    COMBOS["Greatsword"] = (Attack((Step(...), ...), joins="hit"),)
A class without a line there repeats its attack.

Everything is drawn at one size, at art pixels around the corner of her 16x16
picture, and made bigger at the end. Nothing here knows about the battle:
testcontent/battleview.py plays an Act, step by step, on its own clock.
"""
import math
import os
import random
from dataclasses import dataclass, replace

import pygame

from . import hats, wield
from .wield import axehead, greatblade, grip, longblade, pike, quiver, rows, thinblade, warhammer

WHITE, BLUE = (255, 255, 255), (170, 200, 236)
SIDE, TOP, LOW = 34, 28, 6                   # room around her picture for a long weapon
HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images", "clest")
DASH, BACK, HOP = .13, .17, 5                # seconds to the enemy and home, and how high she hops
SPEED = 1.5                                  # how much faster a battle plays all of it than the seconds here say
EARLY = .02                                  # an effect is already under way when its pose appears


@dataclass(frozen=True)
class Effect:
    draw: object                             # draw(o, x, y, t, aim): (x, y) is where her picture is on o
    long: float
    under: bool = False                      # behind her, not over everything
    held: bool = False                       # it goes on until the next pose, however long that takes


@dataclass(frozen=True)
class Step:
    what: str
    pose: object
    long: float
    land: float = None
    fx: tuple = ()


@dataclass(frozen=True)
class Attack:
    steps: tuple
    far: int = 30                            # from her picture's left side to the enemy's, when it hits
    foe: str = "knock"                       # what it does to them: "knock", "hop" or "squash"
    push: int = 2                            # how many art pixels
    freeze: float = 0.                       # a heavy hit: everything about it stands still that long,
    shake: tuple = (0, 0)                    # and the whole screen shakes, so many art pixels (across, down)
    ranged: bool = False                     # she stays where she is
    joins: str = "recover"                   # (see COMBOS above)
    loads: object = True
    ready: Step = None                       # the pose she hops over in, if it doesn't start with a "prepare"


# ---------------------------------------------------------------- her pictures
@hats.kept(None)
def picture(name):
    return pygame.image.load(os.path.join(HERE, hats.worn() or "", name + ".png")).convert_alpha()


@hats.kept(None)
def body(name):
    """28x16, her own picture's corner at (4, 0). "low": the lean back, "dip":
    the crouch (both drawn by hand), or a number: how far her head leans on."""
    if isinstance(name, str):
        return picture(name)
    s = picture("stand").copy()
    for spot, color in {**wield.HAND, **wield.LEFT}.items():
        s.set_at(spot, color)                # (both hands float)
    out = pygame.Surface((28, 16), pygame.SRCALPHA)
    for y in range(16):
        out.blit(s, (4 + round(name*(1 - max(0, y-3)/12)), y), (0, y, 16, 1))
    return out


@hats.kept(64)
def posed(pose, name):
    """Her in a pose with that weapon: what is under the effects, dx."""
    p = wield.Pixels()
    who, dx, up = pose(p)
    colors = wield.look(name)[1]
    out = wield.layer(p.back, colors, SIDE, TOP, LOW)
    out.blit(body(who), (SIDE-4, TOP-up))
    for spots in (p.front, p.over):
        out.blit(wield.layer(spots, colors, SIDE, TOP, LOW), (0, 0))
    return out, dx


# ---------------------------------------------------------------- effects
def crescent(ahead, down, radius, start, turn, thick, slow=.05, fade=.14, quick=.09, skip=.6, peak=1.15, base=1.):
    """An arc around (ahead, down) from the angle start, turning clockwise."""
    def draw(o, x, y, t, aim):
        for i in range(110):
            q = i/109
            if (t-slow)/fade < q < t/quick:
                w = math.radians(start - turn*q)
                n = base + thick*math.sin(math.pi*min(1, q*peak))
                for r in range(round(n)+1):
                    o.set_at((round(x+ahead+(radius-r)*math.cos(w)), round(y+down-(radius-r)*math.sin(w))),
                             WHITE if r < n-skip else BLUE)
    return draw


def swath(t, spots, slow, fade, quick, skip=.55):
    """A slash with a body: the part of a path that is there now, pointed at
    both ends and fattest close to its head. spots(q, n) gives the pixels
    across the path at q (0..1), from its edge inwards. Returns {pixel: color}."""
    tail, head = max(0, (t-slow)/fade), min(1, .35 + t/quick)
    blue, white = {}, {}
    for i in range(round(500*tail), round(500*head)+1 if tail < head else 0):
        q = i/500
        part = max(0, min(1, (q-tail)/max(.001, head-tail)))
        full = math.sin(math.pi*min(1, part)**1.5)*min(1, 1.6*(head-tail)+.15)
        for k, spot in spots(q, full):
            if k < full*skip or not k:
                white[spot] = WHITE
            else:
                blue[spot] = BLUE
    return {**blue, **white}


def trail(tip0, tip1, turn, thick, middle=(12, 8), slow=.07, fade=.12, quick=.06, flat=1.):
    """What a blade leaves behind: its edge goes from tip0, where the point
    was in the pose before, around the middle to tip1, where it is now. turn:
    1 clockwise, -1 the other way. thick: how much of the blade it shows.
    flat: how round it is below the middle, so that one from far behind her
    stays above the ground."""
    tip0, tip1 = ((i, middle[1] + (j-middle[1])/(flat if j > middle[1] else 1)) for i, j in (tip0, tip1))
    (r0, w0), (r1, w1) = ((math.hypot(i-middle[0], j-middle[1]), math.degrees(math.atan2(middle[1]-j, i-middle[0])))
                          for i, j in (tip0, tip1))
    w1 = w0 - turn*((w0-w1)*turn % 360)

    def draw(o, x, y, t, aim):
        def spots(q, full):
            w, far = math.radians(w0 + (w1-w0)*q), r0 + (r1-r0)*q
            c, s = math.cos(w), math.sin(w)
            for k in range(round(2*thick*full)+1):     # (half pixels: no holes)
                r = far - k/2
                yield k/2/thick, (round(x+middle[0]+r*c), round(y+middle[1]-r*s*(flat if s < 0 else 1)))
        for spot, color in swath(t, spots, slow, fade, quick).items():
            o.set_at(spot, color)
    return draw


def nick(ahead, up=False):
    """The small arc of a thin blade."""
    def draw(o, x, y, t, aim):
        for i in range(17):
            if (t-.14)/.14 < i/16 < t/.12:
                w = -1.9 + 3.6*i/16
                i, j = round(9*math.cos(w)), round(8*math.sin(w))*(-1 if up else 1)
                o.fill(BLUE, (x+ahead+i-1, y+7+j, 1, 1))
                o.fill(WHITE, (x+ahead+i, y+7+j, 2, 1))
    return draw


FLY, FAST = .08, .045                        # how long an arrow is in the air; the last one of a combo


def arrow(fly, power=1., push=2):
    """To aim: where it lands, counted from her picture's corner. The streak
    fades from its tail. Then it sticks there and trembles, and moves with
    whoever it hit (push: their Attack's). power: how big the burst is."""
    def draw(o, x, y, t, aim):
        ax, ay = aim or (60, 9)
        x0, y0, long = x+24, y+9, max(1, ax-24)
        at = lambda i: round(y0 + (ay-9)*min(1, max(0, i/long)))
        head = round(min(1, t/fly)*long)
        tail = -2 + round(max(0, (t-.05)/(fly+.05))*(long+2))
        for i in range(tail, head):
            if i > head-9 or i % 3:
                o.set_at((x0+i, at(i)), WHITE if i > head-9 else BLUE)
        if t < fly:
            o.fill(WHITE, (x0+head-2, at(head)-1, 2, 3))
            o.set_at((x0+head, at(head)), WHITE)
        elif t < fly+STUCK:
            struck(o, x0+head, at(head), t-fly, power, push)
    return draw


STUCK = .26                                  # how long it can be seen in them
WOOD, FLETCH = (138, 92, 72), (206, 74, 60)


def struck(o, x, y, t, power, push):
    """An arrow hits at (x, y): a star, a thin streak out of their back,
    rays that fly back, and the arrow itself."""
    q = min(1, t/.17)
    if q < 1:
        for i in range(round((4+22*q)*power), round((6+20*min(1, 2.2*q**.6))*power)):      # out of their back
            o.set_at((x+i, y), WHITE if q < .5 else BLUE)
        for a, far in ((152, 17), (122, 14), (208, 17), (238, 14)):       # rays, back past the arrow
            w = math.radians(a)
            for r in range(round((3+far*q)*power), round((4+far*min(1, 1.9*q**.6))*power)):
                o.set_at((round(x+r*math.cos(w)), round(y-r*math.sin(w))), WHITE if q < .5 else BLUE)
    moved = push if t < .08 else push//2 if t < .14 else 1 if t < .18 else 0
    shiver = 1.8*math.cos(t*75)*max(0, 1-t/.2)
    for i in range(11):                      # (its point is inside of them)
        spot = x+moved-i, y+round(shiver*i/10)
        if i in (8, 9):
            o.fill(FLETCH, (spot[0], spot[1]-1, 1, 3))
        else:
            o.set_at(spot, WOOD)
    if t < .055:                             # the star
        for i, j, n in ((1, 0, 9), (-1, 0, 8), (0, 1, 7), (0, -1, 7), (.7, .7, 4), (.7, -.7, 4), (-.7, .7, 4), (-.7, -.7, 4)):
            for r in range(round(n*power)+1):
                fat = 1 if r < n*power*.45 else 0
                o.fill(WHITE, (round(x+i*r)-fat, round(y+j*r)-fat, 1+2*fat, 1+2*fat))


def flash(o, x, y, t, aim):
    """Along the spear and through the enemy; its tail catches up with the point."""
    x0, x1 = x+28, x+57
    tail = x0 + (x1-x0)*max(0, min(1, (t-.05)/.12))
    head = x0 + (x1-x0)*min(1, t/.06)
    for i in range(round(tail), round(head)):
        n = round(2.3*math.sin(math.pi*min(1, ((i-x0)/(x1-x0))**1.3)))
        for r in range(-n, n+1):
            o.set_at((i, y+9+r), WHITE if abs(r) < max(1, n-.6) else BLUE)
    if t < .14:                              # and two thin lines beside it
        for r, cut in ((-5, 8), (5, 14)):
            for i in range(round(tail)+cut, round(head)-12):
                o.set_at((i, y+9+r), BLUE)


def quake(o, x, y, t, aim):
    """Two waves run away along the ground."""
    q = t/.22
    if not 0 <= q < 1:
        return
    for way in (-1, 1):
        a, high = 8 + 13*q**.6, round(5*(1-q))
        for i in range(high+3):
            for j in range(max(1, high-i)):
                o.set_at((round(x+39+way*(a-i)), y+15-j), WHITE if i < 2 else BLUE)


def shove(o, x, y, t, aim):
    """The way the fist came."""
    tail = max(0, min(1, (t-.03)/.12))
    for i in range(round(9*tail), 9):
        n = 1.6*i/9
        for r in range(-round(n), round(n)+1):
            o.set_at((x+21+i, y+8+r), WHITE if abs(r) < max(.6, n-.6) else BLUE)


def ripple(o, x, y, t, aim):
    """The shock of a punch: a crescent that opens around the fist and gets thinner."""
    q = min(1, t/.16)
    high, wide, thick = 4 + 7*q**.6, 3 + 3*q, 3.2*(1-q)
    for i in range(120):
        w = math.radians(-100 + 200*i/119)
        n = thick*math.cos(w*.9)
        for r in range(max(0, round(n))+1):
            o.set_at((round(x+31+q*5+(wide-r)*math.cos(w)), round(y+8-(high-r*.3)*math.sin(w))),
                     WHITE if r < max(.6, n-.7) else BLUE)


def orbit(near):
    """A flat ring right around her, from behind: the far half goes behind
    her, the near half (near) comes back in front."""
    def draw(o, x, y, t, aim):
        def spots(q, full):                  # (from the point of great_back to that of great_round)
            w = math.radians(165 - 335*q)
            c, s = math.cos(w), math.sin(w)
            if (s < 0) == near:
                for k in range(round(28*full)+1):
                    r = k/2/14
                    yield r, (round(x+11+(41-8*q)*(1-.4*r)*c), round(y+9+2.9*q-(8-2*q)*(1-.75*r)*s))
        for spot, color in swath(t, spots, .08, .13, .1).items():
            o.set_at(spot, color)
    return draw


def rising(o, x, y, t, aim):
    """From the ground up through the enemy, a thick crescent."""
    for i in range(120):
        q = i/119
        if (t-.06)/.12 < q < t/.085:
            w, n = math.radians(-62 + 150*q), 4.4*math.sin(math.pi*min(1, .08+q*.92))
            for r in range(round(n)+1):
                j = round(y+7-(21-r)*math.sin(w))
                if j < y+16:
                    o.set_at((round(x+19+(21-r)*math.cos(w)), j), WHITE if r < max(.6, n-1) else BLUE)


# ---------------------------------------------------------------- impacts: what a hit does to the enemy and the ground
# The white part of it is here and gone in a blink. Dust, flying earth and
# cracks are not part of the attack: window/debris.py keeps them going.
FLOOR = 15                                   # the row their feet are on


def sparks(o, x, y, t, seed, n, way, spread):
    """Thin, quick streaks (way: degrees, spread around it)."""
    rng = random.Random(seed)
    for i in range(n):
        w, v = math.radians(way + spread*(2*(i+rng.random())/n - 1)), 190*rng.uniform(.55, 1.1)
        long = rng.uniform(.12, .2)
        if t < long:
            spot = lambda s: (x + v*math.cos(w)*s, y - v*math.sin(w)*s + 165*s*s)
            (i0, j0), (i1, j1) = spot(max(0, t-.035*(1-t/long)-.008)), spot(t)
            for k in range(7):
                o.set_at((round(i0+(i1-i0)*k/6), min(y+FLOOR, round(j0+(j1-j0)*k/6))), (WHITE, (255, 236, 170), BLUE)[i % 3])


def waves(o, x, y, t, power):
    """Two waves that run away along the ground."""
    q = t/.22
    if q < 1:
        for way in (-1, 1):
            a, high = 4 + 15*power*q**.6, round(5*power*(1-q))
            for i in range(high+2):
                for j in range(max(1, high-i)):
                    o.set_at((round(x+way*(a-i)), y-j), WHITE if i < 2 else BLUE)


def mark(o, x, y, t, way, long, thick):
    """The cut itself, across the enemy: opens in a blink, then closes to a line."""
    if t >= .17:
        return
    c, s = math.cos(math.radians(way)), -math.sin(math.radians(way))
    head, fat = min(1, .3+t/.03), thick*(1 if t < .05 else max(0, 1-(t-.05)/.11))
    for i in range(round(4*long*head)):
        u = i/4/long
        n = fat*math.sin(math.pi*u)**.8
        for k in range(-round(2*n), round(2*n)+1):
            v = k/2
            o.set_at((round(x+(u-.5)*long*c-v*s), round(y+(u-.5)*long*s+v*c)), WHITE if abs(v) < max(.6, n*.65) else BLUE)


@dataclass(frozen=True)
class Impact:
    """What one hit does. All of it is counted from the left side of the enemy.
    cut: a slash mark across them (degrees, length, thickness); slam: how hard
    the ground takes it; earth, sparks: how many pieces, thrown to `way`, that
    far spread; at: where it hits them; dust: how much she kicks up behind her."""
    cut: tuple = None
    slam: float = 0.
    earth: int = 0
    sparks: int = 0
    way: float = 60
    at: tuple = (0, 8)
    dust: float = 1.
    spread: float = 50

    def flash(self, o, x, y, t, far):
        i, j = x+far+self.at[0], y+self.at[1]
        if self.slam:
            waves(o, i, y+FLOOR, t, self.slam)
        if self.cut and t > .03:
            mark(o, i, j, t-.03, *self.cut)
        if self.sparks:
            sparks(o, i, j, t, self.sparks+1, self.sparks, self.way, self.spread)

    def kick(self, debris, when, x, y, far, much):
        """The lasting part, on its own layer. (x, y): the corner of her picture on the stage."""
        debris.burst(when, x+far+self.at[0], y+FLOOR, self.slam, self.earth, self.way, self.spread, x+3, self.dust, much)


IMPACT = .24                                 # how long the white part can be seen
CALM = .5                                    # how much of the earth and dust below a hit throws up that isn't critical
IMPACTS = {                                  # the pose of a hit -> its impact
    "twins_down": Impact((-50, 20, 1.3), earth=2, sparks=6, way=20, at=(6, 8), dust=.7),
    "twins_up": Impact((50, 20, 1.3), earth=3, sparks=7, way=60, at=(6, 8), dust=.8),
    "sword_rise": Impact((62, 25, 1.7), earth=4, sparks=7, way=75, at=(6, 7)),
    "sword_cut": Impact((-58, 27, 2.), slam=.5, earth=4, sparks=8, way=30, at=(5, 8)),
    "great_round": Impact((-6, 34, 2.), earth=5, sparks=9, way=15, at=(6, 8), spread=35),
    "great_slam": Impact((-66, 32, 2.8), slam=1.25, earth=9, sparks=8, way=50, at=(5, 7), dust=1.4),
    "axe_chop": Impact(slam=.9, earth=6, sparks=6, way=60, at=(4, 11)),
    "axe_rip": Impact((64, 32, 2.6), slam=.6, earth=8, sparks=9, way=70, at=(6, 7), dust=1.3),
    "spear_hook": Impact((74, 24, 1.5), earth=5, sparks=6, way=80, at=(5, 7), dust=.7),
    "spear_stab": Impact((0, 36, 1.4), earth=4, sparks=11, way=0, at=(9, 9), dust=1.6, spread=24),
    "hammer_lift": Impact(slam=.6, earth=8, sparks=6, way=75, at=(4, 9), dust=1.2),
    "hammer_smash": Impact(slam=1.35, earth=10, sparks=0, at=(8, 9), dust=0),
    "punch_rise": Impact(earth=3, sparks=7, way=80, at=(3, 4), dust=.8, spread=40),
    "punch_out": Impact(earth=3, sparks=9, way=0, at=(3, 8), dust=1.3, spread=35),
    "bow_snap": Impact(earth=2, at=(5, 8), dust=0),
    "bow_loose": Impact(slam=.4, earth=4, at=(5, 8), dust=1.1),
}


# ---------------------------------------------------------------- poses
# dual blades: a cut down with the one behind her, a cut up with the one in front
def twins_coil(p):
    """Far back, the one in front of her low."""
    thinblade(p.back, 15, 10, "front")
    thinblade(p.front, -4, 12, "back")
    return "low", -9, 0


def twins_down(p):
    thinblade(p.back, 18, 8, "front")
    thinblade(p.front, 3, 11, "back")
    return 2, 3, 0


def twins_up(p):
    thinblade(p.back, 14, 11, "down")
    thinblade(p.front, 19, 7, "up")
    return 3, 5, 0


def twins_land(p):
    thinblade(p.back, 14, 11, "down")
    thinblade(p.front, 2, 11, "back")
    return "dip", 2, 0


# bow
def bowstring(to, *points):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(abs(x1-x0), abs(y1-y0))
        for i in range(n+1):
            to[round(x0+(x1-x0)*i/n), round(y0+(y1-y0)*i/n)] = "s"


def bow_upright(p, drawn):
    b = p.back
    if drawn:
        bowstring(b, (19, 4), (13, 9))
        bowstring(b, (13, 10), (19, 15))
    else:
        bowstring(b, (19, 4), (19, 15))
    for x, y in ((20, 4), (21, 5), (22, 6), (22, 7), (23, 8), (23, 9)):
        b[x, y] = b[x, 19-y] = "h"
    for x, y in ((21, 6), (22, 8), (22, 9)):
        b[x, y] = b[x, 19-y] = "k"
    b[23, 7] = b[23, 12] = "g"
    quiver(p, -4, 6)
    if drawn:
        for x in range(15, 26):
            b[x, 9] = "h"
        b[26, 9] = b[27, 9] = "l"
    rows(b, 22, 9, "ff", "ff")


def bow_aim(p):
    bow_upright(p, True)
    grip(p, 13, 9)
    return "low", -2, 0


def bow_loose(p):
    bow_upright(p, False)
    grip(p, 11, 11)
    return "low", -2, 0


def bow_crouch(p):
    bow_upright(p, True)
    grip(p, 13, 9)
    return "dip", 0, 0


def bow_snap(p):
    bow_upright(p, False)
    grip(p, 10, 10)
    return 2, 2, 0


def bow_haul(p):
    """bow_aim further back."""
    bow_upright(p, True)
    grip(p, 13, 9)
    return "low", -11, 0


def bow_land(p):
    wield.bow(p)
    p.back = {(x+(1 if x > 8 else 0), y+(-2 if x > 8 else 1)): key for (x, y), key in p.back.items()}
    grip(p, 3, 12)
    return "dip", 0, 0


# greatsword
def great_heave(p):
    greatblade(p.back, 14, 1, 140, 20)
    grip(p, 14, 1)
    grip(p, 11, -1)
    return "low", -2, 0


def great_slam(p):
    greatblade(p.back, 18, 9, -14)
    grip(p, 17, 9)
    grip(p, 14, 10)
    return 3, 6, 0


def great_land(p):
    greatblade(p.back, 16, 11, -9)
    grip(p, 15, 11)
    grip(p, 2, 11)
    return "dip", 3, 0


def great_haul(p):
    """great_heave further back: the tip nearly on the ground behind her."""
    greatblade(p.back, 11, 1, 163, 23)
    grip(p, 11, 1)
    grip(p, 7, -1)
    return "low", -12, 0


def great_back(p):
    """Level, all of it behind her."""
    greatblade(p.back, 14, 9, 176, 27)
    grip(p, 13, 9)
    grip(p, 15, 10)
    return "low", -12, 0


def great_round(p):
    """It has gone right around: in front of her, and on behind her."""
    greatblade(p.front, -1, 10, 188)
    grip(p, 0, 9)
    grip(p, -3, 9)
    return 3, 5, 0


# sword
def sword_ready(p):
    longblade(p.back, 15, 4, 135)
    grip(p, 14, 4)
    grip(p, 1, 11)
    return "low", -2, 0


def sword_cut(p):
    longblade(p.back, 18, 9, -14)
    grip(p, 17, 9)
    grip(p, -1, 10)
    return 3, 5, 0


def sword_land(p):
    longblade(p.back, 16, 11, -14)
    grip(p, 15, 11)
    grip(p, 2, 11)
    return "dip", 2, 0


def sword_low(p):
    """The blade far behind her, close to the ground."""
    longblade(p.front, -2, 11, 188)
    grip(p, -3, 10)
    grip(p, 15, 11)
    return "dip", -2, 0


def sword_haul(p):
    """sword_ready further back."""
    longblade(p.back, 11, 2, 152)
    grip(p, 10, 2)
    grip(p, 15, 9)
    return "low", -11, 0


def sword_rise(p):
    longblade(p.back, 18, 6, 62)
    grip(p, 17, 6)
    grip(p, -1, 10)
    return 3, 5, 0


# axe
def axe_drag(p):
    axehead(p.front, -1, 11, 180, -1, 3)
    grip(p, -2, 10)
    grip(p, 2, 11)
    return "low", -2, 0


def axe_haul(p):
    """The same, further: she goes back with it."""
    axehead(p.front, -5, 11, 180, -1, 4)
    grip(p, -6, 10)
    grip(p, -2, 11)
    return "low", -11, 0


def axe_heave(p):
    axehead(p.back, 9, 0, 140, 1, 4)
    grip(p, 8, 0)
    grip(p, 12, 2)
    return "low", -11, 0


def axe_chop(p):
    axehead(p.back, 18, 6, -14, 1)
    grip(p, 18, 5)
    grip(p, 14, 7)
    return 3, 5, 0


def axe_rip(p):
    axehead(p.back, 18, 8, 27, -1)
    grip(p, 18, 7)
    grip(p, 14, 9)
    return 3, 5, 0


def axe_land(p):
    axehead(p.back, 16, 10, 0)
    grip(p, 16, 9)
    grip(p, 2, 11)
    return "dip", 2, 0


# spear
def spear_draw(p):
    pike(p.back, 14, 10, 0, 3, 24)
    grip(p, 13, 9)
    grip(p, -4, 9)
    return "low", -3, 0


def spear_haul(p):
    """The same, further back."""
    pike(p.back, 9, 10, 0, 6, 22)
    grip(p, 14, 9)
    grip(p, -7, 9)
    return "low", -12, 0


def spear_under(p):
    """Crouched, its point at their feet."""
    pike(p.back, 15, 10, -9, 15, 21)
    grip(p, 15, 9)
    grip(p, -4, 7)
    return "dip", 5, 0


def spear_hook(p):
    pike(p.back, 17, 7, 38, 14, 14)
    grip(p, 17, 6)
    grip(p, 11, 11)
    return 3, 5, 0


def spear_stab(p):
    pike(p.back, 18, 9, 0, 13, 17)
    grip(p, 17, 8)
    grip(p, -2, 8)
    return 3, 8, 0


def spear_land(p):
    pike(p.back, 16, 10, -9, 9, 15)
    grip(p, 15, 10)
    grip(p, 2, 11)
    return "dip", 3, 0


# hammer: she is in the air when it hits, her chest at the shaft
def hammer_heave(p):
    warhammer(p.back, 11, 0, 117, 4, 15)
    grip(p, 10, 0)
    grip(p, 13, 2)
    return "low", -2, 0


def hammer_smash(p):
    warhammer(p.back, 18, 5, 0, 5, 17)
    grip(p, 13, 4)
    grip(p, 18, 4)
    return 3, 5, 6


def hammer_drag(p):
    """Level and far behind her, the head just above the ground."""
    warhammer(p.front, -4, 9, 180, 4, 17)
    grip(p, -5, 8)
    grip(p, -1, 9)
    return "low", -11, 0


def hammer_lift(p):
    warhammer(p.back, 18, 7, 34, 6, 17)
    grip(p, 18, 6)
    grip(p, 14, 8)
    return 3, 6, 0


def hammer_haul(p):
    """hammer_heave further back."""
    warhammer(p.back, 10, 0, 146, 4, 17)
    grip(p, 9, 0)
    grip(p, 13, 1)
    return "low", -12, 0


def hammer_land(p):
    warhammer(p.back, 16, 10, 0, 4, 15)
    grip(p, 15, 9)
    grip(p, 2, 11)
    return "dip", 2, 0


# bare hands
def fist(p, x, y):
    rows(p.over, x, y, "fff", "fff", "eee")


def punch_ready(p):
    fist(p, -6, 8)
    grip(p, 15, 9)
    return "low", -2, 0


def punch_out(p):
    fist(p, 24, 7)
    grip(p, -1, 10)
    return 3, 6, 0


def punch_under(p):
    """Crouched, the other fist low in front of her."""
    fist(p, 12, 12)
    grip(p, -3, 9)
    return "dip", -2, 0


def punch_rise(p):
    fist(p, 21, 0)
    grip(p, -3, 10)
    return 3, 9, 0


def punch_haul(p):
    """punch_ready further back."""
    fist(p, -9, 7)
    grip(p, 16, 8)
    return "low", -12, 0


def punch_land(p):
    grip(p, 16, 11)
    grip(p, 2, 11)
    return "dip", 3, 0


# ---------------------------------------------------------------- the attacks
ATTACKS = {
    "Dual Blades": Attack((
        Step("hit", twins_up, .28, .08, (Effect(nick(21, True), .28),)),
        Step("recover", twins_land, .14)), ready=Step("prepare", twins_coil, 0.)),
    "Bow": Attack((
        Step("prepare", bow_aim, .26),
        Step("hit", bow_loose, .18, FLY, (Effect(arrow(FLY, 1., 4), FLY+STUCK),)),
        Step("recover", bow_land, .16)), push=4, freeze=.07, shake=(1.2, .3), ranged=True),
    "Greatsword": Attack((
        Step("prepare", great_heave, .3),
        Step("hit", great_slam, .28, .06, (Effect(trail((-9, -12), (38, 14), 1, 11, (13, 9)), .2),)),
        Step("recover", great_land, .18)), far=36, push=5, freeze=.14, shake=(1.2, 2.6)),
    "Sword": Attack((
        Step("prepare", sword_ready, .2),
        Step("hit", sword_cut, .26, .06, (Effect(trail((-3, -7), (32, 12), 1, 7), .18),)),
        Step("recover", sword_land, .14)), far=31),
    "Axe": Attack((
        Step("prepare", axe_drag, .26),
        Step("hit", axe_rip, .28, .06, (Effect(rising, .18),)),
        Step("recover", axe_land, .16)), far=33, foe="hop", push=5, freeze=.12, shake=(1.8, 1.8)),
    "Spear": Attack((
        Step("prepare", spear_draw, .26),
        Step("hit", spear_stab, .26, .04, (Effect(flash, .16),)),
        Step("recover", spear_land, .15)), far=40, push=3),
    "Hammer": Attack((
        Step("prepare", hammer_heave, .34),
        Step("hit", hammer_smash, .32, .04,
             (Effect(crescent(20, 5, 20, 125, 118, 3, fade=.1, quick=.07, skip=.9, peak=1.1, base=1.4), .14),
              Effect(lambda o, x, y, t, aim: quake(o, x, y, t-.04-EARLY, aim), .26))),
        Step("recover", hammer_land, .18)), far=31, foe="squash", freeze=.17, shake=(.8, 3.6)),
    "Barehanded": Attack((
        Step("prepare", punch_ready, .24),
        Step("hit", punch_out, .24, .02,
             (Effect(shove, .15, True), Effect(lambda o, x, y, t, aim: t > .04 and ripple(o, x, y, t-.04, aim), .18))),
        Step("recover", punch_land, .14)), far=32, push=4),
}
COMBOS = {                                   # class -> the Attacks that lead up to the one above, in order
    # (the final hit pulls far back: only a combo does that)
    "Dual Blades": (Attack((                 # the blade behind her cuts down first
        Step("hit", twins_down, .28, .08, (Effect(nick(19), .28),)),
        Step("recover", twins_land, .14)), joins="hit", loads=Step("prepare", twins_coil, .22),
        ready=Step("prepare", twins_coil, 0.)),),
    "Greatsword": (Attack((                  # right around, and the swing carries it over her head
        Step("prepare", great_back, .28),
        Step("hit", great_round, .26, .07, (Effect(orbit(False), .22, True), Effect(orbit(True), .22))),
        Step("recover", great_land, .18)), far=36, push=4, freeze=.06, shake=(1.8, .3), joins="hit",
        loads=Step("prepare", great_haul, .36, fx=(Effect(trail((-29, -5), (38, 14), 1, 13, (13, 9)), .2),))),),
    "Axe": (Attack((                         # down onto them first; from there she drags it back
        Step("prepare", axe_heave, .3),
        Step("hit", axe_chop, .26, .06, (Effect(crescent(20, 7, 21, 125, 132, 2.2, fade=.12, quick=.08, skip=.8), .18),)),
        Step("recover", axe_land, .16)), far=33, foe="squash", freeze=.07, shake=(.4, 1.8), joins="hit",
        loads=Step("prepare", axe_haul, .32)),),
    "Spear": (Attack((                       # the point hooks up from under their feet, then the lunge
        Step("prepare", spear_under, .22),
        Step("hit", spear_hook, .26, .05, (Effect(trail((40, 15), (39, -6), -1, 8, (29, 5)), .18),)),
        Step("recover", spear_land, .15)), far=40, foe="hop", push=4, joins="hit",
        loads=Step("prepare", spear_haul, .32)),),
    "Hammer": (Attack((                      # swung up from behind her: they fly, and the hammer comes down on them
        Step("prepare", hammer_drag, .32),
        Step("hit", hammer_lift, .28, .06, (Effect(trail((-29, 10), (39, 1), -1, 13, (15, 5), flat=.3), .2),)),
        Step("recover", hammer_land, .18)), far=31, foe="hop", push=6, freeze=.08, shake=(.8, 2.), joins="hit",
        loads=Step("prepare", hammer_haul, .38, fx=(
            Effect(trail((-19, -10), (40, 4), 1, 10, (16, 8)), .18),
            Effect(lambda o, x, y, t, aim: quake(o, x, y, t-.04-EARLY, aim), .26)))),),
    "Bow": (Attack((                         # a quick one out of a crouch, then she slides back and draws it all the way
        Step("prepare", bow_crouch, .18),
        Step("hit", bow_snap, .19, FLY, (Effect(arrow(FLY, .75, 3), FLY+STUCK),)),
        Step("recover", bow_land, .16)), push=3, freeze=.04, shake=(.5, 0), ranged=True, joins="hit",
        loads=Step("prepare", bow_haul, .34, FAST, (Effect(arrow(FAST, 1.25, 4), FAST+STUCK),))),),
    "Barehanded": (Attack((                  # the other fist, from below
        Step("prepare", punch_under, .16),
        Step("hit", punch_rise, .22, .04, (Effect(trail((10, 13), (33, 0), -1, 5, (18, 4), flat=.8), .16),)),
        Step("recover", punch_land, .14)), far=32, foe="hop", push=4, joins="hit",
        loads=Step("prepare", punch_haul, .3)),),
    "Sword": (Attack((                       # up from the ground: the blade is where the slash begins
        Step("prepare", sword_low, .16),
        Step("hit", sword_rise, .22, .05, (Effect(trail((-15, 12), (25, -7), -1, 8, (12, 7), flat=.36), .18),)),
        Step("recover", sword_land, .14)), far=31, foe="hop", push=4, joins="hit",
        loads=Step("prepare", sword_haul, .28, fx=(Effect(trail((-18, -5), (32, 12), 1, 8), .18),))),),
}


def of(name):
    """The attack of a weapon; None if its class has none (then the battle
    plays the effect it always had)."""
    return ATTACKS.get(name if name in wield.LOOKS else wield.kind(name))


def string(name, count=1):
    """The attacks of count hits in a row, the weapon's own one last:
    [(attack, its steps)]."""
    chain = COMBOS.get(name if name in wield.LOOKS else wield.kind(name), ()) + (of(name),)
    row = [chain[(n-count) % len(chain)] for n in range(count)]
    out = []
    for n, attack in enumerate(row):
        steps, before = attack.steps, row[n-1] if n else None
        if before and before.loads is not True:
            steps = tuple(s for s in steps if s.what != "prepare")
            load = before.loads
            if load and load.fx:
                steps = tuple(replace(s, fx=load.fx, land=load.land or s.land) if s.what == "hit" else s for s in steps)
                load = replace(load, fx=(), land=None)
            steps = ((load,) if load else ()) + steps
        if n < count-1 and attack.joins == "hit":
            steps = tuple(s for s in steps if s.what != "recover")
        out.append((attack, steps))
    return out


def windup(attack, steps):
    """The step whose pose she is in while she hops to an enemy: she winds up
    on the way. None: she just hops."""
    return steps[0] if steps[0].what == "prepare" else attack.ready


# ---------------------------------------------------------------- playing one
class Act:
    """An attack that is going on. Whoever plays it says which pose is next
    and when she goes where; the window draws it again on every frame."""

    def __init__(self, name):
        self.name = name
        self.step, self.effects, self.aim = None, (), None
        self.path = (0., 0.), (0., 0.), 0., 0.          # from, to, when, how long
        self.impacts = True                  # (False: a miss)
        self.rate = 1.                       # (the battle can run faster)
        self.lit = False                     # (True: an effect plays on her, and its light goes over her)
        self.late, self.frozen = 0., (0., 0.)            # how long it stood still so far; the last time: since when, how long

    def freeze(self, now, long):
        """A heavy hit: for that long nothing about her moves."""
        self.late += self.frozen[1]
        self.frozen = now, long

    def time(self, now):
        """The clock of the attack, which stops in a freeze."""
        since, long = self.frozen
        return now - self.late - min(long, max(0, now-since))

    def show(self, step, now, rate=1.):
        self.rate, now = rate, self.time(now)
        going = tuple(e for e in self.effects if (now-e[1])*rate < e[0].long and not e[0].held)
        self.step, self.effects = step, going + tuple((fx, now) for fx in step.fx)
        impact = step.land is not None and IMPACTS.get(step.pose.__name__)
        if impact and self.impacts:
            attack = of(self.name)

            def draw(o, x, y, t, aim):
                if EARLY <= t-step.land < IMPACT:
                    impact.flash(o, x, y if not attack.ranged else y+round((aim or (0, 9))[1])-9, t-step.land-EARLY,
                                 aim[0]-3 if attack.ranged and aim else attack.far)
            self.effects += (Effect(draw, step.land+IMPACT), now),

    def go(self, to, now, long, rate=1., step=None):
        """She hops to a place; to: how far it is from where she stands.
        step: the one whose pose she is in on the way (without its effects)."""
        self.step, self.effects = step, ()
        self.path = (self.place(now)[:2], to, self.time(now), long/rate)

    def place(self, now):
        """Her feet, from where she stood, and how high above them she is."""
        (x0, y0), (x1, y1), start, long = self.path
        now = self.time(now)
        k = min(1, max(0, (now-start)/long)) if long else 1
        if k == 1:
            return x1, y1, 0
        ease = k*k*(3-2*k)
        return x0+(x1-x0)*ease, y0+(y1-y0)*ease, HOP*math.sin(math.pi*k)

    def kick(self, debris, x, y, when, crit=False):
        """The hit of this step throws up earth and dust. (x, y): where the
        corner of her picture is on the stage while she stands at home."""
        impact = self.step and self.impacts and IMPACTS.get(self.step.pose.__name__)
        if not impact:
            return
        attack, (dx, dy, _) = of(self.name), self.place(when)
        far, much = attack.far, 1. if crit else CALM
        if attack.ranged:
            ahead, down = self.aim or (60, 9)
            debris.burst(when, x+dx+ahead-3+impact.at[0], round(y+dy+down-9+FLOOR), impact.slam, impact.earth, impact.way, impact.spread, much=much)
        else:
            impact.kick(debris, when, x+dx, round(y+dy), far, much)

    def lean(self):
        """How far ahead of her feet's place the pose is."""
        return posed(self.step.pose, self.name)[1] if self.step else 0

    def draw(self, target, x, y, px, now):
        """(x, y): where the corner of her 16x16 picture is, on the target."""
        if self.step is None:
            s = scaled("rest", None, self.name, px)
            target.blit(s, (x - SIDE*px, y - TOP*px))
            return
        now = self.time(now)
        draw(target, self.step, [(fx, (now-start)*self.rate) for fx, start in self.effects],
             self.name, x, y, px, self.aim)


def moment(attack, t):
    """Where an attack is t seconds in: its step and the effects that can be
    seen. None once it is over, or before it starts."""
    steps = attack.steps
    now, start, going = None, 0., []
    if t < 0:
        return None
    for step in steps:
        if start <= t:
            going += [(fx, t-start) for fx in step.fx if t-start < (step.long if fx.held else fx.long)]
            now = step if t < start+step.long else None
        start += step.long
    return now and (now, going)


@hats.kept(96)
def scaled(what, pose, name, px, left=False, light=None):
    if what == "rest":
        s = pygame.Surface((16+2*SIDE, 16+TOP+LOW), pygame.SRCALPHA)
        s.blit(wield.dressed(name, picture("stand")), (SIDE-wield.SIDE, TOP-wield.TOP))
    else:
        s = posed(pose, name)[0]
    s = pygame.transform.flip(s, left, False)
    if light:
        s.fill([round(255*min(1, v)) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
    return pygame.transform.scale(s, (s.get_width()*px, s.get_height()*px))


def draw(target, step, effects, name, x, y, px, aim=None, left=False, light=None):
    """Her in one step, and the effects that go with it."""
    way = -1 if left else 1
    dx = posed(step.pose, name)[1]*way*px
    her = scaled("pose", step.pose, name, px, left, light and tuple(round(v, 2) for v in light))
    for under in (True, False):
        for fx, t in effects:
            if fx.under == under:
                glare(target, fx, t + EARLY, x, y, px, aim, left)
        if under:
            target.blit(her, (x - SIDE*px + dx, y - TOP*px))


def glare(target, fx, t, x, y, px, aim, left):
    """One effect, on a picture of its own that is only as big as it must be."""
    ahead, down = aim or (60, 9)
    x0, y0 = 40, 40 + max(0, round(-down))
    o = pygame.Surface((x0 + max(90, round(ahead)+40), y0 + max(40, round(down)+20)), pygame.SRCALPHA)
    fx.draw(o, x0, y0, t, aim)
    box = o.get_bounding_rect()
    if not box.w:
        return
    s = pygame.transform.scale(o.subsurface(box), (box.w*px, box.h*px))
    if left:
        target.blit(pygame.transform.flip(s, True, False), (x + (16 - (box.right-x0))*px, y + (box.y-y0)*px))
    else:
        target.blit(s, (x + (box.x-x0)*px, y + (box.y-y0)*px))


# ---------------------------------------------------------------- in the scenes, where she only shows it
def swings(name, first, count=1, apart=0.):
    """When she cuts through the air: her first hit is at the second `first`,
    and each attack is at least `apart` after the one before. No combos: they
    need the room behind her, where somebody stands. Returns the attacks,
    [(start, attack)], and when their hits are."""
    out, hits, start = [], [], None
    for attack in [of(name)]*count:
        if start is None:
            start = first - sum(s.long for s in attack.steps[:next(n for n, s in enumerate(attack.steps) if s.what == "hit")])
        out.append((start, attack))
        hits += [start + sum(s.long for s in attack.steps[:n]) for n, step in enumerate(attack.steps) if step.what == "hit"]
        start += max(apart, length(attack))
    return out, hits


def length(attack):
    return sum(step.long for step in attack.steps)


def swinging(name, t, played, aim=None):
    """For a pose's `act`: what she is in the middle of at the second t.
    played: from swings(). aim: where an arrow goes; None: she only shows how
    she shot it."""
    return next(((name, t-start, aim, attack) for start, attack in reversed(played)
                 if start <= t < start+length(attack)), None)


def show(target, act, x, y, px, left=False, light=None):
    """A pose's `act`. (x, y): where the corner of her own picture would be."""
    name, t, aim, attack = act
    step, effects = moment(attack, t)
    if attack.ranged and not aim:
        effects = []
    draw(target, step, effects, name, x, y, px, aim, left, light)


def ahead(act, left=False):
    """How far from her place that pose is."""
    name, t, _, attack = act
    return posed(moment(attack, t)[0].pose, name)[1]*(-1 if left else 1)


class Shake:
    """The whole screen, from a heavy hit on: at its strongest while the hit
    is frozen, then it dies away."""
    AFTER, BEAT = .26, 1/30                  # seconds; how long it stays in one place
    WAY = (0, 1), (-.7, -.6), (.8, .5), (-.4, -.9), (1, .3), (-.8, .6)       # (down first: that is where the blow went)

    def __init__(self, size, now, freeze, rate=1.):
        self.size, self.now, self.freeze, self.rate = size, now, freeze, rate

    def at(self, now):
        """How far off the picture is, in art pixels; None: it is over."""
        t = (now-self.now)*self.rate
        if t >= self.freeze+self.AFTER:
            return None
        left = min(1, 1 - (t-self.freeze)/self.AFTER)**1.5
        x, y = self.WAY[max(0, int(t/self.BEAT)) % len(self.WAY)]
        return x*self.size[0]*left, y*self.size[1]*left


class Hurt:
    """What a hit does to the picture of whoever takes it. freeze: so many
    seconds they only tremble, white, before they fly."""

    def __init__(self, how, push, now, rate=1., crit=False, hold=.24, freeze=0.):
        self.freeze = freeze
        self.how, self.push, self.now, self.rate, self.crit, self.hold = how, push*(2 if crit else 1), now, rate, crit, hold

    def at(self, now):
        """(dx, dy in art pixels, how bright it flashes 0..1, wide, high); None: it is over."""
        t = (now-self.now)*self.rate - self.freeze
        if t < 0:
            side = 1 if int(-t*30) % 2 else -1
            return (side, 0, 1., 1.25, .5) if self.how == "squash" else (1+side, 0, 1., 1, 1)
        light = 1. if t < (.12 if self.crit else .08) else 0.
        if self.how == "squash":             # flat as long as the hammer is on it, then it springs back up
            if t < self.hold:
                return 0, 0, light, 1.25, .5
            return (0, 0, 0., .88, 1.12) if t < self.hold+.08 else None
        if t >= .18:
            return None
        push = self.push if t < .08 else self.push/2 if t < .14 else 1
        return push, -push if self.how == "hop" else 0, light, 1, 1
