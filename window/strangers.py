"""The eighth quest as cutscenes: smoke over the trees, a robbed cart, and
somebody she didn't hear.

One function per line, as in opening.py. The words are in quests/story.py
(STRANGERS_0 to STRANGERS_4).
"""
from . import gestures as g
from .gestures import hop, nods
from .looming import BACK, back_there, torch
from .scenes import during, ease
from .stage import AWAY, Act

# ---------------------------------------------------------------- where they left Wren
SMOKE = 52


def edge(x, trees=False):
    """trees: she has her back to them. The torch they made her burns behind her either way."""
    back_there(x)
    x.s.behind.append(("smoke", SMOKE, -24, 0))
    x.turned("wren", trees)
    torch(x, "wren", -8, -8, ("torch lit", "torch lit 2")[int(x.t*8) % 2])
    x.put(("light", x.front("wren", -8), -16, .5))


def smoke(x):
    edge(x, x.t > .6)
    x.hers(eyes=not during(x.t, (1.5, 1.62)), lean=1 if x.t > 1. else 0)


def thats_fernhold(x):
    edge(x, True)
    x.pose("wren", lean=1, dip=nods(x.t, x.at("Fernhold")))
    x.his(eyes=not during(x.t, (.9, 1.02)))


def or_trouble(x):
    edge(x)
    x.hers(lean=2 if x.t > x.at("trouble") else 1)


def probably(x):
    edge(x, x.t < .4)
    x.pose("wren", eyes=x.t < x.at("Probably") or x.t > x.at("Probably")+.6)


def rubbing_off(x):
    edge(x)
    pine = x.at("Now")
    x.hers(lean=1 if x.t < pine else 0, up=hop(x.t, .05, 2))
    x.turned("clest", x.t > pine)


def good_influence(x):
    edge(x)
    x.turned("clest")
    x.his(eyes=x.t > .7, up=hop(x.t, .1, 2))
    x.says("pine", "smile", (.3, 99))


def never_came_back(x):
    never = x.at("Never")
    edge(x, x.t > never)
    x.pose("wren", lean=1 if x.t > never else 0, eyes=not during(x.t, (.8, .92)))


def our_trader(x):
    edge(x)
    x.hers(lean=2, up=hop(x.t, .05, 2))


def ask_hollis(x):
    edge(x)
    x.pose("wren", dip=nods(x.t, .1), lean=1 if x.t > x.at("Hollis") else 0)


def is_there_pay(x):
    """For once it isn't her who asks."""
    edge(x)
    x.his(lean=1)
    x.turned("clest", x.t > .6)


def always_pay(x):
    ask = x.at("If you")
    edge(x)
    x.pose("wren", eyes=not during(x.t, (ask-.2, ask+.3)), lean=1 if x.t > ask else 0)


def ill_ask(x):
    edge(x)
    x.his(up=hop(x.t, .1, 2), eyes=not during(x.t, (.6, .72)))


def can_be_nice(x):
    edge(x)
    x.turned("clest")
    x.hers(up=hop(x.t, .05, 3), lean=1)


def can_be_quiet(x):
    edge(x)
    x.turned("clest", x.t < x.at("That's")+.4)
    g.wag(x, "pine", 9, -10, 1, 5, x.at("That's"))
    x.says("clest", "angry", (x.at("quiet"), 99))


# ---------------------------------------------------------------- Fernhold
FIRE = 12
VILLAGE = {"pine": -34, "clest": -14, "hollis": 38}


def hearth(x, fire=FIRE):
    for spot in (fire-7, fire+7):
        x.s.behind.append(("thing", spot, -5, "boulder"))
    x.s.behind.append(("fire", fire, -4, None))


CLOSE = -3                                   # to the fire, as far as Clest is concerned


def warm(x, hands=True):
    """She is here for the fire."""
    hearth(x)
    x.s.marks["clest"] = CLOSE
    if hands:
        g.hand(x, "clest", 8, -7)


def arrive(x):
    hearth(x)
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-92)


def come_in(x):
    hearth(x)
    mind = x.at("Mind")
    x.pose("hollis", up=hop(x.t, .05, 3), lean=1 if x.t < mind else 0)
    if x.t < mind:
        g.wave(x, "hollis", 9, -9, 2, 9)


def without_a_word(x):
    x.s.haste = 9.
    warm(x, x.t > 1.4)
    x.his(eyes=not during(x.t, (1.6, 1.72)))


def wren_sent_us(x):
    warm(x)
    x.his(dip=nods(x.t, .1), lean=1 if x.t > x.at("about") else 0)


def smashed_open(x):
    warm(x)
    tipped, smashed = x.at("It tipped"), x.at("Smashed")
    x.pose("hollis", eyes=x.t > .8, lean=1 if x.t > tipped else 0, up=hop(x.t, smashed, 2))
    if x.t > smashed:
        g.hand(x, "hollis", 9, -8 + 3*during(x.t, (smashed, smashed+.2)))


def sprites(x):
    """The first word she says here."""
    warm(x)
    x.hers(lean=1)


def purses(x):
    warm(x)
    x.pose("hollis", eyes=not during(x.t, (.4, .52)), lean=1 if x.t > x.at("purses") else 0)


def people_then(x):
    warm(x, x.t < .6)
    x.his(lean=1)
    x.turned("clest", x.t > .6)


def still_out_there(x):
    out, paid = x.at("still"), x.at("I'll see")
    warm(x, False)
    x.turned("hollis", out < x.t < x.at("If you"))
    if out < x.t < x.at("If you"):
        g.hand(x, "hollis", -8 - 3*ease(x.t, out, .2), -9)
    x.pose("hollis", dip=nods(x.t, paid))
    x.hers(eyes=not during(x.t, (1.1, 1.22)), up=hop(x.t, x.at("paid"), 2))


def be_careful(x):
    warm(x, False)
    around = x.at("Whoever")
    x.pose("hollis", lean=2 if x.t > around else 1, eyes=not during(x.t, (around-.3, around-.1)))
    x.his(dip=nods(x.t, around-.2))


# ---------------------------------------------------------------- the cart
CART = 32
ROBBED = {"pine": -24, "clest": 0, "bandit": -AWAY}


def cart(x):
    x.s.behind += [("thing", CART, -12, "wagon"), ("thing", CART-17, -3, "crate"), ("thing", CART+20, -2, "wood")]


def split_open(x):
    cart(x)
    x.s.haste = 26.
    if x.t < .06:
        x.s.marks.update(clest=-68, pine=-92)


def took_their_time(x):
    cart(x)
    x.his(eyes=not during(x.t, (.6, .72)), lean=1)


def heavy_boots(x):
    """Down to have a look."""
    cart(x)
    x.hers(dip=x.t > .3, lean=2 if x.t > x.at("Heavy") else 1)


def how_fresh(x):
    cart(x)
    x.hers(dip=True, lean=1)
    x.his(lean=2)


def fresh_enough(x):
    """Up. That was something."""
    cart(x)
    x.hers(dip=x.t < x.at("that"), lean=1 if x.t < x.at("that") else 0)


def twig(x):
    snap = .3
    cart(x)
    x.turned("clest", x.t > snap)
    x.turned("pine", x.t > snap+.35)
    x.hers(up=hop(x.t, snap, 3))
    x.says("clest", "!", (snap, 99))


def kept_walking(x):
    cart(x)
    x.s.haste, x.s.marks["bandit"] = 60., -51
    x.turned("clest")
    x.turned("pine")
    x.pose("bandit", lean=1 if x.t > x.at("walking") else 0)
    x.his(lean=-1)
    g.take_out(x, "clest", .8, g.QUICK)


# ---------------------------------------------------------------- a satchel, and an arm
LEFT_THERE = 14                              # where the satchel is
AFTER = {"pine": -28, "clest": 0, "bandit": 26}


def after(x, satchel=True):
    cart(x)
    x.s.marks["bandit"] = AWAY+20
    if satchel:
        x.s.behind.append(("thing", LEFT_THERE, -3, "bag"))


def bolts(x):
    after(x, x.t > .5)
    x.s.haste = 75.
    if x.t < .4:
        x.s.marks["bandit"] = AFTER["bandit"]
        x.pose("bandit", up=hop(x.t, .1, 3))
        g.dizzy(x, "bandit")
    x.turned("bandit")
    g.put_away(x, "clest", 1.7)


def on_me(x):
    after(x)
    me = x.at("ME")
    x.turned("clest")
    x.hers(up=hop(x.t, me, 4), lean=2 if x.t > me else 0, eyes="tight" if during(x.t, (me, me+.5)) else True)


def wait_their_turn(x):
    after(x)
    x.turned("clest")
    g.shrug(x, "pine", .3)


def not_a_sound(x):
    """Him: she looks at where he went."""
    after(x)
    him = x.at("Him")
    x.turned("clest", x.t < him)
    x.hers(lean=1, eyes=not during(x.t, (him-.1, him+.1)))


def you_will(x):
    after(x)
    x.his(dip=nods(x.t, .3))


def i_will(x):
    after(x)
    x.turned("clest")
    x.hers(dip=nods(x.t, .3), eyes=not during(x.t, (.1, .3)))


REACH, NEAR = 7, -12                         # she at the satchel; he, for the arm


def let_me_see(x):
    pick, arm = x.at("Pick"), x.at("And let")
    up = pick+1.1
    after(x, x.t < up)
    x.s.haste = 22.
    x.his(dip=nods(x.t, .1))
    x.turned("clest", x.t < pick)
    if x.t > pick:
        x.s.marks["clest"] = REACH
        x.hers(dip=during(x.t, (up-.4, up+.1)))
    if x.t > up:
        satchel(x)
    if x.t > max(arm, up+.4):
        x.s.marks["pine"] = NEAR
        x.turned("clest")
        satchel(x, True)


def satchel(x, behind=False):
    """behind: she looks at Pine, and it is on her other side no longer."""
    x.s.props = [prop for prop in x.s.props if prop[0] not in ("thing", "hand")]
    g.hold(x, "clest", "bag", -7 if behind else 8, -4)


def close(x):
    after(x, False)
    x.s.haste = 22.
    x.s.marks.update(clest=REACH, pine=NEAR)
    x.turned("clest")


def its_fine(x):
    """It is behind her back now."""
    close(x)
    x.turned("clest", x.t < .5)
    satchel(x, x.t < .5)
    x.hers(blush=True, lean=-1, eyes=not during(x.t, (.5, .9)))


def when_i_look(x):
    close(x)
    look = x.at("when")
    satchel(x, True)
    g.hand(x, "pine", 7 + 3*ease(x.t, look, .3), -7)
    x.his(lean=1)
    x.hers(blush=True, eyes="tight" if during(x.t, (look+.3, look+.8)) else True, up=hop(x.t, look+.3, 1))


# ---------------------------------------------------------------- the hearth is theirs
PAID = {"pine": -36, "clest": -8, "hollis": 16}


def back_again(x):
    """Hollis is between them and the fire. What was in the satchel, and the money, are only told."""
    hearth(x, 42)


def takes_it(x):
    back_again(x)
    given = .7
    if x.t < given:
        g.hold(x, "clest", "bag", 9 + 3*ease(x.t, .2, .3), -6)
    else:
        g.hold(x, "hollis", "bag", 9, -6)
    x.pose("hollis", dip=nods(x.t, given+.4))


def his_ledgers(x):
    back_again(x)
    g.hold(x, "hollis", "bag", 9, -6)
    x.pose("hollis", up=hop(x.t, .05, 3), eyes=not during(x.t, (1.4, 1.52)))


PRESS = .5


def sixty_copper(x):
    """From hand to hand."""
    back_again(x)
    thanks = x.at("Thank")
    if x.t < thanks:
        g.hand(x, "hollis", 8 + 3*ease(x.t, PRESS-.3, .25), -7)
        g.hand(x, "clest", 10, -5)
    x.pose("hollis", dip=nods(x.t, thanks))


def sixty(x):
    back_again(x)
    x.hers(dip=nods(x.t, .1, .4))


def still_not_rich(x):
    back_again(x)
    x.his(lean=1, eyes=not during(x.t, (.3, .7)))


def didnt_say_it(x):
    back_again(x)
    x.turned("clest")
    x.hers(up=hop(x.t, .05, 2))


def about_to(x):
    back_again(x)
    x.turned("clest")
    x.hers(blush=x.t > .5, eyes=x.t < .5 or x.t > 1.)
    x.says("pine", "smile", (.3, 99))


def wont_be_the_last(x):
    back_again(x)
    more, one, two = x.at("We've"), x.at("deserters"), x.at("poachers")
    x.pose("hollis", lean=1 if x.t > more else 0, eyes=x.t > .6)
    if x.t > more:
        g.hand(x, "hollis", 9, -9 - 2*during(x.t, (one, one+.18), (two, two+.18)))
    x.his(eyes=not during(x.t, (1.9, 2.02)))


def hearths_yours(x):
    back_again(x)
    every = x.at("Every")
    x.pose("hollis", dip=nods(x.t, x.at("Rest")), eyes=not during(x.t, (every, every+.12)))
    if x.at("the hearth") < x.t < every:     # (over her shoulder)
        x.turned("hollis")
        g.hand(x, "hollis", -11, -8)


def free_fire(x):
    """He is on his way to it already."""
    back_again(x)
    x.s.haste, x.s.marks["pine"] = 20., -28
    x.his(up=hop(x.t, x.at("Finally"), 2))
    x.says("pine", "smile", (x.at("Finally"), 99))


def be_listening(x):
    back_again(x)
    x.s.marks["pine"] = -28
    away = x.at("And")+.3
    x.turned("clest", x.t > away)            # (past him, at the dark)
    x.hers(eyes=not during(x.t, (x.at("I'll"), x.at("I'll")+.9)))


def glad(x):
    back_again(x)
    x.s.marks["pine"] = -28
    x.turned("clest", x.t < 1.)
    x.his(eyes=not during(x.t, (.2, .7)), dip=nods(x.t, x.at("glad")))


# ---------------------------------------------------------------- all of them
ACTS = {
    "smoke": Act((smoke, thats_fernhold, or_trouble, probably, rubbing_off, good_influence, never_came_back, our_trader, ask_hollis, is_there_pay,
                  always_pay, ill_ask, can_be_nice, can_be_quiet), {}, ("meadow",), patch="trees", cast=BACK),
    "fernhold": Act((arrive, come_in, without_a_word, wren_sent_us, smashed_open, sprites, purses, people_then, still_out_there, be_careful), {
        4: (("Smashed", .05, "home_land", .5),)}, ("camp",), patch="village", cast=VILLAGE),
    "the cart": Act((split_open, took_their_time, heavy_boots, how_fresh, fresh_enough, twig, kept_walking), {
        5: ((None, .3, "home_pop", .8),)}, ("meadow",), patch="trees", cast=ROBBED),
    "first hit": Act((bolts, on_me, wait_their_turn, not_a_sound, you_will, i_will, let_me_see, its_fine, when_i_look), {
        0: ((None, .4, "home_swish", .5), (None, .5, "home_land", .7)),
        6: (("Pick", 1.1, "home_swish", .3),)}, ("meadow",), armed=(0,), patch="trees", cast=AFTER),
    "free fire": Act((takes_it, his_ledgers, sixty_copper, sixty, still_not_rich, didnt_say_it, about_to, wont_be_the_last, hearths_yours,
                      free_fire, be_listening, glad), {
        0: ((None, .7, "home_swish", .3),),
        2: tuple((None, PRESS + .14*n, "coin", .4) for n in range(3))}, ("camp",), patch="village", cast=PAID),
}
