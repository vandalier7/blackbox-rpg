"""Enchanting: slots by gear rarity, material pools, effects, drops, saves."""
import random
import tempfile
import unittest
from unittest.mock import Mock, patch

import combat
import enchanting as en
import game
import saving
import weapons


class EnchantTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.equipment["Clest"]["Weapon"] = "Sword"
        self.c = self.g.clest

    def give(self, item, n=1):
        self.g.bag.add(item, n)

    def test_owner_tables(self):
        self.assertEqual(en.SLOTS, {"Trash": 0, "Common": 1, "Uncommon": 2,
                                    "Rare": 3, "Epic": 5, "Legendary": 8})
        self.assertEqual(en.POOL_SIZE, {"Trash": 5, "Common": 4, "Uncommon": 3,
                                        "Rare": 2, "Epic": 1, "Legendary": 2})
        self.assertEqual(en.slots_of(self.g, "Sword"), [None])

    def test_every_material_has_a_fitting_pool(self):
        # The test build installs process-wide combat, quest and UI hooks.
        # Keep its tables and all the original assertions in a separate interpreter.
        import subprocess
        import sys
        from pathlib import Path
        subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, 'tests'); "
                        "from test_enchanting import EnchantTests; "
                        "case = EnchantTests(); case.setUp(); case.check_material_pools()"],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def check_material_pools(self):
        import testing
        for mod in (game, testing):
            for name, (kind, rarity, _) in mod.ITEMS.items():
                if kind != "Material":
                    continue
                self.assertIn(name, en.POOLS, name)
                pool = en.pool_for(self.g, name) if name in game.ITEMS else en.POOLS[name]
                self.assertEqual(len(en.POOLS[name]), en.POOL_SIZE[rarity], name)
                self.assertEqual(len(set(pool)), len(pool), name)
                if en.rank(rarity) < en.rank("Rare"):
                    self.assertFalse({"CDMG", "LIFE"} & set(en.POOLS[name]), name)

    def test_enchant_worn_weapon(self):
        self.give("Wood", 2)
        bru = self.c.effective_attrs()["BRU"]
        rng = Mock()
        rng.choice = lambda pool: "BRU"
        rng.randint.return_value = 4
        name, got = en.enchant(self.g, "Sword", "Wood", rng)
        self.assertEqual(name, "Sword +1")
        self.assertEqual(self.g.equipment["Clest"]["Weapon"], name)
        self.assertEqual(self.g.bag.count("Wood"), 1)
        self.assertEqual(got, [{"e": "BRU", "r": "Common", "from": "Wood", "v": 4}])
        self.assertEqual(self.c.effective_attrs()["BRU"], bru + 4)
        self.assertEqual(self.c.weapon.cls, "Sword")
        self.assertIn("BRU +4", game.ITEMS[name][2])
        self.assertIn("BRU +3-5", game.ITEMS["Wood"][2])     # pool learned
        self.assertIn("???", game.ITEMS["Wood"][2])
        self.assertIsNone(en.enchant(self.g, name, "Wood"))  # 1 slot: full
        self.assertEqual(self.g.bag.count("Wood"), 1)

    def test_bag_gear_and_only_materials(self):
        self.give("Leather Cap")
        self.give("Mud Cake")
        self.assertIsNone(en.enchant(self.g, "Leather Cap", "Mud Cake"))
        self.give("Glowing Moss")
        name, _ = en.enchant(self.g, "Leather Cap", "Glowing Moss")
        self.assertEqual(self.g.bag.count("Leather Cap"), 0)
        self.assertEqual(self.g.bag.count(name), 1)
        self.assertEqual(game.EQUIP[name], "Headgear")
        self.assertIsNone(en.enchant(self.g, "Sword", "Moss That Isn't"))

    def test_direct_roll_floor_beats_best_attribute_gain(self):
        base = self.c.effective_attrs()
        for rarity in en.RARITIES:
            for key, attr in (("HP", "VIT"), ("DEF", "VIT"),
                              ("SP", "TEN"), ("RES", "TEN")):
                with self.subTest(rarity=rarity, key=key):
                    _, high, unit = en._bounds(attr, rarity)
                    boosted = dict(base)
                    boosted[attr] += high // unit
                    gain = self.c.derived(boosted)[key] - self.c.derived(base)[key]
                    low, _, scale = en._bounds(key, rarity)
                    self.assertGreater(low / scale, gain)

    def test_flat_hp_is_last_and_refreshes(self):
        self.g.mods.add("stat.max_hp", mul=2.0)
        self.c.refresh()
        before = self.c.most("HP")
        self.give("Grass Essence")
        rng = Mock()
        rng.choice = lambda pool: "HP"
        rng.randint.return_value = 12
        en.enchant(self.g, "Sword", "Grass Essence", rng)
        self.assertEqual(self.c.most("HP"), before + 12)      # not doubled

    def test_legendary_gives_two_in_one_slot(self):
        game.ITEMS["Star Test"] = ("Material", "Legendary", "x")
        en.POOLS["Star Test"] = ["CDMG", "LIFE"]
        try:
            self.give("Star Test")
            name, got = en.enchant(self.g, "Sword", "Star Test")
            self.assertEqual([e["e"] for e in got], ["CDMG", "LIFE"])
            self.assertEqual(len(self.g.enchanted[name]["slots"]), 1)
            b = combat.Battle(self.g, combat.make_enemy("Grass Sprite", self.g.rng))
            b.say = lambda *a, **k: None
            b.rng = Mock()
            b.rng.randint.return_value = 0
            e = b.enemy
            e.defense, e.resistance = 0, 0
            e.stats["HP"] = [999, 999]
            self.c.stats["HP"][0] = 10
            dmg = b.damage(self.c, e, 20, crit=True)
            self.assertEqual(dmg, int(20 * (1.5 + got[0]["v"])))
            self.assertEqual(self.c.now("HP"), 10 + int(dmg * got[1]["v"]))
        finally:
            game.ITEMS.pop("Star Test")
            en.POOLS.pop("Star Test")

    def test_pre_enchanted_drop(self):
        rng = random.Random(1)
        self.assertIsNone(en.pre_enchant(self.g, "Wood", rng))
        self.assertIsNone(en.pre_enchant(self.g, "Sword", rng, rarity="Trash"))
        name = en.pre_enchant(self.g, "Sword", rng, rarity="Epic")
        data = self.g.enchanted[name]
        self.assertEqual(game.ITEMS[name][:2], ("Sword", "Epic"))
        self.assertEqual(len(data["slots"]), 5)
        self.assertTrue(any(data["slots"]))
        self.assertNotIn([], data["slots"])
        self.assertIn(None, data["slots"])
        self.give(name)
        self.give("Wood")
        before = en.open_slots(self.g, name)
        name, _ = en.enchant(self.g, name, "Wood")
        self.assertEqual(name, f"Sword +{6 - before}")
        self.assertEqual(en.open_slots(self.g, name), before - 1)
        self.assertEqual(weapons.WEAPONS[name].cls, "Sword")
        other = en.pre_enchant(self.g, "Sword", rng)
        self.assertNotEqual(other, name)
        self.assertEqual(len(self.g.enchanted[other]["slots"]), 1)
        for _ in range(200):     # lifesteal/crit damage need rare+ fodder
            n = en.pre_enchant(self.g, "Dual Blades", rng, rarity="Uncommon")
            for slot in self.g.enchanted[n]["slots"]:
                for e in slot or ():
                    self.assertTrue(en.can_carry(e["e"], e["r"]))

    def test_discard_keeps_discovery_and_slot(self):
        self.give("Wood")
        def discard(effects):
            self.assertEqual(self.g.bag.count("Wood"), 0)
            self.assertIn(effects[0]["e"], self.g.enchant_known["Wood"])
            self.assertEqual(en.open_slots(self.g, "Sword"), 1)
            return False
        self.assertEqual(en.enchant(self.g, "Sword", "Wood", decide=discard), ("Sword", []))
        self.assertEqual(self.g.equipment["Clest"]["Weapon"], "Sword")
        self.assertFalse(self.g.enchanted)
        self.assertEqual(self.g.enchant_discards, 1)

    def test_only_first_two_discards_have_dialogue(self):
        self.give("Wood", 3)
        scr = Mock()
        scr.size.return_value = (80, 24)
        with patch.object(en.tui, "ConversationPanel") as panel:
            for _ in range(3):
                en.enchant(self.g, "Sword", "Wood", decide=lambda _: False)
                en._discard_convo(scr, self.g)
            self.assertEqual(panel.return_value.run.call_count, 2)
            self.assertNotEqual(panel.call_args_list[0].kwargs["title"],
                                panel.call_args_list[1].kwargs["title"])

    def test_crit_ticks(self):
        rng = Mock()
        rng.randint.return_value = 53
        effect = en._effect("CRIT", "Rare", None, rng)
        rng.randint.assert_called_once_with(40, 55)
        self.assertEqual(en._result(effect), "Crit chance +5.3%")

    def test_duplicate_upgrades_stay_separate(self):
        def sword():
            return en.make(self.g, "Sword", "Uncommon",
                           [[en._effect("BRU", "Common", "Wood", self.g.rng)], None])
        worn, spare = sword(), sword()
        self.g.equipment["Clest"]["Weapon"] = worn
        self.give(spare)
        self.give("Wood")
        upgraded, _ = en.enchant(self.g, worn, "Wood")
        self.assertEqual(upgraded, "Sword +2")
        self.assertEqual(self.g.equipment["Clest"]["Weapon"], upgraded)
        self.assertEqual(self.g.bag.count(spare), 1)
        self.assertEqual(en.open_slots(self.g, spare), 1)

    def test_legacy_gear_names(self):
        old = "Enchanted Sword"
        self.g.enchanted[old] = {"base": "Sword", "rarity": "Uncommon",
                                 "slots": [[{"e": "BRU", "r": "Common", "v": 4}], []]}
        self.g.equipment["Clest"]["Weapon"] = old
        en.restore(self.g)
        self.assertEqual(self.g.equipment["Clest"]["Weapon"], "Sword +1")
        self.assertEqual(en.open_slots(self.g, "Sword +1"), 1)

    def test_save_and_load(self):
        self.give("Wood")
        name, _ = en.enchant(self.g, "Sword", "Wood")
        drop = en.pre_enchant(self.g, "Iron Helm", random.Random(3))
        self.g.bag.add(drop)
        with tempfile.TemporaryDirectory() as d, patch.multiple(
                saving, DIR=d, RUN=d + "/run.json", PROGRESS=d + "/progress.json"):
            saving.save(self.g)
            g2 = saving.load()
        self.assertEqual(g2.equipment["Clest"]["Weapon"], name)
        self.assertEqual(g2.bag.count(drop), 1)
        self.assertEqual(g2.enchanted, self.g.enchanted)
        self.assertEqual(g2.enchant_known, self.g.enchant_known)
        self.assertEqual(g2.clest.derived(), self.g.clest.derived())

    def test_unlock_gate(self):
        self.assertFalse(en.unlocked(self.g))
        en.unlock(self.g)
        self.assertTrue(en.unlocked(self.g))
        g = game.Game(seed=1)
        g.quests[en.UNLOCK_QUEST].state = "done"
        self.assertTrue(en.unlocked(g))


if __name__ == "__main__":
    unittest.main()
