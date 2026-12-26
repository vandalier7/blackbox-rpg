"""[TEST] city and village services (testcontent/services.py)."""
import io
import unittest
from unittest.mock import patch

import testing
import city
import tui
from tui import menus as M
from testcontent import services as SV
from testcontent import world as W


def game():
    g = testing.Game(seed=3)
    g.copper = 5000
    return g


def screen():
    s = tui.Screen(out=io.StringIO())
    s.size = lambda: (138, 44)
    return s


def run_place(g, key, keys):
    """Open a place with these keys; returns the screen text at each key."""
    s = screen()
    seen = []
    it = iter(keys + ["esc"] * 5)

    def rk():
        w, h = s.size()
        seen.append("\n".join("".join(c[0] if c else " " for c in r) for r in s._compose(w, h)))
        return next(it)
    with patch.object(M, "read_key", rk), patch.object(tui, "report"), \
            patch.object(tui, "toast"):
        city.shop_screen(s, g, key)
    return seen


class NoPlaceholders(unittest.TestCase):
    def test_every_place_in_every_city_has_offers(self):
        layouts = [city.LAYOUT] + [spec["layout"] for spec in W.NEW_CITIES.values()]
        keys = {k for lay in layouts for ks in lay.values() for k in ks} - {"gate", "lotus", "guild"}
        for key in sorted(keys):
            self.assertNotIn("PLACEHOLDER", city.PLACES[key]["desc"], key)
            self.assertNotIn("coming later", " ".join(city.PLACES[key]["offers"]).lower(), key)
            g = game()
            text = run_place(g, key, [])[0]
            self.assertNotIn("(nothing yet)", text, key)
            self.assertNotIn("PLACEHOLDER", text, key)

    def test_no_empty_patches(self):
        for name, spec in W.NEW_CITIES.items():
            for y, row in enumerate(spec["kinds"]):
                for x, kind in enumerate(row):
                    if kind and kind not in ("road", "boardwalk", *city.OPEN_GROUND):
                        self.assertIn((x, y), spec["layout"], (name, x, y))

    def test_trader_still_sells_and_buys(self):
        g = game()
        self.assertIn("Sell common goods", city.STOCK["trader"])
        text = run_place(g, "trader", [])[0]
        self.assertIn("Wood", text)


class Services(unittest.TestCase):
    def test_inn_rest_fills_everyone(self):
        g = game()
        g.clest.stats["HP"][0] = 1
        run_place(g, "inn", ["enter"])
        self.assertEqual(g.clest.now("HP"), g.clest.most("HP"))
        self.assertEqual(g.copper, 5000 - SV.INN_REST[0])

    def test_fishing_brings_something_back(self):
        g = game()
        before = sum(g.bag.items.values())
        run_place(g, "harbor", ["enter"])
        self.assertGreater(sum(g.bag.items.values()), before)

    def test_smelting(self):
        g = game()
        g.bag.add("Raw Iron Ore", 2)
        run_place(g, "smeltery", ["enter"])
        self.assertEqual(g.bag.count("Bog Iron"), 1)
        self.assertEqual(g.bag.count("Raw Iron Ore"), 0)

    def test_buying_from_a_stock_shop(self):
        g = game()
        run_place(g, "cookshop", ["enter"])
        self.assertEqual(g.bag.count("Toasted Radish"), 1)

    def test_informant_tip_marks_a_patch(self):
        g = game()
        run_place(g, "informant", ["enter"])
        self.assertTrue(getattr(g, "tips", None))
        area, x, y, what = g.tips[0]
        p = g.world.get(area).patch(x, y)
        self.assertTrue(p.seen)

    def test_exotic_goods_change_daily_not_hourly(self):
        g = game()
        a = SV.exotic_stock(g)
        g.spend(60)
        self.assertEqual(a, SV.exotic_stock(g))
        g.spend(24 * 60)
        self.assertNotEqual(a, SV.exotic_stock(g))


class Villages(unittest.TestCase):
    def test_same_every_world_and_one_or_two(self):
        import humans
        for name in set(humans.VILLAGES.values()):
            a = SV.village_services(name)
            self.assertEqual(a, SV.village_services(name))
            self.assertIn(len(a), (1, 2))
            for key in a:
                self.assertIn(key, city.PLACES)

    def test_picks_fit_the_land_and_traders_have_no_debt(self):
        import humans
        for area, name in humans.VILLAGES.items():
            picks = SV.village_services(name)
            fit = SV.VILLAGE_FIT.get(area, ())
            if fit:
                self.assertIn(picks[0], fit, name)
            self.assertNotIn("trader", picks)            # the city's trader stays in the city
        g = game()
        g.debts["Merchandise Trader"] = 500
        g.bag.add("Pond Pearl")
        run_place(g, "village_trader", ["right", "down", "enter"])
        self.assertEqual(g.trader_debt, 500)              # not paid off here
        self.assertEqual(g.bag.count("Pond Pearl"), 0)
        self.assertGreater(g.copper, 5000)

    def test_menu_has_the_village(self):
        g = game()
        gs = testing.GameScreen(screen(), g)
        with patch.object(type(g), "at_village", lambda self, spot=None: True):
            labels = [getattr(o, "label", "") for o in gs.menu_options()]
        import humans
        self.assertIn(humans.VILLAGES.get(g.world.area.name, "The village"), labels)


if __name__ == "__main__":
    unittest.main()
