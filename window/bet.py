"""The second quest as cutscenes: breakfast plans, a bet with Kroy and Mia at
the pond, how it ends (a draw, or barely one), and the cake it was all about.

One function per line, as in opening.py. The words are in quests/story.py
(BET_START, BET_POND, bet_ending, BET_COOKED, BET_EATEN). Mia stands nearest to the middle, so that Pine is the
only one she has to walk past.
"""
import math

from . import figures as f
from . import gestures as g
from .gestures import hop, nods
from .scenes import during, ease
from .stage import Act
from .starting import FIRE, camp


# ---------------------------------------------------------------- the morning after
def aftertaste(x):
    """It is still there."""
    camp(x, .25, True)
    at = x.at("tastes")
    x.hers(eyes="tight" if during(x.t, (at, at+.9)) else x.t > .5, dip=x.t < .5 or x.t > at, mouth=during(x.t, (at+.1, at+.7)))
    x.says("clest", "radish", (x.at("radish"), 99))
    x.his(eyes=not during(x.t, (.9, 1.02)))


def it_was(x):
    camp(x, .25, True)
    x.his(eyes=False, dip=nods(x.t, .35))
    x.hers(lean=1 if x.t > .6 else 0)


def sweet_tooth(x):
    """A finger for him, then an empty hand."""
    camp(x, .25, True)
    quiet, want = x.at("...Shut up"), x.at("I want")
    if x.t < quiet:
        g.point(x, "clest", .1, x.at("bulb"))
        x.says("clest", "raw bulb", (x.at("bulb"), quiet))
    x.hers(lean=2 if x.t < quiet or x.t > want else -1, eyes=not during(x.t, (quiet, want)))
    if x.t > want:
        g.wag(x, "clest", 8 + 3*ease(x.t, want, .2), -6, 1, 5)
    x.his(lean=-1 if x.t < quiet else 0)


def boil_it_down(x):
    """He stirs a pot that isn't there."""
    camp(x, .25, True)
    idea, boil, cake = x.at("Muddle"), x.at("Boil"), x.at("Like cake")
    x.his(left=x.t < idea, up=hop(x.t, idea, 2), lean=1 if x.t > boil else 0, eyes=x.t < x.at("thick") or x.t > cake)
    if boil < x.t < cake:
        g.hand(x, "pine", 11 + 3*math.cos(x.t*6), -6 + 1.4*math.sin(x.t*6))
    x.says("pine", "...", (.2, idea))
    x.says("pine", "cake", (cake, 99))
    x.hers(lean=2 if x.t > x.at("sweet. Like") else 0)


def sludge(x):
    camp(x, .25, True)
    at = x.at("sprites")
    x.hers(lean=-2, eyes=not during(x.t, (.1, .35)))
    x.says("clest", "mud sprite", (x.at("From"), 99))
    x.his(dip=nods(x.t, at+.5, at+.8))


def muddle(x):
    """One finger. This matters."""
    camp(x, .25, True)
    x.his(eyes=False, lean=1)
    g.wag(x, "pine", 9, -10, 1, 6, x.at("sprites"))
    x.hers(eyes=not during(x.t, (.5, .62)))


def same_thing(x):
    camp(x, .25, True)
    g.shrug(x, "clest", .2)


def a_little(x):
    camp(x, .25, True)
    ok, same = x.at("...okay"), x.at("a little")
    x.his(up=hop(x.t, x.at("not"), 3), lean=2 if x.t < ok else 0, left=x.t > ok, dip=x.t > same)
    x.says("pine", "mud sprite", (same, 99))
    x.hers(lean=1 if x.t > ok else 0)


def thats_cake(x):
    """She wants to hear him say it."""
    camp(x, .25, True)
    x.hers(lean=2, dx=-1 if x.t > .3 else 0)
    x.his(left=False, eyes=not during(x.t, (.5, .62), (.8, .92)))


def ish(x):
    camp(x, .25, True)
    at = x.at("Cake")
    x.his(left=x.t > .1)
    x.says("pine", "...", (.1, at))
    if x.t > at:                             # so, so
        x.his(left=False)
        g.wave(x, "pine", 10, -7, 2, 9)
    x.hers(lean=2)


def ish_too(x):
    camp(x, .25, True)
    x.hers(eyes=False, dip=x.t > .3)
    x.says("clest", "cake", (.5, 99))
    x.his(lean=1)


def come_on(x):
    """Off he goes, right past her. The smoke goes with him."""
    pond, go = x.at("There's"), x.at("Come on")
    camp(x, .25 + .75*ease(x.t, go+.3, .8), True)
    x.says("pine", "raw bulb", (x.at("worse"), pond))
    x.hers(left=x.t < go+1., eyes=not during(x.t, (.8, .95)))
    if x.t > pond:
        x.his(stand=True, legs=False, up=hop(x.t, pond, 2))
        if x.t < go:
            g.point(x, "pine", pond, x.at("pond"), y=-9)
    if x.t > go:
        x.s.marks["pine"], x.s.haste = 80, 30.


def fine(x):
    """She would like it to be known that this isn't about the cake."""
    camp(x, 1 - .75*ease(x.t, .2, 1.5), True)
    x.s.marks["pine"], x.s.haste = 80, 34.    # (he may still be on his way)
    x.his(stand=True, legs=False)
    up = x.at("Fine") + .5
    x.hers(left=False, eyes=x.t > .7, dip=x.t < up)
    x.says("clest", "...", (.1, x.at("Fine")))
    x.says("clest", "cake", (up+.1, up+.6))
    if x.t > up:
        x.hers(stand=True, legs=False, up=hop(x.t, up, 2))
    if x.t > up+.6:
        x.s.marks["clest"], x.s.haste = 80, 34.


# ---------------------------------------------------------------- at the pond
# Four people: one of them does something at a time, and at most one answers it,
# afterwards. Whoever isn't meant stands still.
CAST = {"kroy": -44, "mia": -21, "pine": 16, "clest": 40}
BETWEEN = {"pine": 3, "mia": 26, "clest": 49}         # while Mia looks at Clest from close by


def pond(x, close=False):
    x.s.behind.append(("thing", -56, -3, "pack"))
    if close:
        x.s.marks.update(BETWEEN)


WRITING = [f.note(n, n % 2) for n in range(4)]            # (made once: they are drawn once)
HIDDEN = f.duck_hide(0), f.duck_hide(1)


def by_the_water(x):
    """Kroy looks for something in the pond. Then Mia writes down what he found."""
    pond(x)
    g.walk_in(x, "pine", 72, 28.)
    if x.t < .06:
        x.s.marks["clest"] = 98
    g.pose_as(x, "kroy", f.kroy_crouch)
    beat = (x.t-.4) % 1.3 if .4 < x.t < 3. else 9
    g.hand(x, "kroy", 10, -4 + 2*(beat < .3))
    if beat < .6:
        x.put(("splash", x.front("kroy", 10), -4, (beat, 0)))
    if x.t > 3.2:
        g.pose_as(x, "mia", WRITING[int(x.t*8) % 4])


def oh_hey(x):
    pond(x)
    over = x.at("came out") + .2
    x.pose("kroy", up=hop(x.t, .05, 4))
    x.says("kroy", "!", (.05, .9))
    if .3 < x.t < over:
        g.wave(x, "kroy", 10, -15, 2, 13)
    if over+.3 < x.t < over+1.2:             # Pine waves back, a little
        g.wave(x, "pine", 9, -9, 1, 13)


def whos_asking(x):
    """She doesn't wave."""
    pond(x)
    who = x.at("Who's")
    x.hers(lean=2 if x.t > who else 0, eyes=not during(x.t, (.2, who)))
    x.says("kroy", "?", (who+.9, 99))


def right_past(x):
    """Pine is air."""
    pond(x, True)
    x.s.haste = 26.
    lean = max(2.3, x.at("leans in"))
    x.his(left=x.t < 1.5)
    x.says("pine", "?", (1.6, lean))
    x.pose("mia", eyes=x.t > 1.2)            # (eyes shut: nobody there)
    if x.t > lean:
        g.pose_as(x, "mia", f.mia_forward)
    x.hers(lean=-2 if x.t > lean+.4 else 0)


def him(x):
    """A thumb over her shoulder."""
    pond(x, True)
    at = x.at("Him")
    if x.t < x.at("your Keeper"):
        g.pose_as(x, "mia", f.mia_forward)
    elif x.t > at-.15:
        g.hand(x, "mia", -10 - 2*during(x.t, (at, at+.15)), -8)
    x.his(left=False, eyes=not during(x.t, (at+.5, at+.65)))


def unfortunately(x):
    """He shrugs. Now she looks at him."""
    pond(x, True)
    x.his(left=False)
    g.shrug(x, "pine", x.at("everyone"))
    x.turned("mia", x.t > x.at("yes")+.4)


def boys(x):
    """Up and down. This goes in the book."""
    pond(x, True)
    x.turned("mia")
    x.pose("mia", dip=during(x.t, (.4, 1.)))
    x.his(left=False)
    g.action(x, "mia", "notes", x.at("do that")+.4)


def wont_stop(x):
    pond(x, True)
    stop = x.at("won't")
    x.hers(eyes=x.t > stop, dip=nods(x.t, stop, stop+.3))
    if x.t < stop:
        g.wave(x, "clest", 10, -8, 2, 8)
    x.turned("mia")
    x.his(left=False)


def helpful(x):
    """Mia has seen enough, and goes back."""
    really = x.at("Really")
    pond(x, x.t < really+.5)
    x.s.haste = 34.
    x.turned("mia", x.t < really+.5)
    x.his(left=False, eyes=x.t < really, dip=nods(x.t, really+.1))


def girl_thing(x):
    """He means well."""
    pond(x)
    x.s.haste = 34.
    need = x.at("You need")
    if x.t < need:
        g.wag(x, "kroy", 10, -9, 2, 5)
    else:
        x.pose("kroy", eyes=False, dip=nods(x.t, need+.2, need+.55))
    x.says("clest", "angry", (need+1.1, 99))


def properly(x):
    """Three virtues, and a pat for the living proof."""
    pond(x)
    care = x.at("Taking")
    if x.t < care:
        g.point(x, "mia", .05, .1, x.at("Memory"), far=(8, 11), y=-9, jab=2)
        x.pose("mia", eyes=False)
    else:                                    # without looking
        x.s.marks["mia"] = -27
        pat = abs(math.sin((x.t-care)*5)) if x.t < care+2.2 else 0
        if care+.3 < x.t < care+2.4:
            g.hand(x, "mia", -17, -13 - 2*pat)
            x.pose("kroy", eyes=False, dip=pat < .35)
        x.pose("mia", left=False)


def practicing(x):
    """Over his shoulder. That is news to her."""
    pond(x)
    her = x.at("on her")
    x.his(eyes=x.t > .7)
    if her-.1 < x.t < her+1.:
        g.hand(x, "pine", -9 - 2*during(x.t, (her, her+.15)), -8)
    hers = her+.8
    x.hers(up=hop(x.t, hers, 3), left=x.t < hers+.9, blush=x.t > hers+.5)
    x.says("clest", "!", (hers, hers+.9))


def prove_it(x):
    """The terms. Kroy likes them, once she is done."""
    pond(x)
    four, wins, quote = (x.at(words) for words in ("By four", "better wins", "\"A woman"))
    if x.t < four:
        g.point(x, "mia", .05, x.at("prove"), far=(7, 12))
    elif quote < x.t < quote+1.6:            # as she wants to hear it
        g.pose_as(x, "mia", f.mia_back)
        x.pose("mia", eyes=False)
    x.says("mia", "sun", (four, wins))
    g.action(x, "kroy", "cheer", quote+1.7)


def one_silver(x):
    pond(x)
    sure, bet, tons = x.at("Sure"), x.at("one silver"), x.at("You look")
    x.says("pine", "...", (.05, sure))
    x.says("pine", "silver", (bet, 99))
    x.his(eyes=not during(x.t, (sure, sure+.4)), lean=1 if x.t > tons else 0)
    if x.t > tons:
        g.wag(x, "pine", 10, -6, 1, 5)


def what_are_you(x):
    pond(x)
    what, you = x.at("...What"), x.at("YOU")
    if x.t < what:
        g.pose_as(x, "mia", f.mia_back)
        x.pose("mia", eyes=False)
    elif x.t > you-.1:
        g.point(x, "mia", you-.1, you, far=(7, 12))


def her_dessert(x):
    """He doesn't even blink."""
    pond(x)
    at = x.at("dessert")
    if at-.2 < x.t < at+1.:
        g.hand(x, "pine", -9 - 2*during(x.t, (at, at+.15)), -8)
    x.says("pine", "cake", (at, 99))
    x.says("clest", "?", (at+1.2, 99))


def my_what(x):
    pond(x)
    loud = x.at("WHAT")
    g.shout(x, "clest", loud+.7, (loud, 6))
    x.says("clest", "angry", (loud, 99))
    x.his(eyes="tight" if during(x.t, (loud+.1, loud+.7)) else True)


def not_made_yet(x):
    pond(x)
    x.his(eyes=False)
    g.wag(x, "pine", 9, -10, 1, 5, x.at("haven't"))
    x.says("pine", "cake", (x.at("mud cake"), 99))
    x.hers(lean=2)


def my_dessert(x):
    """She is on her toes. He is under his bag."""
    pond(x)
    mine = x.at("MY")
    x.s.marks["clest"] = 37
    x.hers(lean=2, up=hop(x.t, mine, 5), eyes="tight" if during(x.t, (mine, mine+.6)) else True)
    x.says("clest", "cake", (mine, 99))
    x.his(left=x.t > mine+.35)               # (he looked. He shouldn't have)
    if x.t > mine+.35:
        k = int((x.t-mine-.35)/.06)
        g.pose_as(x, "pine", f.duck_hop(3) if k < 2 else HIDDEN[k % 2 if k < 14 else 0])
        x.his(eyes="tight")


def explore_fast(x):
    """From under the bag, then as if nothing had happened."""
    pond(x)
    x.s.marks["clest"] = 37
    if x.t < .9:
        g.pose_as(x, "pine", f.duck_peek)
    x.his(up=hop(x.t, .9, 2), eyes=x.t < x.at("if I"))
    x.says("pine", "smile", (x.at("if I"), 99))
    x.hers(lean=2)


def measly(x):
    """She puts them side by side. They don't match."""
    pond(x)
    cake, kind = x.at("measly"), x.at("What kind")
    x.says("mia", "silver", (x.at("silver"), cake))
    x.says("mia", "cake", (cake, 99))
    if x.t > kind:
        g.wag(x, "mia", 10, -9, 2, 6)
    x.pose("mia", eyes=x.t < kind or "tight")


def odds(x):
    """A bow from the inferior Keeper. Then the book shuts: it is a bet."""
    pond(x)
    horse, pays, end = x.at("Nobody"), x.at("unless"), x.at("Those are")
    bows = .3 < x.t < horse-.2
    x.his(eyes=not bows, dip=bows, lean=2 if bows else 0)
    x.says("pine", "silver", (pays, end))
    if x.t > end:
        g.shrug(x, "pine", end+.1)
    g.action(x, "mia", "notes", end+1.1)
    x.says("clest", "smile", (end+3., 99))


# ---------------------------------------------------------------- four o'clock
# Two of these talks: "draw" if they found a lot, "barely" if not. They differ in
# the four lines in the middle. What Pine reports depends on the game too, so his
# two lines are acted by the second, not by the word.
BESIDE = 34                                  # where Clest is, once she has stepped up to Pine


def back(x, stepped=False, gone=False):
    """Mia's pack is wherever she is, or where she always puts it."""
    x.s.behind.append(("thing", lambda at: min(-56, at["mia"]+5), -3, "pack"))
    if stepped and x.play.scene == "barely":
        x.s.marks["clest"] = BESIDE
    if gone:
        x.s.marks.update(kroy=-95, mia=-95)
        x.s.haste = 34.


def return_to(x):
    """Two and two, from both sides. Then two of them shine."""
    back(x)
    x.s.haste = 34.
    if x.t < .06:
        x.s.marks.update(kroy=-104, mia=-81, pine=76, clest=100)
    if x.t > 2.2:
        x.pose("kroy", eyes=False)
        g.shine(x, "kroy")


def everything(x):
    """Every sprite. And it is THIS deep."""
    back(x)
    loud, every, deep = x.at("EVERYTHING"), x.at("Every sprite"), x.at("how deep")
    x.pose("kroy", up=hop(x.t, loud, 4))
    x.says("kroy", "mud sprite", (every, x.at("every root")))
    x.says("kroy", "raw bulb", (x.at("every root"), deep))
    if x.t > deep:
        g.hand(x, "kroy", 11, -14 + round(11*ease(x.t, deep, .8)))


def last_shell(x):
    """It is all in the book."""
    back(x)
    if x.t < 1.6:
        g.pose_as(x, "mia", WRITING[int(x.t*8) % 4])
    else:
        x.pose("mia", eyes=False)


def one_patch(x):
    back(x)
    one = x.at("One patch")
    x.hers(eyes=not during(x.t, (.3, .45)))
    if x.t > one-.1:
        g.point(x, "clest", one-.1, far=(8, 10), y=-8)


def best_patch(x):
    back(x)
    g.action(x, "kroy", "cheer", .1)


def we_went(x):
    back(x)
    g.shrug(x, "pine", .3)
    if x.t > 1.4:
        x.his(eyes=True)


def report(x):
    """Over there, and there, and there."""
    back(x)
    beat = int((x.t-.3)/1.1)
    if .3 < x.t < 4.7:
        far, y = ((10, -9), (-10, -11), (9, -15), (-10, -7))[beat]
        g.hand(x, "pine", far + (1 if far > 0 else -1)*(.25 < (x.t-.3) % 1.1 < .45), y)
        x.his(left=far > 0)                  # (he looks where he points)


def barely_know(x):
    back(x)
    if x.t > x.at("But"):
        g.pose_as(x, "mia", f.mia_forward)


def dont_know(x):
    """He can wait."""
    back(x)
    x.his(eyes=not during(x.t, (.2, 1.)), dip=nods(x.t, x.at("where")))


def not_much(x):
    """One, then the other."""
    back(x)
    x.says("mia", "...", (.4, 1.6))
    x.says("pine", "...", (1.7, 99))


def who_won(x):
    back(x)
    who = x.at("who")
    if x.t < who+1.2:                        # he scratches his helmet
        g.wave(x, "kroy", 4, -17, 1, 14)
    x.says("kroy", "?", (who, 99))


def nobody(x):
    """Nothing more to write down."""
    back(x)
    shut = x.at("It's a draw")
    x.turned("mia", x.t < shut)
    if x.t < shut:
        g.pose_as(x, "mia", WRITING[0])
    elif x.t < shut+.3:
        g.pose_as(x, "mia", f.note_shut)


# ---- if they found a lot
def for_a_man(x):
    back(x)
    man = x.at("...For")
    x.turned("mia", x.t > man)
    x.pose("mia", eyes=x.t < man)


def take_it(x):
    back(x)
    x.his(dip=nods(x.t, x.at("take")))
    x.says("pine", "smile", (x.at("take")+.3, 99))


def never(x):
    """At her, and louder."""
    back(x)
    you = x.at("You NEVER")
    x.pose("kroy", up=hop(x.t, x.at("NEVER"), 4), lean=1 if x.t > you else 0)
    if x.t > you:
        g.point(x, "kroy", you, x.at("NEVER"), far=(7, 10))


BONK = .15                                   # when the book goes up; it comes down .34 seconds later


def be_quiet(x):
    back(x)
    x.turned("mia")
    g.action(x, "mia", "bonk", BONK)
    if BONK+.36 < x.t < BONK+1.7:
        g.pose_as(x, "kroy", f.kroy_bonked)


# ---- if not
def so_we_won(x):
    back(x)
    x.pose("kroy", up=hop(x.t, .1, 4) + hop(x.t, x.at("we won"), 3))
    g.shine(x, "kroy")


def barely(x):
    """To him. Then, over there, the part that counts."""
    back(x)
    but = x.at("...Barely")
    x.turned("mia", x.t < but)
    x.pose("mia", eyes=not during(x.t, (.2, .7)))


def steps_up(x):
    back(x)
    step = x.at("Clest steps")
    x.his(eyes=not during(x.t, (.3, step+1.)), dip=.3 < x.t < step+1.)
    if x.t > step:
        x.s.marks["clest"], x.s.haste = BESIDE, 16.


def still_counts(x):
    back(x, True)
    still = x.at("Barely")
    x.hers(eyes=x.t > still, dip=nods(x.t, x.at("counts")), lean=1 if x.t > still else -1)


# ---- and both again
def keep_dessert(x):
    back(x, True)
    x.says("mia", "cake", (x.at("dessert"), 99))
    if x.t > x.at("You earned"):
        x.pose("mia", dip=nods(x.t, x.at("earned")))


def was_going_to(x):
    back(x, True)
    x.hers(eyes=False, dip=x.t > .3)


def keep_him(x):
    back(x, True)
    him, less = x.at("him"), x.at("less")
    if him-.1 < x.t < less:
        g.point(x, "mia", him-.1, him, far=(7, 11))
    x.pose("mia", eyes=x.t < less)


def nicest(x):
    back(x, True)
    nice = x.at("Nicest")
    x.his(eyes=not during(x.t, (.1, nice)), dip=nods(x.t, nice+.2))
    x.says("pine", "smile", (nice, 99))


def they_leave(x):
    """She goes first. He is still waving."""
    back(x, True)
    x.s.haste = 28.
    x.s.marks["mia"] = -95
    if .3 < x.t < 2.1:
        g.wave(x, "kroy", 10, -15, 2, 13)
    elif x.t >= 2.1:
        x.s.marks["kroy"] = -95
    if 1.1 < x.t < 2.1:                      # Pine waves back, a little
        g.wave(x, "pine", 9, -9, 1, 13)


def about_you(x):
    """She says it to the reeds."""
    back(x, True, True)
    what = x.at("What she")
    x.turned("clest", x.t > what)


def hm_what(x):
    back(x, True, True)
    x.turned("pine", x.t > .15)
    x.turned("clest")
    x.says("pine", "?", (x.at("What"), 99))


def never_mind(x):
    back(x, True, True)
    x.turned("pine")
    x.turned("clest")
    x.hers(blush=True, eyes=x.t < x.at("Never"), dip=x.t > x.at("Never"))


def that_residue(x):
    """He didn't hear a thing."""
    back(x, True, True)
    now = x.at("Now")
    x.turned("pine")
    x.turned("clest", x.t < now+.5)
    x.his(dip=nods(x.t, .15), up=hop(x.t, now, 2))
    x.says("pine", "mud sprite", (x.at("Muddle"), 99))


# ---------------------------------------------------------------- mud cake
def stir(x):
    """This time there is a pot."""
    camp(x, .25, True)
    x.s.behind.append(("thing", FIRE, -9, "pot"))
    x.his(stand=True, legs=False, left=True, lean=1)
    x.s.marks["pine"] = -18
    spin = x.t*3.4
    x.his(away=1)
    x.put(("thing", FIRE + 4 + round(2*math.cos(spin)), -14 + round(math.sin(spin)), "ladle"),
          ("hand", FIRE + 7 + round(2*math.cos(spin)), -18 + round(math.sin(spin)), None))
    smell = x.at("smells")
    x.hers(lean=2 if x.t > smell else 0, eyes=not during(x.t, (smell, smell+.9)))
    x.says("clest", "cake", (x.at("caramel"), 99))


def served(x):
    camp(x, .25, True)
    x.s.behind.append(("thing", FIRE, -9, "pot"))


def see(x):
    """There it is."""
    served(x)
    cake = x.at("Mud")
    g.hold(x, "pine", "mudcake", 9, -7 - 4*ease(x.t, cake, .15))
    x.hers(lean=1)


def is_it(x):
    """Very close."""
    served(x)
    g.hold(x, "pine", "mudcake", 9, -7)
    x.hers(lean=2, dx=-2 if x.t > .3 else 0, eyes=not during(x.t, (.8, .95)))


def taste_it(x):
    served(x)
    taste = x.at("Taste")
    x.his(dip=nods(x.t, .2))
    g.hold(x, "pine", "mudcake", 9 + 4*ease(x.t, taste, .2), -7)
    x.hers(lean=1 if x.t < taste else -1)


BITE = .45


def sweet(x):
    """She had something to say about it. It is gone."""
    camp(x, .25, True)
    if x.t < BITE:
        g.hold(x, "clest", "mudcake", 7, -7)
    else:
        g.hold(x, "clest", "mudcake bitten", 8, -5)
    x.hers(eyes=x.t > BITE+.3, up=hop(x.t, x.at("sweet"), 2))
    x.his(lean=1)
    x.says("clest", "cake", (x.at("sweet"), 99))


def rest_of_it(x, far=8, y=-5):
    """What is left of the cake, in her hand."""
    camp(x, .25, True)
    g.hold(x, "clest", "mudcake bitten", far, y)


def told_you(x):
    rest_of_it(x)
    x.his(eyes=False, dip=nods(x.t, .3))
    chewing = x.t < 1.6 and x.t % .5 < .22
    x.hers(mouth=chewing)


def still_bet(x):
    """The cake is pointed at him."""
    camp(x, .25, True)
    mine = x.at("my")
    g.hold(x, "clest", "mudcake bitten", 8 + 3*ease(x.t, .1, .15) + 2*during(x.t, (mine, mine+.15)), -7)
    x.hers(lean=2)


def kept_it(x):
    rest_of_it(x)
    g.shrug(x, "pine", .3)
    if x.t > x.at("didn't"):
        x.his(eyes=True)
    x.says("pine", "smile", (x.at("didn't"), 99))


def your_head(x):
    rest_of_it(x)
    x.hers(eyes=during(x.t, (.3, x.at("go to"))), lean=-1)


def too_late(x):
    rest_of_it(x)
    x.his(eyes=False, lean=-1)
    g.shine(x, "pine")


def halves(x, far, give=True, mine=5):
    """One in her hand, one for him."""
    camp(x, .25, True)
    x.put(("thing", x.front("clest", mine), -5, "half cake"))
    if give:
        g.hold(x, "clest", "half cake", far, -7)


def here_half(x):
    """She breaks it in two, and doesn't look at him."""
    here = x.at("Here")
    if x.t < here:
        rest_of_it(x)
    else:
        halves(x, 7 + 5*ease(x.t, here+.1, .2))
        x.hers(eyes=x.t < x.at("Half"))


def its_yours(x):
    halves(x, 12)
    g.wave(x, "pine", 7, -10, 1, 9)
    x.hers(eyes=not during(x.t, (.5, .62)))


def half(x):
    """It isn't a question."""
    took = .75
    halves(x, 0, False, 5 if x.t < took+.4 else -5)
    if x.t < took:
        g.hold(x, "clest", "half cake", 12 + 2*ease(x.t, .1, .15), -7)
        if x.t > took-.25:
            g.hand(x, "pine", 7, -6)
    else:
        g.hold(x, "pine", "half cake", 8 - ease(x.t, took, .3), -6)
        x.hers(left=x.t < took+.4, blush=x.t > took+.6)
        x.says("pine", "smile", (took+1., 99))


# ---------------------------------------------------------------- all of them
FOUND = (return_to, everything, last_shell, one_patch, best_patch, we_went, report, barely_know, dont_know, not_much, who_won, nobody)
GOODBYE = (keep_dessert, was_going_to, keep_him, nicest, they_leave, about_you, hm_what, never_mind, that_residue)
HEARD = {4: ((None, .3, "home_swish", .6), (None, .6, "home_twinkle", .5)),
         11: (("It's a draw", 0, "home_pat1", .7),),
         18: (("him", 0, "home_poke", .4),)}
ACTS = {
    "cakeish": Act((aftertaste, it_was, sweet_tooth, boil_it_down, sludge, muddle, same_thing, a_little, thats_cake, ish, ish_too, come_on, fine), {
        2: (("bulb", 0, "home_poke", .4),),
        3: (("Boil", .2, "home_blub1", .4), ("thick", 0, "home_blub2", .4), ("Like cake", 0, "home_twinkle", .3)),
        11: (("Come on", .6, "home_puff", .5),)}, ("camp",)),
    "rivals": Act((by_the_water, oh_hey, whos_asking, right_past, him, unfortunately, boys, wont_stop, helpful, girl_thing, properly, practicing,
                   prove_it, one_silver, what_are_you, her_dessert, my_what, not_made_yet, my_dessert, explore_fast, measly, odds), {
        0: tuple((None, .4 + 1.3*n, "home_plip", .5) for n in range(2)),
        4: (("Him", 0, "home_poke", .4),),
        6: (("do that", 1.8, "home_pat1", .7),),
        10: tuple(("Taking", .63*n, "home_pat2", .4) for n in range(1, 4)),
        12: (("prove", 0, "home_poke", .5), ("\"A woman", 1.9, "home_swish", .6), ("\"A woman", 2.2, "home_twinkle", .5)),
        13: (("one silver", 0, "coin", .5),),
        14: (("YOU", 0, "home_poke", .5),),
        15: (("dessert", 0, "home_poke", .4),),
        18: (("MY", .4, "home_swish", .5),),
        20: (("silver", 0, "coin", .4),),
        21: (("unless", 0, "coin", .4), ("Those are", 2.5, "home_pat1", .8))}, ("pond",), cast=CAST),
    "draw": Act((*FOUND, for_a_man, take_it, never, be_quiet, *GOODBYE), {
        **HEARD,
        14: (("NEVER", 0, "home_poke", .4),),
        15: ((None, BONK+.34, "home_pat1", 1.), (None, BONK+.6, "home_dizzy", .4))}, ("pond",), cast=CAST),
    "barely": Act((*FOUND, so_we_won, barely, steps_up, still_counts, *GOODBYE), HEARD, ("pond",), cast=CAST),
    "caramel": Act((stir, see, is_it, taste_it), {
        0: ((None, .3, "home_blub1", .4), (None, 1.5, "home_blub2", .4), (None, 2.7, "home_blub1", .4)),
        1: (("Mud", 0, "home_twinkle", .4),)}, ("camp",)),
    "half": Act((sweet, told_you, still_bet, kept_it, your_head, too_late, here_half, its_yours, half), {
        0: ((None, BITE, "home_munch1", .6),),
        1: ((None, .1, "home_clest_munch1", .5), (None, .6, "home_clest_munch2", .5)),
        2: (("my", 0, "home_poke", .3),),
        6: (("Here", 0, "home_pop", .4),),
        8: ((None, .75, "home_poke", .4),)}, ("camp",)),
}
