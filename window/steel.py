"""The ninth quest as cutscenes: a knife that was fed, a weapon that is hers,
and an empty slot.

One function per line, as in opening.py. The words are in quests/story.py
(STEEL_0, STEEL_LOTUS, STEEL_NO_MATERIAL, STEEL_END).
"""
from . import gestures as g
from .gestures import hop, nods
from .honest import inside
from .scenes import during, ease
from .silver import BARE, HOME
from .stage import Act

# ---------------------------------------------------------------- outside Fernhold
ROAD = {"pine": -15, "clest": 13}


def outside(x):
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-64, pine=-90)
    if x.t > 3.4:
        her_arm(x)


def her_arm(x):
    g.hand(x, "clest", 3, -7)


def still_sore(x):
    her_arm(x)
    x.his(lean=1, eyes=not during(x.t, (.6, .72)))


def its_not(x):
    """There goes the hand."""
    if x.t < .2:
        her_arm(x)
    x.turned("clest", x.t > .2)


def since_the_hearth(x):
    x.turned("clest")
    x.his(lean=1 if x.t > x.at("since") else 0)


def thinking(x):
    x.turned("clest", x.t < .1)
    x.hers(up=hop(x.t, x.at("THINKING"), 4), lean=2, eyes="tight" if during(x.t, (x.at("THINKING"), x.at("THINKING")+.6)) else True)
    x.his(lean=-1)


def about_what(x):
    x.his(lean=1)
    x.hers(eyes=not during(x.t, (.5, .62)))


def didnt_hear(x):
    """This one is quiet."""
    x.hers(dip=True, eyes=x.t < x.at("Pine"))
    x.his(eyes=not during(x.t, (1., 1.12)))


def you_said(x):
    x.hers(dip=True)
    x.his(dip=nods(x.t, x.at("Next time")))


def before_i_learn(x):
    x.hers(lean=1, eyes=not during(x.t, (.9, 1.02)))


def he_ran(x):
    x.his(lean=1, up=hop(x.t, .05, 1))
    g.wag(x, "pine", 9, -9, 1, 5, x.at("usually"))


def come_back(x):
    x.turned("clest")
    x.his(lean=0, eyes=not during(x.t, (.7, .82)))


# ---- the knife
def knife(x, far=8, y=-6):
    g.hold(x, "clest", "knife", far, y)


def pulls_it(x):
    if x.t > .5:
        knife(x, 8, -4 - 2*ease(x.t, .5, .2))
    x.says("pine", "!", (.8, 99))


def where_from(x):
    knife(x)
    x.his(lean=2)


def the_straw(x):
    knife(x)
    x.hers(eyes=not during(x.t, (.3, .42)))


def what_straw(x):
    knife(x)
    x.his(lean=2, up=hop(x.t, .05, 2))


def what_cut_me(x):
    cut = x.at("It's what")
    knife(x, 8, -6 - 2*(x.t > cut))
    x.hers(lean=1 if x.t > cut else 0)


def not_to_hollis(x):
    knife(x)
    x.his(eyes=x.t < .2 or x.t > 1.)


def not_the_traders(x):
    knife(x)
    x.hers(lean=1)


def not_yours(x):
    knife(x)
    x.his(up=hop(x.t, x.at("YOURS"), 3), lean=2)


def in_my_arm(x):
    """That settles it."""
    knife(x)
    x.hers(dip=nods(x.t, .3), lean=-1)


def toss_it(x):
    toss = x.at("Here")
    knife(x)
    if x.t > toss:
        g.hand(x, "pine", 8 + 4*ease(x.t, toss, .2), -7)
        x.his(lean=2)


def come_get_it(x):
    """Out of his reach."""
    x.turned("clest", x.t < x.at("I want"))
    knife(x, -9 if x.t < x.at("I want") else 6, -8)
    x.hers(up=hop(x.t, .05, 3), eyes="tight" if x.t < .4 else True)


def you_want_him(x):
    knife(x, 6)
    x.his(up=hop(x.t, x.at("WANT"), 3), lean=1)


def ready_this_time(x):
    knife(x, 8, -8)
    x.hers(lean=2)


def dots(x):
    knife(x, 8, -8)
    x.his(eyes=not during(x.t, (.5, .62), (.8, .92)))


def tilt_it(x):
    knife(x, 8, -7)
    x.his(lean=2 if x.t > x.at("Tilt") else 1)


def tilted(x, y=-7):
    knife(x, 9, y)
    x.his(lean=2)


def why(x):
    tilted(x)
    x.hers(lean=1)


def down_the_blade(x):
    tilted(x)
    g.point(x, "pine", .2, x.at("line"), x.at("scratch"), far=(6, 9), y=-10)
    x.hers(lean=1, eyes=not during(x.t, (1., 1.12)))


def a_crack(x):
    tilted(x)
    x.hers(eyes=not during(x.t, (.2, .7)))


def been_fed(x):
    tilted(x)
    x.his(eyes=x.t < .1 or x.t > .4)


def fed(x):
    """At arm's length, all of a sudden."""
    knife(x, 9 + 2*ease(x.t, .3, .2), -7)
    x.hers(lean=-1, eyes=not during(x.t, (.9, 1.02)))


def the_blade_kept(x):
    knife(x)
    kept = x.at("the blade")
    if x.t < kept:
        g.wag(x, "pine", 9, -9, 1, 5)
    x.his(lean=1 if x.t > kept else 0)
    x.hers(eyes=not during(x.t, (1.2, 1.32), (3.1, 3.22)), lean=1 if x.t > kept else 0)


def cut_so_deep(x):
    knife(x)
    x.hers(lean=1, eyes=not during(x.t, (.4, .52)))


def probably(x):
    knife(x)
    x.his(dip=nods(x.t, .2))


def how_long(x):
    knife(x, 8, -8)
    x.hers(lean=1)


def for_good(x):
    knife(x, 8, -8)
    x.his(dip=nods(x.t, .3))


def by_looking(x):
    look = x.at("LOOKING")
    knife(x)
    x.hers(up=hop(x.t, look, 3), lean=2 if x.t > look else 0)


def something_like_it(x):
    """He says it to the road."""
    knife(x)
    x.turned("pine", x.t > .3)


def it_sinks_in(x):
    knife(x)
    x.turned("pine")
    x.hers(eyes=not during(x.t, (.5, .62), (.8, .92)))


def you_what(x):
    knife(x)
    x.hers(up=hop(x.t, .05, 4), lean=2)
    x.turned("pine", x.t < .5)


def keeper_thing(x):
    knife(x)
    g.shrug(x, "pine", .2)


def since_when(x):
    knife(x)
    x.hers(lean=2, up=hop(x.t, .05, 2))


def never_asked(x):
    knife(x)
    x.his(eyes=x.t > .9, lean=1 if x.t > x.at("You never") else 0)


def feed_knives(x):
    loud = x.at("KNIVES")
    knife(x, 8 + (int(x.t*8) % 2 if x.t < loud else 0), -8)
    x.hers(up=hop(x.t, loud, 4), lean=2, eyes="tight" if during(x.t, (loud, loud+.5)) else True)


def much_longer(x):
    """The knife. And then everything but."""
    then = x.at("Then")
    knife(x, 8, -6 + 2*(x.t > then))
    x.hers(dip=x.t > then, lean=0 if x.t > then else 1)
    x.his(eyes=not during(x.t, (2.4, 2.52)))


def can_keep_it(x):
    knife(x, 8, -4)
    x.hers(dip=True)


def mm(x):
    """Back into her belt."""
    if x.t < .8:
        knife(x, 8 - 4*ease(x.t, .4, .3), -4)
    x.hers(dip=x.t < .8)


# ---- hers
def fed_it(x):
    fed_ = x.at("FED")
    x.hers(up=hop(x.t, .05, 2) + hop(x.t, x.at("Pine. You"), 2) + hop(x.t, fed_, 3), lean=2 if x.t > fed_ else 1)


def mhm(x):
    x.his(eyes=False, dip=nods(x.t, .2))


def feed_mine(x):
    x.hers(lean=2, eyes=not during(x.t, (.7, .82)))


def a_new_one(x):
    g.point(x, "pine", .1, x.at("right there"), y=-5)
    x.his(eyes=not during(x.t, (1.8, 1.92)))


def its_his(x):
    his = x.at("it's... it's")
    x.hers(up=hop(x.t, x.at("THAT"), 3), dip=x.t > his)
    x.turned("clest", x.t > his)


def bled_for_it(x):
    x.turned("clest")
    x.his(lean=1)


def got_one(x):
    x.turned("clest", x.t < .2)
    x.hers(lean=1)


def sharper(x):
    x.his(lean=1, eyes=not during(x.t, (.5, .62)))


def its_mine(x):
    """And there it is."""
    g.take_out(x, "clest", .1, g.QUICK)
    x.his(lean=-1 if x.t > .6 else 0)


def the_good_one(x):
    g.wag(x, "pine", 9, -9, 1, 5)


def no(x):
    x.hers(up=hop(x.t, .05, 4), eyes="tight" if x.t < .5 else True)
    x.his(eyes="tight" if during(x.t, (.1, .4)) else True, lean=-1)


def stops(x):
    x.his(eyes=not during(x.t, (.8, .92)))


def been_with_me(x):
    x.hers(eyes=not during(x.t, (x.at("I know where"), x.at("I know what"))), blush=x.t > x.at("I know what"))


def looks_at_her(x):
    """He gets it."""
    g.put_away(x, "clest", .5)
    x.his(eyes=not during(x.t, (.6, .72)))


def only_one(x):
    x.his(lean=1)


def a_good_one(x):
    x.hers(up=hop(x.t, .1, 2), dip=nods(x.t, x.at("good")))


def need_a_lotus(x):
    x.his(eyes=not during(x.t, (.4, .9)))


def okay(x):
    x.hers(dip=nods(x.t, .1))


def back_that_way(x):
    x.turned("pine", x.t > x.at("Which"))
    if x.t > x.at("Which"):
        g.hand(x, "pine", -8 - 3*ease(x.t, x.at("Which"), .2), -9)


def okay_again(x):
    """Faster this time."""
    x.hers(dip=nods(x.t, .05, .35), lean=1)


def complained(x):
    g.wag(x, "pine", 9, -10, 1, 5, x.at("here"))


def different_walk(x):
    x.hers(up=hop(x.t, x.at("different"), 3), lean=2, eyes="tight" if x.t < .4 else True)


def same_road(x):
    g.shrug(x, "pine", .2)


def please(x):
    please_ = x.at("Please")
    x.turned("clest", during(x.t, (x.at("other"), please_-.3)))
    x.hers(blush=x.t > please_, dip=x.t > please_, lean=1 if x.t > please_ else 0)
    x.says("pine", "!", (please_+.3, 99))


def hit_your_head(x):
    x.his(lean=2, eyes=not during(x.t, (.9, 1.02)))
    x.hers(blush=True)


def pine_(x):
    x.hers(blush=True, eyes=x.t > .7)


def let_me_look(x):
    g.hand(x, "pine", 8 + 5*ease(x.t, .2, .5), -13)
    x.his(lean=2)
    x.hers(lean=-1 if x.t > .5 else 0)


def nicely(x):
    asking, wood, spot = x.at("ASKING"), x.at("I'll carry"), x.at("I'll let")
    x.hers(up=hop(x.t, asking, 3) + hop(x.t, spot, 1), lean=1, eyes=not during(x.t, (x.at("Nicely"), x.at("Nicely")+.6)))
    if x.t > wood:
        g.hand(x, "clest", 9, -8 - 2*during(x.t, (wood, wood+.18), (spot, spot+.18)))
    x.his(eyes=not during(x.t, (wood+.6, wood+.72)))


def in_my_face(x):
    x.his(lean=1, eyes=not during(x.t, (.8, .92)))


def find_out_why(x):
    x.hers(eyes=x.t < x.at("why") or x.t > x.at("why")+.7, lean=-1)
    x.says("clest", "smile", (x.at("why"), 99))


def hasnt_blinked(x):
    x.turned("pine", x.t < x.at("Then at"))
    x.hers(lean=2)


def my_feet(x):
    x.his(eyes=x.t > x.at("they're"), dip=during(x.t, (.4, x.at("known"))))
    x.hers(lean=2)


def is_that_a_yes(x):
    x.hers(up=hop(x.t, .1, 4), lean=1)


def walk(x):
    """She is gone before they can."""
    go = .7
    if x.t > go:
        x.s.haste, x.s.marks["clest"] = 36., -88
    if x.t > go+1.1:
        x.s.marks["pine"] = -90
    x.his(eyes=not during(x.t, (.2, .5)))


# ---------------------------------------------------------------- in the Lotus: hers goes from hand to hand
def lotus(x):
    inside(x)
    x.s.behind.append(("thing", 27, -2, "wood"))


def drops_it(x):
    x.s.haste = 30.
    inside(x)
    down = 1.6
    if x.t < .06:
        x.s.marks.update(clest=62, pine=-30)
    if x.t < down:
        x.hers(away=1)
        x.put(("thing", lambda at: at["clest"]-8, -8, "wood"), ("hand", lambda at: at["clest"]-8, -5, None))
    else:
        x.s.behind.append(("thing", 27, -2, "wood"))


def carried_it(x):
    lotus(x)
    x.his(lean=1, eyes=not during(x.t, (.5, .62)))


def said_i_would(x):
    lotus(x)
    x.hers(up=hop(x.t, .1, 2), eyes=x.t > .8)


def its_wet(x):
    lotus(x)
    x.his(lean=2, eyes=not during(x.t, (.7, .82)))


def mostly_dry(x):
    lotus(x)
    x.hers(up=hop(x.t, x.at("MOSTLY"), 4), lean=2)


def hers(x, close=0):
    """In both her hands."""
    lotus(x)
    g.wield(x, "clest", "upright", 0)
    x.hers(dx=close)


def asks_for_it(x):
    hers(x, 2 if x.t > x.at("She holds") else 0)
    g.hand(x, "pine", 10, -5)


def for_this_part(x):
    hers(x, 2)
    g.hand(x, "pine", 10, -5)


def not_break_it(x):
    hers(x, 2)
    x.hers(lean=1)
    x.his(eyes=not during(x.t, (.8, .92)))


def why_would_i(x):
    hers(x, 2)
    x.his(lean=1)


def a_bulb_black(x):
    hers(x, 2)
    x.hers(eyes=not during(x.t, (.2, .7)))


def golden(x):
    hers(x, 2)
    x.his(eyes=x.t > x.at("In places"), lean=-1)


def his(x):
    lotus(x)
    g.present(x, "pine", 11, -6)


def hands_it_over(x):
    slowly = max(x.at("Slowly"), .9)
    if x.t < slowly+.5:
        hers(x, 2 - 4*ease(x.t, .2, slowly))
        g.hand(x, "pine", 10, -5)
    else:
        his(x)
        x.hers(eyes=not during(x.t, (slowly+1., slowly+1.12)))


def an_open_slot(x):
    his(x)
    slot = x.at("That is")
    x.his(lean=1)
    x.hers(lean=2 if x.t > x.at("hollow") else 1)
    if during(x.t, (slot, slot+.9)):
        x.put(("light", x.front("pine", 11), -12, .5))


def how_many(x):
    his(x)
    x.hers(lean=2)


def one_slot_each(x):
    his(x)
    x.his(dip=nods(x.t, x.at("for good")), eyes=not during(x.t, (.9, 1.02)))


def if_its_bad(x):
    his(x)
    x.hers(lean=1, eyes=not during(x.t, (.4, .52)))


def let_it_go(x):
    his(x)
    x.his(eyes=x.t < .1 or x.t > .8)


def thinks(x):
    his(x)
    x.hers(dip=during(x.t, (.4, 1.2)))


def your_pick(x):
    his(x)
    x.his(lean=1 if x.t > x.at("Your") else 0)


def me(x):
    his(x)
    x.hers(up=hop(x.t, .05, 3), lean=1 if x.t > x.at("You're") else 0)


def i_dont(x):
    his(x)
    x.his(eyes=x.t < x.at("I don't") or x.t > x.at("actually"))


def to_guess(x):
    his(x)
    x.hers(lean=2, up=hop(x.t, x.at("guess"), 3))


def you_walked_me(x):
    his(x)
    you, me_ = x.at("YOU"), x.at("ME")
    x.his(up=hop(x.t, you, 2) + hop(x.t, me_, 2), lean=1)
    x.hers(blush=x.t > me_)


# ---- nothing to feed it
def something_to_put_in(x):
    his(x)
    x.his(lean=1)


def nothing(x):
    his(x)
    x.hers(eyes=not during(x.t, (.5, .62)), dip=x.t > .8)


def dont_sit_down(x):
    his(x)
    go = x.at("I'll be")
    x.hers(up=hop(x.t, .1, 2))
    if x.t > go+.4:
        x.s.haste, x.s.marks["clest"] = 36., 88
    x.his(eyes=not during(x.t, (go+1., go+1.12)))


# ---------------------------------------------------------------- hers again, and more
def at_home(x):
    """As inside(), but tonight she has it on her."""
    held = x.s.poses["clest"]
    inside(x)
    x.hers(armed=held.armed, hold=held.hold)


def hums(x):
    at_home(x)
    swing = max(x.at("Clest gives"), 1.4)
    if x.t < 1.2:
        x.put(("light", x.front("clest", 0), -8, .7*ease(x.t, .1, .3)*(1 - ease(x.t, .7, .5))))
    g.practice(x, "clest", swing, swing+1.1)


def well(x):
    at_home(x)
    x.his(lean=2)


def feels_different(x):
    at_home(x)
    x.hers(eyes=not during(x.t, (.4, .9)))


def bad_different(x):
    at_home(x)
    x.his(lean=1, eyes=not during(x.t, (x.at("When"), x.at("When")+.12)))


def dont_you_dare(x):
    at_home(x)
    x.hers(up=hop(x.t, .05, 3), dx=2)


def closes_it(x):
    at_home(x)
    x.his(mouth=during(x.t, (.4, 1.2)), eyes=not during(x.t, (1.5, 1.62)))


def pine_okay(x):
    at_home(x)
    x.his(dip=nods(x.t, .5))


def clest_okay(x):
    at_home(x)
    g.put_away(x, "clest", .5)


def sit_down(x):
    at_home(x)
    x.his(stand=x.t < 1., legs=x.t >= 1.)


def pick_the_spot(x):
    at_home(x)
    x.his(stand=False, legs=True)
    x.hers(lean=1)
    x.says("clest", "smile", (.4, 99))


def within_reach(x):
    at_home(x)
    x.his(stand=False, legs=True, eyes=False)
    if x.t < 1.4:
        knife(x, 8 - 4*ease(x.t, 1., .3), -5)


# ---------------------------------------------------------------- all of them
ACTS = {
    "a knife": Act((outside, still_sore, its_not, since_the_hearth, thinking, about_what, didnt_hear, you_said, before_i_learn, he_ran, come_back,
                    pulls_it, where_from, the_straw, what_straw, what_cut_me, not_to_hollis, not_the_traders, not_yours, in_my_arm, toss_it,
                    come_get_it, you_want_him, ready_this_time, dots, tilt_it, why, down_the_blade, a_crack, been_fed, fed, the_blade_kept,
                    cut_so_deep, probably, how_long, for_good, by_looking, something_like_it, it_sinks_in, you_what, keeper_thing, since_when,
                    never_asked, feed_knives, much_longer, can_keep_it, mm, fed_it, mhm, feed_mine, a_new_one, its_his, bled_for_it, got_one,
                    sharper, its_mine, the_good_one, no, stops, been_with_me, looks_at_her, only_one, a_good_one, need_a_lotus, okay,
                    back_that_way, okay_again, complained, different_walk, same_road, please, hit_your_head, pine_, let_me_look, nicely,
                    in_my_face, find_out_why, hasnt_blinked, my_feet, is_that_a_yes, walk), {
        11: ((None, .5, "home_swish", .4),)}, ("meadow",), armed=tuple(range(56, 61)), stare=(77,), cast=ROAD, patch="village"),
    "an open slot": Act((drops_it, carried_it, said_i_would, its_wet, mostly_dry, asks_for_it, for_this_part, not_break_it, why_would_i,
                         a_bulb_black, golden, hands_it_over, an_open_slot, how_many, one_slot_each, if_its_bad, let_it_go, thinks, your_pick, me,
                         i_dont, to_guess, you_walked_me), {
        0: ((None, 1.6, "home_land", .9),), 12: (("That is", 0, "home_glow", .5),)}, ("hut",), since=BARE, cast=HOME),
    "nothing": Act((something_to_put_in, nothing, dont_sit_down), {}, ("hut",), since=BARE, cast=HOME),
    "okay": Act((hums, well, feels_different, bad_different, dont_you_dare, closes_it, pine_okay, clest_okay, sit_down, pick_the_spot, within_reach), {
        0: ((None, .1, "home_glow", .5),)}, ("hut",), armed=tuple(range(8)), cast=HOME),
}
