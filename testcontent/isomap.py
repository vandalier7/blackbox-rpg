"""Travel and the area map in the game's own window (demo.py): the area as a
tilted land (window/land.py draws it). The terminal keeps the square map, and
so does an area with a kind of patch that has no picture yet.
"""
import time

import icons
import tui
import worldmap
from testcontent import ahead, mainhud

EXIT, PICK = (92, 184, 216), (242, 200, 74)
PREVIEW_H, PREVIEW_LIGHT = 10, .74           # the picture in the Info panel


def fits(area):
    if not mainhud.on():
        return False
    from window import land as pictures
    from city import OPEN_GROUND             # (a city's gardens and water: window/town.py)
    return all(pictures.knows(kind) or kind in OPEN_GROUND
               for kind in (area.patch(*cell).kind for cell in spots(area)))


def spots(area):
    """Every patch of an area, or of a city, which has no list of them."""
    return area.cells() if hasattr(area, "cells") else [
        (x, y) for y in range(area.h) for x in range(area.w) if area.inside(x, y)]


def rgb(color):
    if isinstance(color, tuple):
        return color
    from window.text import rgb as named
    return tuple(named(color))[:3]


def hero(faces={}):
    """The little Clest who stands on the maps."""
    if "hero" not in faces:
        faces["hero"] = icons.portrait(["clest"])
    return faces["hero"]


def land(gs, area, seen, you, picked, source=None, exit_side=None, browse=False):
    """The picture of an area. seen: fn(patch) -> whether to draw it."""
    g = gs.game
    cells = {}
    for x, y in spots(area):
        patch = area.patch(x, y)
        if not seen(patch):
            continue
        thing = None
        if patch.lotus and patch.seen:
            thing = "lotus"
        elif g.camps.get((area.name, x, y), 0) > g.clock.now():
            thing = "camp"
        cells[x, y] = patch.kind, min(1, max(0, patch.explored)), thing
    marks, tints = source(area) if source else ({}, {})
    exits = []
    for (x, y, side), name in area.exits.items():
        if (x, y) in cells:
            chosen = (x, y) == you and side == exit_side
            color = (242, 200, 74) if chosen else rgb(tints[x, y, side]) if (x, y, side) in tints else EXIT
            exits.append((x, y, side, name, color, chosen))
    return {"kind": "land", "area": area.name, "look": mainhud.LOOKS.get(g.stage(), "day"),
            "cells": cells, "you": you, "hero": hero(), "picked": picked,
            "at": picked if browse else you, "browse": browse, "exits": exits,
            "marks": {cell: rgb(color) for cell, (_, color) in marks.items()},
            "percent": gs.hud.get("percent", False)}


def tell(gs, info, summary, details, kind=None, **extra):
    """Describe a patch in the Info panel, under a picture of its scenery."""
    from window import land as pictures
    if kind and pictures.knows(kind) and info is gs.info:
        gs.hud["preview"] = preview(gs, kind, **extra)
    info.show(summary, details)


def preview(gs, kind, **extra):
    return {"kind": "scene", "patch": kind, "rows": PREVIEW_H, "light": PREVIEW_LIGHT,
            "look": mainhud.LOOKS.get(gs.game.stage(), "day"), **extra}


def zoomed(view, area, city, orient, cursor):
    """The picture of an area or a city on the Map."""
    you = (view.world.x, view.world.y) if area is view.world.area and not view.game.city else None
    if city is None:
        return land(view.gs, area, lambda patch: patch.seen or view.reveal_all, you, cursor,
                    view.painter.mark_source, browse=True)
    from testcontent import cityhud
    pos = getattr(view.game, "city_pos", None)
    if view.game.city == area.name and pos is not None and area.inside(*orient(pos)):
        you = orient(pos)
    item = cityhud.picture(view.game, area.name, area, city["layout"], city["gate_side"], you, cursor, True)
    if "gate" in city["layout"].get(cursor, ()):
        item["name"] = f"{city['gate_side'].title()} Gate"
    return item


def look_around(view):
    """The Map zoomed into an area (worldview.WorldMap): a cursor to look
    with. False where the square map has to do it."""
    area, gs = view.area, getattr(view, "gs", None)
    if gs is None or not fits(area):
        hide(view)
        return False
    city = view.city_spec
    cursor = view.cx, view.cy
    view._ring_cells = None
    view.title = "Map · " + area.name
    view.redraw_frame()
    item = zoomed(view, area, city, getattr(view, "city_orient", None), cursor)
    show(view, item)
    if city is not None:
        summary, details = view.describe_city_patch()
    elif view.reveal_all and not area.patch(*cursor).seen:
        summary, details = f"{area.patch(*cursor).kind.title()} patch", [
            tui.DetailLine("Not discovered yet.", "gray")]
    else:
        summary, details = view.describe_patch(area, *cursor)
    if view.info is not None:
        extra = {"places": city["layout"].get(cursor), **{k: item[k] for k in ("city", "open", "gate")}} if city else {}
        tell(gs, view.info, summary, details, item.get("backdrop") or area.patch(*cursor).kind, **extra)
    ahead.look_around(view)
    return True


def toggle_percent(panel):
    """The E key: show how much of each patch is explored, or hide it. It
    stays that way on every map. False where there's nothing to show (a city,
    the world, the squares)."""
    item = (panel.art or [None])[0]
    if not item or "percent" not in item:
        return False
    hud = panel.gs.hud
    hud["percent"] = item["percent"] = not item["percent"]
    return True


def show(panel, item):
    panel.glass = 0
    panel.clear_content()
    panel.art = [item]


def hide(panel):
    panel.glass = panel.art = None


def travel(gs, panel):
    """Make a Travel map draw itself this way where it can."""
    if not mainhud.on():
        return panel
    square, panel.gs = panel.draw_map, gs

    def draw_map():
        w = panel.world
        area = w.area
        if not fits(area):
            hide(panel)
            square()
            return
        target = panel.target()
        kind, value = target or (None, None)
        panel.title = "Travel · " + area.name
        panel.redraw_frame()
        item = land(gs, area, lambda patch: patch.seen, (w.x, w.y),
                    value if kind == "patch" else None, panel.painter.mark_source,
                    panel.pick if kind == "exit" else None)
        item["keys"] = [side for side in worldmap.SIDES if w.neighbor(side)]
        going = getattr(panel, "going", None)            # (a fight on the way doesn't send her back)
        if going and going["from"] == (area.name, w.x, w.y):
            item.update(hop=going, focus=going["to"])
        else:
            panel.going = None
        show(panel, item)
        x, y = value if kind == "patch" else (w.x, w.y)
        summary, details = panel.describe(area, x, y)
        if kind == "exit":
            summary, details = value, "Travel to the neighboring area."
        tell(gs, panel.info, summary, details, None if kind == "exit" else area.patch(x, y).kind)
        here = area.name, w.x, w.y, item["look"], panel.iw, panel.ih
        if here != getattr(panel, "_asked", None):       # a step further: other things may be next
            panel._asked = here
            ahead.main_screen(gs)

    panel.draw_map = draw_map
    panel.draw_map()
    return panel


def hop(panel, start, stop, seconds, minutes):
    """Clest hops to the picked patch, or off the land through an exit, for
    as long as the way takes. The time shows in the strip under the land.
    start, stop: which piece of the way, 0..1; seconds: for all of it.
    False where the wait bar has to do it (a terminal, the square map)."""
    item = (getattr(panel, "art", None) or [None])[0]
    if not item or item["kind"] != "land" or not panel.pick:
        return False
    w = panel.world
    dx, dy = worldmap.SIDES[panel.pick]
    panel.going = {"from": (w.area.name, w.x, w.y), "to": (w.x+dx, w.y+dy), "start": start, "stop": stop,
                   "since": time.monotonic(), "seconds": seconds * (stop-start), "minutes": minutes}
    panel.early = []
    with panel.screen.lock:
        panel.art = [dict(item, hop=panel.going, focus=panel.going["to"])]
    panel.screen.render()
    time.sleep(panel.going["seconds"])                   # (the window moves her at its own speed)
    keys = tui.core.backend.take_keys(worldmap.KEY_DIRS)
    if stop >= 1:
        tui.sfx("wait_done")
        panel.early = keys
    return True


def next_keys(panel):
    """Where to go next may be picked while Clest is still on her way: from
    the first arrow on, keys pressed during the hop count after it."""
    for key in getattr(panel, "early", ()):
        tui.core.backend.keys.put(key)
    panel.early = []


def world_map(view):
    """The Map's overview (worldview.WorldMap): the world as small tilted
    blocks. False in a terminal, which keeps the squares."""
    if not mainhud.on() or getattr(view, "gs", None) is None:
        return False
    g, world = view.game, view.world
    key = view.reveal_all, len(world.origins)
    if getattr(view, "_atlas", (None,))[0] != key:       # nothing else changes while it's open
        cells, places = {cell: (None, 0, None, False) for cell in view.filler_cells()}, {}
        for name, tiles in view.cities().items():
            tiles = {cell: {"garden": "grass", "water": "pond"}.get(kind, kind) for cell, kind in tiles.items()}
            places[name] = list(tiles)
            cells.update({cell: (kind, 1, name, False) for cell, kind in tiles.items()})
        for name in view.known():
            if name in world.areas:
                area, places[name] = world.areas[name], []
                for wx, wy, x, y in view.seen_cells(name):
                    patch = area.patch(x, y)
                    places[name].append((wx, wy))
                    cells[wx, wy] = patch.kind, min(1, max(0, patch.explored)), name, bool(patch.lotus)
        view._atlas = key, cells, places, hash(frozenset(cells.items()))
    _, cells, places, stamp = view._atlas
    ox, oy = world.origins.get(world.area.name, (None, None))
    you = None if ox is None else (ox + world.x, oy + world.y)
    if g.city in places:                                 # in a city: the middle of it
        spots = sorted(places[g.city])
        you = spots[len(spots)//2]
    view._ring_cells = None
    view.title = "World Map (Reveal ON)" if view.reveal_all else "World Map"
    view.redraw_frame()
    show(view, {"kind": "world", "key": stamp, "who": id(view), "cells": cells, "places": places,
                "selected": view.sel, "you": you, "look": mainhud.LOOKS.get(g.stage(), "day")})
    view.tell_about_pick()
    ahead.overview(view)
    return True


def on_screen(view, name):
    x, y = view.center(name)
    return (x-y)*5, (x+y)*3


def toward(view, dx, dy):
    """The place an arrow key leads to: the land is tilted, the keys are not,
    so up means up on the screen."""
    x, y = on_screen(view, view.sel)
    options = []
    for name in view.known():
        vx, vy = (a - b for a, b in zip(on_screen(view, name), (x, y)))
        far = (vx*vx + vy*vy) ** .5
        if name != view.sel and far:
            align = (vx*dx + vy*dy) / far
            if align > .05:
                options.append((align < .5, far / align, name))
    return min(options)[2] if options else None
