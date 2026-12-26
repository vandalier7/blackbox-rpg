"""Test build items. From rpg/: python -m unittest testcontent.test_items -v"""
import unittest
from unittest.mock import Mock

import testing                    # noqa: F401  (loads the test build as `game`)
import game
import city
import combat
import lotus
import weapons
from testcontent import items


class ItemTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.c = self.g.clest
        self.e = combat.make_enemy("Rock Sprite", self.g.rng)
        self.b = combat.Battle(self.g, self.e)
        self.b.say = Mock()
        self.b.rng = Mock()
        self.b.rng.randint.return_value = 0
        self.b.rng.random.return_value = 0.0      # every chance succeeds
        self.b.hit_chance = lambda a, d: 1.0
        self.e.stats["HP"] = [999, 999]
        self.e.defense, self.e.resistance = 0, 0

    def wield(self, name):
        self.g.equipment["Clest"]["Weapon"] = name

    # ---- tables
    def test_every_new_thing_is_a_real_item(self):
        for name in items._new_names():
            self.assertIn(name, game.ITEMS, name)
        for w, *_ in items.NEW_WEAPONS:
            self.assertEqual(game.EQUIP[w.name], "Weapon")
            self.assertIs(weapons.weapon_for(w.name), w)
        for needs in list(items.WEAPON_RECIPES.values()) + list(items.BREW_RECIPES.values()):
            for m in needs:
                self.assertIn(m, game.ITEMS, m)

    def test_materials_are_food_for_pine_but_crafted_things_are_not(self):
        self.assertTrue(lotus.consumable("Heartwood"))
        self.assertTrue(lotus.consumable("Sprite Dust"))
        self.assertFalse(lotus.consumable("Moss Broth"))
        self.assertFalse(lotus.consumable("Thornbrand"))

    def test_patches_drops_and_shops(self):
        self.assertIn("Ironbark", game.PATCH_CONTENT["trees"]["resources"])
        self.assertIn("Muck Gland", combat.ENEMIES["Muddle Sprite"]["drops"])
        self.assertNotIn("Flint", combat.ENEMIES["Rock Sprite"]["drops"])
        tabs = city.STOCK["apothecary"]
        self.assertEqual(list(tabs), city.PLACES["apothecary"]["offers"])
        smith = [r[0] for rows in city.STOCK["weaponsmith"].values() for r in rows]
        self.assertIn("Golemfist", smith)
        self.assertNotIn("Magma Cleaver", smith)          # not for sale

    def test_cooking_discovers_new_recipes(self):
        self.g.bag.add("Glowing Moss")
        self.g.bag.add("Muddle Residue")
        self.assertIn("Moss Broth", self.g.known_recipes)
        self.assertEqual(game.FOODS["Moss Broth"], "Warmth")

    def test_weapon_numbers_at_start(self):
        a = {k: 10 for k in weapons.ATTRS}
        got = {w.name: round(w.atk(a), 2) for w, *_ in items.NEW_WEAPONS}
        self.assertEqual(got["Bog Iron Sword"], 22)
        self.assertEqual(got["Magma Cleaver"], 31)

    # ---- battle items
    def use(self, item):
        self.g.bag.add(item)
        self.b.use_item(item)
        self.assertEqual(self.g.bag.count(item), 0)

    def test_potions_tonics_and_ward(self):
        self.c.stats["HP"][0] = 10
        self.c.stats["SP"][0] = 0
        self.use("Lily Draught")
        self.assertEqual(self.c.now("HP"), 40)
        self.assertEqual(self.c.now("SP"), 15)
        self.use("Ward Draught")
        self.assertEqual(self.b.ward, 12)
        self.use("Sap Poultice")
        self.assertEqual(self.b.regen, 2)

    def test_old_health_potion_still_works(self):
        self.c.stats["HP"][0] = 10
        self.use("Health Potion")
        self.assertEqual(self.c.now("HP"), 50)

    def test_bombs_hit_and_apply_statuses(self):
        self.use("Ember Flask")
        self.assertEqual(self.e.now("HP"), 999 - 18)
        self.assertTrue(self.b.statuses.has(self.e, "Bleeding"))
        self.use("Spore Bomb")
        self.assertTrue(self.b.statuses.has(self.e, "Stunned"))

    def test_smoke_and_antidote(self):
        eva = self.c.evasion
        self.use("Smoke Pellet")
        self.assertEqual(self.c.evasion, eva + 20)
        self.b.finish()
        self.assertEqual(self.c.evasion, eva)
        self.b.statuses.add("Exposed", self.c, 2)
        self.use("Antidote Salts")
        self.assertFalse(self.b.statuses.has(self.c, "Exposed"))

    def test_pine_emergency_uses_only_healing_items(self):
        self.g.bag.add("Smoke Pellet")
        self.g.bag.add("Greater Health Potion")
        self.c.stats["HP"][0] = 5
        self.b._pine_declaration = ("item", "Greater Health Potion", self.c)
        self.b.keeper_turn()
        self.assertEqual(self.g.bag.count("Greater Health Potion"), 0)
        self.assertEqual(self.g.bag.count("Smoke Pellet"), 1)
        self.assertIn("Smoke Pellet", combat.BATTLE_ITEMS)      # restored

    def test_item_menu_uses_each_items_own_text(self):
        o = combat.tui.Option("Smoke Pellet x2", lambda: None,
                              desc="Restores 0 HP to Clest.")
        self.assertEqual(o.desc, items.BATTLE_EFFECTS["Smoke Pellet"][1])
        o = combat.tui.Option("Back", lambda: None, desc="Never mind.")
        self.assertEqual(o.desc, "Never mind.")

    # ---- weapon specials
    def test_specials_last_one_battle(self):
        self.b.finish()
        self.assertEqual([m for m in self.g.mods.listing()
                          if m[1] == "testitems:special"], [])
        combat.Battle(self.g, self.e)
        self.assertTrue([m for m in self.g.mods.listing()
                         if m[1] == "testitems:special"])

    def test_keen_adds_crit(self):
        base = self.c.crit_chance
        self.wield("Obsidian Fang")
        self.assertAlmostEqual(self.c.crit_chance, base + 0.08)

    def test_searing_adds_flat_damage(self):
        self.wield("Ember Hatchet")
        atk = weapons.floor(self.c.atk)
        self.c.stats["SP"] = [100, 100]
        self.b.rng.random.return_value = 0.99          # no crit
        self.b.seeker_attack()
        self.assertEqual(999 - self.e.now("HP"), atk + 3)

    def test_barbed_and_concussive_on_hit(self):
        self.c.stats["SP"] = [100, 100]
        self.b.crits = lambda *a, **k: False
        self.wield("Thornbrand")
        self.b.seeker_attack()
        self.assertTrue(self.b.statuses.has(self.e, "Bleeding"))
        self.wield("Golemfist")
        self.b.seeker_attack()
        self.assertTrue(self.b.statuses.has(self.e, "Stunned"))

    def test_lifebloom_and_attuned(self):
        self.c.stats["SP"] = [100, 100]
        self.b.crits = lambda *a, **k: False
        self.wield("Lily Spear")
        self.c.stats["HP"][0] = 10
        self.b.seeker_attack()
        self.assertEqual(self.c.now("HP"), 12)
        self.wield("Sprite-Glass Spear")
        self.assertEqual(self.b.heal(self.c, 4, "Regenerate"), 5)
        self.assertEqual(self.b.heal(self.c, 4, "Health Potion"), 4)


class CraftingFeedTests(unittest.TestCase):
    def test_weapon_and_brew_recipes_are_craftable(self):
        import testing
        for name in list(items.WEAPON_RECIPES) + list(items.BREW_RECIPES):
            self.assertIn(name, testing.CRAFT_RECIPES)
        g = testing.Game(seed=3)
        q = g.quests["looming"]
        g.bag.add("Grass Essence", 4)
        g.bag.add("Glowing Moss", 1)
        self.assertNotIn("Health Potion", g.known_recipes)   # still locked
        q.state, q.step = "active", testing.CRAFT_QUEST_STEP
        g.discover_recipes()
        self.assertIn("Health Potion", g.known_recipes)
        self.assertEqual(g.craft("Health Potion"), 1)
        self.assertEqual(g.bag.count("Health Potion"), 1)


if __name__ == "__main__":
    unittest.main()
