"""The main-quest footer stays at the bottom and updates from live state."""
import unittest
from unittest.mock import patch

import game
import tui


class QuestInfoTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.panel = tui.InfoPanel(tui.Screen(), 0, 0, 27, 16,
                                   padding=0, footer=self.g.main_quest_info)

    def rows(self):
        p = self.panel
        return ["".join(cell[0] for cell in row[p.ix:p.ix + p.iw]).rstrip()
                for row in p.grid[p.ix:p.ix + p.ih]]

    def test_footer_reserved_and_updates(self):
        g = self.g
        g.quests.start("opening", g)
        self.panel.show("Selected action", "Long description. " * 100)
        rows = self.rows()
        self.assertEqual(rows[0], "Selected action")
        self.assertEqual(rows[-4], "Main Quest")
        self.assertEqual(rows[-3], "Starting Out")
        self.assertIn("Gather wood", rows[-2])
        self.assertIn("Material", rows[-1])
        g.bag.add("Wood", g.CAMP_WOOD)
        g.quests.check(g)
        self.panel.refresh()
        self.assertEqual(self.rows()[-3:], ["Main Quest", "Starting Out", "Set up camp."])
        self.panel.resize(0, 0, 17, 10)
        self.assertEqual(self.rows()[-3:], ["Main Quest", "Starting Out", "Set up camp."])

    def test_live_counter_and_next_quest(self):
        g = self.g
        g.quests.start("opening", g)
        g.quests.finish("opening", g)
        q = g.quests.start("bet", g)
        q.step = 1
        with patch.object(g, "features", return_value=["one"]):
            self.panel.refresh()
            self.assertIn(f"(1/{g.BET_GOAL}).", " ".join(self.rows()))
        with patch.object(g, "features", return_value=["one", "two"]):
            self.panel.refresh()
            self.assertIn(f"(2/{g.BET_GOAL}).", " ".join(self.rows()))
        g.quests.finish("bet", g)
        g.quests.start("silver_debt", g)
        self.panel.refresh()
        self.assertEqual(self.rows()[-3:], ["Main Quest", "A Silver in Debt", "Return to the City."])
        g.quests.finish("silver_debt")
        g.quests.finish("silver_worth")
        g.quests.start("honest_living", g)
        self.panel.refresh()
        self.assertIn("An Honest Living", " ".join(self.rows()))
        g.quests.finish("honest_living")
        g.quests.finish("looming")
        g.quests.finish("strangers")
        self.panel.refresh()
        self.assertIn("All current main quests complete.", " ".join(self.rows()[-2:]))

    def test_regular_info_unchanged(self):
        panel = tui.InfoPanel(tui.Screen(), 0, 0, 20, 6)
        panel.show("Summary", "Details")
        self.assertEqual("".join(c[0] for c in panel.grid[3][1:-1]).strip(), "Details")


if __name__ == "__main__":
    unittest.main()
