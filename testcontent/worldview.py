"""Test build: the Map is a world map.

Discovered areas, fitted together (worldfit). Preview mode shows the whole world
without changing discovery; each visible patch is 2x2 pixels, no gaps. Arrows pick an area the way the skill tree
picks a node (the camera glides there); the Info panel sums the area up.
Enter zooms into the area (the old per-area map, in the same panel);
pressing past an exit there opens the area on the other side. Esc goes
back out, then closes.

    worldview.WorldMap(scr, game, bounds=fn, info=info_panel,
                       describe_patch=fn(area, x, y),
                       describe_area=fn(area), marks=fn(area)).run()
"""
import math
import random
import time

import tui
import worldmap
from testcontent import worldfit

PAN_SECONDS = 0.0            # camera snaps (0.3 glides, like the skill tree)
BLINK = 0.45
MARK_REDRAW = 0.1
OTHER_LIGHT = 0.6            # areas other than the picked one are dimmer
UNEXPLORED_LIGHT = 0.55      # unexplored patches still read on the world map
YOU = "#ffffff"
LOTUS = "#ff70bd"
FILLER = ["#4a4a4e", "#424246", "#505055"]   # the rock between areas
FILLER_LIGHT = 0.5
PULSE_SECONDS = 1.2          # the selected area's white outline: one fade cycle
PULSE_FRAME = 0.05           # outline repaint spacing while it pulses
PULSE_DARK = "#2e2e2e"       # how far the outline fades down


def _mix(a, b, p):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * p) for x, y in zip(ca, cb))


RING = object()               # marks an outline half in WorldMap._ring_cells


class WorldMap(tui.Panel):
    def __init__(self, screen, game, bounds, info, describe_patch,
                 describe_area, marks=None):
        self.game = game
        self.world = worldfit.install(game.world) \
            if "fitter" not in game.world.__dict__ else game.world
        self.info = info
        self.describe_patch = describe_patch
        self.describe_area = describe_area
        self.mode = "world"
        self.reveal_all = getattr(game, "_world_map_reveal", False)
        self.sel = self.world.area.name
        self.area = None                 # the zoomed area or city
        self.city_spec = None
        self.cx = self.cy = 0
        self.painter = worldmap.MapPainter(self.world.colors)
        self.painter.mark_source = marks
        import city
        self.city_painter = worldmap.MapPainter(city.COLORS)
        self.camera = self.start = self.target = self.center(self.sel)
        self.started, self.duration = 0.0, 0.0
        self._blink_on, self._blink_at, self._mark_at = True, 0.0, 0.0
        self._pulse_at = 0.0
        super().__init__(screen, 0, 0, 1, 1, layout=bounds, border="round",
                         border_color="yellow",
                         on_draw=lambda p: p.draw_view())
        self.add_ticker(self.tick)

    # ---- areas (and cities) on the map
    def _reveal(self, reveal):
        return self.reveal_all if reveal is None else reveal

    def cities(self, reveal=None):
        """Cities whose way in you've seen: name -> {world cell: kind}."""
        out = {}
        for name, (src, (x, y), _, tiles) in worldfit.cities(self.world).items():
            if tiles and (self._reveal(reveal) or self.world.areas[src].patch(x, y).seen):
                out[name] = tiles
        return out

    def seen_cells(self, name, reveal=None):
        if name not in self.world.areas:
            tiles = self.cities(reveal).get(name, {})
            return [(wx, wy, wx, wy) for wx, wy in tiles]
        if name not in self.world.origins:
            return []
        area, (ox, oy) = self.world.areas[name], self.world.origins[name]
        return [(ox + x, oy + y, x, y) for x, y in area.cells()
                if self._reveal(reveal) or area.patch(x, y).seen]

    def known(self, reveal=None):
        return [n for n in self.world.areas
                if n in self.world.origins and self.seen_cells(n, reveal)] + \
            list(self.cities(reveal))

    def filler_cells(self):
        """Filler patches to draw: all of them when revealed, otherwise those
        within reach of a patch you've seen."""
        filler = worldfit.fill_gaps(self.world)
        if self.reveal_all:
            return filler
        seen = set()
        for name in self.known():
            seen.update((x, y) for x, y, _, _ in self.seen_cells(name))
        key = (len(seen), len(filler))
        if getattr(self, "_filler_key", None) != key:
            reach = range(-worldfit.FILL_REACH, worldfit.FILL_REACH + 1)
            near = {(x + dx, y + dy) for x, y in seen for dx in reach for dy in reach}
            self._filler_key, self._filler_cache = key, filler & near
        return self._filler_cache

    def toggle_reveal(self):
        if self.mode != "world":
            return
        if not self.reveal_all:
            worldfit.generate_all(self.world)
        self.reveal_all = not self.reveal_all
        self.game._world_map_reveal = self.reveal_all
        if self.sel not in self.known():
            self.sel = self.world.area.name
        self.focus(self.sel)

    def center(self, name):
        cells = self.seen_cells(name)
        if not cells:
            return (0.0, 0.0)
        return (sum(c[0] for c in cells) / len(cells) + 0.5,
                sum(c[1] for c in cells) / len(cells) + 0.5)

    # ---- camera (smoothstep, interruptible: starts from where it is)
    def transition(self, now):
        if not self.duration:
            return False
        t = min(1.0, max(0.0, (now - self.started) / self.duration))
        eased = t * t * (3 - 2 * t)
        self.camera = tuple(a + (b - a) * eased
                            for a, b in zip(self.start, self.target))
        if t >= 1:
            self.camera, self.duration = self.target, 0.0
        return True

    def focus(self, name, now=None):
        now = time.monotonic() if now is None else now
        self.transition(now)
        self.sel = name
        self.start, self.target = self.camera, self.center(name)
        if PAN_SECONDS <= 0:            # snap
            self.camera, self.duration = self.target, 0.0
            return
        self.started, self.duration = now, PAN_SECONDS

    def tick(self, now):
        changed = self.transition(now)
        pulse = False
        if self.mode == "world" and now - self._pulse_at >= PULSE_FRAME:
            self._pulse_at, pulse = now, True
        if now - self._blink_at >= BLINK:
            self._blink_at, self._blink_on = now, not self._blink_on
            changed = True
        if self.mode == "area" and self.city_spec is None and self.painter.mark_source and \
                now - self._mark_at >= MARK_REDRAW and \
                self.painter.mark_source(self.area)[0]:
            self._mark_at, changed = now, True
        if changed:
            self.draw_view()
        elif pulse and getattr(self, "_ring_cells", None):
            self.draw_ring()            # only the outline: a few dozen cells
            return True
        return changed

    def _look(self, top, bottom):
        if top == bottom:
            return (" ", None, top)
        if bottom is None:
            return ("\u2580", top, None)
        if top is None:
            return ("\u2584", bottom, None)
        return ("\u2580", top, bottom)

    def _edge(self):
        wave = 0.5 - 0.5 * math.cos(2 * math.pi * time.monotonic() / PULSE_SECONDS)
        return _mix(PULSE_DARK, "#ffffff", wave)

    def draw_ring(self):
        """Repaint just the outline's cells with the pulse's current color."""
        edge = self._edge()
        for (col, row), halves in self._ring_cells.items():
            top, bottom = (edge if v is RING else v for v in halves)
            char, fg, bg = self._look(top, bottom)
            self.write(row, char, fg=fg, bg=bg, col=col)

    # ---- moving
    def pick_area(self, dx, dy):
        """The area that way, chosen like the skill tree's next node."""
        from testcontent import isomap, mainhud
        if mainhud.on():
            return isomap.toward(self, dx, dy)
        x, y = self.center(self.sel)
        options = []
        for name in self.known():
            if name == self.sel:
                continue
            nx, ny = self.center(name)
            vx, vy = nx - x, ny - y
            dist = math.hypot(vx, vy) or 1e-9
            align = (vx * dx + vy * dy) / dist
            if align > 0.05:
                # well in line first, then the nearest of those
                options.append((align < 0.5, dist / align, name))
        return min(options)[2] if options else None

    def opened(self, name, cell=None):
        """What zoom() opens: (area, city spec, its orientation, cell)."""
        spec = orient = None
        if name in self.world.areas:
            area = self.world.areas[name]
        else:
            import city
            src, _, side, _ = worldfit.cities(self.world)[name]
            spec, orient = worldfit.city_view(name, worldfit.OPPOSITE[side])
            spec["gate_to"] = src
            area = city.CityArea(name, spec)
            if cell is None:
                pos = getattr(self.game, "city_pos", None)
                if self.game.city == name and pos is not None and area.inside(*orient(pos)):
                    cell = orient(pos)
                else:
                    cell = spec["gate"]
        if cell is None:
            if area is self.world.area:
                cell = (self.world.x, self.world.y)
            else:
                mx, my = self.center(name)
                ox, oy = self.world.origins[name]
                cell = min(((x, y) for _, _, x, y in self.seen_cells(name)),
                           key=lambda c: abs(c[0] + ox + .5 - mx) + abs(c[1] + oy + .5 - my))
        return area, spec, orient, cell

    def zoom(self, name, cell=None):
        tui.core.new_place()
        area, self.city_spec, orient, (self.cx, self.cy) = self.opened(name, cell)
        if orient:
            self.city_orient = orient
        self.mode, self.area, self.sel = "area", area, name
        self.camera = self.target = self.center(name)
        self.duration = 0.0

    def step_area(self, side):
        """Arrow in the zoomed area: next patch, or through an exit."""
        dx, dy = worldmap.SIDES[side]
        area = self.area
        nx, ny = self.cx + dx, self.cy + dy
        if area.inside(nx, ny) and (self.reveal_all or area.patch(nx, ny).seen):
            self.cx, self.cy = nx, ny
            return True
        beyond = self.beyond(side)
        if beyond:
            self.zoom(*beyond)
        return bool(beyond)

    def beyond(self, side):
        """(place, cell) behind the exit at the cursor on that side, or None."""
        area = self.area
        target = area.exit_at(self.cx, self.cy, side)
        if target and target in self.cities():
            _, _, direction, _ = worldfit.cities(self.world)[target]
            spec, _ = worldfit.city_view(target, worldfit.OPPOSITE[direction])
            return target, spec["gate"]
        if target and target in self.world.areas and target in self.known():
            other = self.world.areas[target]
            x, y = other.entry_from(area.name)
            if not self.reveal_all and not other.patch(x, y).seen:
                seen = [(c[2], c[3]) for c in self.seen_cells(target)]
                x, y = min(seen, key=lambda c: abs(c[0] - x) + abs(c[1] - y))
            return target, (x, y)

    # ---- drawing
    def draw_view(self):
        if self.mode == "world":
            from testcontent import isomap
            if not isomap.world_map(self):
                self.glass = self.art = None
                self.draw_world()
        else:
            self.draw_area()

    def _base(self, key, shades):
        """A patch's fixed color, picked once (cached: no rng per frame)."""
        cache = self.__dict__.setdefault("_colors", {})
        if key not in cache:
            cache[key] = random.Random(str(key)).choice(shades)
        return cache[key]

    def draw_world(self):
        """Each patch is one big square pixel: 2 columns x 1 row of
        background color. The Lotus is one small (half-cell) pixel."""
        self.title = "World Map (Reveal ON)" if self.reveal_all else "World Map"
        self.redraw_frame()
        self.clear_content()
        w, h = self.iw, max(1, self.ih - 2)
        camx, camy = self.camera
        offx = round(w / 2 - camx * 2)       # snapped once: no shimmer
        offy = round(h / 2 - camy)
        grid = {}                            # (wx, wy) -> bg color
        lotus = set()
        real = set()
        you = (self.world.area.name, self.world.x, self.world.y)
        import city
        for wx, wy in self.filler_cells():          # solid rock: can't be entered
            grid[(wx, wy)] = worldmap._dim(
                self._base(("filler", wx, wy), FILLER), FILLER_LIGHT)
        for name, tiles in self.cities().items():
            light = OTHER_LIGHT if name != self.sel else 1
            for (wx, wy), kind in tiles.items():
                grid[(wx, wy)] = worldmap._dim(
                    self._base((name, wx, wy), city.COLORS.get(kind, ["#8a8a8a"])), light)
                real.add((wx, wy))
        for name in self.known():
            if name not in self.world.areas:
                continue
            area = self.world.areas[name]
            other = name != self.sel
            for wx, wy, x, y in self.seen_cells(name):
                patch = area.patch(x, y)
                explored = min(1.0, max(0.0, patch.explored))
                light = (UNEXPLORED_LIGHT + (1 - UNEXPLORED_LIGHT) * explored) \
                    * (OTHER_LIGHT if other else 1)
                grid[(wx, wy)] = worldmap._dim(
                    self._base((name, x, y), self.world.colors[patch.kind]), light)
                if (self.reveal_all or patch.seen) and patch.lotus:
                    lotus.add((wx, wy))
                real.add((wx, wy))
        # small pixels (half a cell tall, one column wide): a patch is 2x2
        small = {}
        for (wx, wy), color in grid.items():
            for i in (0, 1):
                for j in (0, 1):
                    small[(wx * 2 + i, wy * 2 + j)] = color
        for wx, wy in lotus:                 # the Lotus: top-left small pixel
            small[(wx * 2, wy * 2)] = LOTUS
        # the selected area's outline: a 1-small-pixel ring that pulses
        mine = {(c[0] * 2 + i, c[1] * 2 + j) for c in self.seen_cells(self.sel)
                for i in (0, 1) for j in (0, 1)}
        ring = {(x + dx, y + dy) for x, y in mine
                for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - mine
        edge = self._edge()
        for cell in ring:
            small[cell] = edge
        if self._blink_on and you[0] in self.world.origins:    # you: one small pixel
            ox, oy = self.world.origins[you[0]]
            small[((ox + you[1]) * 2 + 1, (oy + you[2]) * 2 + 1)] = YOU
        # to cells: top and bottom half of each
        cells = {}
        ring_cells = {}
        for (sx, sy), color in small.items():
            col, row = sx + offx * 1, sy // 2 + offy
            if 0 <= row < h and 0 <= col < w:
                cells.setdefault((col, row), [None, None])[sy % 2] = color
                if (sx, sy) in ring and color == edge:
                    ring_cells[(col, row)] = True
        # remember the outline's cells (ring halves marked) for draw_ring
        self._ring_cells = {}
        for cell in ring_cells:
            col, row = cell
            halves = list(cells[cell])
            for half in (0, 1):
                sx, sy = col - offx, (row - offy) * 2 + half
                if (sx, sy) in ring and halves[half] == edge:
                    halves[half] = RING
            self._ring_cells[cell] = halves
        rows = {}
        for (col, row), (top, bottom) in cells.items():
            look = self._look(top, bottom)
            rows.setdefault(row, []).append((col, look))
        for row, items in rows.items():
            items.sort()
            run_col, run_look, text = None, None, ""
            for col, look in items:
                if look == run_look and run_col + len(text) == col:
                    text += look[0]
                    continue
                if run_look:
                    self.write(row, text, fg=run_look[1], bg=run_look[2], col=run_col)
                run_col, run_look, text = col, look, look[0]
            if run_look:
                self.write(row, text, fg=run_look[1], bg=run_look[2], col=run_col)
        line = self.ih - 2
        self.write(line, self.sel[:self.iw], fg="yellow", align="center")
        controls = "arrows: area  enter: open  esc: back"
        if len(controls) > self.iw:
            controls = "arrows  enter  esc"
        self.write(line + 1, controls[:self.iw], fg="gray", align="center")
        self.tell_about_pick()

    def tell_about_pick(self):
        """The picked area or city, in the Info panel."""
        info_key = (self.sel, self.reveal_all)
        if self.info is not None and getattr(self, "_info_key", None) != info_key:
            self._info_key = info_key          # only when it changes, not every pulse
            if self.sel in self.world.areas:
                summary, details = self.describe_area(self.world.areas[self.sel])
            else:
                summary = f"{self.sel} · city"
                details = [tui.DetailLine("A city: shops, an inn, guild work.", "gray"),
                           tui.DetailLine(""),
                           tui.DetailLine("Lotus", "magenta", value="For rent")]
            self.info.show(summary, details)

    def _paint(self, row, col, width, color):
        if col < 0:
            width += col
            col = 0
        width = min(width, self.iw - col)
        if width > 0:
            self.write(row, " " * width, bg=color, col=col)

    def draw_area(self):
        from testcontent import isomap
        if isomap.look_around(self):
            return
        self._ring_cells = None
        area = self.area
        painter = self.city_painter if self.city_spec is not None else self.painter
        gap = painter.gap_px
        pad = worldmap.EXIT_MARKER_PAD
        self.title = "Map · " + area.name
        self.redraw_frame()
        self.clear_content()
        by_w = (self.iw - 2 * pad - gap) // area.w - gap
        by_h = (2 * (self.ih - 2) - 2 * pad - gap) // area.h - gap
        fits = max(1, min(by_w, by_h))
        painter.patch_px = fits if fits % 2 else fits - 1
        here = area is self.world.area and not self.game.city
        you = (self.world.x, self.world.y) if here else None
        marks = None
        if self.city_spec is not None:
            if self.game.city == area.name:
                pos = getattr(self.game, "city_pos", None)
                if pos is not None and area.inside(*self.city_orient(pos)):
                    you = self.city_orient(pos)
            marks = {p: (len(keys), "#f2c230")
                     for p, keys in self.city_spec["layout"].items() if p != you}
        cursor = (self.cx, self.cy)
        img = painter.paint(area, you, None if cursor == you else cursor,
                            self._blink_on, marks=marks, reveal=self.reveal_all)
        img = painter.with_exit_markers(img, area, None, reveal=self.reveal_all)
        cells = tui.load_frames(img, mode="color")[0]
        iw, ih = painter.size(area)
        ih = (ih + 1) // 2
        ox = (self.iw - iw) // 2
        oy = max(pad // 2, (self.ih - 2 - ih) // 2)
        self.image(cells, row=oy - pad // 2, col=ox - pad)
        if self.city_spec is not None:
            summary, details = self.describe_city_patch()
        elif self.reveal_all and not area.patch(self.cx, self.cy).seen:
            summary = f"{area.patch(self.cx, self.cy).kind.title()} patch"
            details = [tui.DetailLine("Not discovered yet.", "gray")]
            if area.patch(self.cx, self.cy).lotus:
                summary = "Wild Lotus"
                details.append(tui.DetailLine("Lotus", "magenta", value="Unclaimed"))
        else:
            summary, details = self.describe_patch(area, self.cx, self.cy)
        line = self.ih - 2
        self.write(line, summary[:self.iw], fg="yellow", align="center")
        self.write(line + 1, "arrows: look   esc: world map"[:self.iw],
                   fg="gray", align="center")
        if self.info is not None:
            self.info.show(summary, details)

    def describe_city_patch(self):
        import city
        spec = self.city_spec
        keys = spec["layout"].get((self.cx, self.cy), [])
        names, details = [], []
        for key in keys:
            if key == "gate":
                name = f"{spec['gate_side'].title()} Gate"
                desc = f"Exit to {spec['gate_to']}."
            else:
                place = city.PLACES[key]
                name, desc = place["name"], place["desc"]
            names.append(name)
            if details:
                details.append(tui.DetailLine(""))
            details.extend([tui.DetailLine(name, "yellow", bold=True),
                            tui.DetailLine(desc, "gray"),
                            tui.DetailLine(city.hours_line(key), "gray")])
        if not names:
            return self.area.patch(self.cx, self.cy).kind.title(), [
                tui.DetailLine("No services here.", "gray")]
        return " & ".join(names), details

    def _fit(self):
        cols, rows = self.screen.size()
        geom = self.layout(cols, rows) if self.layout else None
        if geom and geom != (self.x, self.y, self.w, self.h):
            self.resize(*geom)

    # ---- loop
    def run(self):
        while True:
            with self.screen.lock:
                self._fit()
                self.draw_view()
                self.screen.render()
            key = tui.read_key()
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                continue
            if k == "f10" and self.mode == "world":
                with self.screen.lock:
                    self.toggle_reveal()
                tui.sfx("move")
            elif k in worldmap.KEY_DIRS:
                side = worldmap.KEY_DIRS[k]
                if self.mode == "world":
                    name = self.pick_area(*worldmap.SIDES[side])
                    if name:
                        self.focus(name)
                        tui.sfx("move")
                    else:
                        tui.sfx("error")
                elif self.step_area(side):
                    tui.sfx("move")
                else:
                    tui.sfx("error")
            elif k in ("enter", " ") and self.mode == "world":
                if self.sel in self.known():
                    self.zoom(self.sel)
                    tui.sfx("move")
                else:
                    tui.sfx("error")
            elif k == "e" and tui.core.backend is not None:
                from testcontent import isomap
                tui.sfx("move" if isomap.toggle_percent(self) else "error")
            elif k in ("esc", "q"):
                tui.sfx("back")
                if self.mode == "area":
                    tui.core.new_place()
                    self.mode = "world"
                    self._info_key = None
                    continue
                self.close()
                self.screen.render()
                return
