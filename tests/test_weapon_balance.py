"""Approved neutral loads and allocation examples from WEAPON_BALANCE.md."""
import unittest

import game
import weapons


class WeaponBalance(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.c = self.g.clest

    def equip(self, name):
        self.g.equipment["Clest"] = {"Weapon": name}

    def test_starters(self):
        for name, atk, spd, acc in [
            ("Sword", 22, 70, 103), ("Greatsword", 32, 40, 94),
            ("Axe", 31, 60, 88), ("Hammer", 38, 20, 89),
            ("Spear", 23, 80, 105), ("Dagger", 16, 110, 108),
            ("Dual Blades", 20, 100, 95), ("Bow", 29, 60, 82),
            ("Staff", 23, 70, 97), (None, 10, 90, 100),
        ]:
            with self.subTest(name=name):
                self.equip(name)
                c = self.c
                self.assertEqual((c.atk, c.spd, c.accuracy_rating), (atk, spd, acc))
                self.assertAlmostEqual(c.accuracy(7), min(1, (acc - 7) / 100))
                self.assertEqual(c.accuracy(999), .5)

    def test_investment(self):
        for name, attrs, expected in [
            ("Hammer", dict(BRU=30, VIT=20), dict(ATK=71.9, HP=150, DEF=4)),
            ("Staff", dict(TEN=40), dict(ATK=44.6, SP=250, RES=20)),
            ("Spear", dict(BRU=20, DEX=30), dict(ATK=55.5, SPD=80, ACC=105, EVA=10)),
        ]:
            self.equip(name)
            stats = self.c.derived(dict.fromkeys(weapons.ATTRS, 10) | attrs)
            for key, value in expected.items():
                self.assertAlmostEqual(stats[key], value, msg=name)

    def test_catalog(self):
        for w, rarity, *_ in weapons.NEW_WEAPONS + weapons.SHOP_WEAPONS:
            self.assertIsNone(w.budget_warning(rarity), w.name)
        self.assertTrue(weapons.WEAPONS["Dagger"].budget_warning("Common"))
        for w in weapons.WEAPONS.values():
            before = self.c.derived(weapon=w)
            after = self.c.derived(dict.fromkeys(weapons.ATTRS, 40), weapon=w)
            for key in ("SPD", "ACC", "EVA"):
                self.assertEqual(before[key], after[key], w.name)
