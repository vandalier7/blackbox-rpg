"""The seventh quest as cutscenes: a woodcutter at the edge of the Looming Forest,
resin that sticks, a torch, and fifty copper.

One function per line, as in opening.py. The words are in quests/story.py
(LOOMING_1 to LOOMING_4).
"""
import math

from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .stage import Act
from .starting import camp

# ---------------------------------------------------------------- at the edge of the forest
EDGE = {"pine": -34, "clest": -8, "wren": 26}
STUMP = 26


def edge(x, sits=True, dark=False):
    """dark: she has her back to them, and her eyes on the trees."""
    x.s.behind.append(("thing", STUMP, -2, "stump"))
    if sits:
        x.pose("wren", stand=False, legs=True)
    else:
        x.s.marks["wren"] = STUMP-7          # (in front of it)
    x.turned("wren", dark)


def glaring(x):
    edge(x, dark=True)
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-96)
    x.pose("wren", lean=2 if x.t > x.at("glaring") else 0, eyes=not during(x.t, (1.2, 1.32), (3., 3.12)))


def any_sense(x):
    """She has heard them long ago."""
    edge(x, dark=x.t < .25)
    if x.t > .4:
        g.wag(x, "wren", 9, -10, 2, 6, x.at("if you"))


def theyre_trees(x):
    """All the way up, and down again."""
    edge(x)
    trees = x.at("They're")
    x.hers(lean=-1 if x.t < trees else 1, eyes=not during(x.t, (trees+.5, trees+.62)))
    if x.t > trees:
        g.hand(x, "clest", 9, -13)
    x.pose("wren", eyes=not during(x.t, (.8, .92)))


def eat_the_light(x):
    """There. And a small light that went out."""
    dropped, lost = x.at("I dropped"), x.at("lost")
    edge(x, dark=x.t < lost)
    if x.t < dropped:
        g.hand(x, "wren", -8 - 3*ease(x.t, .1, .2), -11)
    elif x.t < lost:
        k = ease(x.t, dropped, .6)
        g.hand(x, "wren", -9, -6)
        x.put(("light", x.front("wren", -10), -9 + 7*k, .4*(1-k)))
    x.pose("wren", dip=x.t > lost, eyes=x.t < lost or x.t > lost+.7)
    x.hers(lean=2 if during(x.t, (dropped, lost)) else 0)


def found_your_way(x):
    edge(x)
    something = x.at("That's")
    if x.t < something+.8:
        g.hand(x, "pine", 9, -7 - during(x.t, (something, something+.2)))
    x.his(eyes=x.t < something or x.t > something+.6, dip=nods(x.t, something))


def my_axe(x):
    """This is the part that hurts."""
    still = x.at("It's still")
    edge(x, dark=x.t > still)
    x.pose("wren", up=hop(x.t, .05, 2), eyes="tight" if x.t < .5 else True, lean=2 if x.t > still else 0)
    if x.t > still:
        g.hand(x, "wren", -8 - 3*ease(x.t, still, .2), -8)
    x.says("wren", "angry", (.05, still))


def go_get_it(x):
    edge(x)
    go = x.at("go")
    g.point(x, "clest", go-.1, go+.1, y=-9)
    x.hers(lean=1)
    x.pose("wren", eyes=not during(x.t, (.7, .82)))


def blind(x):
    edge(x)
    no = x.at("No,")
    x.pose("wren", eyes=x.t < no, lean=2 if x.t < no else -1)
    if x.t > no:
        g.wave(x, "wren", 9, -9, 2, 9)


def a_torch(x):
    """One, two. He has already built it, in his head."""
    edge(x)
    wood, resin = x.at("Some wood"), x.at("a bit")
    x.his(lean=1, eyes=not during(x.t, (.5, .62)))
    if x.t > .2:
        g.hand(x, "pine", 9, -9 - 2*during(x.t, (wood, wood+.18), (resin, resin+.18)))
    x.turned("clest", x.t > .5)              # (she wonders since when)


def for_me(x):
    """Up she gets."""
    edge(x, x.t < .5)
    x.pose("wren", up=hop(x.t, .5, 2), lean=1 if x.t > .9 else 0, eyes=not during(x.t, (1., 1.12)))
    x.turned("clest", x.t < .5)


def for_pay(x):
    """The hand was there first."""
    edge(x, False)
    g.hand(x, "clest", 9 + 2*ease(x.t, .05, .12), -5)
    x.hers(lean=1)


def clest_(x):
    edge(x, False)
    g.hand(x, "clest", 11, -5)
    x.his(lean=2)


def for_free(x):
    edge(x, False)
    nobody = x.at("Nobody")
    x.turned("clest")
    x.hers(up=hop(x.t, .05, 2), lean=1)
    if x.t > nobody:
        g.hand(x, "clest", -9, -8 + round(math.sin(x.t*8)))
    x.his(eyes=not during(x.t, (nobody+.8, nobody+1.5)))


def fair_enough(x):
    """She likes this one."""
    edge(x, False)
    fair, bring = x.at("Fair"), x.at("Bring")
    x.pose("wren", up=hop(x.t, .05, 3), eyes=x.t > fair, dip=nods(x.t, fair+.1))
    if x.t > bring:
        g.wag(x, "wren", 9, -9, 1, 5, x.at("and I'll"))
    x.hers(dip=nods(x.t, x.at("pay")+.2), eyes=not during(x.t, (1., 1.12)))


# ---------------------------------------------------------------- between the trees
FOUND = {"pine": -15, "clest": 15}


def their_wood(x, much=2):
    for dx, dy in ((-3, -2), (2, -6))[:much]:
        x.s.behind.append(("thing", -30+dx, dy, "log"))


def stuck(x, *pulls, far=9, y=-8):
    """The resin is hers. It thinks so too: she shakes the hand it sits on."""
    shaking = during(x.t, *pulls)
    a, b = far + (round(2*math.sin(x.t*26)) if shaking else 0), y + (round(1.5*math.cos(x.t*21)) if shaking else 0)
    g.hand(x, "clest", a, b)
    x.put(("thing", x.front("clest", a), b-3, "resin"))
    if shaking:
        x.hers(eyes="tight")


def should_do(x):
    drop = .7
    their_wood(x, 1 if x.t < drop else 2)
    if x.t < drop:
        k = ease(x.t, .15, drop-.15)**2
        x.put(("thing", -28, -14 + 8*k, "log"))
    x.turned("pine", x.t < drop+.3)
    x.his(dip=nods(x.t, drop+.4))
    stuck(x, (.5, 1.1), (1.5, 2.3))


def make_it_here(x):
    """No, she doesn't have a problem."""
    their_wood(x)
    stuck(x, (x.at("here")+.5, x.at("here")+1.3))
    if x.t < x.at("here")+.5:
        x.hers(lean=1)
    x.his(eyes=not during(x.t, (.6, .72)))


def not_here(x):
    """Two hands now. One of them wins, and is sorry."""
    their_wood(x)
    need, fire, lotus = x.at("I need"), x.at("A campfire"), x.at("or a")
    x.his(eyes=not during(x.t, (.1, .5)))
    if x.t > need:
        g.hand(x, "pine", 9, -9 - 2*during(x.t, (fire, fire+.18), (lotus, lotus+.18)))
    pull = ease(x.t, need, 1.2)
    if x.t < need:
        stuck(x)
    else:
        there = need+1.3                     # (and it is on the other hand)
        a = 9 + (4*pull if x.t < there else 4)
        x.hers(away=2, armed=False, eyes="tight" if x.t < there else True, lean=-1 if x.t < there else 0,
               dip=x.t > there+.3)
        x.put(("hand", x.front("clest", 5), -7, None), ("thing", x.front("clest", 6 + 2*pull if x.t < there else a), -10, "resin"),
              ("hand", x.front("clest", a), -7, None))


# ---------------------------------------------------------------- by the fire
def torch(x, who, far=8, y=-6, name="torch"):
    x.pose(who, away=1, armed=False)
    x.put(("thing", x.front(who, far), y-4, name), ("hand", x.front(who, far), y, None))


def twists_it(x):
    """In it goes. Then around, with his tongue out, nearly."""
    camp(x, .2, True)
    split, twist = x.at("into"), max(x.at("twists"), 2.4)
    x.his(eyes=not during(x.t, (split+.5, split+.62)), lean=1)
    if x.t < split:
        torch(x, "pine", 8, -5, "stick")
        k = ease(x.t, .3, max(.2, split-.3))
        x.put(("thing", x.front("pine", 12-4*k), -18 + 4*k, "resin"), ("hand", x.front("pine", 14-4*k), -17 + 4*k, None))
        x.his(away=2)
    else:
        turning = during(x.t, (twist, twist+1.4))
        torch(x, "pine", 8, -5)
        x.his(away=2, eyes="tight" if turning else True)
        x.put(("hand", x.front("pine", 8 + (round(2*math.sin(x.t*14)) if turning else 0)), -13, None))
    x.hers(lean=2 if x.t > split else 1, eyes=not during(x.t, (1.6, 1.72)))


def thats_it(x):
    camp(x, .2, True)
    torch(x, "pine")
    x.hers(lean=2, eyes=not during(x.t, (.7, .82)))


def disappointed(x):
    """He holds it up. It has a good side."""
    camp(x, .2, True)
    torch(x, "pine", 8, -6 - 3*ease(x.t, .1, .25))
    x.his(lean=1)


def mildly(x):
    camp(x, .2, True)
    torch(x, "pine")
    mild, dont = x.at("Mildly"), x.at("Don't")
    x.hers(eyes=not during(x.t, (mild-.1, dont)), lean=-1 if mild < x.t < dont else 1 if x.t > dont else 0)
    if x.t > dont:
        g.wag(x, "clest", 9, -10, 2, 6, x.at("your head"))
    x.says("pine", "smile", (x.at("Neat")+.4, 99))


def get_paid(x):
    """There is a word that gets her up."""
    paid = x.at("paid")
    up = x.t > paid
    camp(x, .2, not up)
    if up:
        x.s.behind += [("thing", spot, -2, "seat") for spot in (-11, 11)]
        x.hers(up=hop(x.t, paid, 4))
    if x.t > paid+.5:
        x.s.haste, x.s.marks["clest"] = 36., 88
    x.his(eyes=not during(x.t, (.1, x.at("Let's"))))
    if x.t > paid+1.2:                       # (the torch goes with him)
        x.s.marks["pine"] = 82
        x.his(away=1)
        x.put(("thing", lambda at: at["pine"]+8, -10, "torch"), ("hand", lambda at: at["pine"]+8, -6, None))
    else:
        torch(x, "pine")


# ---------------------------------------------------------------- fifty copper
def back_there(x):
    x.s.behind.append(("thing", STUMP+6, -2, "stump"))


BACK = {"pine": -38, "clest": -12, "wren": 20}


def flame(x, far=8, y=-6):
    """Hers, and it burns."""
    k = 1 if x.play.line > 5 else ease(x.t, lit(x.play), .5)
    torch(x, "wren", far, y, ("torch lit", "torch lit 2")[int(x.t*8) % 2] if k else "torch")
    if k:
        x.put(("light", x.front("wren", far), y-8, .55*k))


def lit(play):
    return play.when("lights")+.4


def turns_it(x):
    back_there(x)
    torch(x, "wren", 9)
    x.pose("wren", lean=1, dip=nods(x.t, .8, 1.6), eyes=not during(x.t, (1.2, 1.32)))


def not_bad(x):
    back_there(x)
    torch(x, "wren", 9, -6)
    x.pose("wren", dip=nods(x.t, .15, .5))


def found_resin(x):
    """In case anybody was wondering."""
    back_there(x)
    torch(x, "wren", 9)
    x.hers(eyes=x.t < .3, lean=-1, up=hop(x.t, .1, 2))
    g.hand(x, "clest", 4, -6)
    g.shine(x, "clest")


def off_her_hands(x):
    """He shows how that looked."""
    back_there(x)
    torch(x, "wren", 9)
    took = x.at("It took")
    x.his(dip=nods(x.t, .15), eyes=not during(x.t, (.1, .4)))
    if x.t > took:
        g.wave(x, "pine", 9, -9, 2, 22 if x.t < x.at("off") else 0)
    x.turned("clest", x.t > took+.2)
    x.says("clest", "!", (took+.2, took+1.))
    x.pose("wren", eyes=not during(x.t, (took+.9, took+1.02)))


def a_minute(x):
    back_there(x)
    torch(x, "wren", 9)
    x.turned("clest", x.t < .9)
    x.hers(eyes="tight" if x.t < .5 else x.t > 1.2, up=hop(x.t, .05, 2), blush=True)
    x.his(eyes=not during(x.t, (.7, 1.2)))


def lights_it(x):
    back_there(x)
    at = lit(x.play)
    flame(x, 9, -7)
    if at-.35 < x.t < at+.1:                 # a spark, and another
        x.put(*(("spark", x.front("wren", 9) + i, -17 + j, None) for n, (i, j) in enumerate(((-2, 0), (2, -2), (0, -3))) if int(x.t*16) % 3 == n))
    trees = x.at("The trees")
    x.turned("wren", x.t > trees+.3)
    if x.t > trees+.3:
        x.s.props = [prop for prop in x.s.props if prop[0] not in ("thing", "hand", "light")]
        flame(x, -9, -8)
    x.hers(eyes="tight" if during(x.t, (at, at+.3)) else True, lean=-1 if during(x.t, (at, at+.6)) else 0)
    x.his(eyes=not during(x.t, (at, at+.3)))


def my_path(x):
    """She looks at it a little longer than she has to."""
    back_there(x)
    here = x.at("Here")
    x.turned("wren", x.t < here)
    flame(x, -9 if x.t < here else -8, -8)
    if x.t > here:                           # (the light stays in her other hand)
        x.pose("wren", away=2)
        x.put(("hand", x.front("wren", 9), -6, None))
    x.hers(eyes=not during(x.t, (.9, 1.02)), lean=1 if x.t > here else 0)


def fifty_copper(x):
    back_there(x)
    flame(x, -8, -8)
    press = .5
    x.pose("wren", away=2, lean=1)
    g.count_coins(x, "clest", press, 5, 12)
    if x.t < press+.9:
        x.put(("hand", x.front("wren", 10), -12 + 2*during(x.t, *((press+.14*n, press+.14*n+.07) for n in range(5))), None))
    x.hers(lean=1, eyes=not during(x.t, (1.8, 1.92)))


def copper(x, far=9, y=-7):
    """The pile in her hand."""
    g.hand(x, "clest", far, y)
    x.put(*(("coin", x.front("clest", far)-2 + n % 2, y-4 - 2*n, None) for n in range(5)))


def fifty(x):
    """She counted. Twice."""
    back_there(x)
    flame(x, -8, -8)
    copper(x)
    x.hers(dip=nods(x.t, .1, .4))


def not_rich(x):
    back_there(x)
    flame(x, -8, -8)
    copper(x)
    x.his(lean=1, eyes=not during(x.t, (.3, .7)))


def not_yet(x):
    back_there(x)
    flame(x, -8, -8)
    x.turned("clest", x.t < 1.4)
    if x.t < .7:
        copper(x, -9)
    x.hers(up=hop(x.t, .1, 2), eyes=x.t < .8 or x.t > 1.3)
    x.says("pine", "smile", (.9, 99))


def watch_yourselves(x):
    """The flame goes down between them, and so does her voice."""
    back_there(x)
    forest = x.at("The forest")
    flame(x, 9, -6)
    x.pose("wren", lean=2 if x.t > forest else 1, eyes=not during(x.t, (forest-.3, forest-.1)))
    x.his(lean=-1 if x.t > forest+.5 else 0, eyes=not during(x.t, (1., 1.12)))


def neither_do_i(x):
    back_there(x)
    flame(x, 9, -6)
    x.hers(eyes=x.t < x.at("do")+.5, lean=2 if x.t < x.at("do")+.5 else 0)
    x.pose("wren", up=hop(x.t, 1., 2), lean=-1 if x.t > 1. else 0)


# ---------------------------------------------------------------- all of them
ACTS = {
    "turn back": Act((glaring, any_sense, theyre_trees, eat_the_light, found_your_way, my_axe, go_get_it, blind, a_torch, for_me, for_pay, clest_,
                      for_free, fair_enough), {
        3: (("I dropped", .6, "home_land", .5),),
        6: (("go", 0, "home_poke", .4),)}, ("meadow",), patch="trees", cast=EDGE),
    "sticky": Act((should_do, make_it_here, not_here), {
        0: ((None, .7, "home_land", .9), (None, 1.5, "home_squish", .3)),
        1: (("here", .5, "home_squish", .3),),
        2: (("I need", 1.3, "home_pop", .5),)}, ("meadow",), patch="trees", cast=FOUND),
    "a torch": Act((twists_it, thats_it, disappointed, mildly, get_paid), {
        0: (("into", 0, "home_squish", .6), ("twists", .2, "home_scrub", .4)),
        4: (("paid", .5, "home_swish", .4),)}, ("camp",), patch="trees"),
    "fifty": Act((turns_it, not_bad, found_resin, off_her_hands, a_minute, lights_it, my_path, fifty_copper, fifty, not_rich, not_yet,
                  watch_yourselves, neither_do_i), {
        5: ((None, lit, "home_puff", .7), (None, lambda play: lit(play)+.2, "home_glow", .5)),
        7: tuple((None, .5 + .14*n, "coin", .4) for n in range(5))}, ("meadow",), patch="trees", cast=BACK),
}
