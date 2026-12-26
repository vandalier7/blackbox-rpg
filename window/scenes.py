"""The animations of Clest and Pine in the Lotus home, one function each. What
there is, where it is played and whether it is played at all: catalogue.py.

Each is a function of the seconds since it began that returns her pose, his
pose and what is between them: [(kind, x, y, more)], in art pixels from the
middle of the thing's first tile (home.py's prop() draws them; kinds in BEHIND
of together.py lie behind the two). All of them begin and end with both just
sitting there. On the couch and the stool they also get whether the two have
swapped places. The ones for somebody alone return one pose.

No arms, ever: a hand floats. homesounds.py makes the sounds from all this by
itself. To add one: write it here and give it a line in the catalogue.
"""
import math
from collections import namedtuple

from . import attacks

# How somebody looks. eyes: True, False (closed) or "tight" (>_<); lean: pixels
# to their front, or back; mouth: open; left: where they look, None: as they
# sat down; up: pixels off the seat; stand: on their feet; dip: the head is
# pushed down a little; dx, dy: how far from their place, in art pixels; armed:
# she has her weapon in her hand; away: how many of their hands float somewhere
# (Together counts the "hand" props, whose `more` says whose they are); sunk:
# rows of them under water; thin: quarters of their width, while they turn.
# act: Clest does something with what she has equipped, all of her (moves.perform,
# attacks.swinging); hold: only how she holds it, the rest of her as above (moves.hold).
# shape: a pose of figures.py (Kroy, Pine, Mia), then act is (its Steps, seconds into them).
# A pose of None: nobody poses them.
Pose = namedtuple("Pose", "legs eyes lean mouth blush left up stand dip dx dy armed away sunk thin act hold shape",
                  defaults=(False, True, 0, False, False, None, 0, False, False, 0, 0, False, 0, 0, 4, None, None, None))


def mirrored(kind, x, y, more):
    if kind == "slash":                      # (it has a way it points)
        more = (-more[0], *more[1:])
    elif kind == "arc":
        more = (more[0], -more[1], *more[2:])
    elif kind == "whoosh":
        more = -more
    return kind, -x, y, more


def ease(t, start, length):
    k = min(1, max(0, (t-start)/length))
    return k*k*(3-2*k)


# ---------------------------------------------------------------- what happens
def during(t, *spans):
    return any(a < t < b for a, b in spans)


def talk(t, *spans):
    """A mouth that goes open and shut."""
    return during(t, *spans) and bool(int(t*7) % 2)


def fly(t, start, length, p, q, high):
    """Where something is that goes from p to q in an arc."""
    k = min(1, max(0, (t-start)/length))
    return p[0] + (q[0]-p[0])*k, p[1] + (q[1]-p[1])*k - high*math.sin(math.pi*k)


CREAM, ROSE = "cream", "rose"                # the couch's two pillows, and where they lie
PILLOWS = {CREAM: (-13, -8), ROSE: (-1, -11)}
LYING = [("pillow behind", *spot, color) for color, spot in PILLOWS.items()]


def think(t, start, end, x, y):
    """The dots of somebody who has nothing to say to that."""
    return [("bubble", x, y, "."*min(3, 1+int((t-start)*3)))] if start < t < end else []


def nap(t, swapped):
    """Whoever sits in front falls asleep on the other one's shoulder. It
    lasts for as long as nobody makes them get up."""
    lean = round((4 if swapped else 3)*ease(t, 2.3, .9))
    sleeper = Pose(True, t < 1 or 1.4 < t < 2, lean)
    zzz = [("zzz", -4, -22, t-3.4)] if t > 3.4 else []
    if not swapped:                          # he keeps still, and drops off too in the end
        return sleeper, Pose(True, not (5.2 < t < 5.4 or t > 6.6), left=t > 3.8), LYING + zzz
    hers = Pose(True, t < 6, round(2*ease(t, 7.6, .9)), blush=3 < t < 9.5, left=t > 3.6, up=int(during(t, (2.95, 3.1))))
    if during(t, (3, 4)):                    # she didn't see that coming
        zzz.append(("bubble", 7, -28, "!"))
    if during(t, (5.6, 7.6)):
        zzz.append(("heart", 6, -25, t-5.6))
    return hers, sleeper, LYING + zzz


# the two sides of the couch: its pillow, over the head, in the face, in the
# lap, and where thoughts go
Side = namedtuple("Side", "pillow up face lap thought")
FRONT, REAR = Side(CREAM, (-9, -17), (-5, -7), (-8, 0), (-9, -23)), Side(ROSE, (4, -23), (0, -13), (1, -5), (6, -29))


def pillows(t, swapped):
    """She starts it. He finishes it."""
    her, him = (REAR, FRONT) if swapped else (FRONT, REAR)
    lying, out = dict(PILLOWS), []

    def thrown(own, at, start, up, throw, back):
        """One pillow: taken, thrown, in a lap, and back where it was."""
        if not start < t < back+.4:
            return
        home = lying.pop(own.pillow)
        if t < throw:
            spot = fly(t, start, up, home, own.up, 0)
        elif t < throw+.25:
            spot = fly(t, throw, .25, own.up, at.face, 2)
        elif t < back:
            spot = fly(t, throw+.45, .3, at.face, at.lap, 0)
        else:
            spot = fly(t, back, .4, at.lap, home, 5)
        out.append(("pillow", *spot, own.pillow))
        if 0 < t-throw-.25 < 1.6:
            out.extend(("feather", *at.face, (t-throw-.25, i)) for i in range(7))
    thrown(her, him, .5, .35, 1.3, 6.5)
    thrown(him, her, 3.9, .3, 4.6, 6.7)
    laugh, hit = during(t, (1.8, 3.6), (5.6, 6.6)), during(t, (4.85, 5.5))
    hers = Pose(True, "tight" if hit else not laugh, -3 if during(t, (4.85, 5.2)) else -1 if during(t, (.7, 1.3)) else 0,
                talk(t, (1.8, 3.6), (5.6, 6.6)), left=swapped and during(t, (.4, 7)), up=int(laugh and int(t*6) % 2))
    his = Pose(True, "tight" if during(t, (1.55, 2.1)) else not during(t, (5.7, 6.5)),
               -3 if during(t, (1.55, 1.9)) else -1 if during(t, (4.1, 4.6)) else 0, left=not swapped and during(t, (.9, 7)))
    return hers, his, [("pillow behind", *spot, color) for color, spot in lying.items()] + out + think(t, 2.3, 3.7, *him.thought)


def bounce(t, swapped):
    """She bounces. He is bounced, and then has a go himself."""
    her, him = (REAR, FRONT) if swapped else (FRONT, REAR)

    def hop(start, end, beat, high):
        return high*abs(math.sin(math.pi*(t-start)/beat)) if start < t < end else 0
    up = hop(.5, 4.35, .55, 8)
    jolt = during(t, (1, 4.6)) and (t-.5) % .55 < .15
    his_hop = hop(5.4, 5.95, .55, 7)
    hers = Pose(True, not (during(t, (.5, 4.35)) and up > 4 or during(t, (6.1, 7.4))), mouth=up > 3 or talk(t, (6.1, 7.4)),
                left=swapped and during(t, (4.6, 7.4)), up=round(up) + (2 if during(t, (5.95, 6.08)) else 0))
    his = Pose(True, "tight" if jolt else True, up=2 if jolt else round(his_hop), left=not swapped and during(t, (1.7, 5)))
    out = LYING + think(t, 2.2, 4, him.thought[0], him.thought[1]-2)
    if during(t, (6.1, 7.6)):
        out.append(("heart", her.thought[0], her.thought[1]+5, t-6.1))
    return hers, his, out


HERS, HIS = (-13, -4), (13, -4)              # their mouths, at the table


def plates(t, end, hers, his, slide=0.):
    """Two leaves with toasted radishes; they come and go with the meal."""
    shown = during(t, (.2, end))
    return [("plate", -5, 3, hers), ("plate", 6 - 5*slide, 3 + 2*slide, his)] if shown else []


def bites(t, *each):
    """(when, from where, to whose mouth)"""
    return [("bun", *fly(t, at, .4, spot, mouth, 5), None) for at, spot, mouth in each if at < t < at+.4]


def steal(t):
    """She takes one of his, and he gives her the rest."""
    slide = ease(t, 7.6, .9)
    each = ((.9, (-5, 2), HERS), (1.7, (6, 2), HIS), (2.8, (-5, 2), HERS), (4.4, (6, 2), HERS),
            (9.6, (1, 4), HERS))
    hers = Pose(False, not during(t, (9.9, 11.4)), 3 if during(t, (4.2, 4.8)) else 0,
                talk(t, (1.3, 2.2), (3.2, 4), (4.8, 6.4), (10, 11.2)))
    his = Pose(False, not during(t, (8.7, 9.6)), mouth=talk(t, (2.1, 3.2)))
    out = plates(t, 11.9, 3 - (t > .9) - (t > 2.8), 3 - (t > 1.7) - (t > 4.4) - (t > 9.6), slide) + bites(t, *each)
    if during(t, (5.1, 7.2)):
        out.append(("bubble", 14, -19, "."*min(3, 1+int((t-5.1)*3))))
    if during(t, (8.6, 10.4)):
        out.append(("heart", -14, -17, t-8.6))
    return hers, his, out


def soup(t):
    """She can't wait until it has cooled down. He has water ready."""
    out, burnt = [], during(t, (1.8, 5.5))
    if during(t, (.2, 8.9)):
        up = ease(t, 1.1, .3) - ease(t, 1.9, .15)            # the bowls, to the mouth and back
        sip = ease(t, 7, .4) - ease(t, 8, .4)
        drink = ease(t, 5.2, .3) - ease(t, 6.4, .3)
        out += [("bowl", -5 - 6*up, 3 - 5*up, t), ("bowl", 6 + 5*sip, 3 - 5*sip, t)]
        if t > 4.3:                          # the water goes over to her
            x = 9 - 9*ease(t, 4.4, .6)
            out.append(("cup", x - 11*drink, 7 - 9*drink, None))
    if burnt:
        out += [("puff", -8, -4, (t-1.8, i)) for i in range(4)]
    hers = Pose(False, "tight" if burnt else not during(t, (5.5, 7.6)), int(burnt and int(t*12) % 2), burnt and bool(int(t*5) % 3),
                burnt, up=int(during(t, (1.8, 1.95), (2.1, 2.25), (2.4, 2.55))))
    his = Pose(False, not during(t, (7.2, 8.4)), mouth=during(t, (.7, 1.5)))
    if during(t, (.7, 1.6)):                 # he blows on his
        out += [("puff", 9, -1, (t-.7, i)) for i in range(2)]
    if during(t, (2.6, 4.1)):
        out.append(("bubble", 14, -19, "."*min(3, 1+int((t-2.6)*3))))
    if during(t, (6.6, 7.6)):
        out.append(("heart", -14, -17, t-6.6))
    return hers, his, out


def feed(t):
    """She holds one out to him."""
    out = plates(t, 8, 3 - (t > .8), 3)
    hold = ease(t, .8, .3) + ease(t, 1.3, .5)
    if during(t, (.8, 3.6)):
        x, y = (-5 - 4*hold, 2 - 4*hold) if hold < 1 else (-9 + 16*(hold-1), -2)
        out += [("hand", x-2, y+1, "clest"), ("bun", x, y, None)]
    elif during(t, (3.6, 4)):
        out.append(("hand", 5 - 16*ease(t, 3.6, .4), -1, "clest"))
    if during(t, (2, 3)):
        out.append(("bubble", 14, -19, "?"))
    if during(t, (4.2, 5.9)):
        out.append(("heart", -14, -17, t-4.2))
    hers = Pose(False, not during(t, (4, 5.8)), round(2*(ease(t, 1.3, .5) - ease(t, 3.7, .4))), talk(t, (4.1, 5.2)))
    his = Pose(False, not during(t, (3.3, 4.2)), round(3*(ease(t, 3.1, .3) - ease(t, 3.8, .3))),
               during(t, (3.1, 3.5)) or talk(t, (4, 5.4)), during(t, (2.4, 7.6)), left=False if during(t, (5.4, 7.4)) else None)
    return hers, his, out


def race(t):
    """A pile in the middle, and one of them wins."""
    grabs = [(.8 + i*.42, i) for i in range(8)]              # she, he, she, he...
    left = 9 - sum(t > at for at, _ in grabs) - (t > 5.9)
    out = [("pile", 0, 3, max(0, left))] if during(t, (.2, 8.6)) else []
    out += bites(t, *((at, (0, 1), HIS if i % 2 else HERS) for at, i in grabs), (5.9, (0, 1), HERS))
    stare = during(t, (4.5, 5.9))
    if stare:
        out += [("hand", -5, 1, "clest"), ("hand", 4, 1, "pine")]
    if during(t, (4.7, 5.6)):
        out += [("bubble", -14, -19, "!"), ("bubble", 14, -19, "!")]
    if during(t, (6.9, 8.4)):
        out.append(("bubble", 14, -19, "."*min(3, 1+int((t-6.9)*3))))
    won = during(t, (6.4, 8.2))
    hers = Pose(False, not won, 2 if stare else 0, talk(t, (1.1, 4.4)) or won and t % .4 < .25, up=round(3*abs(math.sin((t-6.4)*math.pi/.36))) if won else 0)
    his = Pose(False, not during(t, (7.2, 7.9)), 2 if stare else 0, talk(t, (1.5, 4.5)))
    return hers, his, out


# ---- face to face: she stands 8 pixels to the left, he 8 to the right of the
# middle, their feet at 0 and their mouths at -6
HER, HIM = (-9, -23), (9, -23)               # where what they say goes


def upright(**how):
    return Pose(stand=True, **how)


def says(t, *each):
    """(start, end, who, what)"""
    return [("bubble", *who, what) for start, end, who, what in each if start < t < end]


def pat(t):
    """She grumbles. It doesn't last. When he stops, she wants more."""
    reach = ease(t, 2, .35) - ease(t, 6.2, .3) + ease(t, 7.6, .3) - ease(t, 10, .3)
    patting = during(t, (2.35, 6.2), (7.9, 10))
    down = patting and (t*2.6) % 1 < .45
    hers = upright(eyes="tight" if during(t, (2.35, 3)) else not patting, mouth=talk(t, (.5, 1.8)), blush=during(t, (2.6, 10.6)),
                   dip=down, lean=round(3*(ease(t, 7, .3) - ease(t, 7.8, .3))))
    out = says(t, (.5, 1.9, HER, "angry"), (6.6, 7.2, HER, "?"))
    if reach > .05:
        out.append(("hand", -1 - 6*reach, -6 - (9 if not down else 8)*reach, "pine"))
    for start in (3.4, 5, 8.4):
        if during(t, (start, start+1.5)):
            out.append(("heart", -13 + start % 3, -18, t-start))
    return hers, upright(eyes=not during(t, (4, 5.4), (8.6, 9.6))), out


def ruffle(t):
    """She wants to pat him too, and has to jump. He bends down."""
    jump = round(6*abs(math.sin(math.pi*(t-.7)/.45))) if during(t, (.7, 2.05)) else 0
    bend = ease(t, 2.5, .4) - ease(t, 5.6, .3)
    rub = during(t, (3.1, 5.4))
    hers = upright(eyes=not during(t, (3.4, 5.2), (6, 7.6)), mouth=talk(t, (3.4, 5.2), (6, 7.6)), up=jump)
    his = upright(eyes="tight" if rub and t < 3.7 else not during(t, (2.6, 5.5)), blush=during(t, (3.2, 7.8)),
                  lean=round(3*bend), dip=bend > .5)
    out = []
    if jump:
        out.append(("hand", 0, -12-jump, "clest"))
    elif during(t, (2.8, 5.6)):
        k = ease(t, 2.8, .3) - ease(t, 5.3, .3)
        out.append(("hand", -1 + 5*k + (round(1.6*math.sin(t*17)) if rub else 0), -6 - 8*k, "clest"))
    if t > 3.7 and t < 8:                    # his hair will never be the same
        out.append(("tuft", 8 - 3*bend, -15 + (bend > .5), None))
    return hers, his, out + think(t, 6, 7.6, *HIM)


def chat(t):
    """She talks about food. He has another subject. She talks about food."""
    joy = round(4*abs(math.sin(math.pi*(t-8.3)/.36))) if during(t, (8.3, 9.74)) else 0
    firm = round(3*abs(math.sin(math.pi*(t-5.7)/.25))) if during(t, (5.7, 6.2)) else 0
    hers = upright(eyes=not during(t, (8.3, 10)), mouth=talk(t, (.5, 1.9), (5.7, 6.9)) or joy > 1, up=joy or firm,
                   lean=2 if during(t, (5.7, 6.9)) else 0)
    his = upright(eyes=not during(t, (7.1, 7.7)), mouth=talk(t, (3.6, 4.8), (7.7, 8.2)), dip=during(t, (7.2, 7.5)))
    out = says(t, (.5, 1.9, HER, "radish"), (3.6, 5.1, HIM, "flower"), (5.7, 7, HER, "radish"), (7.7, 9.8, HIM, "radish"))
    if during(t, (8.4, 10)):
        out.append(("heart", -12, -21, t-8.4))
    return hers, his, out + think(t, 2.2, 3.3, *HIM)


def brag(t):
    """What she did to that thing out there, with her bare hands. (At home she has no weapon.)"""
    proud = during(t, (4.2, 7.8))
    hers = upright(eyes=not proud, mouth=talk(t, (.5, 1.8), (4.2, 5.2)),
                   lean=-2 if proud else 0,
                   left=during(t, (1.8, 3.8)), dx=-5*(ease(t, 1.8, .2) - ease(t, 3.8, .3)))
    his = upright(eyes=not during(t, (5.5, 7.2)), mouth=during(t, (2, 3.7)))
    out = says(t, (.5, 1.8, HER, "beast"), (4.2, 5.4, HER, "skull"))
    fists = "Barehanded"                     # punches, as many as there is time for
    punching, hits = attacks.swings(fists, 2.1, max(1, int(1.95//attacks.length(attacks.of(fists)))))
    hers = hers._replace(act=attacks.swinging(fists, t, punching))
    out += [("whoosh", -17, -5, 1) for hit in hits if hit < t < hit+.12]
    if during(t, (5.4, 7.3)):                # he claps
        gap = 1 if (t*4) % 1 < .5 else 4
        out += [("hand", 6-gap, -3, "pine"), ("hand", 6+gap, -3, "pine")]
        if gap == 1:
            out += [("spark", 1, -3+i, None) for i in (-3, 0, 3)]
    if proud:
        out += [("spark", x, y, None) for i, (x, y) in enumerate(((-19, -14), (-1, -18), (-17, -5))) if int(t*4+i) % 3 == 0]
    return hers, his, out


def tease(t):
    """Poke. Poke. Poke. He turns away, but she has legs."""
    round_ = ease(t, 3.5, .9) - ease(t, 8, .9)           # around him, behind his back
    side = during(t, (4.1, 8.5))
    pokes = (.9, 1.3, 1.7, 4.8, 5.2)
    poke = next((at for at in pokes if at < t < at+.18), None)
    flick = during(t, (5.9, 6.2))
    pout = during(t, (6, 7.7))
    walks = during(t, (3.5, 4.4), (8, 8.9))
    hers = upright(eyes="tight" if during(t, (5.95, 6.7)) else not during(t, (2.2, 3.1)), left=side, blush=pout,
                   dx=34*round_ + (3*ease(t, 5.95, .1)*(1-ease(t, 7, .5))), dy=-11*math.sin(math.pi*round_),
                   up=round(2*abs(math.sin(t*13))) if walks else 0, mouth=talk(t, (2.2, 3.1)))
    his = upright(left=not during(t, (3.1, 8.6)), dx=(1 if t < 3 else -1) if poke else 0, eyes=not (poke or during(t, (6.4, 7.6))))
    out = []
    if poke:
        out.append(("hand", 1 if t < 3 else 16, -7, "clest"))
    if flick:
        out += [("hand", 18, -10, "pine")] + [("spark", 19+i, -13+j, None) for i, j in ((0, -2), (3, 0), (-2, 1))]
    out += says(t, (6.3, 7.6, (26, -23), "angry"))
    return hers, his, out + think(t, 1.9, 3, *HIM)


# ---- a word or two, after a call
def hello(t):
    """Hi. Hi! All good? All good."""
    hop_ = round(3*abs(math.sin(math.pi*(t-.2)/.35))) if during(t, (.2, .9)) else 0
    hers = upright(eyes=not during(t, (2.8, 4)), mouth=talk(t, (.2, 1.4), (2.7, 3.6)), up=hop_, blush=t > 2.8)
    his = upright(mouth=talk(t, (1.5, 2.5)), eyes=not during(t, (3, 4)), dip=during(t, (3, 3.2), (3.4, 3.6)))
    out = says(t, (1.5, 2.6, HIM, "?"), (2.7, 4, HER, "smile"))
    if during(t, (.2, 1.5)):
        out.append(("hand", -16 + round(2*math.sin(t*15)), -12, "clest"))
    if during(t, (.6, 1.7)):
        out.append(("hand", 16 + round(1.6*math.sin(t*11)), -10, "pine"))
    return hers, his, out


def high_five(t):
    """Up high!"""
    clap = 1.5
    reach = ease(t, .9, .25) - .55*ease(t, 1.15, .15) + .55*ease(t, 1.35, .15) - ease(t, 2.1, .4)
    joy = during(t, (1.5, 3.6))
    jump = round(6*math.sin(math.pi*(t-1.3)/.4)) if during(t, (1.3, 1.7)) else 0
    hers = upright(eyes=not joy, mouth=talk(t, (.2, .9)) or joy, up=jump, lean=2 if during(t, (1.35, 1.9)) else 0, blush=joy)
    his = upright(eyes=not during(t, (1.5, 2.8)), mouth=during(t, (1.5, 2.2)), up=jump//2, lean=2 if during(t, (1.35, 1.9)) else 0)
    out = says(t, (.2, .9, HER, "!"))
    if reach > .03:
        out += [("hand", -7 + 5*reach, -5 - 9*reach, "clest"), ("hand", 7 - 5*reach, -5 - 9*reach, "pine")]
    if during(t, (clap, clap+.4)):
        far = 3 + (t-clap)*22
        out += [("spark", round(far*math.cos(n*.785)), -14 + round(far*math.sin(n*.785)), None) for n in range(8)]
    if during(t, (2.2, 3.6)):
        out.append(("heart", -12, -20, t-2.2))
    return hers, his, out


def news(t):
    """There was this THING. It fell over a root."""
    laugh = during(t, (3, 4.8))
    shake = int(laugh and t % .26 < .13)
    hers = upright(eyes=not laugh, mouth=talk(t, (.2, 1.4), (2, 2.9)) or laugh, lean=2 if during(t, (.2, 1.4)) else 0, up=shake)
    his = upright(eyes="tight" if during(t, (1.4, 2)) else not laugh, lean=-2 if during(t, (1.4, 2)) else 0,
                  mouth=during(t, (1.4, 1.8)) or laugh and not shake, up=int(during(t, (1.4, 1.55))), dip=bool(shake))
    return hers, his, says(t, (.2, 1.5, HER, "beast"), (1.4, 2.1, HIM, "!"), (2, 3.1, HER, "dizzy beast"), (3.4, 4.7, HIM, "smile"))


def gift(t):
    """He found this. It is nothing. It just looked like her."""
    hold = ease(t, .5, .3) - ease(t, 2.1, .3)
    taken = t > 1.7
    glad = during(t, (1.9, 5))
    hers = upright(eyes=not during(t, (2.3, 4.4)), mouth=during(t, (1, 1.6)), blush=t > 1.2, up=round(3*abs(math.sin(math.pi*(t-2.4)/.36))) if during(t, (2.4, 3.48)) else 0)
    his = upright(left=not during(t, (2.4, 4.2)), blush=t > .8, mouth=talk(t, (.6, 1.4)), eyes=not during(t, (4.2, 4.8)))
    out = []
    if hold > .03:
        out.append(("hand", 6 - 5*hold, -5 - 2*hold, "pine"))
    if not taken and hold > .03:
        out.append(("picture", 5 - 6*hold, -10 - 2*hold, "flower"))
    if taken:                                # it goes on her hat
        k = ease(t, 1.7, .5)
        x, y = -1 - 4*k, -12 - 5*k
        out.append(("picture", x, y - hers.up, "flower"))
        if k < 1:
            out.append(("hand", x-1, y+4, "clest"))
    if glad and t < 3.6:
        out.append(("heart", -15, -20, t-2.2 if t > 2.2 else 0))
    return hers, his, out + think(t, 2.6, 4, *HIM)


def whisper(t):
    """Nobody will ever know what she said."""
    near = ease(t, 1.4, .3) - ease(t, 3.8, .3)
    hot = during(t, (3.1, 7.8))
    hers = upright(left=during(t, (.4, .9)), dx=4*near, up=round(2*near), lean=round(3*near), mouth=talk(t, (1.8, 3.7), (4.4, 6.6)),
                   eyes=not during(t, (4.4, 6.6)))
    his = upright(blush=hot, eyes="tight" if during(t, (3.9, 4.9)) else True, left=not during(t, (4.9, 7.5)),
                  up=int(during(t, (3.8, 3.95))))
    out = [("hand", 1, -8, "clest")] if during(t, (1.7, 3.8)) else []
    if during(t, (1.8, 3.7)):
        out += [("spark", 3 + i, -17 - (int(t*6)+i) % 3, None) for i in (0, 3, 6)]
    if during(t, (3.9, 6.4)):
        out += [("puff", 9 + side, -15, (t-3.9, i)) for side in (-2, 2) for i in range(2)]
    return hers, his, out + says(t, (3.9, 4.9, HIM, "!")) + think(t, 6.4, 7.6, *HIM)


def heartlight(t):
    """The light she once offered him."""
    raised = ease(t, 1, .5) - ease(t, 9, .4)
    his_hand = ease(t, 4, .7) - ease(t, 8.8, .4)
    size = ease(t, 1.6, .8)*(1 + .9*ease(t, 4.8, .5)) * (1 - ease(t, 8.6, .6))
    hers = upright(blush=during(t, (4.8, 9.6)), eyes=not during(t, (5.6, 8.2)), lean=round(2*(ease(t, 6, .5) - ease(t, 8.4, .4))))
    his = upright(blush=during(t, (4.8, 9.6)), eyes=not during(t, (5.9, 8.2)), mouth=during(t, (2, 2.9)),
                  lean=round(2*(ease(t, 6, .5) - ease(t, 8.4, .4))))
    out = []
    if raised > .05:
        out.append(("hand", -3 + 2*raised, -4 - 3*raised, "clest"))
    if his_hand > .05:
        out.append(("hand", 4 - 2*his_hand, -4 - 3*his_hand, "pine"))
    if size > .02:
        out.append(("light", 0, -9, size))
    if during(t, (4.9, 8.6)):                # it rises around them
        out += [("mote", 0, -9, (t-4.9, i)) for i in range(14)]
    return hers, his, out


# ---- the bath: her head is over (-12, -9), his over (0, -9); that is how high
# the water is
SHE, HE = (-12, -3), (0, -9)


def water(t, there):
    return [("steam", -6, -10, t)] + [("ring", *at, t) for who, at in (("clest", SHE), ("pine", HE)) if who in there]


def bathing(**how):
    how.setdefault("sunk", 4)
    return Pose(**how)


def soak(t):
    """A leaf on each head, and nothing to do. She goes under a little."""
    down = round(5*(ease(t, 4.2, 2.6) - ease(t, 8, .12)))
    hop_ = round(5*math.sin(math.pi*(t-8)/.4)) if during(t, (8, 8.4)) else 0
    hum = during(t, (.8, 4))
    hers = bathing(eyes="tight" if during(t, (8, 8.7)) else during(t, (8.7, 10)), mouth=talk(t, (1, 3.6), (8, 8.6)), blush=True, sunk=4+down-hop_,
                   lean=round(1.4*math.sin(t*3)) if hum else 0)
    his = bathing(eyes=during(t, (7, 9.6)), blush=t > 2, lean=-1 if t < 7 else 0)
    out = [("leaf", HE[0], HE[1]-9, None)]
    if t < 8:
        out.append(("leaf", SHE[0] + hers.lean, SHE[1]-9+down, None))
    else:                                    # it lands on the water
        out.append(("leaf", *fly(t, 8, .7, (SHE[0], SHE[1]-10), (SHE[0]+12, SHE[1]+1), 14), None))
    if hum:
        out += [("note", SHE[0]-9+7*(n % 2), SHE[1]-15, (t-.8-n*.8, n)) for n in range(4) if 0 < t-.8-n*.8 < 1.6]
    if during(t, (6, 8)):                    # blub
        out += [("suds", SHE[0]+2, SHE[1]-1, ((t*1.3+n*.5) % 1.5, n)) for n in range(3)]
    if during(t, (8, 8.7)):
        out.append(("splash", *SHE, (t-8, 2)))
    return hers, his, out + says(t, (8.1, 9, (SHE[0], SHE[1]-24), "!")) + think(t, 7, 8, HE[0]+9, HE[1]-19)


def splashes(t):
    """She starts it, again. He has the longer patience, and the bigger wave."""
    hits = (.9, 1.7, 2.5)
    hit = next((at for at in hits if at < t < at+.3), None)
    wet = any(at+.35 < t < at+.8 for at in hits)
    wave = during(t, (5.1, 5.5))
    drenched = during(t, (5.6, 6.5))
    laugh = during(t, (2.9, 4.4), (7, 9))
    hers = bathing(eyes="tight" if drenched else not laugh, mouth=talk(t, (2.9, 4.4), (7, 9)) or hit is not None, lean=2 if hit else -2 if drenched else 0,
                   sunk=4-int(bool(hit)) - int(laugh and t % .3 < .15), blush=t > 7)
    his = bathing(eyes="tight" if wet else not during(t, (4.4, 5.1), (7.4, 9)), lean=-2 if wet else 3 if wave else 0,
                  sunk=1 if wave else 8 if during(t, (4.6, 5.1)) else 4, mouth=talk(t, (7.4, 8.8)))
    out = []
    for at in hits:
        if during(t, (at-.2, at+.25)):       # her hand goes over the water
            out.append(("hand", SHE[0]+7+4*ease(t, at, .15), SHE[1]-1-4*math.sin(ease(t, at-.2, .4)*math.pi), "clest"))
        if during(t, (at, at+.9)):
            out.append(("arc", SHE[0]+9, SHE[1]-3, (t-at, 9, 3, 16)))
        if during(t, (at+.45, at+1.1)):
            out.append(("splash", HE[0], HE[1]-6, (t-at-.45, 0)))
    if during(t, (5, 5.6)):
        k = ease(t, 5, .3)
        out += [("hand", HE[0]-7-3*k, HE[1]+1-3*k, "pine"), ("hand", HE[0]-5-3*k, HE[1]+3-3*k, "pine")]
    for late in (0, .12, .24):
        if during(t, (5.15+late, 6.1+late)):
            out.append(("arc", HE[0]-7, HE[1]-1, (t-5.15-late, -9, 4+late*20, 26)))
    if during(t, (5.55, 6.3)):
        out.append(("splash", SHE[0], SHE[1]-8, (t-5.55, 3)))
    if t > 5.8:                              # and a leaf is on her head now
        out.append(("leaf", SHE[0] + hers.lean, SHE[1]-9 + int(laugh and t % .3 < .15)*-1, None))
    return hers, his, out + think(t, 3.4, 4.5, HE[0]+9, HE[1]-19) + ([("heart", SHE[0]-3, SHE[1]-20, t-7.6)] if during(t, (7.6, 9)) else [])


def wash(t):
    """He washes her hair. She sees to it that he gets some of that."""
    rub = during(t, (1, 5.2))
    much = min(11, int(max(0, t-1)*2.4)) if t < 6.9 else 0
    hers = bathing(eyes=not (rub or during(t, (5.2, 5.6))), blush=t > 1.6, lean=round(1.3*math.sin(t*9)) if rub else 0, mouth=talk(t, (7.4, 9)),
                   sunk=9 if during(t, (6.7, 7)) else 4)
    his = bathing(eyes=not during(t, (8.6, 9.6)) and ("tight" if during(t, (7.3, 7.7)) else True), mouth=during(t, (1.4, 2)), lean=1 if rub else 0,
                  blush=t > 7.6)
    out = []
    if much:
        out.append(("foam", SHE[0] + hers.lean, SHE[1]-8, much))
    if rub:
        w = t*13
        out += [("hand", SHE[0]+5+2*math.sin(w), SHE[1]-10+math.cos(w), "pine"), ("hand", SHE[0]-5-2*math.sin(w), SHE[1]-10-math.cos(w), "pine")]
        out += [("suds", SHE[0], SHE[1]-13, ((t*.8+n*.43) % 1.8, n)) for n in range(4) if t > 2+n*.4]
    if during(t, (6.7, 7.4)):                # under water, and it is gone...
        out.append(("splash", *SHE, (t-6.7, 1)))
    if during(t, (7, 7.35)):                 # ...to him
        x, y = fly(t, 7, .3, (SHE[0]+5, SHE[1]-4), (HE[0]-3, HE[1]-3), 5)
        out += [("hand", x-3, y+1, "clest"), ("foam", x, y, 3)]
    if t > 7.35:                             # a fine beard
        out.append(("foam", HE[0]-1, HE[1], 3))
    return hers, his, out + think(t, 7.8, 8.8, HE[0]+9, HE[1]-19) + ([("heart", SHE[0]-3, SHE[1]-20, t-3)] if during(t, (3, 4.4)) else [])


# ---- the stool: who sits is over (0, -7), the other one stands at (19, 0)
def stooled(low=0, turn=0):
    return [("stool", 0, 0, (round(low), turn % 8))]


def spin(t, swapped):
    """Round and round. Once more. Oh no."""
    def way(at):                             # how often she has gone around
        return 5.5*ease(at, .6, 3.4) + 1.5*max(0, min(1, (at-1)/2.2))
    turn = way(t) + (1.5*ease(t, 7.4, .6))
    going = during(t, (.6, 4), (7.4, 8))
    c = math.cos(2*math.pi*turn)
    dizzy = during(t, (4, 7.2))
    wob = math.sin(t*4.5)
    hers = Pose(thin=max(2, math.ceil(abs(c)*4)) if going else 4, left=c < 0 if going else False,
                eyes="tight" if dizzy and t < 5 or during(t, (2.6, 4), (8, 9)) else not during(t, (1.2, 2.6)), mouth=during(t, (.8, 3.6)) or talk(t, (5.6, 6.6)),
                lean=round(3*wob) if dizzy else 0, dx=round(2*wob) if dizzy else 0, blush=dizzy)
    catch = during(t, (8, 9.6))              # and there she goes
    if catch:
        hers = hers._replace(lean=4, dx=4)
    his = upright(eyes=not during(t, (6.2, 6.8)), dx=-3 if catch else 0, mouth=during(t, (3, 3.9)), blush=catch)
    out = stooled(1 if going else 0, int(turn*8))
    if dizzy or catch:
        out.append(("dizzy", hers.lean + hers.dx, -27, t))
    if going and t < 4 and t > 1.6:
        out += [("whoosh", -14, -14, -1), ("whoosh", 9, -12, 1)]
    if catch:
        out.append(("hand", 11, -14, "pine"))
    if during(t, (8.4, 9.6)):
        out.append(("heart", 14, -27, t-8.4))
    return hers, his, out + think(t, 4.6, 6, 24, -24) + says(t, (6.7, 7.4, (-9, -31), "!"))


def tall(t, swapped):
    """For once she is the taller one."""
    up = ease(t, .5, .25)
    sink = 5*ease(t, 6.2, 2)
    high_ = round(5*math.sin(math.pi*(t-.5)/.35)) if during(t, (.5, .85)) else 0
    pats = during(t, (3, 5.6))
    down = pats and (t*2.6) % 1 < .45
    stands = during(t, (.5, 9.2))
    proud = during(t, (1, 2.4))
    hers = Pose(stand=stands, up=high_ - round(sink if t < 9.2 else sink*(1-ease(t, 9.2, .3))), eyes=not (proud or pats), mouth=talk(t, (1, 2.2), (3.4, 5)),
                lean=-1 if proud else 2 if pats else 0, dip=during(t, (8.2, 9.2)))
    his = upright(eyes="tight" if pats and t < 3.6 else not during(t, (3.6, 5.6), (8.4, 9.2)), blush=during(t, (3.2, 8)), dip=down, up=0)
    out = stooled(sink if t < 9.2 else sink*(1-ease(t, 9.2, .3)))
    if proud:
        out += [("spark", x, y, None) for i, (x, y) in enumerate(((-11, -20), (10, -27), (-9, -30))) if int(t*4+i) % 3 == 0]
    if during(t, (2.7, 5.9)):
        k = ease(t, 2.7, .3) - ease(t, 5.6, .3)
        out.append(("hand", 5+13*k, -16 + (0 if not down else 1) - 2*k, "clest"))
    if during(t, (4, 5.5)):
        out.append(("heart", 25, -20, t-4))
    return hers, his, out + says(t, (6.8, 7.8, (-8, -30), "?")) + think(t, 7.8, 9, 25, -23)


def sink(t, swapped):
    """He sits down. It gives way. He says nothing. It has a surprise."""
    low = min(6, sum(1.5*ease(t, at, .25) for at in (1, 2.1, 3.2, 4.3)))
    boing = during(t, (6.2, 7))
    if t > 6.2:
        low = 2.5*math.sin((t-6.2)*16)*math.exp(-(t-6.2)*2.6)
        low = max(0, low)
    fling = round(17*math.sin(math.pi*(t-6.2)/.8)) if boing else 0
    laugh = during(t, (4.6, 6.1), (7.2, 9))
    hers = upright(eyes=not laugh, mouth=talk(t, (4.6, 6.1), (7.2, 9)) or boing, up=int(laugh and t % .3 < .15), blush=laugh)
    his = Pose(up=fling - round(low), eyes="tight" if boing or during(t, (7, 7.5)) else not during(t, (5, 5.3)), mouth=boing, dip=any(during(t, (at, at+.2)) for at in (1, 2.1, 3.2, 4.3)))
    out = stooled(low)
    for at in (1, 2.1, 3.2, 4.3):
        if during(t, (at, at+.6)):
            out += [("puff", side, 0, (t-at, i)) for side in (-9, 9) for i in range(2)]
    if during(t, (6.2, 7.2)):
        out += [("spore", 0, -8, (t-6.2, n)) for n in range(12)]
    return hers, his, out + think(t, 2.4, 3.6, -10, -25) + think(t, 4.8, 6.1, -10, -20) + think(t, 7.7, 9, -10, -27)


def sneeze(t, swapped):
    """It is a mushroom, after all."""
    puffs = (.8, 3, 5.2)
    out, up, tight, lean = [], 0, False, 0
    for n, at in enumerate(puffs):
        if during(t, (at, at+1.8)):
            out += [("spore", 0, -6, (t-at, i)) for i in range(8 + 5*n)]
        go = at + 1.5
        if during(t, (go-.6, go)):           # aah...
            tight, lean = True, -round(3*ease(t, go-.6, .5))
        if during(t, (go, go+.45)):          # ...choo
            tight, lean = True, 4
            up = round((2, 5, 13)[n]*math.sin(math.pi*(t-go)/.45))
            out += [("puff", 9, -13, (t-go, i)) for i in range(3)]
    low = 3 if any(during(t, (at, at+.2)) for at in puffs) else 0
    laugh = during(t, (7.2, 9))
    hers = upright(eyes=not laugh, mouth=talk(t, (7.2, 9)), dx=3 if during(t, (6.7, 8)) else 0, blush=laugh, up=int(during(t, (2.3, 2.45), (4.5, 4.65))))
    his = Pose(up=up-low, eyes="tight" if tight else True, lean=lean, mouth=lean == 4, blush=t > 6.7)
    if during(t, (6.7, 7.7)):
        out.append(("tuft", 0, -23, None))
    return hers, his, stooled(low) + out + says(t, (4.9, 5.6, (26, -23), "!")) + think(t, 7.4, 8.8, -10, -27)


# ---- alone, while the other one goes about. These return a pose and what is
# around it; swapped: whether they sit where he sits at first
def doze(t, swapped):
    """The whole couch for oneself, and nobody there to lean on but a pillow."""
    own = REAR if swapped else FRONT
    hug = ease(t, 1.2, .4)
    lying = {color: spot for color, spot in PILLOWS.items() if color != own.pillow}
    home = PILLOWS[own.pillow]
    spot = tuple(p + (q-p)*hug for p, q in zip(home, own.lap))
    out = [("pillow behind", *at, color) for color, at in lying.items()]
    out.append(("pillow" if hug else "pillow behind", *spot, own.pillow))
    if t > 4.2:
        out.append(("zzz", own.thought[0]+5, own.thought[1]+2, t-4.2))
    return Pose(True, t < 2.4 or 2.9 < t < 3.4, round(2*ease(t, 3.2, .8)), blush=t > 1.6, dip=t > 4), out


def doze_him(t, swapped):
    """The same, on his side of it."""
    return doze(t, not swapped)


def bounce_alone(t, swapped):
    """Nobody is looking."""
    own = REAR if swapped else FRONT
    up = 9*abs(math.sin(math.pi*(t-.4)/.55)) if during(t, (.4, 4.8)) else 0
    pose = Pose(True, not (up > 4 or during(t, (5, 6.6))), mouth=up > 3, left=during(t, (2.6, 3.7)), up=round(up), blush=t > 5)
    return pose, LYING + ([("heart", own.thought[0], own.thought[1]+5, t-5.1)] if during(t, (5.1, 6.6)) else [])


def snack(t, swapped):
    """All three, one after the other, and no one to share with."""
    each = ((.7, (-5, 2), HERS), (1.6, (-5, 2), HERS), (2.5, (-5, 2), HERS))
    out = [("plate", -5, 3, 3 - sum(t > at for at, _, _ in each))] if during(t, (.2, 6.4)) else []
    if during(t, (3.8, 5)):
        out.append(("bubble", -14, -19, "?"))
    if during(t, (5.1, 6.6)):
        out.append(("heart", -14, -17, t-5.1))
    return Pose(False, not during(t, (5.1, 6.6)), 3 if during(t, (3.6, 4.8)) else 0, talk(t, (1.1, 1.6), (2, 2.5), (2.9, 3.6)), blush=t > 5), out + bites(t, *each)


def quiet(t, swapped):
    """Soup, and some peace."""
    sips = ease(t, 2.4, .5) - ease(t, 3.6, .5) + ease(t, 5, .5) - ease(t, 6.4, .5)
    out = [("bowl", 6 + 5*sips, 3 - 5*sips, t)] if during(t, (.2, 8.6)) else []
    if during(t, (1, 2)):
        out += [("puff", 9, -1, (t-1, i)) for i in range(2)]
    if during(t, (7, 8.6)):
        out += [("puff", 14, -8, (t-7, 0))]
    return Pose(False, not during(t, (2.7, 4), (5.3, 8.4)), mouth=during(t, (1, 1.9), (7, 7.6)), blush=t > 5.4), out


def soak_her(t, swapped):
    hers, _, out = soak(t)
    return hers, [prop for prop in out if prop[0] != "bubble" and prop[:2] != ("leaf", HE[0])]


def soak_him(t, swapped):
    """He goes under, and has a look at what is going on up there."""
    down = round(5*(ease(t, 2.6, 1.2) - ease(t, 7.2, .8)))
    peek = during(t, (4, 7))
    out = [("leaf", HE[0], HE[1]-9+down, None)]
    if during(t, (3.4, 7.2)):
        out += [("suds", HE[0]+3, HE[1]-2, ((t*.9+n*.5) % 1.5, n)) for n in range(2)]
    return bathing(sunk=4+down, eyes=peek and not 5.1 < t < 5.25, blush=True, left=False if during(t, (5.2, 6.2)) else None), out


def spin_alone(t, swapped):
    """Round and round, until it is enough."""
    hers, _, out = spin(min(t, 7.2), swapped)
    return hers, [prop for prop in out if prop[0] != "bubble"]


def sink_alone(t, swapped):
    _, his, out = sink(t, swapped)
    return his, out


def sneeze_alone(t, swapped):
    _, his, out = sneeze(t, swapped)
    return his, [prop for prop in out if prop[:2] != ("bubble", 26)]


def trampoline(t, swapped):
    """Higher. Higher! ...Too high."""
    beats = ((.6, .45, 5), (1.12, .55, 9), (1.75, .7, 16), (2.55, 1.05, 24))
    up, low = 0, 0
    for at, long, high in beats:
        if at <= t < at+long:
            up = round(high*4*(t-at)/long*(1-(t-at)/long))
        elif at+long <= t < at+long+.3:
            low = min(5, 1.5+high/6)*(1 - (t-at-long)/.3)
    flies = up > 15
    down = 3.6                               # she lands sitting
    if t > down:
        low = max(low, 5*math.exp(-(t-down)*3)*abs(math.cos((t-down)*9)))
    glad = during(t, (4.6, 6.8))
    pose = Pose(stand=during(t, (.3, 3.35)), up=up - round(low), mouth=up > 3 or during(t, (3.6, 3.9)) or talk(t, (4.7, 5.8)),
                eyes="tight" if flies and t > 3 or during(t, (3.6, 4.3)) else not (up > 4 and not flies or glad), blush=t > 3.6)
    out = stooled(low)
    if flies:
        out += [("whoosh", -14, -20-up//2, -1), ("whoosh", 9, -18-up//2, 1)]
    if during(t, (down, down+1.6)):
        out += [("spore", 0, -6, (t-down, n)) for n in range(14)]
        out += [("puff", side, 0, (t-down, i)) for side in (-9, 9) for i in range(2) if t < down+.6]
    return pose, out + ([("heart", 10, -26, t-5)] if during(t, (5, 6.4)) else [])


def lookout(t, swapped):
    """Anybody out there? There is! ...And the floor."""
    stands, wob = during(t, (.4, 6.1)), during(t, (4.5, 6))
    way = during(t, (1.9, 3.1))              # she looks the other way
    sees = during(t, (3.4, 4.5))
    hop_ = round(4*abs(math.sin(math.pi*(t-3.5)/.3))) if during(t, (3.5, 4.4)) else 0
    lean = round(3.4*math.sin((t-4.5)*7)) if wob else 0
    low = 3*math.exp(-(t-6.1)*4) if t > 6.1 else 1 if stands else 0
    pose = Pose(stand=stands, up=hop_ + int(during(t, (1, 3.2))) - round(low), left=way or None, lean=lean, dx=lean//2, blush=t > 5,
                eyes="tight" if wob and t > 5.2 or during(t, (6.1, 6.7)) else not during(t, (7, 8)), mouth=sees and hop_ > 1 or wob or talk(t, (7, 7.8)))
    out, side = stooled(low), -1 if way else 1
    if during(t, (.8, 3.3)):                 # a hand over her eyes
        out.append(("hand", 6*side, -18, "clest"))
    if sees:
        out.append(("hand", 9 + round(2*math.sin(t*16)), -21-hop_, "clest"))
    if wob:
        out += [("hand", -12, -14 + round(3*math.sin(t*15)), "clest"), ("hand", 12, -14 - round(3*math.sin(t*15)), "clest")]
    if during(t, (6.1, 6.7)):
        out += [("puff", at, 0, (t-6.1, i)) for at in (-9, 9) for i in range(2)]
    return pose, out + says(t, (2, 3, (-10, -31), "?"), (3.4, 4.3, (-9, -32), "!"))


def secret_spin(t, swapped):
    """Nobody is looking. Really nobody? Then."""
    going = during(t, (2.6, 5.4))
    turn = 3*ease(t, 2.6, 2.8)
    c = math.cos(2*math.pi*turn)
    looks = during(t, (.6, 1.2), (5.9, 6.4))
    pose = Pose(thin=max(2, math.ceil(abs(c)*4)) if going else 4, left=c > 0 if going else not during(t, (1.3, 2.1), (6.5, 7)) if t < 7 else None,
                eyes=not (going and t > 3 or t > 7.3), blush=t > 3, mouth=during(t, (3.4, 4.8)) or during(t, (7.6, 8.8)) and t % .8 < .5, lean=1 if looks else 0,
                up=int(during(t, (5.5, 5.62))))
    out = stooled(1 if going else 0, int(turn*8))
    if during(t, (3.4, 4.9)):
        out += [("whoosh", -14, -14, -1), ("whoosh", 9, -12, 1)]
    if t > 7.4:                              # what? He was only sitting here
        out += [("note", -13 + 5*(n % 2), -20, (t-7.6-n*.6, n)) for n in range(2) if 0 < t-7.6-n*.6 < 1.5]
    return pose, out


def nod_off(t, swapped):
    """His head gets heavy. A stool has no back."""
    lean = 4*ease(t, 1, 1.5)*(t < 2.7) + 6*ease(t, 3.8, 1.8)*(t < 5.9)
    fall, back = ease(t, 5.6, .35), ease(t, 8.3, .4)
    down = fall - back
    jerk = during(t, (2.7, 3.4))
    sleeps = during(t, (.8, 1), (1.3, 2.7), (3.7, 5.95))
    pose = Pose(eyes="tight" if during(t, (5.95, 6.5)) else not (sleeps or during(t, (6.9, 7.1))), lean=round(lean), dip=sleeps and lean > 2,
                dx=round(11*down), up=int(during(t, (2.7, 2.85))) - round(8*down - 5*math.sin(math.pi*back)), blush=t > 6.4, left=False if down > .1 else None)
    out = stooled(3*math.exp(-(t-8.7)*4) if t > 8.7 else 0)
    if during(t, (1.4, 2.7), (4, 5.7)):
        out.append(("zzz", -11, -23, t - (1.4 if t < 3 else 4)))
    if during(t, (5.95, 6.6)):
        out += [("puff", at, 3, (t-5.95, i)) for at in (4, 20) for i in range(2)]
    return pose, out + says(t, (2.7, 3.3, (-10, -28), "!")) + think(t, 6.8, 8.2, 20, -20)


# ---- the same things, from before they'd ever admit any of it: no hearts, and
# nobody blushes
def shove(t):
    """Eat. That was no question. He chews."""
    out = plates(t, 9, 3 - (t > .8), 3)
    hold, push, back = ease(t, .8, .3), ease(t, 2.7, .12), ease(t, 3, .5)
    asks = round(math.sin(t*22)) if during(t, (1.9, 2.6)) else 0
    if during(t, (.8, 2.82)):
        x, y = -5 + 9*hold + 8*push + asks, 2 - 6*hold
        out += [("hand", x-3, y+1, "clest"), ("bun", x, y, None)]
    elif during(t, (2.82, 3.5)):
        out.append(("hand", 10 - 20*back, -3 + 3*back, "clest"))
    if during(t, (2.82, 4.6)):               # there it stays for a while
        out.append(("bun", 12, -3, None))
    chews = during(t, (4.6, 7.8))
    out += bites(t, (4.3, (-5, 2), HERS)) if t < 5.3 else []
    hers = Pose(False, True, round(3*ease(t, 2.6, .15) - 3*back), talk(t, (1.4, 2.4), (5, 7)), left=True if during(t, (3.6, 8.2)) else None)
    his = Pose(False, "tight" if during(t, (2.8, 3.05)) else not during(t, (4, 4.12), (6.4, 6.52)), -3 if during(t, (2.8, 3.2)) else 0,
               during(t, (2.72, 2.85)) or chews and t % .5 < .22)
    return hers, his, out + says(t, (.9, 1.7, (14, -19), "?")) + think(t, 3.5, 4.6, 14, -19)


def shrug(t):
    """Here. It was in the way. - Whatever. (She keeps it.)"""
    hold, shrugs = ease(t, .4, .3) - ease(t, 2.1, .3), during(t, (2.3, 2.55), (2.75, 3))
    hides = ease(t, 4.3, .5)
    hers = upright(eyes=not during(t, (2.3, 3)), left=during(t, (3.9, 5.4)) or None, up=2*shrugs, mouth=talk(t, (6.7, 7.2)),
                   lean=round(-2*(ease(t, 3.9, .2) - ease(t, 5.1, .3))))
    his = upright(left=not during(t, (.2, 5.3)), mouth=talk(t, (.6, 1.3), (5.7, 6.4)), eyes=not during(t, (3.3, 3.42), (7.4, 7.52)))
    out = []
    if hold > .03:                           # he looks at something else
        out.append(("hand", 7 - 7*hold, -5 - hold, "pine"))
        if t < 1.8:
            out.append(("picture", 6 - 7*hold, -10 - hold, "flower"))
    if during(t, (1.8, 4.8)):                # into her bag, quick
        x, y = -3 - 13*hides, -8 + 5*hides - 4*math.sin(math.pi*hides)
        out += [("picture", x, y-4, "flower"), ("hand", x+1, y+1, "clest")]
    out += says(t, (1, 1.8, HER, "?"), (5.7, 6.7, HIM, "flower?"), (6.7, 7.9, HER, "no"))
    return hers, his, out + think(t, 2.4, 3.6, *HER) + think(t, 7.2, 8.4, *HIM)


def swat(t):
    """Hands off. ...She doesn't go away, though."""
    off = ease(t, 2.15, .12)
    near = ease(t, 4.3, .5) - ease(t, 9.3, .4)
    first, again = ease(t, .7, .35), ease(t, 5.4, .8) - ease(t, 9, .4)
    patting = during(t, (1.05, 2.1)), during(t, (6.4, 9))
    down = patting[0] and (t*2.6) % 1 < .45 or patting[1] and (t*1.5) % 1 < .45
    hers = upright(eyes="tight" if during(t, (1.05, 2.5)) else not during(t, (7.2, 8.6)), dip=down, mouth=talk(t, (2.3, 3.1), (6.6, 7.1)),
                   left=during(t, (3.3, 9.3)) or None, dx=round(4*near), up=2 if during(t, (2.1, 2.25)) else 0)
    his = upright(eyes="tight" if during(t, (2.2, 2.45)) else not during(t, (4, 4.12), (7.9, 8.02)), lean=-1 if during(t, (2.2, 2.6)) else 0)
    out = says(t, (2.4, 3.4, HER, "angry"), (6.6, 7.4, HER, "angry"))
    if t < 2.6:
        away = ease(t, 2.18, .3)             # it flies up
        if t < 2.45:
            out.append(("hand", -1 - 6*first + 8*away, -6 - (9 if not down else 8)*first - 11*away, "pine"))
        if during(t, (2.05, 2.6)):
            k = ease(t, 2.05, .15)
            out.append(("hand", -12 + 6*k, -8 - 7*k, "clest"))
        if during(t, (2.18, 2.5)):
            out += [("spark", -3+i, -17+j, None) for i, j in ((-2, -2), (3, -1), (1, 3))]
    elif again > .03:                        # very slowly
        out.append(("hand", 5 - 8*again, -6 - (9 if not down else 8)*again, "pine"))
    return hers, his, out + think(t, 3.4, 4.6, *HIM)


def rude(t):
    """She tells him something in his ear. He looks at her. And looks."""
    near = ease(t, .6, .3) - ease(t, 2.9, .3)
    laughs = during(t, (3.2, 5.4))
    lean = ease(t, 7, .3) - ease(t, 8.3, .3)     # his turn
    shocked = during(t, (8.4, 9.8))
    hers = upright(dx=round(4*near), up=round(2*near) + (int(t % .26 < .13) if laughs else 2 if during(t, (8.4, 8.55)) else 0), lean=round(3*near),
                   mouth=talk(t, (1, 2.8)) or laughs and t % .52 < .36 or during(t, (8.4, 9)), eyes=not laughs, left=during(t, (9, 9.8)) or None)
    his = upright(eyes=not during(t, (4.3, 4.42), (6.2, 6.32)), dx=round(-4*lean), lean=round(3*lean), mouth=talk(t, (7.3, 8.2)))
    out = [("hand", 1, -8, "clest")] if during(t, (.9, 2.9)) else []
    out += [("hand", -2, -8, "pine")] if during(t, (7.2, 8.3)) else []
    out += says(t, (1.3, 2.9, (-3, -25), "rude"), (3.3, 4.6, HER, "smile"), (8.4, 9.4, HER, "!"))
    return hers, his, out + think(t, 3.4, 5.9, *HIM) + think(t, 5.7, 6.8, *HER)
