"""Map layout, previews and rarity-aware patch descriptions."""
import io
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import game
import tui
import worldmap


class MapLayoutTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.quests.start("opening", self.g)
        self.screen = tui.Screen(out=io.StringIO())
        self.screen.size = Mock(return_value=(80, 24))
        self.gs = game.GameScreen(self.screen, self.g)

    def describe(self, area, x, y):
        return game.describe_patch(self.g, area, x, y, styled=True)

    def open_map(self, browser=False):
        cls = worldmap.MapBrowser if browser else worldmap.MapPanel
        return cls(self.screen, self.g.world, info=self.gs.info,
                   describe=self.describe,
                   bounds=lambda c, r: self.gs._cols(c, r)["map"])

    def assert_fit(self, mp, c, r):
        cols = self.gs._cols(c, r)
        self.assertEqual((mp.x, mp.y, mp.w, mp.h), cols["map"])
        self.assertEqual(mp.x, cols["party"][0])
        self.assertEqual(mp.x + mp.w, cols["patch"][0] + cols["patch"][2])
        self.assertLess(mp.x + mp.w, cols["info"][0])
        self.assertGreater(mp.x, 2 + self.gs.ACT_W)
        ox, oy = mp._origin()
        iw, ih = mp._img_size()
        self.assertEqual(mp.painter.patch_px % 2, 1)
        self.assertGreaterEqual(ox, 4)
        self.assertLessEqual(ox + iw + 4, mp.iw)
        self.assertGreaterEqual(oy, 2)
        self.assertLessEqual(oy + ih + 2, mp.ih - 2)

    def test_maps_fit_and_resize(self):
        for browser in (False, True):
            with self.subTest(browser=browser):
                self.screen.size.return_value = (80, 24)
                mp = self.open_map(browser)
                self.assert_fit(mp, 80, 24)
                small = mp.painter.patch_px
                self.screen.size.return_value = (120, 40)
                mp._fit()
                self.assert_fit(mp, 120, 40)
                self.assertGreater(mp.painter.patch_px, small)
                mp.close()
                self.assertIn(self.gs.patch, self.screen.layers)
                self.assertIn(self.gs.members[0], self.screen.layers)

    def test_action_menu_grayed_while_maps_have_focus(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            self.screen.size.return_value = size
            options = [tui.Option("Explore"), tui.Option("Map"), tui.Option("Travel")]
            menu = tui.Menu(self.screen, 0, 0, 18, 5, options, title="Actions",
                            border_color="yellow", layout=self.gs.action_layout(len(options)))
            self.gs.menu = menu
            for action, selected in ((self.gs.look_map, 1), (self.gs.travel, 2)):
                menu.index = selected
                menu.draw()
                def read():
                    cells = self.screen._compose(*size)
                    region = [row[menu.x:menu.x+menu.w]
                              for row in cells[menu.y:menu.y+menu.h]]
                    self.assertTrue(all(cell[1][0] == tui.DISABLED
                                        for row in region for cell in row
                                        if cell[0].strip()))
                    self.assertFalse(any(cell[1][1] == "yellow"
                                         for row in region for cell in row))
                    return "esc"
                with patch.object(tui, "read_key", side_effect=read):
                    action()
                self.assertTrue(menu.show_cursor)
                self.assertEqual(menu.border_color, "yellow")
                self.assertEqual(menu.index, selected)
                self.assertTrue(any(c[1][1] == "yellow"
                                    for row in menu.grid for c in row))
            menu.close()

    def test_travel_enter_without_direction_returns(self):
        mp = self.open_map()
        before = self.g.spot
        self.assertIsNone(mp.pick)
        with patch.object(tui, "read_key", return_value="enter"):
            mp.run()
        self.assertEqual(self.g.spot, before)
        self.assertNotIn(mp, self.screen.layers)

    def test_travel_previews_destination(self):
        g = self.g
        before = g.spot
        mp = self.open_map()
        side = next(s for s in worldmap.SIDES
                    if g.world.neighbor(s) and g.world.neighbor(s)[0] == "patch")
        mp.choose(side)
        mp.draw_map()
        x, y = g.world.neighbor(side)[1]
        self.assertEqual(self.gs.info.summary, self.describe(g.world.area, x, y)[0])
        self.assertEqual(g.spot, before)
        self.assertTrue(any("Main Quest" in "".join(c[0] for c in row)
                            for row in self.gs.info.grid))

    def test_exit_triangles_use_rotated_pixel_shapes(self):
        patch_ = SimpleNamespace(seen=True, seed=5, kind="grass")
        area = SimpleNamespace(w=1, h=1, patch=lambda x, y: patch_,
                               exits={(0, 0, s): s for s in worldmap.SIDES})
        painter = worldmap.MapPainter(game.PATCH_COLORS, patch_px=5)
        img = painter.paint(area)
        positions = {
            "west": {(2, 5), (1, 6), (2, 6), (0, 7), (1, 7), (2, 7), (1, 8), (2, 8), (2, 9)},
            "east": {(12, 5), (12, 6), (13, 6), (12, 7), (13, 7), (14, 7), (12, 8), (13, 8), (12, 9)},
            "north": {(7, 0), (6, 1), (7, 1), (8, 1), (5, 2), (6, 2), (7, 2), (8, 2), (9, 2)},
            "south": {(5, 12), (6, 12), (7, 12), (8, 12), (9, 12), (6, 13), (7, 13), (8, 13), (7, 14)},
        }
        for side, expected in positions.items():
            result = painter.with_exit_markers(img, area, (0, 0, side))
            actual = {(x, y) for y, row in enumerate(result.pixels)
                      for x, color in enumerate(row) if color == worldmap._rgb(painter.pick)}
            self.assertEqual(actual, expected)
        patch_.seen = False
        hidden = painter.with_exit_markers(painter.paint(area), area, (0, 0, "west"))
        self.assertTrue(all(not px[3] for row in hidden.pixels for px in row))

    def test_exit_markers_survive_terminal_resize(self):
        mp = self.open_map()
        self.assertTrue(mp.choose("west"))  # starts beside the city exit
        for size in ((80, 24), (120, 40), (166, 42)):
            with self.subTest(size=size):
                self.screen.size.return_value = size
                mp._fit()
                mp.draw_map()
                self.assert_fit(mp, *size)
                composed = self.screen._compose(*size)
                region = [row[mp.x:mp.x + mp.w] for row in composed[mp.y:mp.y + mp.h]]
                self.assertFalse(any(c[0] in "▲▼◄►" for row in region for c in row))
                self.assertTrue(any(mp.painter.pick in c[1][:2]
                                    for row in region for c in row))

    def test_rarity_and_discovery(self):
        g = self.g
        p = g.world.here
        p.explored = .75
        p.max_resources = {"Grass Essence": 10, "Glowing Moss": 10}
        p.resources = dict(p.max_resources)
        p.enemies = {"Grass Sprite": 0.3, "Rock Sprite": 0.3}
        g.noticed.add("Glowing Moss")
        g.met.add("Rock Sprite")
        title, details = self.describe(g.world.area, g.world.x, g.world.y)
        by_name = {d.text: d for d in details}
        self.assertEqual(by_name["Glowing Moss"].fg, tui.rarity_color("Uncommon"))
        self.assertEqual(by_name["Rock Sprite"].fg, tui.rarity_color("Common"))
        self.assertNotIn("Grass Essence", by_name)
        self.assertNotIn("Grass Sprite", by_name)
        self.assertEqual(by_name["???"].fg, "gray")
        self.assertTrue(by_name["Resources"].bold)
        self.assertTrue(by_name["Enemies"].bold)
        # Both the side panel and the map preview use the same styled name.
        self.gs.draw_patch(self.gs.patch)
        self.gs.info.show(title, details)
        for panel in (self.gs.patch, self.gs.info):
            found = False
            for row in panel.grid:
                s = "".join(c[0] for c in row)
                if "Glowing Moss" in s:
                    found = True
                    self.assertEqual(row[s.index("Glowing Moss")][1][0], "bright_green")
            self.assertTrue(found)
        p.explored = 0
        p.known_resources.add("Glowing Moss")
        _, details = self.describe(g.world.area, g.world.x, g.world.y)
        self.assertEqual(next(d.value for d in details if d.text == "Glowing Moss"), "?????")

    def test_full_exploration_reveals_all_patch_information(self):
        g = self.g
        p = g.world.here
        p.max_resources = {"Grass Essence": 1, "Glowing Moss": 1}
        p.resources = {"Grass Essence": 0, "Glowing Moss": 1}
        p.enemies = {"Grass Sprite": .01, "Rock Sprite": .01}
        p.explored = .999
        _, details = self.describe(g.world.area, g.world.x, g.world.y)
        self.assertEqual(details[0].text, "Explored: 99%")
        self.assertNotIn("Glowing Moss", {d.text for d in details})

        # Even an increased reveal threshold cannot hide a completed patch.
        g.mods.add("reveal.need", add=1)
        p.explored = 1.0
        title, details = self.describe(g.world.area, g.world.x, g.world.y)
        by_name = {d.text: d for d in details}
        self.assertEqual(details[0].text, "Explored: 100%")
        self.assertEqual(by_name["Grass Essence"].value, "depleted")
        self.assertEqual(by_name["Glowing Moss"].fg, tui.rarity_color("Uncommon"))
        self.assertEqual(by_name["Rock Sprite"].fg, tui.rarity_color("Common"))
        self.assertEqual(by_name["Grass Sprite"].value, game.stars(1))
        self.assertFalse(any("?" in d.text or "?" in (d.value or "") for d in details))

        # Knowledge is usable in the bet and in targeted hunts, but no
        # encounter or acquisition has been fabricated.
        xy = (g.world.x, g.world.y)
        self.assertTrue({(xy, name) for name in (*p.max_resources, *p.enemies)}
                        <= set(g.features()))
        with patch.object(tui, "Menu") as menu:
            self.gs.hunt()
        names = [option.label for option in menu.call_args.kwargs["options"]]
        self.assertEqual(names, ["Grass Sprite", "Rock Sprite", "Back"])
        self.assertNotIn("Grass Sprite", g.met)
        self.assertNotIn("Glowing Moss", g.noticed)

        for size in ((80, 24), (120, 40), (166, 42)):
            with self.subTest(size=size):
                self.screen.size.return_value = size
                self.gs.draw_patch(self.gs.patch)
                self.gs.info.show(title, details)
                composed = self.screen._compose(*size)
                self.assertTrue(any("Glowing Moss" in "".join(c[0] for c in row)
                                    for row in composed))

    def test_fully_explored_empty_patch_is_confirmed_empty(self):
        g = self.g
        p = g.world.here
        p.explored = 1.0
        p.resources.clear()
        p.max_resources.clear()
        p.enemies.clear()
        _, details = self.describe(g.world.area, g.world.x, g.world.y)
        self.assertIn("No resources", {d.text for d in details})
        self.assertIn("No enemies", {d.text for d in details})
        with patch.object(tui, "notify") as notify, patch.object(tui, "Menu") as menu:
            self.gs.hunt()
        notify.assert_called_once_with(self.screen, "There are no enemies here.")
        menu.assert_not_called()


if __name__ == "__main__":
    unittest.main()
