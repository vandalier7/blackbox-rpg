"""The rest of the first quest as cutscenes: firewood, the camp, the bulbs,
and a dinner that is either toasted or burnt.

One function per line, as in opening.py. The words are in quests/main.py. The
fire burns on the left, behind Pine, and wherever he goes, the smoke has the
same idea.
"""
import math

from . import attacks, moves
from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .stage import HERS, HIS, Act

FIRE = -33                                   # the middle of the campfire
PILE = 0                                     # where the wood lies
WIDE = 17                                    # they stand this far from it

# ---------------------------------------------------------------- tools
def camp(x, wind=.25, sit=False):
    """By the fire. wind: how much of the smoke finds Pine."""
    x.s.behind.append(("fire", FIRE, 0, None))
    x.s.props.append(("smoke", FIRE, -11, wind))
    if sit:
        x.s.behind += [("thing", HIS, -2, "seat"), ("thing", HERS, -2, "seat")]
        x.his(stand=False, legs=True)
        x.hers(stand=False, legs=True)


# ---------------------------------------------------------------- firewood
def pile(x, much=3):
    x.s.marks.update(pine=-WIDE, clest=WIDE)
    for dx, dy in ((-5, -2), (5, -2), (0, -6))[:much]:
        x.s.behind.append(("thing", PILE+dx, dy, "log"))


def enough(x):
    """The last one lands on top."""
    pile(x, 2 if x.t < .75 else 3)
    if x.t < .75:
        k = ease(x.t, .15, .6)**2
        x.s.props.append(("thing", PILE, -13 + 7*k, "log"))
        if x.t < .3:
            x.his(away=1)
            x.s.props.append(("hand", PILE-3, -10, None))
    if .75 < x.t < 1.1:
        x.s.props += [("puff", side*8, -3, (x.t-.75, n)) for side in (-1, 1) for n in range(2)]
    x.his(eyes=x.t < 1.2, lean=-1 if x.t > 1.2 else 0)
    x.hers(up=hop(x.t, .78, 2), lean=1 if x.t > 1.1 else 0)


def damp(x):
    """Watch. Like this."""
    pile(x)
    press, cold = x.at("press"), x.at("If it's")
    x.hers(eyes=x.t > .6 or "tight", lean=2 if x.t > press-.4 else 0)
    if x.t > press-.4:
        k = ease(x.t, press-.4, .25)
        g.press(x, "clest", 9 + 5*k, -11, (press, press+.3), (cold, cold+.3), (cold+.6, cold+.9))
        for at in (press, cold, cold+.6):
            if at < x.t < at+.6:
                x.s.props.append(("splash", PILE+2, -9, (x.t-at, 0)))
    x.his(lean=2 if x.t > press else 0, eyes=not during(x.t, (cold+.4, cold+.52)))
    x.says("clest", "!", (.05, .9))


def noted(x):
    """He presses it too. It answers."""
    pile(x)
    at = x.at("Noted")
    if x.t < at+1.4:
        g.press(x, "pine", 14, -11, (at-.15, 99))
    if at < x.t < at+.6:
        x.s.props.append(("splash", PILE-8, -10, (x.t-at, 1)))
    x.his(eyes="tight" if x.t > at else True, lean=2 if x.t < at else -1, up=hop(x.t, at, 2))
    x.hers(eyes=x.t < at+.7, lean=-2 if x.t > at+.7 else 0)
    x.says("clest", "smile", (at+.8, 99))


# ---------------------------------------------------------------- the camp
def forever(x):
    camp(x)
    k = ease(x.t, .1, .2) - ease(x.t, 1.4, .3)
    if k > .1:                               # he wipes his forehead
        g.wave(x, "pine", 5, -4 - 7*k, -3, 9)
    x.his(eyes=False if x.t < 1.5 else True, lean=-2 if x.t < 1.4 else 0)


def in_the_wind(x):
    blow = x.at("built")
    camp(x, .25 + .4*ease(x.t, blow, .6))
    x.hers(lean=2 if x.t > .3 else 0, eyes=not during(x.t, (.1, .5)))
    x.says("clest", "smoke", (blow, 99))
    if x.t > blow:
        k = ease(x.t, blow, .2)
        g.hand(x, "clest", 8 + 3*k, -9 - round(math.sin(x.t*8)))
    x.his(left=during(x.t, (x.at("wind"), 99)))


def said(x):
    camp(x)
    at = x.at("pick")
    x.his(lean=2 if x.t > .2 else 0)
    if x.t > at-.3:
        g.point(x, "pine", at, at, at+.35, far=(10, 10), y=-7)
    x.hers(lean=-1 if x.t > at else 0)


def moved_it(x):
    """She did. Over there. He moved it."""
    you = x.at("You")
    camp(x)
    x.hers(eyes=False if x.t < you else "tight" if x.t < you+.4 else True, up=hop(x.t, you, 3), lean=2 if x.t > you else -1)
    if x.t < you:
        g.hand(x, "clest", -11, -8)        # (that way)
    else:
        g.wag(x, "clest", 10, -8)
    x.says("clest", "angry", (you, 99))
    x.his(lean=-2 if x.t > you else 0, eyes=not during(x.t, (you, you+.2)))


def over_there(x):
    camp(x)
    x.his(left=x.t > .3, eyes=x.t < x.at("better") or x.t > x.at("better")+.7)
    x.hers(lean=1)
    x.says("pine", "...", (.2, x.at("looked")))


def smoke(x):
    """The smoke has been waiting for this."""
    at = x.at("He coughs")
    camp(x, .25 + .75*ease(x.t, .2, .9))
    x.his(left=x.t < .9, eyes="tight" if x.t > 1. else True)
    g.cough(x, "pine", at, at+.55, at+1.3)
    x.hers(eyes=x.t < at+.6, lean=-2 if x.t > at+.6 else 0)
    x.says("clest", "smile", (at+.7, 99))


def go_get(x):
    camp(x, 1 - .7*ease(x.t, 0, 1.6))
    if x.t < x.at("out here"):               # out of his face, please
        g.wave(x, "pine", 5, -10)
        x.his(eyes="tight")
    x.says("pine", "sprite", (x.at("sprites"), x.at("Go")))
    x.says("pine", "raw bulb", (x.at("Go"), 99))
    x.hers(eyes=not during(x.t, (1., 1.15)))


def for_dinner(x):
    camp(x)
    x.says("clest", "sprite", (x.at("Sprites"), 99))
    x.hers(eyes=x.t < x.at("For dinner") or x.t > x.at("For dinner")+.9, dip=x.t > x.at("dinner"))


def shoo(x):
    """Off she goes. He minds the fire. The fire minds him."""
    away = x.at("mind")
    camp(x, .25 + .75*ease(x.t, away+1.6, .5))
    if x.t < away+.4:
        g.wave(x, "pine", 12, -7, 2, 12)
    x.hers(left=x.t < .5)
    g.walk_off(x, "clest", .7)
    x.his(left=x.t > away+1.)
    g.cough(x, "pine", away+2.4, away+2.9)


# ---------------------------------------------------------------- the bulbs
SPOTS = (-6, 0, 6)                           # where they land


def bulbs(x, n=3):
    x.s.props += [("thing", at, -1, "bulb") for at in SPOTS[:n]]


def three(x):
    """She is back, and she throws them at his feet."""
    camp(x)
    g.walk_in(x, "clest")
    throw = max(1.3, x.at("Three"))
    g.throw(x, "clest", "bulb", throw, SPOTS)
    x.hers(lean=-2 if x.t > throw+1 else 0, eyes=x.t < throw+1)
    x.his(lean=1 if x.t > throw else 0, left=x.t < .7)


def wow(x):
    camp(x)
    bulbs(x)
    x.his(up=hop(x.t, .05), lean=2 if x.t > .4 else 0)
    x.says("pine", "!", (.05, 1.2))
    x.hers(eyes=x.t > .5, lean=-2)


def regret(x):
    """She knows this vegetable. They have history."""
    camp(x)
    bulbs(x, 2)
    dirt, sorry = x.at("dirt"), x.at("and regret")
    if x.t < sorry+.3:
        g.hold(x, "clest", "bulb", 8, -8 + (1 if x.t > dirt else 0))
    else:
        x.s.props.append(("thing", SPOTS[2], -1, "bulb"))
    x.hers(eyes=False if during(x.t, (dirt, sorry)) else True, left=x.t < sorry, dip=x.t > dirt, lean=1 if x.t < dirt else 0)
    x.his(eyes=not during(x.t, (dirt+.5, dirt+.62)))


def saddest(x):
    camp(x)
    bulbs(x)
    x.hers(left=False, dip=x.t < 1.6)
    x.his(eyes=not during(x.t, (.1, .25)), lean=1 if x.t > x.at("vegetable") else 0)
    x.says("pine", "raw bulb", (x.at("review"), 99))


def accurate(x):
    camp(x)
    bulbs(x)
    x.hers(eyes=False, dip=nods(x.t, .3, .6), lean=-1)


def give_me(x):
    """One, two, three."""
    camp(x)
    at = x.at("those")
    g.gather(x, "pine", "bulb", at, SPOTS)
    x.his(eyes=x.t < x.at("taste") or x.t > x.at("something")+.5)
    x.says("pine", "radish", (x.at("taste"), 99))
    x.hers(up=hop(x.t, at, 2))


def blaming(x):
    """The finger. Right there."""
    camp(x)
    at = x.at("I'm")
    if x.t > at-.1:
        g.point(x, "clest", at, x.at("you."), far=(5, 13), jab=1, quick=.12)
    x.hers(lean=2 if x.t > .2 else 0)
    x.says("clest", "skull", (x.at("sick"), 99))
    x.his(lean=-1 if x.t > at else 0)


def always_blame(x):
    camp(x)
    g.shrug(x, "pine", .2, .7)
    x.hers(lean=1)


def always_there(x):
    """...She hears herself say it."""
    camp(x)
    over = x.at("there") + .7
    x.hers(left=x.t < over, eyes=not during(x.t, (over+.3, over+1.)), dip=x.t > over+.3, lean=2 if x.t < over else 0, up=hop(x.t, over, 2))
    x.says("clest", "!", (over-.1, over+.7))
    x.his(eyes=not during(x.t, (over+.8, over+.92)), lean=1 if x.t > over+1.3 else 0)
    x.says("pine", "...", (over+1.2, 99))


# ---------------------------------------------------------------- burnt, or golden
def toasted(x, far, y=-7.):
    g.hold(x, "pine", "toasted", far, y)


def here(x):
    camp(x, .25, True)
    toasted(x, 4 + 6*ease(x.t, .1, .25))
    x.his(lean=1)
    x.hers(lean=1 if x.t > .8 else 0)


def burnt(x):
    camp(x, .25, True)
    toasted(x, 10)
    x.hers(lean=-2 if x.t > .4 else 1, eyes=not during(x.t, (.4, .55)))
    x.s.props.append(("smoke", -1, -13, 0))
    x.says("clest", "...", (.05, x.at("That's")))


def golden(x):
    """This side. No, this side."""
    eat = x.at("Eat")
    camp(x, .25, True)
    turn = during(x.t, (x.at("golden"), x.at("golden")+.2), (x.at("places"), x.at("places")+.2))
    toasted(x, 10 + 3*ease(x.t, eat, .15), -7 - 2*turn)
    if x.at("golden") < x.t < x.at("In"):
        x.s.props += [("spark", -1+i, -12+j, None) for n, (i, j) in enumerate(((-4, 0), (4, -2), (0, -5))) if int(x.t*5+n) % 3 == 0]
    x.his(lean=2 if x.t > eat else 0, left=during(x.t, (x.at("In"), eat-.1)))
    x.hers(lean=-2)


def day_in_bed(x):
    camp(x, .25, True)
    toasted(x, 7)
    bed = x.at("in bed")
    x.hers(eyes=x.t < bed or "tight", lean=2 if x.t < bed else 0, dip=x.t > bed)
    x.says("clest", "mushroom", (x.at("mushroom"), bed))
    if x.t > bed:
        g.dizzy(x, "clest")
    x.his(left=during(x.t, (bed+.6, 99)))


def different(x):
    camp(x, .25, True)
    toasted(x, 7, -6 - hop(x.t, 0, 3))
    x.his(up=hop(x.t, 0) + hop(x.t, x.at("different"), 2), lean=2 if x.t > .3 else 0)
    x.says("pine", "blue mushroom", (x.at("different"), 99))
    x.hers(eyes=x.t > .3)


def same(x):
    camp(x, .25, True)
    loud = x.at("SAME")
    toasted(x, 6)
    x.hers(up=hop(x.t, 0, 2) + hop(x.t, loud, 5, .34), eyes="tight" if during(x.t, (loud, loud+.8)) else True, lean=2)
    x.says("clest", "angry", (.05, loud))
    x.says("clest", "mushroom", (loud, 99))
    x.his(lean=-2 if x.t > loud else 0, eyes=not during(x.t, (loud, loud+.25)))


def similar(x):
    """He looks at the fire. The fire has no opinion."""
    camp(x, .25 + .5*ease(x.t, 1.6, .4), True)
    toasted(x, 7)
    x.his(left=x.t > .2)
    x.says("pine", "...", (.1, x.at("very")))
    x.says("pine", "mushroom", (x.at("very"), 99))
    x.hers(lean=2)


# ---------------------------------------------------------------- dinner
def eats(x):
    """Reluctantly."""
    camp(x, .25, True)
    bite = 1.9
    if x.t < .5:
        toasted(x, 10)
    g.eat(x, "clest", "toasted", "bitten", .5, bite, 1.1)
    x.hers(eyes=x.t < 1.2 or "tight" if x.t < bite+.8 else True, lean=-2 if x.t < 1.4 else 1 if x.t < bite+.2 else 0)
    x.his(lean=2 if x.t > 1. else 0)


def like_radish(x):
    camp(x, .25, True)
    x.hers(eyes=not during(x.t, (.1, .5)), dip=during(x.t, (.1, .5)))
    x.says("clest", "radish", (x.at("radish"), 99))
    x.his(lean=2)


def told_you(x):
    camp(x, .25, True)
    x.his(eyes=False, lean=-2, dip=nods(x.t, .4))
    x.hers(lean=1)


def fine(x):
    """Loud. Loud. Then the truth, to the bushes."""
    camp(x, .25, True)
    no, ok = x.at("NOT"), x.at("...Fine")
    x.hers(up=hop(x.t, no, 4), eyes="tight" if during(x.t, (no, no+.6)) else x.t < ok or x.t > ok+1, lean=2 if x.t < ok else 0,
           left=x.t < ok, dip=x.t > x.at("It's good"))
    x.says("clest", "angry", (no, x.at("You said")))
    x.says("clest", "radish", (x.at("You said"), ok))
    x.his(eyes=not during(x.t, (no+.7, no+.82)), lean=1 if x.t > ok else 0)


def again(x):
    camp(x, .25, True)
    x.his(lean=2, dx=1 if x.t > .3 else 0)
    x.hers(left=False, up=hop(x.t, .5, 2))
    x.says("pine", "smile", (.4, 99))


def better(x):
    camp(x, .25, True)
    x.hers(left=x.t > x.at("dirt"), eyes=x.t > x.at("than"), dip=x.t < .5)
    x.his(lean=2)


def take_it(x):
    camp(x, .25, True)
    x.his(eyes=False, dip=nods(x.t, .3, .7))
    x.hers(eyes=not during(x.t, (.9, 1.05)))


def another(x):
    """An empty hand says the rest."""
    camp(x, .25, True)
    ask = x.at("Cook")
    x.hers(left=x.t > x.at("Hey"), lean=2 if x.t > ask else 0)
    if x.t > ask:
        g.wag(x, "clest", 8 + 3*ease(x.t, ask, .2), -6, 1, 5)
    x.says("clest", "radish", (ask, 99))


def welcome(x):
    camp(x, .25, True)
    x.his(eyes=False, lean=-1)
    x.says("pine", "smile", (.2, 99))
    x.hers(up=hop(x.t, .9, 2), eyes=x.t < .9 or x.t > 1.2)


def up_in_arms(x, at=None, low=0.):
    """Off the log, and the point at his nose. It worked so well last time."""
    camp(x, .25, True)
    x.hers(stand=True, legs=False)
    if at is None:
        g.blade(x, "clest", 1., low)
    else:
        g.threat(x, "clest", at)


def drawn(play):
    """The second at which the point is at his nose."""
    made = moves.quick(play.weapon, "draw", g.QUICK)
    return play.when("thanks") - .25 + (attacks.length(made) if made else 0)


def no_thanks(x):
    at = x.at("thanks")
    if x.t < at-.25:
        camp(x, .25, True)
        g.shout(x, "clest", at, (.05,))
    else:
        up_in_arms(x, at-.25)
        x.hers(up=hop(x.t, at-.25, 3))
    x.says("clest", "angry", (.1, 99))


def mhm(x):
    """He has an answer to that. It is another radish, right on the tip."""
    at = 1.15
    k = ease(x.t, .7, .3)
    down = ease(x.t, at+1.1, .5)
    up_in_arms(x, low=.35*down)
    x.his(eyes=not during(x.t, (.15, .3)))
    if x.t < at:
        if x.t > .5:
            g.hold(x, "pine", "toasted", 3 + 4*k, -5)
    else:
        x.s.props.append(("thing", *g.on_tip(x, "clest", .35*down), "toasted"))
        if x.t < at+.5:
            g.hand(x, "pine", 6, -4)
        x.hers(eyes=not during(x.t, (at+.5, at+.65)), dip=down > .5)
        x.says("clest", "?", (at+.15, at+1.1))
        x.says("clest", "...", (at+1.1, 99))


# ---------------------------------------------------------------- all of them
MEADOW = ("meadow",)
CAMP = ("camp",)
ACTS = {
    "wood": Act((enough, damp, noted), {
        0: ((None, .75, "home_land", .9),),
        1: (("press", 0, "home_plip", .5), ("If it's", 0, "home_plip", .5), ("If it's", .6, "home_plip", .5)),
        2: (("Noted", 0, "home_splash", .5),)}, MEADOW),
    "camp": Act((forever, in_the_wind, said, moved_it, over_there, smoke, go_get, for_dinner, shoo), {
        1: (("built", 0, "home_puff", .5),),
        2: (("pick", 0, "home_poke", .3),),
        5: ((None, .3, "home_puff", .6), ("He coughs", 0, "home_pine_no", .5), ("He coughs", .55, "home_pine_no", .4), ("He coughs", 1.3, "home_pine_no", .4)),
        8: (("mind", 1.8, "home_puff", .5), ("mind", 2.4, "home_pine_no", .5), ("mind", 2.9, "home_pine_no", .4))}, CAMP),
    "bulbs": Act((three, wow, regret, saddest, accurate, give_me, blaming, always_blame, always_there), {
        0: tuple((None, 1.7+.16*n, "home_land", .7) for n in range(3)),
        2: ((None, .05, "home_pop", .4), ("and regret", .3, "home_land", .5)),
        5: tuple(("those", .22*n, "home_pop", .5) for n in range(3)),
        6: (("I'm", .05, "home_poke", .5),)}, CAMP),
    "burnt": Act((here, burnt, golden, day_in_bed, different, same, similar), {
        0: ((None, .1, "home_swish", .3),),
        1: ((None, .8, "home_puff", .4),),
        2: (("golden", 0, "home_twinkle", .4), ("Eat", 0, "home_swish", .3)),
        3: (("in bed", 0, "home_dizzy", .4),)}, CAMP),
    "dinner": Act((eats, like_radish, told_you, fine, again, better, take_it, another, welcome, no_thanks, mhm), {
        0: ((None, .5, "home_swish", .3), (None, 1.9, "home_munch1", .6), (None, 2.45, "home_clest_munch1", .5), (None, 2.95, "home_clest_munch2", .5)),
        9: ((None, drawn, "daggerSlash", .8),),
        10: ((None, 1.15, "home_squish", .7),)}, CAMP, armed=(10,)),
}
