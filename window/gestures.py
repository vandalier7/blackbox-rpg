"""The gestures of the cutscenes, one shared set for everybody in them.

Each is a function gesture(x, who, ...): x is the stage.Line that is being
said, who is "clest", "pine", "kroy" or anybody else in the act's cast. They
work from either side: `far` is counted from whoever does it to where they
look, y from the ground, times are seconds into the line (x.at("word")).
A line calls as many as it likes, and may change a pose after it.

`python -m window.gestures` prints what there is. To add one: write it here
under @gesture(kind, about). No arms, ever: a hand floats, and is gone from
their picture (away=1).
"""
import math

from . import attacks, figures, moves
from .scenes import during, ease, fly
from .stage import weapon

GESTURES = {}                                # name -> (function, kind, about)
NOSE = 6                                     # how far before the middle of somebody a point stops
SPLINTERS = (0, -3), (-1, 3), (2, -4)        # sparks where a point stops


def gesture(kind, about):
    def keep(f):
        GESTURES[f.__name__] = f, kind, about
        return f
    return keep


# ---------------------------------------------------------------- numbers for a pose
def nods(t, *starts):
    """For dip."""
    return any(a < t < a+.18 for a in starts)


def hop(t, start, high=3, long=.28):
    """For up."""
    return round(high*math.sin(math.pi*(t-start)/long)) if start < t < start+long else 0


# ---------------------------------------------------------------- the whole body
@gesture("body", "Shoulders go up and down, eyes shut. What can one do.")
def shrug(x, who, *ats, long=.25):
    x.pose(who, eyes=False, up=int(during(x.t, *((at, at+long) for at in ats))))


@gesture("body", "Loud: eyes squeezed shut, leaning in, a hop at each of `hops` (when, how high).")
def shout(x, who, until, *hops):
    x.pose(who, lean=2, up=sum(hop(x.t, *each) for each in hops))
    if x.t < until:
        x.pose(who, eyes="tight")


@gesture("body", "A cough at each of `ats`, eyes watering.")
def cough(x, who, *ats):
    for at in ats:
        if at < x.t < at+.3:
            x.pose(who, eyes="tight", dip=True, mouth=True, dx=x.way(who), up=1 if x.t < at+.1 else 0)
        elif at <= x.t < at+.5:
            x.pose(who, eyes="tight")


@gesture("body", "Devastated: a shadow where the eyes were, the head down, from the second `at`.")
def devastated(x, who, at=0.):
    if x.t >= at:
        x.pose(who, eyes="gone", dip=True, up=0)


@gesture("body", "Once around for the audience.")
def twirl(x, who, at):
    x.pose(who, thin=2 if during(x.t, (at, at+.25)) else 4)
    x.turned(who, during(x.t, (at+.12, at+.6)))


@gesture("body", "Little lights around somebody very pleased with themselves. spots: how far behind them, y.")
def shine(x, who, spots=((-10, -15), (9, -19), (11, -7))):
    x.put(*(("spark", x.front(who, -i), j, None) for n, (i, j) in enumerate(spots) if int(x.t*4+n) % 3 == 0))


@gesture("body", "Stars around the head.")
def dizzy(x, who):
    x.put(("dizzy", x.s.marks[who], -17, x.t))


@gesture("body", "Walks in from the edge to where they stand. from_: where they start; haste: how fast.")
def walk_in(x, who, from_=62, haste=40.):
    x.s.haste = haste
    if x.t < .06:
        x.s.marks[who] = math.copysign(from_, x.s.marks[who])


@gesture("body", "Walks off, behind themselves, from the second `at`.")
def walk_off(x, who, at=0., haste=26.):
    if x.t > at:
        x.s.marks[who], x.s.haste = -80*x.way(who), haste


@gesture("body", "One of the poses in figures.py, for Kroy, Pine and Mia, or how they stand while they rest (None).")
def pose_as(x, who, shape):
    x.pose(who, shape=shape or figures.RESTS.get(who))


@gesture("body", "Kroy, Pine or Mia do one of figures.ACTIONS from the second `at`. whose: if it isn't their own.")
def action(x, who, name, at, whose=None):
    steps = figures.ACTIONS[whose or who][name]
    if at <= x.t < at + sum(step.long for step in steps):
        x.pose(who, act=(steps, x.t-at), shape=steps[0].pose)


# ---------------------------------------------------------------- a hand
@gesture("hand", "A hand floats there. Most of the others are made of this.")
def hand(x, who, far, y):
    x.pose(who, away=1, armed=False)
    x.put(("hand", x.front(who, far), y, None))


@gesture("hand", "Waves it side to side: smoke out of the face, somebody away, sweat off a forehead.")
def wave(x, who, far, y, wide=3, fast=16):
    hand(x, who, far + round(wide*math.sin(x.t*fast)), y)


@gesture("hand", "A finger wags up and down, or an empty hand begs, until the second `until`.")
def wag(x, who, far, y, high=2, fast=8, until=99):
    hand(x, who, far, y - high*(int(x.t*fast) % 2 and x.t < until))


@gesture("hand", "Points at whoever is there: from far[0] out to far[1], with a jab at each of `jabs`.")
def point(x, who, at, *jabs, far=(7, 10), y=-8, jab=2, quick=.15):
    k = ease(x.t, at, quick)
    hand(x, who, far[0] + (far[1]-far[0])*k + jab*during(x.t, *((when, when+quick) for when in jabs)), y)


@gesture("hand", "Pokes whoever stands in front from `at` on, at each of `ats`, until the second `until`.")
def poke(x, who, at, until, *ats, y=-5):
    reach = ease(x.t, at, .2) - ease(x.t, until, .3)
    if reach > .05:
        tap = during(x.t, *((when, when+.14) for when in ats))
        x.put(("hand", x.front(who, 8 + 6*reach + 2*tap), y, None))
        x.pose(who, away=1)
        if tap:
            way = x.way(who)
            x.put(*(("spark", x.front(who, 20) - way*i, y-3+j, None) for i, j in ((0, 0), (3, -2), (-2, -3))))
            x.pose(x.other(who), dx=way)


@gesture("hand", "Two fingers to the forehead. At your command.")
def salute(x, who, at=.1, until=1.7):
    k = ease(x.t, at, .15) - ease(x.t, until, .3)
    x.pose(who, away=int(k > .1))
    if k > .1:
        x.put(("hand", x.front(who, 6), -4 - 7*k, None))


@gesture("hand", "Presses down on something during each of `spans`.")
def press(x, who, far, y, *spans, deep=2):
    hand(x, who, far, y + deep*during(x.t, *spans))


@gesture("hand", "Shows with a hand how fast something ran, again and again.")
def scurry(x, who, at, until):
    k = ease(x.t, .1, .25)*(1 - ease(x.t, until, .2))
    run = (x.t*1.9) % 1 if x.t > at else 0
    if k > .1:
        way = x.way(who)
        x.put(("hand", x.front(who, 9 + 6*k - 13*run), -9 - 3*abs(math.sin(run*9)), None))
        if run > .2:
            x.put(("whoosh", x.front(who, 17 - 13*run), -7, way))


# ---------------------------------------------------------------- a hand with something in it
@gesture("things", "Holds a thing (stage.THINGS) up in a hand.")
def hold(x, who, name, far, y):
    x.pose(who, away=1, armed=False)
    x.put(("thing", x.front(who, far), y-3, name), ("hand", x.front(who, far), y, None))


@gesture("things", "Counts coins into a palm, one every .14 seconds from `at` on.")
def count_coins(x, who, at, much=5, far=11):
    x.pose(who, away=1)
    spot = x.front(who, far)
    x.put(("hand", spot, -3, None),
          *(("coin", spot-2 + n % 2, -7 - 2*n - round(6*(1 - ease(x.t, at+.14*n, .14))), None) for n in range(much) if x.t > at+.14*n))


@gesture("things", "Throws things on the ground, one after the other. spots: x of where they land.")
def throw(x, who, name, at, spots):
    for n, spot in enumerate(spots):
        start = at + .16*n
        if x.t > start:
            x.put(("thing", *fly(x.t, start, .4, (x.front(who, 3), -9), (spot, -1), 8), name))
    if during(x.t, (at, at+.7)):
        hand(x, who, 6, -10)


@gesture("things", "Picks them up again, one, two, three, with quick fingers.")
def gather(x, who, name, at, spots, every=.22):
    home = x.front(who, 4)
    for n, spot in enumerate(spots):
        k = ease(x.t, at+every*n, .25)
        if k <= 0:
            x.put(("thing", spot, -1, name))
        elif k < 1:
            x.put(("thing", spot + (home-spot)*k, -1 - 9*math.sin(math.pi*k), name))
    if x.t < at + every*(len(spots)+1) + .02:
        wave(x, who, 8, -6, 3, 13)


@gesture("things", "Takes a bite, first shy, then not: whole from `at`, bitten from `bite`, then chewing.")
def eat(x, who, whole, bitten, at, bite, shy=99):
    if at <= x.t < bite:
        hold(x, who, whole, 7 - (round(1.2*math.sin(x.t*20)) if x.t > shy else 0), -7)
    elif bite <= x.t < bite+1.6:
        hold(x, who, bitten, 8, -5)
    x.pose(who, mouth=during(x.t, (bite-.25, bite)) or bite+.3 < x.t < bite+2 and x.t % .5 < .22)


# ---------------------------------------------------------------- the flower in their Lotus
# It is a thing on the stage ("hearth"); these find it wherever it stands.
SHUT, OPEN = 1.7, 2.7                        # swallows(): seconds until it has it, and until it opens again


def flower(x, change=None):
    """(x, y) of the bloom, or None. change: the drawing it has from now on."""
    for props in (x.s.behind, x.s.props):
        for n, (kind, a, b, more) in enumerate(props):
            if kind == "thing" and str(more).startswith("hearth"):
                if change:
                    props[n] = kind, a, b - 2*(change == "hearth seed") + 2*(more == "hearth seed"), change
                return a, b
    return None


@gesture("bloom", "The bloom wakes up: it trembles, and light comes out of it. k 0..1: how much.")
def wakes(x, k=1.):
    spot = flower(x)
    if spot and k > 0:
        x.s.behind.append(("light", spot[0] + (int(x.t*14) % 2 if k > .5 else 0), spot[1]-3, .9*k))
        x.s.behind += [("mote", spot[0], spot[1]-4, (x.t, n)) for n in range(round(6*k))]


@gesture("bloom", "The bloom calls a thing to it, from whoever has it, and swallows it. From the second `at`; roots: it is planted there.")
def swallows(x, who, name, at=0., roots=True):
    spot, t = flower(x), x.t-at
    if not spot or t < 0:
        return
    if t < SHUT:
        wakes(x, min(1, .4 + t))
        start = x.front(who, 4), -6
        over = start[0], -21
        if t < .9:                           # out of the pocket, and up. It shivers there
            k = ease(t, .1, .5)
            x.put(("thing", start[0] + (int(t*16) % 2 if t > .5 else 0), start[1] + (over[1]-start[1])*k, name))
        else:
            k = ease(t, .9, SHUT-.9)
            x.put(("thing", *fly(k, 0, 1, over, (spot[0], spot[1]-6), 7), name))
        if int(t*10) % 3 == 0:
            x.put(("spark", x.s.props[-1][1] - 3, x.s.props[-1][2] + 2, None))
    elif t < OPEN:
        flower(x, "hearth shut")
        x.s.behind.append(("light", spot[0], spot[1]-3, .5 + .3*math.sin(t*12)))
    else:
        if roots:
            flower(x, "hearth seed")
        x.s.behind += [("mote", spot[0], spot[1]-4, (t-OPEN, n)) for n in range(6)]*(t < OPEN+2.5)


# ---------------------------------------------------------------- weapons
# What Clest does with hers comes from moves.py: a drawing and a motion for each
# class. If she still carries it, she draws it first, by herself, and everything
# after that waits. She turns away from the others for it: these are big.
QUICK = .9                                   # seconds, for when something happens right after


def act_out(x, who, made, t):
    act = moves.perform(x.weapon, made, t, (120, 9))
    if act:
        x.pose(who, act=act, left=x.way(who) > 0, dx=0)
    x.put(*(("slash", x.front(who, -10), -7, (0, t-cut, n)) for n, cut in enumerate(moves.swings(made)) if 0 < t-cut < .15))


@gesture("weapon", "Clest draws her weapon at the second `at`, unless she has it out. most: seconds it may take. Returns when she is ready.")
def take_out(x, who, at, most=99.):
    made = None if x.out or who != "clest" else moves.quick(x.weapon, "draw", most)
    if not made:
        return at
    over = at + attacks.length(made)
    if x.t >= over:
        x.ready()
    act_out(x, who, made, x.t-at)
    return over


@gesture("weapon", "Clest puts it away at the second `at`, and has both hands free again.")
def put_away(x, who, at=.1, most=.7):
    made = moves.quick(x.weapon, "stow", most) if x.out and who == "clest" else None
    if made and x.t >= at:
        if x.t >= at + attacks.length(made):
            x.ready(False)
        act_out(x, who, made, x.t-at)


@gesture("weapon", "Holds a weapon upright, to give it away or to have one. what: which one, else Clest's.")
def present(x, who, far, y, what=None):
    x.pose(who, away=1, armed=False)
    x.put(("weapon", x.front(who, far), y, (what or x.weapon, "up")), ("hand", x.front(who, far), y, None))


@gesture("weapon", "Clest holds hers in one of the ways of moves.HOLDS, and can talk meanwhile. args: what that one takes.")
def wield(x, who, how, *args):
    x.pose(who, hold=moves.hold(x.weapon, how, *args))


@gesture("weapon", "Clest does one of moves.MOVES from the second `at`, away from the others. held: how long its main pose stays.")
def perform(x, who, name, at, held=None, speed=1.):
    made = moves.move(x.weapon, name, held, speed)
    if made:
        act_out(x, who, made, x.t - take_out(x, who, at))


@gesture("weapon", "Cuts the air behind themselves at each of `cuts`. (Turn them first.)")
def practice(x, who, *cuts):
    way = x.way(who)
    ready = take_out(x, who, cuts[0], QUICK)
    cuts = [cut + ready-cuts[0] for cut in cuts]
    if who == "clest" and attacks.of(x.weapon):              # her own attack
        cutting, hits = attacks.swings(x.weapon, cuts[0], len(cuts), cuts[1]-cuts[0] if len(cuts) > 1 else 0)
        act = attacks.swinging(x.weapon, x.t, cutting, (120, 9))
        if act:
            x.pose(who, act=act, left=way > 0, dx=0)
        x.put(*(("slash", x.front(who, -10), -7, (0, x.t-hit, n)) for n, hit in enumerate(hits) if hit < x.t < hit+.25))
        return
    for n, cut in enumerate(cuts):
        if cut < x.t < cut+.3:
            x.pose(who, dx=-2*way, lean=2)
            x.put(("slash", x.front(who, -10), -7, (-way, x.t-cut, n)))


@gesture("weapon", "The point of it at somebody's nose. k: how far it is out; low 0..1: pushed aside.")
def blade(x, who, k=1., low=0., what=None, whom=None):
    whom, way = whom or x.other(who), x.way(who)
    if who == "clest" and what in (None, x.weapon):          # hers, at arm's length: she stands as far off as it is long
        far, room = moves.tip(moves.hold(x.weapon, "point"))[0], abs(x.s.marks[who]-x.s.marks[whom])
        wield(x, who, "point", round(low, 1))
        x.pose(who, dx=-way*round(far + NOSE - room + 9*(1-k)))
        return
    what = what or x.weapon
    long = weapon(what, "left").get_width()
    spot = x.s.marks[whom] - way*(5 + long + 9*(1-k))        # (they step back for it)
    room = 22 - abs(x.s.marks[who]-x.s.marks[whom])
    x.pose(who, away=1, armed=False, dx=-way*round((room + (max(0, long-7) if long < 20 else 13))*k))
    y = -8 + round(6*low)
    x.put(("weapon", spot, y, (what, "left" if way < 0 else "right")), ("hand", spot, y, None))


def on_tip(x, who, low=0.):
    """(x, y) of a thing stuck on the point of blade(x, who, 1, low): on top of what has none."""
    way, held = x.way(who), moves.hold(x.weapon, "point", round(low, 1))
    far, y, top = moves.tip(held)
    far += way*x.s.poses[who].dx
    return (x.front(who, far-4), top-1) if moves.cls(x.weapon) in moves.BLUNT else (x.front(who, far-1), y)


@gesture("weapon", "Out it comes at the second `at`, and stops at the tip of a nose.")
def threat(x, who, at, what=None, whom=None):
    at = take_out(x, who, at, QUICK) if what in (None, x.weapon) else at
    if x.t > at:
        whom = whom or x.other(who)
        blade(x, who, ease(x.t, at, .1), 0., what, whom)
        if x.t < at+.25:
            way = x.way(who)
            x.put(*(("spark", x.s.marks[whom] - way*(8+i), -8+j, None) for i, j in SPLINTERS))


@gesture("weapon", "One finger moves a blade out of one's face, at the second `at`. whose: who points it.")
def push_aside(x, who, at, whose, what=None):
    if x.t < at+.7:
        low = ease(x.t, at, .3)
        blade(x, whose, 1 - ease(x.t, at+.45, .2), low, what, who)
        if x.t > at-.35:
            x.pose(who, away=1)
            x.put(("hand", x.front(who, 13 - 3*ease(x.t, at+.4, .25)), -11 + round(6*low), None))


if __name__ == "__main__":
    from window.gestures import GESTURES as ALL      # (this file is __main__ here)
    for name, (_, kind, about) in ALL.items():
        print(f"{kind:8}{name:13}{about}")
