"""Arranging the furniture of the Lotus home (homehud.py): F, and then the
arrows choose a tile and Enter picks up what stands there. In their hands, the
arrows carry it from tile to tile, R turns it, Enter sets it down, X puts it
away and Esc puts it back. Tab gets out what was put away. Stations can be
moved and turned too, but not put away.

A piece fits where its tiles are free and dry, if afterwards everything can
still be walked to, every seat can be reached and no corner is walled off.
Spots are counted like homehud.INSIDE, so that they stay when a place grows.
"""
import math
from collections import namedtuple
from functools import lru_cache

import tui
from window.homeware import CROPS, WARES, base, turned, turns
from window.together import SEATS, seats
from window.walk import BODY, NEAR, Round, blocked

GRID = .25                                   # as fine as walk.way looks for a way
WAYS = {"right": (1, 0), "left": (-1, 0), "down": (0, 1), "up": (0, -1)}
AWAY, TURN = "x", "r"
Spot = namedtuple("Spot", "a b")
Look = namedtuple("Look", "held ware a b why wide long middle")      # what the window draws of an Arranging


@lru_cache(4000)
def covers(kind, solid):
    """The spots of the grid where nobody can stand because of it."""
    a0, a1, b0, b1 = ((solid.a-solid.r, solid.a+solid.r, solid.b-solid.r, solid.b+solid.r) if isinstance(solid, Round) else solid)
    return frozenset((i, j) for i in range(math.floor(a0/GRID)-1, math.ceil(a1/GRID)+2)
                     for j in range(math.floor(b0/GRID)-1, math.ceil(b1/GRID)+2) if solid.hits(i*GRID, j*GRID, NEAR+.03))


@lru_cache(8)
def floor(room):
    n = round(room/GRID)
    return frozenset((i, j) for i in range(n+1) for j in range(n+1)
                     if BODY <= i*GRID <= room-BODY and BODY <= j*GRID <= room-BODY)


def walks(place):
    """(the spots that lead to the door, those that don't)"""
    free = floor(place.room[0]).difference(*(covers(type(s), s) for s in place.solids))
    first = min(free, key=lambda p: math.dist((p[0]*GRID, p[1]*GRID), place.sill))
    found, todo = {first}, [first]
    while todo:
        i, j = todo.pop()
        for to in ((i+x, j+y) for x in (-1, 0, 1) for y in (-1, 0, 1)):
            if to in free and to not in found:
                found.add(to)
                todo.append(to)
    return found, free-found


def near(spots, a, b, far):
    """Whether one of the spots is that close to (a, b)."""
    n = math.ceil(far/GRID)
    i0, j0 = round(a/GRID), round(b/GRID)
    return any((i, j) in spots and math.dist((i*GRID, j*GRID), (a, b)) <= far
               for i in range(i0-n, i0+n+1) for j in range(j0-n, j0+n+1))


def shut(place, before):
    """What is wrong with a place that got a piece, or None. before: the
    spots that were walled off without it."""
    from testcontent.homehud import PIECES
    found, lost = walks(place)
    if not near(found, *place.sill, .3):
        return "It blocks the door."
    names = {spot: PIECES.get(base(name), spot) for name, spot, _, _ in place.things}
    for spot, box in place.spots.items():
        if not any(math.dist((i*GRID, j*GRID), box.nearest(i*GRID, j*GRID)) <= .5 for i, j in found):
            return "It blocks the door." if spot == "door" else "It blocks the way to the mirror." if spot == "Skills" else \
                f"Nobody could get to the {names.get(spot, spot).lower()}."
    for name, spot, a, b in place.things:
        for seat in seats(name).values():
            if not any(not blocked(a+x, b+y, place.room, place.solids) and near(found, a+x, b+y, .3) for x, y in seat.doors):
                return f"No room to get on the {spot.lower()}."
    return "It walls off a corner." if lost - before else None


class Arranging:
    """home: a homehud.Home; own: name -> [a, b, turn], or None if it's put
    away. While something is `held`, (a, b) is its first tile and `name` what
    it is; or else (a, b) is the tile that is being chosen.

    Keys change it in the game's thread while the window's thread draws, so
    the window only reads `look`: it never changes, and a new one takes its
    place once a key is done."""

    def __init__(self, home, own):
        self.home, self.own = home, own
        self.held, self.name, self.way, self.why = False, None, 0, None
        self.fresh = False                   # whether it came out of storage just now
        place = home.place
        front = next((name for name, spot, _, _ in place.things if spot and spot == place.front and base(name) in own), None)
        if front:
            self.a, self.b, _ = own[base(front)]
        else:
            self.a, self.b = int(place.played.a) - place.rings, int(place.played.b) - place.rings
        self.look = self.looks()

    def looks(self):
        return Look(self.held, self.ware if self.held else None, self.a, self.b, self.why, *self.size(), self.middle)

    @property
    def stamp(self):
        return self.name, self.a, self.b, self.way, self.held, self.why, len(self.stored())

    @property
    def ware(self):
        return turned(self.name, self.way)

    def stored(self):
        return [name for name, spot in self.own.items() if spot is None]

    def under(self):
        """The thing of the place that stands on the chosen tile, or None."""
        place = self.home.place
        for thing in place.things:
            name, _, a, b = thing
            if base(name) in self.own:
                ware = WARES[name]
                if 0 <= self.a+place.rings - int(a) < ware.wide and 0 <= self.b+place.rings - int(b) < ware.long:
                    return thing
        return None

    def words(self):
        """What the Info panel says."""
        if self.held:
            return self.why or "It fits here."
        if self.under():
            return "Enter picks it up."
        place = self.home.place
        if not place.out and (self.a, self.b) == (3, 3):
            return "The Hearth stays where it is."
        return "Nothing here to move."

    @property
    def middle(self):
        """The spot under it (the view follows it)."""
        rings, (w, h) = self.home.place.rings, self.size()
        return Spot(self.a + rings + w/2, self.b + rings + h/2)

    def size(self):
        if not self.held:
            return 1, 1
        ware = WARES[self.ware]
        return ware.wide, ware.long

    def range(self):
        """The first and the last tile that it may start on, a and b."""
        place = self.home.place
        return [(-place.rings, round(place.room[0]) - place.rings - size) for size in self.size()]

    def go(self, a, b):
        """There, or as near as the edges let it. Returns whether it moved."""
        (a0, a1), (b0, b1) = self.range()
        was = self.a, self.b
        self.a, self.b = min(a1, max(a0, a)), min(b1, max(b0, b))
        if self.held:
            self.why = self.problem(self.a, self.b)
        return (self.a, self.b) != was

    def somewhere(self):
        """The nearest spot where it fits, or the middle."""
        (a0, a1), (b0, b1) = self.range()
        spots = sorted(((a, b) for a in range(a0, a1+1) for b in range(b0, b1+1)), key=lambda p: math.dist(p, (self.a, self.b)))
        return next((spot for spot in spots if not self.problem(*spot)), ((a0+a1)//2, (b0+b1)//2))

    def problem(self, a, b):
        """Why it can't stand there, or None."""
        place = self.home.place
        w, h = self.size()
        a0, b0 = a+place.rings, b+place.rings
        mine = {(i, j) for i in range(a0, a0+w) for j in range(b0, b0+h)}
        if mine & self.taken(place):
            return "Something is there."
        for round_ in (s for s in place.solids if isinstance(s, Round) and s.r > .5):       # the Hearth, the Lotus
            x, y = min(a0+w, max(a0, round_.a)), min(b0+h, max(b0, round_.b))
            if math.dist((x, y), (round_.a, round_.b)) < round_.r-.15:
                return "Something is there."
        if place.out and any(place.rows[j][i] != "L" for i, j in mine):
            return "It needs dry ground."
        if not place.out and (round(place.room[0])-1, 3+place.rings) in mine:
            return "It blocks the door."
        if not place.out and mine & self.home.reserved(place.rings):
            return "A station will stand here."
        return shut(self.home.build(place.out, extra=(self.ware, a, b), without=self.name), self.before)

    def taken(self, place):
        """Tiles where something stands. (Wild plants give way.)"""
        out = set()
        for name, spot, a, b in place.things:
            if name in CROPS or spot and name not in ("mirror", "threshold", "door"):
                ware = WARES[name]
                out |= {(int(a)+i, int(b)+j) for i in range(ware.wide) for j in range(ware.long)}
        return out

    # ---- keys
    def key(self, key):
        """One key press. The home saves once it is over."""
        self.press(key)
        self.look = self.looks()

    def press(self, key):
        if key in WAYS:
            da, db = WAYS[key]
            if self.go(self.a+da, self.b+db):
                tui.sfx("move")
        elif key == "tab" and self.stored() and (self.fresh or not self.held):
            stored = self.stored()
            self.take(stored[(stored.index(self.name)+1) % len(stored)] if self.held else stored[0])
        elif key in ("enter", " "):
            thing = self.under()
            if self.held and not self.why:
                self.set_down([self.a, self.b, self.way])
                self.home.place.ear.set_down(base(self.under()[0]))
            elif not self.held and thing:
                self.take(base(thing[0]))
            else:
                tui.sfx("error")
        elif key == TURN and self.held:
            self.way = (self.way+1) % turns(self.name)
            self.go(self.a, self.b)
            self.home.place.ear.make("swish")
        elif key == AWAY and self.held and self.own[self.name] is not None:
            if self.name in SEATS:
                self.home.place.ear.make("swish")
                self.set_down(None)
            else:
                tui.sfx("error")             # (they need all of the stations)
        elif key == "esc":
            tui.sfx("back")
            if self.held:                    # back to where it was
                spot = self.own[self.name]
                if spot:
                    self.a, self.b, _ = spot
                self.show()
            else:
                self.home.arranged()

    def take(self, name):
        spot = self.own[name]
        self.name, self.held, self.fresh = name, True, spot is None
        self.home.rearrange(name)
        self.home.place.arranging = self
        self.before = walks(self.home.place)[1]
        self.way = spot[2] if spot else 0
        self.go(*(spot[:2] if spot else self.somewhere()))
        self.home.place.ear.make("pop")

    def set_down(self, spot):
        self.own[self.name] = spot
        self.home.store(self.name, spot)
        self.show()

    def show(self):
        """Nothing is in their hands any more."""
        self.held, self.name, self.why, self.fresh = False, None, None, False
        self.home.rearrange()
        self.home.place.arranging = self
