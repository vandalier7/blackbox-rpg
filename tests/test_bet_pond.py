"""The bet reveals the rivals' fully explored pond once the contest ends."""
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

import game
import saving


class BetPondTests(unittest.TestCase):
    def test_bet_completion_reveals_pond_and_preserves_pearls(self):
        g = game.Game(seed=5)
        g.quests.finish("opening", g)
        q = g.quests.start("bet", g)
        g.to_pond()
        g.quests.check(g)
        self.assertEqual(q.step, 1)
        pond = g.world.here
        pond.explored = .3
        pond.resources["Pond Pearl"] = 3
        pond.max_resources["Pond Pearl"] = 4
        g.clock.set(g.bet["end"])
        g.quests.check(g)
        self.assertTrue(g.bet["done"])
        self.assertEqual(q.step, 2)
        self.assertEqual(pond.explored, 1.0)
        self.assertEqual(pond.resources["Pond Pearl"], 3)
        self.assertEqual(pond.max_resources["Pond Pearl"], 4)

    def test_depleted_or_missing_pearls_get_minimum_one(self):
        for stock, cap in ((0, 5), (0, 0)):
            with self.subTest(stock=stock, cap=cap):
                g = game.Game(seed=5)
                g.to_pond()
                pond = g.world.here
                pond.resources["Pond Pearl"] = stock
                pond.max_resources["Pond Pearl"] = cap
                g.start_bet()
                g.finish_bet()
                self.assertEqual(pond.resources["Pond Pearl"], 1)
                self.assertEqual(pond.max_resources["Pond Pearl"], max(1, cap))

    def test_legacy_save_reveals_pond_without_moving_player_or_refilling_again(self):
        g = game.Game(seed=5)
        g.start_bet()
        g.bet["done"] = True
        name, x, y = g.pond
        pond = g.world.get(name).patch(x, y)
        pond.explored = .8
        spot = g.spot
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"),
            PROGRESS=str(Path(tmp)/"progress.json")
        ):
            saving.save(g)
            loaded = saving.load()
            pond = loaded.world.get(name).patch(x, y)
            self.assertEqual(loaded.spot, spot)
            self.assertEqual(pond.explored, 1.0)
            self.assertTrue(loaded.bet["pond_revealed"])
            pond.resources["Pond Pearl"] = 0
            saving.save(loaded)
            loaded = saving.load()
            self.assertEqual(loaded.world.get(name).patch(x, y).resources["Pond Pearl"], 0)


if __name__ == "__main__":
    unittest.main()
