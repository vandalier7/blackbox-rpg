"""[TEST] F1 chapter selector (testcontent/chapters.py)."""
import io
import unittest
from unittest.mock import patch

import testing
import tui
from testcontent import chapters as C


class Chapters(unittest.TestCase):
    def test_every_chapter_builds(self):
        ids = C.chain(testing.Game(seed=11, weapon="Axe"))
        self.assertEqual(ids[0], "opening")
        self.assertIn("east_road", ids)
        for i, target in enumerate(ids[1:] + [None], 1):
            g = C.build(11, "Axe", target)
            for done in ids[:i]:
                self.assertEqual(g.quests[done].state, "done", (target, done))
            if target:
                self.assertEqual(g.quests[target].state, "locked")
            self.assertEqual(g.equipment["Clest"].get("Weapon"), "Axe")

    def test_jump_replaces_the_run_in_place(self):
        g = testing.Game(seed=11, weapon="Axe")
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        clest_before = g.clest
        with patch.object(testing.Game, "save_now"):
            with self.assertRaises(C._Jump):
                C.jump(gs, "looming")
        self.assertIs(gs.game, g)                    # same object...
        self.assertEqual(g.quests["east_road"].state, "done")   # ...new run
        self.assertIsNot(g.clest, clest_before)
        self.assertIs(g.clest.game.__dict__, g.__dict__)


if __name__ == "__main__":
    unittest.main()
