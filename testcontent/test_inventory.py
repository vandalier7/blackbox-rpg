"""Test-build inventory and Pine bag management. No saves or simulations."""
import io
import unittest
from unittest.mock import patch

import testing
import tui
from testcontent import fatten as fat, inventory as inv
from testcontent.test_battleview import screen, text


class Inventory(unittest.TestCase):
    def setUp(self):
        self.g = testing.Game(seed=3)
        self.g.bag.items.clear()
        self.scr = tui.Screen(out=io.StringIO())
        self.scr.size = lambda: (80, 24)
        self.gs = testing.GameScreen(self.scr, self.g)
        self.g._autosave = None

    def keys(self, *keys, status=False):
        frames = []
        seq = iter(keys)
        def read():
            frames.append(text(self.scr))
            return next(seq)
        with patch("tui.menus.read_key", read), patch.object(tui, "read_key", read), \
                patch.object(tui, "toast"):
            (self.gs.status if status else self.gs.inventory)()
        return frames

    def test_bag_routes_to_pine_then_equips(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            self.scr.size = lambda: size
            self.g.bag.add("Woven Satchel")
            frames = self.keys("enter", "enter", "enter", "enter", "esc", "esc")
            self.assertIn("Equip", frames[1])
            self.assertIn("Pine", frames[2])
            self.assertIn("Bags 0/3", frames[2])
            self.assertIn("Woven Satchel", frames[3])
            self.assertIn("Slots   0/29", frames[4])
            self.assertEqual(fat.bags_on(self.g), ["Woven Satchel"])
            self.keys("down", "enter", "enter", "enter", "esc", status=True)
            self.assertEqual(self.g.bag.capacity, 25)
            self.assertEqual(self.g.bag.take("Woven Satchel"), True)

    def test_wild_berries_can_be_eaten(self):
        g = self.g
        g.bag.add("Wild Berries", 3)
        g.clest.stats["SP"][0] = 50
        with patch.object(tui, "report") as told:
            self.keys("enter", "enter", "enter", "esc", "esc")
        self.assertEqual((g.clest.now("SP"), g.bag.count("Wild Berries")), (55, 2))
        self.assertEqual(told.call_args[0][1], ["Clest eats Wild Berries.", "Clest +5 SP"])

    def test_full_bars_say_so_and_keep_the_berries(self):
        self.g.bag.add("Wild Berries")
        frames = self.keys("enter", "enter", "esc", "esc")
        self.assertIn("already full", " ".join(frames[1].split()))
        self.assertEqual(self.g.bag.count("Wild Berries"), 1)
        self.g.clest.stats["SP"][0] = 50                 # SP is only Clest's
        frames = self.keys("enter", "enter", "down", "enter", "esc", "esc", "esc")
        self.assertIn("Pine has no SP", " ".join(frames[3].split()))
        self.assertEqual(self.g.bag.count("Wild Berries"), 1)

    def test_sp_food_does_nothing_for_pine(self):
        from items.foods import FOOD_NOW
        g = self.g
        for food, (stat, _) in FOOD_NOW.items():
            g.pine.stats["MP"][0] = 10
            g.bag.add(food)
            g.feed("Pine", food)
            self.assertEqual(g.pine.now("MP"), 10, food)

    def test_bandage_from_the_bag(self):
        self.g.bag.add("Bandage")
        self.g.clest.stats["HP"][0] = 40
        self.keys("enter", "enter", "enter", "esc", "esc", "esc")
        self.assertEqual((self.g.clest.now("HP"), self.g.bag.count("Bandage")), (55, 0))

    def test_cancel_redirect_does_not_equip(self):
        self.g.bag.add("Reed Pack")
        self.keys("enter", "enter", "esc", "esc", "esc")
        self.assertEqual(self.g.bag.count("Reed Pack"), 1)
        self.assertEqual(fat.bags_on(self.g), [])

    def test_full_swap_and_invalid_shrink(self):
        g = self.g
        g.bag.add("Woven Satchel", 3)
        for i in range(3):
            self.assertTrue(inv.change_bag(g, i, "Woven Satchel"))
        g.bag.add("Reed Pack")
        g.bag.add("Sword", g.bag.free_slots)
        self.assertTrue(inv.change_bag(g, 1, "Reed Pack"))
        self.assertEqual(g.bag.count("Woven Satchel"), 1)
        g.bag.add("Sword", g.bag.free_slots)
        before = dict(g.bag.items)
        self.assertIsNone(inv.change_bag(g, 1, "Woven Satchel"))
        self.assertIsNone(inv.change_bag(g, 1, None))
        self.assertEqual(before, g.bag.items)
        self.assertEqual(g.bag.capacity, 41)
        self.assertEqual(fat.bags_on(g)[1], "Reed Pack")

    def test_using_supplies_without_camp(self):
        for name in ("Smudge Stick", "Reed Smoke", "Ember Oil"):
            self.g.bag.add(name)
            self.keys("enter", "enter", "esc")
            self.assertFalse(self.g.bag.count(name))
        self.assertEqual(self.g.fat["smudge"], .5)
        self.assertEqual(self.g.fat["travel"][0], .5)
        self.assertEqual(self.g.fat["oil"], ["Ember Oil", 5])

    def test_field_recovery(self):
        self.g.pine.change("MP", -5)
        self.g.bag.add("Moss Drop", 2)
        self.keys("enter", "enter", "down", "enter", "esc")
        self.assertEqual(self.g.pine.now("MP"), self.g.pine.most("MP"))
        self.assertEqual(self.g.bag.count("Moss Drop"), 1)
        self.assertIsNone(inv.recover(self.g, "Moss Drop", self.g.pine))
        self.assertEqual(self.g.bag.count("Moss Drop"), 1)

    def test_gear_swap(self):
        self.g.equipment["Clest"]["Weapon"] = "Axe"
        self.g.bag.add("Sword")
        self.keys("enter", "enter", "esc")
        self.assertEqual(self.g.equipment["Clest"]["Weapon"], "Sword")
        self.assertEqual(self.g.bag.items, {"Axe": 1})

    def test_battle_inventory(self):
        scr, b, view = screen(2)
        b.game.bag.add("Health Potion")
        with patch("tui.menus.read_key", side_effect=["down", "enter", "enter", "down", "enter"]):
            self.assertEqual(view.pine_menu(), ("item", "Health Potion", b.pine))
        view.close()
