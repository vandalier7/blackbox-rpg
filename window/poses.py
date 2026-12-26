"""What Clest does when she gets a buff, a receive and a cast for each kind of
weapon: receive when it comes from Pine or an item, cast when she uses a skill
on herself. Made of the same steps as her attacks (attacks.py). The buff's own
effect plays on her during the "hit", which is held that long; the battle does
that (testcontent/battleview.py). Seconds are real ones here: attacks.SPEED
doesn't touch them."""

import math
from dataclasses import dataclass
from functools import lru_cache

from effects.particles import DURATION as HOLD   # as long as the buff's own effect
from . import attacks as A
from . import hats, wield
from .attacks import BLUE, WHITE, Effect, Step
from .wield import axehead, greatblade, grip, longblade, pike, quiver, rows, thinblade, turned, warhammer

START = .06                                  # the buff starts so long after its pose appears


@dataclass(frozen=True)
class Buff:
    steps: tuple
    shakes: tuple = ()                       # (which step, how long into it, (across, down), seconds at its strongest)


def ground(to):
    """What is stuck in the ground can't be seen."""
    for spot in [s for s in to if s[1] > 15]:
        del to[spot]


def glint(x0, y0, big=6):
    """A star on the point of a blade."""
    def draw(o, x, y, t, aim):
        n = big*math.sin(math.pi*min(1, t/.26))
        for i in range(-round(n), round(n)+1):
            o.set_at((x+x0+i, y+y0), WHITE if abs(i) < n*.6 else BLUE)
            o.set_at((x+x0, y+y0+i), WHITE if abs(i) < n*.6 else BLUE)
        if n > 3:
            for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                o.set_at((x+x0+i, y+y0+j), WHITE)
    return draw


def late(fx, wait, long):
    """An effect that starts a little after its pose."""
    return Effect(lambda o, x, y, t, aim: 0 < t-wait < long and fx(o, x, y, t-wait, aim), long+wait)


# ---- sword
def sword_lift(p):
    """Crouched, the point down, about to plant it."""
    longblade(p.back, 18, -3, -90)
    grip(p, 17, -4); grip(p, 15, -2)
    return "dip", 0, 0


def sword_vow(p):
    """Down behind the planted sword, both hands on it."""
    longblade(p.back, 18, 3, -90)
    ground(p.back)
    grip(p, 17, 2); grip(p, 15, 4)
    return "dip", 0, 0


def sword_sky(p):
    """The blade straight up, the other hand at her heart."""
    longblade(p.back, 17, 1, 90)
    grip(p, 16, 0); grip(p, 8, 12)
    return 0, 0, 0


def sword_point(p):
    """Straight ahead, at arm's length."""
    longblade(p.back, 17, 8, 0)
    grip(p, 16, 7)
    return "back_hand", 0, 0


def sword_pull(p):
    """Out of the ground again: she stands up with it."""
    longblade(p.back, 18, -3, -90)
    grip(p, 17, -4); grip(p, 15, -2)
    return 0, 0, 0


def sword_low_end(p):
    longblade(p.back, 16, 11, 20)
    grip(p, 15, 10); grip(p, 2, 11)
    return "dip", 0, 0


# ---- greatsword
def great_hoist(p):
    """Crouched, the hilt up high, the blade about to go into the ground behind her."""
    greatblade(p.front, -4, -9, -90)
    grip(p, -5, -10); grip(p, -5, -13)
    return "dip", 0, 0


def great_rest(p):
    """It stands in the ground, she is crouched in front of it."""
    greatblade(p.front, -4, -3, -90)
    ground(p.front)
    grip(p, -5, -4); grip(p, -5, -7)
    return "dip", 0, 0


def great_brace(p):
    """Knees bent, both hands on it, about to lift it off her shoulder."""
    greatblade(p.back, 14, 12, 164, 25)
    grip(p, 14, 11); grip(p, 17, 12)
    return "dip", 0, 0


def great_pull(p):
    """Out of the ground again: she stands up with it."""
    greatblade(p.front, -4, -9, -90)
    grip(p, -5, -10); grip(p, -5, -13)
    return 0, 0, 0


def great_over(p):
    """It is too heavy to stop level: the tip goes down to the ground and pulls her along."""
    greatblade(p.back, 18, 9, -15)
    grip(p, 17, 9); grip(p, 14, 10)
    return 3, 2, 0


def great_heft(p):
    """Up again, all of her against it."""
    greatblade(p.back, 14, 3, 122)
    grip(p, 13, 3); grip(p, 15, 6)
    return "low", -1, 0


def great_point(p):
    greatblade(p.back, 17, 8, 0)
    grip(p, 16, 7); grip(p, 13, 8)
    return "back", 0, 0


def great_set(p):
    """The tip sinks to the ground, both hands stay on it."""
    greatblade(p.back, 17, 11, -9)
    grip(p, 16, 11); grip(p, 13, 12)
    return "dip", 0, 0


# ---- dual blades
def stake(to, x, y):
    """A thin blade that points straight down, its hand at (x, y)."""
    rows(to, x-1, y, ".ff", ".ff", "434", ".1.", ".1.", ".1.", ".2.")


def leftup(to, x, y):
    """wield's "up" the other way round."""
    rows(to, x-3, y-3, "2....", ".1...", "..13.", "...ff", "..4ff")


def twins_lift(p):
    stake(p.back, 16, 5)
    stake(p.front, -2, 5)
    return "dip", 0, 0


def twins_stake(p):
    """Crouched between them, both in the ground."""
    stake(p.back, 16, 10); ground(p.back)
    stake(p.front, -2, 10); ground(p.front)
    return "dip", 0, 0


def twins_pull(p):
    return (twins_lift(p), (0, 0, 0))[1]


def twins_cross(p):
    """They meet over her head."""
    leftup(p.back, 9, -3)
    thinblade(p.front, 5, -3, "up")
    return 0, 0, 0


def twins_open(p):
    """Tipped back, a hand on each side; the blades spin too fast to be seen (whirl)."""
    grip(p, 16, 8)
    grip(p, -5, 9)
    return "back", 0, 0


def whirl(i, j, way, long, r=6):
    """A blade that spins around the hand at (i, j): only its blur, and two
    bright streaks that chase each other along the edge."""
    def draw(o, x, y, t, aim):
        grow = min(1, .5+t/.08, (long-t)/.08)
        if grow <= 0:
            return
        cx, cy, size = x+i, y+j, r*grow
        for a in range(-r, r+1):
            for b in range(-r, r+1):
                far = math.hypot(a, b)
                if 1.9 < far <= size:
                    o.set_at((round(cx+a), round(cy+b)), (*BLUE, 70 if far < size-1.5 else 120))
        for half in (0, 180):
            for k in range(0, 130, 2):
                w, n = math.radians(half - way*2300*t + way*k), 2.4*(1-k/130)
                for q in range(round(n)+1):
                    o.set_at((round(cx+(size-q)*math.cos(w)), round(cy-(size-q)*math.sin(w))), WHITE if q < n-.6 else BLUE)
    return draw


def clink(x0, y0):
    """Steel on steel: sparks to all sides."""
    return lambda o, x, y, t, aim: A.sparks(o, x+x0, y+y0, t, 5, 9, 90, 110)


def twins_set(p):
    thinblade(p.back, 14, 11, "down")
    thinblade(p.front, 2, 11, "back")
    return "dip", 0, 0


# ---- axe
def axe_lift(p):
    axehead(p.back, 19, -3, -90, -1)
    grip(p, 18, -4); grip(p, 18, -7)
    return "dip", 0, 0


def axe_stand(p):
    """The head on the ground, both hands on the end of the shaft."""
    axehead(p.back, 19, 2, -90, -1)
    ground(p.back)
    grip(p, 18, 1); grip(p, 18, -2)
    return "dip", 0, 0


def axe_pull(p):
    axe_lift(p)
    return 0, 0, 0


def axe_brace(p):
    """Knees bent, both hands low on the shaft: up it goes."""
    axehead(p.back, 17, 12, 82)
    grip(p, 16, 11); grip(p, 16, 8)
    return "dip", 0, 0


def axe_toss(p):
    """It is in the air (tumble); her hands wait for it."""
    grip(p, 15, 0); grip(p, 18, 2)
    return 0, 0, 0


@lru_cache(None)
def tumbling(deg):
    """The axe around the middle of its weight."""
    p, w = wield.Pixels(), math.radians(deg)
    axehead(p.back, round(-7*math.cos(w)), round(7*math.sin(w)), deg)
    return wield.layer(p.back, wield.look("Axe")[1], 24, 24, 12)


def tumble(long, turns=2, high=15):
    """Up, over itself, and down into her hands again."""
    def draw(o, x, y, t, aim):
        q = min(1, t/long)
        if t >= long:
            return
        cx, cy = x+17-3*math.sin(math.pi*q), y-3-high*4*q*(1-q)
        deg = 90 - 360*turns*q
        for k in range(0, 150, 2):
            w, n = math.radians(deg+k), 3.4*(1-k/150)*min(1, q*6)
            for r in range(round(n)+1):
                o.set_at((round(cx+(10-r)*math.cos(w)), round(cy-(10-r)*math.sin(w))), WHITE if r < n-1 else BLUE)
        o.blit(tumbling(round(deg/22.5)*22.5 % 360), (round(cx)-24, round(cy)-24))
    return draw


def axe_catch(p):
    """Caught, and its weight takes it down to the ground."""
    axehead(p.back, 18, 6, -14)
    grip(p, 18, 5); grip(p, 14, 7)
    return 3, 2, 0


def axe_point(p):
    axehead(p.back, 17, 8, 0)
    grip(p, 16, 7); grip(p, 13, 8)
    return "back", 0, 0


def axe_heft(p):
    """Slung back up, all of her against it."""
    axehead(p.back, 15, 5, 108)
    grip(p, 14, 5); grip(p, 15, 8)
    return "low", -1, 0


# ---- spear
def spear_flip(p):
    """Turned over and held up high, the point down."""
    pike(p.back, 18, -7, -90, 8, 14)
    grip(p, 17, -8); grip(p, 17, -4)
    return 0, 0, 0


def spear_plant(p):
    """Driven into the ground, all of her weight on it."""
    pike(p.back, 18, 2, -90, 8, 14)
    ground(p.back)
    grip(p, 17, 1); grip(p, 17, 5)
    return "dip", 0, 0


def spear_up(p):
    """Out again and turned back."""
    pike(p.back, 18, 4, 90, 12, 7)
    grip(p, 17, 3); grip(p, 17, 7)
    return 0, 0, 0


def quaking(x0, power):
    """The ground takes it: two waves, and sparks from the point."""
    def draw(o, x, y, t, aim):
        A.waves(o, x+x0, y+15, t, power)
        A.sparks(o, x+x0, y+14, t, 7, 7, 90, 75)
    return draw


def spear_over(p):
    """Both hands over her head, the spear turns on them (rotor)."""
    grip(p, 5, -4); grip(p, 9, -4)
    return 0, 0, 0


@lru_cache(None)
def flat(deg):
    """The spear seen from the side while it turns level."""
    p = wield.Pixels()
    c, s = math.cos(math.radians(deg)), -.26*math.sin(math.radians(deg))
    for i in range(-24, 37):
        u = i/2
        x, y = round(u*c), round(u*s)
        if u < 11:
            p.back[x, y] = "h"
        elif u < 12:
            p.back[x, y-1] = p.back[x, y] = p.back[x, y+1] = "g"
        else:
            p.back[x, y] = "m"
            if u < 16:
                p.back[x, y-1] = "l"
                p.back.setdefault((x, y+1), "d")
    return wield.layer(p.back, wield.look("Spear")[1], 24, 24, 12)


def rotor(long, turns=3, end=180):
    """Over her head like a rotor; its point leaves a flat ring behind."""
    def draw(o, x, y, t, aim):
        if t >= long:
            return
        deg, cx, cy = end + 360*turns*(1-t/long), x+8, y-6
        o.blit(flat(round(deg/15)*15 % 360), (cx-24, cy-24))
        tail = 200*min(1, t/.1)
        for k in range(round(tail)):
            w, n = math.radians(deg+k), 2.6*(1-k/tail)
            for r in range(round(n)+1):
                o.set_at((round(cx+(19-r)*math.cos(w)), round(cy-(5-r*.5)*math.sin(w))), WHITE if r < n-.8 else BLUE)
    return draw


def spear_point(p):
    pike(p.back, 17, 8, 0, 13, 17)
    grip(p, 16, 7); grip(p, 12, 8)
    return "back", 0, 0


def spear_set(p):
    pike(p.back, 16, 11, 70, 12, 4)
    grip(p, 15, 10); grip(p, 2, 11)
    return "dip", 0, 0


# ---- hammer
def hammer_high(p):
    """All of her stretched, the head as high as it goes."""
    warhammer(p.back, 19, -2, 90, 4, 17)
    grip(p, 18, -3); grip(p, 18, 0)
    return 0, 0, 0


def hammer_plant(p):
    """The head on the ground, she hangs on to the shaft."""
    warhammer(p.back, 20, -2, -90, 4, 17)
    ground(p.back)
    grip(p, 19, -3); grip(p, 19, 0)
    return "dip", 0, 0


def hammer_pull(p):
    """Up again, all of her against it."""
    warhammer(p.back, 15, 4, 104, 4, 16)
    grip(p, 14, 4); grip(p, 14, 7)
    return "low", -1, 0


def hammer_brace(p):
    """Knees bent, both hands low on the shaft."""
    warhammer(p.back, 17, 12, 84, 2, 16)
    grip(p, 16, 11); grip(p, 16, 8)
    return "dip", 0, 0


def hammer_first(p):
    """The first smash, on her feet."""
    warhammer(p.back, 17, 10, 0, 4, 17)
    grip(p, 16, 9); grip(p, 13, 10)
    return 3, 2, 0


def hammer_leap(p):
    """Off the ground with it, far back over her head."""
    warhammer(p.back, 13, -7, 128, 4, 17)
    grip(p, 12, -7); grip(p, 14, -4)
    return "back", 0, 6


def hammer_second(p):
    """The second one, with all of her weight."""
    warhammer(p.back, 17, 10, 0, 4, 17)
    grip(p, 16, 9); grip(p, 13, 10)
    return "dip", 2, 0


# ---- bow
def bowat(to, x, y, deg, drawn=False):
    """attacks.bow_upright turned around its grip, which is at (x, y); 0 shoots ahead."""
    p = wield.Pixels()
    A.bow_upright(p, drawn)
    shape = {k: v for k, v in p.back.items() if k[0] > 11 and v != "f"}
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    for a in range(-13, 14):
        for b in range(-13, 14):
            key = shape.get((math.floor(22.5+a*c-b*s+.501), math.floor(9.5+a*s+b*c+.501)))
            if key:
                to[x+a, y+b] = key


def bow_twirl(p):
    """It turns around her hand (twirl)."""
    quiver(p, -4, 4)
    grip(p, 19, 4); grip(p, 1, 11)
    return 0, 0, 0


@lru_cache(None)
def twirling(deg):
    p = wield.Pixels()
    bowat(p.back, 0, 0, deg)
    return wield.layer(p.back, wield.look("Bow")[1], 14, 14, 0)


def twirl(i, j, long, turns=1.5):
    def draw(o, x, y, t, aim):
        if t >= long:
            return
        deg = -360*turns*(t/long)
        for half in (0, 180):
            for k in range(0, 120, 2):
                w, n = math.radians(half+90+deg+k), 2.6*(1-k/120)*min(1, t/.05)
                for r in range(round(n)+1):
                    o.set_at((round(x+i+(8-r)*math.cos(w)), round(y+j-(8-r)*math.sin(w))), WHITE if r < n-.8 else BLUE)
        s = twirling(round(deg/22.5)*22.5 % 360)
        o.blit(s, (x+i-14, y+j-14))
    return draw


def bow_stand(p):
    """One end of it on the ground, she is down beside it."""
    quiver(p, -4, 6)
    bowat(p.back, 19, 9, 0)
    grip(p, 18, 8); grip(p, 1, 12)
    return "dip", 0, 0


def bow_up(p):
    quiver(p, -4, 4)
    bowat(p.back, 20, 4, 40)
    grip(p, 19, 3); grip(p, 1, 11)
    return 0, 0, 0


def dart(to, x, y, deg):
    """An arrow, held in the middle."""
    def paint(u, v):
        if -5.5 <= u < -2.4 and .5 <= abs(v) < 1.5:
            return "r"
        if 4.5 <= u < 6.6 and abs(v) < (1.5 if u < 5.5 else .6):
            return "l"
        if -5.5 <= u < 4.6 and abs(v) < .6:
            return "h"
    turned(to, x, y, deg, paint, 9)


def bow_reach(p):
    """A hand at the quiver, an arrow half out of it."""
    quiver(p, -4, 5)
    dart(p.back, -3, 1, -72)
    bowat(p.back, 19, 8, 0)
    grip(p, -4, -3); grip(p, 18, 7)
    return "back", 0, 0


def bow_flourish(p):
    """The arrow turns between her fingers, over her head (whisk)."""
    quiver(p, -4, 4)
    bowat(p.back, 20, 8, 0)
    grip(p, 7, -5); grip(p, 19, 7)
    return 0, 0, 0


@lru_cache(None)
def whisked(deg):
    p = wield.Pixels()
    dart(p.back, 0, 0, deg)
    rows(p.back, 0, 0, "ff", "ff")
    return wield.layer(p.back, wield.look("Bow")[1], 12, 12, 0)


def whisk(i, j, long, turns=2):
    """It ends with its point ahead."""
    def draw(o, x, y, t, aim):
        if t >= long:
            return
        deg = 360*turns*(1-t/long)
        for k in range(0, 150, 2):
            w, n = math.radians(deg+k), 2.6*(1-k/150)*min(1, t/.05)
            for r in range(round(n)+1):
                o.set_at((round(x+i+(7-r)*math.cos(w)), round(y+j-(7-r)*math.sin(w))), WHITE if r < n-.8 else BLUE)
        o.blit(whisked(round(deg/22.5)*22.5 % 360), (x+i-12, y+j-12))
    return draw


def lowbow(p, back, deg=-22, x=21, y=10):
    """Tilted down, the arrow on the string; back: how far it is pulled."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    at = lambda u, v: (round(x+u*c+v*s), round(y-u*s+v*c))
    quiver(p, -4, 5)
    bow = {}
    bowat(bow, x, y, deg)
    p.back.update({k: v for k, v in bow.items() if v != "s"})
    nock = at(-3.5-back, 0)
    A.bowstring(p.back, at(-3.5, -5.5), nock, at(-3.5, 5.5))
    for i in range(27):
        p.back[at(-3.5-back+i/2, 0)] = "l" if i > 23 else "h"
    rows(p.back, x, y, "ff", "ff")
    grip(p, nock[0]-1, nock[1]-(1 if deg else 0))


def bow_nock(p):
    """The arrow is on the string, not drawn yet."""
    lowbow(p, 0)
    return 1, 0, 0


def bow_test(p):
    """A short pull, to feel the string."""
    lowbow(p, 3.5)
    return 0, 0, 0


def bow_stow(p):
    """The arrow is back in the quiver, her hand still on it."""
    quiver(p, -4, 6)
    bowat(p.back, 19, 9, 0)
    grip(p, -3, 4); grip(p, 18, 8)
    return "dip", 0, 0


def bow_level(p):
    """Up to level; from here the main pull is slow."""
    lowbow(p, 0, 0, 20, 9)
    return 1, 0, 0


def bow_third(p):
    lowbow(p, 1.5, 0, 20, 9)
    return 0, 0, 0


def bow_most(p):
    lowbow(p, 3.5, 0, 20, 9)
    return 0, 0, 0


def bow_ready(p):
    """Drawn all the way and held, the arrow points ahead."""
    A.bow_upright(p, True)
    p.back = {(x-2 if x > 8 else x, y): key for (x, y), key in p.back.items()}      # (closer to her, not the quiver)
    grip(p, 11, 9)
    return "back", 0, 0


# ---- bare hands
def fists_leap(p):
    """Off the ground, one fist high."""
    A.fist(p, 18, -8)
    A.fist(p, -5, 3)
    return 0, 0, 7


def fists_land(p):
    """One fist in the ground, the other one out behind her."""
    A.fist(p, 16, 13)
    A.fist(p, -6, 6)
    return "dip", 0, 0


def fists_rise(p):
    A.fist(p, 17, 7)
    A.fist(p, -3, 10)
    return 0, 0, 0


def fists_apart(p):
    A.fist(p, 18, 8)
    A.fist(p, -5, 8)
    return 0, 0, 0


def fists_meet(p):
    """Knuckles on knuckles in front of her chest."""
    A.fist(p, 9, 13)
    A.fist(p, 5, 13)
    return "dip", 0, 0


def fists_out(p):
    """One fist ahead, the other one at her hip."""
    A.fist(p, 21, 7)
    A.fist(p, -3, 10)
    return "back", 0, 0


def fists_down(p):
    A.fist(p, 16, 11)
    A.fist(p, 1, 11)
    return "dip", 0, 0


def bump(n):
    """Fist on fist: sparks to both sides."""
    def draw(o, x, y, t, aim):
        A.sparks(o, x+8, y+14, t, n, n, 90, 100)
        if t < .12:
            for way in (-1, 1):              # a short line on both sides
                for i in range(round(3+70*t), round(5+90*t)):
                    for r in (0, 1):
                        o.set_at((x+8+way*(i+4)+(way > 0), y+13+r), WHITE if t < .07 else BLUE)
    return draw


BUFFS = {                                    # class -> what she does when she gets one, when she casts one
    "Sword": dict(
        receive=Buff((Step("prepare", sword_lift, .2), Step("hit", sword_vow, HOLD+.1), Step("recover", sword_pull, .18))),
        cast=Buff((Step("raise", sword_sky, .3, fx=(Effect(A.trail((26, 0), (17, -14), -1, 3.5, (12, 8)), .18),)),
               Step("hit", sword_point, HOLD+.1, fx=(Effect(A.trail((17, -14), (32, 8), 1, 7, (13, 8)), .18),
                                                       late(glint(32, 8), .07, .26))),
               Step("recover", sword_low_end, .14)))),
    "Greatsword": dict(
        receive=Buff((Step("prepare", great_hoist, .26), Step("hit", great_rest, HOLD+.1), Step("recover", great_pull, .28))),
        cast=Buff((Step("prepare", great_brace, .36),
               Step("swing", great_over, .18, fx=(Effect(A.trail((-10, 5), (40, 14), 1, 13, (13, 9)), .22),)),
               Step("hit", great_point, HOLD+.1, fx=(late(glint(38, 8, 7), .02, .26),)),
               Step("recover", great_set, .26),
               Step("recover", great_heft, .24, fx=(Effect(A.trail((38, 14), (2, -15), -1, 10, (13, 9)), .2),))))),
    "Dual Blades": dict(
        receive=Buff((Step("prepare", twins_lift, .16), Step("hit", twins_stake, HOLD+.1), Step("recover", twins_pull, .16))),
        cast=Buff((Step("raise", twins_cross, .28, fx=(Effect(A.trail((18, 14), (8, -6), -1, 3, (8, 6)), .18),
                                                    Effect(A.trail((0, 14), (8, -6), 1, 3, (8, 6)), .18),
                                                    late(glint(8, -5, 6), .06, .26), late(clink(8, -5), .06, .22))),
               Step("hit", twins_open, HOLD+.1, fx=(
                   Effect(whirl(16, 8, 1, 9), 9, True, True), Effect(whirl(-5, 9, -1, 9), 9, held=True),
                   Effect(A.trail((8, -6), (22, 8), 1, 3.5, (8, 7)), .18), Effect(A.trail((8, -6), (-11, 9), -1, 3.5, (8, 7)), .18))),
               Step("recover", twins_set, .14)))),
    "Axe": dict(
        receive=Buff((Step("prepare", axe_lift, .24), Step("hit", axe_stand, HOLD+.1), Step("recover", axe_pull, .24))),
        cast=Buff((Step("prepare", axe_brace, .3),
               Step("raise", axe_toss, .5, fx=(Effect(tumble(.5+A.EARLY), .5),)),
               Step("swing", axe_catch, .18, fx=(Effect(A.trail((16, -12), (35, 12), 1, 8, (14, 8)), .2),
                                                  Effect(lambda o, x, y, t, aim: t > .05 and A.waves(o, x+33, y+15, t-.05, .6), .27))),
               Step("hit", axe_point, HOLD+.1, fx=(late(glint(29, 14, 6), .02, .26),)),
               Step("recover", axe_heft, .24, fx=(Effect(A.trail((33, 10), (10, -11), -1, 8, (13, 8)), .2),))))),
    "Spear": dict(
        receive=Buff((Step("prepare", spear_flip, .26, fx=(Effect(A.trail((15, -9), (18, 7), 1, 6, (16, -1)), .18),)),
                  Step("hit", spear_plant, HOLD+.1, fx=(late(quaking(18, .8), .02, .22),)),
                  Step("recover", spear_up, .2, fx=(Effect(A.trail((18, 14), (18, -15), -1, 6, (17, 0)), .18),)))),
        cast=Buff((Step("raise", spear_over, .56, fx=(Effect(rotor(.56+A.EARLY), .56),)),
               Step("hit", spear_point, HOLD+.1, fx=(Effect(A.trail((-10, -6), (37, 8), 1, 7, (12, 8)), .2),
                                                       late(glint(37, 8, 6), .08, .26))),
               Step("recover", spear_set, .18, fx=(Effect(A.trail((37, 8), (22, -7), -1, 5, (12, 8)), .16),))))),
    "Hammer": dict(
        receive=Buff((Step("prepare", hammer_high, .3),
                  Step("hit", hammer_plant, HOLD+.1, fx=(Effect(A.trail((19, -19), (25, 14), 1, 9, (15, -2)), .2),
                                                          late(quaking(20, 1.2), .04, .22))),
                  Step("recover", hammer_pull, .3, fx=(Effect(A.trail((25, 14), (11, -12), -1, 9, (14, 2)), .2),))), ((1, .04, (.6, 2.2), .08),)),
        cast=Buff((Step("prepare", hammer_brace, .34),
               Step("swing", hammer_first, .24, fx=(Effect(A.trail((18, -4), (36, 13), 1, 8, (14, 8)), .2), late(quaking(31, .8), .04, .22))),
               Step("raise", hammer_leap, .3, fx=(Effect(A.trail((36, 13), (3, -20), -1, 9, (13, 6)), .2),)),
               Step("hit", hammer_second, HOLD+.1, fx=(Effect(A.trail((3, -20), (36, 13), 1, 12, (13, 6)), .2), late(quaking(31, 1.5), .04, .22))),
               Step("recover", hammer_pull, .28, fx=(Effect(A.trail((35, 9), (11, -12), -1, 9, (13, 8)), .2),))), ((1, .04, (.4, 1.6), .06), (3, .04, (.8, 3.4), .14)))),
    "Bow": dict(
        receive=Buff((Step("prepare", bow_twirl, .34, fx=(Effect(twirl(19, 4, .34+A.EARLY), .34, True),)),
                  Step("hit", bow_stand, HOLD+.1, fx=(late(quaking(19, .5), .02, .22),)),
                  Step("recover", bow_up, .18, fx=(Effect(A.trail((19, 15), (24, -3), -1, 5, (17, 6)), .16),)))),
        cast=Buff((Step("prepare", bow_reach, .28),
               Step("raise", bow_flourish, .42, fx=(Effect(A.trail((-4, -2), (8, -12), 1, 3, (8, 2)), .14),
                                                    Effect(whisk(7, -5, .42+A.EARLY), .42))),
               Step("raise", bow_nock, .22, fx=(Effect(A.trail((14, -5), (30, 14), 1, 5, (12, 9)), .18),)),
               Step("raise", bow_test, .14),
               Step("raise", bow_nock, .12),
               Step("raise", bow_test, .14),
               Step("raise", bow_nock, .1),
               Step("raise", bow_level, .16),
               Step("raise", bow_third, .16),
               Step("raise", bow_most, .18),
               Step("hit", bow_ready, HOLD+.1, fx=(late(glint(26, 9, 6), .02, .26),)),
               Step("recover", bow_reach, .24, fx=(Effect(A.trail((26, 9), (-3, -4), -1, 6, (12, 9)), .2),)),
               Step("recover", bow_stow, .18)))),
    "Barehanded": dict(
        receive=Buff((Step("prepare", fists_leap, .28, fx=(Effect(A.trail((12, 12), (20, -8), -1, 4, (10, 3)), .16),)),
                  Step("hit", fists_land, HOLD+.1, fx=(Effect(A.trail((20, -8), (19, 14), 1, 6, (13, 3)), .18),
                                                        late(quaking(17, 1.1), .03, .22))),
                  Step("recover", fists_rise, .18)), ((1, .04, (.4, 1.6), .06),)),
        cast=Buff((Step("raise", fists_apart, .2),
               Step("raise", fists_meet, .16, fx=(Effect(bump(6), .2),)),
               Step("raise", fists_apart, .16),
               Step("raise", fists_meet, .2, fx=(Effect(bump(11), .2),)),
               Step("hit", fists_out, HOLD+.1, fx=(
                   Effect(lambda o, x, y, t, aim: A.shove(o, x-3, y, t, aim), .15, True),
                   late(lambda o, x, y, t, aim: A.ripple(o, x-5, y, t, aim), .03, .16))),
               Step("recover", fists_down, .14)), ((1, .02, (.5, .2), .03), (3, .02, (1., .4), .05)))),
}


def of(name, cast=False):
    """What she does with that weapon when she gets a buff (or gives it to
    herself); None if its class has nothing of the kind."""
    both = BUFFS.get(name if name in BUFFS else wield.kind(name))
    return both and both["cast" if cast else "receive"]


@hats.kept(32)
def figure(pose):
    """Her body in a pose, for an effect that colors it: {pixel: color}, counted
    from the corner of her own picture, and which of them a weapon or a hand hides."""
    p = wield.Pixels()
    who, dx, up = pose(p)
    s = A.body(who)
    pixels = {(x-4+dx, y-up): tuple(s.get_at((x, y)))[:3]
              for x in range(s.get_width()) for y in range(s.get_height()) if s.get_at((x, y))[3]}
    front = {(x+dx+i, y+j) for spots in (p.front, p.over) for (x, y), key in spots.items()
             for i, j in (((0, 0),) if key in wield.THIN else ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))}
    return pixels, front & set(pixels)
