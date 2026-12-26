"""The cities: a patch for every place, and older saves on the new maps."""
import io
import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

import city
import game
import saving
import tui
from testcontent import old_cities, world, worldfit

CITIES = ("The City", *world.NEW_CITIES)


class CityLayoutTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(world.use_city, "The City")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, file in (("DIR", ""), ("RUN", "run.json"), ("PROGRESS", "progress.json")):
            p = patch.object(saving, name, os.path.join(folder.name, file))
            p.start()
            self.addCleanup(p.stop)

    def saved(self, name, pos, old=True):
        """Load a save made at a spot of a city."""
        g = game.Game(seed=5)
        g.city = g.last_city = name
        g.city_pos = pos
        g.copper = 777
        saving.save(g)
        if old:
            with open(saving.PROGRESS, encoding="utf-8") as f:
                data = json.load(f)
            del data["game"]["city_layout"]
            with open(saving.PROGRESS, "w", encoding="utf-8") as f:
                json.dump(data, f)
        world.use_city("The City")           # as when the game starts
        return saving.load()

    def test_every_place_has_a_patch_of_its_own(self):
        for name in CITIES:
            spec = world.city_spec(name)
            for y, row in enumerate(spec["kinds"]):
                self.assertEqual(len(row), len(spec["kinds"][0]))
                for x, kind in enumerate(row):
                    places = spec["layout"].get((x, y), [])
                    self.assertEqual(len(places), 1 if kind and kind not in ("road", "boardwalk", *city.OPEN_GROUND) else
                                     int((x, y) == tuple(spec["gate"])), (name, x, y))

    def test_every_place_can_be_walked_to(self):
        for name in CITIES:
            world.use_city(name)
            g = game.Game(seed=5)
            g.city_pos = city.GATE
            for pos in city.LAYOUT:
                self.assertEqual(city.steps_to(g, pos) == 0, pos == city.GATE)

    def test_enter_walks_to_any_patch(self):
        """In a terminal and with the city's real loop: gardens and water too."""
        for name in CITIES:
            spec = world.city_spec(name)
            world.use_city(name)
            g = game.Game(seed=5)
            g.city, g.save_now = name, Mock()
            scr = tui.Screen()
            for y, row in enumerate(spec["kinds"]):
                for x, kind in enumerate(row):
                    if kind not in city.OPEN_GROUND:
                        continue
                    beside = next(c for c in ((x-1, y), (x+1, y), (x, y-1), (x, y+1))
                                  if 0 <= c[1] < len(spec["kinds"]) and 0 <= c[0] < len(row)
                                  and spec["kinds"][c[1]][c[0]])
                    g.city_pos = beside
                    placed = worldfit.cities(g.world).get(name)      # some are mirrored
                    orient = worldfit.city_view(name, worldfit.OPPOSITE[placed[2]])[1] if placed else tuple
                    (ax, ay), (bx, by) = orient(beside), orient((x, y))
                    way = {(1, 0): "right", (-1, 0): "left", (0, 1): "down", (0, -1): "up"}[bx-ax, by-ay]
                    before = g.clock.now()
                    with patch.object(tui, "read_key", side_effect=[way, "enter", "esc"]), \
                            patch.object(tui, "wait"), patch("sys.stdout", io.StringIO()):
                        city.run(scr, g)
                    self.assertEqual(g.city_pos, (x, y), name)
                    self.assertEqual(g.clock.now() - before, 3 * 60)
                    g.save_now.assert_called()
                    g = self.saved(name, (x, y), old=False)
                    self.assertEqual((g.city, tuple(g.city_pos)), (name, (x, y)))
                    g.save_now = Mock()

    def test_old_saves_wake_up_at_the_same_place(self):
        for name in CITIES:
            spec = world.city_spec(name)
            for pos, key in old_cities.PLACES[name].items():
                g = self.saved(name, pos)
                self.assertEqual(spec["layout"][g.city_pos], [key], (name, pos))
                self.assertEqual((g.city, g.copper, city.LAYOUT), (name, 777, spec["layout"]))

    def test_old_saves_in_a_street_or_nowhere_get_a_real_spot(self):
        for name in CITIES:
            spec = world.city_spec(name)
            for pos in ((1, 1), (2, 1), (2, 2), (9, 9), None):
                x, y = self.saved(name, pos).city_pos
                self.assertTrue(spec["kinds"][y][x], (name, pos))

    def test_new_saves_stay_where_they_are(self):
        for name in CITIES:
            for pos in world.city_spec(name)["layout"]:
                g = self.saved(name, pos, old=False)
                self.assertEqual(tuple(g.city_pos), pos)
                g = self.saved(name, pos, old=False)       # and once more
                self.assertEqual(tuple(g.city_pos), pos)

    def test_a_defeat_ends_at_the_inn_of_that_city(self):
        for name in CITIES:
            g = game.Game(seed=5)
            world.use_city("The City")
            g.last_city = name
            g.recover_defeat()
            self.assertEqual(world.city_spec(name)["layout"][tuple(g.city_pos)], ["inn"])


if __name__ == "__main__":
    unittest.main()
