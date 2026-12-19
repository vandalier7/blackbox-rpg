"""The East Road gate quest (test build). Run from rpg/:
python -m unittest testcontent.test_gate"""
import unittest

import combat
import testing
from testcontent import sidequests as S


def fresh():
    S._patch_all()
    return testing.Game(seed=3)


def go(g, qid):
    if g.quests[qid].state == "locked":
        g.quests.start(qid, g)
    g.quests.skip(qid, g)


class GateTests(unittest.TestCase):
    def test_chain_runs_through_the_gate(self):
        g = fresh()
        self.assertEqual(g.quests["honest_living"].next, "east_road")
        self.assertEqual(g.quests["east_road"].next, "looming")
        self.assertIn("Bandit Chief", combat.ENEMIES)
        self.assertTrue(combat.ENEMIES["Bandit Chief"]["human"])

    def test_looming_forest_is_shut_until_the_chief_is_beaten(self):
        g = fresh()
        allowed = lambda: g.mods.apply("travel.allowed", True, {"to": "Looming Forest"})
        self.assertFalse(allowed())
        self.assertTrue(g.mods.apply("travel.allowed", True, {"to": "Mucky Swamp"}))
        for qid in ("opening", "bet", "silver_debt", "silver_worth", "honest_living"):
            go(g, qid)
        g.quests.start("east_road", g)
        self.assertFalse(allowed())
        S._skip_to_road(g)
        self.assertTrue(S.at_east_road(g))
        g.quests.check(g)
        self.assertEqual(g.quests["east_road"].step, 1)
        g.east_road_beaten = True
        g.quests.check(g)
        self.assertEqual(g.quests["east_road"].state, "done")
        self.assertTrue(allowed())

    def test_saves_already_past_it_are_not_blocked(self):
        g = fresh()
        for qid in ("opening", "bet", "silver_debt", "silver_worth", "honest_living"):
            go(g, qid)
        g.quests.start("looming", g)        # an older save: went straight on
        self.assertTrue(g.mods.apply("travel.allowed", True, {"to": "Looming Forest"}))


if __name__ == "__main__":
    unittest.main()
