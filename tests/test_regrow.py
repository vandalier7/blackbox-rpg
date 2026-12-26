"""Gathered items grow back one by one, each in its own rolled time."""
import json
import random
import unittest
from unittest.mock import patch

import game
import rules
import worldmap

HOUR = 3600


class Mods:
    def apply(self, key, value, ctx=None):
        return value


def spot(**amounts):
    p = worldmap.Patch("trees", 1)
    p.resources, p.max_resources = dict(amounts), dict(amounts)
    return p


def grow(p, hours, range_=(24, 72), seed=1):
    range_of = range_ if callable(range_) else lambda item: range_
    rules.regrow(p, hours * HOUR, Mods(), range_of, rng=random.Random(seed))


class RegrowTests(unittest.TestCase):
    def test_every_missing_item_rolls_its_own_time(self):
        p = spot(Wood=50)
        grow(p, 0)
        p.resources["Wood"] = 0
        grow(p, 10)
        times = p.regrowing["Wood"]
        self.assertEqual(len(times), 50)
        self.assertGreater(len(set(times)), 40)
        self.assertTrue(all(34 * HOUR <= t <= 82 * HOUR for t in times))
        grow(p, 33.9)
        self.assertEqual(p.resources["Wood"], 0)
        grow(p, 58)
        self.assertTrue(0 < p.resources["Wood"] < 50)
        grow(p, 82)
        self.assertEqual((p.resources["Wood"], p.regrowing), (50, {}))

    def test_looking_often_changes_nothing(self):
        often, once = spot(Wood=50, Heartwood=1), spot(Wood=50, Heartwood=1)
        for p in (often, once):
            grow(p, 0)
            p.resources.update(Wood=0, Heartwood=0)
            grow(p, 1)
        for h in range(2, 60):
            grow(often, h, seed=h)
        grow(once, 59)
        self.assertEqual(often.resources, once.resources)
        for h in range(60, 75):
            grow(often, h)
        self.assertEqual(often.resources, {"Wood": 50, "Heartwood": 1})

    def test_zero_never_grows_back(self):
        p = spot(Wood=5, Resin=5)
        grow(p, 0)
        p.resources.update(Wood=2, Resin=2)
        never = lambda item: (0, 0) if item == "Resin" else (1, 2)
        grow(p, 1, never)
        grow(p, 9999, never)
        self.assertEqual(p.resources, {"Wood": 5, "Resin": 2})
        grow(p, 10000)                        # given a time later: from then on
        self.assertEqual(p.resources["Resin"], 2)
        grow(p, 10073)
        self.assertEqual(p.resources["Resin"], 5)

    def test_a_shorter_range_counts_for_what_is_growing(self):
        p = spot(Wood=1)
        grow(p, 0)
        p.resources["Wood"] = 0
        grow(p, 0, (500, 500))
        grow(p, 1, (2, 3))
        grow(p, 4, (2, 3))
        self.assertEqual(p.resources["Wood"], 1)

    def test_an_old_save_waits_since_its_last_regrowth(self):
        p = spot(Wood=9)
        config = p.config()
        progress = {"resources": {"Wood": 0}, "regrown_at": 100 * HOUR}
        old = worldmap.Patch("trees", 1)
        old.restore(config, progress)
        grow(old, 123)
        self.assertEqual(old.resources["Wood"], 0)
        grow(old, 172)
        self.assertEqual(old.resources["Wood"], 9)
        again = worldmap.Patch("trees", 1)
        again.restore(config, progress)
        grow(again, 400)                      # long gone by: all back at once
        self.assertEqual(again.resources["Wood"], 9)

    def test_the_times_survive_a_save(self):
        p = spot(Wood=9)
        grow(p, 0)
        p.resources["Wood"] = 0
        grow(p, 5)
        back = worldmap.Patch("trees", 1)
        back.restore(p.config(), json.loads(json.dumps(p.progress())))
        self.assertEqual(back.regrowing, p.regrowing)

    def test_the_game_uses_the_item_range_or_its_rarity(self):
        self.assertEqual(rules.regrow_range("Wood", "Common"), rules.REGROW["Common"])
        with patch.dict(rules.REGROW_ITEMS, {"Wood": (0, 0)}):
            self.assertEqual(rules.regrow_range("Wood", "Common"), (0, 0))
            g = game.Game(seed=5)
            p = next(p for a in g.world.areas.values() for row in a.grid for p in row
                     if p.resources.get("Wood"))
            g.regrow(p)
            p.resources["Wood"] = 0
            g.regrow(p)
            g.clock.set(g.clock.now() + 999 * HOUR)
            g.regrow(p)
            self.assertEqual(p.resources["Wood"], 0)
        self.assertTrue(all(i[1] in rules.REGROW for i in game.ITEMS.values() if i[0] == "Material"))


if __name__ == "__main__":
    unittest.main()
