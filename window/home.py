"""The Lotus home as a place to walk in: the room inside, the pool outside.

An item: {"kind": "home", "look": time of day,
  "inside": tiles along a side, or "outside": ("LWW...", ...) rows of land and water,
  "things": ((name in homeware.WARES, its spot, a, b), ...) by their first tile's
  middle, "faces": {"clest": cells, "pine": cells},
  "live": what changes from frame to frame, read here every time:
      .people [walk.Walker], .present (those who are here), .played (one of them), .front (a spot or None),
      .label (text, enabled), .bond and .glad (how close they are: bud.py), .wet(a, b), .height(a, b) in art pixels}

It is dark there, and every lamp, fire and glowing plant lights what is around
it: homeware.py draws in full daylight, stage() multiplies that by the light
that falls on it, once per time of day. The fires, the flicker of the lamps and
the sparks in the air are drawn anew each time, and so are the people, who are
placed by the window's own pixels, so that they glide.

Growing: while live.growth is a Growth, "before" holds the smaller place it was
({"inside" or "outside", "things"}). Walls and whatever stands somewhere else
now fade, new tiles come up around the old ones, and the new walls fade in. All
of that is cut from the two finished pictures.
"""
import math

import pygame

from . import attacks, bud, homeware, moves, strides, wield
from .art import glow
from .hand import OVER, hand
from .homeware import GLINTS, H, W, WARES, WATER
from .land import dim, mix
from .loading import Shelf
from .together import BEHIND, MEET
from .text import PAPER

PICK, WHITE, GRAY = (242, 200, 74), (240, 240, 240), (150, 150, 156)
YES, NO = (120, 214, 130), (226, 84, 84)      # where a carried piece fits, and where not
DARK = {"in": (.36, .33, .44), "day": (.72, .72, .76), "dawn": (.58, .5, .64), "dusk": (.56, .42, .52),
        "night": (.37, .37, .44)}              # what light there is without a lamp
LAMPS = {"in": .4, "day": .3, "dawn": .55, "dusk": .65, "night": .7}        # and how strong the lamps are
READABLE = .62                               # nobody gets darker than this
ROOM = 60                                    # the light is known this far around the picture
SPARKS = {"in": ((255, 196, 120), 14), "out": ((255, 150, 200), 26)}
FLAMES = ("...r...", "..rr...", "..ror..", ".roor..", ".rooyr.", "rooyyor", "royyyor", ".oywyo."), \
         ("....r..", "...r...", "..rrr..", "..roor.", ".rooor.", ".royyor", "rooyyor", ".oywyo."), \
         ("..r....", "...r...", "..rr...", ".rooor.", "rooyor.", "royyoor", "royyyor", ".oywyo.")
FLAME = {"r": (214, 74, 34), "o": (246, 134, 44), "y": (255, 206, 92), "w": (255, 244, 200)}
SPARK = (255, 176, 222)                      # what new tiles come up in
FLOATS = "threshold"
EDGE, FOLLOW = 30, 5                         # art pixels of black past the edge (the panels lie over
                                             # the corners); how fast the view follows
THICK = 4                                    # of a tile that comes up, in art pixels
# what eyes and mouths become, in the pictures of their faces: {(x, y): color}
SKIN, LASH, MOUTH = (255, 231, 206), (40, 32, 48), (128, 44, 52)
CLOSED = {**{(x, y): SKIN for x in (5, 6, 7, 11, 12) for y in (6, 7, 8)},
          (5, 7): LASH, (6, 8): LASH, (7, 8): LASH, (11, 8): LASH, (12, 8): LASH}
TIGHT = {**{(x, y): SKIN for x in (5, 6, 7, 11, 12) for y in (6, 7, 8)},
         **{spot: LASH for spot in ((5, 6), (6, 7), (7, 7), (5, 8), (12, 6), (11, 7), (12, 8))}}
GLOOM = {6: (70, 54, 76), 7: (124, 96, 108), 8: (186, 152, 146)}            # the shadow over the eyes of the devastated, row by row
FACE = SKIN, (255, 192, 173), (184, 100, 136)                               # skin, as the pictures have it: in the light, and under hair


def gloom(s):
    """No eyes, only shadow, for this picture of somebody: {(x, y): color}. The hair stays in front of it."""
    eyes = [(x, y) for x in (6, 7, 11, 12) for y in (7, 8)]
    return {(x, y): GLOOM[max(6, y)] for y in range(9) for x in range(16)
            if (x, y) in eyes or s.get_at((x, y))[:3] in FACE or 4 < x < 13 and y > 5 and s.get_at((x, y))[:3] == INK}


OPEN = {(8, 9): MOUTH, (9, 9): MOUTH}
MOUTHS = {"trader": {(8, 10): MOUTH, (9, 10): MOUTH}}            # (under a moustache)
BLUSH = {(x, y): (236, 104, 116) for x, y in ((4, 9), (5, 9), (6, 9), (11, 9), (12, 9))}
FEATHER = {"rose": (200, 84, 134), "cream": (226, 204, 176)}                # (the colors of the pillows)
NECK, SEAT = 11, 14                          # the first row of the body, and how much of them is over a seat
INK, NONE = (13, 13, 13), (0, 0, 0, 0)
# them without what they hold, and without the first and the second hand
GONE = {(x, y): NONE for x in (13, 14, 15) for y in (12, 13, 14, 15)}
UNARMED = {"clest": {**GONE, (10, 11): (200, 208, 216), (12, 11): (136, 91, 73), (12, 12): INK, (10, 13): (80, 24, 32), (11, 13): (136, 91, 73)},
           "kroy": {**GONE, (12, 12): INK, (12, 13): INK}}
HANDLESS = {"clest": (wield.HAND, wield.LEFT),
            "pine": ({(11, 11): (82, 90, 132), (12, 12): INK, (13, 12): NONE}, {(5, 11): (136, 91, 73)}),
            "kroy": ({(11, 11): (82, 90, 132)},),
            "trader": ({(11, 12): INK, (12, 12): INK, (12, 13): INK, (13, 12): NONE, (13, 13): NONE}, {(4, 12): INK, (3, 12): INK, (3, 13): INK}),
            "guild receptionist": ({(12, 12): (40, 32, 48)}, {(3, 12): (59, 48, 70)}),
            "wren": ({(11, 13): INK, (12, 13): NONE}, {(3, 12): INK, (3, 13): NONE}),
            "hollis": ({(12, 12): INK, (13, 12): NONE, (12, 13): NONE, (13, 13): NONE}, {(3, 12): INK, (2, 12): NONE, (2, 13): NONE, (3, 13): NONE}),
            "nessa": ({(12, 12): INK}, {(3, 12): INK})}
FACES = ("clest", "pine", "kroy", "mia", "trader", "guild receptionist", "wren", "hollis", "nessa")     # whose eyes and mouth are where CLOSED and the others say
BOOTS = {"clest": (75, 38, 41), "wren": (75, 38, 41)}
ZED, HEARTLET = ("###", "..#", ".#.", "###"), (".#.#.", "#####", ".###.", "..#..")
# what they talk about, in their bubbles
ICONS = {"radish": ((".g.g.", "..g..", ".rrr.", "rrrrr", ".rww.", "..w.."),
                    {"g": (84, 150, 70), "r": (206, 74, 92), "w": (240, 190, 190)}),
         "flower": (("..p..", "p.p.p", "ppppp", ".pyp.", "..g..", ".gg.."),
                    {"p": (236, 110, 170), "y": (250, 210, 110), "g": (84, 150, 70)}),
         "beast": (("k...k", "kk.kk", "kkkkk", "krkrk", "kkkkk", "k.k.k"), {"k": (66, 58, 84), "r": (230, 70, 60)}),
         "skull": ((".kkk.", "k...k", "kk.kk", "k...k", ".k.k.", ".kkk."), {"k": (56, 54, 66)}),
         "smile": ((".....", "k...k", ".....", "r...r", ".rrr."), {"k": (56, 54, 66), "r": (206, 74, 92)}),
         "no": (("r...r", ".r.r.", "..r..", ".r.r.", "r...r"), {"r": (206, 56, 56)}),
         "dizzy beast": (("k...k", "kk.kk", "kkkkk", "kwkwk", "kkkkk", ".kkk."), {"k": (66, 58, 84), "w": (240, 240, 244)}),
         "rude": ((".k.k..r", "kkkkk.r", ".k.k..r", "kkkkk..", ".k.k..r"), {"r": (206, 56, 56), "k": (56, 54, 66)}),
         "flower?": (("..p...kk.", "p.p.p...k", "ppppp..k.", ".pyp.....", "..g....k."),
                     {"p": (236, 110, 170), "y": (250, 210, 110), "g": (84, 150, 70), "k": (56, 54, 66)}),
         "angry": ((".r.r.", "rr.rr", ".....", "rr.rr", ".r.r."), {"r": (206, 56, 56)})}
SINK = 2                                     # art pixels of a person under water


class Growth:
    """How far a place has grown by `rings` rings: t seconds in."""
    FADE, TILE, BACK = .9, .55, 1.1          # the walls go; one tile comes; the walls are back
    SET, GAP, NOTES = .3, .085, 8            # when a tile chimes; not two at once; the notes from the first to the last

    def __init__(self, rings, size):
        """size: tiles along a side of the place that it becomes."""
        self.rings, self.t = rings, 0.
        self.whens = sorted(when for i in range(size) for j in range(size)
                            if (when := self.turn(i, j, size, rings)) is not None)
        self.chimed, self.count = -9., 0
        self.lay = min(3.6, 1.5*rings)       # from the first tile to the last
        self.end = self.FADE + self.lay + self.TILE + self.BACK

    def step(self, dt):
        """Returns the sound it makes now, or None."""
        was, self.t = self.t, self.t+dt
        return next((sound for at, sound in ((0, "whoosh"), (self.end - self.BACK, "quest_step"))
                     if was <= at < self.t), None)

    @staticmethod
    def turn(i, j, n, rings):
        """When the turn of a tile is, 0 to 1; None if it was there before."""
        ring = rings - min(i, j, n-1-i, n-1-j)
        if ring <= 0:
            return None
        turn = (math.atan2(j-(n-1)/2, i-(n-1)/2)/math.tau + .625) % 1        # around, from the far corner
        stray = math.sin(i*12.9 + j*78.2)*.05
        return min(1, max(0, (ring-1 + turn + stray)/rings))

    def chime(self):
        """Which note (1 to NOTES) sounds for the tiles that just came, or
        None. They climb, with a step back now and then."""
        came = None
        while self.whens and self.t >= self.FADE + self.whens[0]*self.lay + self.SET:
            came = self.whens.pop(0)
        if came is None or self.t - self.chimed < self.GAP:
            return None
        self.chimed = self.t
        self.count += 1
        return max(1, min(self.NOTES, 1 + round(came*(self.NOTES-1)) - (self.count % 3 == 0) + (self.count % 4 == 0)))

    @property
    def over(self):
        return self.t >= self.end

    @staticmethod
    def smooth(k):
        k = min(1, max(0, k))
        return k*k*(3-2*k)

    @property
    def gone(self):
        """How much of the old walls has faded, 0 to 1."""
        return self.smooth(self.t/self.FADE)

    @property
    def back(self):
        """And how much of the new ones is there."""
        return self.smooth((self.t - self.end + self.BACK)/self.BACK)

    def tile(self, when):
        """The same for a tile whose turn is at `when`, 0 to 1."""
        return min(1, max(0, (self.t - self.FADE - when*self.lay)/self.TILE))


class Stage:
    """One place at one time of day, drawn and lit."""

    def __init__(self, origin, glints, light):
        self.ground, self.origin, self.glints, self.light = None, origin, glints, light
        self.flat, self.pieces = [], []      # [(spot, name, a, b, surface, edge, x, y, fires, fore)]
        self.lamps = []                      # [(x, y, reach, color)]
        self.bare = {}                       # (name, a, b) -> it without what they play with

    def lit(self, surface, own, x, y):
        s = surface.copy()
        s.blit(self.light, (0, 0), (x+ROOM, y+ROOM, *s.get_size()), special_flags=pygame.BLEND_RGB_MULT)
        s.blit(s.copy(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        s.blit(own, (0, 0))                  # what shines by itself
        return s

    def lamp(self, a, b):
        """The light somewhere on the floor, 1 is daylight."""
        x, y = round(self.origin[0] + (a-b)*W) + ROOM, round(self.origin[1] + (a+b)*H - 5) + ROOM
        return tuple(v/128 for v in self.light.get_at((x, y))[:3])


def edge(surface):
    """A line around a drawing, one pixel outside of it."""
    w, h = surface.get_size()
    shape, line = pygame.mask.from_surface(surface), pygame.mask.Mask((w+2, h+2))
    for spot in ((0, 1), (2, 1), (1, 0), (1, 2)):
        line.draw(shape, spot)
    line.erase(shape, (1, 1))
    return line.to_surface(setcolor=(*PICK, 255), unsetcolor=(0, 0, 0, 0))


class Homes:
    def __init__(self, painter):
        self.painter = painter
        self.stages, self.parts, self.big = Shelf(8), Shelf(420), Shelf(420)

    # ---- ahead of time (loading.py)
    def sign(self, item, size):
        before = item.get("before")
        return ("home", item["look"], item.get("inside"), item.get("outside"), item["things"],
                before and (before.get("inside"), before.get("outside"), before["things"]))

    @staticmethod
    def before(item):
        """The place it was, as an item of its own."""
        return {"look": item["look"], **item["before"]}

    def prepare(self, item, size):
        if item.get("before"):
            yield from self.prepare(self.before(item), size)
        self.floor(item)
        yield
        for name, _, a, b in item["things"]:
            self.piece(item, name, a, b)
            yield
        self.stage(item)
        if item.get("before"):
            yield
            self.tiles(item)

    # ---- the pieces
    def floor(self, item):
        """(the drawn ground, its glints)"""
        key = "floor", item.get("inside") and item["look"], item.get("inside"), item.get("outside")
        found = self.parts.get(key)
        if found is None:
            if item.get("inside"):
                s = homeware.room(item["inside"], item["look"])
                found = s, []
            else:
                found = homeware.yard(item["outside"])
            self.parts.put(key, found)
        return found

    def piece(self, item, name, a, b):
        """(No two are alike, but one keeps its look when the place grows,
        or when it is moved.)"""
        if homeware.base(name) in homeware.BACKS:
            return self.movable(name)
        grown = (item["inside"]-7)//2 if item.get("inside") else (len(item["outside"])-9)//2
        a, b = round(a-grown, 2), round(b-grown, 2)
        key = name, a, b
        return self.parts.get(key) or self.parts.put(key, homeware.make(name, f"{a}{b}"))

    def movable(self, name):
        found = self.parts.get(name)
        if not found:
            way = homeware.turn(name)
            if way % 2:                      # one in the mirror
                found = homeware.mirror_image(self.movable(homeware.turned(name, way-1)))
            else:
                found = homeware.make(name, homeware.BACKS[homeware.base(name)][0])
            self.parts.put(name, found)
        return found

    def tiles(self, item):
        """What a place grows with: (the floor it had, without anything
        around it, [(tile, x, y, when: 0 to 1, whether it is behind that floor)]
        of the new ones from back to front)."""
        key = "tiles", self.sign(item, None)
        found = self.parts.get(key)
        if found:
            return found
        stage = self.stage(item)
        n, was = (v.get("inside") or len(v["outside"]) for v in (item, item["before"]))
        d = (n-was)//2
        shape = pygame.Surface((2*W+1, 2*H+1+THICK), pygame.SRCALPHA)
        for x in range(2*W+1):
            half = H*(1 - abs(x-W)/W)
            shape.fill((255, 255, 255, 255), (x, math.floor(H-half), 1, 2*math.ceil(half)+1))
        old, new = pygame.Surface(stage.ground.get_size(), pygame.SRCALPHA), []
        for i, j in sorted(((i, j) for i in range(n) for j in range(n)), key=sum):
            x, y = stage.origin[0] + (i-j-1)*W, stage.origin[1] + (i+j)*H
            s = pygame.Surface(shape.get_size(), pygame.SRCALPHA)
            s.blit(stage.ground, (0, 0), (x, y, *s.get_size()))
            s.blit(shape, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            for col in range(2*W+1):         # its thickness, under the two near edges
                half = H*(1 - abs(col-W)/W)
                low = math.floor(H-half) + 2*math.ceil(half)
                c = s.get_at((min(2*W-2, max(2, col)), min(low, 2*H-1) - (2 < col < 2*W-2)))
                s.fill((*dim(tuple(c)[:3], .5 if col > W else .38), 255), (col, low+1, 1, THICK))
            when = Growth.turn(i, j, n, d)
            if when is None:
                old.blit(s, (x, y))
                continue
            new.append((s, x, y, when, min(i, j) < d))
        return self.parts.put(key, (old, new))

    def stage(self, item):
        item = {k: v for k, v in item.items() if k != "before"}
        key = self.sign(item, None)
        found = self.stages.get(key)
        if found:
            return found
        ground, glints = self.floor(item)
        origin, size = ground.origin, ground.p.s.get_size()
        hour = "in" if item.get("inside") else item["look"]
        # 128 is full daylight, so that a lamp can be brighter than that.
        light = pygame.Surface((size[0] + ROOM*2, size[1] + ROOM*2))
        light.fill([round(v*128) for v in DARK[hour]])
        out = Stage(origin, glints, light)
        placed = [(spot, name, a, b, self.piece(item, name, a, b)) for name, spot, a, b in item["things"]]

        def corner(a, b):
            return round(origin[0] + (a-b)*W), round(origin[1] + (a+b)*H)
        out.lamps = [(origin[0]+dx, origin[1]+dy, *lamp) for dx, dy, *lamp in ground.lights]
        for _, _, a, b, made in placed:
            x, y = corner(a, b)
            out.lamps += [(x+dx, y+dy, *lamp) for dx, dy, *lamp in made.lights]
        for x, y, reach, color in out.lamps:
            light.blit(glow(reach, dim(color, LAMPS[hour]*.75), 1), (x-reach+ROOM, y-reach+ROOM),
                       special_flags=pygame.BLEND_RGB_ADD)

        lit = out.lit
        out.glints = [lit(sheet, pygame.Surface((1, 1), pygame.SRCALPHA), 0, 0) for sheet in glints]
        whole = pygame.Surface(size)
        whole.fill(PAPER)
        whole.blit(lit(ground.p.s, ground.shining.s, 0, 0), (0, 0))
        for spot, name, a, b, made in placed:
            x, y = corner(a, b)
            s = lit(made.surface, made.own, x+made.x, y+made.y)
            if WARES[name].flat:
                whole.blit(s, (x+made.x, y+made.y))
            entry = (spot, name, a, b, s, edge(made.surface) if spot else None, x+made.x, y+made.y,
                     [(x+dx, y+dy) for dx, dy in made.fires],
                     made.fore and lit(made.fore, pygame.Surface((1, 1), pygame.SRCALPHA), x+made.x, y+made.y))
            (out.flat if WARES[name].flat else out.pieces).append(entry)
            if "bare "+name in WARES:
                bare = self.piece(item, "bare "+name, a, b)
                out.bare[name, a, b] = lit(bare.surface, bare.own, x+bare.x, y+bare.y)
        out.ground = whole
        out.pieces.sort(key=lambda e: e[2] + e[3] + (WARES[e[1]].wide + WARES[e[1]].long)/2 + (e[1] == "door")*.01)
        return self.stages.put(key, out)

    # ---- the picture
    def zoom(self, stage, area):
        """How big its pixels are: whole numbers, never smaller than the city's."""
        w, h = stage.ground.get_size()
        return max(1, self.painter.grid.cw // 2, min(area.w // w, area.h // h))

    def look(self, stage, live, arranging, area, px, w, h, dt):
        """Where the picture's corner goes: in the middle if all of it fits,
        or else it glides along with the one you play, up to its edges."""
        me = arranging.middle if arranging else live.played
        spot = ((stage.origin[0] + (me.a-me.b)*W)*px, (stage.origin[1] + (me.a+me.b)*H - 10)*px)
        want = []
        for at, size, room in zip(spot, (w, h), area.size):
            over = (size - room)/2 + EDGE*px if size > room else 0
            want.append(min(over, max(-over, at - size/2)))      # how far off its middle
        was = getattr(live, "camera", None)
        if was is None or was[0] != (px, *area.size):
            now = want
        else:
            k = min(1, dt*FOLLOW)
            now = [a + (b-a)*k for a, b in zip(was[1], want)]
        live.camera = (px, *area.size), now
        return (area.x + round((area.w-w)/2 - now[0]), area.y + round((area.h-h)/2 - now[1]))

    def scaled(self, surface, px, clear=False):
        key = id(surface), px
        found = self.big.get(key)
        if found is None or found[0] is not surface:
            s = pygame.transform.scale(surface, (surface.get_width()*px, surface.get_height()*px))
            found = self.big.put(key, (surface, s))
        return found[1]

    def seated(self, s, who, weapon=None):
        """The picture of one of them (facing right) as they sit. weapon: the one
        Clest has, if she isn't without it."""
        pose, name = who.pose, who.name
        if pose.hold:
            weapon = None
            pose = pose._replace(armed=False, away=pose.away if moves.free(pose.hold) else 2)     # (else it brings its own hands)
        s = wield.body(weapon, s) if weapon else s.copy()
        gone = {spot: color for hand in HANDLESS.get(name, ())[:pose.away] for spot, color in hand.items()}
        eyes = {True: {}, False: CLOSED, "tight": TIGHT, "gone": gloom(s) if pose.eyes == "gone" else {}}[pose.eyes] if name in FACES else {}
        for spot, color in {**(UNARMED.get(name, {}) if not pose.armed else {}), **gone, **eyes,
                            **(BLUSH if pose.blush else {}), **(MOUTHS.get(name, OPEN) if pose.mouth and name in FACES else {})}.items():
            s.set_at(spot, color)
        out = pygame.Surface((s.get_width()+8, SEAT+5), pygame.SRCALPHA)
        out.blit(s, (4, 0), (0, 0, s.get_width(), 16 if pose.stand else SEAT))
        if pose.lean or pose.dip:                        # the head goes over, and down a little
            out.fill((0, 0, 0, 0), (0, 0, out.get_width(), NECK))
            for y in range(NECK):
                out.blit(s, (4 + round(pose.lean*(1 - y/NECK*.6)), y + (pose.dip or abs(pose.lean) > 1)), (0, y, s.get_width(), 1))
        if pose.stand:
            return out
        ink, boot = INK, BOOTS.get(name, (58, 50, 62))
        x0 = 4 + 4
        out.fill(ink, (x0, SEAT-1, 9, 1))
        if pose.legs:
            for x in (x0, x0+5):
                out.fill(ink, (x, SEAT-1, 4, 4))
                out.fill(boot, (x+1, SEAT-1, 2, 3))
        return out

    @staticmethod
    def squished(s, rows, feet):
        """A picture of one of them pressed down by that many rows, and what
        they lose in height goes to their sides; or, with less than 0, drawn
        out longer. Returns it and its feet."""
        if rows < 0:
            out = pygame.Surface((s.get_width(), s.get_height()-rows), pygame.SRCALPHA)
            out.blit(s, (0, -rows))
            for y, end in ((0, 4), (1, 14))[:-rows][::-1]:   # hat and belly
                out.blit(out.copy(), (0, -rows-1-y), (0, -rows-y, s.get_width(), end))
            return out, feet-rows
        gone, wide = (3, 1, 13, 5)[:rows], (rows+1)//2       # hair, hat and belly, never the face
        box = s.get_bounding_rect()
        out = pygame.Surface((s.get_width() + 2*wide, s.get_height()), pygame.SRCALPHA)
        cols = list(range(s.get_width()))
        for k in range(wide):                # some of their columns twice
            for at in (box.x+3, box.right-4):
                cols.insert(cols.index(at), at)
        for y, row in enumerate(y for y in range(s.get_height()) if y not in gone):
            for x, col in enumerate(cols):
                out.set_at((x, y), s.get_at((col, row)))
        return out, feet-len(gone)

    def person(self, item, stage, who, wet):
        """Clest or Pine in the light they stand in, up to the knees in water."""
        light = stage.lamp(who.a, who.b)
        grey = sum(light)/3                  # (half the color of the light, or their faces drown in it)
        light = [round(max(READABLE, (v+grey)/2)*8)/8 for v in light]
        weapon = wield.held() if who.name == "clest" and who.pose and who.pose.armed and not who.pose.hold else None
        key = "person", weapon, id(item["faces"][who.name]), who.left, wet, tuple(light), who.squish, who.pose and who.pose._replace(up=0, left=None, dx=0, dy=0, act=None)
        s = self.parts.get(key)
        if s is None:
            s = self.painter.picture(item["faces"][who.name], 1)[0].copy()
            if who.pose:
                s = self.seated(s, who, weapon)
            elif who.name == "clest":        # (at home she carries no weapon around)
                for spot, color in UNARMED["clest"].items():
                    s.set_at(spot, color)
            s = pygame.transform.flip(s, who.left, False)
            feet = (16 if who.pose.stand else SEAT+1) if who.pose else s.get_bounding_rect().bottom
            if who.pose and who.pose.thin < 4:               # turning: seen more from the side
                thin = pygame.transform.scale(s, (max(3, s.get_width()*who.pose.thin//4), s.get_height()))
                s.fill((0, 0, 0, 0))
                s.blit(thin, ((s.get_width()-thin.get_width())//2, 0))
            if who.pose and who.pose.sunk:                   # in water: that much of them is under it
                feet -= who.pose.sunk
                s = s.subsurface((0, 0, s.get_width(), max(1, feet))).copy()
            if who.squish:
                s, feet = self.squished(s, who.squish, feet)
            if wet:
                for y in range(feet-SINK, feet):
                    for x in range(s.get_width()):
                        c = s.get_at((x, y))
                        if c.a > 127:
                            s.set_at((x, y), (*mix(tuple(c)[:3], WATER, .5 + .2*(y-feet+SINK)), 255))
            more = s.copy()                  # (a lamp can make it brighter than its picture)
            s.fill([round(255*min(1, v)) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
            more.fill([round(255*min(.4, max(0, v-1))) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(more, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
            s = self.parts.put(key, (s, feet))
        return s

    def burn(self, target, x, y, px, now):
        """A fire; (x, y) is the middle of its foot."""
        rows = FLAMES[int(now*7) % len(FLAMES)]
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    target.fill(FLAME[c], (x + (i-3)*px, y + (j-len(rows)+1)*px, px, px))
        for k in range(4):                   # sparks go up
            t = (now*.6 + k*.27) % 1
            if t < .85:
                target.fill(mix(FLAME["y"], FLAME["r"], t), (x + round(3*math.sin(t*7+k*2))*px, y - round(6 + t*24)*px, px, px))

    def grow(self, target, item, stage, left, top, px, now):
        """The ground while the place grows. Returns the old stage and where
        it is now."""
        growth, (old, new) = item["live"].growth, self.tiles(item)
        was = self.stage(self.before(item))
        x0 = left + (stage.origin[0] - was.origin[0])*px
        y0 = top + (stage.origin[1] - was.origin[1] + 2*growth.rings*H)*px
        gone, back = growth.gone, growth.back

        def veil(surface, at, k):
            if k > 0:
                big = self.scaled(surface, px)
                big.set_alpha(round(255*k))
                target.blit(big, at)
                big.set_alpha(255)
        if back < 1:
            floor = False
            for s, x, y, when, behind in sorted(new, key=lambda tile: not tile[4]):
                if not behind and not floor:
                    floor = True
                    target.blit(self.scaled(old, px), (left, top))
                    veil(was.ground, (x0, y0), 1-gone)
                k = growth.tile(when)
                if not k:
                    continue
                rise = (1-k)**2*18 - math.sin(k*math.pi)*2           # up from below, and a little too far
                at = left + x*px, top + round((y+rise)*px)
                veil(s, at, min(1, k*2.5))
                if k < 1:
                    veil(self.shine(), at, .75*(1-k)*min(1, k*5))
                    for i in range(3):       # sparks fly up from it
                        sx = x + W + round(math.sin(when*50 + i*2.2)*W*.7)
                        target.fill(mix(SPARK, (255, 255, 255), .5*k), (left + sx*px, round(top + (y + H - k*(12+7*i))*px), px, px))
        veil(stage.ground, (left, top), back)
        for of, at, k in ((was, (x0, y0), 1-gone), (stage, (left, top), back)):
            if of.glints:
                veil(of.glints[int(now*5) % GLINTS], at, k)
        here = {(x-stage.origin[0], y-stage.origin[1]) for x, y, *_ in stage.lamps}
        lamps = [lamp for lamp in was.lamps
                 if (lamp[0]-was.origin[0], lamp[1]-was.origin[1]+2*growth.rings*H) in here]
        return was, x0, y0, lamps

    def shine(self):
        """The light a tile comes up in."""
        found = self.parts.get("shine")
        if found is None:
            found = pygame.Surface((2*W+1, 2*H+1+THICK), pygame.SRCALPHA)
            pygame.draw.polygon(found, SPARK, ((0, H), (W, 0), (2*W, H), (W, 2*H)))
            self.parts.put("shine", found)
        return found

    def shimmer(self, target, stage, left, top, px, now, inside, was=None):
        """The lamps flicker, and little lights drift through the air.
        was: what grow() says of the lamps that are lit meanwhile."""
        _, x0, y0, lamps = was or (stage, left, top, stage.lamps)
        for i, (x, y, reach, color) in enumerate(lamps):
            k = (.13 if inside else .2) + .05*math.sin(now*(2.3 + i % 3) + i*1.7) + (.04*math.sin(now*11 + i) if color[0] > 250 else 0)
            r = round(reach*.42)*px
            target.blit(glow(r, color, k), (x0 + x*px - r, y0 + y*px - r), special_flags=pygame.BLEND_RGB_ADD)
        color, count = SPARKS["in" if inside else "out"]
        w, h = stage.ground.get_size()
        for i in range(count):
            t = now*(.05 + .02*(i % 4)) + i*.618
            x = w*(.5 + .4*math.sin(t*2.1 + i*2.4)*math.cos(t + i))
            y = h*(.52 + .32*math.sin(t*1.7 + i*1.3))
            k = .5 + .5*math.sin(now*1.6 + i*2.1)
            if k > .2:
                x, y = left + round(x)*px, top + round(y)*px
                target.blit(glow(4*px, color, .5*k), (x - 4*px + px//2, y - 4*px + px//2), special_flags=pygame.BLEND_RGB_ADD)
                target.fill(mix((90, 60, 60), color, k), (x, y, px, px))

    def ripples(self, target, x, y, px, now, moving, light):
        """Rings around somebody's legs, and the line where they enter the water."""
        shine, water = ([min(255, round(v*k)) for v, k in zip(c, light)] for c in ((230, 236, 244), WATER))
        for off in (0, .5):
            k = (now*.75 + off) % 1
            rx = (6 + k*(8 if moving else 5))*px
            sheet = pygame.Surface((round(rx*2)+px, round(rx)+px), pygame.SRCALPHA)
            cx, cy = sheet.get_width()/2, sheet.get_height()/2
            for i in range(44):
                t = 2*math.pi*i/44
                sheet.fill((*shine, round(150*(1-k))), (cx + math.cos(t)*(rx-px) - px/2, cy + math.sin(t)*(rx-px)/2 - px/2, px, px))
            target.blit(sheet, (x-cx, y-cy))
        for i in range(-6, 7):
            if (i + int(now*4)) % 5:
                target.fill(mix(water, shine, .6), (x + i*px - px//2, y - (px if abs(i) > 4 else 0), px, px))

    def draw(self, target, area, item, now, dt):
        stage, live = self.stage(item), item["live"]
        # the game's thread may end these two at any time: look only once
        arranging, call = live.arranging, live.call
        arranging = arranging and arranging.look
        px = self.zoom(stage, area)
        w, h = (v*px for v in stage.ground.get_size())
        left, top = self.look(stage, live, arranging, area, px, w, h, dt)

        def at(a, b):
            return left + (stage.origin[0] + (a-b)*W + .5)*px, top + (stage.origin[1] + (a+b)*H)*px
        target.fill(PAPER, area)             # (the screen before this one lies under it)
        growth, was, new, back = live.growth if item.get("before") else None, None, (), 1
        if growth:
            was = self.grow(target, item, stage, left, top, px, now)
            new, back = self.moved(stage, was[0], growth.rings), growth.back
            for entry in self.moved(was[0], stage, -growth.rings):
                self.faded(target, entry, was[1], was[2], px, 1-growth.gone)
        else:
            target.blit(self.scaled(stage.ground, px), (left, top))
            if stage.glints:
                target.blit(self.scaled(stage.glints[int(now*5) % GLINTS], px), (left, top))
        marked = None
        pulse = round(190 + 60*math.sin(now*4))

        def highlight(entry):
            spot, _, _, _, s, line, x, y, *_ = entry
            big = self.scaled(line, px)
            big.set_alpha(pulse)
            target.blit(big, (left + (x-1)*px, top + (y-1)*px))
            return left + (x + s.get_width()/2)*px, top + y*px
        for entry in stage.flat:
            if entry[0] and entry[0] == live.front:
                marked = highlight(entry)
        carried = arranging if arranging and arranging.held else None
        if arranging:
            self.squares(target, arranging, live, at, px)
        together = live.together
        seated = [who for who in live.present if together and together.on(who)]
        waiting = sorted((who for who in live.present if who not in seated), key=lambda who: who.a + who.b)
        for entry in stage.pieces:
            _, name, a, b, s, _, x, y, fires, fore = entry
            coming = entry in new
            if name == FLOATS:               # it rises and sinks a little
                y += round(1.4*math.sin(now*1.3))
                entry = (*entry[:7], y, fires, fore)
            while waiting and self.behind(waiting[0], name, a, b):
                self.stand(target, item, stage, waiting.pop(0), at, px, now)
            if coming:
                self.faded(target, entry, left, top, px, back)
                continue
            if together and together.props and (name, a, b) in stage.bare and (a, b) == (together.a, together.b):
                s = stage.bare[name, a, b]
            target.blit(self.scaled(s, px), (left + x*px, top + y*px))
            for fx, fy in fires:
                self.burn(target, left + fx*px, top + fy*px, px, now)
            used = together and (homeware.base(name), a, b) == (together.name, together.a, together.b)
            if used:
                corner = left + x*px, top + y*px
                x, y = (round(v) for v in at(a, b))
                here = stage.lamp(a, b)
                for prop in together.props:
                    if prop[0] in BEHIND:
                        self.prop(target, here, prop, x, y, px)
                for who in sorted(seated, key=lambda who: who.a + who.b):
                    self.stand(target, item, stage, who, at, px, now)
            if fore and not (used and together.name == "bath"):      # what stands before the fire, or before who sits there
                target.blit(self.scaled(fore, px), corner if used else (left + x*px, top + y*px))
            if used:
                for prop in together.props:
                    if prop[0] not in BEHIND:
                        self.prop(target, here, prop, x, y, px)
            if entry[0] and entry[0] == live.front:
                marked = highlight(entry)
        for who in waiting:
            self.stand(target, item, stage, who, at, px, now)
        if together and together.name == MEET:
            x, y = (round(v) for v in at(together.a, together.b))
            here = stage.lamp(together.a, together.b)
            for prop in together.props:
                self.prop(target, here, prop, x, y, px)
        if live.patted:
            self.petting(target, live, at, px)
        if call:
            for who, kind, dx, dy, more in call.props():
                x, y = (round(v) for v in at(who.a, who.b))
                y -= round((live.height(who.a, who.b) + who.z)*px)
                self.prop(target, stage.lamp(who.a, who.b), (kind, -dx if who.left else dx, dy, -more if kind == "call" and who.left else more), x, y, px)
        self.shimmer(target, stage, left, top, px, now, bool(item.get("inside")), was if back < .5 else None)
        if arranging and not carried:        # the tile it is about shows through everything
            self.squares(target, arranging, live, at, px, True)
            if not marked:
                return None
            return self.label(target, area, live.label, *marked, px)
        if carried:
            x, y = self.carry(target, item, stage, carried, live, left, top, px, now)
            return self.label(target, area, (carried.why or live.label[0], not carried.why), x, y, px)
        me = live.played
        x, y = at(me.a, me.b)
        y -= (live.height(me.a, me.b) + me.z + 19)*px
        for row, wide in enumerate((5, 3, 1)):
            if not me.pose:
                target.fill(PICK, (round(x - wide*px/2), round(y + row*px), wide*px, px))
        if live.front == MEET:               # (the other one)
            who = live.other()
            marked = at(who.a, who.b)[0], y if abs(who.a+who.b-me.a-me.b) < .5 else at(who.a, who.b)[1] - (live.height(who.a, who.b)+18)*px
        if marked:
            left, up = marked                # (above their heads, not over them)
            self.label(target, area, live.label, left, min(up, y) if abs(left-x) < 24*px else up, px)
        if live.bond:
            bud.draw(target, area.centerx, area.y + 3*px, max(2, round(px*.75)), live.bond, live.glad, now)

    @staticmethod
    def moved(stage, other, rings):
        """What stands in one place but isn't there in the other, whose
        tiles count from `rings` further in."""
        there = {(e[1], round(e[2]+rings, 1), round(e[3]+rings, 1)) for e in other.pieces}
        return [e for e in stage.pieces if (e[1], round(e[2], 1), round(e[3], 1)) not in there]

    def faded(self, target, entry, left, top, px, k):
        big = self.scaled(entry[4], px)
        big.set_alpha(round(255*k))
        target.blit(big, (left + entry[6]*px, top + entry[7]*px))
        big.set_alpha(255)

    @staticmethod
    def behind(who, name, a, b):
        """Whether a person is behind a thing, so that it is drawn over them."""
        ware = WARES[name]
        if ware.round:
            return who.a + who.b < a + b
        return who.a <= a-.5+ware.wide and who.b <= b-.5+ware.long

    def stand(self, target, item, stage, who, at, px, now):
        live = item["live"]
        patted = live.patted and live.patted.who is who
        wet = live.wet(who.a, who.b)
        s, feet = self.person(item, stage, who, wet)
        big = self.scaled(s, px)
        x, y = (round(v) for v in at(who.a, who.b))
        y -= round(live.height(who.a, who.b)*px)
        if who.shown < 1:                    # in a doorway
            if who.shown > 0:
                big.set_alpha(round(255*who.shown))
                left, up = x - big.get_width()//2, y - (feet-1)*px - round(who.z*px)
                with self.weapon(target, stage, who, x, up, px, who.shown):
                    target.blit(big, (left, up))
                big.set_alpha(255)
            return
        if who.pose and not wet:             # (they breathe slowly there)
            if who.pose.stand and who.z < 1:
                shade = pygame.Surface((15*px, 7*px), pygame.SRCALPHA)
                pygame.draw.ellipse(shade, (0, 0, 0, 100), shade.get_rect())
                ahead = attacks.ahead(who.pose.act, who.left)*px if who.pose.act else 0
                target.blit(shade, (x - 15*px//2 + ahead, y - 7*px//2))
            if who.pose.act:
                light = [round(max(READABLE, v)*8)/8 for v in stage.lamp(who.a, who.b)]
                attacks.show(target, who.pose.act, x - 8*px, y - round((who.z+15)*px), px, who.left, light)
                return
            left, up = x - big.get_width()//2, y - round((who.z + feet-1)*px)
            nod = px if not who.squish and not live.patted and math.sin(now*1.7 + (who.name == "pine")*2) > .3 else 0
            neck = NECK+1
            with self.weapon(target, stage, who, x, up, px):
                target.blit(big, (left, up+neck*px), (0, neck*px, big.get_width(), big.get_height()))
                target.blit(big, (left, up+nod), (0, 0, big.get_width(), neck*px))
            return
        shade = pygame.Surface((15, 7), pygame.SRCALPHA)
        pygame.draw.ellipse(shade, (0, 0, 0, 60 if wet else 100), shade.get_rect())
        shade = pygame.transform.scale(shade, (15*px, 7*px))
        target.blit(shade, (x - 15*px//2, y - 7*px//2 + (px if wet else 0)))
        if who.name == "clest" and who.moving and not wet and not who.squish:
            sole = next((c for c in (s.get_at((i, feet-1)) for i in range(s.get_width())) if c.a), strides.INK)
            strides.draw(target, big.subsurface((0, 0, big.get_width(), (feet-1)*px)), who,
                         x, y + px - round(who.z*px), px, big.get_width()//px//2 - 8, feet-1-strides.SOLES, sole)
            return
        hop = round(who.lift()*(1 if wet else 2)*px)
        nod = px if not who.moving and not patted and math.sin(now*2.2 + (who.name == "pine")*2) > .3 else 0
        wide = big.get_width()
        left, up = x - wide//2, y - (feet-1)*px - hop - round(who.z*px) + (SINK*px if wet else 0)
        with self.weapon(target, stage, who, x, up, px):
            if nod:                          # breathing: only the head moves
                target.blit(big, (left, up-px), (0, 0, wide, (feet-3)*px))
                target.blit(big, (left, up + (feet-4)*px), (0, (feet-4)*px, wide, 5*px))
            else:
                target.blit(big, (left, up))
        if wet:
            self.ripples(target, x, y + px, px, now, who.moving,
                         [max(READABLE, v) for v in stage.lamp(who.a, who.b)])

    def weapon(self, target, stage, who, x, up, px, seen=1.):
        """What Clest has equipped, around her picture in stand(): only in the
        scenes in which she is armed."""
        pose = who.pose
        name = wield.held() if who.name == "clest" and pose and pose.armed and pose.stand else None
        how = {}
        if pose and pose.hold:               # (some other way than at rest: moves.py)
            (name, shape), room = pose.hold, moves.ROOM
            how = {"shape": shape, "room": room}
        light = name and [round(max(READABLE, v)*8)/8 for v in stage.lamp(who.a, who.b)]
        return wield.around(target, name, x - 8*px, up, px, who.left, light, pose.thin if pose else 4, seen, **how)

    def squares(self, target, carried, live, at, px, thin=False):
        """carried: an arranging.Look, as for carry().
        The tiles under a piece that is being carried: green, or red. Or
        else the one tile that is being chosen, in the color of the marks.
        thin: only its line."""
        color = PICK if not carried.held else NO if carried.why else YES
        for i in range(carried.wide):
            for j in range(carried.long):
                a, b = carried.a + live.rings + i, carried.b + live.rings + j
                spots = [at(a+x, b+y) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
                key = "square", color, px, thin
                s = self.parts.get(key)
                if not s:
                    x0, y0 = min(x for x, _ in spots), min(y for _, y in spots)
                    s = pygame.Surface((2*W*px+1, 2*H*px+1), pygame.SRCALPHA)
                    corners = [(x-x0, y-y0) for x, y in spots]
                    if not thin:
                        pygame.draw.polygon(s, (*color, 110), corners)
                    pygame.draw.polygon(s, (*color, 150 if thin else 255), corners, max(2, px if thin else px*3//2))
                    self.parts.put(key, s)
                target.blit(s, (spots[3][0], spots[0][1]))

    @staticmethod
    def bright(made, wrong):
        """A piece in the light of nothing in particular, easy to see
        anywhere, and reddish where it doesn't fit."""
        s = made.surface.copy()
        s.fill((215, 125, 125, 255) if wrong else (205, 200, 205, 255), special_flags=pygame.BLEND_RGBA_MULT)
        s.blit(made.own, (0, 0))
        return s

    def carry(self, target, item, stage, carried, live, left, top, px, now):
        """The piece itself, a little above the floor. Returns the middle of its top."""
        a, b = carried.a + live.rings + .5, carried.b + live.rings + .5
        made = self.piece(item, carried.ware, a, b)
        x, y = round(stage.origin[0] + (a-b)*W) + made.x, round(stage.origin[1] + (a+b)*H) + made.y
        key = "carried", carried.ware, bool(carried.why)
        s = self.parts.get(key) or self.parts.put(key, self.bright(made, carried.why))
        big = self.scaled(s, px)
        up = round((4 + 1.2*math.sin(now*3.2))*px)
        big.set_alpha(235)
        target.blit(big, (left + x*px, top + y*px - up))
        big.set_alpha(255)
        shape = s.get_bounding_rect()
        return left + (x + shape.centerx)*px, top + (y + shape.top)*px - up

    def petting(self, target, live, at, px):
        """The player's hand, over everything else."""
        pat, who = live.patted, live.patted.who
        x, y = (round(v) for v in at(who.a, who.b))
        pose, wet = who.pose, live.wet(who.a, who.b)
        seated = pose and not pose.stand
        y -= round((live.height(who.a, who.b) + who.z)*px) + ((14 if seated else 15) - who.squish - (SINK if wet else 0))*px
        if pose and pose.lean:
            x += pose.lean*(-1 if who.left else 1)*px
        key = "hand", pat.frame
        s = self.parts.get(key) or self.parts.put(key, hand(pat.frame))
        dx, dy = OVER
        target.blit(self.scaled(s, px), (x - (dx-pat.aside)*px, y - (dy + pat.height - max(0, who.squish)//2)*px))
        for prop in pat.props():
            self.prop(target, (1, 1, 1), prop, x, y, px)

    def prop(self, target, light, prop, x, y, px):
        """Something small of together.py's; (x, y) is the middle of the
        furniture's first tile."""
        kind, dx, dy, more = prop
        dx, dy = dx+.001, dy+.001            # (halves are rounded to even numbers, which tears a drawing apart)
        light = [min(1, max(READABLE, v)) for v in light]
        if kind == "stool":                  # a part of the furniture, moved
            light = tuple(round(v*8)/8 for v in light)
            key = kind, more, light
            found = self.parts.get(key)
            if found is None:
                piece = homeware.moving(kind, *more)
                piece.surface.fill([round(255*v) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
                found = self.parts.put(key, piece)
            target.blit(self.scaled(found.surface, px), (x + (found.x+round(dx))*px, y + (found.y+round(dy))*px))
            return

        def dot(i, j, color, wide=1, glow=False):
            target.fill(color if glow else [round(v*k) for v, k in zip(color, light)],
                        (x + round(dx+i)*px, y + round(dy+j)*px, wide*px, px))

        def bun(i, j):                       # a toasted radish
            dot(i, j-1, (240, 196, 150), 2)
            dot(i, j, (196, 108, 92), 2)
        def drawing(rows, colors, i0, j0):
            for j, row in enumerate(rows):
                for i, c in enumerate(row):
                    if c != ".":
                        dot(i0+i, j0+j, colors[c])
        if kind in ("plate", "pile"):        # on a leaf
            big = kind == "pile"
            for j, (i, wide) in enumerate(((-2, 5), (-3, 7), (-2, 5)) if not big else ((-4, 9), (-6, 13), (-6, 12), (-4, 8))):
                dot(i, j-1, ((132, 184, 96), (108, 160, 82), (92, 140, 72), (78, 122, 64))[j], wide)
            spots = ((-2, 0), (1, 0), (-1, -1)) if not big else ((-1, 1), (-4, 1), (2, 1), (-3, 0), (0, 0), (3, 0), (-2, -2), (1, -2), (-1, -4))
            for i, j in sorted(spots[:more], key=lambda spot: spot[1]):
                bun(i, j)
        elif kind == "bun":
            bun(0, 0)
        elif kind == "hand":                 # (it floats: nobody here has arms, and it is gone from their picture)
            drawing((".kk.", "kssk", "kssk", ".kk."), {"k": (13, 13, 13), "s": (255, 216, 192)}, -2, -2)
        elif kind == "splash":               # drops that fly up and fall
            t, strong = more
            for n in range(5 + 3*strong):
                way = math.pi*(.12 + .76*((n*.618) % 1))
                fast = (13 + 8*((n*.37) % 1))*(1 + .3*strong)
                i, j = math.cos(way)*fast*t, -math.sin(way)*fast*1.6*t + 46*t*t
                if j < 3:
                    dot(i, j, ((214, 246, 242), (150, 218, 216), (104, 184, 194))[n % 3], 1 + (n % 3 == 0 and t < .35))
        elif kind == "arc":                  # a gush of water from here to there
            t, far, high, much = more
            for n in range(much):
                k = t*1.5 - (n % 7)*.05
                if 0 < k < 1:
                    i, j = far*k + (n*5 % 7) - 3, -high*4*k*(1-k) + (n*3 % 5) - 2
                    dot(i, j, ((226, 250, 246), (150, 218, 216), (104, 184, 194))[n % 3], 1 + (n % 4 == 0))
        elif kind == "ring":                 # where they enter the water
            for i in range(-7, 8):
                if (i + int(more*3)) % 6:
                    dot(i, abs(i) < 6, (196, 240, 234))
        elif kind == "steam":
            for n in range(6):
                t = (more*.28 + n/6) % 1
                i, j = -14 + (n*11) % 27 + 2.5*math.sin(t*5 + n*2), -4 - (n*5 % 9) - 22*t
                c = mix((206, 224, 216), (96, 112, 92), t)
                dot(i, j, c, 3 if .15 < t < .5 else 2)
                if t < .6:
                    dot(i+1, j-1, c, 2)
        elif kind == "leaf":                 # for the head
            drawing(("..gg..", ".gGgg.", "gGgggd", "...s.."), {"g": (112, 176, 88), "G": (166, 214, 120), "d": (74, 128, 66), "s": (74, 128, 66)}, -3, -2)
        elif kind == "foam":                 # more: how much
            for n in range(more):
                i, j = ((0, 0), (-3, 1), (3, 1), (-1, -2), (2, -2), (-5, 2), (5, 2), (0, -4), (-3, -2), (4, -1), (1, -6))[n]
                for a, b, c in ((0, 0, 1), (1, 0, 1), (0, 1, .92), (1, 1, .84), (-1, 0, .96), (0, -1, 1)):
                    dot(i+a, j+b, dim((222, 228, 238), c), glow=True)
        elif kind == "suds":
            t, n = more
            i, j = 3*math.sin(t*3 + n*2) + (n*7 % 11) - 5, -11*t - n % 3
            if t < 1.5 + .2*(n % 3):
                for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    dot(i+a, j+b, (208, 226, 250) if a+b < 0 else (166, 190, 232))
        elif kind == "dizzy":                # stars go around over a head
            for n in range(3):
                way = more*5 + n*2.1
                i, j = 7*math.cos(way), 2*math.sin(way)
                for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)) if math.sin(way) > -.3 else ((0, 0),):
                    dot(i+a, j+b, (255, 226, 120), glow=True)
        elif kind == "whoosh":               # lines in the air behind something quick
            for n in range(3):
                dot(more*n*2, -4*n, (222, 232, 226), 4)
        elif kind == "spore":
            t, n = more
            way, far = n*2.4, 5 + 13*min(1, t*1.3)
            if t < 1.5 + .1*(n % 5):
                dot(far*math.cos(way), far*math.sin(way)*.55 - 9*t, mix((255, 226, 150), (150, 110, 60), t/2), 1 + (n % 3 == 0 and t < .7), glow=True)
        elif kind == "note":
            t, n = more
            rows = (("..x", "..x", "xxx", "xx."), ("xxxx", "x..x", "x..x", "x.xx"))[n % 2]
            drawing(rows, {"x": mix((255, 238, 170), (150, 140, 90), min(1, t/1.6))}, round(2*math.sin(t*4)), round(-8*t))
        elif kind == "tuft":
            for i, j in ((-3, -1), (-3, -2), (-4, -3), (0, -1), (0, -2), (1, -3), (3, -1), (4, -2)):
                dot(i, j, (76, 70, 76) if (i+j) % 2 else (13, 13, 13))
        elif kind == "picture":              # one of ICONS, for real
            rows, colors = ICONS[more]
            drawing(rows, colors, -2, -3)
        elif kind == "call":                 # a voice, on its way; less than 0: to the left
            side, t = (1 if more > 0 else -1), abs(more)
            r = 3 + t*26
            for n in range(-3, 4):
                turn = n*.2
                dot(side*r*math.cos(turn), r*math.sin(turn), mix((255, 246, 206), (150, 130, 90), t/.4), glow=True)
        elif kind == "spark":
            dot(0, 0, (255, 236, 160), glow=True)
        elif kind == "slash":
            way, t, n = more
            for i in range(17 if way else 0):    # (way 0: only to be heard, her own attack shows it)
                w = -1.9 + 3.6*i/16
                if i/16 < t/.12 and i/16 > (t-.14)/.14:
                    i, j = round(9*way*math.cos(w)), round(8*math.sin(w))
                    j = -j if n % 2 else j
                    dot(i, j, (255, 255, 255), 2, glow=True)
                    dot(i + (2 if way < 0 else -1), j, (170, 200, 236), glow=True)
        elif kind == "light":
            flick = 1 + .07*math.sin(more*9 + dx + pygame.time.get_ticks()*.004)
            cx, cy = x + round(dx*px + px/2), y + round(dy*px + px/2)
            for reach, k in ((26, .2), (12, .26), (5, .7)):
                rad = max(1, round(reach*more*flick*px))
                target.blit(glow(rad, (255, 208, 96), min(1, k*min(1, more))), (cx-rad, cy-rad), special_flags=pygame.BLEND_RGB_ADD)
            dot(0, 0, (255, 252, 226), glow=True)
            if more > .6:
                for i, j in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    dot(i, j, (255, 234, 150), glow=True)
        elif kind == "mote":
            t, n = more
            t = (t*.35 + n*.137) % 1 if t > n*.1 else 1
            if t < .9:
                way = n*2.4 + t*2
                dot(math.cos(way)*(3 + 15*t), math.sin(way)*(2 + 5*t) - 13*t, mix((255, 244, 190), (190, 130, 50), t), glow=True)
        elif kind == "bowl":
            drawing((".wwwww.", "wooyoow", "bwwwwwb", ".bbbbb.", "..ddd.."),
                    {"w": (198, 208, 220), "b": (126, 140, 164), "d": (84, 94, 118), "o": (226, 150, 70), "y": (250, 206, 120)}, -3, -2)
            for n in range(3):               # steam
                t = (more*.5 + n/3) % 1
                target.fill(mix((226, 228, 226), (120, 128, 112), t),
                            (x + round(dx - 2 + n*2 + math.sin(t*6+n))*px, y + round(dy - 4 - t*8)*px, px, px))
        elif kind == "cup":                  # half a waterfruit
            drawing((".gwwg.", "gwwwwg", "bggggb", ".bbbb."), {"g": (150, 190, 110), "b": (96, 134, 78), "w": (150, 214, 236)}, -3, -2)
        elif kind == "puff":
            t, n = more
            t = (t*1.4 + n*.25) % 1
            side = 1 if dx < 0 else -1
            size = 1 + (t < .7)
            target.fill(mix((255, 255, 255), (130, 140, 124), t),
                        (x + round(dx + side*t*6)*px, y + round(dy - t*(4+3*n))*px, size*px, size*px))
        elif kind in ("pillow", "pillow behind"):
            c = FEATHER[more]
            drawing(homeware.PILLOW, {"a": dim(c, 1.12), "b": c, "c": dim(c, .76)}, -3, -3)
        elif kind == "feather":
            t, n = more
            way = n*.9 + .3
            i, j = math.cos(way)*9*min(1, t*2.5) + math.sin(t*5+n), -abs(math.sin(way))*7*min(1, t*3) + 9*t*t
            if t < 1.1 + n*.08:
                dot(i, j, (250, 246, 236), 2 if int(t*5+n) % 2 else 1)
        elif kind == "zzz":
            for n in range(3):
                t = (more*.45 + n/3) % 1
                if more*.45 < 1-n/3:
                    continue
                for j, row in enumerate(ZED):
                    for i, c in enumerate(row):
                        if c == "#" and t < .85:
                            target.fill(mix((236, 240, 255), (90, 96, 130), t),
                                        (x + round(dx + i - 3*t + 1.5*math.sin(t*7))*px, y + round(dy + j - t*17)*px, px, px))
        elif kind == "bubble":               # what they think
            icon = ICONS.get(more)
            wide, tall = (3 + len(icon[0][0])//2, 4) if icon else (4, 3)
            up = 2 if icon else 0
            for i in range(-wide, wide+1):
                for j in range(-tall, tall):
                    if (abs(i) == wide) + (j in (-tall, tall-1)) < 2:
                        dot(i, j-up, (240, 240, 244), glow=True)
            dot(0, tall-up, (240, 240, 244), glow=True)
            if icon:
                rows, colors = icon
                for j, row in enumerate(rows):
                    for i, c in enumerate(row):
                        if c != ".":
                            dot(i - len(row)//2, j - 3 - up, colors[c], glow=True)
                return
            ink = (40, 40, 48)
            if more == "!":
                for j in (-2, -1, 1):
                    dot(0, j, (196, 60, 60), glow=True)
            elif more == "?":
                for i, j in ((-1, -2), (0, -2), (1, -1), (0, 0), (0, 2)):
                    dot(i, j-(j == 2), ink, glow=True)
            else:
                for n in range(len(more)):
                    dot(-2 + 2*n, 0, ink, glow=True)
        elif kind == "heart":
            for j, row in enumerate(HEARTLET):
                for i, c in enumerate(row):
                    if c == "#":
                        dot(i-2, j - 2 - more*3, (244, 110, 150), glow=True)

    def label(self, target, area, label, x, y, px):
        """The name of what Enter would open, over it."""
        text, enabled = label
        words = self.painter.words
        name = words(text, WHITE if enabled else GRAY, 1.1, shadow=True)
        key = words("Enter", (20, 20, 24), 1) if enabled else None
        pad = self.painter.grid.cw // 2
        w = name.get_width() + (key.get_width() + 4*pad if key else 0)
        h = name.get_height() + pad
        box = pygame.Rect(0, 0, w + 4*pad, h + pad)
        box.midbottom = round(x), round(y - 3*px)
        box.clamp_ip(area)
        target.fill(PAPER, box)
        pygame.draw.rect(target, PICK if enabled else (76, 76, 84), box, max(1, px//4))
        left = box.x + 2*pad
        if key:
            chip = pygame.Rect(left, 0, key.get_width() + 2*pad, key.get_height())
            chip.centery = box.centery
            pygame.draw.rect(target, PICK, chip)
            target.blit(key, key.get_rect(center=chip.center))
            left = chip.right + 2*pad
        target.blit(name, name.get_rect(midleft=(left, box.centery)))
