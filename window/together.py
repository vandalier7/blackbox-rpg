"""Clest and Pine using a piece of furniture together (the Lotus home): they
walk up to it, hop on, and something small happens between them. No drawing in
here; window/home.py reads .people's z and pose, and .props().

What can happen there is listed in catalogue.py, and drawn in scenes.py.

SEATS says where each of them sits, from the middle of the thing's first tile:
(a, b), how high, whether they face left, and from where on the floor they may
hop on, the best first. To add a piece: its seats here, its scenes in scenes.py and
catalogue.py, and its drawing in homeware.py.
"""
import math
from collections import namedtuple

from .catalogue import CHATS, LONE, MEET, NEEDS, SCENES, SOLO
from .homeware import base, turn
from .hand import STEPS, lift, press
from .scenes import Pose, during, ease, mirrored, think, water
from .walk import SPEED, blocked, way

Seat = namedtuple("Seat", "a b z left doors")
SEATS = {"couch": {"clest": Seat(.32, .98, 8, False, ((1.05, 1.),)), "pine": Seat(.32, .04, 8, False, ((1.05, 0.),))},
         "table": {"clest": Seat(-.12, 1.02, 3, False, ((-.1, 1.95), (-.95, .9))), "pine": Seat(1.02, -.12, 3, True, ((1.95, -.1), (.9, -.95)))},
         "bath": {"clest": Seat(.02, .98, 9, False, ((1.05, 1.), (-1.05, 1.))), "pine": Seat(-.02, .02, 9, True, ((1.05, 0.), (-1.05, 0.)))},
         "stool": {"clest": Seat(0., 0., 7, False, ((.75, .75), (-.1, 1.), (1., -.1))), "pine": Seat(.78, -.78, 0, True, ((.78, -.78),))}}
# a piece that is seen from behind (homeware.turned): how far the seats move
# away from us, in tiles, and up: they kneel on it and look over its back
TURNED = {"couch": (.5, 6)}
EITHER = {"couch"}                           # where they sit down on either side, by chance; the
                                             # scenes there also get whether she is on his side
APART = .36                                  # face to face: so far from the middle, a and b each
HOP, LEAP = .38, 9                           # how long a hop takes, and how high it goes
PACE = .8, .6                                # how fast they walk to it, of SPEED: who you play, and the other one
AFTER = .5                                   # the other one comes a little later
BEHIND = {"pillow behind", "stool"}
REST = 5.                                    # alone on something: how long they just sit, if nobody presses Enter
IDLE = {"bath": 4}                           # rows of them under water, there


def seats(name):
    """SEATS of a piece, however it is turned."""
    found, way = SEATS.get(base(name), {}), turn(name)
    if way > 1:                              # from behind: they get on from its other side
        back, up = TURNED.get(base(name), (0, 0))
        found = {who: s._replace(a=s.a-back, z=s.z+up, doors=tuple((-a if a > 1 else a, b) for a, b in s.doors)) for who, s in found.items()}
    if way % 2:                              # in the mirror
        found = {who: Seat(s.b, s.a, s.z, not s.left, tuple((b, a) for a, b in s.doors)) for who, s in found.items()}
    return found


class Part:
    """Where one of them is in it: go, hop, sit, off, done."""

    def __init__(self, who, seat, wait, path):
        self.who, self.seat, self.wait, self.path = who, seat, wait, path
        self.stage, self.t = "go", 0.
        self.start = None
        self.slow, self.tries = 0., 0        # how long something has been in the way, and how often they looked for another


class Pat:
    """The player's own hand pats the one they play; every press is one more."""
    COME, BEAT, GO = .3, .36, .35            # it comes down, one pat, it leaves
    DEEP = 4                                 # rows of a head that a pat takes
    UP = 8                                   # the hand's way up between two

    def __init__(self, who):
        self.who, self.t, self.beats = who, 0., 3

    def press(self):
        self.beats = min(self.beats, self.count + 3) + 1 if not self.leaving else self.beats

    @property
    def end(self):
        return self.COME + self.beats*self.BEAT

    @property
    def count(self):
        """Pats so far."""
        return min(self.beats, max(0, int((self.t-self.COME)/self.BEAT) + 1)) if self.t > self.COME else 0

    @property
    def leaving(self):
        return self.t >= self.end

    @property
    def over(self):
        return self.t >= self.end + self.GO

    @property
    def phase(self):
        """Where in a pat it is, 0 to 1, or None while it comes and goes."""
        return (self.t-self.COME) / self.BEAT % 1 if self.COME < self.t < self.end else None

    @property
    def squish(self):
        """Rows of them that are pressed down; less than 0: they spring up."""
        return 0 if self.phase is None else round(self.DEEP*press(self.phase))

    @property
    def frame(self):
        """Which of the hand's pictures."""
        return 0 if self.phase is None else int(self.phase*STEPS)

    @property
    def height(self):
        """How far the hand is over the head."""
        if self.t < self.COME:
            return round(34*(1 - ease(self.t, 0, self.COME)))
        if self.leaving:
            return round(34*ease(self.t, self.end, self.GO))
        return round(self.UP*lift(self.phase or 0))

    @property
    def aside(self):
        """How far it is to the right: it strokes over the head, one pat
        this way and the next one back."""
        if self.phase is None:
            return 0
        return round(2.4*math.sin(self.phase*math.pi)*(1 if self.count % 2 else -1))

    def step(self, dt):
        """Returns whether another pat has just landed."""
        was = self.count
        self.t += dt
        return self.count > was

    def face(self, pose):
        """What they make of it. (Who sleeps sleeps on.)"""
        n = self.count
        if not n or pose.eyes is False:
            return pose
        if self.who.name == "clest":         # it melts her
            return pose._replace(eyes="tight" if n < 2 else False, blush=n > 1)
        return pose._replace(eyes="tight" if n < 2 else n < 5, blush=n > 2)       # he'd never admit it

    def props(self):
        """Over their head: [(kind, x, y, more)] from its top."""
        t = self.t - self.COME - 2*self.BEAT
        if self.who.name == "clest":
            return [("heart", 19 if i % 2 else -23, 3, t-i*.7) for i in range(9) if 0 < t-i*.7 < 1.3 and i*.7 < self.end-self.COME-self.BEAT]
        return think(t, 0, self.end-self.COME, 20, -4) if self.count < 6 else [("heart", 20, 2, (t*.8) % 1.3)]


class Call:
    """The one you play calls the other one. t: seconds since it began.
    Out on the floor they always come, and the two have a word. To somebody
    who has a piece of furniture to themselves they come to join in, or they
    don't feel like it (but never twice in a row)."""
    SHOUT, HEARD, ASKED = 1.15, .75, 1.6     # it is over; they hear it; they have made up their mind
    NO, YES = 2.2, .7                        # how long the answer takes
    AGREE = .65                              # how often it is yes
    CLOSE, PATIENCE = 1.05, 12               # near enough to talk; how long they look for a way

    def __init__(self, place):
        self.who, self.other, self.t = place.played, place.other(), 0.
        self.solo = place.together           # what the caller sits on
        self.yes = not self.solo or place.refused or place.rng.random() < self.AGREE
        self.path, self.aim, self.over = [], None, False
        self.came = place.away               # whether they have to come from the other side of the door
        self.other.goal, self.looked = None, 0.
        place.settle()
        if self.solo:
            self.solo.rest()

    def busy(self, who):
        """Whether they do nothing else meanwhile."""
        return who is self.other or self.t < self.SHOUT

    def step(self, dt, place):
        who, other = self.who, self.other
        self.t += dt
        calls, hears = self.t < self.SHOUT, self.HEARD < self.t < self.ASKED
        there = place.beyond if place.away else (other.a, other.b)
        left = there[0]-there[1] < who.a-who.b   # whether the other one is on the left
        answer = self.t - self.ASKED
        if self.solo and place.together is not self.solo or self.solo and self.solo.over:
            self.finish(place)               # they got up again
            return
        for one in (who, other):
            if one.pose and not (self.solo and one is who):
                one.pose = None
        if calls or self.solo and not self.yes and answer > 0:
            pose = who.pose or Pose(stand=True)
            if calls:
                hop = round(2*abs(math.sin(self.t*math.pi/.38))) if who.name == "clest" and self.t < .76 else 0
                pose = pose._replace(mouth=during(self.t, (.08, .5), (.6, 1)), lean=1, up=pose.up+hop, left=left, away=1)
                if self.solo:
                    who.z += hop
                else:
                    who.va = who.vb = 0.
                who.left = left
            elif answer > .9:                # oh well
                pose = pose._replace(eyes=answer > 1.3, dip=True)
            who.pose = pose
        if place.away:                       # they heard it over there, and come in; or they don't
            if answer > (0 if self.yes else self.NO):
                if self.yes:
                    place.arrive()
                else:
                    place.refused = True
                    self.finish(place)
            return
        if place.trip:                       # (in the doorway)
            return
        if self.t < self.ASKED or self.solo and not self.came and answer < (self.YES if self.yes else self.NO):
            other.move(dt, 0, 0, place.room, solids=place.solids)
            if self.t > self.HEARD:
                other.va = other.vb = 0.
                other.left = not left
                pose = Pose(stand=True, up=int(during(self.t, (self.HEARD, self.HEARD+.14))))
                if answer > 0 and self.yes:
                    pose = pose._replace(eyes=False, up=round(4*abs(math.sin(math.pi*answer/.35))))
                elif answer > 0:             # a shake of the head
                    shakes = answer < 1.5
                    pose = pose._replace(eyes=False if shakes else True, lean=round(2.4*math.sin(answer*13)) if shakes else 0,
                                         away=int(shakes), left=left if answer > 1.6 else None)
                    other.left = left if answer > 1.6 else not left
                other.pose = pose
                if not self.solo:
                    other.z = pose.up
            return
        other.z = 0.
        if self.solo:
            if self.yes:
                self.solo.join(other, place)
            place.refused = not self.yes
            self.finish(place)
            return
        self.come(dt, place)

    def come(self, dt, place):
        """To wherever the caller is by now."""
        who, other = self.who, self.other
        here = who.a, who.b
        if math.dist(here, (other.a, other.b)) < self.CLOSE:
            place.together = Together.meet(place, place.said, CHATS)
            self.finish(place)
            return
        if self.aim is None or math.dist(self.aim, here) > .4:
            self.aim, self.path = here, way((other.a, other.b), here, place.room, place.solids)
        self.looked += dt
        if self.looked > self.PATIENCE or not self.path:
            self.finish(place)
            return
        da, db = self.path[0][0]-other.a, self.path[0][1]-other.b
        if math.hypot(da, db) < .15 and len(self.path) > 1:
            self.path.pop(0)
            return
        other.move(dt, (da-db)/2, (da+db)/2, place.room, (), SPEED*.75, place.solids)

    def finish(self, place):
        self.over = True
        for one in (self.who, self.other):
            if not (place.together and place.together.on(one)):
                one.pose, one.z = None, 0.
        self.other.rest = 1.

    def props(self):
        """[(who, kind, x, y, more)]: x to the way they look, from their feet."""
        out = []
        if self.t < self.SHOUT:
            sway = round(math.sin(self.t*14)*.6)
            out.append((self.who, "hand", 6, -8+sway, self.who.name))
            out += [(self.who, "call", 10, -7, self.t-at) for at in (.1, .3, .62, .82) if 0 < self.t-at < .4]
        if self.HEARD < self.t < self.ASKED and not self.came:
            out.append((self.other, "bubble", 2, -23, "!"))
        answer = self.t - self.ASKED
        if self.solo and answer > 0:
            if self.yes and self.came:
                pass
            elif self.yes and answer < self.YES:
                out.append((self.other, "bubble", 2, -23, "smile"))
            elif not self.yes and answer < self.NO:
                if answer < 1.5 and not self.came:
                    out.append((self.other, "bubble", 2, -23, "no"))
                    out.append((self.other, "hand", 8 + round(2*math.sin(answer*13)), -8, self.other.name))
                if answer > .9:
                    out.append((self.who, "bubble", 2, -23, "."*min(3, 1+int((answer-.9)*3))))
        return out


class Together:
    def __init__(self, name, a, b, place, swapped=None, last=None, alone=False, book=None):
        """name: MEET, or that of a ware, also of a turned one."""
        self.name, self.a, self.b, self.turn = base(name), a, b, turn(name)
        self.t, self.props = 0., []          # seconds into which of the SCENES
        self.over = False
        self.people = place.people
        self.parts = {}
        self.flip = False                    # whether she stands on the right (scenes have her on the left)
        if name == MEET:
            clest, pine = place.people
            self.flip = clest.a-clest.b > pine.a-pine.b
            k = -APART if self.flip else APART
            places = {"clest": Seat(-k, k, 0, self.flip, ((-k, k),)), "pine": Seat(k, -k, 0, not self.flip, ((k, -k),))}
        else:
            places = seats(name)
            name = self.name
        if swapped is None:
            swapped = (name in EITHER or name in LONE) and place.rng.random() < .5
        self.alone = place.played.name if alone else None    # who has it to themselves; the other one goes about
        if alone and name in LONE:
            swapped = self.alone == "pine"
        self.book = book or (SOLO[name][self.alone] if alone else SCENES[name])
        self.playing, self.clock = not alone, 0.     # (alone they sit and wait for what comes)
        self.swapped = swapped
        self.scenes = self.open(place)
        self.scene = place.rng.choice([i for i in self.scenes if i != last])      # (not the same twice in a row)
        self.landed = []                     # when they came down in the water, and where
        self.seats = {"clest": places["pine"], "pine": places["clest"]} if swapped else places
        for who in [place.played] if alone else place.people:
            self.take(who, 0 if who is place.played else AFTER, place)

    def open(self, place):
        """Which of the book they may play, as close as they are."""
        every = LONE[self.name][self.swapped] if self.name in LONE and not self.alone else range(len(self.book))
        return [i for i in every if NEEDS.get(self.book[i][0], 1) <= place.close]

    def take(self, who, wait, place):
        """Send one of them to their seat."""
        s = self.seats[who.name]
        doors = [(self.a+x, self.b+y) for x, y in s.doors]
        free = [spot for spot in doors if not blocked(*spot, place.room, place.solids)]
        s = s._replace(a=self.a+s.a, b=self.b+s.b, doors=free or doors)
        self.parts[who] = Part(who, s, wait, way((who.a, who.b), s.doors[0], place.room, place.solids))

    @property
    def settled(self):
        """Whether somebody has it to themselves, and sits."""
        return bool(self.alone) and not self.over and all(p.stage == "sit" for p in self.parts.values())

    def act(self, rng):
        """One of the things to do there alone, not the same twice in a row."""
        others = [i for i in self.scenes if i != self.scene] if self.clock else self.scenes
        self.t, self.scene, self.playing = 0., rng.choice(others or [self.scene]), True

    def rest(self):
        """Back to just sitting there."""
        self.t, self.playing = 0., False

    def join(self, who, place):
        """The other one comes too; from then on it is for two."""
        self.alone, self.playing, self.t = None, True, 0.
        self.book = SCENES[self.name]
        self.scenes = self.open(place)
        self.scene = place.rng.choice(self.scenes)
        self.take(who, 0, place)

    @staticmethod
    def meet(place, last=None, book=None):
        """They talk where they are, or at the nearest spot with room for both."""
        (a0, b0), (a1, b1) = ((who.a, who.b) for who in place.people)
        a, b = (a0+a1)/2, (b0+b1)/2
        near = sorted(((i*.2, j*.2) for i in range(-10, 11) for j in range(-10, 11)), key=lambda d: math.hypot(*d))
        for i, j in near:
            if not any(blocked(a+i+k, b+j-k, place.room, place.solids) or place.wet(a+i+k, b+j-k) or
                       place.height(a+i+k, b+j-k) for k in (-APART, APART)):
                return Together(MEET, a+i, b+j, place, last=last, book=book)
        return None

    def busy(self, who):
        return who in self.parts and self.parts[who].stage != "done"

    def moving(self, who):
        """Whether they are on their way to it, or up from it again."""
        return who in self.parts and self.parts[who].stage not in ("sit", "done")

    def on(self, who):
        """Whether they are on the furniture, and drawn along with it."""
        return self.name != MEET and who in self.parts and self.parts[who].stage in ("hop", "sit", "off")

    def stop(self):
        """Everybody up; who hasn't sat down yet just stays."""
        self.over = True
        for i, part in enumerate(sorted(self.parts.values(), key=lambda p: p.wait)):
            if part.stage == "go":
                part.stage = "done"
                part.who.va = part.who.vb = 0.
            part.wait = i*.35

    def step(self, dt, place):
        for part in self.parts.values():
            self.move(part, dt, place)
        poses, self.props = (Pose(self.name == "couch", stand=self.name == MEET, sunk=IDLE.get(self.name, 0)),)*2, []
        if self.name in LONE:                # who has no seat stands
            poses = [p._replace(stand=who in self.parts and self.parts[who].seat.z == 0) for p, who in zip(poses, self.people)]
        if self.name == "bath":              # the water is there, whatever they do
            self.props = water(self.clock, [who.name for who, part in self.parts.items() if part.stage == "sit"])
        if not self.over and all(p.stage == "sit" for p in self.parts.values()):
            self.t += dt
            self.clock += dt
            if not self.playing and self.t > REST:
                self.act(place.rng)
            scene, length = self.book[self.scene]
            if not self.playing:
                pass
            elif self.t > length and self.alone:
                self.rest()
            elif self.t > length and self.name == MEET:
                self.stop()
            elif self.t > length:            # something else, next
                others = [i for i in self.scenes if i != self.scene]
                self.t, self.scene = 0., place.rng.choice(others or [self.scene])
                scene = self.book[self.scene][0]
            around = self.props
            if self.playing and self.alone:
                pose, self.props = scene(self.t, self.swapped)
                poses = [pose, pose]
            elif self.playing:
                *poses, self.props = scene(self.t, self.swapped) if self.name in EITHER or self.name in LONE else scene(self.t)
            if around is not self.props:
                self.props = [*around, *self.props]
            if self.flip:
                poses = [p._replace(left=None if p.left is None else not p.left, dx=-p.dx) for p in poses]
                self.props = [mirrored(*prop) for prop in self.props]
        back, up = TURNED.get(self.name, (0, 0)) if self.turn > 1 else (0, 0)
        if back:
            self.props = [(kind, x-round(back*12), y-round(back*6)-up, more) for kind, x, y, more in self.props]
        if self.turn % 2:                    # (the scenes know them as they stand at first)
            poses = [p._replace(left=None if p.left is None else not p.left, dx=-p.dx) for p in poses]
            self.props = [mirrored(*prop) for prop in self.props]
        self.landed = [(t+dt, x, y) for t, x, y in self.landed if t < .7]
        self.props = [*self.props, *(("splash", x, y, (t, 2)) for t, x, y in self.landed)]
        hands = [more for kind, _, _, more in self.props if kind == "hand"]
        for who, part in self.parts.items():
            sits = part.stage == "sit"
            who.pose = poses[who.name == "pine"]._replace(away=hands.count(who.name)) if sits else None
            if sits:
                who.left = part.seat.left if who.pose.left is None else who.pose.left
                who.z = part.seat.z + who.pose.up
                who.a = part.seat.a + who.pose.dx/24 + who.pose.dy/12
                who.b = part.seat.b - who.pose.dx/24 + who.pose.dy/12
        return any(p.stage != "done" for p in self.parts.values())

    def move(self, part, dt, place):
        who, seat = part.who, part.seat
        if part.stage == "go":
            part.wait -= dt
            if part.wait > 0:
                who.move(dt, 0, 0, place.room, (), solids=place.solids)
                return
            if part.path:
                da, db = part.path[0][0]-who.a, part.path[0][1]-who.b
                if math.hypot(da, db) < .12:
                    part.path.pop(0)
                else:
                    pace = SPEED*PACE[who is not place.played]
                    gone = who.move(dt, (da-db)/2, (da+db)/2, place.room, (), pace, place.solids)
                    part.slow = part.slow+dt if gone < .2*pace*dt else 0.
                    if part.slow > .6:
                        part.path, part.slow, part.tries = way((who.a, who.b), seat.doors[0], place.room, place.solids), 0., part.tries+1
                        if part.tries > 4:
                            self.stop()
                    return
                if part.path:                # (on to the next corner)
                    return
            if self.name == MEET or not seat.z:
                part.stage = "sit"
                who.va = who.vb = who.walked = 0.
                who.facing = (-1., 1.) if seat.left else (1., -1.)
                return
            self.leap(part, "hop", (who.a, who.b), (seat.a, seat.b))
            who.left = seat.a-seat.b < who.a-who.b
        elif part.stage == "sit" and self.over:
            part.wait -= dt
            if self.name == MEET or not seat.z:
                part.stage = "done"
                who.z = 0.
            elif part.wait <= 0:
                self.leap(part, "off", (seat.a, seat.b), seat.doors[0])
                who.left = seat.doors[0][0]-seat.doors[0][1] < seat.a-seat.b
        elif part.stage in ("hop", "off"):
            part.t += dt
            k = min(1, part.t/HOP)
            (a0, b0), (a1, b1) = part.start
            who.a, who.b = a0 + (a1-a0)*k, b0 + (b1-b0)*k
            high = k if part.stage == "hop" else 1-k
            who.z = seat.z*high + LEAP*math.sin(math.pi*k)
            if k == 1:
                who.z = seat.z if part.stage == "hop" else 0.
                part.stage = "sit" if part.stage == "hop" else "done"
                part.wait = min(part.wait, .35) if self.over else 0
                if self.name == "bath" and part.stage == "sit":
                    self.landed.append((0., (seat.a-seat.b - self.a+self.b)*12, (seat.a+seat.b - self.a-self.b)*6 - seat.z))
                if part.stage == "sit":
                    who.left = seat.left
                    who.facing = (seat.doors[0][0]-seat.a, seat.doors[0][1]-seat.b)

    @staticmethod
    def leap(part, stage, start, end):
        part.stage, part.t, part.start = stage, 0., (start, end)
        part.who.va = part.who.vb = part.who.walked = 0.
