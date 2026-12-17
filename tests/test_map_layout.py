"""Map layout, previews and rarity-aware patch descriptions."""
import io
import unittest
from unittest.mock import Mock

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
        self.assertGreaterEqual(ox, 2)
        self.assertLessEqual(ox + iw + 2, mp.iw)
        self.assertGreaterEqual(oy, 1)
        self.assertLessEqual(oy + ih + 1, mp.ih - 2)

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

    def test_rarity_and_discovery(self):
        g = self.g
        p = g.world.here
        p.explored = 1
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


if __name__ == "__main__":
    unittest.main()
