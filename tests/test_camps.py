"""Timed campfires, fuel, persistence, and the camp UI."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import game
import saving
import tui


class CampTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.bag.add("Wood", 20)

    def test_build_extend_expire_and_rebuild(self):
        g = self.g
        self.assertTrue(g.build_camp())
        self.assertEqual(g.bag.count("Wood"), 10)
        self.assertEqual(g.camp_remaining(), 12 * 3600)
        self.assertFalse(g.build_camp())
        g.spend(60)
        self.assertTrue(g.extend_camp(2))
        self.assertEqual(g.bag.count("Wood"), 8)
        self.assertEqual(g.camp_remaining(), 15 * 3600)
        self.assertFalse(g.extend_camp(9))
        self.assertFalse(g.extend_camp(0))
        g.spend(15 * 60 - 1)
        self.assertTrue(g.camped)
        g.spend(1)
        self.assertFalse(g.camped)
        self.assertNotIn(g.spot, g.camps)
        self.assertFalse(g.extend_camp())
        self.assertFalse(g.build_camp())
        g.bag.add("Wood", 2)
        self.assertTrue(g.build_camp())

    def test_fire_expires_while_away_regardless_of_hostility(self):
        g = self.g
        g.build_camp()
        old = g.spot
        side = next(s for s in game.worldmap.SIDES if g.world.neighbor(s)
                    and g.world.neighbor(s)[0] == "patch")
        g.world.move(side)
        self.assertFalse(g.camped)
        g.spend(11 * 60)
        self.assertEqual(g.camp_remaining(old), 3600)
        g.spend(60)
        self.assertNotIn(old, g.camps)

    def test_save_reload_and_legacy_migration(self):
        g = self.g
        g.build_camp()
        g.spend(120)
        spot = g.spot
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"),
            PROGRESS=str(Path(tmp)/"progress.json")
        ):
            saving.save(g)
            loaded = saving.load()
            self.assertEqual(loaded.camp_remaining(spot), 10 * 3600)
            loaded.camps = {spot}  # format used by pre-timed-camp saves
            saving.save(loaded)
            loaded = saving.load()
            self.assertEqual(loaded.camp_remaining(spot), 12 * 3600)

    def test_ui_build_starts_timer_after_construction(self):
        g = self.g
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80, 24))
        gs = game.GameScreen(scr, g)
        g._autosave = None
        before = g.clock.now()
        with patch.object(tui, "confirm", return_value=True), patch.object(tui, "wait"), patch.object(tui, "report"):
            gs.camp()
        self.assertEqual(g.camp_remaining(), 12 * 3600)
        self.assertEqual(g.clock.now() - before, 30 * 60)
        self.assertEqual(g.bag.count("Wood"), 10)
        with patch.object(tui, "Menu") as menu:
            gs.camp()
        self.assertIn("Extend Fire", [o.label for o in menu.call_args.kwargs["options"]])
        with patch.object(tui, "NumberTicker") as ticker, patch.object(tui, "report"):
            ticker.return_value.run.return_value = 2
            gs.extend_fire()
        self.assertEqual(g.camp_remaining(), 16 * 3600)
        for size in ((80, 24), (120, 40), (166, 42)):
            scr.size.return_value = size
            gs.refresh()
            data = scr._compose(*size)
            self.assertTrue(any("16h 00m" in "".join(c[0] for c in row) for row in data))

    def test_cooking_tutorial_allows_replacing_an_expired_camp(self):
        g = self.g
        q = g.quests.start("opening", g)
        g.quests.check(g)
        g.build_camp()
        g.equipment["Clest"]["Weapon"] = "Dual Blades"
        g.bag.add("Grass Sprite Bulb", 3)
        g.quests.check(g)
        self.assertEqual(q.step, 4)
        g.spend(12 * 60)
        gs = game.GameScreen(tui.Screen(out=io.StringIO()), g)
        self.assertTrue(gs.allowed("camp"))
        self.assertTrue(gs.allowed("forage"))
        self.assertTrue(gs.allowed("forage.material"))
        self.assertFalse(gs.allowed("travel"))

    def test_cooking_requires_enough_fire_time(self):
        g = self.g
        g.build_camp()
        g.spend(12 * 60 - 1)
        g.bag.add("Grass Sprite Bulb", 3)
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80, 24))
        gs = game.GameScreen(scr, g)
        g._autosave = None
        def menu(*args, **kwargs):
            m = Mock()
            m.run.side_effect = lambda: args[5][0].fn()
            return m
        with patch.object(tui, "Menu", side_effect=menu), patch.object(tui, "notify") as notice:
            gs.cook()
        self.assertIn("Extend the fire", notice.call_args.args[1])
        self.assertEqual(g.bag.count("Grass Sprite Bulb"), 3)
        self.assertEqual(g.bag.count("Toasted Radish"), 0)


if __name__ == "__main__":
    unittest.main()
