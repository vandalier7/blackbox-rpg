"""The tenth quest as cutscenes: a day with nothing to hunt, a woman without
money, and a boy who went without his boots.

One function per line, as in opening.py. The words are in quests/mire_lines.py.
This one is quiet: nobody hops in the swamp, and a line often has no more than a look.
"""
import math

from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .silver import BARE
from .stage import AWAY, Act


def blink(x, who, *ats):
    x.pose(who, eyes=not during(x.t, *((at, at+.12) for at in ats)))


def still(who, *ats, **how):
    """A line in which somebody has no more than a look, or how they hold their head."""
    def line(x):
        blink(x, who, *ats)
        x.pose(who, **how)
    return line


def on(place, *lines):
    """These lines, all of them at one place. place: a function like them, called first."""
    def at(line):
        def acted(x):
            place(x)
            line(x)
        return acted
    return tuple(at(line) for line in lines)


# ---------------------------------------------------------------- a day off
DOOR = {"pine": -15, "clest": 13}


def ready_to_go(x):
    """Her back to him, and her mind on dinner."""
    x.turned("clest")
    blink(x, "clest", 1.4)
    x.hers(up=hop(x.t, .6, 1))


def so_what(x):
    x.turned("clest", x.t < .15)
    x.hers(lean=1, up=hop(x.t, .15, 2))


def nothing(x):
    x.his(eyes=x.t > .7)


def something_to_hunt(x):
    x.hers(lean=1)
    x.turned("clest", x.t > x.at("hunt"))


def something_to_eat(x):
    g.wag(x, "pine", 9, -9, 1, 5, x.at("Doesn't"))


def some_meat(x):
    x.hers(up=hop(x.t, .1, 2), lean=2)


def you_could(x):
    g.shrug(x, "pine", .2)


def not_coming(x):
    x.turned("clest", x.t < .3)
    x.hers(lean=1)


def hoping(x):
    stay = x.at("you'd stay")
    x.his(eyes=x.t < stay-.6 or x.t > stay, blush=x.t > stay)


def oh(x):
    x.hers(blush=x.t > .4, lean=-1)
    blink(x, "clest", .5, .8)
    x.his(blush=True)


def out_and_back(x):
    back = x.at("Then")
    x.turned("clest", .3 < x.t < back)
    x.hers(blush=x.t > back)


def fine(x):
    x.hers(up=hop(x.t, .05, 2), lean=1, blush=x.t < x.at("But"))


def wouldnt_dream(x):
    x.his(eyes=x.t > 1., dip=nods(x.t, .2))
    x.says("pine", "smile", (.4, 99))


# ---- the haircut
def trimming(x, snips=True):
    """She sits with her back to him. The knife goes up and down behind her head."""
    x.s.marks.update(pine=-7, clest=6)
    x.hers(stand=False, legs=True, left=False)
    g.hold(x, "pine", "knife", 6, -9 - (int(x.now*3) % 2 if snips else 0))


def later(x):
    x.s.dark = x.t < .8
    if x.t > .5:
        x.s.haste = 400.
        trimming(x)


def who_cut_this(x):
    trimming(x, False)
    x.his(lean=2, eyes=not during(x.t, (.8, .92)))


def me(x):
    trimming(x, False)
    x.hers(up=0, lean=1)


def eyes_shut(x):
    trimming(x, False)
    x.his(eyes=x.t < x.at("eyes") or x.t > x.at("eyes")+.6)


def in_a_stream(x):
    trimming(x)
    blink(x, "clest", x.at("In a"))


def explains(x):
    trimming(x)
    x.his(dip=nods(x.t, .2))


def whats_wrong(x):
    """Hold still, he said. Says."""
    trimming(x, False)
    x.hers(left=x.t > .2)
    x.his(lean=-1)


def hold_still(x):
    trimming(x, x.t > x.at("Hold"))
    x.hers(left=x.t < x.at("Hold"))


def slow(x):
    trimming(x)
    x.hers(lean=1, eyes=x.t > .6)


def careful(x):
    trimming(x)
    x.his(lean=1)


def its_hair(x):
    trimming(x)
    x.hers(up=hop(x.t, .1, 1))


def my_seekers(x):
    """He doesn't look up from it."""
    trimming(x, x.t < x.at("Seeker"))
    x.his(eyes=x.t < x.at("Seeker") or x.t > x.at("Seeker")+.7)


def that_got_her(x):
    trimming(x, False)
    x.hers(blush=x.t > .3)
    blink(x, "clest", .5, .8)


def take_your_time(x):
    trimming(x)
    x.hers(blush=True, eyes=x.t < x.at("then"), lean=-1)


def the_water(x):
    trimming(x)
    x.hers(eyes=not during(x.t, (1.2, 2.2)), lean=-1)


def too_short(x):
    trimming(x)
    x.hers(lean=-1)


def liked_it_short(x):
    trimming(x, x.t > 1.4)


def not_that_short(x):
    trimming(x, False)
    x.hers(up=hop(x.t, x.at("THAT"), 2), eyes="tight" if during(x.t, (x.at("THAT"), x.at("THAT")+.4)) else True)


def distinction(x):
    trimming(x)
    x.his(dip=nods(x.t, .3), eyes=x.t < x.at("distinction"))


# ---- the line
LINE = -40


def by_the_line(x):
    x.s.behind.append(("thing", LINE, -10, "clothesline"))
    x.s.marks.update(pine=-15, clest=13)


def a_cord(x):
    x.s.dark = x.t < .8
    if x.t < .5:
        trimming(x)
    else:
        x.s.haste = 400.
        by_the_line(x)
        x.turned("pine")
        g.hand(x, "pine", -8, -13 + (int(x.t*4) % 2 if x.t < 2.6 else 0))


def what_is_that(x):
    x.turned("pine", x.t < .7)
    x.hers(lean=2)


def for_clothes(x):
    x.turned("pine", x.t < x.at("For"))
    if x.t < x.at("For"):
        g.hand(x, "pine", -8, -13)


def on_the_rocks(x):
    x.hers(lean=1)


def it_dawns_on_her(x):
    """A line for clothes. One doesn't put that up for a night."""
    blink(x, "clest", .4, .8)
    x.hers(lean=0)


def a_while(x):
    x.hers(blush=x.t > x.at("a while"), lean=1)


def planning_to(x):
    x.his(eyes=x.t > .5, blush=x.t > .5)


def yeah(x):
    x.hers(blush=True, dip=x.t > .4)


def put_it_higher(x):
    higher = x.at("higher")
    x.hers(blush=x.t < higher, up=hop(x.t, higher, 2), lean=1 if x.t > higher else 0)
    if x.t > higher:
        g.hand(x, "clest", 9, -14)
    x.his(eyes=x.t < x.at("walk"))


# ---------------------------------------------------------------- under one blanket
BED = {"pine": -6, "clest": 5}


def bed(x):
    """She has his arm, and no plans to give it back."""
    x.s.behind.append(("thing", 0, -7, "headboard"))
    x.his(stand=False)
    x.hers(stand=False, lean=3, dip=True, eyes=False)
    x.put(("thing", 0, 2, "bedding"))


def awake(x):
    blink(x, "pine", 1.2, 2.9)


def says_her_name(x):
    x.his(lean=1)


def mhm_no(x):
    x.hers(up=0, lean=3 + (x.t > x.at("no")))


def get_up(x):
    x.hers(lean=4)


def asleep_arm(x):
    x.his(lean=-1, eyes=not during(x.t, (x.at("asleep"), x.at("asleep")+.5)))


def thoughtful(x):
    x.his(eyes=x.t < .9)


def holds_tighter(x):
    x.his(dx=-1 if during(x.t, (.4, 1.)) else 0, lean=-1 if during(x.t, (.4, 1.)) else 0)
    x.hers(dx=-1 if x.t > 1. else 0, lean=4)


def i_know(x):
    x.hers(lean=4)
    x.says("clest", "smile", (.4, 99))


def gives_up(x):
    x.his(eyes=x.t < .5)


def have_we(x):
    """One eye would do. She opens both, and regrets it."""
    x.hers(eyes=during(x.t, (.3, 1.1)))


def snuggles(x):
    x.hers(dx=-1 if x.t > .4 else 0, lean=4 if x.t > .4 else 3)
    x.his(blush=x.t > .8)


def eventually(x):
    x.his(eyes=not during(x.t, (.8, 1.4)))


def still_alive(x):
    x.hers(eyes=x.t > x.at("look") and x.t < x.at("alive"), lean=2)


def the_sun(x):
    x.his(left=x.t > .4, eyes=not during(x.t, (1.6, 1.72)))


def let_go(x):
    x.his(lean=1)
    blink(x, "pine", .9)


def in_a_bit(x):
    x.hers(lean=4)
    x.his(eyes=x.t < 1., lean=1 if x.t > 1. else 0)


# ---------------------------------------------------------------- at the Guild's steps
STEPS = {"pine": -34, "clest": -14, "nessa": 26}


def comes_up(x):
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-90)
    if x.t < 3.:
        x.s.marks["nessa"] = 46
    x.turned("nessa", x.t < 1.4)


def please_are_you(x):
    x.pose("nessa", lean=1, eyes=not during(x.t, (.7, .82)))


def we_are(x):
    x.his(lean=1 if x.t > x.at("What") else 0, dip=nods(x.t, .1))


def my_boy(x):
    x.pose("nessa", eyes=x.t < x.at("He hasn't"), lean=1)
    g.point(x, "nessa", x.at("He ran"), far=(-6, -10), y=-8) if x.at("He ran") < x.t < x.at("He hasn't") else None


def how_old(x):
    x.his(lean=1)
    blink(x, "clest", .5)


def seven(x):
    x.pose("nessa", dip=x.t < x.at("Please"), lean=1)
    x.hers(lean=1 if x.t > x.at("Please") else 0)


def no_money(x):
    listen = x.at("I thought")
    x.pose("nessa", dip=x.at("I don't") < x.t < listen, eyes=not during(x.t, (listen, listen+.6)))


def looks_at_pine(x):
    x.turned("clest", x.t > .3)
    blink(x, "pine", 1.)


def which_way(x):
    x.turned("clest", x.t < .2)
    x.his(lean=1)


def eastern_edge(x):
    x.turned("nessa")
    g.hand(x, "nessa", -9, -9)


def why_run(x):
    x.hers(lean=1)


def over_a_boot(x):
    x.pose("nessa", dip=x.t > x.at("Over"))


def a_boot(x):
    x.hers(lean=1, eyes=not during(x.t, (.4, .52)))


def go_without(x):
    without = x.at("I told him")
    x.pose("nessa", dip=x.t > without, eyes=x.t < x.at("without"))


def says_nothing(x):
    """She knows what it is to go without."""
    x.hers(dip=x.t > .5)
    x.pose("nessa", dip=True)


def didnt_mean(x):
    x.pose("nessa", eyes="tight", dip=True)


def well_find_him(x):
    x.his(lean=1)
    x.pose("nessa", dip=x.t < .7)


def not_in_trouble(x):
    home = x.at("I just")
    x.pose("nessa", lean=2 if x.t < x.at("I was") else 1, eyes=not during(x.t, (x.at("I was"), x.at("I was")+.9)) and x.t < home+1.4)


def tell_him_yourself(x):
    """As sure as anything."""
    go = x.at("when he")
    x.hers(up=hop(x.t, .05, 2), lean=1)
    x.pose("nessa", eyes=not during(x.t, (go, go+.12)))


# ---------------------------------------------------------------- one boot
MUD = {"pine": -30, "clest": -6}
PRINTS = 10


def prints(x):
    x.s.behind.append(("thing", PRINTS, 1, "prints"))
    x.hers(stand=False, dip=True)


def at_the_edge(x):
    x.s.haste = 26.
    x.s.behind.append(("thing", PRINTS, 1, "prints"))
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-92)
    if x.t > 2.8:
        x.hers(stand=False, dip=True)


def here(x):
    prints(x)
    g.hand(x, "clest", 9, -3)


def found_him(x):
    prints(x)
    x.his(lean=1)
    x.hers(dip=False)


def come_look(x):
    prints(x)
    x.turned("clest", x.t > x.at("Come"))


def both_down(x):
    x.s.marks["pine"] = -22
    prints(x)
    if x.t > .5:
        x.his(stand=False, dip=True)


def crouching(x):
    both_down(x)
    x.his(stand=False, dip=True)


def small_feet(x):
    crouching(x)
    g.point(x, "clest", .1, x.at("Small"), x.at("One"), far=(7, 11), y=-3)


def the_argument(x):
    crouching(x)
    x.his(dip=nods(x.t, .5))


def stopped_too(x):
    crouching(x)
    g.point(x, "clest", .1, x.at("too"), far=(9, 14), y=-3)


def knees_down(x):
    crouching(x)
    g.hand(x, "clest", 11, -3)
    x.hers(lean=1, eyes=not during(x.t, (1.6, 1.72)))


def a_frog(x):
    crouching(x)
    x.his(dip=False)


def maybe(x):
    crouching(x)
    x.hers(dip=False)


def ate_frogs(x):
    crouching(x)
    x.turned("clest", x.t > .3)
    x.hers(dip=False)


def big_ones(x):
    crouching(x)
    x.turned("clest", x.t < x.at("Big"))
    x.hers(eyes=x.t < x.at("Big"), dip=False)


def a_look(x):
    """One look, one grin, and up."""
    up = x.at("Clest grins")
    if x.t < up:
        crouching(x)
        x.his(dip=False)
        x.hers(dip=False)
    else:
        x.s.behind.append(("thing", PRINTS, 1, "prints"))
        x.s.marks["pine"] = -22
        x.says("clest", "smile", (up, 99))
        x.hers(up=hop(x.t, up, 2))
    x.turned("clest")


def come_on(x):
    x.s.behind.append(("thing", PRINTS, 1, "prints"))
    x.s.haste, x.s.marks["pine"] = 30., -22
    if x.t > .8:
        x.s.marks["clest"] = 88
    if x.t > 1.6:
        x.s.marks["pine"] = 88


# ---------------------------------------------------------------- the left one
WOOD = {"pine": -34, "clest": -10}
STANDS = 12


def boot(x):
    x.s.behind.append(("thing", STANDS, -2, "boot"))


def stands_there(x):
    boot(x)
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-92)
    x.hers(lean=1 if x.t > 3. else 0)


def there_it_is(x):
    boot(x)
    x.his(lean=1)


def came_off(x):
    boot(x)
    x.hers(dip=nods(x.t, .3))


def in_hand(x, y=-6):
    x.s.marks["clest"] = STANDS-10
    g.hold(x, "clest", "boot", 8, y)


def picks_it_up(x):
    x.s.marks["clest"] = STANDS-10
    if x.t < 1.2:
        boot(x)
        x.hers(stand=x.t < .7, dip=x.t > .7)
    else:
        in_hand(x)


def falling_apart(x):
    in_hand(x, -7)
    x.hers(lean=1)


def why_they_fought(x):
    in_hand(x)
    x.his(lean=1)


def the_sole(x):
    in_hand(x, -8)
    x.hers(eyes=not during(x.t, (x.at("practically"), x.at("practically")+.12)))


def wipes(x):
    """Carefully, for her."""
    in_hand(x, -7)
    x.put(("hand", x.front("clest", 8 + round(1.5*math.sin(x.t*7)) if x.t < 2 else 8), -9, None))
    x.hers(dip=True)


def give_it_back(x):
    in_hand(x)
    x.his(dip=nods(x.t, .3))
    x.turned("clest", False)


def tucks_away(x):
    if x.t < .7:
        in_hand(x, -6 + round(3*ease(x.t, .2, .4)))
    x.s.marks["clest"] = STANDS-10


def straight_line(x):
    """From here on he ran."""
    x.s.marks.update(clest=2, pine=-20)
    x.s.behind.append(("thing", 40, 1, "running"))


def ran(x):
    straight_line(x)
    x.hers(lean=1)


def not_stopping(x):
    straight_line(x)
    g.hand(x, "clest", 10, -7)


def something_followed(x):
    straight_line(x)
    x.turned("clest", x.t < x.at("following"))


def looks_further(x):
    straight_line(x)
    x.his(lean=2)
    x.hers(lean=1)


def listens(x):
    straight_line(x)
    x.hers(eyes=not during(x.t, (.4, 2.2)))


def stay_close(x):
    straight_line(x)
    if x.t > .3:
        g.take_out(x, "clest", .3)
    x.turned("clest", x.t > x.at("so stay") + .6)


def i_am_close(x):
    straight_line(x)
    x.s.marks["pine"] = -14


# ---------------------------------------------------------------- the pond
SHORE = {"pine": -34, "clest": -14}
BOY = 42                                     # where he sits, in the water


def boy(x, lump=None):
    """Never moves. lump 0..1: how far it has come, from one shoulder to the other."""
    x.s.behind.append(("body", BOY, -15, "ori"))
    if lump is not None:
        x.s.behind.append(("thing", BOY - 3 + round(6*lump), -10, "lump"))
    x.s.behind.append(("thing", BOY, -6, "ripples"))


def sits_there(x):
    boy(x)
    x.s.haste = 22.
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-92)


def there(x):
    boy(x)
    x.hers(lean=1)


NEARER, NEAREST = 0, 14


def near(x, where=NEARER):
    x.s.haste, x.s.marks["clest"] = 14., where


def slowly(x):
    boy(x)
    near(x)


def ori(x):
    boy(x)
    near(x)
    x.hers(lean=1)


def mum_sent_us(x):
    boy(x)
    near(x)
    x.hers(lean=1, eyes=not during(x.t, (.9, 1.02)))


def no_response(x):
    boy(x)
    near(x, NEAREST)


def wants_you_home(x):
    boy(x)
    near(x, NEAREST)
    x.hers(dip=True)


def steps_behind(x):
    boy(x)
    near(x, NEAREST)
    x.his(lean=1, eyes=not during(x.t, (1., 1.12)))


def said_so_herself(x):
    boy(x)
    near(x, NEAREST)
    if x.t > .4:
        g.hand(x, "clest", 9, -7)


def remains_still(x):
    boy(x)
    near(x, NEAREST)
    x.hers(lean=1)


def clest_(x):
    boy(x)
    near(x, NEAREST)
    x.his(lean=2)


def what(x):
    boy(x)
    near(x, NEAREST)
    x.turned("clest", x.t > .1)


def his_shoulder(x):
    boy(x)
    near(x, NEAREST)
    x.turned("clest", x.t < x.at("shoulder"))
    g.hand(x, "pine", 9, -9)


def it_moves(x):
    boy(x, ease(x.t, 1., 3.))
    near(x, NEAREST)
    x.hers(lean=-1 if x.t > 2. else 0)


def under_his_skin(x):
    """There and back, for as long as it is to be seen."""
    boy(x, .5 + .5*math.cos(x.now*1.1))
    near(x, NEAREST)


def stares(x):
    under_his_skin(x)
    x.hers(lean=-1)


def what_the_hell(x):
    under_his_skin(x)
    x.hers(dx=-1, lean=-1)


def dont_touch(x):
    under_his_skin(x)
    g.hand(x, "pine", 10, -9)
    x.his(lean=2)


def can_cut_it(x):
    under_his_skin(x)
    g.take_out(x, "clest", x.at("I can"), g.QUICK)


def get_back(x):
    under_his_skin(x)
    x.his(lean=2)


def close_enough(x):
    under_his_skin(x)
    x.hers(lean=2, dx=2 if x.t > .5 else 0)


def now(x):
    under_his_skin(x)
    x.his(lean=2, eyes="tight" if x.t > x.at("NOW") else True, up=hop(x.t, x.at("NOW"), 2))
    x.hers(lean=1)


def shit(x):
    under_his_skin(x)
    x.s.haste, x.s.marks["clest"] = 90., -12
    x.hers(up=hop(x.t, .05, 5), left=False)


def heaves(x):
    under_his_skin(x)
    x.s.marks["clest"] = -12
    x.s.dark = x.t > 1.2


# ---------------------------------------------------------------- after
QUIET = {"pine": -28, "clest": -2}
LIES, SEED = 16, -16


def lies(x, how="ori lying"):
    x.s.behind.append(("body", LIES, -3 if how == "ori wrapped" else -5, how))


def seed(x):
    x.s.behind.append(("thing", SEED, -1, "seed"))


def it_is_over(x):
    lies(x)
    seed(x)
    x.s.dark = x.t < .3
    x.turned("clest", x.t < 1.8)


def notices(x):
    lies(x)
    seed(x)
    kneels(x)
    x.his(dip=x.t > .4)


def kneels(x):
    x.hers(stand=False, dip=True)


def pockets_it(x):
    lies(x)
    kneels(x)
    if x.t < 1.2:
        seed(x)
        x.his(stand=x.t < .4, dip=True)
        if x.t > .4:
            g.hand(x, "pine", 10, -2)
    elif x.t < 2.2:
        g.hold(x, "pine", "seed", 8 - 5*ease(x.t, 1.5, .5), -5)


def beside_him(x):
    lies(x)
    kneels(x)


def his_name(x):
    beside_him(x)
    x.hers(dip=False)


def looks_over(x):
    beside_him(x)
    x.his(lean=1 if x.t > .4 else 0)


def quiet(x):
    beside_him(x)


def hes_cold(x):
    beside_him(x)
    g.hand(x, "clest", 9, -4)
    g.devastated(x, "clest", x.at("cold"))


def his_cheek(x):
    beside_him(x)
    g.hand(x, "clest", 10, -4)
    g.devastated(x, "clest")


def give_me(x):
    beside_him(x)
    g.devastated(x, "clest")
    x.his(eyes=not during(x.t, (.6, .72)))


OTHER = 34                                   # the side of him where she isn't


def the_coat(x):
    """He is there before she has said it."""
    wrap = 2.4
    lies(x, "ori wrapped" if x.t > wrap else "ori lying")
    kneels(x)
    x.s.haste, x.s.marks["pine"] = 44., OTHER
    x.his(left=x.t > 1.3)
    if x.t > 1.4:
        x.his(stand=False, dip=True)
    g.devastated(x, "clest")


def ill_carry(x):
    lies(x, "ori wrapped")
    kneels(x)
    x.s.marks["pine"] = OTHER
    x.his(left=True, stand=False)


def i_can(x):
    ill_carry(x)
    x.hers(dip=False)


def i_know_you_can(x):
    ill_carry(x)
    x.his(eyes=x.t < .5)


def arms(x, who, way, y=-3):
    """Somebody has him in both arms, wherever they go: a hand under each end of him. way: to which side they look, and his head is."""
    x.pose(who, away=2, left=way < 0)
    x.put(("body", lambda at: at[who] + way*8, y, "ori wrapped" if way < 0 else "ori wrapped right"),
          *(("hand", lambda at, far=far: at[who] + way*far, y+3, None) for far in (1, 15)))


def lifts(x):
    kneels(x)
    x.s.marks["pine"] = OTHER-6
    x.his(left=True, stand=x.t > 1.2)
    if x.t < 1.2:
        lies(x, "ori wrapped")
    else:
        arms(x, "pine", -1, -1 - round(2*ease(x.t, 1.2, 1.2)))


def back_to_her(x):
    x.s.marks["pine"] = OTHER-6
    arms(x, "pine", -1)


def told_her(x):
    back_to_her(x)
    x.hers(dip=x.t > x.at("bring"))


def hers_quiet(x):
    back_to_her(x)
    x.hers(dip=True, eyes=x.t < .8)


def water_and_path(x):
    path = x.at("Then")
    back_to_her(x)
    x.hers(dip=x.t < path)
    x.turned("clest", x.t > path)


def get_the_boot(x):
    back_to_her(x)
    x.turned("clest", x.t < .2)


def picked_it_up(x):
    back_to_her(x)
    g.hold(x, "clest", "boot", 8, -5)
    x.hers(dip=x.t > x.at("I picked"))


def right(x):
    back_to_her(x)
    x.his(eyes=x.t < .4)


def leave(x):
    """The way they came."""
    back_to_her(x)
    x.s.haste = 14.
    if x.t > .3:
        x.s.marks["clest"] = -92
    if x.t > .8:
        x.s.marks["pine"] = -92
    x.s.dark = x.t > 4.


# ---------------------------------------------------------------- at the gate
GATE = {"pine": -12, "clest": -34, "nessa": 18}


def in_his_arms(x):
    arms(x, "pine", 1)


def she_runs(x):
    in_his_arms(x)
    x.s.haste = 20.
    if x.t < .06:
        x.s.marks.update(pine=-70, clest=-92)
    if x.t < 3.4:
        x.s.marks["nessa"] = 52
    else:
        x.s.haste = 40.


def you_found(x):
    in_his_arms(x)
    x.pose("nessa", lean=2)


def she_sees(x):
    in_his_arms(x)
    x.pose("nessa", lean=0 if x.t > .8 else 2)
    x.his(dip=True)


def is_he_asleep(x):
    in_his_arms(x)
    x.his(dip=True)
    x.pose("nessa", lean=1)


def no_words(x):
    in_his_arms(x)
    x.his(dip=True)
    x.hers(mouth=during(x.t, (.6, 1.1), (1.8, 2.2)), dip=x.t > 2.4)
    if x.t > 2.4:
        x.hers(eyes=False)


def no(x):
    in_his_arms(x)
    x.hers(dip=True, eyes=False)


def im_sorry(x):
    no(x)
    x.his(dip=x.t > .8)
    g.devastated(x, "nessa", x.at("sorry"))


def in_hers(x):
    """She has him, and doesn't look up again."""
    arms(x, "nessa", -1)
    g.devastated(x, "nessa")


def takes_him(x):
    over = 1.4
    if x.t < over:
        in_his_arms(x)
        x.s.marks["nessa"] = 10
        g.devastated(x, "nessa")
    else:
        in_hers(x)
    x.his(dip=True, eyes=x.t < 3.)
    x.hers(dip=True)


def silence(x):
    in_hers(x)
    x.hers(dip=True)
    x.his(dip=True)


def did_you_tell_him(x):
    in_hers(x)
    x.hers(dip=x.t < .6)


def asked_what(x):
    in_hers(x)


def i_told_him(x):
    in_hers(x)
    x.hers(lean=1)


def did_he_hear(x):
    in_hers(x)
    x.his(eyes=x.t < .8)


def i_dont_know(x):
    in_hers(x)
    g.devastated(x, "clest", x.at("I don't"))


def gives_the_boot(x):
    """All the way over to her."""
    give = 2.
    in_hers(x)
    x.s.haste, x.s.marks["clest"], x.s.marks["pine"] = 24., -14, -34
    x.hers(dip=True)
    if x.t < give:
        g.hold(x, "clest", "boot", 8, -6)
    else:
        the_boot(x)


def the_boot(x):
    x.put(("thing", x.front("nessa", 7), -4, "boot"))


def with_boot(x):
    in_hers(x)
    the_boot(x)
    x.s.marks.update(clest=-14, pine=-34)


def oh_nessa(x):
    with_boot(x)
    x.hers(dip=True)


def holds_it(x):
    with_boot(x)
    x.pose("nessa", lean=1)
    x.hers(dip=True)


def bringing_him_home(x):
    with_boot(x)
    x.hers(dip=True, eyes=x.t < 1.2)


def couldnt(x):
    with_boot(x)
    x.his(lean=1)


def falls_silent(x):
    with_boot(x)
    x.his(dip=x.t > .3)


def looks_away(x):
    with_boot(x)
    x.turned("clest", x.t > .3)
    x.hers(dip=x.t > .8)


def payment(x):
    with_boot(x)
    x.turned("clest", x.t < 1.)


def not_that(x):
    with_boot(x)
    x.hers(lean=1)


def keep_it(x):
    with_boot(x)
    x.turned("clest", x.t > 1.)
    x.hers(dip=x.t > 1.)


# ---------------------------------------------------------------- the long road
ROAD = {"pine": -26, "clest": -4}


def walking(x):
    x.s.walk = True


def down(x):
    """She looks at the road, right in front of her."""
    x.s.walk = True
    x.hers(dip=True)


def says_pine(x):
    down(x)


def hm(x):
    down(x)
    x.his(lean=1)


def like_it_was(x):
    x.s.walk = x.t < x.at("like")
    x.hers(dip=True, eyes=x.t < x.at("was"))


def stopped(x):
    x.his(lean=1)
    x.hers(dip=True)


def never_mind(x):
    x.s.walk = x.t > .6
    x.hers(dip=x.t > .3)


def like_easy(x):
    down(x)
    x.hers(eyes=not during(x.t, (x.at("Like"), x.at("Like")+.8)))


def it_wasnt(x):
    down(x)
    x.his(eyes=not during(x.t, (.4, .9)))


def the_strap(x):
    down(x)
    if x.t < 1.6:
        g.hand(x, "pine", 4, -9 - during(x.t, (.5, .8)))


def was_waiting(x):
    down(x)
    x.hers(eyes=x.t < 1.2)


def he_looks(x):
    down(x)
    x.his(dip=x.t > .5)


def kicks(x):
    down(x)
    x.hers(lean=2 if during(x.t, (.4, .7)) else 0)


def something_else(x):
    x.s.walk = x.t < .8
    x.hers(dip=x.t < x.at("something"), eyes="tight" if x.t > x.at("something") else True)


def no_answer(x):
    x.hers(dip=True, eyes=x.t < .6)


def asks_pine(x):
    x.s.walk = x.t < .5
    x.turned("clest", x.t > .8)


def go_sit(x):
    x.turned("clest")
    x.hers(dip=x.t > x.at("sit"))


def of_course(x):
    """Beside her now, not behind."""
    x.s.haste, x.s.marks["pine"] = 20., -17
    x.turned("clest", x.t < x.at("Come"))


def to_the_lotus(x):
    x.s.haste, x.s.marks["pine"] = 14., -17
    if x.t > .4:
        x.s.marks.update(clest=AWAY+12, pine=AWAY)
    x.s.dark = x.t > 4.5


# ---------------------------------------------------------------- beaten, by a fire
FIRE = 0
FIRESIDE = {"pine": -20, "clest": 20}


def fireside(x):
    x.s.behind += [("thing", spot, -2, "seat") for spot in FIRESIDE.values()] + [("fire", FIRE, -4, None)]
    x.his(stand=False, legs=True)
    x.hers(stand=False, legs=True)


def can_you_hear(x):
    x.his(lean=2)
    x.hers(dip=True, eyes=False)


def under_the_skin(x):
    g.devastated(x, "clest")
    x.his(lean=1)


def hand_over_mouth(x):
    g.devastated(x, "clest")
    if x.t > .3:
        g.hand(x, "clest", 4, -6)


def his_little_face(x):
    g.devastated(x, "clest")


def how_to_fight_that(x):
    g.devastated(x, "clest")
    x.hers(dip=x.t < x.at("How"), lean=1)


def he_doesnt_know(x):
    g.devastated(x, "clest")
    x.his(dip=x.t > .8)


def beside_her(x):
    g.devastated(x, "clest")
    x.s.haste, x.s.marks["pine"] = 24., 36
    x.his(left=True, stand=x.t < 2.6, legs=x.t >= 2.6)


def peels_it_off(x):
    x.s.marks["pine"] = -12
    x.his(stand=True, legs=False)
    if x.t > .4:
        g.hold(x, "pine", "strand", 9 + 8*(1 - ease(x.t, .8, .6)), -7)


def showing(x, who="pine"):
    x.s.marks["pine"] = -12
    x.his(stand=True, legs=False)
    g.hold(x, who, "strand", 9, -7)


def still_curled(x):
    showing(x)
    x.hers(lean=1, eyes=not during(x.t, (1.2, 1.32)))


def give_me_that(x):
    showing(x)
    x.hers(lean=2, dip=False)


def into_the_resin(x):
    x.s.marks["pine"] = -12
    x.his(stand=True, legs=False, lean=1)
    g.hold(x, "clest", "resin", 8, -5)
    if x.t < 2.:
        x.put(("thing", x.front("clest", 8), round(-14 + 4*ease(x.t, .5, .6)), "strand"))


def drive_a_stake(x):
    x.s.marks["pine"] = -12
    x.his(stand=True, legs=False)
    x.hers(stand=True, legs=False, lean=1)
    g.hold(x, "clest", "stick", 8, -6 + 3*during(x.t, (x.at("stake"), x.at("stake")+.2)))


def ill_coat_it(x):
    x.s.marks["pine"] = -12
    x.his(stand=True, legs=False, dip=nods(x.t, .1))
    x.hers(stand=True, legs=False)


def again(x):
    """Up already."""
    x.hers(stand=x.t > .3, legs=x.t <= .3, lean=1)


def eat_something(x):
    g.hold(x, "pine", "loaf end", 9, -6)


def not_hungry(x):
    eat_something(x)
    x.turned("clest", x.t > .2)


def didnt_ask(x):
    eat_something(x)
    x.his(lean=1)
    x.turned("clest", x.t < .9)


def shaking(x):
    g.hand(x, "clest", 8 + int(x.t*12) % 2, -5)
    x.his(lean=1)


def theyre_fine(x):
    x.turned("clest", x.t > .2)


def a_moment(x):
    x.s.haste, x.s.marks["pine"] = 24., 6
    x.his(stand=True, legs=False)


def tends(x):
    x.s.marks["pine"] = 6
    x.his(stand=False, legs=False)
    g.hand(x, "pine", 7 + int(x.t*2) % 2, -5)
    x.hers(eyes=not during(x.t, (1., 2.)))


def almost_had_it(x):
    x.hers(lean=2)


def doesnt_count(x):
    x.his(eyes=x.t < .8)


def i_know_loud(x):
    x.hers(eyes="tight", lean=2)


def sit_down(x):
    x.hers(stand=True, legs=False)
    x.his(lean=1)


def not_done(x):
    x.hers(stand=True, legs=False, lean=1)


def neither_am_i(x):
    sit = x.at("Sit")
    x.hers(stand=x.t < sit+.3, legs=x.t >= sit+.3)


def can_still_fight(x):
    tends(x)
    x.hers(lean=1)


def i_know_quietly(x):
    tends(x)
    x.his(dip=nods(x.t, .2))


def last_wrap(x):
    tends(x)


def why_im_fixing_it(x):
    x.s.marks["pine"] = 6
    x.his(stand=False, legs=False, lean=1)
    x.hers(dip=x.t > 1.2)


# ---------------------------------------------------------------- all of them
def beside_the_fire(*lines):
    return Act(on(fireside, *lines), {}, ("camp",), cast=FIRESIDE, patch="bog")


ACTS = {
    "day off": Act((ready_to_go, so_what, nothing, still("clest", .5, lean=1), still("pine", .6), still("clest", .5, .9), something_to_hunt,
                    something_to_eat, some_meat, you_could, still("clest", .5, .9, dip=True), not_coming, hoping, oh, out_and_back, fine, wouldnt_dream,
                    later, who_cut_this, me, eyes_shut, in_a_stream, explains, whats_wrong, hold_still, slow, careful, its_hair, my_seekers,
                    that_got_her, take_your_time, the_water, too_short, liked_it_short, not_that_short, distinction, a_cord)
                   + on(by_the_line, what_is_that, for_clothes, on_the_rocks, you_could, it_dawns_on_her, a_while, planning_to, yeah, put_it_higher), {
        17: ((None, 1., "home_swish", .3),), 31: ((None, .4, "home_swish", .3), (None, 1.6, "home_plip", .3))}, ("lotus bank",), cast=DOOR),
    "one blanket": Act(on(bed, awake, says_her_name, mhm_no, awake, get_up, asleep_arm, still("clest", dip=True, eyes=False), awake, i_know, thoughtful,
                          still("clest", eyes=False), holds_tighter, gives_up, says_her_name, still("clest", eyes=False), let_go, i_know, gives_up,
                          awake, awake, have_we, eventually, still("clest", eyes=False), snuggles, eventually, get_up, awake, still_alive, thoughtful,
                          still("clest", eyes=False), the_sun, let_go, in_a_bit), {}, ("black",), since=BARE, cast=BED),
    "no request": Act((comes_up, please_are_you, we_are, my_boy, how_old, seven, still("clest", .8, lean=1), no_money, looks_at_pine, which_way, eastern_edge,
                       why_run, over_a_boot, a_boot, go_without, says_nothing, didnt_mean, well_find_him, not_in_trouble, tell_him_yourself),
                      {}, ("city",), cast=STEPS),
    "small feet": Act((at_the_edge, here, found_him, come_look, both_down, small_feet, the_argument, stopped_too, maybe, knees_down, a_frog, maybe,
                       a_frog, ate_frogs, a_frog, big_ones, a_look, come_on), {}, ("meadow",), cast=MUD, patch="bog"),
    "left boot": Act((stands_there, there_it_is, came_off, picks_it_up, falling_apart, why_they_fought, the_sole, wipes, give_it_back, in_hand, tucks_away,
                      straight_line, ran, ran, not_stopping, looks_further, ran, straight_line, something_followed, looks_further, looks_further, ran, listens,
                      stay_close, i_am_close), {11: ((None, .5, "home_plip", .3),)}, ("meadow",), armed=(24,), cast=WOOD, patch="trees"),
    "ori": Act((sits_there, there, slowly, ori, ori, mum_sent_us, no_response, wants_you_home, steps_behind, said_so_herself, remains_still, clest_, what,
                his_shoulder, it_moves, stares, what_the_hell, dont_touch, can_cut_it, get_back, close_enough, now, shit, heaves), {
        2: ((None, .5, "home_plip", .3), (None, 1.3, "home_plip", .25)), 23: ((None, .3, "home_land", 1.),)},
        ("meadow",), armed=tuple(range(19, 24)), cast=SHORE, patch="pond"),
    "his coat": Act((it_is_over, notices, pockets_it, his_name, looks_over, quiet, hes_cold, his_cheek, give_me, the_coat, ill_carry, i_can, i_know_you_can,
                     lifts, told_her, back_to_her, hers_quiet, water_and_path, get_the_boot, right, picked_it_up, right, leave),
                    {}, ("meadow",), cast=QUIET, patch="pond"),
    "at the gate": Act((she_runs, you_found, she_sees, is_he_asleep, no_words, no, im_sorry, takes_him, silence, did_you_tell_him, asked_what,
                        did_you_tell_him, i_told_him, did_he_hear, i_dont_know, gives_the_boot, oh_nessa, holds_it, bringing_him_home, couldnt, oh_nessa,
                        falls_silent, oh_nessa, looks_away, payment, not_that, not_that, keep_it), {}, ("meadow",), cast=GATE, patch="grass"),
    "the long road": Act((walking, says_pine, hm, down, like_it_was, stopped, never_mind, down, like_easy, it_wasnt, down, the_strap, was_waiting, down,
                          was_waiting, he_looks, kicks, something_else, stopped, no_answer, down, asks_pine, stopped, go_sit, of_course, to_the_lotus),
                         {}, ("meadow",), cast=ROAD, patch=False),
    "his little face": beside_the_fire(can_you_hear, under_the_skin, hand_over_mouth, his_little_face, how_to_fight_that, he_doesnt_know, beside_her),
    "a stake": beside_the_fire(peels_it_off, still_curled, give_me_that, into_the_resin, drive_a_stake, ill_coat_it),
    "again": beside_the_fire(again),
    "didn't ask": beside_the_fire(eat_something, not_hungry, didnt_ask),
    "a moment": beside_the_fire(shaking, theyre_fine, a_moment, tends),
    "almost": beside_the_fire(almost_had_it, doesnt_count, i_know_loud),
    "sit": beside_the_fire(sit_down, not_done, neither_am_i),
    "her hand": beside_the_fire(can_still_fight, i_know_quietly, last_wrap, why_im_fixing_it),
}
