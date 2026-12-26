"""Areas fit together, and the world map (test build). Run from rpg/:
python -m unittest testcontent.test_worldfit"""
import io
import unittest
from unittest.mock import Mock, patch

import city
import testing
import tui
import worldmap
from testcontent import worldfit as F
from testcontent import worldview, world as city_data


def built(seed):
    g = testing.Game(seed=seed)
    F.install(g.world)
    for name in testing.RULES:
        g.world.get(name)
    return g


class FitTests(unittest.TestCase):
    def test_no_overlaps_and_sizes(self):
        for seed in range(6):
            w = built(seed).world
            taken = {}
            for name, area in w.areas.items():
                self.assertLessEqual(max(area.w, area.h), 9)
                for c in F.cells_of(w, name):
                    self.assertNotIn(c, taken, (seed, name, taken.get(c)))
                    taken[c] = name

    def test_exits_touch(self):
        for seed in range(6):
            w = built(seed).world
            for name in ("Looming Forest", "Mucky Swamp", "Charred Hillside"):
                area, (ox, oy) = w.areas[name], w.origins[name]
                for (x, y, side), target in area.exits.items():
                    if target not in w.areas:
                        continue
                    dx, dy = F.SIDES[side]
                    other, (bx, by) = w.areas[target], w.origins[target]
                    self.assertTrue(any(
                        (bx + X, by + Y) == (ox + x + dx, oy + y + dy)
                        for (X, Y, S), T in other.exits.items() if T == name),
                        (seed, name, target))

    def test_origins_are_saved(self):
        w = built(2).world
        again = worldmap.World.restore(testing.RULES, testing.PATCH_COLORS,
                                       w.config(), w.progress())
        self.assertEqual(again.origins, w.origins)

    def test_old_save_gets_positions(self):
        w = built(3).world
        cfg = w.config()
        cfg.pop("origins")
        old = worldmap.World.restore(testing.RULES, testing.PATCH_COLORS,
                                     cfg, w.progress())
        F.install(old)
        self.assertEqual(set(old.origins), set(old.areas))


class FillerTests(unittest.TestCase):
    def test_gaps_are_filled_with_solid_patches(self):
        w = built(5).world
        filler = F.fill_gaps(w)
        taken = F.occupied(w)
        self.assertTrue(filler)
        self.assertFalse(filler & set(taken))              # never on a real patch
        for area in w.areas:                               # and no area owns one
            self.assertFalse(filler & F.cells_of(w, area))
        # a hole of one cell inside an area's box is filled
        for name in w.areas:
            ox, oy = w.origins[name]
            a = w.areas[name]
            holes = {(ox + x, oy + y) for x in range(a.w) for y in range(a.h)
                     if (x, y) not in set(a.cells())}
            inner = {c for c in holes if all((c[0] + dx, c[1] + dy) in taken or
                                             (c[0] + dx, c[1] + dy) in filler
                                             for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
            self.assertTrue(inner <= filler | set(taken))

    def test_filler_is_saved_and_permanent(self):
        w = built(5).world
        F.generate_all(w)                       # the layout is final: kept
        filler = set(F.fill_gaps(w))
        self.assertIs(w.filler, F.fill_gaps(w))
        again = worldmap.World.restore(testing.RULES, testing.PATCH_COLORS,
                                       w.config(), w.progress(),
                                       populate=testing.populate)
        self.assertEqual(again.filler, filler)
        self.assertEqual(F.fill_gaps(again), filler)       # not recomputed

    def test_world_map_draws_it_but_cannot_enter_it(self):
        g = built(5)
        for area in g.world.areas.values():
            for x, y in area.cells():
                area.patch(x, y).seen = True
        m = worldview.WorldMap(
            tui.Screen(), g, bounds=lambda c, r: (0, 0, 60, 30), info=None,
            describe_patch=lambda a, x, y: ("", []),
            describe_area=lambda a: testing.describe_area(g, a))
        self.assertTrue(m.filler_cells())
        self.assertNotIn(m.sel, ("filler",))
        m.draw_view()
        self.assertTrue(set(m.known()) <= set(g.world.areas) | set(F.cities(g.world)))


class WorldMapTests(unittest.TestCase):
    def setUp(self):
        self.g = built(4)
        for area in self.g.world.areas.values():
            for x, y in area.cells():
                area.patch(x, y).seen = True
        self.m = worldview.WorldMap(
            tui.Screen(out=io.StringIO()), self.g, bounds=lambda c, r: (0, 0, 60, 30), info=None,
            describe_patch=lambda a, x, y: testing.describe_patch(self.g, a, x, y, styled=True),
            describe_area=lambda a: testing.describe_area(self.g, a))

    def test_f10_builds_in_dfs_order_without_discovery(self):
        g = testing.Game(seed=4)
        w = g.world
        initial = set(w.areas)
        before = (g.spot, g.clock.now(), w.rng.getstate())
        original = {name: a.progress() for name, a in w.areas.items()}
        order, visited = [], set()
        def visit(name):
            if name in visited or name not in w.rules:
                return
            visited.add(name)
            if name not in initial:
                order.append(name)
            for side in ("north", "east", "south", "west"):
                visit(w.rules[name].exits.get(side))
        visit(w.area.name)
        for name in sorted(w.rules):
            visit(name)
        m = worldview.WorldMap(tui.Screen(out=io.StringIO()), g,
            bounds=lambda c, r: (0, 0, 60, 30), info=None,
            describe_patch=lambda a, x, y: ("", []),
            describe_area=lambda a: ("", []))
        normal = set(m.known())
        with patch.object(w, "get", wraps=w.get) as get:
            m.toggle_reveal()
            self.assertEqual([c.args[0] for c in get.call_args_list], order)
            self.assertEqual(set(w.areas), set(w.rules))
            self.assertEqual(set(m.known()), set(w.rules) | {"The City", *city_data.NEW_CITIES})
            self.assertEqual(set(m.known(False)), normal)
            self.assertEqual((g.spot, g.clock.now(), w.rng.getstate()), before)
            self.assertEqual({n: w.areas[n].progress() for n in initial}, original)
            for n in set(w.areas) - initial:
                self.assertFalse(any(w.areas[n].patch(x, y).seen for x, y in w.areas[n].cells()))
            m.sel = order[-1]
            m.toggle_reveal()
            self.assertEqual(set(m.known()), normal)
            self.assertEqual(m.sel, w.area.name)
            get.reset_mock()
            m.toggle_reveal()
            get.assert_not_called()
            # An entirely undiscovered area can be opened and browsed.
            target = order[-1]
            m.focus(target)
            keys = iter(["enter", "esc", "esc"])
            with patch.object(tui, "read_key", lambda: next(keys)):
                m.run()
            self.assertEqual(m.area.name, target)
            self.assertFalse(m.area.patch(m.cx, m.cy).seen)
            m.zoom(target)
            start = (m.cx, m.cy)
            side = next(s for s, (dx, dy) in F.SIDES.items()
                        if m.area.inside(start[0] + dx, start[1] + dy))
            self.assertTrue(m.step_area(side))
            self.assertNotEqual((m.cx, m.cy), start)
            self.assertFalse(m.area.patch(m.cx, m.cy).seen)
            self.assertEqual(set(m.known(False)), normal)
            for (x, y, side), other in m.area.exits.items():
                m.zoom(target, (x, y))
                self.assertTrue(m.step_area(side))
                self.assertEqual(m.area.name, other)
            self.assertEqual((g.spot, g.clock.now(), w.rng.getstate()), before)
            self.assertEqual({n: w.areas[n].progress() for n in initial}, original)
            for n in set(w.areas) - initial:
                self.assertFalse(any(w.areas[n].patch(x, y).seen for x, y in w.areas[n].cells()))
            m.mode = "world"
            m.toggle_reveal()
            self.assertEqual(set(m.known()), normal)

    def test_reveal_painter_draws_unseen_terrain_but_not_holes(self):
        g = testing.Game(seed=7)
        F.generate_all(g.world)
        area = next(a for a in g.world.areas.values() if a is not g.world.area)
        painter = worldmap.MapPainter(g.world.colors)
        normal = painter.paint(area)
        preview = painter.paint(area, reveal=True)
        for y in range(area.h):
            for x in range(area.w):
                px = x * painter.step + painter.gap_px + painter.patch_px // 2
                py = y * painter.step + painter.gap_px + painter.patch_px // 2
                self.assertEqual(normal.pixels[py][px][3], 0)
                self.assertEqual(preview.pixels[py][px][3], 255 if area.inside(x, y) else 0)
        self.assertFalse(any(area.patch(x, y).seen for x, y in area.cells()))

    def test_reveal_draws_undiscovered_wild_lotus(self):
        g = testing.Game(seed=7)
        m = worldview.WorldMap(tui.Screen(out=io.StringIO()), g,
            bounds=lambda c, r: (0, 0, 60, 30), info=Mock(),
            describe_patch=lambda a, x, y: ("", []), describe_area=lambda a: ("", []))
        m.toggle_reveal()
        area = g.world.areas["Brine Flats"]
        x,y = next(c for c in area.cells() if area.patch(*c).lotus)
        self.assertFalse(area.patch(x,y).seen)
        painter = worldmap.MapPainter(g.world.colors)
        px = x * painter.step + painter.gap_px + painter.patch_px // 2
        py = y * painter.step + painter.gap_px + painter.patch_px // 2
        self.assertEqual(painter.paint(area).pixels[py][px][3], 0)
        self.assertEqual(painter.paint(area, reveal=True).pixels[py][px], worldmap._rgb(viewworld_lotus := worldview.LOTUS))
        m.sel = area.name
        m.camera = m.center(area.name)
        with patch.object(m, "write", wraps=m.write) as write:
            m.draw_world()
            ox,oy = g.world.origins[area.name]
            camx,camy = m.camera
            offx = round(m.iw / 2 - camx * 2)
            offy = round(max(1, m.ih - 2) / 2 - camy)
            # one small lotus pixel on the patch's big pixel
            self.assertIn(((oy+y)+offy, "\u2580", (ox+x)*2+offx, viewworld_lotus),
                          [(c.args[0], c.args[1], c.kwargs.get("col"), c.kwargs.get("fg"))
                           for c in write.call_args_list])
        m.zoom(area.name,(x,y))
        m.draw_area()
        self.assertEqual(m.info.show.call_args.args[0],"Wild Lotus")
        self.assertFalse(area.patch(x,y).seen)

    def test_f10_key_toggles_only_in_overview(self):
        m = self.m
        keys = iter(["f10", "enter", "f10", "esc", "esc"])
        with patch.object(tui, "read_key", lambda: next(keys)):
            m.run()
        self.assertTrue(m.reveal_all)
        self.assertTrue(self.g._world_map_reveal)

    def test_arrows_pick_an_area_and_enter_zooms(self):
        m = self.m
        self.assertEqual(m.sel, "Lush Expanse")
        east = m.pick_area(1, 0)
        self.assertIsNotNone(east)
        keys = iter(["right", "enter", "esc", "esc"])
        with patch.object(tui, "read_key", lambda: next(keys)):
            m.run()
        self.assertEqual(m.mode, "world")

    def test_walking_past_an_exit_opens_the_next_area(self):
        m = self.m
        m.zoom("Lush Expanse")
        (x, y, side), target = next((k, t) for k, t in m.area.exits.items()
                                    if t in self.g.world.areas)
        m.cx, m.cy = x, y
        self.assertTrue(m.step_area(side))
        self.assertEqual(m.area.name, target)

    def test_cities_open_and_show_their_own_services(self):
        m = self.m
        self.assertEqual(set(m.cities()), {"The City", *city_data.NEW_CITIES})
        before = (self.g.spot, self.g.city, self.g.clock.now(), city.KINDS, city.LAYOUT)
        m.info = Mock()
        for name in m.cities():
            with self.subTest(city=name):
                m.focus(name)
                src, (gx, gy), side, tiles = F.cities(self.g.world)[name]
                spec, orient = F.city_view(name, F.OPPOSITE[side])
                m.zoom(name)
                self.assertEqual(m.area.name, name)
                self.assertEqual((m.cx, m.cy), spec["gate"])
                self.assertEqual(m.area.exits, {(*spec["gate"], spec["gate_side"]): src})
                ox, oy = self.g.world.origins[src]
                dx, dy = F.SIDES[side]
                bx, by = ox+gx+dx-spec["gate"][0], oy+gy+dy-spec["gate"][1]
                self.assertEqual({(bx+x, by+y): m.area.patch(x, y).kind
                                  for y in range(m.area.h) for x in range(m.area.w)
                                  if m.area.inside(x, y)}, tiles)
                for pos, keys in city_data.city_spec(name)["layout"].items():
                    x, y = orient(pos)
                    self.assertEqual(spec["layout"][(x, y)], keys)
                    m.cx, m.cy = x, y
                    m.draw_view()
                    summary, details = m.info.show.call_args.args
                    for key in keys:
                        if key != "gate":
                            self.assertIn(city.PLACES[key]["name"], summary)
                    self.assertTrue(details)
                m.mode = "world"
        self.assertEqual((self.g.spot, self.g.city, self.g.clock.now(), city.KINDS, city.LAYOUT), before)

    def test_enter_city_and_escape_to_overview(self):
        m = self.m
        m.focus("The City")
        keys = iter(["enter", "left", "esc", "esc"])
        with patch.object(tui, "read_key", lambda: next(keys)):
            m.run()
        self.assertEqual(m.sel, "The City")
        self.assertEqual(m.area.name, "The City")
        self.assertEqual((m.cx, m.cy), (5, 3))
        self.assertEqual(m.mode, "world")

    def test_city_gate_browses_both_ways(self):
        m = self.m
        for name, (src, (x, y), side, _) in F.cities(self.g.world).items():
            with self.subTest(city=name):
                m.zoom(src, (x, y))
                self.assertTrue(m.step_area(side))
                self.assertEqual(m.sel, name)
                self.assertTrue(m.step_area(F.OPPOSITE[side]))
                self.assertEqual(m.sel, src)
                self.assertEqual((m.cx, m.cy), (x, y))

    def test_current_city_position_is_reflected_without_mutating_it(self):
        m = self.m
        self.g.city = "The City"
        self.g.city_pos = (5, 0)  # the Goldsmith in canonical coordinates
        m.zoom("The City")
        self.assertEqual((m.cx, m.cy), (1, 0))
        self.assertEqual(m.describe_city_patch()[0], "Goldsmith")
        with patch.object(m.city_painter, "paint", wraps=m.city_painter.paint) as paint:
            m.draw_view()
            self.assertEqual(paint.call_args.args[1], (1, 0))
        self.assertEqual(self.g.city_pos, (5, 0))

    def test_city_view_resizes(self):
        m = self.m
        m.zoom("The City")
        for cols, rows in ((80, 24), (120, 40), (166, 42)):
            m.layout = lambda c, r: (0, 0, c // 2, r - 2)
            with patch.object(m.screen, "size", return_value=(cols, rows)):
                m._fit()
                m.draw_view()
                cells = m.screen._compose(cols, rows)
            self.assertTrue(any("The City" in "".join(c[0] for c in row) for row in cells))
            self.assertTrue(any(m.city_painter.pick in c[1][:2] for row in cells for c in row))

    def test_area_info_has_no_amounts(self):
        summary, lines = testing.describe_area(self.g, self.g.world.areas["Looming Forest"])
        self.assertEqual(summary, "Looming Forest")
        self.assertTrue(all(not line.value or line.text == "Lotus" for line in lines))
        self.assertIn("Fernhold", [line.text for line in lines])


if __name__ == "__main__":
    unittest.main()
