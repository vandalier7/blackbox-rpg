"""A city as a tilted land: roads, yards, a building for every service
(buildings.py) and lights when it's dark.

An item is one of land.py's with {"kind": "town"} and
  "city": name, "layout": {(x, y): [place keys]}, "open": {place keys},
  "gate": side of the way out, "choice": (place key or None),
  "walk": (x, y) on the way somewhere, or None,
  "signs": [(place key, cells of its picture or None, column)] in the strip
"""
import math
import random

import pygame

from . import buildings
from .buildings import OX, OY, STYLES, Site
from .land import DEPTH, PICK, STEP, WHITE, Land, Pixels, dim, mix, tinted
from .loading import Shelf
from .text import PAPER

COBBLE, KERB, MORTAR = (134, 130, 128), (168, 162, 154), (96, 94, 96)
PLANKS = {"dock": (138, 106, 70), "stilts": (118, 90, 58), "boardwalk": (158, 130, 88)}
WATER = {"Gullhaven": (58, 116, 142), "Reedhollow": (56, 78, 66)}
# What lies beside the roads, and what stands in the corners of the streets
YARDS = {"The City": ((104, 146, 78), ("planter", "tree", "barrels", "bench", "tree")),
         "Gullhaven": ((196, 178, 128), ("nets", "barrels", "crates", "nets")),
         "Reedhollow": ((118, 90, 58), ("barrels", "nets", "crates")),
         "Cairnmoor": ((116, 122, 92), ("cairn", "barrels", "crates", "tree"))}
# What the gaps between the buildings are filled with
GREENS = {"The City": (("tree", "tree", "tree", "flowers"), ("basin", "tree", "bench"), ("tree", "flowers", "planter", "tree"),
                       ("flowers", "flowers", "tree", "tree")),
          "Gullhaven": (("nets", "barrels", "flowers"), ("crates", "nets", "tree")),
          "Cairnmoor": (("cairn", "flowers", "tree"), ("tree", "tree", "cairn"), ("flowers", "cairn", "flowers"))}
WATERS = {"Gullhaven": (("rowboat",), ("lilies",), ("rowboat",)),
          "Reedhollow": (("reeds", "lilies"), ("lilies", "reeds", "reeds"), ("rowboat", "reeds"))}
PLACED = ((.3, .3), (.74, .4), (.36, .78), (.8, .8))          # where in a gap they stand
AFLOAT = ((.14, .2), (.84, .14), (.16, .86), (.86, .86))      # and on the water, clear of the footbridge
ROAD, PATH, DECK = .33, .15, .29             # half their width; a deck: where a footbridge widens
LAMPLIGHT = (84, 60, 28)
LAMPS_APART = 3                              # patches between two street lamps
GLOW = {"day": .5, "dawn": .55, "dusk": .7, "night": 1}


class Town(Land):
    W, H = buildings.W, buildings.H
    LEGEND, MARGIN = 5, 3

    def __init__(self, painter):
        super().__init__(painter)
        self.grounds, self.lots, self.halos = Shelf(400), Shelf(400), {}

    # ---- the ground
    def ways(self, item, cell):
        """Which sides a road or a path leaves a patch on: {side: is a road}."""
        cells, layout = item["cells"], item["layout"]
        if cells[cell][0] == "garden":
            return {}
        if cells[cell][0] == "water":        # a footbridge, to every side but the buildings
            sides = [side for side, (dx, dy) in STEP.items() if (cell[0]+dx, cell[1]+dy) in cells]
            free = [side for side in sides if not layout.get((cell[0]+STEP[side][0], cell[1]+STEP[side][1]))]
            return dict.fromkeys(free or sides, False)
        is_road = lambda c: cells[c][0] in ("road", "boardwalk")
        out, spare = {}, []
        for side, (dx, dy) in STEP.items():
            to = cell[0]+dx, cell[1]+dy
            if to in cells and (is_road(cell) or is_road(to)):
                out[side] = is_road(cell) and is_road(to)
            elif to in cells and cells[to][0] not in ("garden", "water"):
                spare.append(side)
        if not out and spare:                # a yard away from any street
            out = dict.fromkeys(spare, False)
        if "gate" in layout.get(cell, ()):
            out[item["gate"]] = True
        return out

    def ground(self, item, cell):
        kind, city, look = item["cells"][cell][0], item["city"], item["look"]
        ways = self.ways(item, cell)
        front = tuple((cell[0]+dx, cell[1]+dy) in item["cells"] for dx, dy in ((0, 1), (1, 0)))
        key = city, cell, look, tuple(ways.items()), front
        s = self.grounds.get(key)
        if s is None:
            s = self.grounds.put(key, self.paint(kind, city, look, ways, front, f"{city}{cell}"))
        return s

    def sign(self, item, size):
        return ("town", item["city"], item["look"], frozenset(item["open"]), item["gate"], item["backdrop"],
                len(item["cells"]), size)

    def prepare(self, item, size):
        w, h = self.room(size, self.LEGEND)
        self.scene(self.behind(item), item, w, h)
        yield
        for cell in item["cells"]:
            self.ground(item, cell)
            yield
        for name, _, _, k, tall, seed, _ in self.things(item):
            self.lot(name, item, k, tall, seed)
            yield

    def paint(self, kind, city, look, ways, front, seed):
        """One patch of ground; its far corner is at (W, 0)."""
        W, H = self.W, self.H
        p, rng = Pixels(W*2 + 1, H*2 + DEPTH + 4, True), random.Random(seed)
        yard = YARDS.get(city, YARDS["The City"])[0]
        if kind == "stone":
            yard = (138, 138, 132)
        boards = PLANKS.get(kind)
        road = kind in ("road", "boardwalk")

        def inside(u, v):
            """How far inside a road or path: 0 at its edge, below 0 outside."""
            deck = ROAD if road else DECK if kind == "water" else -1
            best = deck - max(abs(u-.5), abs(v-.5)) if deck > 0 else -1
            for side, wide in ways.items():
                half = ROAD if wide else PATH
                along, off = (v, u-.5) if side in ("north", "south") else (u, v-.5)
                if side in ("south", "east"):
                    along = 1 - along
                if along <= .5 + (0 if road else PATH):
                    best = max(best, half - abs(off))
            return best

        def color(u, v):
            r = rng.random()
            if kind == "water" and inside(u, v) >= 0:
                edge = inside(u, v) < .045
                seam = int((u+v)*11) != int((u+v+.05)*11)
                return dim((150, 116, 76), .66 if edge else .8 if seam else .96 + r*.1)
            if kind == "water":
                return dim(mix(water, (150, 196, 206), .3) if r > .95 else water, .94 + .12*(int(v*8) % 2))
            if boards:
                seam = int(v*9) != int((v+.05)*9)
                nail = int(u*3 + int(v*9)*.37) != int((u+.03)*3 + int(v*9)*.37)
                return dim(boards, .74 if seam else .86 if nail else .95 + r*.12)
            depth = inside(u, v)
            if depth < 0:
                if kind == "stone":
                    seam = int(u*4) != int((u+.05)*4) or int(v*4) != int((v+.05)*4)
                    return dim(yard, .82 if seam else .95 + r*.1)
                return dim(yard, .9 if r < .2 else 1.1 if r > .88 else 1)
            if depth < .05 and road:
                return dim(KERB, .94 + r*.1)
            row = int(u*9)
            seam = int(u*9) != int((u+.045)*9) or int(v*7 + row*.5) != int((v+.035)*7 + row*.5)
            stone = COBBLE if road else mix(yard, (166, 140, 104), .8)
            return dim(MORTAR if road else stone, .92) if seam and road else dim(stone, .92 + r*.18)
        water = WATER.get(city)
        for x in range(-W, W+1):
            e = round(H * (1 - abs(x)/W))
            for q in range(-e, e+1):
                a, b = x/W, q/H
                c = color(min(.999, max(0, (b+a)/2 + .5)), min(.999, max(0, (b-a)/2 + .5)))
                p.put(W+x, H+q, tinted(dim(c, 1.1 if q == -e else 1), look))
            if front[x > 0]:                 # another patch follows
                continue
            for q in range(DEPTH + 1):       # its side: earth, or posts in the water
                k = .5 if x < 0 else .72
                if kind == "water":
                    c = dim(water, k * (.9 - .05*q))
                elif boards and water:
                    c = dim(boards, k) if q < 2 else dim((92, 70, 48), k) if x % 6 == 0 else dim(water, k*(1 if q % 3 else 1.15))
                else:
                    c = dim(yard if q < 2 else (128, 122, 116) if (q % 3 and (x + q//3*2) % 5) else (92, 88, 86), k)
                p.put(W+x, H+e+1+q, tinted(c, look))
        return p.s

    # ---- what stands on it
    def lot(self, name, item, k=.66, tall=1, seed=0):
        """The picture of a building or a street thing."""
        is_open = name in item["open"] or name in ("lotus", "gate")
        key = name, item["city"], item["look"], is_open, k, tall, seed, item.get("gate")
        made = self.lots.get(key)
        if made is None:
            site = Site(item["look"], is_open, k, tall, STYLES.get(item["city"], STYLES["The City"]), f"{name}{seed}")
            draw = buildings.BUILDINGS.get(name) or buildings.THINGS.get(name) or buildings.THINGS["unknown"]
            if name == "lotus":
                draw(site, item["city"])
            elif name == "gate":
                draw(site, item["gate"])
            else:
                draw(site)
            made = self.lots.put(key, site.made())
        return made

    def things(self, item):
        """Everything standing in the city: [(name, x, y, k, tall, seed, cell)]."""
        out, layout = [], item["layout"]
        corners = YARDS.get(item["city"], YARDS["The City"])[1]
        lamps = []                           # a few, at the crossings first
        for cell in sorted((c for c, (kind, _, _) in item["cells"].items() if kind in ("road", "boardwalk")),
                           key=lambda c: (-len(self.ways(item, c)), c)):
            if all(abs(cell[0]-x) + abs(cell[1]-y) >= LAMPS_APART for x, y in lamps):
                lamps.append(cell)
        for cell, (kind, _, _) in item["cells"].items():
            x, y = cell
            keys, rng = layout.get(cell, []), random.Random(f"{item['city']}{cell} things")
            if kind in ("garden", "water"):
                sets = (GREENS if kind == "garden" else WATERS).get(item["city"], GREENS["The City"])
                for name, (u, v) in zip(sets[(x*3 + y*5) % len(sets)], PLACED if kind == "garden" else AFLOAT):
                    out.append((name, x+u, y+v, 1, 1, rng.randrange(4), cell))
                continue
            if "gate" in keys:
                out.append(("gate", x+.5, y+.5, 1, 1, 0, cell))
            elif len(keys) == 1:
                key = keys[0]
                out.append((key, x+.47, y+.41, .74 if key == "lotus" else .7, .94, 0, cell))
            elif keys:                       # side by side
                n = len(keys)
                for i, key in enumerate(keys):
                    v = .72 - .44*i/(n-1)
                    out.append((key, x + .98-v, y + v-.02, .44 if n == 2 else .3, .76, 0, cell))
            elif kind in ("house", "stilts", "stone", "dock"):
                out.append(("house", x+.45, y+.45, .58, .86, cell, cell))
            if kind in ("road", "boardwalk"):
                free = [(.1, .9), (.9, .1), (.1, .1)]     # corners: left, right, back
                if cell in lamps:
                    out.append(("lamp", x+.9, y+.1, 1, 1, 0, cell))
                    free.remove((.9, .1))
                rng.shuffle(free)
                for u, v in free[:0 if "gate" in keys else rng.choice((1, 1, 2))]:
                    out.append((rng.choice(corners), x+u, y+v, 1, 1, rng.randrange(4), cell))
            elif len(keys) == 1 and rng.random() < .5:
                out.append((rng.choice(corners), x+.92, y+.08, 1, 1, rng.randrange(4), cell))
        roads = [(x, y) for (x, y), (kind, _, _) in item["cells"].items()     # (it would hide what's behind it)
                 if kind == "road" and not any(layout.get(c) for c in ((x, y), (x-1, y), (x-1, y+1)))
                 and item["cells"].get((x-1, y), ("",))[0] != "water"]
        if roads:                            # the well stands on the busiest street
            x, y = max(roads, key=lambda c: (len(self.ways(item, c)), -abs(c[0]-c[1])))
            out = [t for t in out if not (t[6] == (x, y) and t[1] < x+.2 and t[2] > y+.8)]
            out.append(("well", x+.15, y+.85, 1, 1, 0, (x, y)))
        return sorted(out, key=lambda t: t[1] + t[2])

    # ---- light and smoke
    def halo(self, size, color, k):
        """Soft light in a few steps, to be added to what's there."""
        key = size, color, round(k*10)
        s = self.halos.get(key)
        if s is None:
            if len(self.halos) > 200:
                self.halos.clear()
            s = pygame.Surface((size*2 + 1, size*2 + 1))
            for i in range(4):
                r = size * (1 - i/4)
                pygame.draw.circle(s, dim(color, k*(.05 + .055*i)), (size, size), r)
            self.halos[key] = s
        return s

    def shine(self, p, shown, look, now):
        """The light of all [(x, y, picture)]: where two meet the stronger
        one counts, so that a busy corner isn't washed out."""
        light = pygame.Surface((p.w, p.h))
        for x, y, made in shown:
            for i, (dx, dy, size, color) in enumerate(made.lights):
                k = GLOW[look] * (.92 + .08*math.sin(now*(2.1 + i*.7) + x + i*3))
                light.blit(self.halo(size, color, k), (x+dx-size, y+dy-size), special_flags=pygame.BLEND_RGB_MAX)
        p.s.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    def smoke(self, p, x, y, smokes, now, look):
        for n, (dx, dy, color) in enumerate(smokes):
            for i in range(5):
                k = (now*.22 + i/5 + n*.37 + x*.13) % 1
                c = tinted(color, look)
                px, py = round(x + dx + 2.4*math.sin(k*5 + i + n) + 4*k), round(y + dy - 16*k)
                size = 1 + round(2*k)
                puff = pygame.Surface((size, size))
                puff.fill(c)
                puff.set_alpha(round(150*(1-k)))
                p.s.blit(puff, (px - size//2, py - size//2))

    def around(self, p, picture, x, y, color):
        """A line around a building."""
        shape = pygame.mask.from_surface(picture.surface)
        for dx, dy in shape.outline():
            p.put(x-OX+dx, y-OY+dy, color)

    def shown(self, p, item, now):
        """One or more buildings on a scenery (the Info panel's picture)."""
        keys = item["places"]
        for i, key in enumerate(keys):
            made = self.lot(key, dict(item, gate=None))
            x = round(p.w * (i+.5) / len(keys)) if len(keys) > 1 else p.w//2
            y = p.h - 15
            if key == "lotus":
                y += 2
            p.s.blit(made.surface, (x-OX, y-OY))
            self.shine(p, [(x, y, made)], item["look"], now)
            self.smoke(p, x, y, made.smokes, now, item["look"])

    # ---- the picture
    def draw(self, target, area, item, now, dt):
        grid = self.painter.grid
        px, strip = max(1, grid.cw // 2), self.LEGEND*grid.ch
        below = pygame.Rect(area.x, area.bottom - strip, area.w, strip)
        area = pygame.Rect(area.x, area.y, area.w, area.h - strip)
        p = Pixels(area.w // px + 1, area.h // px + 1)
        w, h = area.w // px, area.h // px
        self.back(p, item, now, dt)
        ox, oy = self.camera(item, w, h, dt)
        cells, you, picked, look = item["cells"], item.get("you"), item.get("picked"), item["look"]

        def spot(x, y):
            a, b = self.top(x, y)
            return round(ox + a), round(oy + b)

        def at(cell):
            return spot(*cell)
        shade = pygame.Surface((p.w, p.h), pygame.SRCALPHA)
        for cell in cells:
            x, y = at(cell)
            y += DEPTH + 12
            pygame.draw.polygon(shade, (0, 0, 0, 84), ((x-self.W-2, y+self.H), (x, y-1), (x+self.W+2, y+self.H),
                                                      (x, y+self.H*2+1)))
        p.s.blit(shade, (0, 0))
        order = sorted(cells, key=lambda c: (c[0]+c[1], c[0]))
        for cell in order:
            x, y = at(cell)
            p.s.blit(self.ground(item, cell), (x-self.W, y))
        things = self.things(item)
        if look != "day":                    # lamplight lies on the ground
            for name, tx, ty, *_ in things:
                if name == "lamp":
                    x, y = spot(tx, ty)
                    pool = pygame.transform.scale(self.halo(16, LAMPLIGHT, 1.8 if look == "night" else .9), (45, 23))
                    p.s.blit(pool, (x-24, y-9), special_flags=pygame.BLEND_RGB_ADD)
        for cell, color in ((you, WHITE), (picked, PICK)):
            if cell in cells and (cell != you or cell != picked or color == PICK):
                self.outline(p, *at(cell), color, (0, 0))
        hero = clest = self.standing(item, dt) if you in cells else None
        lights = []
        for name, tx, ty, k, tall, seed, cell in things:
            if hero and hero[0] + hero[1] < tx + ty:
                self.walker(p, item, spot(*hero[:2]), hero[2], now)
                hero = None
            x, y = spot(tx, ty)
            made = self.lot(name, item, k, tall, seed)
            if 0 <= x+OX and x-OX <= p.w:
                p.s.blit(made.surface, (x-OX, y-OY))
                if cell == picked and name == item.get("choice"):
                    self.around(p, made, x, y, PICK)
                lights.append((x, y, made))
        if clest and not hero:               # she shows through what she's behind
            self.walker(p, item, spot(*clest[:2]), clest[2], now, .45)
        elif hero:
            self.walker(p, item, spot(*hero[:2]), hero[2], now)
        self.shine(p, lights, look, now)
        if picked in cells:                  # it shows through what stands in front
            self.outline(p, *at(picked), PICK, (0, 0), every=2)
        for x, y, made in lights:
            self.smoke(p, x, y, made.smokes, now, look)
        labels = [self.way_out(p, at, way) for way in item.get("exits", ()) if 0 <= at(way[:2])[0] <= w]
        target.blit(pygame.transform.scale(p.s, (p.w*px, p.h*px)), area, (0, 0, *area.size))
        for text, color, x, y in labels:
            self.label(target, area, text, color, area.x + x*px, area.y + y*px)
        name = item.get("name")
        if name and picked in cells:         # over what stands there
            x, y = at(picked)
            top = min([y] + [round(spot(t[1], t[2])[1] - OY + self.lot(*self._of(t, item)).surface.get_bounding_rect().top)
                             for t in things if t[6] == picked and t[0] in item["layout"].get(picked, ())])
            self.label(target, area, name, PICK, area.x + x*px, area.y + (top-2)*px - grid.ch)
        self.legend(target, below, item, now)

    @staticmethod
    def _of(thing, item):
        return thing[0], item, *thing[3:6]

    def label(self, target, area, text, color, x, y):
        s = self.painter.words(text, color, 1, shadow=True)
        target.blit(s, (min(max(x - s.get_width()//2, area.x + 6), area.right - s.get_width() - 6),
                        min(max(area.y + 2, y), area.bottom - s.get_height() - 4)))

    def standing(self, item, dt):
        """Where Clest is, gliding: (x, y, hop). In front of the buildings,
        and in the middle of a street."""
        ease, key = self.painter.ease, ("town hero", item["area"])
        cell = item["you"]
        keys = item["layout"].get(cell, ())
        aim = cell[0]+.5, cell[1]+.5
        if keys and "gate" not in keys:
            aim = (cell[0]+.62, cell[1]+.86) if len(keys) == 1 else (cell[0]+.9, cell[1]+.9)
        elif item["cells"][cell][0] not in ("road", "boardwalk", "garden", "water"):
            aim = cell[0]+.62, cell[1]+.86
        going = item.get("walk")
        if going:
            aim = going[0]+.5, going[1]+.5
        a, b = ease((*key, "x"), aim[0], dt, 9), ease((*key, "y"), aim[1], dt, 9)
        turn = (aim[0]-a) - (aim[1]-b)       # to the right of the picture, or left
        if abs(turn) > .06:
            self.facing["left"] = turn < 0
        far = abs(aim[0]-a) + abs(aim[1]-b)
        return a, b, far > .04

    def walker(self, p, item, spot, moving, now, ghost=0):
        x, y = spot
        s = self.figure(item)
        feet, w = s.get_bounding_rect().bottom, s.get_width()
        if ghost:
            s.set_alpha(round(255*ghost))
        else:
            shade = pygame.Surface((17, 7), pygame.SRCALPHA)
            pygame.draw.ellipse(shade, (0, 0, 0, 110), shade.get_rect())
            p.s.blit(shade, (x-8, y-3))
        x, y = x - w//2, y + 2 - feet
        if moving:
            y -= round(2*abs(math.sin(now*11)))
        with self.weapon(p, item, x, y, ghost or 1):
            if not moving and math.sin(now*2.2) > .3:    # breathing: only the head moves
                p.s.blit(s, (x, y-1), (0, 0, w, feet-3))
                p.s.blit(s, (x, y+feet-4), (0, feet-4, w, 4))
            else:
                p.s.blit(s, (x, y))

    def clock_at(self, area, px):
        """In the corner, under what the strip says about a place."""
        return area.right - 2*self.painter.grid.cw, area.bottom - self.painter.grid.ch//2 - 1

    def legend(self, target, area, item, now):
        super().legend(target, area, item, now)
        px = max(1, self.painter.grid.cw // 2)
        for key, cells, col in item.get("signs", ()):
            x, y = area.x + col*self.painter.grid.cw, area.y + (area.h - 16*px)//2
            if cells:
                target.blit(self.painter.picture(cells, px)[0], (x, y))
            else:                            # no picture of its own yet: its building
                s = self.lot(key, item, .46, .84).surface
                box = s.get_bounding_rect()
                s = pygame.transform.scale_by(s.subsurface(box), px)
                clip = target.get_clip()
                target.set_clip(area.inflate(0, -2))
                target.blit(s, (x + (16*px - s.get_width())//2, area.bottom - 4 - s.get_height()))
                target.set_clip(clip)
