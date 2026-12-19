"""Separate pearl quest: trader sales pay the outstanding loan first."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import city
import game
import saving
import tui


class SilverWorthTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.quests.finish("opening", self.g)
        self.g.quests.finish("bet", self.g)
        self.g.quests.finish("silver_debt", self.g)
        self.g.debts["Merchandise Trader"] = 100
        self.q = self.g.quests.start("silver_worth", self.g)

    def reach_pond(self):
        self.g.to_pond()
        self.g.quests.check(self.g)
        self.assertEqual(self.q.step, 1)

    def test_goal_is_separate_and_counts_actual_debt_repayment(self):
        g = self.g
        self.assertEqual(g.quests["silver_debt"].next, "silver_worth")
        self.reach_pond()
        self.assertIn("0/100", self.q.now)
        g.copper += 1000
        self.assertIn("0/100", self.q.now)
        before = g.copper
        self.assertFalse(g.sell_to_trader("Pond Pearl", 20))
        g.bag.add("Pond Pearl", 4)
        for _ in range(4):
            g.sell_to_trader("Pond Pearl", 20)
        g.quests.check(g)
        self.assertEqual(self.q.state, "active")
        self.assertIn("80/100", self.q.now)
        g.bag.add("Lesser Golem Core", 4)
        for _ in range(4):
            g.sell_to_trader("Lesser Golem Core", 5)
        g.quests.check(g)
        self.assertEqual(self.q.state, "done")
        self.assertEqual(g.trader_debt, 0)
        self.assertEqual(g.copper, before)

    def test_real_trader_pearl_price_and_sale_callback(self):
        g = self.g
        self.reach_pond()
        g.city = "The City"
        g.bag.add("Pond Pearl", 5)
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(120, 40))
        before = g.copper
        def sell_pearls(menu):
            tab = next(t for t in menu.tabs if t.name.startswith("Sell"))
            for _ in range(5):
                opt = next(o for o in tab.options if o.label.startswith("Pond Pearl"))
                opt.fn()
        with patch.object(tui.TabbedMenu, "run", sell_pearls):
            city.shop_screen(scr, g, "trader", on_progress=lambda: g.quests.check(g))
        self.assertEqual(g.copper, before)
        self.assertEqual(g.trader_debt, 0)
        self.assertEqual(g.bag.count("Pond Pearl"), 0)
        self.assertEqual(self.q.state, "done")

    def test_partial_sales_survive_loading(self):
        g = self.g
        self.reach_pond()
        g.bag.add("Pond Pearl", 2)
        g.sell_to_trader("Pond Pearl", 20)
        g.sell_to_trader("Pond Pearl", 20)
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"),
            PROGRESS=str(Path(tmp)/"progress.json")
        ):
            saving.save(g)
            loaded = saving.load()
        self.assertIn("40/100", loaded.quests["silver_worth"].now)
        self.assertEqual(loaded.quests["silver_worth"].state, "active")

    def test_sales_after_debt_and_overpayment(self):
        g = self.g
        self.reach_pond()
        g.debts["Merchandise Trader"] = 5
        g.bag.add("Pond Pearl", 2)
        before = g.copper
        g.sell_to_trader("Pond Pearl", 20)
        self.assertEqual(g.trader_debt, 0)
        self.assertEqual(g.copper, before + 15)
        g.sell_to_trader("Pond Pearl", 20)
        self.assertEqual(g.copper, before + 35)

    def test_legacy_completed_sale_corrects_wallet_debt_and_dialogue(self):
        g = self.g
        self.reach_pond()
        g.copper = 105
        g.trader_material_sales = 100
        g.pearl_sales_start = 0
        g.quests.finish("silver_worth", g)
        self.q.convo.add([(game.story.CLEST, "That's a whole silver!"),
                          (game.story.PINE, "Finally.")])
        del g.trader_repayment_version
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"),
            PROGRESS=str(Path(tmp)/"progress.json")
        ):
            saving.save(g)
            loaded = saving.load()
            self.assertEqual(loaded.copper, 5)
            self.assertEqual(loaded.trader_debt, 0)
            loaded.quests.check(loaded)
            q = loaded.quests["silver_worth"]
            self.assertEqual(q.state, "done")
            self.assertTrue(any("We're square." in line for _, line in q.convo.lines))
            saving.save(loaded)
            loaded = saving.load()
            self.assertEqual(loaded.copper, 5)


if __name__ == "__main__":
    unittest.main()
