"""The city screen in the game's own window (demo.py): the city as a tilted
land with a building for every service (window/town.py draws it).

city.run still decides everything; it only asks this module where the panels
go and to draw the map. The row of icons is a strip under the city here: the
places on the picked patch, with their pictures and when they close.
"""
import time

import screen_sizes
import tui
import worldmap
from testcontent import ahead, isomap, mainhud

SIDE_W, INFO_W, HERE_H = 22, 26, 13
STRIP, SIGNS_AT, ICON_W = 5, 21, 9           # rows; columns: the first sign, a picture
PREVIEW_H, PREVIEW_LIGHT = 12, .74           # the picture in the Info panel

on = mainhud.on


def geom(c, r):
    """City.geom for the window: the city gets all of the middle."""
    x, y, w, h = screen_sizes.frame(c, r)
    info = max(INFO_W, min(30, (w-2-SIDE_W) - 80))
    mw = w - 2 - SIDE_W - info
    return {"frame": (x, y, w, h),
            "left": (x+1, y+1, SIDE_W, HERE_H),
            "actions": (x+1, y+1+HERE_H, SIDE_W, h-2-HERE_H),
            "map": (x+1+SIDE_W, y+1, mw, h-2),
            "icons": (x+1+SIDE_W, y+1, mw, h-2),
            "info": (x+w-1-info, y+1, info, h-2)}


# The scenery around a city, by the kind of patch it's from
BACKDROPS = {"Gullhaven": "dock", "Reedhollow": "boardwalk", "Cairnmoor": "crag"}


def picture(game, name, area, layout, gate_side, you, cursor, browse=False):
    """The city as an item for the window."""
    import city
    cells = {cell: (area.patch(*cell).kind, 1, None) for cell in isomap.spots(area)}
    now = game.clock.now()
    keys = layout.get(cursor, [])
    return {"kind": "town", "area": name, "city": name, "look": mainhud.LOOKS.get(game.stage(), "day"),
            "cells": cells, "you": you, "hero": isomap.hero(), "picked": cursor,
            "at": cursor if browse and cursor else you or next(iter(cells)), "browse": browse, "focus": cursor,
            "layout": layout, "gate": gate_side, "backdrop": BACKDROPS.get(name, "road"),
            "open": {key for keys in layout.values() for key in keys if city.is_open(key, now)},
            "exits": [(x, y, side, to, isomap.EXIT, False) for (x, y, side), to in area.exits.items()],
            "name": " & ".join(city.PLACES[key]["name"] for key in keys)}


class CityLook:
    """Draws one visit to a city (city.run)."""

    def __init__(self, game, area, panel, info, layout, orient):
        self.game, self.area, self.panel, self.info = game, area, panel, info
        self.layout, self.orient = layout, orient
        self.ui, self.walk, self.stamp = {}, None, None
        (_, _, self.side), _ = next(iter(area.exits.items()))
        panel.glass = 0
        panel.title_color = "yellow"
        info.glass = 0
        info.headroom = PREVIEW_H + 1

    def draw(self):
        """The map and the strip under it."""
        import city
        p, game = self.panel, self.game
        cursor = self.orient(p.cursor)
        here = self.orient(city.pos(game))
        choosing = self.ui.get("focus") == "icons"
        self.stamp = self.now()
        p.title = "Map"
        p.redraw_frame()
        p.clear_content()
        item = picture(game, game.city or "The City", self.area, self.layout, self.side, here,
                       cursor if p.show_cursor else None)
        keys = self.layout.get(cursor, []) if p.show_cursor else []
        item["walk"] = self.walk
        x, y = cursor
        item["keys"] = [side for side, (dx, dy) in worldmap.SIDES.items()
                        if self.area.inside(x+dx, y+dy) or side == "west"]
        if choosing:
            item["choice"] = keys[self.ui["icon"]]
            item["name"] = city.PLACES[item["choice"]]["name"]
        else:
            item["choice"] = keys[0] if len(keys) == 1 and keys[0] != "gate" else None
        self.signs(item, keys, choosing)
        p.art = [item]
        shown = [item["choice"]] if choosing else keys
        self.info.art = [{"kind": "scene", "patch": item["backdrop"], "rows": PREVIEW_H, "light": PREVIEW_LIGHT,
                          "look": item["look"], "places": shown, "city": item["city"], "open": item["open"],
                          "gate": self.side}]
        ahead.ask(game, "place", [(item, (p.iw, p.ih))])

    def signs(self, item, keys, choosing):
        """What the picked patch has: a picture, the name, when it closes."""
        import city
        p, top = self.panel, self.panel.ih - STRIP
        if not keys:
            here = tuple(p.cursor) == tuple(city.pos(self.game))
            p.write(top + 1, city.patch_label(p.cursor), fg=mainhud.TEXT, bold=True, col=SIGNS_AT + 1)
            p.write(top + 3, "You're here." if here else "Enter: walk here", fg="gray", col=SIGNS_AT + 1)
            return
        each = min(34, (p.iw - SIGNS_AT) // len(keys))
        item["signs"] = []
        for i, key in enumerate(keys):
            col = SIGNS_AT + i*each
            item["signs"].append((key, city.icon_cells(key), col))
            room = each - ICON_W - 1
            on = choosing and self.ui["icon"] == i
            text, color = city.status(key, self.game.clock.now())
            lines = tui.wrap(city.PLACES[key]["name"], room - 2)[:2]
            state = tui.wrap(text.replace(" · ", ", "), room)[:2]
            row = top + (STRIP - len(lines) - len(state)) // 2
            for line in lines:
                p.write(row, f" {line} ", col=col + ICON_W, fg="black" if on else mainhud.TEXT,
                        bg="yellow" if on else None, bold=True)
                row += 1
            for line in state:
                p.write(row, " " + line, col=col + ICON_W, fg=color)
                row += 1

    def now(self):
        g = self.game
        return g.stage(), int(g.clock.now() // 60), self.panel.iw, self.panel.ih

    def tick(self):
        """Follow the clock."""
        if self.stamp == self.now():
            return False
        self.panel.refresh()
        return True

    def rough(self, cell):
        """Streets first, then gardens, and past a building only if it must."""
        import city
        return 2 if self.layout.get(cell) else int(self.area.patch(*cell).kind in city.OPEN_GROUND)

    def path(self, start, goal):
        """The way there, along the streets where it's as short."""
        start, goal = self.orient(start), self.orient(goal)
        came, todo = {start: None}, [start]
        while todo and goal not in came:
            nxt = []
            for cell in sorted(todo, key=self.rough):
                for dx, dy in worldmap.SIDES.values():
                    to = cell[0]+dx, cell[1]+dy
                    if to not in came and self.area.inside(*to):
                        came[to] = cell
                        nxt.append(to)
            todo = nxt
        out = [goal]
        while came.get(out[-1]) is not None:
            out.append(came[out[-1]])
        return out[::-1]

    def go(self, way, minutes, seconds):
        """Clest walks all of the way; the time shows in the strip (Land.clock)."""
        scr, start = self.panel.screen, time.monotonic()
        trip = {"from": (self.panel.art[0]["area"], *way[0]), "to": way[-1], "start": 0, "stop": 1,
                "since": start, "seconds": seconds, "minutes": minutes}
        k = 0
        while k < 1:
            k = min(1, (time.monotonic()-start) / seconds)
            with scr.lock:
                self.step(way, k)
                self.panel.art[0]["hop"] = trip
            scr.render()
            time.sleep(.02)
        tui.sfx("wait_done")
        tui.core.backend.flush_keys()

    def step(self, way, k):
        """k: how much of the way is done."""
        at = min(len(way)-1, max(0, k)*(len(way)-1))
        i = min(int(at), max(0, len(way)-2))
        a, b = way[i], way[min(i+1, len(way)-1)]
        self.walk = tuple(p + (q-p)*(at-i) for p, q in zip(a, b))
        if self.panel.art:
            self.panel.art = [dict(self.panel.art[0], walk=self.walk, name="")]
