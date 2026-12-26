"""The sixth quest as cutscenes: bread on the Guild Hall steps, a toll gate, and
a pair of good boots.

One function per line, as in opening.py. The words are in quests/gates.py
(EAST_ROAD_0 to EAST_ROAD_2).
"""
from . import gestures as g
from .gestures import hop, nods
from .honest import GUILD
from .scenes import during, ease
from .stage import AWAY, Act

CHIEF = "bandit chief"
AT_ONCE = 9999.                              # x.s.haste, for whoever nobody can see

# ---------------------------------------------------------------- in the street
STREET = {"pine": -14, "clest": 14}


def loaf(x, bites=1, far=8, y=-6):
    g.hold(x, "clest", ("loaf", "loaf bitten", "loaf end")[bites], far, y)


def chews(x, from_, long=1.6):
    if from_ < x.t < from_+long:
        x.hers(mouth=x.t % .4 < .2)


def tears_into(x):
    """Both eyes shut. Nobody gets any of this."""
    first, second = 1., 2.3
    loaf(x, 0 if x.t < first else 1, 8 if x.t < first-.2 else 6, -6 if x.t < first-.2 else -7)
    x.hers(eyes="tight" if during(x.t, (first-.2, first+.4), (second-.2, second+.4)) else True,
           lean=2 if during(x.t, (first-.2, first+.2), (second-.2, second+.2)) else 0)
    chews(x, first+.2, .9)
    chews(x, second+.2)
    x.his(eyes=not during(x.t, (2.9, 3.4)))


def could_taste(x):
    """She looks at it as if they had just met."""
    bread = x.at("I forgot")
    loaf(x, 1, 8, -8)
    x.hers(eyes=x.t < bread, blush=x.t > bread, lean=1 if x.t < bread else -1)


def just_bread(x):
    loaf(x)
    x.his(lean=1, eyes=not during(x.t, (.5, .62)))
    chews(x, .1, 9)


def good_bread(x):
    """The loaf makes the point. Then there is a pause for the loaf."""
    good, full = x.at("good"), x.at("mouth")
    loaf(x, 1, 9 + 2*during(x.t, (good, good+.18), (x.at("allowed"), x.at("allowed")+.18)), -8)
    x.hers(lean=2 if x.t < full else 0, eyes=x.t < full or "tight")
    x.his(lean=-1 if good < x.t < full else 0)


def technically_no(x):
    loaf(x)
    x.his(eyes=False)
    g.wag(x, "pine", 9, -10, 1, 5)
    chews(x, .1, 9)


def dont_care(x):
    """Next. She means the hall behind them."""
    care, another = x.at("I don't"), x.at("Another")
    loaf(x)
    x.hers(up=hop(x.t, care, 1), eyes=not during(x.t, (.1, care)), lean=1 if x.t > x.at("So what") else 0)
    if x.t > another:                        # (her other hand)
        g.hold(x, "clest", "loaf bitten", 5, -4)
        x.put(("hand", x.front("clest", -9), -13, None))
        x.hers(away=2)


def boards_empty(x):
    loaf(x)
    forest = x.at("I was")
    if x.t < forest:
        g.shrug(x, "pine", .2)
    else:                                    # out there
        x.turned("pine")
        g.hand(x, "pine", -8 - 3*ease(x.t, forest, .25), -9)
    x.hers(eyes=not during(x.t, (1., 1.12)))


def dark_one(x):
    """She stops chewing."""
    half = x.at("Half")
    loaf(x, 1, 8, -4)
    x.hers(lean=2 if x.t < half else 1)
    x.says("clest", "?", (.1, 99))
    x.his(eyes=not during(x.t, (half+.5, half+.62)))


def scared(x):
    loaf(x, 1, 8, -4)
    x.his(lean=2)
    x.says("pine", "smile", (.4, 99))


def of_trees(x):
    please, why = x.at("Please"), x.at("I'm asking")
    loaf(x, 1, 9 + (2 if during(x.t, (why, why+.18), (x.at("you want"), x.at("you want")+.18)) else 0), -7)
    x.hers(eyes=not during(x.t, (please-.2, why)), lean=2 if x.t > why else -1, up=hop(x.t, .05, 2))


def sell_for_more(x):
    """Two fingers rub a coin that isn't there yet."""
    loaf(x)
    sell = x.at("They sell")
    if x.t > sell:
        g.wave(x, "pine", 9, -8, 1, 16)
    x.says("pine", "silver", (sell, 99))
    x.hers(eyes=not during(x.t, (.4, .52)), lean=1 if x.t > sell else 0)


def my_language(x):
    """She is as good as on her way."""
    now = x.at("Now")
    loaf(x, 1, 8, -7)
    x.hers(up=hop(x.t, now, 4), lean=1 if x.t > now else 0)
    x.his(eyes=not during(x.t, (.7, .82)))


# ---- somebody comes out
DOOR = 44


def out_here(x, bread=True):
    """The receptionist stands on Clest's other side, so she looks that way."""
    x.s.marks[GUILD] = DOOR
    x.sides["clest"] = 1
    x.turned("clest", False)
    if bread:
        loaf(x, 1, 8, -4)


def comes_out(x):
    x.s.haste = 30.
    here = x.t > .7
    if here:
        out_here(x)
    else:
        x.s.marks[GUILD] = DOOR
        loaf(x)
    chews(x, .1, 9)
    g.hold(x, GUILD, "papers", 9, -7)


def not_by_there(x):
    out_here(x)
    chews(x, .1, 9)
    g.wag(x, GUILD, 9, -10, 1, 6, x.at("you're not"))


def why_not(x):
    out_here(x)
    x.hers(lean=1)


def a_toll_gate(x):
    out_here(x)
    chews(x, .1, 9)
    toll = x.at("calling")
    if x.t > toll:
        g.shrug(x, GUILD, toll)
    x.his(eyes=not during(x.t, (1., 1.12)))


def how_much(x):
    out_here(x)
    chews(x, .1, 9)
    x.his(lean=1)


def five_a_head(x):
    """Up it goes, in her hand."""
    out_here(x)
    up = x.at("goes up")
    g.hand(x, GUILD, 9, -6 - 5*ease(x.t, up, .4))
    if x.t < up:
        chews(x, .1, 9)


def whod_pay(x):
    out_here(x)
    x.his(lean=1, eyes=not during(x.t, (.4, .52)))


def nobody_yet(x):
    out_here(x)
    x.pose(GUILD, eyes=x.t < .2 or x.t > 1.)


def each(x):
    """The chewing has stopped."""
    out_here(x)
    x.hers(up=hop(x.t, x.at("EACH"), 4), lean=2 if x.t > x.at("EACH") else 0)


def so_ten(x):
    out_here(x)
    x.his(dip=nods(x.t, x.at("ten")))
    x.turned("clest", x.t > .8)


def can_count(x):
    out_here(x)
    x.turned("clest")
    g.shout(x, "clest", x.at("Pine"), (x.at("COUNT"), 3))
    x.his(lean=-1)


def anyone(x):
    out_here(x)
    x.his(lean=1)


def a_notice(x):
    """This is it."""
    out_here(x)
    g.hold(x, GUILD, "papers", 9, -7 - 3*ease(x.t, .2, .25))


def nails_it(x):
    """Off to the door with it; the hammer is heard from here."""
    out_here(x)
    x.s.marks[GUILD] = AWAY
    x.his(eyes=not during(x.t, *((at, at+.12) for at in KNOCKS)))
    x.hers(lean=1)


KNOCKS = 1.3, 1.7, 2.1


def thats_it(x):
    out_here(x)
    x.hers(lean=2, eyes=not during(x.t, (.8, .92)))


def without_boots(x):
    """She has seen them come back."""
    out_here(x)
    boots, swings, worse = x.at("without"), x.at("he swings"), x.at("only gets")
    x.pose(GUILD, lean=2 if x.t > worse else 0, eyes=not during(x.t, (worse-.3, worse-.1)))
    if during(x.t, (swings, swings+.7)):
        g.hand(x, GUILD, 5 + 9*ease(x.t, swings, .12), -9)
    x.his(dip=during(x.t, (boots, boots+.9)))      # (his are still there)


# ---- and goes in again
def quiet(x, far=8, y=-4):
    loaf(x, 1, far, y)


def no(x):
    """He knows that face."""
    quiet(x)
    x.turned("clest")


def said_nothing(x):
    quiet(x)
    x.turned("clest", x.t < .5)
    x.hers(up=hop(x.t, .5, 2))


def stopped_chewing(x):
    quiet(x)
    x.his(lean=1)
    x.hers(dip=during(x.t, (1., 1.7)))       # (so she has)


def one_loaf(x):
    one = x.at("ONE")
    quiet(x, 9 + 2*during(x.t, (one, one+.25)), -8)
    x.hers(up=hop(x.t, one, 3), eyes="tight" if during(x.t, (one, one+.5)) else True)


def like_my_boots(x):
    quiet(x)
    boots = x.at("I like")
    x.his(dip=nods(x.t, .1) or during(x.t, (boots, boots+.8)))


def near_later(x):
    quiet(x)
    x.hers(lean=2, eyes=not during(x.t, (.6, .72)))


def same_road(x):
    quiet(x)
    x.his(eyes=x.t > .7)
    x.says("pine", "smile", (.5, 99))


def then_i_hit_him(x):
    """The rest goes in at once, and she is on her way."""
    go = x.at("him")+.9
    x.hers(up=hop(x.t, x.at("THEN"), 4), eyes=not during(x.t, (.1, x.at("Ready")), (go-.3, go+.1)))
    if x.t < go:
        loaf(x, 1 if x.t < go-.3 else 2, 8 if x.t < go-.4 else 5, -7)
    else:
        x.s.haste, x.s.marks["clest"] = 34., 86
    if x.t > go+.9:
        x.s.marks["pine"] = 84


# ---------------------------------------------------------------- the toll
WAGON, UP = 16, -11                          # where it lies, and how high he sits on it
TOLL = {"clest": -24, "pine": -44, CHIEF: WAGON}


def gate(x, sits=True):
    x.s.behind.append(("thing", WAGON, -12, "wagon"))
    x.pose(CHIEF, dy=UP, stand=not sits, legs=sits)


def counts(x):
    """Somebody else's, one after the other."""
    n = int(x.t*3) % 4
    x.put(*(("coin", x.front(CHIEF, 9), UP - 5 - 2*i, None) for i in range(n+1)))


def far_off(x):
    gate(x)
    counts(x)


def wheels_up(x):
    far_off(x)
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-66, pine=-92)


def three(x):
    far_off(x)
    two, one = x.at("Two"), x.at("one on")
    g.point(x, "clest", .1, two, one)


def only_one(x):
    far_off(x)
    x.his(lean=2)
    x.turned("clest", x.t > .8)


def breathing(x):
    far_off(x)
    x.turned("clest")
    walk = x.at("Walk")
    x.hers(eyes=not during(x.t, (.1, .8)))
    if x.t > walk:
        g.wave(x, "clest", 9, -8, 2, 9)


def why(x):
    far_off(x)
    x.turned("clest")
    x.his(lean=-1)


def youre_the_seeker(x):
    far_off(x)
    x.turned("clest")
    x.hers(lean=1, dip=nods(x.t, x.at("Seeker")))


def again(x):
    far_off(x)
    x.turned("clest")
    x.his(eyes=x.t < .4 or x.t > 1.2)


def stand_wide(x):
    far_off(x)
    x.turned("clest")
    smile = x.at("don't")
    x.says("pine", "smile", (.2, 99))
    g.wag(x, "clest", 9, -10, 2 if x.t > smile else 0, 6)
    x.his(up=hop(x.t, .6, 1))


def was_i(x):
    far_off(x)
    x.turned("clest")
    x.his(lean=1)


# ---- up to him, with somebody behind
BEFORE = -20


def before_him(x, hides=True, clest=None):
    gate(x)
    x.s.marks["pine"] = BEFORE
    x.s.marks["clest"] = BEFORE-4 if clest is None else clest
    if hides:
        x.hers(dip=True)


def on_the_axle(x):
    before_him(x)
    x.s.haste = 22.
    counts(x)


def far_enough(x):
    before_him(x)
    x.pose(CHIEF, lean=1 if x.t > x.at("Six") else 0)


def heard_five(x):
    before_him(x)
    x.his(eyes=not during(x.t, (.4, .52)))


def somebody_paid(x):
    before_him(x)
    counts(x)


def up_and_down(x):
    before_him(x)
    x.pose(CHIEF, lean=2, dip=during(x.t, (.9, 1.9)))
    x.his(up=int(x.t > .5))                  # (wide, he remembers)


def big_lad(x):
    before_him(x)
    x.pose(CHIEF, lean=2 if x.t > x.at("You") else 0)


def keep_asking(x):
    before_him(x)
    x.his(eyes=not during(x.t, (.2, .9)))


def twelve(x):
    before_him(x)
    x.pose(CHIEF, up=hop(x.t, x.at("Twelve"), 2), lean=1)
    if x.t > x.at("Twelve"):                 # (she can count)
        x.s.marks["clest"] = BEFORE-9
        x.says("clest", "!", (x.at("Twelve")+.3, 99))


def if_not(x):
    before_him(x)
    x.his(lean=-1)


def boots(x):
    before_him(x)
    x.pose(CHIEF, lean=2, dip=True)


def my_good_ones(x):
    before_him(x)
    x.his(dip=x.t < x.at("good"), lean=1 if x.t < x.at("good") else 0)


GONE = -92


def hers_too(x):
    """She has heard enough, and goes for a walk."""
    before_him(x, False, GONE)
    x.s.haste = 60.
    x.pose(CHIEF, lean=2 if x.t > x.at("Where") else 0)


def nobody(x):
    before_him(x, False, GONE)
    x.s.haste = AT_ONCE
    x.turned("pine", during(x.t, (.6, 1.8)))
    x.says("pine", "?", (.9, 1.8))


BESIDE = 45


def beside(x, late=0.):
    """On the other side of the wagon, with something in her hands."""
    before_him(x, False, BESIDE)
    x.sides["clest"] = -1
    x.turned("clest", False)
    x.turned(CHIEF, x.t > late)


def here(x):
    beside(x, .9)
    if x.t < .1:                             # (all the way around, and nobody saw how)
        x.s.marks["clest"], x.s.haste = AWAY, AT_ONCE
    x.pose(CHIEF, up=hop(x.t, .9, 3))


def shes_armed(x):
    beside(x)
    x.pose(CHIEF, lean=-1)


def about_that(x):
    beside(x, -1)
    x.turned(CHIEF, x.t < .4)
    g.wag(x, "pine", 9, -10, 1, 5, .8)


def hes_the_keeper(x):
    beside(x)
    x.hers(lean=1, dip=nods(x.t, x.at("Keeper")))
    x.his(eyes=not during(x.t, (.6, .72)), up=hop(x.t, 1., 1))


def the_joke(x):
    """It is a good one. It costs a silver."""
    beside(x)
    x.turned(CHIEF, during(x.t, (.0, x.at("One for"))))
    x.pose(CHIEF, up=sum(hop(x.t, .22*n, 3, .2) for n in range(3)), lean=-1 if x.t < x.at("Seven") else 1)


def up_again(x):
    beside(x)
    x.hers(up=hop(x.t, x.at("again"), 2), eyes=not during(x.t, (.1, .6)))


def i_heard(x):
    beside(x)
    x.his(dip=nods(x.t, .2))


def can_i(x):
    beside(x)
    x.hers(lean=2)
    x.turned(CHIEF, x.t > .7)


def first_swing(x):
    beside(x)
    g.wag(x, "pine", 9, -10, 1, 5, x.at("swing"))


def a_lot_of_him(x):
    beside(x)
    stands = x.at("The chief")
    if x.t > stands:
        gate(x, False)
        x.s.behind.pop()                     # (one wagon is enough)
        x.pose(CHIEF, up=hop(x.t, stands, 3))
    x.his(lean=-1 if x.t > stands+.3 else 0)


# ---------------------------------------------------------------- boots
BEATEN = {"pine": -26, "clest": 2, CHIEF: 21}


def beaten(x, busy=False):
    """busy: she has her back to Pine, and something to do."""
    x.s.behind.append(("thing", WAGON+22, -12, "wagon"))
    x.pose(CHIEF, stand=False, legs=True)
    x.turned("clest", busy)
    g.dizzy(x, CHIEF)


def goes_down(x):
    beaten(x, True)
    if x.t < .4:
        x.pose(CHIEF, stand=True, legs=False, up=hop(x.t, .1, 4))


def roads_open(x):
    beaten(x, True)
    g.shout(x, "clest", x.at("OPEN")+.6, (x.at("OPEN"), 5))


def they_know(x):
    beaten(x, x.t < .5)
    x.his(eyes=x.t < .2 or x.t > 1.)


def right_behind(x):
    beaten(x)
    x.his(lean=1)


def so(x):
    beaten(x)
    x.hers(eyes=not during(x.t, (.4, .52)))


def just_hit_him(x):
    beaten(x)
    g.hand(x, "pine", 9 + 3*during(x.t, (x.at("hit"), x.at("hit")+.2)), -8)
    x.hers(lean=-1 if x.t > x.at("You said") else 0)


def called_me(x):
    beaten(x, x.t > 1.)
    x.hers(blush=True)


def and_(x):
    beaten(x, True)
    x.his(lean=2)


def wanted_him(x):
    beaten(x, x.t < .3)
    x.hers(up=hop(x.t, x.at("LOOKING"), 3), lean=1)


def mhm(x):
    doing = x.at("What")
    beaten(x, x.t > doing-.5)
    x.his(dip=nods(x.t, .1), lean=2 if x.t > doing else 0)
    x.hers(dip=x.t > doing-.3)


def boots_off(x):
    """One is off already."""
    beaten(x, True)
    pull = .9
    if x.t < pull:
        x.hers(dip=True, eyes="tight")
        g.hand(x, "clest", -11 + round(x.t*20) % 2, -3)
    else:
        g.hold(x, "clest", "boot", -10, -9)
        x.hers(up=hop(x.t, pull, 3))


def with_boot(x, busy=False, y=-6):
    beaten(x, busy)
    g.hold(x, "clest", "boot", -9 if busy else 9, y)


def wont_fit(x):
    with_boot(x)
    x.his(eyes=not during(x.t, (.3, .42)))


def not_why(x):
    with_boot(x, x.t > .9, -8)
    x.hers(eyes=not during(x.t, (.2, .9)))


def his_good_ones(x):
    with_boot(x, True)
    x.pose(CHIEF, dip=True)


def what_i_said(x):
    with_boot(x, True)
    x.his(eyes=False, dip=nods(x.t, .3))


# ---- the wagon is only heard
def off_the_road(x, first=False):
    """Dark. When it is light again, the road is open and he is gone."""
    x.s.dark = True
    if first and x.t < .4:
        with_boot(x, True)
    else:
        open_road(x)
        x.s.haste = AT_ONCE


def open_road(x):
    x.s.marks[CHIEF] = AWAY+20
    x.s.marks.update(pine=-14, clest=9)
    x.turned("clest")


def push(x):
    off_the_road(x, True)


def scrapes_off(x):
    off_the_road(x)
    x.s.dark = x.t < x.at("East")


def dark_in_there(x):
    open_road(x)
    x.hers(lean=2, eyes=not during(x.t, (1., 1.12)))


def scared_too(x):
    open_road(x)
    x.his(lean=1)
    x.says("pine", "smile", (.3, 99))
    x.turned("clest", x.t < .6)


def walk(x):
    open_road(x)
    go = .5
    x.hers(eyes=x.t > .3)
    if x.t > go:
        x.s.haste, x.s.marks["clest"] = 34., 88
    if x.t > go+.7:
        x.s.marks["pine"] = 84


# ---------------------------------------------------------------- all of them
MUNCH = "home_clest_munch1", "home_clest_munch2"
ACTS = {
    "one loaf": Act((tears_into, could_taste, just_bread, good_bread, technically_no, dont_care, boards_empty, dark_one, scared, of_trees,
                     sell_for_more, my_language, comes_out, not_by_there, why_not, a_toll_gate, how_much, five_a_head, whod_pay, nobody_yet,
                     each, so_ten, can_count, anyone, a_notice, nails_it, thats_it, without_boots, no, said_nothing, stopped_chewing, one_loaf,
                     like_my_boots, near_later, same_road, then_i_hit_him), {
        0: ((None, .95, "home_munch1", .6), (None, 1.4, MUNCH[0], .5), (None, 2.25, "home_munch1", .6), (None, 2.8, MUNCH[1], .5)),
        10: tuple(("They sell", .2*n, "coin", .3) for n in range(3)),
        25: tuple((None, at, "home_poke", .7) for at in KNOCKS),
        35: (("him", .6, "home_munch1", .6), ("him", 1., "home_swish", .4))}, ("city",), cast={**STREET, GUILD: AWAY}),
    "the toll": Act((wheels_up, three, only_one, breathing, why, youre_the_seeker, again, stand_wide, was_i, on_the_axle, far_enough, heard_five,
                     somebody_paid, up_and_down, big_lad, keep_asking, twelve, if_not, boots, my_good_ones, hers_too, nobody, here, shes_armed,
                     about_that, hes_the_keeper, the_joke, up_again, i_heard, can_i, first_swing, a_lot_of_him), {
        9: tuple((None, .33*n, "coin", .3) for n in range(1, 7)),
        12: tuple((None, .33*n, "coin", .3) for n in range(1, 4))},
        ("meadow",), armed=tuple(range(22, 32)), cast=TOLL, patch="trees"),
    "good boots": Act((goes_down, roads_open, they_know, right_behind, so, just_hit_him, called_me, and_, wanted_him, mhm, boots_off, wont_fit,
                       not_why, his_good_ones, what_i_said, push, off_the_road, off_the_road, scrapes_off, dark_in_there, scared_too, walk), {
        0: ((None, .4, "home_land", .9),),
        10: ((None, .9, "home_pop", .5),),
        15: ((None, .5, "home_scrub", .5),),
        18: ((None, .1, "home_scrub", .7), (None, .9, "home_land", .9))}, ("meadow",), cast=BEATEN, patch="trees"),
}
