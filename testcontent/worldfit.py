"""Test build: areas fit together like puzzle pieces.

Every area has a world position (World.origins: where its (0, 0) patch
sits). A new area is placed so its exit touches the exit of a neighbor
that's already on the map, and it grows around the areas already there,
so nothing overlaps. Areas already in a save keep their patches; old saves
get positions by lining their exits up (ensure_origins).

    world.fitter = worldfit.fitter       # Game.__init__ (sidequests patch)
"""
import random

import worldmap

SIDES = worldmap.SIDES
OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}
SIZE = (7, 9)          # new wild areas: each side of the box, min..max patches
TUTORIAL = "Lush Expanse"


def cells_of(world, name):
    """World cells of a placed area's real patches."""
    ox, oy = world.origins[name]
    return {(ox + x, oy + y) for x, y in world.areas[name].cells()}


# ---- cities: their own tile maps, set right past the exit that leads in
def city_view(name, facing):
    """An oriented city spec and a reversible cell mapping. Reflect the
    canonical map just as the world placement does; saved cells stay canonical."""
    from testcontent import world as W
    spec = W.city_spec(name)
    if spec is None:
        return None, tuple
    kinds = spec["kinds"]
    h, w = len(kinds), max(len(r) for r in kinds)
    gx, gy = spec["gate"]
    flip_x = (facing == "east" and gx == 0 and w > 1) or \
        (facing == "west" and gx == w - 1 and w > 1)
    flip_y = (facing == "south" and gy == 0 and h > 1) or \
        (facing == "north" and gy == h - 1 and h > 1)

    def orient(pos):
        x, y = pos
        return (w - 1 - x if flip_x else x, h - 1 - y if flip_y else y)

    grid = [[None] * w for _ in range(h)]
    for y, row in enumerate(kinds):
        for x, kind in enumerate(row):
            nx, ny = orient((x, y))
            grid[ny][nx] = kind
    return dict(spec, kinds=grid, gate=orient(spec["gate"]),
                gate_side=facing, layout={orient(pos): keys
                                          for pos, keys in spec["layout"].items()}), orient


def city_tiles(name, facing):
    """Tiles in the same orientation as the zoomed and playable city."""
    spec, _ = city_view(name, facing)
    if spec is None:
        return {}, (0, 0)
    return ({(x, y): k for y, row in enumerate(spec["kinds"])
             for x, k in enumerate(row) if k}, spec["gate"])


def built(tiles):
    """The tiles that need room in the world: not a city's gardens and water,
    which an area may cover."""
    from city import OPEN_GROUND
    return [c for c, kind in tiles.items() if kind not in OPEN_GROUND]


def city_place(world, name, from_area, exit_cell, side):
    """{world cell: kind} for city `name` entered from an exit."""
    ox, oy = world.origins[from_area]
    dx, dy = SIDES[side]
    bx, by = ox + exit_cell[0] + dx, oy + exit_cell[1] + dy
    tiles, (gx, gy) = city_tiles(name, OPPOSITE[side])
    return {(bx - gx + x, by - gy + y): k for (x, y), k in tiles.items()}


def cities(world):
    """city name -> (from area, exit (x, y), side, {world cell: kind}),
    for every city a placed area has an exit to."""
    out = {}
    for name, (ox, oy) in world.origins.items():
        area = world.areas.get(name)
        if area is None:
            continue
        for (x, y, side), target in area.exits.items():
            if target in world.rules or target in out:
                continue
            out[target] = (name, (x, y), side,
                           city_place(world, target, name, (x, y), side))
    return out


def occupied(world):
    out = {}
    for name in world.origins:
        if name in world.areas:
            for c in cells_of(world, name):
                out[c] = name
    for name, (*_, tiles) in cities(world).items():
        for c in built(tiles):
            out.setdefault(c, name)
    return out


def reserved(world):
    """World cell just past each exit toward an area not built yet ->
    that area (its exit has to land there)."""
    out = {}
    for name, (ox, oy) in world.origins.items():
        area = world.areas.get(name)
        if area is None:
            continue
        for (x, y, side), target in area.exits.items():
            if target in world.origins:
                continue
            dx, dy = SIDES[side]
            out[(ox + x + dx, oy + y + dy)] = target
    return out


def _edge_cells(side, w, h):
    """Box cells on the edge facing `side`."""
    if side == "west":
        return [(0, y) for y in range(h)]
    if side == "east":
        return [(w - 1, y) for y in range(h)]
    if side == "north":
        return [(x, 0) for x in range(w)]
    return [(x, h - 1) for x in range(w)]


def _neighbors(world, name):
    """(neighbor name, my side toward it, world cell my exit must take)
    for each placed area with an exit to `name`."""
    out = []
    for other, (ox, oy) in world.origins.items():
        area = world.areas.get(other)
        if area is None:
            continue
        for (x, y, side), target in area.exits.items():
            if target != name:
                continue
            dx, dy = SIDES[side]
            out.append((other, OPPOSITE[side], (ox + x + dx, oy + y + dy)))
    return out


def _path(world, name):
    """Shortest exit path from a placed area to `name` (list of names)."""
    rules = world.rules
    start = [n for n in world.origins if n in world.areas]
    prev = {n: None for n in start}
    todo = list(start)
    while todo:
        cur = todo.pop(0)
        if cur == name:
            out = []
            while cur is not None:
                out.append(cur)
                cur = prev[cur]
            return out[::-1]
        for target in rules[cur].exits.values():
            if target in rules and target not in prev:
                prev[target] = cur
                todo.append(target)
    return None


def fitter(world, rule, rng):
    """World.get hook: (fit, origin) for a new area."""
    name = rule.name
    placed = [n for n in world.origins if n in world.areas]
    if not placed:
        return None, (0, 0)
    near = _neighbors(world, name)
    if not near:
        # built before you got near it: build the areas on the way first
        path = _path(world, name)
        if path and len(path) > 2:
            world.get(path[-2])
            if name in world.areas:
                return None, None
            near = _neighbors(world, name)
    if rule.civilized:
        w, h = rule.size
    else:
        w, h = rng.randint(*SIZE), rng.randint(*SIZE)
    taken = occupied(world)
    held = reserved(world)
    if not near:                       # nothing connects: far off on its own
        right = max((x for x, _ in taken), default=0) + 3
        return {"size": (w, h), "blocked": set(), "pins": {}}, (right, 0)

    # the neighbor you came from leads; others are matched if they can be
    lead = next((n for n in near if n[0] == world.area.name), near[0])
    _, lead_side, lead_cell = lead
    best = None
    edge = _edge_cells(lead_side, w, h)
    rng.shuffle(edge)
    for ex, ey in edge:
        ox, oy = lead_cell[0] - ex, lead_cell[1] - ey
        blocked = {(x, y) for y in range(h) for x in range(w)
                   if (ox + x, oy + y) in taken
                   or held.get((ox + x, oy + y), name) != name}
        if (ex, ey) in blocked:
            continue
        pins = {lead_side: (ex, ey)}
        for other, side, cell in near:
            if side in pins:
                continue
            lx, ly = cell[0] - ox, cell[1] - oy
            # (any open cell of the box will do; the neighbor's patch sits
            # right past it, so the shape can't spill there)
            if 0 <= lx < w and 0 <= ly < h and (lx, ly) not in blocked:
                pins[side] = (lx, ly)
        room = w * h - len(blocked)
        score = (len(pins), room)
        if best is None or score > best[0]:
            best = (score, (ox, oy), blocked, pins)
    if best is None:
        # If an unseen, newly generated gate was boxed in by other branches,
        # try another boundary patch on the same side before giving up.
        source, _, _ = lead
        parent = world.areas[source]
        parent_side = OPPOSITE[lead_side]
        old = next(k for k,v in parent.exits.items() if k[2] == parent_side and v == name)
        if source not in getattr(world, "_restored_areas", ()) and not parent.patch(*old[:2]).seen:
            px,py = world.origins[source]
            dx,dy = SIDES[parent_side]
            alternatives = sorted(parent.cells(), key=lambda c: (-(c[0]*dx+c[1]*dy), c))
            for x,y in alternatives:
                if parent.patch(x,y).seen or parent.inside(x+dx,y+dy):
                    continue
                cell = (px+x+dx, py+y+dy)
                if cell in taken or held.get(cell, name) != name:
                    continue
                for ex,ey in edge:
                    ox,oy = cell[0]-ex,cell[1]-ey
                    blocked = {(i,j) for j in range(h) for i in range(w)
                               if (ox+i,oy+j) in taken or held.get((ox+i,oy+j),name) != name}
                    if (ex,ey) in blocked:
                        continue
                    score = (1,w*h-len(blocked))
                    if best is None or score > best[0]:
                        best = (score,(ox,oy),blocked,{lead_side:(ex,ey)})
                        replacement = (x,y,parent_side)
            if best is not None:
                del parent.exits[old]
                parent.exits[replacement] = name
    if best is None:
        # A legacy or discovered gate cannot be moved. Keep its geometry
        # intact and place the linked area separately rather than overlap.
        right = max((x for x, _ in taken), default=0) + 3
        return {"size": (w, h), "blocked": set(), "pins": {}}, (right, 0)
    _, (ox, oy), blocked, pins = best

    def free(x, y, side):
        dx, dy = SIDES[side]
        cell = (ox + x + dx, oy + y + dy)
        if cell in taken or cell in held:
            return False
        target = rule.exits.get(side)
        if target in world.rules:
            # An unbuilt neighbor needs an open corridor beyond the box.
            # A gate into an interior hole can be impossible to fit later.
            if 0 <= x + dx < w and 0 <= y + dy < h:
                return False
            return all((cell[0] + dx*i, cell[1] + dy*i) not in taken
                       and (cell[0] + dx*i, cell[1] + dy*i) not in held
                       for i in range(1, 3))
        # a city: its whole map has to fit outside this area's box
        tiles, (gx, gy) = city_tiles(target, OPPOSITE[side])
        for tx, ty in built(tiles):
            c = (cell[0] - gx + tx, cell[1] - gy + ty)
            if c in taken or c in held or \
                    (ox <= c[0] < ox + w and oy <= c[1] < oy + h):
                return False
        return True

    return {"size": (w, h), "blocked": blocked, "pins": pins,
            "free": free}, (ox, oy)


def ensure_origins(world):
    """Positions for areas built before fitting existed (old saves): the
    first one at (0, 0), the rest lined up exit to exit."""
    if not hasattr(world, "origins"):
        world.origins = {}
    if not world.areas:
        return
    if not world.origins:
        first = TUTORIAL if TUTORIAL in world.areas else next(iter(world.areas))
        world.origins[first] = (0, 0)
    changed = True
    while changed:
        changed = False
        for name, area in world.areas.items():
            if name in world.origins:
                continue
            for other, side, cell in _neighbors(world, name):
                mine = next(((x, y) for (x, y, s), t in area.exits.items()
                             if t == other and s == side), None)
                if mine is None:
                    continue
                world.origins[name] = (cell[0] - mine[0], cell[1] - mine[1])
                changed = True
                break
    for name in world.areas:           # anything still loose: off to the side
        if name not in world.origins:
            right = max((x for x, _ in occupied(world)), default=0) + 3
            world.origins[name] = (right, 0)


def generate_all(world):
    """Build missing areas in depth-first order, without moving or revealing."""
    seen = set()

    def visit(name):
        if name in seen or name not in world.rules:
            return
        seen.add(name)
        if name not in world.areas:
            world.get(name)
        for side in ("north", "east", "south", "west"):
            visit(world.rules[name].exits.get(side))

    visit(world.area.name)
    # Also handle disconnected rules (including content added to older saves).
    for name in sorted(world.rules):
        visit(name)


FILL_REACH = 2         # gaps up to 2*FILL_REACH patches wide get filled


def fill_gaps(world):
    """Solid filler patches for the gaps between and inside areas: a
    morphological closing of everything placed. They belong to no area, so
    they can't be entered. Once every area is built the layout is final:
    the filler is then kept in World.filler, saved, and never changes. Until
    then it is worked out from the areas built so far (nothing is built or
    revealed just to draw it)."""
    if getattr(world, "filler", None) is not None:
        return world.filler
    complete = all(name in world.areas for name in world.rules)
    key = (len(world.areas), len(world.origins))
    cached = getattr(world, "_filler_temp", None)
    if cached and cached[0] == key:
        return cached[1]
    taken = set(occupied(world))
    reach = range(-FILL_REACH, FILL_REACH + 1)
    grown = {(x + dx, y + dy) for x, y in taken for dx in reach for dy in reach}
    closed = {c for c in grown
              if all((c[0] + dx, c[1] + dy) in grown for dx in reach for dy in reach)}
    filler = closed - taken - set(reserved(world))
    if complete:
        world.filler = filler
    else:
        world._filler_temp = (key, filler)
    return filler


def install(world):
    ensure_origins(world)
    world.fitter = fitter
    from testcontent.world import LAYOUT_VERSION
    world.layout_version = LAYOUT_VERSION
    return world


def hook_worlds(marker="Saltwind Coast"):
    """Fit every test-build world (one whose rules have `marker`) the
    first time it builds or looks up an area."""
    if getattr(worldmap.World.get, "_fit_hooked", False):
        return
    orig = worldmap.World.get

    def get(self, name):
        if "fitter" not in self.__dict__ and marker in self.rules:
            install(self)
        area = orig(self, name)
        if marker in self.rules:
            from testcontent.world import LOTUS_AREAS, TUTORIAL_AREA
            if name in LOTUS_AREAS and name != TUTORIAL_AREA and not any(
                    area.patch(*c).lotus for c in area.cells()):
                exits = {(x,y) for x,y,_ in area.exits}
                cells = [c for c in area.cells() if c not in exits
                         and area.patch(*c).kind != "village" and not area.patch(*c).star]
                if cells:
                    rng = random.Random(f"{self.seed}:{name}:lotus")
                    area.patch(*rng.choice(cells)).lotus = True
        return area
    get._fit_hooked = True
    worldmap.World.get = get
