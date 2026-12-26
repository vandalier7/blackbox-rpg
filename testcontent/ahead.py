"""What the game's own window may have to show next, so that its pictures can
be made while you play (window/loading.py). Everything here only looks: areas
that aren't built yet stay unbuilt, and nothing is rolled, revealed or saved.
"""
import tui
from testcontent import mainhud
from window.loading import MADE_OF
from worldmap import SIDES

SOON = 2 * 3600              # the next time of day is prepared this long before it comes


def look_soon(game):
    """The look of the next time of day if it's near, else None."""
    now = int(game.clock.now())
    later, here = now + SOON, mainhud.LOOKS.get(game.stage(), "day")
    hour = later % 86400 // 3600
    name = [name for start, name in game.STAGES if hour >= start][-1]
    look = mainhud.LOOKS.get(name, "day")
    return look if look != here else None


def ask(game, who, items):
    """Have [(art item, (columns, rows))] made, the likeliest first, and the
    first few in the next light too."""
    backend = tui.core.backend
    if not hasattr(backend, "prepare"):
        return
    items = [(item, size) for item, size in items if item["kind"] in MADE_OF]
    soon = look_soon(game)
    if soon:
        items = items + [(dict(item, look=soon), size) for item, size in items[:3]]
    backend.prepare(who, items)


def inside(gs, name):
    """The room for art in one of the main screen's panels."""
    _, _, w, h = gs._cols(*gs.scr.size())[name]
    return w - 2, h - 2


def with_previews(gs, item, kinds, size):
    """A map, then the scenery of all its kinds of patch, large and in Info."""
    from testcontent import isomap
    kinds = tuple(sorted(kinds))
    return [(item, size), (dict(item, kinds=kinds), size),
            *((isomap.preview(gs, kind), inside(gs, "info")) for kind in kinds)]


def arrival(gs, name, start):
    """What Travel shows right after going through an exit to `name`."""
    from testcontent import isomap
    world, size = gs.game.world, inside(gs, "map")
    if name in world.areas:
        area = world.areas[name]
        if not isomap.fits(area):
            return []
        x, y = area.entry_from(start.name)
        near = {id(area.patch(i, j)) for i in range(x - world.sight, x + world.sight + 1)
                for j in range(y - world.sight, y + world.sight + 1) if area.inside(i, j)}
        item = isomap.land(gs, area, lambda patch: patch.seen or id(patch) in near, (x, y), None)
        return with_previews(gs, item, kinds_of(area), size)
    if name in world.rules:                  # not built yet: only the scenery it can have
        from window import land
        kinds = [kind for kind in world.rules[name].patches if land.knows(kind)]
        if not kinds:
            return []
        item = {"kind": "land", "area": name, "look": mainhud.LOOKS.get(gs.game.stage(), "day"),
                "cells": {(0, 0): (kinds[0], 0, None)}, "at": (0, 0)}
        return with_previews(gs, item, kinds, size)
    return city(gs, name, start)


def city(gs, name, start):
    """The city behind an exit of the area `start`."""
    from city import CityArea
    from testcontent import cityhud, worldfit
    side = next((side for (_, _, side), to in start.exits.items() if to == name), None)
    spec, _ = worldfit.city_view(name, worldfit.OPPOSITE.get(side))
    if spec is None:
        return []
    area = CityArea(name, dict(spec, gate_to=start.name))
    item = cityhud.picture(gs.game, name, area, spec["layout"], spec["gate_side"], spec["gate"], spec["gate"])
    _, _, w, h = cityhud.geom(*gs.scr.size())["map"]
    return [(item, (w - 2, h - 2))]


def kinds_of(area):
    from testcontent import isomap
    return {area.patch(*cell).kind for cell in isomap.spots(area)}


def main_screen(gs):
    """On a patch: Travel, and what's behind the exits you stand at."""
    from testcontent import isomap
    g = gs.game
    w = g.world
    if g.city or not hasattr(tui.core.backend, "prepare"):
        return
    items = []
    if isomap.fits(w.area):
        item = isomap.land(gs, w.area, lambda patch: patch.seen, (w.x, w.y), None)
        items = with_previews(gs, item, kinds_of(w.area), inside(gs, "map"))
        items.insert(1, (gs.header.art[0], (gs.header.iw, gs.header.ih)))
    ask(g, "place", items[:3] + exits(gs, w.area, (w.x, w.y)) + items[3:])


def exits(gs, area, cell):
    return [item for (x, y, _), name in area.exits.items() if (x, y) == cell for item in arrival(gs, name, area)]


def overview(view):
    """The world map: zooming into the picked area, and the picks around it."""
    from testcontent import isomap
    gs, world = view.gs, view.art[0]
    size = view.iw, view.ih
    stamp = world["key"], view.sel, world["look"], size
    if getattr(view, "_asked", None) == stamp or not hasattr(tui.core.backend, "prepare"):
        return
    view._asked = stamp
    items = zoomed(view, view.sel)
    names = [isomap.toward(view, dx, dy) for dx, dy in SIDES.values()]
    around = [(dict(world, selected=name), size) for name in dict.fromkeys(names) if name]
    ask(view.game, "place", items[:1] + around + items[1:])


def look_around(view):
    """The Map in an area: the areas behind the exits the cursor is at."""
    gs, item, size = view.gs, view.art[0], (view.iw, view.ih)
    stamp = view.area.name, view.cx, view.cy, item["look"], size
    if getattr(view, "_asked", None) == stamp or not hasattr(tui.core.backend, "prepare"):
        return
    view._asked = stamp
    items = []
    for side in SIDES:
        to = view.beyond(side)
        if to:
            items += zoomed(view, *to)
    ask(view.game, "place", items + with_previews(gs, item, kinds_of(view.area), size)[1:]
        if view.city_spec is None else items)


def zoomed(view, name, cell=None):
    """What the Map shows zoomed into a place."""
    from testcontent import isomap
    if name not in view.known():
        return []
    area, spec, orient, cell = view.opened(name, cell)
    if not isomap.fits(area):
        return []
    item, size = isomap.zoomed(view, area, spec, orient, cell), (view.iw, view.ih)
    return [(item, size)] if spec else with_previews(view.gs, item, kinds_of(area), size)
