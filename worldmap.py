"""
worldmap.py - the patch-grid world and its map panel. Generic: the actual
areas, patch types and colors live in the game (see game.py).

    world = worldmap.World(rules, start="Lush Expanse", colors=PATCH_COLORS)
    worldmap.MapPanel(scr, world).run()

Pieces
    AreaRule  hand-written recipe for an area (size, patch weights,
              required patches, exits)
    Area      one generated area: a grid of Patches plus exits
    Patch     one tile: kind, exploration %, whether it's been seen
    World     all areas (built the first time you enter), where you are,
              and what you've discovered
    MapPanel  the tui panel that shows an area and lets you travel

Discovery: you see the 8 patches around you (diagonals too) and the
world remembers them. Unseen patches are blank, so the edges of an area
only show up once you've been near them.
"""

import random

import pixelart
import tui

SIDES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west"}
KEY_DIRS = {"up": "north", "w": "north", "down": "south", "s": "south",
            "left": "west", "a": "west", "right": "east", "d": "east"}


# ---------------------------------------------------------------- data

class Patch:
    def __init__(self, kind, seed):
        self.kind = kind
        self.seed = seed           # keeps its pixel texture the same
        self.explored = 0.0        # 0..1, grows with hunting/foraging/exploring
        self.explores = 0          # how many times it's been explored
        self.seen = False
        # filled in by the game's populate() hook:
        self.resources = {}        # item -> how many are left
        self.max_resources = {}    # item -> starting amount (regrowth cap)
        self.enemies = {}          # enemy -> encounter rate per roll (0..1)
        self.day_vulnerability = None
        self.night_vulnerability = None
        self.known_resources = set()
        self.known_enemies = set()
        self.lotus = False
        self.lotus_claimed = False
        self.lotus_inhabitant = None
        self.star = None
        self.star_known = False
        self.star_dead = False
        self.regrown_at = 0.0      # game time of the last regrowth
        self.regrowing = None      # item -> when each missing one is back (rules.regrow)


    # ---- saving: what the run is made of, and how far you've got
    def config(self):
        return {"kind": self.kind, "seed": self.seed,
                "max_resources": dict(self.max_resources),
                "enemies": dict(self.enemies), "lotus": self.lotus,
                "day_vulnerability": self.day_vulnerability,
                "night_vulnerability": self.night_vulnerability,
                "lotus_inhabitant": self.lotus_inhabitant, "star": self.star}

    def progress(self):
        return {"resources": dict(self.resources),
                "explored": self.explored, "explores": self.explores,
                "seen": self.seen,
                "known_resources": sorted(self.known_resources),
                "known_enemies": sorted(self.known_enemies),
                "regrown_at": self.regrown_at, "regrowing": self.regrowing,
                "lotus_claimed": self.lotus_claimed,
                "star_known": self.star_known, "star_dead": self.star_dead}

    def restore(self, config, progress=None):
        self.kind, self.seed = config["kind"], config["seed"]
        self.max_resources = dict(config["max_resources"])
        self.enemies = dict(config["enemies"])
        self.day_vulnerability = config.get("day_vulnerability")
        self.night_vulnerability = config.get("night_vulnerability")
        p = progress or {}
        self.resources = dict(p.get("resources", self.max_resources))
        self.explored = p.get("explored", 0.0)
        self.explores = p.get("explores", 0)
        self.seen = p.get("seen", False)
        self.known_resources = set(p.get("known_resources", ()))
        self.known_enemies = set(p.get("known_enemies", ()))
        self.regrown_at = p.get("regrown_at", 0.0)
        self.regrowing = p.get("regrowing")
        self.lotus = config.get("lotus", False)
        self.lotus_inhabitant = config.get("lotus_inhabitant")
        self.lotus_claimed = p.get("lotus_claimed", False)
        self.star = config.get("star")
        self.star_known = p.get("star_known", False)
        self.star_dead = p.get("star_dead", False)


class AreaRule:
    """How an area gets built. Written by hand, rolled at random.

    patches:  {kind: weight} for the random patches
    requires: {kind: count} that must exist somewhere in the area
    exits:    {side: target area name}; the spot along that side is rolled
    size:     (width, height) in patches: the box the area's blob fits in
    fill:     how much of that box the blob covers (1 = a full rectangle)
    civilized: True for towns/cities (no wilds actions there)
    danger:   multiplies encounter chances here (1.0 = normal)
    """

    def __init__(self, name, patches, requires=None, exits=None, size=(7, 7),
                 civilized=False, danger=1.0, fill=0.72):
        self.fill = fill          # share of the size's box a blob covers
        self.name = name
        self.civilized = civilized
        self.danger = danger
        self.patches = patches
        self.requires = requires or {}
        self.exits = exits or {}
        self.size = size


def blob(w, h, count, rng, blocked=(), start=None):
    """A random connected shape of `count` cells inside a w x h box, grown
    from near the middle. Cells that touch more of the shape are likelier,
    so it comes out lumpy and roundish, not stringy. Returns a set.
    blocked: cells it may not use; start: where it grows from."""
    count = max(1, min(count, w * h))
    if start is None:
        start = (w // 2 + rng.randint(-1, 1), h // 2 + rng.randint(-1, 1))
        start = (max(0, min(w - 1, start[0])), max(0, min(h - 1, start[1])))
    cells = {start}
    while len(cells) < count:
        edge, weights = [], []
        for (x, y) in cells:
            for dx, dy in SIDES.values():
                n = (x + dx, y + dy)
                if 0 <= n[0] < w and 0 <= n[1] < h and n not in cells \
                        and n not in edge and n not in blocked:
                    edge.append(n)
        if not edge:
            break
        for (x, y) in edge:
            touching = sum((x + dx, y + dy) in cells
                           for dx, dy in SIDES.values())
            weights.append(touching ** 2)
        cells.add(rng.choices(edge, weights)[0])
    return cells


def _path_to(shape, cell, w, h, blocked):
    """Cells joining `cell` to `shape` (cell included), around blocked."""
    if not shape or cell in shape:
        return [cell]
    prev, todo = {cell: None}, [cell]
    while todo:
        cur = todo.pop(0)
        if cur in shape:
            out = []
            cur = prev[cur]
            while cur is not None:
                out.append(cur)
                cur = prev[cur]
            return out
        for dx, dy in SIDES.values():
            n = (cur[0] + dx, cur[1] + dy)
            if 0 <= n[0] < w and 0 <= n[1] < h and n not in prev \
                    and (n not in blocked or n in shape):
                prev[n] = cur
                todo.append(n)
    return [cell]


class Area:
    """One generated area: a blob of patches (holes around it) plus its
    exits. Only the cells inside the blob are real patches."""

    def __init__(self, rule, rng, populate=None, fit=None):
        """fit (optional, the test build's world fitting): {"size": (w, h),
        "blocked": cells taken by other areas, "pins": {side: (x, y)} exit
        cells that must touch a neighbor's exit, "free": fn(x, y, side) ->
        whether the world cell past that exit is open}."""
        self.rule = rule
        self.name = rule.name
        self.civilized = rule.civilized
        self.w, self.h = fit["size"] if fit else rule.size
        self.known_enemies = []    # identified by hunting/exploring here
        blocked = set(fit["blocked"]) if fit else set()
        pins = dict(fit["pins"]) if fit else {}

        full = rule.civilized or rule.fill >= 1
        if full:
            shape = {(x, y) for y in range(self.h) for x in range(self.w)
                     if (x, y) not in blocked}
        elif fit:
            start = None
            for side, (px, py) in pins.items():
                dx, dy = SIDES[side]
                start = (px - dx, py - dy) if (px - dx, py - dy) not in blocked \
                    else (px, py)
                break
            if start is None:
                free = [(x, y) for y in range(self.h) for x in range(self.w)
                        if (x, y) not in blocked]
                mid = (self.w // 2, self.h // 2)
                start = min(free, key=lambda c: (abs(c[0] - mid[0]) + abs(c[1] - mid[1]),
                                                 rng.random()))
            shape = blob(self.w, self.h, round(self.w * self.h * rule.fill),
                         rng, blocked, start)
        else:
            shape = blob(self.w, self.h, round(self.w * self.h * rule.fill), rng)

        # exits sit on the outermost cells facing their side; the patch
        # inside from an exit is part of the area too
        self.exits = {}            # (x, y, side) -> target area name
        for side, target in rule.exits.items():
            dx, dy = SIDES[side]
            if side in pins:
                x, y = pins[side]
                for cell in _path_to(shape, (x, y), self.w, self.h, blocked):
                    shape.add(cell)
                self.exits[(x, y, side)] = target
                continue
            key = lambda c: c[0] * dx + c[1] * dy        # farthest this way
            far = max(key(c) for c in shape)
            options = sorted(c for c in shape if key(c) == far)
            if fit and fit.get("free"):
                def open_exit(c):
                    adjacent = (c[0] + dx, c[1] + dy)
                    return adjacent not in shape and fit["free"](*c, side)
                open_ = [c for c in options if open_exit(c)]
                if not open_:
                    # Grow the blob to an open box edge rather than pointing
                    # an exit through an already occupied patch or neighbor.
                    boundary = [(x,y) for y in range(self.h) for x in range(self.w)
                                if (x,y) not in blocked and open_exit((x,y))]
                    boundary.sort(key=lambda c: (-key(c), c))
                    for c in boundary:
                        path = _path_to(shape, c, self.w, self.h, blocked)
                        if any(p in shape for p in path):
                            shape.update(path)
                            open_ = [c]
                            break
                options = open_ or options
            x, y = rng.choice(options)
            inner = (x - dx, y - dy)
            if 0 <= inner[0] < self.w and 0 <= inner[1] < self.h and inner not in blocked:
                shape.add(inner)
            self.exits[(x, y, side)] = target

        self.holes = {(x, y) for y in range(self.h) for x in range(self.w)
                      if (x, y) not in shape}
        cells = sorted(shape)
        kinds = []
        for kind, count in rule.requires.items():
            kinds += [kind] * count
        names, weights = zip(*rule.patches.items())
        while len(kinds) < len(cells):
            kinds.append(rng.choices(names, weights)[0])
        kinds = kinds[:len(cells)]
        rng.shuffle(kinds)
        kind_at = dict(zip(cells, kinds))
        self.grid = [[Patch(kind_at.get((x, y), "void"), rng.random())
                      for x in range(self.w)] for y in range(self.h)]
        if populate:                       # the game fills patch contents
            for (x, y) in cells:
                populate(self, self.grid[y][x], rng)

    def spawn_star(self, name, rng, kinds=None):
        """Create a non-respawning starred encounter (world setup or event).
        An existing defeated instance is deliberately not replaced."""
        if any(self.patch(*c).star == name for c in self.cells()):
            return False
        choices = [c for c in self.cells() if not self.patch(*c).star
                   and not self.patch(*c).lotus
                   and (not kinds or self.patch(*c).kind in kinds)]
        if not choices:
            return False
        fresh = [c for c in choices if self.patch(*c).explored < 1]
        patch = self.patch(*rng.choice(fresh or choices))
        patch.star = name
        patch.star_known = patch.explored >= 1
        return True

    def patch(self, x, y):
        return self.grid[y][x]

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h \
            and (x, y) not in self.holes

    def cells(self):
        """Every real patch's (x, y), row by row."""
        return [(x, y) for y in range(self.h) for x in range(self.w)
                if (x, y) not in self.holes]

    # ---- saving
    def config(self):
        """The shape and the patches as generated (and as the game edited
        them at the start)."""
        return {"w": self.w, "h": self.h,
                "holes": sorted(self.holes),
                "exits": [[x, y, side, target]
                          for (x, y, side), target in self.exits.items()],
                "grid": [[p.config() for p in row] for row in self.grid]}

    def progress(self):
        return {"known_enemies": list(self.known_enemies),
                "grid": [[p.progress() for p in row] for row in self.grid]}

    @classmethod
    def restore(cls, rule, config, progress=None):
        a = cls.__new__(cls)
        a.rule, a.name, a.civilized = rule, rule.name, rule.civilized
        a.w, a.h = config["w"], config["h"]
        a.holes = {tuple(h) for h in config["holes"]}
        a.exits = {(x, y, side): target
                   for x, y, side, target in config["exits"]}
        progress = progress or {}
        a.known_enemies = list(progress.get("known_enemies", []))
        pgrid = progress.get("grid")
        a.grid = []
        for y, row in enumerate(config["grid"]):
            out = []
            for x, pc in enumerate(row):
                p = Patch(pc["kind"], pc["seed"])
                p.restore(pc, pgrid[y][x] if pgrid else None)
                out.append(p)
            a.grid.append(out)
        return a

    def exit_at(self, x, y, side):
        return self.exits.get((x, y, side))

    def entry_from(self, area_name):
        """Where you arrive when coming from another area."""
        for (x, y, side), target in self.exits.items():
            if target == area_name:
                return x, y
        cx, cy = self.w // 2, self.h // 2          # no such exit: the
        return min(self.cells(),                  # patch nearest the middle
                   key=lambda c: abs(c[0] - cx) + abs(c[1] - cy))

    def reveal(self, x, y, radius=1):
        """Mark the patches around (x, y) as seen, diagonals included."""
        for yy in range(y - radius, y + radius + 1):
            for xx in range(x - radius, x + radius + 1):
                if self.inside(xx, yy):
                    self.patch(xx, yy).seen = True


class World:
    """All the areas and where the player is."""

    def __init__(self, rules, start, colors, seed=None, sight=1,
                 populate=None):
        """populate(area, patch, rng): optional hook that fills a new
        patch's resources/enemies when its area is generated.
        Every area is made from its own seed (this one's + its name), so
        an area comes out the same whenever you first get to it."""
        self.populate = populate
        self.rules = rules
        self.colors = colors       # patch kind -> list of hex shades
        self.sight = sight         # how many patches around you you can see
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        self.rng = random.Random(self.seed)
        self.areas = {}
        # world position of each area's (0, 0) patch; only the test build
        # fits areas together (fitter: fn(world, rule, rng) -> (fit, origin))
        self.origins = {}
        self.area = self.get(start)
        self.x, self.y = self.rng.choice(self.area.cells())
        self.area.reveal(self.x, self.y, self.sight)

    def get(self, name):
        """Areas are built the first time you go there, then remembered."""
        if name not in self.areas:
            rng = random.Random(f"{self.seed}:{name}")
            fitter = getattr(self, "fitter", None)
            fit, origin = fitter(self, self.rules[name], rng) if fitter \
                else (None, None)
            if name in self.areas:     # the fitter built a neighbor first
                return self.areas[name]
            self.areas[name] = Area(self.rules[name], rng, self.populate, fit)
            if origin is not None:
                self.origins[name] = tuple(origin)
        return self.areas[name]

    # ---- saving: the run (seed and every area built so far, patch by
    # patch) and the progress (where you are, what you've seen and used)
    def config(self):
        out = {"seed": self.seed,
               "areas": {n: a.config() for n, a in self.areas.items()}}
        if hasattr(self, "layout_version"):
            out["layout_version"] = self.layout_version
        if getattr(self, "origins", None):
            out["origins"] = {n: list(o) for n, o in self.origins.items()}
        if getattr(self, "filler", None) is not None:
            out["filler"] = sorted(list(c) for c in self.filler)
        return out

    def progress(self):
        return {"area": self.area.name, "x": self.x, "y": self.y,
                "areas": {n: a.progress() for n, a in self.areas.items()}}

    @classmethod
    def restore(cls, rules, colors, config, progress, populate=None,
                sight=1):
        wd = cls.__new__(cls)
        wd.populate, wd.rules, wd.colors, wd.sight = populate, rules, \
            colors, sight
        wd.seed = config["seed"]
        wd.rng = random.Random(wd.seed)
        wd.areas = {n: Area.restore(rules[n], c,
                                    progress["areas"].get(n))
                    for n, c in config["areas"].items()}
        wd.origins = {n: tuple(o) for n, o in config.get("origins", {}).items()}
        if "filler" in config:
            wd.filler = {tuple(c) for c in config["filler"]}
        wd._restored_areas = set(wd.areas)
        if "layout_version" in config:
            wd.layout_version = config["layout_version"]
        wd.area = wd.areas[progress["area"]]
        wd.x, wd.y = progress["x"], progress["y"]
        return wd

    @property
    def here(self):
        return self.area.patch(self.x, self.y)

    def neighbor(self, side):
        """('patch', (x, y)), ('exit', area name) or None for a side."""
        dx, dy = SIDES[side]
        nx, ny = self.x + dx, self.y + dy
        if self.area.inside(nx, ny):
            return "patch", (nx, ny)
        target = self.area.exit_at(self.x, self.y, side)
        return ("exit", target) if target else None

    def move(self, side):
        dx, dy = SIDES[side]
        self.x += dx
        self.y += dy
        self.area.reveal(self.x, self.y, self.sight)

    def steps_to(self, target, start=None):
        """Fewest travel steps from start (area name, x, y; default: where
        you are) to an exit that leads to `target` (a city or an area),
        that exit included, over the areas built so far. None if no way."""
        import heapq
        start = start or (self.area.name, self.x, self.y)
        best = {start: 0}
        todo = [(0, start)]
        while todo:
            d, (name, x, y) = heapq.heappop(todo)
            if d > best.get((name, x, y), d):
                continue
            area = self.areas.get(name)
            if area is None:
                continue
            for (ex, ey, side), dest in area.exits.items():
                if (ex, ey) != (x, y):
                    continue
                if dest == target:
                    return d + 1
                other = self.areas.get(dest)
                if other is not None:
                    nxt = (dest, *other.entry_from(name))
                    if d + 1 < best.get(nxt, 1 << 30):
                        best[nxt] = d + 1
                        heapq.heappush(todo, (d + 1, nxt))
            for dx, dy in SIDES.values():
                nx, ny = x + dx, y + dy
                if area.inside(nx, ny):
                    nxt = (name, nx, ny)
                    if d + 1 < best.get(nxt, 1 << 30):
                        best[nxt] = d + 1
                        heapq.heappush(todo, (d + 1, nxt))
        return None

    def change_area(self, name):
        old = self.area.name
        self.area = self.get(name)
        self.x, self.y = self.area.entry_from(old)
        self.area.reveal(self.x, self.y, self.sight)


# ---------------------------------------------------------------- drawing

# Map patches are drawn dim while unexplored and brighten to full colour as
# exploration rises (owner 2026-12-18). Brightness = MIN + (1 - MIN) x explored.
EXPLORED_MIN_LIGHT = 0.2


def explored_light(patch):
    explored = min(1.0, max(0.0, getattr(patch, "explored", 1.0)))
    return EXPLORED_MIN_LIGHT + (1 - EXPLORED_MIN_LIGHT) * explored


def _dim(color, light):
    """color (hex) scaled toward black by `light` (1 = unchanged)."""
    if light >= 1.0:
        return color
    r, g, b = _rgb(color)[:3]
    return "#%02x%02x%02x" % (round(r * light), round(g * light), round(b * light))


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


def mark_spots(count, n):
    """Where dots go on an n x n patch for `count` things, inside a one
    pixel margin so they never touch the patch's border (n odd, >= 5):
    1 centre; 2 left and right of centre; 3 two top corners and bottom
    middle; 4 the four corners; more: corners and centre. In 5x5 the
    dots land on the inner 3x3 area (offset 1)."""
    lo, mid, hi = 1, n // 2, n - 2
    if count <= 0:
        return []
    if count == 1:
        return [(mid, mid)]
    if count == 2:
        return [(lo, mid), (hi, mid)]
    if count == 3:
        return [(lo, lo), (hi, lo), (mid, hi)]
    corners = [(lo, lo), (hi, lo), (lo, hi), (hi, hi)]
    return corners if count == 4 else corners + [(mid, mid)]


class MapPainter:
    """Turns an area into a PixelImage. Each patch is `patch_px` square
    with a `gap_px` see-through gap between patches."""

    def __init__(self, colors, patch_px=3, gap_px=1, you="#ffffff",
                 pick="#f2d33c", edge="#9a9a9a"):
        self.colors = colors
        self.patch_px = patch_px
        self.gap_px = gap_px
        self.you = you
        self.pick = pick
        self.edge = edge          # line along the area's border
        # Extra symbols (the test build's side quests): fn(area) ->
        # ({(gx, gy): (count, color)}, {(x, y, side): exit color}).
        self.mark_source = None

    @property
    def step(self):
        return self.patch_px + self.gap_px

    def size(self, area):
        return (area.w * self.step + self.gap_px,
                area.h * self.step + self.gap_px)

    def paint(self, area, you=None, picked=None, blink_on=True, marks=None, reveal=False):
        if marks is None and self.mark_source:
            marks = self.mark_source(area)[0]
        w, h = self.size(area)
        pixels = [[(0, 0, 0, 0)] * w for _ in range(h)]
        n = self.patch_px

        def put(x, y, color):
            if 0 <= x < w and 0 <= y < h:
                pixels[y][x] = _rgb(color)

        def ring(gx, gy, color):
            ox, oy = gx * self.step, gy * self.step
            for i in range(n + 2):
                put(ox + i, oy, color)
                put(ox + i, oy + n + 1, color)
                put(ox, oy + i, color)
                put(ox + n + 1, oy + i, color)

        for gy in range(area.h):
            for gx in range(area.w):
                patch = area.patch(gx, gy)
                if not patch.seen and not (reveal and area.inside(gx, gy)):
                    continue
                shades = self.colors[patch.kind]
                prng = random.Random(patch.seed)
                ox = self.gap_px + gx * self.step
                oy = self.gap_px + gy * self.step
                light = explored_light(patch)
                for y in range(n):
                    for x in range(n):
                        put(ox + x, oy + y, _dim(prng.choice(shades), light))

        # Seen wild Lotuses: a centered pink cross, or a dot on tiny maps.
        for gx, gy in area.cells() if hasattr(area, "cells") else ():
            patch = area.patch(gx, gy)
            if (not reveal and not patch.seen) or not getattr(patch, "lotus", False):
                continue
            ox = self.gap_px + gx * self.step + n // 2
            oy = self.gap_px + gy * self.step + n // 2
            for dx, dy in ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)) if n >= 5 else ((0, 0),):
                put(ox + dx, oy + dy, "#ff70bd")

        # the area's border, drawn only along seen edge patches, with a
        # break where an exit leads out
        exit_sides = {(x, y, s) for (x, y, s) in area.exits}
        for gy in range(area.h):
            for gx in range(area.w):
                if not area.patch(gx, gy).seen and not (reveal and area.inside(gx, gy)):
                    continue
                ox, oy = gx * self.step, gy * self.step
                # an edge is the grid's edge or a hole in a shaped area
                holes = getattr(area, "holes", ())

                def edge(dx, dy):
                    nx, ny = gx + dx, gy + dy
                    return (not (0 <= nx < area.w and 0 <= ny < area.h)
                            or (nx, ny) in holes)
                for side, on_edge in (("north", edge(0, -1)),
                                      ("south", edge(0, 1)),
                                      ("west", edge(-1, 0)),
                                      ("east", edge(1, 0))):
                    if not on_edge:
                        continue
                    gap = (gx, gy, side) in exit_sides
                    for i in range(n + 2):
                        if gap and 1 <= i <= n:
                            continue          # opening for the exit
                        if side == "north":
                            put(ox + i, oy, self.edge)
                        elif side == "south":
                            put(ox + i, oy + n + 1, self.edge)
                        elif side == "west":
                            put(ox, oy + i, self.edge)
                        else:
                            put(ox + n + 1, oy + i, self.edge)

        # marks: {(gx, gy): color} dots, one per point of interest, laid
        # out on the patch like dice faces (see mark_spots)
        for (gx, gy), (count, color) in (marks or {}).items():
            ox = self.gap_px + gx * self.step
            oy = self.gap_px + gy * self.step
            spots = mark_spots(count, n) if n >= 3 else [(n // 2, n // 2)]
            for dx, dy in spots:
                put(ox + dx, oy + dy, color)

        if you:
            ring(*you, self.you)
            if blink_on and not getattr(area.patch(*you), "lotus", False):  # blinking center
                ox = self.gap_px + you[0] * self.step + n // 2
                oy = self.gap_px + you[1] * self.step + n // 2
                put(ox, oy, self.you)
        if picked:
            ring(*picked, self.pick)
        return pixelart.PixelImage(w, h, pixels)

    def with_exit_markers(self, img, area, selected=None, exit_colors=None, reveal=False):
        """Draw centered pixel triangles before packing pixels into cells.
        exit_colors: {(x, y, side): color} for exits that stand out."""
        if exit_colors is None and self.mark_source:
            exit_colors = self.mark_source(area)[1]
        exit_colors = exit_colors or {}
        pad = EXIT_MARKER_PAD
        clear = (0, 0, 0, 0)
        width, height = img.width + 2 * pad, img.height + 2 * pad
        pixels = [[clear] * width for _ in range(pad)]
        pixels += [[clear] * pad + row + [clear] * pad for row in img.pixels]
        pixels += [[clear] * width for _ in range(pad)]
        n, gap, step = self.patch_px, self.gap_px, self.step
        for x, y, side in area.exits:
            if not reveal and not area.patch(x, y).seen:
                continue
            left, top = pad + x * step, pad + y * step
            cx, cy = left + gap + n // 2, top + gap + n // 2
            if side == "west":
                ox, oy = left - pad, cy - 2
            elif side == "east":
                ox, oy = left + gap + n + 2, cy - 2
            elif side == "north":
                ox, oy = cx - 2, top - pad
            else:
                ox, oy = cx - 2, top + gap + n + 2
            color = _rgb(self.pick if (x, y, side) == selected
                         else exit_colors.get((x, y, side), self.edge)
                         if area.patch(x, y).seen else self.edge)
            for dy, row in enumerate(EXIT_TRIANGLES[side]):
                for dx, bit in enumerate(row):
                    if bit == "1" and 0 <= ox + dx < width and 0 <= oy + dy < height:
                        pixels[oy + dy][ox + dx] = color
        return pixelart.PixelImage(width, height, pixels)


# ---------------------------------------------------------------- mini map

class MiniMap(tui.Panel):
    """A non-interactive map of the current area, for the game screen.
    Your patch blinks. Call .refresh() after the world changes."""

    def __init__(self, screen, world, x, y, painter=None, blink=0.45,
                 **panel_kw):
        self.world = world
        self.painter = painter or MapPainter(world.colors)
        self.blink = blink
        self._blink_on = True
        self._blink_at = 0.0
        iw, ih = self._img_size()
        panel_kw.setdefault("border", "round")
        panel_kw.setdefault("border_color", "gray")
        super().__init__(screen, x, y, iw + 4, ih + 2,
                         on_draw=lambda p: p.refresh(), **panel_kw)
        self.add_ticker(self._tick)

    def _img_size(self):
        w, h = self.painter.size(self.world.area)
        return w, (h + 1) // 2

    def refresh(self):
        area, w = self.world.area, self.world
        self.title = area.name
        self.redraw_frame()
        img = self.painter.paint(area, (w.x, w.y), None, self._blink_on)
        self.image(tui.load_frames(img, mode="color")[0], align="center")

    def _tick(self, now):
        if now - self._blink_at < self.blink:
            return False
        self._blink_at = now
        self._blink_on = not self._blink_on
        self.refresh()
        return True


# ---------------------------------------------------------------- panel

EXIT_MARKER_PAD = 4  # 3-pixel triangle depth + 1-pixel gap
MARK_REDRAW = 0.1    # seconds between redraws while a map mark fades
EXIT_TRIANGLES = {
    "west": ("001", "011", "111", "011", "001"),
    "east": ("100", "110", "111", "110", "100"),
    "north": ("00100", "01110", "11111"),
    "south": ("11111", "01110", "00100"),
}


class MapPanel(tui.Panel):
    """Shows the current area and lets the player travel.

    Pick a neighbor with arrows/wasd: pressing a direction picks the patch
    (or exit) on that side; pressing the same direction again is an error;
    another direction switches the pick straight to that side.
    enter asks to travel there, esc/q closes the map.

    Hooks you can override or pass in:
        on_travel(panel, kind, value)  instead of the default travel
                                       (confirm + wait bar + move)
        blink                          seconds per blink of your patch
    """

    def __init__(self, screen, world, painter=None, on_travel=None,
                 blink=0.45, place=None, bounds=None, describe=None,
                 info=None, **panel_kw):
        """bounds: optional fn(cols, rows) -> (x, y, w, h) for a map
        embedded in an existing layout. With no custom painter, the map
        scales to fit that space. place is for the legacy floating view."""
        self.place, self.bounds = place, bounds
        self.world = world
        self.painter = painter or MapPainter(world.colors)
        self.auto_scale = painter is None and bounds is not None
        self.describe, self.info = describe, info
        self.on_travel = on_travel
        self.pick = None
        self.blink = blink
        self._blink_on = True
        self._blink_at = 0.0
        panel_kw.setdefault("border", "round")
        panel_kw.setdefault("border_color", "yellow")
        super().__init__(screen, 0, 0, 1, 1, layout=self._layout,
                         on_draw=lambda p: p.draw_map(), **panel_kw)
        self.add_ticker(self._blink_tick)
        self._mark_at = 0.0
        self.add_ticker(self._mark_tick)

    # sizes ---------------------------------------------------------
    def _img_size(self):
        w, h = self.painter.size(self.world.area)
        return w, (h + 1) // 2

    def _layout(self, cols, rows):
        if self.bounds:
            return self.bounds(cols, rows)
        iw, ih = self._img_size()
        w, h = iw + 2 + 2 * EXIT_MARKER_PAD, ih + 4 + EXIT_MARKER_PAD
        if self.place:
            return (*self.place(cols, rows, w, h), w, h)
        return (cols - w) // 2, (rows - h) // 2, w, h

    def _scale_map(self):
        if not self.auto_scale:
            return
        # Reserve marker depth plus a one-pixel gap on each side, and
        # two terminal rows for controls.
        area, gap = self.world.area, self.painter.gap_px
        by_width = (self.iw - 2 * EXIT_MARKER_PAD - gap) // area.w - gap
        by_height = (2 * (self.ih - 2) - 2 * EXIT_MARKER_PAD - gap) // area.h - gap
        fits = max(1, min(by_width, by_height))
        # Odd side lengths give each patch a single, unambiguous center.
        self.painter.patch_px = fits if fits % 2 else fits - 1

    def _origin(self):
        iw, ih = self._img_size()
        return (self.iw - iw) // 2, max(EXIT_MARKER_PAD // 2, (self.ih - 2 - ih) // 2)

    def _fit(self):
        """Resize the panel if the area size changed."""
        cols, rows = self.screen.size()
        geom = self._layout(cols, rows)
        if geom != (self.x, self.y, self.w, self.h):
            self.resize(*geom)

    # picking -------------------------------------------------------
    def target(self):
        return self.world.neighbor(self.pick) if self.pick else None

    def choose(self, side):
        """Pick a side. Returns False (error) if there's nothing there or
        it's already picked."""
        if side == self.pick or self.world.neighbor(side) is None:
            return False
        self.pick = side
        return True

    # drawing -------------------------------------------------------
    def _blink_tick(self, now):
        if now - self._blink_at < self.blink:
            return False
        self._blink_at = now
        self._blink_on = not self._blink_on
        self.draw_map()
        return True

    def _mark_tick(self, now):
        """Marks that fade (test build side quests) need smooth redraws."""
        source = self.painter.mark_source
        if not source or now - self._mark_at < MARK_REDRAW:
            return False
        if not source(self.world.area)[0]:
            return False
        self._mark_at = now
        self.draw_map()
        return True

    def draw_map(self):
        w = self.world
        area = w.area
        self.title = "Travel · " + area.name if self.bounds else area.name
        self.redraw_frame()
        tgt = self.target()
        picked = tgt[1] if tgt and tgt[0] == "patch" else None
        self._draw_area(picked, tgt)
        line = self.ih - 2
        if tgt is None:
            text, fg = "Pick a direction", "gray"
        elif tgt[0] == "patch":
            text, fg = f"Travel {self.pick.title()}", "yellow"
        else:
            text, fg = f"To {tgt[1]}", "cyan"
        self.write(line, text, fg=fg, align="center")
        self.write(line + 1, "enter: go   esc: back" if tgt else "enter/esc: back", fg="gray",
                   align="center")
        if self.info is not None and self.describe is not None:
            if tgt and tgt[0] == "exit":
                self.info.show(tgt[1], "Travel to the neighboring area.")
            else:
                x, y = picked if picked else (w.x, w.y)
                self.info.show(*self.describe(area, x, y))

    def _draw_area(self, picked, tgt=None):
        w, area = self.world, self.world.area
        self._scale_map()
        img = self.painter.paint(area, (w.x, w.y), picked, self._blink_on)
        selected = (w.x, w.y, self.pick) if tgt and tgt[0] == "exit" else None
        img = self.painter.with_exit_markers(img, area, selected)
        cells = tui.load_frames(img, mode="color")[0]
        ox, oy = self._origin()
        self.image(cells, row=oy - EXIT_MARKER_PAD // 2, col=ox - EXIT_MARKER_PAD)

    # travelling ----------------------------------------------------
    def travel(self, kind, value):
        """Default travel: short wait bar, then move."""
        tui.wait(self.screen, "traveling", seconds=0.4, slots=3)
        if kind == "patch":
            self.world.move(self.pick)
        else:
            self.world.change_area(value)
        return True

    def run(self):
        """Map loop. Returns when the player backs out."""
        while True:
            with self.screen.lock:
                self._fit()
                self.draw_map()
                self.screen.render()
            key = tui.read_key()
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                continue
            if k in KEY_DIRS:
                tui.sfx("move" if self.choose(KEY_DIRS[k]) else "error")
            elif k == "enter":
                tgt = self.target()
                if tgt is None:
                    tui.sfx("back")
                    self.close()
                    self.screen.render()
                    return
                if self.on_travel:
                    self.on_travel(self, *tgt)
                else:
                    self.travel(*tgt)
                self.pick = None
                if getattr(self, "done", False):   # on_travel ended it
                    self.close()
                    self.screen.render()
                    return
            elif k == "e" and tui.core.backend is not None:
                from testcontent import isomap
                tui.sfx("move" if isomap.toggle_percent(self) else "error")
            elif k in ("esc", "q"):
                tui.sfx("back")
                self.close()
                self.screen.render()
                return


# ---------------------------------------------------------------- browser

class MapBrowser(MapPanel):
    """Look around the area without moving. A cursor goes over any patch
    you've seen; describe(area, x, y) -> (summary, details) is shown in
    the info panel (a tui.InfoPanel) as the cursor moves.

        worldmap.MapBrowser(scr, world, describe=fn, info=info_panel).run()
    """

    def __init__(self, screen, world, describe, info=None, **kw):
        self.cx, self.cy = world.x, world.y
        super().__init__(screen, world, describe=describe, info=info, **kw)

    def target(self):
        return None

    def draw_map(self):
        w = self.world
        area = w.area
        self.title = "Map · " + area.name if self.bounds else area.name
        self.redraw_frame()
        cursor = (self.cx, self.cy)
        self._draw_area(None if cursor == (w.x, w.y) else cursor)
        summary, details = self.describe(area, self.cx, self.cy)
        line = self.ih - 2
        self.write(line, summary[:self.iw], fg="yellow", align="center")
        self.write(line + 1, "arrows: look   esc: back", fg="gray",
                   align="center")
        if self.info is not None:
            self.info.show(summary, details)

    def run(self):
        while True:
            with self.screen.lock:
                self._fit()
                self.draw_map()
                self.screen.render()
            key = tui.read_key()
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                continue
            if k in KEY_DIRS:
                dx, dy = SIDES[KEY_DIRS[k]]
                nx, ny = self.cx + dx, self.cy + dy
                if self.world.area.inside(nx, ny) and \
                        self.world.area.patch(nx, ny).seen:
                    self.cx, self.cy = nx, ny
                    tui.sfx("move")
                else:
                    tui.sfx("error")
            elif k in ("esc", "q", "enter"):
                tui.sfx("back")
                self.close()
                self.screen.render()
                return
