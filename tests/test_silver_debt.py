"""Regression tests for the third quest. Run python -m unittest discover -s tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game
import lotus
import saving
import tui
import weapons


class SilverDebtTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.copper = 38

    def advance_to_loan(self):
        g = self.g
        q = g.quests.start("silver_debt", g)
        self.assertTrue(any(line == "38 copper." for _, line in q.convo.lines))
        g.city = "The City"
        g.copper = 51
        g.quests.check(g)
        self.assertTrue(any("51 copper" in line for _, line in q.convo.lines))
        self.assertFalse(g.mods.apply("city.place.allowed", True, {"place": "lotus"}))
        g.city_visits["trader"] = 1
        g.quests.check(g)
        self.assertEqual(g.copper, 151)
        self.assertEqual(g.debts["Merchandise Trader"], 100)
        g.quests.check(g)
        self.assertEqual(g.copper, 151)
        return q

    def test_tutorial_and_save_reload(self):
        g = self.g
        q = self.advance_to_loan()
        with patch.object(tui, "confirm", return_value=True), patch.object(tui, "sfx"):
            self.assertTrue(lotus.rent(None, g))
        self.assertEqual(g.copper, 51)
        self.assertTrue(lotus.expiry_paused(g))
        g.quests.check(g)
        self.assertEqual(q.step, 2)
        with patch.object(lotus, "run"), patch.object(tui, "sfx"):
            lotus.enter(None, g, on_progress=lambda: g.quests.check(g))
        self.assertEqual(q.step, 3)
        self.assertTrue(g.mods.apply("lotus.service.allowed", True, {"service": "Consume"}))
        self.assertFalse(g.mods.apply("lotus.service.allowed", True, {"service": "Attributes"}))
        g.city = None
        g.clock.set(g.clock.now() + 3 * 86400)
        self.assertTrue(lotus.active(g))
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"), PROGRESS=str(Path(tmp)/"progress.json")
        ):
            saving.save(g)
            g = saving.load()
            q = g.quests["silver_debt"]
            self.assertTrue(lotus.expiry_paused(g))
            self.assertEqual(g.debts["Merchandise Trader"], 100)
            self.assertEqual(q.step, 3)
            g.city = "The City"
            with patch.object(lotus, "run"), patch.object(tui, "sfx"):
                lotus.enter(None, g)
            self.assertEqual(g.copper, 51)
            lotus.consume(g, "Pond Pearl", "Uncommon")
            lotus.consume(g, "Wood", "Common")
            g.quests.check(g)
            self.assertEqual(g.pine.level, 2)
            self.assertEqual(g.clest.points, 3)
            self.assertEqual(q.step, 4)
            self.assertFalse(g.mods.apply("lotus.service.allowed", True, {"service": "Consume"}))
            self.assertTrue(g.mods.apply("lotus.service.allowed", True, {"service": "Attributes"}))
            for key in ("BRU", "DEX"):
                self.assertTrue(g.clest.add_point(key))
            g.quests.check(g)
            self.assertEqual(q.step, 4)
            self.assertTrue(g.clest.add_point("VIT"))
            g.quests.check(g)
            # then the Skill web: spend the first Skill Point
            self.assertEqual(q.step, 5)
            self.assertEqual(g.clest.skill_points, 1)
            self.assertFalse(g.mods.apply("lotus.service.allowed", True, {"service": "Attributes"}))
            self.assertTrue(g.mods.apply("lotus.service.allowed", True, {"service": "Skills"}))
            self.assertTrue(any("learn something new" in line for _, line in q.convo.lines))
            g.clest.active_skills.add("bash")
            g.clest.equip("bash")
            g.quests.check(g)
            # her first skill is the last step: the celebration, quest done
            self.assertEqual(q.state, "done")
            self.assertTrue(any("[Bash]" in line for _, line in q.convo.lines))
            self.assertTrue(any("Was that a thank you?" in line for _, line in q.convo.lines))
            self.assertEqual(lotus.time_left(g), 86400)
            self.assertFalse(lotus.expiry_paused(g))
            self.assertTrue(g.mods.apply("lotus.service.allowed", True, {"service": "Cook"}))
            saving.save(g)
            g = saving.load()
            self.assertEqual(g.quests["silver_debt"].state, "done")
            self.assertEqual(g.debts["Merchandise Trader"], 100)

    def test_normal_rental_still_expires(self):
        g = self.g
        g.copper = 100
        with patch.object(tui, "confirm", return_value=True), patch.object(tui, "sfx"):
            self.assertTrue(lotus.rent(None, g))
        self.assertFalse(lotus.expiry_paused(g))
        g.clock.set(g.clock.now() + 86401)
        self.assertFalse(lotus.active(g))

    def test_wealthy_dialogue(self):
        g = self.g
        g.copper = 205
        q = g.quests.start("silver_debt", g)
        g.city = "The City"
        g.quests.check(g)
        self.assertTrue(any("2 silver 5 copper" in line for _, line in q.convo.lines))
        self.assertTrue(any("So we can pay for it." in line for _, line in q.convo.lines))

    def test_color_palette(self):
        self.assertEqual(weapons.ATTR_COLORS, {
            "BRU": "bright_red", "DEX": "bright_yellow",
            "VIT": "bright_green", "TEN": "bright_blue"})
        scr = tui.Screen()
        p = tui.Panel(scr, 0, 0, 50, 4, border=None)
        p.write(0, "Brutality Dexterity Vitality Tenacity")
        for x, key in ((0,"BRU"),(10,"DEX"),(20,"VIT"),(29,"TEN")):
            self.assertEqual(p.grid[0][x][1][0], weapons.ATTR_COLORS[key])


if __name__ == "__main__":
    unittest.main()
