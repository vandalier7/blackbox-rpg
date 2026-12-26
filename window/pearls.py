"""The fourth quest as cutscenes: a silver is owed, a pond without pearls, and
the counter again, twice.

One function per line, as in opening.py. The words are in quests/story.py
(PEARL_*) and quests/main.py (at the pond). The Lotus and the counter are the
ones of silver.py.
"""
import math

from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .silver import BARE, HEARTH, HOME, NEAR, ON_TOP, SHOP, SLID, nearer, stall
from .stage import Act


# ---------------------------------------------------------------- still in the Lotus
def the_silver(x):
    nearer(x)
    silver = x.at("The silver")
    x.hers(lean=1 if x.t > silver else 0, dip=nods(x.t, .15))
    x.says("clest", "silver", (silver, 99))
    x.his(eyes=not during(x.t, (.5, .62)))


def we_owe_it(x):
    """Nobody has seen this face."""
    nearer(x)
    before, faces = x.at("Preferably"), x.at("our faces")
    x.his(dip=nods(x.t, .15) or x.t > faces, eyes=x.t < faces)
    if before < x.t < faces:
        g.wag(x, "pine", 9, -10, 1, 5)
    elif x.t > faces:
        g.hand(x, "pine", 5, -10)


def hell_remember(x):
    """She is proud of it."""
    nearer(x)
    told = x.at("I told")
    x.hers(eyes=x.t < told, lean=-1 if x.t > told else 0, up=hop(x.t, .1, 2))
    if x.t > told:
        g.shine(x, "clest")


def i_heard(x):
    nearer(x)
    why, pearls = x.at("Which"), x.at("hunting")
    x.his(eyes=x.t > why, dip=x.t < why)
    if x.t > why:
        g.point(x, "pine", why, pearls, far=(7, 9), y=-10)


def pearls(x):
    nearer(x)
    x.hers(lean=2 if x.t > .2 else 0)
    x.says("clest", "?", (.2, 99))


def small_cloudy(x):
    """Down there. This small. This much."""
    nearer(x)
    small, pays = x.at("Small"), x.at("the trader")
    if x.t < small:
        g.hand(x, "pine", 9 + round(2*math.sin(x.t*5)), -3)
    elif x.t < pays:
        g.hand(x, "pine", 9, -10)
        x.put(("spark", x.front("pine", 9), -13, None))
        x.his(eyes=x.t > small+.3)
    else:                                    # two fingers rub a coin that isn't there
        g.wave(x, "pine", 9, -8, 1, 16)
    x.hers(lean=1, eyes=not during(x.t, (2., 2.12)))


def hungry(x):
    """She asks for the flower. It seems to have heard."""
    nearer(x)
    lotus = x.at("the Lotus")
    x.hers(lean=2)
    g.point(x, "clest", lotus-.1, lotus+.1, y=-13)
    hope = ease(x.t, x.at("consume"), .4)
    if hope > 0:
        x.s.behind.append(("light", HEARTH, -9, hope*(.6 + .3*math.sin(x.t*7))))
        x.put(*(("mote", HEARTH, -13, (x.t-x.at("consume"), n)) for n in range(4)))
        x.his(left=x.t > x.at("consume")+.7)


def not_our_rent(x):
    """This one is for the flower. It takes it badly."""
    nearer(x)
    rent = x.at("our rent")
    x.his(left=x.t < rent+.9, lean=1 if x.t < rent+.9 else 0, eyes=x.t < rent+1.)
    if x.t < rent+.9:
        g.wag(x, "pine", -10, -10, 1, 6, rent)
    x.s.behind.append(("light", HEARTH, -9, .6*(1 - ease(x.t, x.at("not"), .8))))
    x.hers(lean=1)


def lets_go(x):
    """Out she goes. He brings the things."""
    nearer(x)
    pond, go = x.at("Pond"), x.at("Let's")
    x.hers(eyes=x.t > .4, dip=nods(x.t, pond), left=x.t < go)
    if x.t > go+.1:
        x.s.haste, x.s.marks["clest"] = 32., 86
    if x.t > go+.9:
        x.s.marks["pine"] = 80


# ---------------------------------------------------------------- at the pond
BANK = {"pine": -14, "clest": 14}


def down(x, turned=True):
    """She crouches, with her nose over the water."""
    x.hers(stand=False, legs=True, lean=2)
    x.turned("clest", turned)


def squints(x):
    """In from the left. She is down before he has arrived."""
    x.s.haste = 34.
    if x.t < .06:
        x.s.marks.update(pine=-98, clest=-66)
    there = 2.6
    if x.t < there:
        x.turned("clest")
    else:
        down(x)
        x.hers(eyes=not during(x.t, (there+.4, there+1.1)), dip=x.t > there+.4)


def no_pearls(x):
    """Left, right. Nothing."""
    down(x, x.t < 1.4)
    x.hers(eyes=not during(x.t, (.4, .9)), dip=x.t < 1.4, lean=2 if x.t < 1.4 else 1)


def not_floating(x):
    forage = x.at("We forage")
    down(x, False)
    x.hers(lean=0)
    x.his(eyes=x.t > forage-.2, dip=nods(x.t, .2))
    if x.t < forage:
        g.wag(x, "pine", 9, -10, 1, 5)
    else:                                    # he digs in the air
        x.his(lean=2)
        g.hand(x, "pine", 9 + 2*math.cos(x.t*9), -4 + 2*math.sin(x.t*9))


def not_enough(x):
    """She gets up for that one."""
    up = x.at("And")
    if x.t < up:
        down(x, False)
        x.hers(eyes=not during(x.t, (.1, .3)))
    else:
        x.hers(up=hop(x.t, up, 2), lean=1 if x.t > x.at("enough") else 0)
    x.says("clest", "?", (x.at("enough"), 99))


def whatever_else(x):
    count, cover = x.at("Materials"), x.at("We just")
    if x.t < count:
        g.shrug(x, "pine", .2)
    elif x.t < cover:
        g.wag(x, "pine", 9, -10, 1, 5)
    else:
        g.hand(x, "pine", 10, -6)
    x.says("pine", "silver", (x.at("the silver"), 99))
    x.hers(eyes=not during(x.t, (1.5, 1.62)), dip=nods(x.t, x.at("the silver")+.4))


def easy(x):
    x.hers(eyes=False, lean=-1, up=hop(x.t, .1, 2))
    g.shine(x, "clest")


def nothing_yet(x):
    """He looks at her hands. They are empty."""
    x.his(lean=1, eyes=not during(x.t, (.9, 1.02), (1.3, 1.42)))
    x.hers(eyes=x.t > .7)


def yet(x):
    """And in goes a hand."""
    dive = .8
    if x.t < dive:
        x.hers(lean=2)
        return
    down(x)
    x.hers(dip=x.t > dive+.2)
    g.hand(x, "clest", -11, -11 + 6*ease(x.t, dive, .18))
    for start in (dive+.15, dive+.75, dive+1.35):
        if 0 < x.t-start < .6:
            x.put(("splash", x.front("clest", -11), -6, (x.t-start, 0)))
    x.his(lean=-1 if x.t > dive+.15 else 0, eyes=not during(x.t, (dive+.15, dive+.5)))


# ---------------------------------------------------------------- back at the counter
def back_already(x):
    stall(x)
    x.s.haste = 30.
    if x.t < .06:
        x.s.marks.update(pine=70, clest=95)
    found = x.at("Found")
    if .2 < x.t < found:
        g.wave(x, "trader", 10, -15, 2, 12)
    x.pose("trader", lean=2 if x.t > found else 0)


def what_they_have(x):
    """Their bag, on the counter."""
    stall(x)
    x.put(("thing", SLID-1, ON_TOP-3, "bag"))


def toward_it(x):
    """Up it goes."""
    up, put = x.at("Put"), x.at("Put")+.35
    if x.t < put:
        stall(x)
        k = ease(x.t, up, .35)
        a = x.front("pine", 8)
        x.put(("thing", a + (SLID-1-a)*k, -5 - 8*math.sin(math.pi*k*.6) + (ON_TOP+5)*k, "bag"))
        x.his(away=1, eyes=not during(x.t, (.3, .42)))
    else:
        what_they_have(x)
        x.his(lean=1)
        x.pose("trader", up=hop(x.t, put, 1), dip=during(x.t, (put+.4, put+1.3)))


def all_of_it(x):
    """A finger, for each word."""
    what_they_have(x)
    we = x.at("We don't")
    if x.t < we:
        g.point(x, "clest", .1, .2, x.at("it"))
    x.hers(lean=2 if x.t < we else 0, eyes=x.t < we or x.t > we+.8)


def once_square(x):
    """He would not have asked."""
    what_they_have(x)
    right, pay = x.at("Right"), x.at("I'll pay")
    x.pose("trader", lean=-1 if x.t < right+.6 else 0, eyes=not during(x.t, (.2, .4)), dip=nods(x.t, right+.1))
    if x.t > pay:
        g.wag(x, "trader", 11, -12, 2, 6, x.at("else"))


def fair(x):
    what_they_have(x)
    x.his(eyes=False, dip=nods(x.t, .2))


# ---------------------------------------------------------------- square
def all_square(x):
    """A silver, held up to the light, and gone."""
    stall(x)
    square = x.at("We're")
    if x.t < square:
        g.hold(x, "trader", "silver coin", 11, -12 - 2*ease(x.t, .1, .2))
    elif x.t < square+.4:
        g.hold(x, "trader", "silver coin", 11 - 6*ease(x.t, square, .3), -12 + 5*ease(x.t, square, .3))
    x.pose("trader", dip=nods(x.t, square+.6))


def hate_owing(x):
    stall(x)
    hate = x.at("I hate")
    x.hers(dip=nods(x.t, .15), eyes=x.t < hate)


def mentioned(x):
    """He looks at her for as long as it takes."""
    stall(x)
    x.turned("pine", x.t > .2)
    x.his(eyes=not during(x.t, (.9, 1.02)))


def as_broke(x):
    """It takes her the whole sentence to get there."""
    stall(x)
    x.turned("pine")
    end, broke = x.at("to end up"), x.at("broke")
    x.hers(eyes=not during(x.t, (.3, .7)), dip=x.t > broke, lean=1 if end < x.t < broke else 0)
    if x.t > end:                            # an empty hand
        g.hand(x, "clest", 9, -6 + 2*ease(x.t, broke, .3))
    x.his(eyes=not during(x.t, (broke, broke+.7)))


def not_exactly(x):
    stall(x)
    x.turned("pine")
    you = x.at("You've")
    x.hers(dip=x.t < you, eyes=not during(x.t, (you+.3, you+.42)))
    if x.t > you:
        g.point(x, "pine", you, x.at("first"), far=(-7, -10), jab=-2)


def i_do(x):
    """The small light is still there."""
    stall(x)
    x.turned("pine")
    do = x.at("I do")
    g.hand(x, "clest", 8, -5)
    x.put(("light", x.front("clest", 8), -9, .4*ease(x.t, .2, .5)))
    x.hers(dip=x.t < do, blush=x.t > do, eyes=x.t < do+.5)
    x.his(eyes=x.t < do+.8, dip=nods(x.t, do+.9))


# ---------------------------------------------------------------- all of them
ACTS = {
    "owed": Act((the_silver, we_owe_it, hell_remember, i_heard, pearls, small_cloudy, hungry, not_our_rent, lets_go), {
        5: tuple(("the trader", .2*n, "coin", .3) for n in range(3)),
        6: (("consume", 0, "home_twinkle", .5),),
        8: (("Let's", .9, "home_swish", .4),)}, ("hut",), since=BARE, cast={**HOME, "clest": NEAR}),
    "no pearls": Act((squints, no_pearls, not_floating, not_enough, whatever_else, easy, nothing_yet, yet), {
        0: tuple((None, 2.8 + .9*n, "home_plip", .4) for n in range(2)),
        7: ((None, .95, "home_splash", .6), (None, 1.55, "home_plip", .5), (None, 2.15, "home_plip", .5))}, ("pond",), cast=BANK),
    "back already": Act((back_already, toward_it, all_of_it, once_square, fair), {
        1: (("Put", .35, "home_land", .8),),
        2: (("All", 0, "home_poke", .4),)}, ("city",), cast=SHOP),
    "square": Act((all_square, hate_owing, mentioned, as_broke, not_exactly, i_do), {
        0: ((None, .15, "coin", .5), ("We're", .2, "home_pop", .4)),
        5: ((None, .2, "home_twinkle", .4),)}, ("city",), cast=SHOP),
}
