"""The Lotus in the game's own window (demo.py): a home to walk in.

The arrows walk Clest or Pine (Tab switches), inside the hut and around it.
What they stand in front of lights up, and Enter uses it: every service of
lotus.run is a piece of furniture, and its options still decide what may be
done and what it does. The terminal keeps the plain list.

STATIONS says which furniture opens which service, INSIDE and OUTSIDE where
everything stands. window/home.py draws it, window/walk.py does the walking.
"""
import math
import random

import icons
import lotus
import screen_sizes
import tui
from testcontent import mainhud
from testcontent.arranging import Arranging
from window.home import Growth
from window.homesounds import Ear
from window.homeware import LIFT, WARES, base, turned, turns
from window.together import CHATS, MEET, Call, Pat, Pose, Together
from window.walk import SPEED, Box, Flower, Round, Walker, blocked, way

# service in lotus.run -> its furniture
STATIONS = {"Hearth": "hearth", "Cook": "cookfire", "Craft": "workbench", "Alchemy": "still", "Enchant": "maw",
            "Rune Crucible": "mold", "Skills": "mirror", "Loadout": "rack", "Attributes": "dummy",
            "Sleep": "nest", "Leave": "lantern"}
HEARTH = "Consume", "Seed"                   # what the Hearth does: Enter asks which
# furniture without a service, that they use together (window/together.py):
# its name, and what the Info panel says of it
EXTRAS = {"couch": ("Moss couch", "Soft, green, and big enough for two."),
          "table": ("Low table", "Two cushions and a slab of old wood."),
          "stool": ("Mushroom stool", "It gives way a little. Or a lot."),
          "bath": ("Bath barrel", "Warm water, for two.")}
# Where they stand until they are moved (arranging.py): (name, a, b), counted
# like INSIDE. All of them are theirs from the first time that the room has
# grown; how furniture is got isn't decided yet.
FIRST_EXTRAS = ("couch", -1, 6), ("table", 6, 1), ("stool", 6, 4)      # PLACEHOLDER
FIRST_OUTSIDE = ("bath", 8, 0),              # the same out there, from the start
OUTDOORS = {"bath"}                          # which of EXTRAS belong there
# what the stations are called while the furniture is moved
PIECES = {"nest": "Bed", "cookfire": "Stove", "workbench": "Workbench", "still": "Alchemy still", "maw": "Enchanting plant",
          "mold": "Rune Crucible", "rack": "Loadout rack", "dummy": "Training dummy",
          **{name: title for name, (title, _) in EXTRAS.items()}}
JOIN, FADES, SELDOM = 1., .11, .06           # how likely the other one joins in by themselves: this, less so much
                                             # for every tile they'd have to walk, but at least the last
LEAVES = .14                                 # how likely they go through the door, instead of to some spot
AWAY = 18, 50                                # and how many seconds until they come back by themselves
THROUGH = .45                                # how long somebody is in the doorway
KEYS = {"i": "Inventory", "p": "Status"}     # services without furniture
BACK = -2
PAT = "h"                                    # the player's own hand
ARRANGE = "f"                                # the furniture
CALL = "c"                                   # the one you play calls the other one
DOOR = "door"                                # the spot between inside and outside

ROOM = 7                                     # tiles along a side of the first room
# along the edges with empty tiles between them, and the Hearth in the middle;
# when the room grows they stay where they are, seen from its middle, and only
# the mirror and the way out go along with the walls
INSIDE = {"nest": (0, 0), "mirror": (-1, 3), "rack": (0, 5), "dummy": (2, 6), "hearth": (3, 3),
          "mold": (4, 6), "maw": (6, 0), "workbench": (4, 0), "cookfire": (2, 0), "still": (6, 6),
          "threshold": (7.3, 3)}
FIXED = "hearth", "mirror", "threshold"                # they stay where they are
LOCKED = "workbench", "still", "maw"                  # not there at all until they're unlocked

# Land and water outside, LAND[b][a], as large as it can get. What is there at
# first is YARD x YARD tiles in the middle, and a ring at a time comes to it.
LAND = ("LLLLLLLLLLLLLLLLL",
        "LLLLLLLLLWWLLLLLL",
        "LLLLLLLLLWWLLLLLL",
        "LLLLLLLLLLLLLLLLL",
        "LLLLLLLLLLLLLLLLL",
        "LLLLLLWWWWWLLLLLL",
        "LLLLLWWWWWWWLLLLL",
        "LLLLLWWWWWWWLLLLL",
        "LLLLLWWWWWWWWWWWW",
        "LLLLLWWWWWWWWWWWW",
        "LLLLLWWWWWWWWWWWW",
        "LLLLLLLWWWWWLLWWW",
        "LWWLLLLLWWWLLLLLL",
        "LWWLLLLLWWWLLLLLL",
        "LLLLLLLWWWWLLLLLL",
        "LLLLLLLWWWWLLLLLL",
        "LLLLLLLWWWWWLLLLL")
YARD, RINGS = 9, 4
# positions out here are those of the first yard; a new ring lies beyond 0 and 9
HUT = 3.5, 3.5
PADS = ((6, 3.4), (6.75, 4), (7, 5), (5, 7), (1.2, 4.6), (1.1, 5.8), (3.1, 7), (4, 7.9), (7.8, 6.2), (6.6, 7),
        (5.8, 8), (6.9, 1.9), (1.6, 2.3), (7.6, 3), (9.1, 4.8), (10.2, 5.7), (4.6, 9.6), (5.7, 10.6), (-2.6, 8.6))
PAD_SIZE = .5, .42, .46, .46, .4, .28, .44, .3, .36, .3, .36, .36, .34, .26, .42, .34, .4, .32, .3
OUTSIDE = (("lantern", 8.1, 3), ("radish", 1, 7), ("herb", 2, 7), ("flowers", 1, 8), ("flowers", 2, 8),
           ("toadstool", 3, 8), ("stone", 8, 8), ("stone", 1.2, 3.2), ("stone", 4.4, 7.4),
           ("reeds", 1.6, 1.6), ("reeds", 6.6, .95), ("reeds", .95, 6.4), ("reeds", 3.6, 8.2),
           ("reeds", 9.4, 6.6), ("stone", 9, .4), ("reeds", 6.6, 9.3), ("buds", -1, 5), ("grass", 3, -1),
           ("reeds", -1.2, 8.1), ("pink grass", 9.6, 10), ("grass", -2, 1.6), ("buds", 10.6, 0),
           ("buds", 11.6, 10), ("pink grass", -4, 11), ("grass", 12, -3))
# what grows around it: always this, for the lotus carries all of it along
GROVE = (("blossom", 0, 2.4), ("blossom", 6.2, 0), ("young blossom", 0, 7.6),
         ("bush", 1.4, 0), ("pink bush", 4, 0), ("pink bush", 8, 1.6), ("bush", 0, 5),
         ("pink grass", 7, .8), ("pink grass", 0, 6.4), ("buds", 3, 0), ("grass", 7, 8), ("buds", 1, 1),
         ("pink grass", 5, .3), ("buds", 0, 3.6), ("buds", 7.2, 1), ("pink grass", 8, 5), ("buds", 8, 4), ("grass", 8, 2))
WIDTH = {"lantern": .16, "toadstool": .26, "stone": .24, "blossom": .24,
         "young blossom": .2, "bush": .36, "pink bush": .36}                     # how much floor the round things take

MET = 1.                                     # how close the other one has to be, to talk to
REACH = .65                                  # how far in front of them something may be, in tiles
WADE = .8                                    # how fast they are in water


def geom(c, r):
    """The panels: the home takes all of the frame, they sit in its corners."""
    x, y, w, h = screen_sizes.frame(c, r)
    return {"frame": (x, y, w, h), "status": (x+1, y+1, 32, 9), "keys": (x+1, y+h-12, 24, 11),
            "quest": (x+w-33, y+1, 32, 9), "info": (x+w-33, y+h-11, 32, 10)}


class Trip:
    """The other one on the way out, or in: go (to the door), leave, enter."""

    def __init__(self, stage, path=()):
        self.stage, self.path, self.t = stage, list(path), 0.


class Place:
    """The inside or the outside, with whoever is there. The window calls
    step() for every picture and reads the rest while it draws."""

    def __init__(self, things, room, solids, spots, people, played):
        self.things, self.room, self.solids = things, (room, room), solids
        self.spots = spots                   # spot -> its Box: what can be used
        self.people, self.played = people, people[played]
        self.front, self.label = None, ("", False)
        self.name = lambda spot: (spot, True)            # (Home knows better)
        self.rng = random.Random()
        self.together = self.last = None     # a Together, while they use something; the last scene of two who met
        self.patted = None                   # a Pat, while the player's hand is there
        self.call, self.refused, self.said = None, False, None      # a Call; whether the last answer was no; their last chat
        self.away, self.back = False, 0.     # whether the other one is on the other side of the door, and for how long yet
        self.trip = None                     # a Trip
        self.close, self.bond, self.glad = 5, None, 0.   # their closeness, 1 to 5; what the bud shows (None: no bud); how long it is glad yet
        self.ear = Ear()                     # it makes the sounds of all that
        self.arranging, self.rings, self.out = None, 0, False      # an Arranging, while the furniture is moved
        self.sill = self.beyond = (room/2, room/2)       # the floor before the door, and the spot where they're gone
        self.growth, self.grown = None, lambda: None     # a home.Growth, and what to do when it's over
        self.ready = lambda: True                        # (Home: whether anyone can see it already)

    def wet(self, a, b):
        return False

    def height(self, a, b):
        return 0

    def other(self):
        return next(who for who in self.people if who is not self.played)

    @property
    def present(self):
        return [self.played] if self.away else self.people

    # ---- in and out
    def leave(self):
        """The other one feels like going over to the other side."""
        other = self.other()
        other.goal = None
        self.trip = Trip("go", way((other.a, other.b), self.sill, self.room, self.solids))

    def arrive(self):
        """And here they come."""
        other = self.other()
        (other.a, other.b), other.shown, other.pose, other.z = self.beyond, 0., None, 0.
        other.goal, other.left = None, self.sill[0]-self.sill[1] < self.beyond[0]-self.beyond[1]
        self.away, self.trip = False, Trip("enter")

    def gone(self):
        self.away, self.trip, self.back = True, None, self.rng.uniform(*AWAY)
        self.other().shown = 1.

    def settle(self):
        """Something else comes up: be here, or not."""
        trip, other = self.trip, self.other()
        if trip and trip.stage == "leave":
            self.gone()
        elif trip and trip.stage == "enter":
            (other.a, other.b), other.shown = self.sill, 1.
        self.trip = None

    def travel(self, dt):
        """A step of their Trip."""
        trip, other = self.trip, self.other()
        trip.t += dt
        if trip.stage == "go":
            da, db = trip.path[0][0]-other.a, trip.path[0][1]-other.b
            if math.hypot(da, db) < .15:
                trip.path.pop(0)
                if not trip.path:
                    self.trip = Trip("leave")
                    other.facing = (1., -1.)
                    other.left = self.beyond[0]-self.beyond[1] < self.sill[0]-self.sill[1]
            else:
                other.move(dt, (da-db)/2, (da+db)/2, self.room, (), SPEED*.55, self.solids)
                if trip.t > 20:              # something is in the way: another time
                    self.trip = None
            return
        k = min(1, trip.t/THROUGH)
        inward = trip.stage == "enter"
        (a0, b0), (a1, b1) = (self.beyond, self.sill) if inward else (self.sill, self.beyond)
        other.a, other.b, other.shown = a0 + (a1-a0)*k, b0 + (b1-b0)*k, k if inward else 1-k
        other.z = 3*math.sin(math.pi*k)
        if k == 1:
            other.z = other.va = other.vb = 0.
            other.shown, self.trip, other.rest = 1., None, self.rng.uniform(.3, 1.5)
            if not inward:
                self.gone()

    def far(self):
        """How many tiles the other one would have to walk to you, or None."""
        if self.away:
            return None
        me, other = self.played, self.other()
        spots = [(other.a, other.b), *way((other.a, other.b), (me.a, me.b), self.room, self.solids)]
        return sum(math.dist(p, q) for p, q in zip(spots, spots[1:]))

    def joins(self):
        """Whether they join in by themselves: less and less likely the
        farther away they are."""
        far = self.far()
        return far is not None and self.rng.random() < max(SELDOM, JOIN - FADES*far)

    def somewhere(self, who):
        """Put somebody on a free spot, as if they had been about."""
        for _ in range(200):
            who.a, who.b = (self.rng.uniform(.5, side-.5) for side in self.room)
            if not blocked(who.a, who.b, self.room, self.solids) and not self.height(who.a, who.b):
                return

    def aside(self):
        """Nobody stands inside of a piece that was just put there."""
        for who in self.people:
            if blocked(who.a, who.b, self.room, self.solids):
                free = [(i*.25, j*.25) for i in range(round(self.room[0]/.25)) for j in range(round(self.room[1]/.25))
                        if not blocked(i*.25, j*.25, self.room, self.solids)]
                who.a, who.b = min(free, key=lambda p: math.dist(p, (who.a, who.b)))

    def switch(self):
        self.played.goal, self.played.rest = None, 2.
        self.played = self.other()

    def step(self, dt, ways):
        if self.growth:                      # everybody stands and watches
            sound = self.growth.step(dt) if self.ready() else None
            if sound:
                tui.sfx(sound)
            note = self.growth.chime()
            if note:
                self.ear.make(f"tile{note}")
            if self.growth.over:
                self.growth = None
                self.grown()
            return
        if self.arranging:                   # they stand still meanwhile
            return
        self.ear.hear(self, dt)
        me, other = self.played, self.other()
        right, down = ("right" in ways) - ("left" in ways), ("down" in ways) - ("up" in ways)
        if self.patted:
            right = down = 0                 # (nobody walks off from under it)
        self.glad = max(0., self.glad-dt)
        if self.together:
            if (right or down) and not self.together.over:
                self.together.stop()
            if not self.together.step(dt, self):
                if self.together.name == MEET and self.together.book is CHATS:
                    self.said = self.together.scene
                elif self.together.name == MEET:
                    self.last = self.together.scene
                self.together = None
        if self.call:
            self.call.step(dt, self)
            if self.call.over:
                self.call = None
        if self.trip:
            self.travel(dt)
        elif self.away and not self.call:
            self.back -= dt
            if self.back <= 0:
                self.arrive()
        self.pat(dt)
        def busy(who):
            return bool(who is other and (self.away or self.trip) or self.together and self.together.busy(who) or self.call and self.call.busy(who))
        if not busy(me):
            me.move(dt, right, down, self.room, (), SPEED*(WADE if self.wet(me.a, me.b) else 1), self.solids)
            if not busy(other):
                self.make_way(me, other, dt)
            if not self.away and not self.trip:
                me.around(other, self.room, self.solids)
        if not busy(other):
            if other.goal is None and other.rest <= dt and self.rng.random() < LEAVES and not self.patted:
                self.leave()
                other.rest = 2.
                return self.look()
            other.stroll(dt, self.rng, self.room, (me,), self.solids)
        self.look()

    def pat(self, dt):
        """The player's hand on the head of the one they play."""
        pat = self.patted
        if not pat:
            return
        who = pat.who
        if pat.step(dt):
            self.ear.make("pat")
        if pat.over or (self.together and self.together.moving(who)):
            self.patted, who.squish = None, 0
            if not self.together:
                who.pose = None
            return
        who.squish = pat.squish
        if not (self.together and who.pose):
            who.va = who.vb = 0.
            who.pose = Pose(stand=True)
        who.pose = pat.face(who.pose)

    def make_way(self, me, other, dt):
        """The one you don't play steps aside when you walk into them."""
        da, db = other.a-me.a, other.b-me.b
        d = math.hypot(da, db)
        if me.moving and 0 < d < .62 and da*me.facing[0] + db*me.facing[1] > 0:
            other.goal, other.rest = None, 1.
            other.va, other.vb = da/d*SPEED, db/d*SPEED
            other.push(dt, self.room, self.solids)

    def look(self):
        """Find what the one you play stands in front of."""
        me, best = self.played, None
        if self.together or self.call and self.call.busy(me):
            self.front, self.label = None, ("", False)
            return
        for spot, box in self.spots.items():
            a, b = box.nearest(me.a, me.b)
            da, db = a-me.a, b-me.b
            d = math.hypot(da, db)
            if d > REACH:
                continue
            ahead = (da*me.facing[0] + db*me.facing[1])/d if d > .02 else 1     # (standing on it)
            if ahead > .35 and (best is None or d - .4*ahead < best[0]):
                best = d - .4*ahead, spot
        da, db = self.other().a-me.a, self.other().b-me.b
        d = math.hypot(da, db)
        ahead = (da*me.facing[0] + db*me.facing[1])/d if d else 1
        if not self.away and (not self.trip or self.trip.stage == "go") and d < MET and ahead > .5 and (best is None or d - .3 - .4*ahead < best[0]):
            best = 0, MEET
        spot = best and best[1]
        self.label = self.name(spot) if spot else ("", False)
        self.front = spot


def tile(name, a, b, inset=.06):
    ware = WARES[name]
    return Box(a+inset, a+ware.wide-inset, b+inset, b+ware.long-inset)


def pool(rings=0):
    """The land and water of a yard that has grown this many rings."""
    off = RINGS - rings
    return tuple(row[off:len(row)-off] for row in LAND[off:len(LAND)-off])


def inside(options, played=0, rings=0, extras=(), moved=None):
    """The room. options: service -> its tui.Option; rings: how often it grew;
    extras: ((name in EXTRAS, a, b), ...), counted like INSIDE; moved: name of
    a station -> (its name as it is turned, a, b), or None: it isn't there."""
    things, solids, spots = [], [], {}
    room, mid = ROOM + 2*rings, 3 + rings
    # where these are reached: the mirror hangs on the wall, the way out floats beyond the edge
    reached = {"mirror": Box(-.02, 0, mid+.1, mid+.9), "threshold": Box(room, room+.02, mid, mid+1)}
    service = {ware: label for label, ware in STATIONS.items()
               if label in options or label == "Hearth"}
    for name, (a, b) in INSIDE.items():
        what = (moved or {}).get(name, (name, a, b))
        if what is None:
            continue
        a, b = what[1:]
        a, b = a + {"mirror": 0, "threshold": 2*rings}.get(name, rings), b + rings
        label = DOOR if name == "threshold" else service.get(name)
        if name in LOCKED and (label is None or options[label].fn is None):
            continue
        things.append((what[0], label, a+.5, b+.5))
        box = reached.get(name) or (Round(a+.5, b+.5, .86) if name == "hearth" else tile(what[0], a, b))
        if name not in reached:
            solids.append(box)
        if label:
            spots[label] = box
    for name, a, b in extras:
        label = EXTRAS[base(name)][0]
        things.append((name, label, a+rings+.5, b+rings+.5))
        spots[label] = tile(name, a+rings, b+rings)
        solids.append(spots[label])
    people = [Walker("clest", 5.3+rings, 3.6+rings, True), Walker("pine", 2.2+rings, 4.4+rings)]
    place = Place(tuple(things), room, solids, spots, people, played)
    place.sill, place.beyond = (room-.35, mid+.5), (room+.45, mid+.5)
    return place


class Outside(Place):
    def wet(self, a, b):
        last = len(self.rows)-1
        return (self.rows[min(last, int(b))][min(last, int(a))] == "W" and not self.flower.height(a, b) and
                all(math.hypot(a-x, b-y) > r for x, y, r in self.pads))

    def height(self, a, b):
        return LIFT*self.flower.height(a, b)


def outside(options, played=0, rings=0, extras=(), moved=None):
    from window import homeware
    rows = pool(rings)
    n, on = len(rows), rings + .5            # (.5: the middle of a tile)

    def there(a, b):
        return .45 < a < n-.45 and .45 < b < n-.45
    pads = [(i, a+on, b+on) for i, (a, b) in enumerate(PADS) if there(a+on, b+on)]
    things = [(f"pad {i}", None, a, b) for i, a, b in pads]
    for name, a, b in (*OUTSIDE, *GROVE):
        if name == "lantern":                # (always at the edge, straight from the door)
            things.append((name, "Leave", a+on+rings, b+on))
        elif there(a+on, b+on):
            things.append((name, None, a+on, b+on))
    taken = [tile(name, a+rings, b+rings, -.3) for name, a, b in extras]        # nothing grows there
    things = [t for t in things if not any(box.hits(t[2], t[3], 0) for box in taken)]
    solids = []
    for name, _, a, b in things:
        if name in WIDTH:
            solids.append(Round(a, b, WIDTH[name]))
        elif name in homeware.CROPS:
            solids.append(tile(name, a-.5, b-.5))
    ca, cb = HUT[0]+on, HUT[1]+on
    things += [("flower", None, ca, cb), ("door", DOOR, ca, cb)]
    flower = Flower(ca, cb, 2.5)
    lamp = next(t for t in things if t[0] == "lantern")
    spots = {DOOR: Box(ca+1.2, ca+1.25, cb-.4, cb+.4), "Leave": Box(lamp[2]-.1, lamp[2]+.1, lamp[3]-.1, lamp[3]+.1)}
    for name, a, b in extras:
        label = EXTRAS[base(name)][0]
        things.append((name, label, a+on, b+on))
        spots[label] = tile(name, a+rings, b+rings)
        solids.append(spots[label])
    place = Outside(tuple(things), n, solids + [flower], spots,
                    [Walker("clest", 6.2+rings, 4.1+rings), Walker("pine", 5.9+rings, 6.3+rings)], played)
    place.sill, place.beyond = (ca+1.6, cb), (ca+1.1, cb)
    place.flower, place.rows, place.pads = flower, rows, [(a, b, PAD_SIZE[i]) for i, a, b in pads]
    return place


def place_has(now):
    """Whether there is a piece to pick up where an Arranging points."""
    return bool(now.under())


class Home:
    """Stands in for the menu of services in lotus.run."""

    def __init__(self, scr, game, options, frame, info):
        self.scr, self.game, self.frame, self.info = scr, game, frame, info
        self.options = {o.label: o for o in options if o.selectable}
        self.faces = {"clest": icons.portrait(["clest"]), "pine": icons.portrait(["pine"])}
        self.window = tui.core.backend
        self.shown = None
        frame.glass = 0
        self.keys = tui.Panel(scr, 0, 0, 1, 1, title="Keys", border="round", border_color="gray", layout=lambda c, r: geom(c, r)["keys"],
                              on_draw=self.draw_keys)
        self.quest = tui.Panel(scr, 0, 0, 1, 1, title="Quest", border="round", border_color="gray",
                               layout=lambda c, r: geom(c, r)["quest"], on_draw=self.draw_quest)
        info.footer = None                   # (it has a panel of its own here)
        tui.core.new_place()
        self.stood = {}                      # who stayed on the other side: where they stood, seen from the middle
        self.place = self.build(False)
        frame.on_draw = lambda p: self.draw()
        frame.add_ticker(self.tick)

    # ---- the places
    def locked(self, name):
        """Whether a station isn't there yet."""
        return name in LOCKED and any(ware == name and (label not in self.options or self.options[label].fn is None)
                                      for label, ware in STATIONS.items())

    def furniture(self, out):
        """What can be moved on this side of the door: name -> [a, b, how it is
        turned], or None if it's put away."""
        first = FIRST_OUTSIDE if out else FIRST_EXTRAS if lotus.rings(self.game, "Room") else ()
        if not out:
            first = *((name, a, b) for name, (a, b) in INSIDE.items() if name not in FIXED and not self.locked(name)), *first
        moved = lotus.state(self.game).get("furniture", {})
        found = {name: moved.get(name, [a, b]) for name, a, b in first}
        # (a save may have a piece turned a way that is switched off, homeware.BACK_SIDES)
        return {name: spot and [*spot[:2], [*spot, 0][2] % turns(name)] for name, spot in found.items()}

    def store(self, name, spot):
        """(It is saved once they are done.)"""
        lotus.state(self.game).setdefault("furniture", {})[name] = spot

    def reserved(self, rings):
        """Tiles of the room that a station gets once it's unlocked."""
        return {(INSIDE[name][0]+rings, INSIDE[name][1]+rings) for name in LOCKED if self.locked(name)}

    def build(self, out, played=0, without=None, extra=None):
        """without: the piece that isn't there now; extra: (name, a, b) of one
        that is, its name as it is turned."""
        what, own = "Garden" if out else "Room", self.furniture(out)
        rings, seen = lotus.rings(self.game, what), lotus.rings_seen(self.game, what)
        def make(options, played, rings):
            there = {name: (turned(name, spot[2]), *spot[:2]) for name, spot in own.items() if spot and name != without}
            if extra:
                there[base(extra[0])] = extra
            extras = tuple(what for name, what in there.items() if name in EXTRAS) if out or rings else ()
            moved = {name: there.get(name) for name in own if name not in EXTRAS}
            return (outside if out else inside)(options, played, rings, extras, moved)
        place = make(self.options, played, rings)
        place.name, place.out, place.rings = self.name, out, rings
        if seen < rings:                     # it starts as it was, and grows before their eyes
            place.growth, place.before = Growth(rings-seen, place.room[0]), make(self.options, played, seen)
            place.grown = lambda: lotus.saw_rings(self.game, what, rings)
            place.ready = lambda: not getattr(self.window, "change", None)
        if played:                           # the one you play comes through the door
            clest, pine = place.people
            clest.a, clest.b, pine.a, pine.b = pine.a, pine.b, clest.a, clest.b
            pine.left = clest.left
        place.aside()
        return place

    def name(self, spot):
        if spot == DOOR:
            return ("Go inside" if self.place.out else "Go outside"), True
        if spot == "Hearth":
            return spot, any(self.options[label].enabled for label in HEARTH)
        if spot == MEET:
            return self.place.other().name.capitalize(), True
        if spot not in self.options:
            return spot, True                # one of EXTRAS
        option = self.options[spot]
        return spot, option.enabled

    def item(self, place):
        look = mainhud.LOOKS.get(self.game.stage(), "day")
        def ground(p):
            return {"things": p.things, **({"outside": p.rows} if place.out else {"inside": p.room[0]})}
        item = {"kind": "home", "look": look, "faces": self.faces, "live": place, **ground(place)}
        return {**item, "before": ground(place.before)} if place.growth else item

    def through_the_door(self):
        old = self.place
        old.settle()
        other, was_away = old.other(), old.away
        tui.sfx("open")
        tui.core.new_place()
        self.place = place = self.build(not old.out, old.people.index(old.played))
        if was_away:                         # they were here all along
            self.appear(place, other)
        else:                                # they stay behind, and follow when they feel like it
            far = math.dist((other.a, other.b), (old.played.a, old.played.b))
            self.remember(old, other)
            place.away, place.back = True, 1 + far*place.rng.uniform(.8, 4)
        self.window.pulse = place.step

    def remember(self, place, who):
        mid = place.room[0]/2
        self.stood[who.name] = place.out, who.a-mid, who.b-mid, who.left

    def appear(self, place, who):
        """Somebody who has been in this place for a while: where they were
        last seen in it, or somewhere."""
        one = next(w for w in place.people if w.name == who.name)
        out, a, b, left = self.stood.pop(who.name, (None, 0, 0, False))
        mid = place.room[0]/2
        if out == place.out and not blocked(a+mid, b+mid, place.room, place.solids):
            one.a, one.b, one.left = a+mid, b+mid, left
        else:
            place.somewhere(one)

    def swap(self):
        """Play the other one, wherever they are."""
        old = self.place
        old.settle()
        if not old.away:
            old.switch()
            return
        me, other = old.played, old.other()
        self.remember(old, me)
        tui.core.new_place()
        self.place = place = self.build(not old.out, old.people.index(other))
        self.appear(place, other)
        place.away, place.back = True, place.rng.uniform(*AWAY)
        self.window.pulse = place.step

    def grow(self):
        """After a level up there may be more room; everybody stays where
        they were, seen from the middle."""
        old = self.place
        new = self.build(old.out, old.people.index(old.played))
        more = new.rings - old.rings
        if not more:
            return
        for who, was in zip(new.people, old.people):
            who.a, who.b, who.left, who.facing = was.a+more, was.b+more, was.left, was.facing
        new.away, new.back = old.away, old.back
        new.aside()
        tui.core.new_place()
        self.place = new

    def rearrange(self, without=None):
        """The furniture changed: the same place and people, right away."""
        old = self.place
        self.place = new = self.build(old.out, old.people.index(old.played), without)
        for who, was in zip(new.people, old.people):
            who.a, who.b, who.left, who.facing = was.a, was.b, was.left, was.facing
        new.aside()
        for name in ("away", "back", "last", "said", "refused", "camera"):
            if hasattr(old, name):
                setattr(new, name, getattr(old, name))
        self.window.pulse = new.step

    def arrange(self):
        """Move the furniture of this place."""
        place = self.place
        place.settle()
        for who in place.people:
            who.va = who.vb = 0.
        tui.sfx("select")
        place.arranging = Arranging(self, self.furniture(place.out))
        self.light_up()

    def light_up(self):
        """While arranging: the piece that is chosen."""
        place, now = self.place, self.place.arranging
        if now:
            thing = None if now.held else now.under()
            place.front = thing and thing[1]
            place.label = PIECES.get(now.name or thing and base(thing[0]), ""), True

    def arranged(self):
        """Done: keep it."""
        self.place.arranging = None
        self.game.save_now()

    # ---- drawing
    def stamp(self):
        place, now = self.place, self.place.arranging        # (other threads may end it: look only once)
        return place, place.growth, place.front, place.label, place.played, self.game.stage(), self.alone(), now and now.stamp

    def alone(self):
        """Whether the one you play has a piece of furniture to themselves."""
        together = self.place.together       # (the window's thread may end it: look only once)
        return bool(together and together.alone and not together.over)

    def draw(self):
        self.shown = self.stamp()
        place, front, now = self.place, self.place.front, self.place.arranging
        self.frame.art = [self.item(place)]
        option = self.options.get(front)
        if now:
            self.info.title = "Furniture"
            self.info.redraw_frame()
            self.info.show(place.label[0] or "Choose a piece", now.words())
        elif option:
            self.info.title = front
            self.info.redraw_frame()
            self.info.show(option.desc, option.details)
        elif front == "Hearth":
            self.info.title = front
            self.info.redraw_frame()
            self.info.show("The heart of the Lotus.", "Feed it materials to level it up, or give it a seed to grow.")
        elif front in dict(EXTRAS.values()):
            self.info.title = front
            self.info.redraw_frame()
            self.info.show(dict(EXTRAS.values())[front], "Sit down together.")
        elif front == MEET:
            self.info.title = self.name(MEET)[0]
            self.info.redraw_frame()
            self.info.show("Right here with you.", "Spend a moment together.")
        elif place.growth:
            self.info.title = "Lotus"
            self.info.redraw_frame()
            self.info.show("The Lotus is growing.", "Its garden is getting bigger." if place.out else "Its room is getting bigger.")
        else:
            self.info.title = "Lotus"
            self.info.redraw_frame()
            self.info.show("Out by the pool." if place.out else "Inside the Lotus.",
                           "Walk up to something to use it.")
        self.draw_quest(self.quest)
        self.draw_keys(self.keys)
        if hasattr(self.window, "prepare") and not now:  # the other side of the door
            size = self.frame.iw, self.frame.ih
            self.window.prepare("home", [(self.item(self.build(not place.out)), size), (self.turned_pieces(), size)])

    def turned_pieces(self):
        """Every piece turned every way, so that none has to be drawn while
        it is in their hands."""
        things = tuple((turned(name, way), None, 3.5, 3.5) for name in PIECES for way in range(turns(name)))
        return {"kind": "home", "look": "day", "inside": ROOM, "things": things}

    def draw_keys(self, p):
        if self.shown is None:
            return
        p.clear_content()
        other = self.place.other().name.capitalize()
        rows = [("Arrows", "walk"), ("Enter", "use"), ("Tab", f"play {other}"), ("C", f"call {other}"), ("H", "headpat"), ("F", "furniture"), ("I", "Inventory"), ("P", "Status"),
                ("Esc", "Leave")]
        if self.alone():
            rows = [("Enter", "do something"), ("C", f"call {other}"), ("H", "headpat"), ("Arrows", "get up"), ("Esc", "Leave")]
        now = self.place.arranging
        if now:
            stored = [("Tab", "get one out")] if now.stored() else []
            if now.held:
                rows = [("Arrows", "move it"), ("R", "turn it"), ("Enter", "set it down"), *([("X", "put it away")] if now.name in EXTRAS else []),
                        *(stored if now.fresh else []), ("Esc", "never mind")]
            else:
                rows = [("Arrows", "choose"), *([("Enter", "pick it up")] if place_has(now) else []), *stored, ("Esc", "Done")]
        rows = [(key, what) for key, what in rows if now or KEYS.get(key.lower(), "Leave") in self.options]
        for i, (key, what) in enumerate(rows):
            p.write(p.ih - len(rows) + i, key, fg="white", bold=True, col=1)
            p.write(p.ih - len(rows) + i, what, fg="gray", col=9)

    def draw_quest(self, p):
        p.clear_content()
        quests = self.game.main_quest_info()     # one, or the main and a side quest
        rows = []
        for heading, body in [quests] if isinstance(quests, tuple) else quests:
            rows += [(line, "yellow") for line in tui.wrap(heading, p.iw-2)]
            rows += [(line, None) for part in body.split("\n") for line in tui.wrap(part, p.iw-2)]
        if len(rows) > p.ih:
            rows = rows[:p.ih-1] + [("…", None)]
        for row, (line, color) in enumerate(rows):
            p.write(row, line, fg=color, bold=bool(color), col=1)

    def tick(self, now):
        if self.shown == self.stamp():
            return False
        self.draw()
        return True

    # ---- keys
    def use(self, label):
        """Run a service, as the list of the terminal does."""
        option = self.options.get(label)
        extra = next((thing for thing in self.place.things if thing[1] == label and base(thing[0]) in EXTRAS), None)
        if self.place.call and (extra or option or label in (MEET, "Hearth")):      # (you have something better to do)
            self.place.call.finish(self.place)
            self.place.call = None
        if label == MEET:
            self.place.settle()
            self.place.together = Together.meet(self.place, self.place.last)
            tui.sfx("select" if self.place.together else "error")
            return None
        if extra:
            tui.sfx("select")
            name, _, a, b = extra
            self.place.settle()
            self.place.together = Together(name, a, b, self.place, alone=not self.place.joins())
            return None
        if label == "Hearth" and self.name(label)[1]:
            option = tui.Option(label, self.hearth)
        if option is None:
            return None
        if not option.enabled:
            tui.sfx("error")
            return None
        tui.sfx("select")
        self.window.pulse = None             # they stand still meanwhile
        for who in self.place.people:
            who.va = who.vb = 0.
        try:
            return option.fn() if option.fn else None
        finally:
            self.grow()
            self.window.pulse = self.place.step

    def call(self):
        """Over here!"""
        place = self.place
        if place.call or place.patted or place.together and not place.together.settled:
            return
        place.call = Call(place)
        tui.sfx("select")

    def hearth(self):
        """Ask which of the Hearth's two services it shall be."""
        from testcontent import lotusmenus
        result = lotusmenus.Choice(self.scr, [self.options[label] for label in HEARTH], "Hearth",
                                   escape_returns=BACK).run()
        return None if result == BACK else result    # (-1: the rental ran out)

    def run(self):
        self.window.pulse = self.place.step
        try:
            while True:
                with self.scr.lock:
                    self.draw()
                    self.scr.render()
                key = tui.read_key().lower()
                result = None
                if self.place.growth and key != "esc":
                    continue
                if self.place.arranging:
                    self.place.arranging.key(key)
                    self.light_up()
                    continue
                if key == PAT:
                    if self.place.patted:
                        self.place.patted.press()
                    else:
                        self.place.patted = Pat(self.place.played)
                elif key == CALL:
                    self.call()
                elif key in ("enter", " "):
                    front = self.place.front
                    if self.place.patted or self.place.call and self.place.call.busy(self.place.played):
                        continue
                    if self.alone():
                        if self.place.together.settled and not self.place.call:
                            tui.sfx("move")
                            self.place.together.act(self.place.rng)
                    elif self.place.together:
                        self.place.together.over or self.place.together.stop()
                    elif front == DOOR:
                        self.through_the_door()
                    elif front:
                        result = self.use(front)
                elif (self.place.together or self.place.patted or self.place.call) and key != "esc":
                    continue                 # (they are busy)
                elif key == "tab":
                    tui.sfx("move")
                    self.swap()
                elif key == ARRANGE:
                    self.arrange()
                elif key in KEYS:
                    result = self.use(KEYS[key])
                elif key == "esc":
                    tui.sfx("back")
                    result = -1
                if isinstance(result, (int, float)) and result < 0:
                    return result
        finally:
            if self.place.arranging:
                self.arranged()
            self.window.pulse = None
            self.frame.remove_ticker(self.tick)
            self.frame.on_draw = None
            self.keys.close()
            self.quest.close()
            tui.core.new_place()
