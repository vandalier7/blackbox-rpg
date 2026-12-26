"""The opening as a cutscene: what the two do while they argue about a boar.

One function per line of the talk; the words are in quests/story.py. How this
works is in stage.py, and the gestures anybody can do are in gestures.py: only
what belongs to one line alone is drawn here.
"""
import math

from . import attacks, moves
from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .stage import HERS, PACE, TRAVEL, Act


def street(x):
    """Down the street, side by side."""
    x.s.walk = x.t < TRAVEL/PACE
    x.hers(left=not x.s.walk)


def broke(x):
    x.his(eyes=x.t > x.at("We don't"))
    x.hers(dip=x.t > x.at("have"))


def coins(x):
    """She heard them. Right there."""
    x.hers(up=hop(x.t, 0), lean=2 if x.t > .4 else 0)
    go = x.at("You've")
    g.poke(x, "clest", go, x.at("'em") + .5, *map(x.at, ("coins", "heard", "'em")))
    x.his(eyes="tight" if during(x.t, (go+.2, go+.4)) else True)


def meant(x):
    """His hand goes over the coins."""
    g.hand(x, "pine", 3, -4)
    x.his(eyes=x.t > .7)
    cut = x.at("knife")
    x.hers(up=hop(x.t, cut, 2), lean=1 if x.t > cut else 0)
    x.says("clest", "!", (cut, 99))


def stuck(x):
    """Loud, then not so loud."""
    quiet = x.at("...")
    if x.t < quiet:
        g.shout(x, "clest", quiet, (0,), (x.at("lose"), 2))
        x.says("clest", "angry", (.1, quiet))
    else:                                    # she studies the other end of the street
        x.hers(left=False, dip=x.t > x.at("stuck"), eyes=not during(x.t, (quiet+.1, quiet+.5)))
        x.says("clest", "...", (quiet, x.at("stuck")))
        x.says("clest", "stuck boar", (x.at("boar"), 99))


def deadpan(x):
    x.hers(left=False, dip=True)
    x.his(eyes=not during(x.t, (.15, .3)), lean=1 if x.t > .8 else 0)
    x.says("pine", "stuck boar", (x.at("In"), 99))


def fast(x):
    """It ran like this. Her hand is the boar."""
    x.hers(away=1, lean=1 if x.t > .3 else 0, eyes=x.t < x.at("knife") or x.t > x.at("knife")+.9)
    g.scurry(x, "clest", x.at("Fast"), x.at("Fast")+.6)
    x.says("clest", "stuck boar", (x.at("knife"), 99))
    x.his(eyes=not during(x.t, (x.at("knife")+.6, x.at("knife")+.75)))


def rare(x):
    """One extremely rare Keeper, one extremely rare Seeker."""
    second = x.at("Clest")
    x.s.spot = "pine" if x.t < second else "clest"
    x.hers(left=False if x.t < second-.2 else True)
    if x.s.spot == "clest":                  # she has always known
        x.hers(lean=-2, eyes=x.t < second+.5, up=hop(x.t, second+.1, 2))
        g.shine(x, "clest", ((-10, -14), (9, -18), (10, -6), (-8, -20)))
    else:
        x.his(eyes=not during(x.t, (1., 1.12), (1.3, 1.42)))


def lost(x):
    x.his(lean=2 if x.t > .1 else 0)


def not_lost(x):
    go = x.at("The boar")
    x.hers(eyes="tight" if x.t < go else x.t > go+1.6, lean=2 if x.t < go else -2, up=hop(x.t, 0), left=True)
    x.says("clest", "angry", (.05, go))
    x.says("clest", "boar", (go, 99))
    x.his(eyes=not during(x.t, (go+.9, go+1.05)))


def buys(x):
    """The picture goes dark; when it is back, he holds it out to her."""
    x.s.dark = .5 < x.t < 2.2
    if x.t > 1.4:
        g.present(x, "pine", 11, -6)
        x.says("clest", "!", (2.5, 3.6))
        x.hers(up=hop(x.t, 2.5, 2))
    else:
        x.his(left=x.t > .2)


def balance(x):
    """She weighs it. She has notes."""
    k = ease(x.t, .05, .25)
    weigh = round(1.5*math.sin(x.t*8)) if during(x.t, (.4, x.at("balanced"))) else 0
    x.hers(lean=1, eyes=x.t < x.at("wrong"))
    if k < 1:                                # (on its way from his hand to hers)
        g.present(x, "clest", 10 - 2*k, -6)
    else:
        g.wield(x, "clest", "upright", weigh)
    if x.t < .3:
        x.his(away=1)


def cheapest(x):
    g.shrug(x, "pine", .15, .6)
    x.hers(lean=1)


def still_wrong(x):
    """Two cuts through the air. Wrong. Wrong."""
    cuts = x.at("still"), x.at("still")+.45
    x.hers(left=x.t < cuts[0]-.2 or x.t > x.at("wrong"), eyes=x.t < x.at("wrong") or x.t > x.at("wrong")+.6)
    g.practice(x, "clest", *cuts)
    x.hers(dip=x.t > x.at("wrong"))


def thanks(x):
    """She puts it away, and looks at him."""
    x.his(lean=2 if x.t > .1 else 0)
    g.put_away(x, "clest")
    x.hers(dip=x.t < .5)
    x.says("clest", "...", (x.at("thank"), 99))


def drawn(play):
    """The second at which the point is in his face."""
    made = moves.quick(play.weapon, "draw", g.QUICK)
    return play.when("No") + (attacks.length(made) if made else 0)


def assessment(x):
    """He doesn't even blink."""
    no = x.at("No")
    x.hers(up=hop(x.t, 0)+hop(x.t, no, 2, .2), eyes=x.t < .1 or x.t > no or "tight")
    x.says("clest", "!", (.05, no))
    if x.t > no:
        g.threat(x, "clest", no)
        if x.t > drawn(x.play)+1 and int(x.t*3) % 5 == 0:
            x.s.props.append(("spark", -2, -9, None))
        x.says("clest", "angry", (no+.1, 99))


def copper(x):
    """One finger moves it out of his face. Then he counts."""
    push, count = x.at("Five")-.25, x.at("copper")
    g.push_aside(x, "pine", push, "clest")
    x.his(eyes=not during(x.t, (.1, .22)))
    if during(x.t, (push+.8, x.at("I'll"))):
        g.count_coins(x, "pine", count)
    x.says("pine", "smile", (x.at("cook"), 99))
    if x.t > x.at("cook"):
        x.hers(lean=0, up=hop(x.t, x.at("cook"), 2))


def cook_what(x):
    g.put_away(x, "clest")
    x.hers(lean=2 if x.t > .9 else 0)
    x.says("clest", "?", (.4, 99))


def something(x):
    """He can't look at her for the last word."""
    last = x.at("Probably")-.45
    x.his(left=x.t > last, eyes=not during(x.t, (last+.5, last+.65)))
    x.hers(lean=2 if x.t < last else 0)


def fire_spot(x):
    pick = x.at("I pick")
    x.hers(eyes=False if x.t < x.at("...") else True, lean=-1 if x.t < pick else 2, up=hop(x.t, pick, 2))
    if x.t > pick:
        g.point(x, "clest", pick, *map(x.at, ("fire", "Yours", "smokes")))
    x.says("clest", "smoke", (x.at("Yours"), 99))
    x.his(left=x.t < .5)


def boss(x):
    """At your command."""
    g.salute(x, "pine")
    x.his(eyes=x.t > 1.2, dip=nods(x.t, 1.7))
    x.hers(eyes=False if x.t > .7 else True, lean=-2 if x.t > .7 else 0)


def leaves(x):
    x.s.set, x.s.walk = "meadow", True
    x.hers(left=False)


def ponds(x):
    """She walks ahead and explains wood to him."""
    leaves(x)
    x.s.marks["clest"] = HERS+5
    more = x.at("Don't")
    x.hers(left=True)
    g.wag(x, "clest", 10, -9, 2, 6, x.at("ponds"))
    x.says("clest", "tree", (.1, more))
    x.says("clest", "no pond", (more, 99))
    x.his(eyes=not during(x.t, (more+.3, more+.45)), dip=nods(x.t, x.at("ponds")+.5))


LINES = (street, broke, coins, meant, stuck, deadpan, fast, rare, lost, not_lost, buys, balance, cheapest, still_wrong,
         thanks, assessment, copper, cook_what, something, fire_spot, boss, leaves, ponds)


# ---------------------------------------------------------------- the sounds
CUES = {
    2: (("coins", 0, "coin", .5), ("heard", 0, "coin", .4), ("'em", 0, "coin", .4)),
    3: ((None, .05, "home_pat1", .4),),
    10: ((None, .9, "purchase", .9), (None, 1.6, "toolEquip", .5)),
    11: ((None, .05, "home_swish", .4),),
    15: ((None, drawn, "daggerSlash", .8),),
    16: (("Five", -.25, "home_poke", .5), *(("copper", .1+.14*n, "coin", .35) for n in range(5))),
    20: ((None, .15, "home_pat2", .5),),
}


ACTS = {"boar": Act(LINES, CUES, ("street", "meadow"), 11, (11, 12, 13, 14, 16, 17), (15,), patch=False)}
