"""Skipping a quest leaves the game as a played-through quest would."""
import unittest
from unittest.mock import patch

import game
import lotus
import tui


class SkipQuestTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=7, weapon="Hammer")
        self.g.quests.start("opening", self.g)

    def skip(self):
        g = self.g
        q = g.quests.active()[0]
        with patch.object(tui, "sfx"):
            g.quests.skip(q.id, g)
        if q.next:
            g.quests.start(q.next, g)
        return q

    def test_each_step_is_really_done(self):
        """Every step a skip does (all but the player's own choices) passes
        its own check, as if the player had done it."""
        g = self.g
        choices = {("silver_debt", 4), ("silver_debt", 5)}
        while g.quests.active():
            q = g.quests.active()[0]
            while q.current:
                s = q.current
                if s.skip:
                    with patch.object(tui, "sfx"):
                        s.skip(g)
                if (q.id, q.step) not in choices:
                    self.assertTrue(s.check(g), f"{q.id} step {q.step}")
                before = q.step
                if s.check(g):
                    g.quests.check(g)
                else:                       # a choice: move on as the skip handler does
                    q.step += 1
                    if q.current and q.current.on_start:
                        q.current.on_start(g)
                self.assertGreater(q.step, before)
            if q.state != "done":
                g.quests.finish(q.id, g)
            if q.next:
                g.quests.start(q.next, g)

    def test_whole_story_state(self):
        g = self.g
        for qid in ("opening", "bet", "silver_debt", "silver_worth", "honest_living"):
            self.assertEqual(self.skip().id, qid)
            self.assertEqual(g.quests[qid].state, "done")
            self.assertTrue(g.quests[qid].convo.seen)
        self.assertEqual(g.equipment["Clest"].get("Weapon"), "Hammer")
        self.assertEqual(g.bag.count("Hammer"), 0)
        self.assertEqual(g.cooked, {"Toasted Radish": 3, "Mud Cake": 1})
        self.assertEqual(g.ate("Clest", "Toasted Radish"), 1)
        self.assertEqual(g.ate("Clest", "Mud Cake"), 1)
        self.assertTrue(g.camps)
        self.assertTrue(g.bet["done"])
        # 5 copper + 1 silver loan - 1 silver rent + 3 silver reward
        self.assertEqual(g.copper, 305)
        self.assertEqual(g.trader_debt, 0)
        self.assertEqual(g.pine.level, 2)
        self.assertEqual(g.clest.points, 3)          # still hers to spend
        self.assertEqual(g.clest.skill_points, 1)
        self.assertFalse(lotus.expiry_paused(g))
        self.assertEqual(lotus.time_left(g), lotus.duration(g) * 60)
        self.assertTrue(g.lotus_claimed())
        self.assertIn("Ward", g.pine.spells)
        self.assertTrue(g.star_defeated())
        self.assertTrue(g.honest_paid)
        self.assertEqual(g.bag.count("Ley Vine"), 0)
        self.assertEqual(g.bag.count("Rock Essence"), 0)
        self.assertEqual(g.city, "The City")
        self.assertFalse(g.mods.apply("lotus.pause_on_rent", False, {}))

    def test_skip_mid_quest_keeps_progress(self):
        g = self.g
        g.bag.add("Wood", g.CAMP_WOOD)
        g.quests.check(g)                       # wood step done for real
        self.assertEqual(g.quests["opening"].step, 1)
        self.skip()
        self.assertEqual(g.bag.count("Wood"), 0)  # the camp used it
        self.assertEqual(len(g.camps), 1)


if __name__ == "__main__":
    unittest.main()
