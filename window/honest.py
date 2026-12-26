"""The fifth quest as cutscenes: a plan, the guild's board and its counter, a
Lotus that belongs to nobody, <Ward>, the Flower Overgrowth, and three silver.

One function per line, as in opening.py. The words are in quests/story.py
(HONEST_0 to HONEST_9).
"""
import math

from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .silver import BARE, HEARTH, HOME, NEAR, ON_TOP, nearer
from .stage import Act

GUILD = "guild receptionist"


def come_in(x, haste=30., **from_):
    """They walk in from there to where they stand."""
    x.s.haste = haste
    if x.t < .06:
        x.s.marks.update(from_)


# ---------------------------------------------------------------- a plan
def leaving_him(x):
    come_in(x, pine=-86, clest=-64)


def hey_pine(x):
    x.hers(lean=1 if x.t > x.at("Pine") else 0, eyes=not during(x.t, (.3, .42)))


def mm(x):
    x.his(up=hop(x.t, .1, 1), eyes=not during(x.t, (.5, .62)))


def pays_people(x):
    """Her. Him. That was the idea."""
    right, we = x.at("right?"), x.at("And we")
    x.hers(lean=2 if x.t > right else 1)
    if x.t < right:
        g.wag(x, "clest", 9, -9, 1, 6)
    elif x.t > we:
        g.point(x, "clest", we, we+.1)


def occasionally(x):
    """Every word takes a little off it."""
    good = x.at("On a")
    x.his(eyes=x.t > good, dip=nods(x.t, .1, x.at("Occasionally")))
    if x.t > good:
        g.wave(x, "pine", 10, -7, 2, 9)


def its_a_plan(x):
    x.hers(eyes=x.t < x.at("plan"), lean=-1, up=hop(x.t, x.at("plan"), 2))


def you_have(x):
    you = x.at("plan")
    x.his(lean=2, eyes=not during(x.t, (.3, .42), (.6, .72)))
    x.says("pine", "?", (you, 99))


def so_shocked(x):
    go = x.at("Come on")
    x.hers(lean=2 if x.t < go else 0, left=x.t < go+.5)
    if x.t < go:
        g.point(x, "clest", .1, x.at("shocked"))


def surprised(x):
    """He looks for the word. It is a kind one."""
    found = x.at("pleasantly")
    x.his(eyes=x.t < x.at("I'm..."), dip=nods(x.t, found))
    if x.t < x.at("I'm..."):
        g.wave(x, "pine", 9, -9, 2, 10)
    elif x.t > found:
        x.his(eyes=True)
        g.hand(x, "pine", 5, -6)


def thats_worse(x):
    """She goes to have a plan somewhere else. He has to hurry."""
    go = .9
    x.hers(left=x.t < go, eyes=not during(x.t, (.2, .6)))
    if x.t > go:
        x.s.haste, x.s.marks["clest"] = 34., 86
    if x.t > go+.8:
        x.s.marks["pine"] = 80


# ---------------------------------------------------------------- the board
BOARD = -44
READING = {"clest": -20, "pine": 10}         # she with her nose at it


def board(x, reads=True):
    x.s.behind.append(("thing", BOARD, -13, "board"))
    x.turned("clest", reads)


def on_it(x, y=-13, jab=0):
    """Her finger on the paper."""
    g.hand(x, "clest", -11 - jab, y)


def beeline(x):
    """She was here before he had the door shut."""
    board(x)
    come_in(x, 52., clest=66, pine=96)
    if x.t < 1.7:
        x.s.marks["pine"] = 46 if x.t > .06 else 96


def that_one(x):
    board(x)
    one, silver = x.at("that one"), x.at("Three")
    x.hers(up=hop(x.t, .05, 3), lean=2)
    if x.t > one:
        on_it(x, jab=2*during(x.t, (one, one+.15), (silver, silver+.15)))
    x.says("clest", "silver", (silver, 99))


def what_it_says(x):
    board(x)
    x.his(lean=1 if x.t > .4 else 0, eyes=not during(x.t, (.6, .72)))


def three_silver(x):
    board(x)
    on_it(x)
    x.hers(lean=2, dip=nods(x.t, .2))


def clest(x):
    """That is all he says."""
    board(x)
    x.his(lean=2, eyes=not during(x.t, (.4, 1.)))


def reads_it(x):
    """Line by line, with a finger."""
    board(x, x.t < x.at("Happy"))
    first, last = x.at("Overgrown"), x.at("Happy")
    x.hers(eyes=not during(x.t, (.1, first)), lean=1)
    if first < x.t < last:
        on_it(x, -17 + min(8, 2*int((x.t-first)/.5)))


def the_star(x):
    board(x, False)
    star = x.at("star")
    x.his(lean=1)
    if x.t > star-.15:
        g.point(x, "pine", star-.15, star, y=-12)
    x.hers(eyes=not during(x.t, (star+.4, star+.55)))


def saw_it(x):
    """Back to the part she likes."""
    look = x.at("I'm choosing")
    board(x, x.t > look)
    x.hers(eyes=x.t > look+.3 or x.t < .3, lean=1 if x.t > look else 0)
    x.says("clest", "silver", (x.at("three silver"), 99))


def strange_way(x):
    board(x)
    g.shrug(x, "pine", .4)
    if x.t > 1.2:
        x.his(eyes=True)


def careful(x):
    board(x, x.t < .5)
    hey, good = x.at("And hey"), x.at("We're")
    if hey < x.t < good:
        g.wag(x, "clest", 10, -7, 1, 5)
    x.hers(eyes=x.t < good, up=hop(x.t, good, 2), lean=-1 if x.t > good else 0)


def are_we(x):
    board(x, False)
    x.his(eyes=not during(x.t, (.7, .82)), lean=1)


def getting_there(x):
    board(x, False)
    x.hers(left=x.t > .3, blush=x.t > .6, dip=x.t > .6)


def take_it(x):
    """The sigh first."""
    board(x, False)
    take = x.at("We'll")
    x.his(eyes=x.t > take, dip=x.t < take or nods(x.t, take+.2))
    x.hers(up=hop(x.t, take+.3, 4), blush=False)


# ---------------------------------------------------------------- her counter
COUNTER = {GUILD: -36, "pine": 4, "clest": 29}
PAYING = {GUILD: -36, "clest": 4, "pine": 29}             # (it was Clest who carried it in)


def desk(x):
    at = -36
    x.put(("thing", at, -3, "counter"), ("thing", at-14, ON_TOP, "papers"), ("thing", at-6, ON_TOP, "bell"))
    x.pose(GUILD, dy=-5)


def careful_with_it(x):
    """She has seen people come back from that one."""
    desk(x)
    careful_, thorns, bleed = x.at("Careful"), x.at("Its thorns"), x.at("You'll")
    x.pose(GUILD, dip=nods(x.t, .2), lean=2 if x.t > bleed else 0, eyes=not during(x.t, (thorns-.3, thorns)))
    if careful_ < x.t < thorns:
        g.wag(x, GUILD, 11, -13, 2, 6)
    elif thorns < x.t < bleed:               # from here to there
        g.hand(x, GUILD, 8 + 7*ease(x.t, thorns, .8), -11)


def great(x):
    desk(x)
    x.hers(eyes=x.t < .5, dip=x.t > .5)


def due_a_spell(x):
    """It is the first time today that he looks pleased."""
    desk(x)
    due = x.at("I'm due")
    if x.t < due:
        g.hand(x, "pine", 4, -8)
        x.his(eyes=x.t > .7)
    else:
        g.hand(x, "pine", 9, -8)
        x.put(("light", x.front("pine", 9), -12, .35*ease(x.t, due, .3)))


def and_we(x):
    """One, two, and the third finger is about them."""
    desk(x)
    lotus, silver, we = x.at("That means"), x.at("And a"), x.at("and we")
    x.turned("pine")
    x.hers(lean=1, up=hop(x.t, .1, 2), eyes=not during(x.t, (we, we+.12)))
    if x.t > lotus:
        g.hand(x, "clest", 9, -9 - 2*during(x.t, *((at, at+.18) for at in (lotus, silver, we))))
    x.says("clest", "silver", (silver, 99))


def dont_have_any(x):
    desk(x)
    x.turned("pine")
    x.his(eyes=x.t > x.at("Yes")+.5, dip=nods(x.t, x.at("Yes")))


def money_for_money(x):
    desk(x)
    x.turned("pine")
    x.hers(eyes=not during(x.t, (.3, .8)), lean=1 if x.t > .8 else 0)
    if x.t > .8:                             # around it goes
        g.hand(x, "clest", 10 + 2*math.cos(x.t*5), -8 + 2*math.sin(x.t*5))


def welcome_to_it(x):
    desk(x)
    x.turned("pine")
    first, sort = x.at("Materials"), x.at("We'll")
    if x.t < first:
        g.shrug(x, "pine", .1)
    elif x.t < sort:
        g.hand(x, "pine", -9, -10)
    x.his(eyes=x.t > first)


def a_place(x):
    desk(x)
    x.turned("pine")
    say = x.at("You say")
    x.hers(lean=2 if x.t > say else 0, eyes=x.t > .5)
    if x.t > say:
        g.point(x, "clest", say, x.at("place"))


def eventually(x):
    desk(x)
    x.turned("pine")
    x.his(eyes=x.t < x.at("We'll"), dip=nods(x.t, .15))
    x.says("pine", "smile", (x.at("eventually"), 99))


# ---------------------------------------------------------------- is that
SEEN = {"pine": -30, "clest": -4}


def mid_step(x):
    come_in(x, pine=-96, clest=-70)
    if x.t > 2.:
        x.hers(lean=2, eyes=not during(x.t, (2.5, 3.1)))


def pine_pine(x):
    """The hand behind her looks for his sleeve."""
    that = x.at("Is that")
    x.hers(lean=2)
    if x.t < that:
        g.wave(x, "clest", -10, -7, 2, 14)
    else:
        g.point(x, "clest", that, that+.1)
    x.his(eyes=not during(x.t, (.4, .52)))


def oh(x):
    at = x.at("Oh")
    x.his(up=hop(x.t, at, 2), lean=1 if x.t > at else 0)
    x.says("pine", "?", (.05, at-.05))
    x.says("pine", "!", (at, at+1.))


def a_lotus(x):
    """In case he hasn't heard."""
    again = x.at("Lotus!") - .3
    x.hers(up=hop(x.t, .1, 2) + hop(x.t, again, 5), left=x.t > again-.2)
    if x.t > again:
        g.hand(x, "clest", 10, -10)
    x.his(lean=-1 if x.t > again else 0)


def calm_down(x):
    calm, dont = x.at("Calm"), x.at("We don't")
    x.his(dip=nods(x.t, .1))
    x.hers(left=True)
    if calm < x.t < dont:
        g.wag(x, "pine", 11, -7, 2, 6)
    elif x.t > dont:
        g.shrug(x, "pine", dont)


def find_out(x):
    go = x.at("Come on")
    x.hers(left=x.t < go, lean=1)
    if x.t > go:
        x.s.haste, x.s.marks["clest"] = 40., 86
    if x.t > go+.7:
        x.s.marks["pine"] = 80


# ---------------------------------------------------------------- anyone home
FRONT = {"pine": -28, "clest": -2}
GLOWS = (-52, -12), (-31, -30), (3, -36), (28, -22), (47, -33), (56, -9)      # what drifts over the water


def bloom(x):
    """They stand in shallow water, among small lotuses."""
    for n, (spot, high) in enumerate(GLOWS):
        way = x.now*.5 + n*2.1
        x.s.behind.append(("light", spot + 4*math.sin(way), high + 2*math.sin(way*1.7), .16 + .08*math.sin(way*2)))
    for who in ("pine", "clest"):
        x.put(("ring", lambda at, who=who: at[who], 0, x.now*.4))


def approach(x):
    bloom(x)
    come_in(x, 24., pine=-92, clest=-68)


def no_rent(x):
    bloom(x)
    ours = x.at("it's ours")
    x.hers(left=True, lean=1 if x.t > ours else 0, up=hop(x.t, ours, 2))
    x.says("clest", "silver", (x.at("No rent"), 99))


def inhabitants(x):
    bloom(x)
    x.hers(left=True, eyes=not during(x.t, (1.6, 1.72)))
    wild, or_ = x.at("Wild"), x.at("Or some")
    x.his(eyes=x.t > .5)
    if wild < x.t < or_:
        g.wag(x, "pine", 10, -10, 1, 5)
    elif x.t > or_:
        g.hand(x, "pine", 10, -6)


def behind_me(x):
    bloom(x)
    turn = x.at("behind")
    x.hers(left=x.t < turn, lean=2 if x.t > turn else 0)
    if x.t > turn:                           # the flat of a hand, for him
        g.hand(x, "clest", -10, -7)


def alright(x):
    bloom(x)
    x.his(dip=nods(x.t, .4), dx=-round(3*ease(x.t, .8, .4)))
    x.hers(lean=1)


def circles(x):
    """Nobody sees what she does there: the picture is dark, and when it is back they are inside."""
    x.s.dark = True
    (inside if x.t > 1. else bloom)(x)


def inside(x, way=-1):
    """The Lotus is theirs, and as at home she carries no weapon. way: to which side Clest does things."""
    x.s.set, x.sides["clest"] = "hut", way
    x.s.marks.update(HOME)
    x.hers(left=way < 0, armed=False, hold=None)
    x.s.behind += [("thing", HEARTH, -6, "hearth"), ("light", HEARTH, -9, .8 + .08*math.sin(x.now*2))]


def no_tracks(x):
    inside(x)
    ashes, weeks = x.at("No ashes"), x.at("Nobody")
    x.hers(left=True, dip=x.t < weeks, eyes=not during(x.t, (weeks, weeks+.15)))
    if x.t < weeks:
        g.point(x, "clest", .1, ashes, y=-4)


def lucky(x):
    inside(x)
    x.hers(left=True)
    x.his(eyes=not during(x.t, (.3, .42)), up=hop(x.t, x.at("lucky"), 1))
    x.says("pine", "smile", (x.at("lucky"), 99))


def for_once(x):
    inside(x)
    x.hers(left=True, eyes=x.t < x.at("I'm"), lean=-1 if x.t > x.at("I'm") else 0)


def a_barrier(x):
    """A wall in the air, with the flat of his hand."""
    inside(x)
    x.hers(left=True)
    ward, wall = x.at("We're making"), x.at("A barrier")
    x.his(dip=nods(x.t, .15))
    if ward < x.t < wall:
        g.wag(x, "pine", 9, -10, 1, 5)
    elif x.t > wall:
        g.hand(x, "pine", 11, -9 + round(5*math.sin((x.t-wall)*4)))


def what_to_hunt(x):
    inside(x)
    hunt = x.at("hunt")
    x.hers(left=True, up=hop(x.t, .1, 2), lean=2 if x.t > hunt else 0)
    if x.t > hunt-.2:                        # a fist
        g.hand(x, "clest", 9, -9)


def rock_sprites(x):
    inside(x)
    x.hers(left=True)
    x.his(eyes=not during(x.t, (.5, .62)))
    g.hand(x, "pine", 9, -4)                 # this big


def ill_lead(x):
    inside(x, 1)                             # (out there)
    lead = x.at("I'll")
    x.hers(left=True, eyes=x.t < lead or x.t > lead+.6)
    if x.t < lead:
        g.point(x, "clest", .2, x.at("way up"), y=-11)


def lead_on(x):
    """After you."""
    inside(x)
    x.his(eyes=x.t > .7, dip=during(x.t, (.2, .8)))
    if x.t < 1.2:
        g.hand(x, "pine", 9, -6)
    x.hers(left=x.t < .8)
    if x.t > .8:
        x.s.haste, x.s.marks["clest"] = 34., 92
    if x.t > 2.:
        x.s.marks["pine"] = 90


# ---------------------------------------------------------------- not a rock
def on_a_rock(x):
    x.s.behind.append(("thing", 11, -3, "boulder"))
    x.hers(stand=False, legs=True)


def thats_everything(x):
    on_a_rock(x)
    back = x.at("Back")
    x.s.behind.append(("thing", -22, -3, "bag"))
    x.his(dip=nods(x.t, .15), eyes=not during(x.t, (.7, .82)), left=x.t < .6)
    if x.t > back:
        g.point(x, "pine", back, x.at("Lotus"))


def isnt_a_rock(x):
    """She has been sitting on one."""
    up = x.at("I want")
    x.s.behind.append(("thing", -22, -3, "bag"))
    if x.t < up:
        on_a_rock(x)
        x.hers(eyes=x.t > .5, dip=x.t < .5)
    else:
        x.s.behind.append(("thing", 11, -3, "boulder"))
        rock = x.at("isn't")
        x.hers(up=hop(x.t, up, 3), left=x.t < rock, eyes=not during(x.t, (rock+.6, rock+1.)))
    x.his(lean=1 if x.t > up else 0)


# ---------------------------------------------------------------- <Ward>
def warded(x, k=1.):
    """Small lights all around her, that go round."""
    x.s.behind.append(("light", x.s.marks["clest"], -8, .3*k))
    for n in range(12):
        if (n + int(x.t*7)) % 3 and n < 12*k:
            way = n*math.pi/6 + x.t*.6
            x.put(("spark", x.s.marks["clest"] + 13*math.cos(way), -8 + 12*math.sin(way), None))


def finishes(x):
    """It takes both hands and all of his face."""
    nearer(x)
    done = 1.6
    if x.t < done:
        x.his(eyes=False, dip=True)
        g.hand(x, "pine", 9 + 2*math.cos(x.t*7), -8 + 2*math.sin(x.t*7))
        x.put(*(("mote", x.front("pine", 9), -8, (x.t, n)) for n in range(6)))
    else:
        g.action(x, "pine", "cast", done)
        x.hers(lean=-1 if x.t < done+1. else 0)


def there_ward(x):
    nearer(x)
    ward = x.at("<Ward>")
    warded(x, ease(x.t, ward, .5))
    x.his(dip=nods(x.t, .1))
    x.hers(eyes=not during(x.t, (ward, ward+.3)), up=hop(x.t, ward, 1))


def invincible(x):
    """She tries to see it from all sides."""
    nearer(x)
    warded(x)
    now = x.at("I'm")
    x.hers(left=not .3 < x.t < now, eyes=True, lean=2 if x.t > now else 0, up=hop(x.t, now, 3))


def no(x):
    nearer(x)
    warded(x)
    x.his(eyes=x.t < .1 or x.t > .8)


def hard_to_hurt(x):
    nearer(x)
    warded(x)
    x.hers(lean=1, eyes=not during(x.t, (.2, .32)))


def comfortable(x):
    nearer(x)
    warded(x)
    but = x.at("But")
    x.his(dip=nods(x.t, .1))
    if x.t > but:
        g.wag(x, "pine", 9, -10, 1, 6, x.at("comfortable")+.3)


def our_three_silver(x):
    nearer(x)
    go = x.at("Let's")
    warded(x, 1 - ease(x.t, .1, .5))
    x.hers(eyes=not during(x.t, (.1, .5)), left=x.t < go)
    x.says("clest", "silver", (x.at("three"), 99))
    if x.t > go+.6:
        x.s.haste, x.s.marks["clest"] = 32., 86
    if x.t > go+1.4:
        x.s.marks["pine"] = 80


# ---------------------------------------------------------------- the Overgrowth
HIDING = {"pine": -40, "clest": -14}


def looms(x):
    """It sways a little: it hasn't noticed them."""
    x.s.behind.append(("thing", 34, -14 - (math.sin(x.now*1.3) > .4), "flower boss"))


def enormous(x):
    looms(x)
    come_in(x, 26., pine=-98, clest=-74)
    if x.t > 2.:
        x.hers(lean=-1, up=hop(x.t, 2.05, 2))
        x.his(lean=-1)


def speechless(x):
    looms(x)
    x.hers(lean=-2, eyes=not during(x.t, (.6, .72), (.95, 1.07)))


def still_worth(x):
    looms(x)
    x.his(lean=1)
    x.says("pine", "silver", (x.at("three"), 99))


def ask_again(x):
    """Her eyes stay on it."""
    looms(x)
    ask = x.at("Ask")
    x.hers(lean=-1)
    if x.t > ask:                            # a finger for him: wait
        g.hand(x, "clest", -9, -11)


def not_noticed(x):
    looms(x)
    fight = x.at("We don't")
    x.his(lean=2, dip=True, eyes=not during(x.t, (fight, fight+.12)))
    if x.t > fight:
        g.wag(x, "pine", 10, -6, 1, 5)
    x.hers(left=x.t > fight)


def out_of_the_thorns(x):
    looms(x)
    and_, thorns = x.at("And Pine"), x.at("stay out")
    x.hers(left=x.t > and_, lean=2 if x.t > and_ else 0, dip=nods(x.t, .15))
    if x.t > and_:
        g.point(x, "clest", and_, thorns, x.at("thorns"))


def wasnt_planning(x):
    looms(x)
    x.hers(left=x.t < 1.4)
    x.his(eyes=x.t > .8, lean=-1, dx=-round(3*ease(x.t, .6, .4)))


# ---------------------------------------------------------------- high five
WON = {"pine": -15, "clest": 9}
HIGH = -17                                   # y of the two hands


def we_did_it(x):
    we = x.at("We did")
    x.hers(up=hop(x.t, .05, 5) + hop(x.t, we, 5), eyes="tight" if during(x.t, (we, we+.6)) else True)
    x.his(eyes=not during(x.t, (.1, .6)), lean=-1 if x.t < .8 else 0)


def we_actually_did(x):
    """All the air he had left. Then it gets to him."""
    did, actually = x.at("we did"), x.at("We actually")
    x.his(eyes=x.t > did, dip=x.t < did, up=hop(x.t, actually, 2))
    x.says("pine", "smile", (actually, 99))


def slaps_it(x):
    looks, slap = x.at("Pine looks"), max(x.at("then smiles")+.6, 2.6)
    x.hers(lean=1)
    x.his(lean=1 if x.t > looks else 0, eyes=not during(x.t, (looks+.3, looks+.42), (looks+.7, looks+.82)))
    if .15 < x.t < slap+.9:
        g.hand(x, "clest", 9 + 2*during(x.t, (slap-.08, slap+.2)), HIGH)
    if slap-.3 < x.t < slap+.7:
        g.hand(x, "pine", 5 + 7*ease(x.t, slap-.25, .25) - 2*ease(x.t, slap+.2, .3), HIGH)
    if 0 < x.t-slap < .3:
        x.put(*(("spark", -2 + i, HIGH + j, None) for i, j in ((-4, -3), (4, -3), (0, -6), (-5, 1), (5, 1))))
    if x.t > slap:
        x.hers(eyes=x.t > slap+.5)
        x.says("pine", "smile", (slap+.8, 99))


def yeah(x):
    x.hers(up=hop(x.t, .05, 5), eyes="tight" if x.t < .6 else True)
    g.hand(x, "clest", 8, -14 - 3*during(x.t, (.05, .4)))


def stay_here(x):
    vine = x.at("I'll get")
    if x.t < vine:
        g.wag(x, "pine", 10, -7, 2, 5)
    else:
        g.point(x, "pine", vine, x.at("Vine"), y=-11)
    x.hers(eyes=not during(x.t, (.8, .92)))


def nice_work(x):
    """This goes to the grass."""
    nice = x.at("Nice")
    x.hers(left=x.t < nice, blush=x.t > nice+.4, dip=x.t > nice)
    x.his(eyes=not during(x.t, (nice+.7, nice+.82)))


def a_compliment(x):
    was = x.at("Was")
    x.hers(left=False, blush=True)
    x.his(lean=2 if x.t > was else 0, eyes=not during(x.t, (.2, .35)))
    x.says("pine", "!", (was, was+1.))


def an_assessment(x):
    x.hers(left=x.t > .3, eyes=x.t > 1.3, blush=True, lean=-1)
    x.his(eyes=not during(x.t, (.9, 1.3)))
    x.says("pine", "smile", (1.3, 99))


def the_vine(x):
    """He steps around the thorns, one by one."""
    there = 2.
    x.s.haste = 24.
    x.s.marks["pine"] = 28
    x.hers(left=x.t < .9)
    if there < x.t < there+.7:
        x.his(dip=True, lean=2)
        g.hand(x, "pine", 10, -4)
    elif x.t > there+.7:
        g.hold(x, "pine", "ley vine", 10, -8 - 3*ease(x.t, there+.7, .25))


# ---------------------------------------------------------------- three silver
LIES = -21                                   # where things are put on the counter
COINS = -25, -20, -15


def youre_back(x):
    desk(x)
    come_in(x, clest=70, pine=95)
    did = x.at("Did you")
    if .2 < x.t < did:
        g.wave(x, GUILD, 10, -15, 2, 12)
    x.pose(GUILD, up=hop(x.t, .1, 2), lean=2 if x.t > did else 0)


def three_coins(x):
    """The vine goes one way, and three coins come the other."""
    desk(x)
    drop, look = .4, x.at("The receptionist")
    pays = max(x.at("three silver"), look+1.)
    takes = max(x.at("Clest takes"), pays+1.)
    if x.t < drop:
        g.hold(x, "clest", "ley vine", 9 + 9*ease(x.t, .1, .3), -11)
    elif x.t < pays:
        x.put(("thing", LIES, ON_TOP, "ley vine"))
        if x.t > look:
            x.pose(GUILD, lean=2, dip=True)
            g.hand(x, GUILD, 9 + round(2*math.sin(x.t*5)), -11)
    elif x.t < takes:
        there = [spot for n, spot in enumerate(COINS) if x.t > pays+.22*n]
        x.put(*(("thing", spot, ON_TOP+1, "silver coin") for spot in there))
        g.hand(x, GUILD, there[-1]+36, -11)
        x.hers(lean=2)
    else:
        silver_in_hand(x)
        x.hers(eyes=not during(x.t, (takes+.6, takes+.72)))


def silver_in_hand(x, far=9, y=-8):
    g.hand(x, "clest", far, y)
    x.put(*(("thing", x.front("clest", far) + i, y-j, "silver coin") for i, j in ((-2, 2), (2, 2), (0, 4))))


def look_at_it(x):
    desk(x)
    pine = x.at("Pine")
    x.turned("clest", x.t > pine)
    silver_in_hand(x, -10 if x.t > pine else 9, -8 - 2*(x.t > x.at("Look")))
    x.hers(up=hop(x.t, x.at("Look"), 2))


def im_looking(x):
    desk(x)
    x.turned("clest")
    silver_in_hand(x, -10, -10)
    x.his(lean=2 if x.t > .3 else 0, eyes=not during(x.t, (.8, .92)))


def were_rich(x):
    desk(x)
    x.turned("clest")
    silver_in_hand(x, -9, -14)
    x.hers(up=hop(x.t, .1, 5), eyes="tight" if x.t < .7 else True)
    x.pose(GUILD, eyes=not during(x.t, (.4, 1.2)))


def relatively(x):
    desk(x)
    x.turned("clest")
    silver_in_hand(x, -9, -8)
    x.his(eyes=x.t < .3 or x.t > 1.2)
    g.wave(x, "pine", 9, -7, 2, 8)


def buying_bread(x):
    desk(x)
    now, all_ = x.at("Right now"), x.at("All of it")
    x.turned("clest")
    silver_in_hand(x, -9, -8)
    x.hers(lean=2 if x.t > now else 0, up=hop(x.t, all_, 4))


def some_of_it(x):
    desk(x)
    x.turned("clest")
    silver_in_hand(x, -9, -8)
    g.wag(x, "pine", 9, -10, 1, 5, .9)
    x.his(eyes=x.t > .7)


def most_of_it(x):
    """She is off before anybody can count again."""
    desk(x)
    x.turned("clest")
    most = x.at("Most")
    x.hers(eyes=x.t > most, dip=nods(x.t, most))
    if x.t < most+.8:
        silver_in_hand(x, -9, -8)
    else:
        x.s.haste, x.s.marks["clest"] = 40., 88
    x.his(dip=during(x.t, (most+1.2, most+1.8)), eyes=x.t < most+1.2)
    if x.t > most+.8:
        x.pose(GUILD, eyes=not during(x.t, (most+1., most+1.8)))


# ---------------------------------------------------------------- all of them
ACTS = {
    "a plan": Act((leaving_him, hey_pine, mm, pays_people, occasionally, its_a_plan, you_have, so_shocked, surprised, thats_worse), {}, ("city",)),
    "the board": Act((beeline, that_one, what_it_says, three_silver, clest, reads_it, the_star, saw_it, strange_way, careful, are_we,
                      getting_there, take_it), {
        1: (("that one", 0, "home_poke", .5),),
        5: tuple(("Overgrown", .5*n, "home_pat2", .3) for n in range(4))}, ("guild",), cast=READING),
    "due a spell": Act((careful_with_it, great, due_a_spell, and_we, dont_have_any, money_for_money, welcome_to_it, a_place, eventually), {
        2: (("I'm due", 0, "home_twinkle", .4),)}, ("guild",), cast=COUNTER),
    "is that": Act((mid_step, pine_pine, oh, a_lotus, calm_down, find_out), {}, ("rocks",), cast=SEEN),
    "anyone home": Act((approach, no_rent, inhabitants, behind_me, alright, circles, no_tracks, lucky, for_once, a_barrier, what_to_hunt,
                        rock_sprites, ill_lead, lead_on), {
        0: ((None, .3, "home_plip", .4), (None, 1.2, "home_plip", .3))}, ("lotuses", "hut"), cast=FRONT),
    "not a rock": Act((thats_everything, isnt_a_rock), {}, ("meadow",), patch="dirt"),
    "ward": Act((finishes, there_ward, invincible, no, hard_to_hurt, comfortable, our_three_silver), {
        0: ((None, 1.7, "home_twinkle", .5),)}, ("hut",), since=BARE, cast={**HOME, "clest": NEAR}),
    "a second": Act((enormous, speechless, still_worth, ask_again, not_noticed, out_of_the_thorns, wasnt_planning), {}, ("overgrowth",), cast=HIDING),
    "high five": Act((we_did_it, we_actually_did, slaps_it, yeah, stay_here, nice_work, a_compliment, an_assessment, the_vine), {
        2: ((None, lambda play: max(play.when("then smiles")+.6, 2.6), "home_pat1", 1.),),
        8: ((None, 2.7, "home_swish", .5),)}, ("withered",), cast=WON),
    "all the bread": Act((youre_back, three_coins, look_at_it, im_looking, were_rich, relatively, buying_bread, some_of_it, most_of_it), {
        1: ((None, .4, "home_land", .7), *((None, lambda play, n=n: max(play.when("three silver"), play.when("The receptionist")+1.) + .22*n, "coin", .5)
                                             for n in range(3)))}, ("guild",), cast=PAYING),
}
