"""The third quest as cutscenes: no money, a trader with a soft heart, and what
a Lotus is for.

One function per line, as in opening.py. The words are in quests/story.py
(silver_start, silver_arrival, SILVER_*, silver_skills, silver_celebration).
What depends on the game (their money, the rent, her first skill) is acted by
the second, not by the word. In the Lotus she has no weapon on her.
"""
import math

from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .stage import Act
from .starting import camp

BARE = 99                                    # Act.since: she never has it in this one


# ---------------------------------------------------------------- after the cake
def by_the_fire(x):
    camp(x, .25, True)


def last_of_it(x):
    """Gone."""
    by_the_fire(x)
    g.eat(x, "clest", "half cake", "half cake", 0, .9)
    if x.t > .95:
        x.pose("clest", away=0, armed=False)
        x.s.props = [prop for prop in x.s.props if prop[3] != "half cake" and prop[0] != "hand"]
    x.hers(eyes=x.t < 1. or x.t > 2.2)


def how_much(x):
    """An empty hand."""
    by_the_fire(x)
    ask = x.at("How much")
    x.his(eyes=not during(x.t, (.4, .52)))
    x.hers(lean=2 if x.t > ask else 0)
    if x.t > ask:
        g.wag(x, "clest", 10, -6, 1, 5, x.at("now"))


def this_much(x):
    """One, two, three. That was it."""
    by_the_fire(x)
    g.count_coins(x, "pine", .1)
    x.hers(lean=2)


def dots(x):
    by_the_fire(x)
    x.pose("pine", away=1)
    x.put(("hand", x.front("pine", 11), -3, None), *(("coin", x.front("pine", 9 + n % 2), -7 - 2*n, None) for n in range(5)))
    x.hers(lean=2, eyes=not during(x.t, (.6, .75), (.95, 1.1)))
    x.says("clest", "...", (.1, 99))


def still(x):
    by_the_fire(x)
    x.hers(up=hop(x.t, .1, 4), lean=1)
    x.his(eyes="tight" if during(x.t, (.15, .7)) else True)


def busy(x):
    by_the_fire(x)
    g.shrug(x, "pine", .2)
    if x.t > 1.6:
        x.his(eyes=True)


def my_life(x):
    by_the_fire(x)
    life = x.at("my life")
    x.hers(up=hop(x.t, life, 4), lean=2, eyes="tight" if during(x.t, (life, life+.6)) else True)
    if x.t < life:
        g.wave(x, "clest", 10, -9, 2, 10)
    x.says("clest", "angry", (life, 99))


def grateful(x):
    """A little bow, from the log."""
    by_the_fire(x)
    very = x.at("I'm very")
    bows = very < x.t < very+1.1
    x.his(eyes=x.t < very or x.t > very+1.3, lean=2 if bows else 0, dip=bows)


def making_fun(x):
    by_the_fire(x)
    x.hers(lean=2, eyes=not during(x.t, (.3, .42)))


def a_little(x):
    by_the_fire(x)
    x.his(eyes=False, dip=nods(x.t, .2))
    x.says("pine", "smile", (.3, 99))


def stronger(x):
    by_the_fire(x)
    g.wag(x, "pine", 9, -10, 1, 5, x.at("before"))
    x.his(eyes=x.t > .5)
    x.hers(lean=1 if x.t > x.at("stronger") else 0)


def better_weapon(x):
    """At last!"""
    by_the_fire(x)
    buy = x.at("better")
    x.hers(up=hop(x.t, .1, 3), lean=2 if x.t > .4 else 0)
    if x.t > buy:
        g.shine(x, "clest")


def a_lotus(x):
    by_the_fire(x)
    lotus = x.at("a Lotus")
    x.his(eyes=x.t > x.at("We're"), dip=nods(x.t, .2))
    x.hers(lean=2 if x.t < lotus else -1)


def why_you(x):
    by_the_fire(x)
    you = x.at("YOU")
    x.hers(lean=2)
    if x.t > you-.1:
        g.point(x, "clest", you-.1, you)


def do_you_know(x):
    by_the_fire(x)
    x.his(lean=1, eyes=not during(x.t, (.7, .82)))
    x.hers(lean=0)


def never_had(x):
    """The end of that sentence she says to the grass."""
    by_the_fire(x)
    huts, it, never = x.at("Keepers"), x.at("That's it"), x.at("I never")
    if huts < x.t < it:                      # a roof
        g.hand(x, "clest", 9, -10 + round(3*abs(math.sin((x.t-huts)*4))))
    x.hers(left=x.t < never, eyes=x.t < x.at("remember"), dip=x.t > never+.5)
    x.his(eyes=not during(x.t, (never+.4, never+.55)))


def show_you(x):
    """He looks at her. Then he gets up, and she has somewhere to be."""
    by_the_fire(x)
    come, show = x.at("Come on"), x.at("I'll show")
    if x.t > come:
        x.his(stand=True, legs=False, up=hop(x.t, come, 2))
    if x.t > show:
        x.s.marks["pine"], x.s.haste = 80, 30.
    x.hers(left=come-.6 < x.t < show+1., dip=x.t < come-.6)
    if x.t > show+1.1:
        x.hers(stand=True, legs=False, up=hop(x.t, show+1.1, 2))
    if x.t > show+1.6:
        x.s.marks["clest"] = 80


# ---------------------------------------------------------------- back in the city
def how_much_is_it(x):
    """In from the gate, side by side."""
    x.s.haste = 30.
    if x.t < .06:
        x.s.marks.update(pine=-86, clest=-64)
    x.hers(left=x.t > 2.6)


def for_a_day(x):
    """One finger. It is the bigger kind."""
    g.point(x, "pine", .1, far=(8, 9), y=-10)
    x.says("pine", "silver", (.4, 99))


def we_have(x):
    g.count_coins(x, "clest", .1)


def yeah(x):
    x.his(eyes=False, dip=x.t > .4)
    if .6 < x.t < 1.9:                       # he scratches his head
        g.wave(x, "pine", 3, -17, 1, 14)


def then_how(x):
    x.hers(lean=1 if x.t > .3 else 0, eyes=not during(x.t, (.9, 1.02)))
    x.says("clest", "?", (.9, 99))


def we_borrow(x):
    g.shrug(x, "pine", .2)
    if x.t > 1.3:
        x.his(eyes=True)


def from_who(x):
    x.hers(up=hop(x.t, .5, 4), lean=2 if x.t > .5 else 0)


def soft_heart(x):
    """Over there. He goes first."""
    heart, go = x.at("hopefully"), x.at("Come on")
    x.says("pine", "silver", (.1, heart))
    if x.t > go:
        x.s.marks["pine"], x.s.haste = 86, 30.
        x.hers(left=x.t < go+1.)
    if x.t > go+1.4:
        x.s.marks["clest"] = 86


# ---------------------------------------------------------------- at the counter
SHOP = {"trader": -36, "pine": 4, "clest": 29}
ON_TOP = -9                                  # y of what lies on the counter


def stall(x, coin=None):
    """The trader is behind it, whoever wants something in front. coin: x of the silver."""
    at = SHOP["trader"]
    x.s.behind += [("thing", at, -17, "awning"), ("thing", at-30, -4, "crate"), ("thing", at-30, -12, "bag")]
    x.put(("thing", at, -3, "counter"), ("thing", at-15, ON_TOP-1, "flask"), ("thing", at-10, ON_TOP-1, "flask"))
    x.pose("trader", dy=-5)                  # (on a box, or nobody would see a face)
    if coin is not None:
        x.put(("thing", coin, ON_TOP+1, "silver coin"))


def theirs(x, far, y):
    """The trader's hand, over the counter."""
    g.hand(x, "trader", far, y)


def welcome(x):
    stall(x)
    x.s.haste = 30.
    if x.t < .06:
        x.s.marks.update(pine=70, clest=95)
    if .2 < x.t < 1.6:
        g.wave(x, "trader", 10, -15, 2, 12)


def neither(x):
    stall(x)
    we, silver = x.at("We were"), x.at("a silver")
    x.his(eyes=x.t > we, dip=nods(x.t, we-.3))
    x.says("pine", "silver", (silver, 99))


def adventurers(x):
    """Up and down, over the counter."""
    stall(x)
    x.pose("trader", lean=2 if x.t > .5 else 0, dip=during(x.t, (.9, 1.5)))


def we_are(x):
    stall(x)
    x.his(eyes=x.t > .5, dip=nods(x.t, .2))


def the_arms(x):
    stall(x)
    arms, hunt = x.at("You've"), x.at("Hunt")
    x.pose("trader", eyes=not during(x.t, (.1, .5)), lean=2 if x.t > hunt else 0)
    if arms < x.t < hunt:
        g.point(x, "trader", arms, x.at("arms"), far=(9, 13), y=-11)


def constantly(x):
    """He doesn't even blush."""
    stall(x)
    x.his(eyes=False, lean=-1)
    g.shine(x, "pine")
    x.hers(eyes=not during(x.t, (1.2, 1.32), (1.5, 1.62)), lean=1 if x.t > 1. else 0)


def the_seeker(x):
    """Him. Me."""
    stall(x)
    me = x.at("I'm the")
    if x.t < me:
        g.point(x, "clest", .1, x.at("Keeper"))
    else:
        g.hand(x, "clest", 4 - during(x.t, (me+.1, me+.25)), -5)
        x.hers(eyes=x.t > me+.8)


def looks(x):
    """Her. Him. Her."""
    stall(x)
    pine = x.at("then")
    x.pose("trader", lean=2 if x.t < pine else 1, dx=1 if x.t < pine else 0, dip=during(x.t, (pine, pine+.3)))
    x.says("trader", "...", (pine+.8, 99))
    x.his(eyes=not during(x.t, (pine+.5, pine+.62)))


def huh(x):
    stall(x)
    x.pose("trader", lean=-1, dip=x.t > .5)


def about_silver(x):
    stall(x)
    about = x.at("About")
    x.his(eyes=x.t > about-.2)
    if x.t > about:
        g.wag(x, "pine", 11, -6, 1, 5)
    x.says("pine", "silver", (about, 99))


def strangers(x):
    stall(x)
    x.pose("trader", eyes=x.t > .6)
    g.wag(x, "trader", 11, -12, 2, 6, x.at("you know"))


def of_course(x):
    """The bow. It is a good one."""
    stall(x)
    down = x.at("We'd")
    bows = down < x.t < down+1.4
    x.his(eyes=x.t < down or x.t > down+1.6, dip=bows, lean=2 if bows else 0)


def tell_you_what(x):
    """A knock on the wood for every word that matters."""
    stall(x)
    bring, buy, anything = x.at("Bring"), x.at("I buy"), x.at("anything")
    if x.t < bring:
        theirs(x, 5, -9)                    # (thinking)
        x.pose("trader", eyes=x.t > .8)
    else:
        theirs(x, 13, -12 + 2*during(x.t, *((at, at+.14) for at in (bring, buy, anything))))


def and_the_silver(x):
    stall(x)
    x.his(lean=1, eyes=not during(x.t, (.8, .92)))
    x.says("pine", "silver", (x.at("silver"), 99))


SLID = -21                                   # where the silver comes to lie


def sure(x):
    """It comes across the counter. A finger stays on it for a moment."""
    now = .3
    k = ease(x.t, now, .5)
    at = SHOP["trader"] + 7 + (SLID - SHOP["trader"] - 7)*k
    stall(x, at)
    if x.t < x.at("regret")+.6:
        x.pose("trader", away=1)
        x.put(("hand", at, ON_TOP-1, None))
    x.pose("trader", lean=2 if x.t > x.at("Just") else 0)


def you_wont(x):
    stall(x, SLID)
    x.hers(eyes=not during(x.t, (.1, .3)), dip=nods(x.t, .4))


def her_thank_you(x):
    """A thumb over his shoulder."""
    stall(x, SLID)
    best = x.at("It's the")
    if .1 < x.t < best:
        g.hand(x, "pine", -9 - 2*during(x.t, (.3, .45)), -8)
    x.his(eyes=x.t < best)


def right_here(x):
    stall(x, SLID)
    here = x.at("I'm")
    x.hers(lean=2 if x.t > here else 0, up=hop(x.t, x.at("right"), 2))
    x.says("clest", "angry", (here, 99))


def pay_me_back(x):
    """His hand is quicker than the sentence."""
    took = .5
    stall(x, SLID if x.t < took else None)
    g.wag(x, "trader", 10, -13, 2, 6, x.at("back"))
    if x.t < took+.2:
        g.hand(x, "pine", 8 + 15*ease(x.t, .15, .3) - 12*ease(x.t, took, .2), -9)


def dont_owe(x):
    stall(x)
    owe = x.at("I don't")
    x.hers(dip=nods(x.t, .2), eyes=x.t < owe or x.t > owe+.7, lean=1 if x.t > owe+.7 else 0)
    x.pose("trader", dip=nods(x.t, owe+1.5))


# ---------------------------------------------------------------- in the Lotus
HEARTH = -40                                 # the flower that every Lotus has
HOME = {"pine": -14, "clest": 13}
DOWN = 0                                     # where their things are


def hut(x):
    """Hers are at the door: a Lotus is a home."""
    x.weapon = "Barehanded"
    x.s.behind.append(("thing", HEARTH, -6, "hearth"))
    x.s.behind.append(("light", HEARTH, -9, .8 + .08*math.sin(x.t*2)))
    x.s.behind.append(("thing", lambda at: max(DOWN, at["pine"]+9), -3, "bag"))     # (he drags it in)


def to_hearth(x, at=0, until=99, glow=.5):
    """Pine turns to the flower: it is the Lotus that eats, not him. It glows brighter."""
    if during(x.t, (at, until)):
        x.his(left=True)
        x.s.behind.append(("light", HEARTH, -9, glow*ease(x.t, at, .4)))


def sets_down(x):
    """He drags it all in. She has her head back, and looks once around."""
    hut(x)
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(pine=66, clest=88)
    look = x.at("sets down")
    x.hers(left=not during(x.t, (look, look+.8), (look+1.8, look+2.6)), lean=-1 if x.t > look else 0)


def what_now(x):
    hut(x)
    now = x.at("what now")
    x.hers(lean=1 if x.t > now else 0, eyes=not during(x.t, (.3, .42)))


def hand_me(x):
    hut(x)
    g.wag(x, "pine", 10, -6, 1, 5, x.at("gathered"))


def what_for(x):
    """She digs in the bag, and has the wood in her hand."""
    hut(x)
    if x.t < .5:
        g.hand(x, "clest", 11, -5 + (int(x.t*12) % 2))
        x.hers(dip=True)
    else:
        g.hold(x, "clest", "wood", 11, -8)


def got_wood(x, y=-7):
    hut(x)
    g.hold(x, "pine", "wood", 9, y)


def consume_it(x):
    """The wood is for the flower behind him."""
    took, lotus = .45, x.at("Lotus")+.35
    hut(x)
    if x.t < took:
        g.hold(x, "clest", "wood", 11 + 5*ease(x.t, 0, .4), -8)
    elif x.t < lotus:
        g.hold(x, "pine", "wood", 11 - 2*ease(x.t, took, .3), -7)
    else:
        g.hold(x, "pine", "wood", -9 - 2*ease(x.t, lotus, .3), -8)
    to_hearth(x, lotus)


def eat_wood(x):
    """She checks whether it is still wood."""
    got_wood(x)
    loud = x.at("WOOD")
    x.hers(lean=2, up=hop(x.t, loud, 4), eyes="tight" if during(x.t, (loud, loud+.5)) else True)


def not_eat(x):
    hut(x)
    x.his(eyes=False)
    x.put(("thing", x.front("pine", 6), -5, "wood"))
    g.wag(x, "pine", 10, -11, 2, 6, x.at("eat"))


def the_difference(x):
    got_wood(x)
    g.shrug(x, "clest", .2)
    if x.t > .9:
        x.hers(eyes=True, lean=1)


def new_things(x):
    """Lights come off the flower, only from being shown the wood."""
    grow, new = x.at("Materials"), x.at("Things it")
    if during(x.t, (grow, new)):
        hut(x)
        g.hold(x, "pine", "wood", -10, -9)
    else:
        got_wood(x)
    to_hearth(x, grow, new)
    if x.t > grow:
        x.put(*(("mote", HEARTH, -13, (x.t-grow, n)) for n in range(5)))
    x.his(eyes=not during(x.t, (.2, .9)))
    x.hers(lean=1 if x.t > grow else 0)


def pile_up(x):
    """It is a good plan. She likes it."""
    got_wood(x)
    pile = x.at("pile up")
    if x.t > pile:                           # this high
        g.hand(x, "clest", 9, -6 - 9*ease(x.t, pile, 1.))


def less_and_less(x):
    """This much, this much, this much."""
    hut(x)
    more, less, nothing = x.at("The more"), x.at("the less"), x.at("nothing")
    x.his(eyes=x.t < nothing)
    if x.t > more:
        steps = (x.t > less) + (x.t > x.at("Eventually"))
        g.hand(x, "pine", 10, (-14, -9, -4)[steps])
    if x.t < more:
        x.his(dip=nods(x.t, .2))


def different(x):
    """This, and this, and this."""
    hut(x)
    x.hers(up=hop(x.t, .1, 2), eyes=x.t > .5)
    so = x.at("So we")
    if x.t > so:
        g.hand(x, "clest", 8 + 2*min(2, int((x.t-so)/.45)), -8)


def learning(x):
    hut(x)
    x.his(eyes=x.t < x.at("Learning"), dip=nods(x.t, x.at("Learning")+.1))
    x.says("pine", "smile", (x.at("Learning"), 99))


def hit_you(x):
    """A fist. It stays where it is."""
    hut(x)
    hit = x.at("hit")
    x.hers(lean=2)
    if x.t > hit-.2:
        g.hand(x, "clest", 9 + (int(x.t*14) % 2 if x.t < hit+.8 else 0), -9)


def proud(x):
    hut(x)
    x.his(eyes=x.t < .6, dip=nods(x.t, x.at("though")))


def shut_up(x):
    hut(x)
    x.hers(left=x.t < .4, blush=x.t > .5, eyes=x.t < x.at("Shut"), dip=x.t > x.at("Shut"))


# ---------------------------------------------------------------- they grow
def there_we_go(x):
    """The last piece of wood flies into the flower, and it lights up."""
    hut(x)
    thrown, eaten, grew = .3, .75, x.at("It grew")
    if x.t < thrown:
        g.hold(x, "pine", "wood", -9, -8)
    elif x.t < eaten:
        k = (x.t-thrown)/(eaten-thrown)
        a = x.front("pine", -9)
        x.put(("thing", a + (HEARTH-a)*k, -11 - 14*math.sin(math.pi*k) - 2*k, "wood"))
        g.hand(x, "pine", -11, -10)
    else:
        x.s.behind.append(("light", HEARTH, -9, 1.2*ease(x.t, eaten, .2)*(1 - .5*ease(x.t, grew+.8, .8))))
        x.put(*(("mote", HEARTH, -13, (x.t-eaten, n)) for n in range(9)))
    x.his(left=x.t < grew+.9, dip=nods(x.t, grew+1.1))
    x.hers(lean=-1 if during(x.t, (eaten, eaten+.9)) else 0, eyes=not during(x.t, (eaten+.05, eaten+.25)))


def feel_stronger(x):
    hut(x)
    x.hers(lean=2 if x.t > .3 else 0)
    x.says("clest", "?", (x.at("stronger"), 99))


def come_here(x):
    hut(x)
    you, come = x.at("And so"), x.at("Come here")
    x.his(eyes=x.t > .7)
    if you < x.t < come:
        g.point(x, "pine", you, you+.2)
    elif x.t > come:
        g.wag(x, "pine", 10, -7, 2, 6, come+1.2)


NEAR = 10                                    # where she stands from here on


def nearer(x):
    hut(x)
    x.s.marks["clest"], x.s.haste = NEAR, 14.


def getting_something(x):
    nearer(x)
    x.hers(up=hop(x.t, x.at("something"), 3))
    x.says("clest", "!", (.05, .9))


def yes(x):
    nearer(x)
    x.his(dip=nods(x.t, .15), eyes=not during(x.t, (.15, .6)))


def feel_it(x):
    """It comes over her quietly."""
    nearer(x)
    feel, new, at_last = x.at("I can"), x.at("new"), x.at("Finally")
    x.hers(eyes=not during(x.t, (feel, new)), dip=during(x.t, (feel, new)), up=hop(x.t, at_last, 3))
    if x.t > feel:
        k = ease(x.t, feel, .6)*(1 - .6*ease(x.t, at_last+.8, .8))
        x.s.behind.append(("light", x.s.marks["clest"], -7, .75*k))
        x.put(*(("mote", x.s.marks["clest"], -5, (x.t-feel, n)) for n in range(9)))


def four_things(x):
    """One finger, and the next one doesn't get its turn."""
    nearer(x)
    one, two = x.at("Brutality"), x.at("Dexterity")
    g.hand(x, "pine", 9, -10 - 2*during(x.t, (one, one+.2), (two, two+.2)))
    x.hers(lean=1)


def brutality(x):
    nearer(x)
    x.hers(up=hop(x.t, .05, 3), lean=2)


def not_explained(x):
    nearer(x)
    g.wag(x, "pine", 9, -10, 1, 5, x.at("yet"))
    x.his(eyes=x.t > .6)
    x.hers(lean=2)


def that_one(x):
    """This one."""
    nearer(x)
    g.perform(x, "clest", "attack", .3)
    if x.t > 1.4:
        g.shine(x, "clest")


def of_course_you_do(x):
    nearer(x)
    x.his(eyes=False, dip=x.t > .6)


FOUR = "Brutality", "Dexterity", "Vitality", "Tenacity"


def the_four(x):
    nearer(x)
    for a in map(x.at, FOUR):
        if during(x.t, (a, a+.9)):
            g.point(x, "pine", a, a+.1, far=(7, 9), y=-9)
    x.hers(lean=1, eyes=not during(x.t, (2., 2.12), (5., 5.12)))


def which(x):
    nearer(x)
    pick = x.at("do I")
    x.hers(eyes=x.t < .3 or x.t > pick)
    if x.t < pick+.8:
        g.hand(x, "clest", 5, -5)
    x.says("clest", "?", (pick, 99))


def your_call(x):
    nearer(x)
    call = x.at("It's your")
    if x.t < call:
        g.shrug(x, "pine", .2)
    else:
        g.hand(x, "pine", 11, -5)


def mine(x):
    """A finger at herself."""
    nearer(x)
    g.hand(x, "clest", 4 - during(x.t, (.15, .3)), -5)
    x.hers(up=hop(x.t, .15, 2))


def choose_well(x):
    nearer(x)
    well = x.at("Choose")
    x.his(dip=nods(x.t, .15), eyes=x.t < well+.4)
    x.says("pine", "smile", (well+.4, 99))


# ---------------------------------------------------------------- her first skill
def is_that_it(x):
    nearer(x)
    x.hers(up=hop(x.t, .1, 2), lean=1 if x.t > x.at("Is") else 0)


def not_yet(x):
    nearer(x)
    grow, you = x.at("When the"), x.at("you get")
    to_hearth(x, grow, you)
    if x.t < grow:
        g.wag(x, "pine", 9, -10, 1, 5)
    elif x.t < you:
        g.point(x, "pine", grow, x.at("Lotus"), far=(-7, -10), jab=-2)
    elif x.t > you:
        g.point(x, "pine", you, x.at("new"))


def a_new_move(x):
    nearer(x)
    x.hers(up=hop(x.t, x.at("move"), 4), lean=2 if x.t > .3 else 0)
    x.says("clest", "!", (x.at("move"), 99))


def pick_one(x):
    nearer(x)
    pick = x.at("Pick")
    x.his(dip=nods(x.t, .15))
    if x.t > pick:
        g.point(x, "pine", pick, far=(8, 9), y=-10)


def just_one(x):
    """She checks the finger."""
    nearer(x)
    x.hers(lean=2, dip=x.t > .6)


def for_now(x):
    nearer(x)
    x.his(eyes=False, dip=nods(x.t, .3))
    x.says("pine", "smile", (.4, 99))


def got_it(x):
    """Out it comes, with everything she has."""
    nearer(x)
    g.perform(x, "clest", "combo", .35)
    x.s.behind.append(("light", x.s.marks["clest"], -7, .7*ease(x.t, 0, .3)*(1 - .5*ease(x.t, 2.4, .8))))
    x.put(*(("mote", x.s.marks["clest"], -5, (x.t, n)) for n in range(8)))
    x.his(lean=-1 if during(x.t, (.4, 1.8)) else 0)


def look_at_you(x):
    nearer(x)
    x.his(eyes=x.t < .7)
    x.says("pine", "smile", (.4, 99))


def a_real_one(x):
    """A small light in her hand."""
    nearer(x)
    x.hers(dip=True, eyes=not during(x.t, (1.6, 1.75)))
    g.hand(x, "clest", 8, -5)
    x.put(("light", x.front("clest", 8), -9, .35))


def you_do_now(x):
    nearer(x)
    x.his(dip=nods(x.t, .3))
    g.hand(x, "clest", 8, -5)
    x.put(("light", x.front("clest", 8), -9, .35))


def hehehe(x):
    nearer(x)
    x.hers(eyes=False, up=int(x.t < 1.4 and int(x.t*7) % 2), blush=True)


def what(x):
    nearer(x)
    x.his(lean=-2)
    x.says("pine", "?", (.1, 99))


def if_you_then_me(x):
    """The flower, over his shoulder. Me."""
    nearer(x)
    me = x.at("I get")
    if x.t < me:
        g.point(x, "clest", .1, x.at("Lotus"), y=-13)
        x.his(left=during(x.t, (x.at("Lotus")+.2, me)))
    else:
        g.hand(x, "clest", 4 - during(x.t, (me+.1, me+.25)), -5)
    x.hers(lean=1)


def the_idea(x):
    nearer(x)
    x.his(eyes=x.t > .7, dip=nods(x.t, .2))


def everything(x):
    nearer(x)
    loud = x.at("EVERYTHING")
    x.hers(lean=2, up=hop(x.t, loud, 5), eyes="tight" if during(x.t, (loud, loud+.7)) else True)
    if x.t > loud+.7:
        g.shine(x, "clest")
    x.his(lean=-1 if x.t > loud else 0)


def within_reason(x):
    nearer(x)
    g.wag(x, "pine", 9, -10, 1, 5, .9)
    x.his(eyes=x.t > .8)


def everything_pine(x):
    """A finger on his chest for every syllable."""
    nearer(x)
    loud = x.at("EVERYTHING")
    x.hers(lean=2)
    g.poke(x, "clest", loud, x.at("Pine")+.7, loud+.05, loud+.35, x.at("Pine"))


def wonderful(x):
    nearer(x)
    x.his(eyes=x.t < .4, dip=x.t > .5)


def hey(x):
    """To the window."""
    nearer(x)
    x.hers(left=x.t < .3)


def hm(x):
    nearer(x)
    x.hers(left=False)
    x.his(lean=1 if x.t > .2 else 0)


def thanks(x):
    """Very quietly. Nobody moves."""
    nearer(x)
    said = x.at("Thanks")
    x.hers(left=False, blush=x.t > said, eyes=x.t < said-.3 or x.t > said+1.1, dip=x.t > said-.3)


def a_thank_you(x):
    """He has waited for this since the stall."""
    nearer(x)
    x.hers(left=False, blush=True, dip=True)
    that = x.at("Was")
    x.his(lean=1 if x.t > that else 0, eyes=not during(x.t, (.2, .35)))
    x.says("pine", "!", (that, that+.9))


def not_weird(x):
    nearer(x)
    dont = x.at("Don't")
    x.hers(left=x.t > dont, blush=True, eyes=x.t > .5)
    if x.t > dont:
        g.wag(x, "clest", 9, -9, 2, 7, x.at("weird"))


def that_silver(x):
    nearer(x)
    now = x.at("Now")
    x.his(eyes=x.t > now, dip=nods(x.t, .2))
    x.says("pine", "silver", (x.at("silver"), 99))
    if x.t > x.at("owe")+.2:
        x.hers(eyes=False, dip=True)


# ---------------------------------------------------------------- all of them
ACTS = {
    "no money": Act((last_of_it, how_much, this_much, dots, still, busy, my_life, grateful, making_fun, a_little, stronger, better_weapon,
                     a_lotus, why_you, do_you_know, never_had, show_you), {
        0: ((None, .9, "home_munch1", .6), (None, 1.5, "home_clest_munch1", .5), (None, 2., "home_clest_munch2", .5)),
        2: tuple((None, .24+.14*n, "coin", .35) for n in range(5)),
        11: (("better", 0, "home_twinkle", .4),),
        13: (("YOU", 0, "home_poke", .4),)}, ("camp",)),
    "rent": Act((how_much_is_it, for_a_day, we_have, yeah, then_how, we_borrow, from_who, soft_heart), {
        2: tuple((None, .24+.14*n, "coin", .35) for n in range(5))}, ("city",)),
    "a loan": Act((welcome, neither, adventurers, we_are, the_arms, constantly, the_seeker, looks, huh, about_silver, strangers, of_course,
                   tell_you_what, and_the_silver, sure, you_wont, her_thank_you, right_here, pay_me_back, dont_owe), {
        4: (("arms", 0, "home_poke", .4),),
        6: (("Keeper", 0, "home_poke", .4),),
        12: tuple((word, 0, "home_pat2", .5) for word in ("Bring", "I buy", "anything")),
        14: ((None, .3, "coin", .5),),
        18: ((None, .5, "coin", .4),)}, ("city",), cast=SHOP),
    "consume": Act((sets_down, what_now, hand_me, what_for, consume_it, eat_wood, not_eat, the_difference, new_things, pile_up, less_and_less,
                    different, learning, hit_you, proud, shut_up), {
        0: ((None, 2.6, "home_land", .7),),
        3: ((None, .5, "home_pop", .4),),
        8: (("Materials", 0, "home_twinkle", .3),)}, ("hut",), since=BARE, cast=HOME),
    "grown": Act((there_we_go, feel_stronger, come_here, getting_something, yes, feel_it, four_things, brutality, not_explained, that_one,
                  of_course_you_do, the_four, which, your_call, mine, choose_well), {
        0: ((None, .3, "home_swish", .4), (None, .75, "home_twinkle", .5)),
        5: (("I can", 0, "home_twinkle", .4),),
        9: ((None, .5, "home_swish", .5),)}, ("hut",), since=BARE, cast=HOME),
    "a new move": Act((is_that_it, not_yet, a_new_move, pick_one, just_one, for_now), {}, ("hut",), since=BARE, cast=HOME),
    "thanks": Act((got_it, look_at_you, a_real_one, you_do_now, hehehe, what, if_you_then_me, the_idea, everything, within_reason,
                   everything_pine, wonderful, hey, hm, thanks, a_thank_you, not_weird, that_silver), {
        0: ((None, .1, "home_twinkle", .5), (None, .6, "home_swish", .5)),
        10: (("EVERYTHING", .05, "home_poke", .5), ("EVERYTHING", .35, "home_poke", .5), ("Pine", 0, "home_poke", .5))},
        ("hut",), since=BARE, cast=HOME),
}
