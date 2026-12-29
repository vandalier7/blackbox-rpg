"""Scenes planned in the quest editor (quest_editor.py), as acts of the stage.

The other cutscenes are functions, one per line. These are data (quests/made.py
says where they are kept), and act(scene) makes a stage.Act out of one, so the
game shows both the same way:

    {"name": "Two loaves", "place": one of stage.SETS, "look": "day", "patch": None,
     "cast": [{"who": "Clest", "x": 11, "left": True}],          everybody who is in it, and where they begin
     "things": [{"thing": "crate", "x": 30, "y": -5, "front": False, "from": 0, "to": 3}],       lines 0 to 3; to None: all the rest
     "lines": [{"who": "Clest" or None, "text": "...",           (None: narration; without text: a beat, only acting)
                "place": None or where they are from here on, "stand": {"Pine": -20},       who is where after that cut
                "roll": True,                                    the land goes by: they walk on and on
                "looks": {"two loaves": "wave gold"},            as in spoken.py
                "do": [{"who": "Pine", "do": "walk", "at": .5, "word": None, "long": None, "keep": 0, ...}]}]}

"do" is one of ACTIONS below; what else it has is in that one's `asks`. at:
seconds into the line, or after the typing reaches `word`. long: seconds; None:
until the line is over. keep: it goes on for so many more lines.
Everything somebody does is a gesture (gestures.py) or a pose, on a clock that
starts at `at`. Where they walk to, which way they look and whether Clest has
her weapon out is remembered from line to line.
"""
import functools
import math
from collections import namedtuple

from cutscenes import SPEED
from tui.censor import clean
from tui.talk import _typed, timeline

from . import figures, gestures as g, home, moves, spoken, stage
from .scenes import ease, fly

EDGE = stage.AWAY                            # out of sight
PACE = 26.                                   # how fast somebody walks, if nobody says
CUT = 2*.35                                  # seconds until another place is there (cutscene.FADE)
REST = 1.1                                   # after a line is typed, before the next one plays by itself

# label: in the editor; kind: under which title; asks: ((name, label, what it is, usual), ...)
# what it is: ("num", least, most, step), or ("pick", a list of CHOICES);
# whose: only these can do it; long: how many seconds it usually takes (None: until the line is over)
Action = namedtuple("Action", "label kind asks run whose long")
ACTIONS = {}


def action(name, label, kind, *asks, whose=None, long=1.):
    def keep(f):
        ACTIONS[name] = Action(label, kind, asks, f, whose, long)
        return f
    return keep


num = lambda name, label, usual, least, most, step=1: (name, label, ("num", least, most, step), usual)
pick = lambda name, label, usual, of: (name, label, ("pick", of), usual)

BUBBLES = ("!", "?", "...", "smile", "angry", "no", "rude", "silver", "boar", "stuck boar", "smoke", "tree", "no pond", "sprite", "mushroom", "blue mushroom",
           "raw bulb", "cake", "mud sprite", "sun", "radish", "flower", "flower?", "beast", "dizzy beast", "skull")
SMALL = ("bulb", "toasted", "bitten", "pack", "pot", "ladle", "mudcake", "mudcake bitten", "half cake", "wood", "log", "bag", "silver coin", "flask", "crate", "papers",
         "boot", "knife", "seed", "strand", "bell", "ley vine", "loaf", "loaf bitten", "loaf end", "resin", "stick", "torch", "torch lit")
BITTEN = {"toasted": "bitten", "mudcake": "mudcake bitten", "loaf": "loaf bitten", "loaf bitten": "loaf end", "mudcake bitten": "half cake"}
SOUNDS = ("home_pop", "home_land", "home_swish", "home_cut", "home_clap", "home_poke", "home_door", "home_dish", "home_heart", "home_twinkle", "home_glow", "home_poof",
          "home_puff", "home_splash", "home_plip", "home_squish", "home_boing", "home_whirl", "home_dizzy", "home_whistle1", "home_snore", "home_sneeze",
          "coin", "purchase", "hit", "crash", "slash", "bluntHit", "strongBluntHit", "preciseHit", "windupFire", "heal", "buff", "powerup")
CHOICES = {
    "bubble": BUBBLES, "small": SMALL, "sound": SOUNDS, "way": ("left", "right"), "food": tuple(BITTEN),
    "kroy": tuple(figures.ACTIONS["kroy"]), "pine": tuple(figures.ACTIONS["pine"]), "mia": tuple(figures.ACTIONS["mia"]),
    "move": tuple(moves.MOVES), "after": ("ahead", "back"), "roots": ("is planted", "is gone"),
}


# ---------------------------------------------------------------- where they are (act() does these itself)
@action("walk", "Walk", "Move", num("to", "to", 0, -EDGE, EDGE), num("pace", "how fast", PACE, 4, 90, 2), pick("face", "then looks", "ahead", "after"), long=None)
@action("turn", "Turn around", "Move", pick("way", "to the", "left", "way"), long=None)
@action("draw", "Draw her weapon", "Weapon", num("most", "seconds at most", .9, .3, 4, .1), whose=("Clest",), long=None)
@action("stow", "Put it away", "Weapon", num("most", "seconds at most", .7, .3, 4, .1), whose=("Clest",), long=None)
def remembered(x, who, a, long):
    pass


# ---------------------------------------------------------------- the body. x.t: seconds since it began
@action("hop", "Hop", "Move", num("high", "how high", 3, 1, 9), num("times", "times", 1, 1, 9), long=None)
def hop(x, who, a, long):
    n = int(x.t/.32)
    x.pose(who, up=g.hop(x.t, .32*n, a["high"]) if n < a["times"] else 0)


@action("nod", "Nod", "Head", num("times", "times", 2, 1, 6), long=None)
def nod(x, who, a, long):
    if g.nods(x.t, *(.02 + .34*n for n in range(int(a["times"])))):
        x.pose(who, dip=True)


@action("no", "Shake the head", "Head", num("times", "times", 2, 1, 6), long=None)
def no(x, who, a, long):
    if x.t < .36*a["times"]:
        x.pose(who, thin=3 if int(x.t/.09) % 2 else 4, lean=(-1, 0, 1, 0)[int(x.t/.09) % 4])


@action("lean", "Lean", "Move", num("much", "how far (less than 0: back)", 1, -3, 3), long=None)
def lean(x, who, a, long):
    x.pose(who, lean=a["much"])


@action("down", "Look down", "Head", long=None)
def down(x, who, a, long):
    x.pose(who, dip=True)


@action("shut", "Eyes shut", "Head", long=.7)
def shut(x, who, a, long):
    x.pose(who, eyes=False)


@action("tight", "Eyes squeezed shut", "Head", long=.7)
def tight(x, who, a, long):
    x.pose(who, eyes="tight")


@action("devastated", "Devastated", "Head", long=None)
def devastated(x, who, a, long):
    g.devastated(x, who)


@action("blush", "Blush", "Head", long=None)
def blush(x, who, a, long):
    x.pose(who, blush=True)


@action("bubble", "Bubble", "Head", pick("what", "with", "!", "bubble"), long=1.5)
def bubble(x, who, a, long):
    x.says(who, a["what"], (-1, 1e9))


@action("dizzy", "Stars around the head", "Head", long=2.)
def dizzy(x, who, a, long):
    g.dizzy(x, who)


@action("shine", "Shine", "Head", long=2.)
def shine(x, who, a, long):
    g.shine(x, who)


@action("shrug", "Shrug", "Move", long=.5)
def shrug(x, who, a, long):
    g.shrug(x, who, .1)


@action("shout", "Shout", "Head", long=1.2)
def shout(x, who, a, long):
    g.shout(x, who, 1e9, (0, 3), (.4, 2))


@action("cough", "Cough", "Head", num("times", "times", 2, 1, 6), long=None)
def cough(x, who, a, long):
    g.cough(x, who, *(.5*n for n in range(int(a["times"]))))


@action("startle", "Startled", "Move", long=1.)
def startle(x, who, a, long):
    x.pose(who, up=g.hop(x.t, 0, 4), lean=-1)
    x.says(who, "!", (-1, 1e9))


@action("twirl", "Twirl", "Move", long=.7)
def twirl(x, who, a, long):
    left = x.s.poses[who].left
    g.twirl(x, who, .02)
    if not .14 < x.t < .62:
        x.pose(who, left=left)


# ---------------------------------------------------------------- a hand. far: before them, high: over the ground
FAR, HIGH = num("far", "how far ahead", 9, -14, 30), num("high", "how high", 8, 0, 24)


@action("hand", "Hold a hand out", "Hand", FAR, HIGH, long=None)
def hand(x, who, a, long):
    g.hand(x, who, a["far"], -a["high"])


@action("wave", "Wave", "Hand", FAR, num("high", "how high", 11, 0, 24), long=1.6)
def wave(x, who, a, long):
    g.wave(x, who, a["far"], -a["high"], 2, 11)


@action("point", "Point", "Hand", num("jabs", "jabs", 1, 0, 6), num("high", "how high", 8, 0, 24), long=1.6)
def point(x, who, a, long):
    g.point(x, who, .05, *(.4 + .35*n for n in range(int(a["jabs"]))), y=-a["high"])


@action("wag", "Wag a finger", "Hand", FAR, num("high", "how high", 10, 0, 24), long=1.5)
def wag(x, who, a, long):
    g.wag(x, who, a["far"], -a["high"])


@action("poke", "Poke whoever is in front", "Hand", num("times", "times", 2, 1, 6), long=1.5)
def poke(x, who, a, long):
    if len(x.s.marks) > 1:
        g.poke(x, who, .05, max(.3, (long or 1.5)-.3), *(.3 + .35*n for n in range(int(a["times"]))))


@action("salute", "Salute", "Hand", long=1.7)
def salute(x, who, a, long):
    g.salute(x, who, .05, max(.3, (long or 1.7)-.3))


@action("hold", "Hold something", "Hand", pick("thing", "what", "loaf", "small"), FAR, HIGH, long=None)
def hold(x, who, a, long):
    g.hold(x, who, flicker(a["thing"], x.t), a["far"], -a["high"])


@action("give", "Give something to whoever is in front", "Hand", pick("thing", "what", "loaf", "small"), long=None)
def give(x, who, a, long):
    """From hand to hand, halfway. Then the other one has it."""
    if len(x.s.marks) < 2:
        return hold(x, who, {**a, "far": 9, "high": 7}, long)
    whom = x.other(who)
    room = abs(x.s.marks[whom] - x.s.marks[who])/2
    if x.t < .9:
        g.hold(x, who, flicker(a["thing"], x.t), 8 + (room-8)*ease(x.t, .1, .5), -7)
    else:
        k = ease(x.t, .9, .4)
        side = x.way(whom)*(x.s.marks[who] - x.s.marks[whom])
        at = math.copysign(room + (8-room)*k, side)
        g.hold(x, whom, flicker(a["thing"], x.t), at, -7)


@action("eat", "Eat", "Hand", pick("thing", "what", "loaf", "food"), long=3.)
def eat(x, who, a, long):
    mouth = x.s.poses[who].mouth
    g.eat(x, who, a["thing"], BITTEN[a["thing"]], 0, .9)
    x.pose(who, mouth=mouth or x.s.poses[who].mouth)


@action("throw", "Throw something", "Hand", pick("thing", "what", "bag", "small"), num("to", "to", 30, -EDGE, EDGE), long=None)
def throw(x, who, a, long):
    x.put(("thing", *fly(x.t, 0, .5, (x.front(who, 3), -9), (a["to"], -2), 9), a["thing"]))
    if x.t < .6:
        g.hand(x, who, 6, -10)


@action("coins", "Count coins", "Hand", num("much", "how many", 5, 1, 12), long=2.)
def coins(x, who, a, long):
    g.count_coins(x, who, .1, int(a["much"]))


@action("press", "Press on something", "Hand", FAR, num("high", "how high", 4, 0, 24), long=1.5)
def press(x, who, a, long):
    g.press(x, who, a["far"], -a["high"], (.2, .5), (.8, 1.1))


# ---------------------------------------------------------------- weapons
@action("perform", "A motion with her weapon", "Weapon", pick("move", "which", "flourish", "move"), whose=("Clest",), long=None)
def perform(x, who, a, long):
    g.perform(x, who, a["move"], 0)


@action("practice", "Cut the air behind her", "Weapon", num("times", "times", 2, 1, 5), whose=("Clest",), long=None)
def practice(x, who, a, long):
    g.practice(x, who, *(.1 + .5*n for n in range(int(a["times"]))))


@action("upright", "Hold it up to look at", "Weapon", num("up", "how far up", 2, 0, 8), whose=("Clest",), long=None)
def upright(x, who, a, long):
    g.wield(x, who, "upright", int(a["up"]))


@action("threat", "Point it at whoever is in front", "Weapon", whose=("Clest",), long=None)
def threat(x, who, a, long):
    if len(x.s.marks) > 1:
        g.threat(x, who, 0)


@action("kroy", "One of his own", "Special", pick("move", "which", "boast", "kroy"), whose=("Kroy",), long=None)
@action("pine", "One of his own", "Special", pick("move", "which", "toss", "pine"), whose=("Pine",), long=None)
@action("mia", "One of her own", "Special", pick("move", "which", "ward", "mia"), whose=("Mia",), long=None)
def own(x, who, a, long):
    g.action(x, who, a["move"], 0)


# ---------------------------------------------------------------- the stage itself (nobody's)
@action("sound", "Sound", "Stage", pick("name", "which", "home_door", "sound"), num("loud", "how loud", .6, .1, 1., .1), whose=(None,), long=None)
def sound(x, who, a, long):
    pass                                     # (act() makes a cue of it)


@action("dark", "Fade to black", "Stage", whose=(None,), long=1.5)
def dark(x, who, a, long):
    x.s.dark = True


@action("spot", "Light on one of them", "Stage", pick("on", "on", None, "cast"), whose=(None,), long=2.)
def spot(x, who, a, long):
    on = (a["on"] or "").lower()
    if on in x.s.poses:
        x.s.spot = on


@action("wakes", "The bloom lights up", "Bloom", whose=(None,), long=2.)
def wakes(x, who, a, long):
    g.wakes(x, min(1, x.t*2))


@action("swallow", "The bloom takes something", "Bloom", pick("thing", "what", "seed", "small"), pick("on", "from", None, "cast"), pick("then", "then it", "is planted", "roots"),
        whose=(None,), long=None)
def swallow(x, who, a, long):
    whom = (a["on"] or "").lower()
    if whom in x.s.poses:
        g.swallows(x, whom, a["thing"], 0, a["then"] == "is planted")


def flicker(thing, t):
    return "torch lit 2" if thing == "torch lit" and int(t*8) % 2 else thing


def usual(name, who=None, **more):
    """A new one, as the editor adds it."""
    a = ACTIONS[name]
    return {"who": who, "do": name, "at": 0., "word": None, "long": a.long, "keep": 0, **{ask: value for ask, _, _, value in a.asks}, **more}


# ---------------------------------------------------------------- how long, and where
def full(do):
    """With the usual for whatever a hand edit left out."""
    return {**usual(do["do"], do.get("who")), **do}


def when(line, do):
    """The second at which something begins."""
    at = do.get("at") or 0.
    word = do.get("word")
    if word:
        chars, waits, fast = _typed(line.get("text", ""))
        spot = "".join(chars).find(clean(word))
        if spot >= 0:
            at += timeline(waits, fast, SPEED)[0][spot]
    return max(0., at)


def typed(line):
    """Seconds until all of it is said."""
    _, waits, fast = _typed(line.get("text", ""))
    return timeline(waits, fast, SPEED)[1]


TAKES = {"hop": .32, "nod": .34, "no": .36, "cough": .5, "practice": .55}


def lasts(do):
    """About how many seconds something takes that ends by itself."""
    if do.get("long") is not None:
        return do["long"]
    if do["do"] in TAKES:
        return TAKES[do["do"]]*do.get("times", 1) + .1
    if do["do"] in figures.ACTIONS:
        return sum(step.long for step in figures.ACTIONS[do["do"]][do["move"]])
    return {"draw": .9, "stow": .7, "give": 1.4, "throw": .6, "perform": 2., "turn": .1, "sound": .3, "swallow": g.OPEN+.8}.get(do["do"], 0)


class State:
    """What a line begins with."""

    def __init__(self, scene):
        self.place = scene["place"]
        self.at = {c["who"]: c["x"] for c in scene["cast"]}
        self.left = {c["who"]: c.get("left", c["x"] > 0) for c in scene["cast"]}
        self.armed = False
        self.held = []                       # what goes on from the lines before: (it, lines left, seconds it has gone on)
        self.long = 0.                       # seconds of this line
        self.cut = False                     # it begins at another place

    def copy(self):
        new = object.__new__(State)
        new.__dict__.update(self.__dict__, at=dict(self.at), left=dict(self.left), held=list(self.held), cut=False)
        return new


def begins(line, state):
    """At another place, nothing starts before it is there."""
    return CUT/2 + .05 if state.cut else .06


def trips(line, state):
    """[(who, start, end, from, to, pace)] of the walks in a line, in order."""
    out, at, free = [], dict(state.at), {}
    walks = sorted((d for d in map(full, line["do"]) if d["do"] == "walk" and d["who"] in at), key=lambda d: when(line, d))
    for n, d in enumerate(walks):
        who, start = d["who"], max(when(line, d), begins(line, state))
        if who in free and start < free[who][0]:                              # turned around on the way
            _, was, to, pace = free[who]
            gone = abs(to-was) - (free[who][0]-start)*pace
            at[who] = was + math.copysign(gone, to-was)
            for i, trip in enumerate(out):
                if trip[0] == who and trip[2] > start:
                    out[i] = (*trip[:2], start, trip[3], at[who], trip[5])
        end = start + abs(d["to"]-at[who])/d["pace"]
        out.append((who, start, end, at[who], d["to"], d["pace"]))
        free[who] = end, at[who], d["to"], d["pace"]
        at[who] = d["to"]
    return out


def states(scene):
    """What each line begins with, and one more: how it all ends."""
    now, out = State(scene), []
    for n, line in enumerate(scene["lines"]):
        if line.get("place") and n and line["place"] != now.place:
            now.place, now.cut = line["place"], True
        if n and now.cut:
            now.at.update({who: x for who, x in (line.get("stand") or {}).items() if who in now.at})
        out.append(now)
        going = trips(line, now)
        does = [full(d) for d in line["do"]]
        now.long = max([typed(line) + (REST if line.get("text") else 0), .4, *(trip[2] + .2 for trip in going),
                        *(when(line, d) + lasts(d) + (.2 if line.get("text") else 0) for d in does)])
        new = now.copy()
        for d in sorted(does, key=lambda d: when(line, d)):
            who = d["who"]
            if d["do"] == "walk" and who in new.at:
                new.left[who] = (d["to"] < new.at[who]) != (d["face"] == "back") if d["to"] != new.at[who] else new.left[who]
                new.at[who] = d["to"]
            elif d["do"] == "turn" and who in new.left:
                new.left[who] = d["way"] == "left"
            elif d["do"] in ("draw", "perform", "practice", "threat", "stow"):
                new.armed = d["do"] != "stow"
        new.held = [(d, left-1, gone + now.long) for d, left, gone in now.held if left > 1] + \
                   [(d, d["keep"], now.long - when(line, d)) for d in does if d["keep"]]
        now = new
    out.append(now)
    return out


def where(scene, n, t, all_=None):
    """{who: x} at a moment of a line, for the editor. On the stage they walk by themselves."""
    state = (all_ or states(scene))[n]
    at = dict(state.at)
    for who, start, end, a, b, _ in trips(scene["lines"][n], state) if n < len(scene["lines"]) else ():
        if t >= start:
            at[who] = b if t >= end else a + (b-a)*(t-start)/(end-start)
    return at


# ---------------------------------------------------------------- the act
def show(x, d, since, more=0.):
    """One thing somebody does, `since` seconds after it began."""
    how = ACTIONS[d["do"]]
    if since < 0 or d["long"] is not None and not d["keep"] and since > d["long"]:
        return
    who = d["who"] and d["who"].lower()
    if who and who not in x.s.poses:
        return
    t, x.t = x.t, since
    try:
        how.run(x, who, d, None if d["keep"] else d["long"])
    finally:
        x.t = t


def perform_line(x, scene, line, state):
    x.s.set, x.s.walk = state.place, bool(line.get("roll"))
    x.s.haste = {}
    for who, spot_ in state.at.items():
        x.s.marks[who.lower()] = spot_
    left = dict(state.left)
    does = sorted(((when(line, d), n, d) for n, d in enumerate(map(full, line["do"]))), key=lambda each: each[:2])
    going = {who: (to, pace, start) for who, start, _, _, to, pace in trips(line, state) if x.t >= start}
    at = dict(state.at)
    for start, _, d in does:                 # which way they look, after the last thing that says so
        if d["do"] == "walk" and d["who"] in at:
            if x.t >= max(start, begins(line, state)) and d["to"] != at[d["who"]]:
                left[d["who"]] = (d["to"] < at[d["who"]]) != (d["face"] == "back")
            at[d["who"]] = d["to"]
        elif d["do"] == "turn" and x.t >= start and d["who"] in left:
            left[d["who"]] = d["way"] == "left"
    for who, (to, pace, _) in going.items():
        x.s.marks[who.lower()], x.s.haste[who.lower()] = to, pace
    for who, is_left in left.items():
        x.sides[who.lower()] = -1 if is_left else 1
        x.pose(who.lower(), left=is_left)
    n = x.play.line
    for thing in scene.get("things", ()):
        if thing.get("from", 0) <= n and (thing.get("to") is None or n <= thing["to"]):
            (x.s.props if thing.get("front") else x.s.behind).append(prop(thing, x.now))
    if "clest" in x.s.poses and state.armed:
        x.ready()
    elif state.place == "hut" and not any(ACTIONS[d["do"]].kind == "Weapon" for d in line["do"]):
        x.weapon = "Barehanded"              # (their home: she leaves it at the door)
        x.pose("clest", armed=False, hold=None)
    for d, _, gone in state.held:
        show(x, d, x.t + gone)
    for start, _, d in does:
        if d["do"] == "draw" and "clest" in x.s.poses:
            g.take_out(x, "clest", start, d["most"])
        elif d["do"] == "stow" and "clest" in x.s.poses:
            g.put_away(x, "clest", start, d["most"])
        else:
            show(x, d, x.t - start)


BIG = {"fire": ("fire", None), "smoke": ("smoke", 0), "light": ("light", .5)}         # things that aren't a picture


def prop(thing, now=0.):
    name, x, y = thing["thing"], thing["x"], thing["y"]
    if name in BIG:
        kind, more = BIG[name]
        return kind, x, y, more
    return "body" if name.startswith("ori") else "thing", x, y, flicker(name, now)


SWALLOWING = (.1, "home_twinkle", .35), (.9, "home_swish", .45), (g.SHUT, "home_squish", .6), (g.OPEN, "home_pop", .4)      # what it sounds like


def cues(scene):
    out = {}
    for n, line in enumerate(scene["lines"]):
        does = [(d, when(line, d)) for d in map(full, line["do"])]
        found = tuple((None, at, d["name"], d["loud"]) for d, at in does if d["do"] == "sound") + \
            tuple((None, at+after, name, loud) for d, at in does if d["do"] == "swallow" for after, name, loud in SWALLOWING)
        if found:
            out[n] = found
    return out


def act(scene):
    """The stage.Act of a scene. (A copy of it: change the scene, and make a new one.)"""
    each = states(scene)
    lines = tuple(functools.partial(perform_line, scene=scene, line=line, state=state) for line, state in zip(scene["lines"], each))
    sets = tuple(dict.fromkeys([scene["place"], *(line["place"] for line in scene["lines"] if line.get("place"))]))
    return stage.Act(lines, cues(scene), sets, cast={c["who"].lower(): c["x"] for c in scene["cast"]}, patch=scene.get("patch"))


def looks(scene):
    return {n: dict(line["looks"]) for n, line in enumerate(scene["lines"]) if line.get("looks")}


def beats(scene):
    """{line: seconds} of the lines without words: the next one comes by itself."""
    return {n: state.long for n, (line, state) in enumerate(zip(scene["lines"], states(scene))) if not line.get("text")}


def faces(people):
    """Made people blink and talk if their picture is one of those that can."""
    import icons
    own = {art: who.lower() for who, art in icons.PEOPLE_ART.items() if who.lower() in home.FACES and who not in people}
    own.update({name: name for name in ("clest", "pine", "kroy", "mia", "wren")})
    for name, how in people.items():
        like, name = own.get(how.get("art")), name.lower()
        if like and name not in home.FACES:
            home.FACES += (name,)
            for table in (home.MOUTHS, home.HANDLESS, home.UNARMED):
                if like in table:
                    table[name] = table[like]


BEATS = {}                                   # acting -> beats() of it (cutscenes.py asks)


def register(acts, data=None):
    """Put every made scene among the acts. Returns what couldn't be: [(its name, why)]."""
    from quests import made
    data, wrong = data or made.read(), []
    faces(data["people"])
    for id, scene in data["scenes"].items():
        try:
            key = made.key(id)
            if scene["lines"]:
                acts[key], spoken.WORDS[key], BEATS[key] = act(scene), looks(scene), beats(scene)
        except Exception as e:
            wrong.append((scene.get("name"), str(e) or repr(e)))
    return wrong
