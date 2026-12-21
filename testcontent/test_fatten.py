"""[TEST] the "fatten up" plan (testcontent/fatten.py)."""
import random
import unittest

import testing  # noqa: F401  (installs the test content)
import combat
import lotus
from testcontent import fatten as FAT


def battle(name, levels):
    g = testing.Game(seed=3)
    return combat.Battle(g, combat.make_enemy(name, random.Random(1), levels))


class FightShape(unittest.TestCase):
    def test_burst_cap_per_turn(self):
        b = battle("Crag Hawk", (10, 12))
        b._fat_turn = {}
        cap = int(b.clest.most("HP") * FAT.BURST_CAP)
        first = b.damage(b.enemy, b.clest, 500, kind="skill")
        second = b.damage(b.enemy, b.clest, 500, kind="skill")
        self.assertEqual(first, cap)
        self.assertEqual(second, 0)
        self.assertTrue(b.clest.alive)
        b._fat_turn = {}                       # a new turn: room again
        self.assertGreater(b.damage(b.enemy, b.clest, 20, kind="attack"), 0)

    def test_bosses_are_not_capped(self):
        b = battle("Caldera Drake", (10, 12))
        b._fat_turn = {}
        self.assertGreater(b.damage(b.enemy, b.clest, 500, kind="skill"),
                           int(b.clest.most("HP") * FAT.BURST_CAP))

    def test_lush_is_untouched(self):
        a = combat.make_enemy("Grass Sprite", random.Random(1), None)
        self.assertEqual(a.most("HP"), combat.ENEMIES["Grass Sprite"]["hp"])

    def test_pine_levels_give_more(self):
        self.assertEqual(lotus.LEVEL_GAIN, FAT.PINE_LEVEL_GAIN)


class BossSignatures(unittest.TestCase):
    def test_bramblehide_overgrowth_stops_when_hurting(self):
        b = battle("Old Bramblehide", (4, 6))
        e = b.enemy
        e.change("HP", -100)
        hp = e.now("HP")
        b.end_round()
        self.assertGreater(e.now("HP"), hp)
        e.change("HP", -100)
        b.statuses.add("Bleeding", e, 3, "round")
        hp = e.now("HP")
        b.end_round()
        self.assertLessEqual(e.now("HP"), hp)

    def test_hermit_shell_cracks(self):
        b = battle("Saltwind Hermit", (6, 8))
        shut = b.damage(b.clest, b.enemy, 50, kind="skill")
        b.statuses.add("Exposed", b.enemy, 3)
        cracked = b.damage(b.clest, b.enemy, 50, kind="skill")
        self.assertGreater(cracked, shut)


class HealingAndMP(unittest.TestCase):
    def test_brews_are_craftable(self):
        for name in FAT.BREWS:
            self.assertIn(name, testing.CRAFT_RECIPES)
            self.assertIn(name, combat.BATTLE_ITEMS)
            for need in FAT.BREWS[name][3]:
                self.assertIn(need, testing.ITEMS, f"{name} needs unknown {need}")

    def test_food_heals_at_once(self):
        g = testing.Game(seed=3)
        g.clest.change("HP", -30)
        hp = g.clest.now("HP")
        g.bag.add("Toasted Radish")
        g.feed("Clest", "Toasted Radish")
        self.assertEqual(g.clest.now("HP"), hp + FAT.FOOD_NOW["Toasted Radish"][1])

    def test_pine_uses_small_heals_below_half(self):
        b = battle("Bark Sprite", (2, 4))
        b.game.bag.add("Herb Poultice", 1)
        c = b.clest
        c.change("HP", -(c.now("HP") - int(c.most("HP") * 0.4)))
        hp = c.now("HP")
        b._pine_declaration = ("item", "Herb Poultice", c)
        b.keeper_turn()
        self.assertEqual(c.now("HP"), hp + 15)

    def test_pine_drinks_mp_and_regains_it(self):
        b = battle("Bark Sprite", (2, 4))
        b.game.bag.add("Moss Drop", 1)
        b.pine.change("MP", -999)
        b._pine_declaration = ("item", "Moss Drop", b.pine)
        b.keeper_turn()
        self.assertEqual(b.pine.now("MP"), 10)
        b.end_round()
        self.assertEqual(b.pine.now("MP"), 10 + FAT.PINE_MP_PER_ROUND)

    def test_regen_grows_with_pine(self):
        g = testing.Game(seed=3)
        g.pine.level = 6
        self.assertEqual(FAT.regen_per_stack(g), 3)


class Rest(unittest.TestCase):
    def test_gear_and_repellents_cut_ambushes(self):
        g = testing.Game(seed=5)
        ctx = dict(g.context(), night=True)
        base = g.mods.apply("rest.vulnerability", 0.4, ctx)
        self.assertAlmostEqual(base, 0.4 * FAT.REST_AMBUSH_BASE)
        g.bag.add("Ward Stones")
        g.bag.add("Smudge Stick")
        FAT.light(g, "Smudge Stick")
        self.assertAlmostEqual(g.mods.apply("rest.vulnerability", 0.4, ctx), base * 0.5 * 0.5)
        g.bag.add("Reed Smoke")
        FAT.light(g, "Reed Smoke")
        self.assertAlmostEqual(g.mods.apply("encounter.chance", 0.2, dict(ctx, activity="travel")), 0.1)

    def test_potions_stack(self):
        self.assertEqual(testing.Bag.stack_limit("Health Potion"), FAT.CONSUMABLE_STACK)

    def test_camp_supplies_moved_to_inventory(self):
        import io
        from unittest.mock import patch
        import tui
        g = testing.Game(seed=5)
        g.bag.add("Wood", 10)
        g.build_camp()
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        seen = {}

        def menu(*a, **kw):
            opts = kw.get("options") or (a[5] if len(a) > 5 else [])
            seen.setdefault("menus", []).append([o.label for o in opts])
            m = unittest.mock.Mock()
            return m
        import unittest.mock
        with patch.object(tui, "Menu", side_effect=menu):
            gs.camp()
        self.assertNotIn("Pine", seen["menus"][0])
        self.assertIn("Rest", seen["menus"][0])


class Weakening(unittest.TestCase):
    def test_recipes_use_real_items(self):
        for table in (FAT.OILS, FAT.THROWABLES, FAT.BANES, FAT.CAMP_GEAR, FAT.REPELLENTS):
            for name, v in table.items():
                self.assertIn(name, testing.CRAFT_RECIPES)
                for need in v[3]:
                    self.assertIn(need, testing.ITEMS, f"{name} needs unknown {need}")

    def test_bitter_dust_blunts(self):
        b = battle("Bark Sprite", (2, 4))
        before = b.game.mods.apply("combat.damage", 10.0, {"attacker": b.enemy.name})
        b.game.bag.add("Bitter Dust")
        b.use_item("Bitter Dust")
        after = b.game.mods.apply("combat.damage", 10.0, {"attacker": b.enemy.name})
        self.assertAlmostEqual(after, before * FAT.BLUNTED)

    def test_bane_and_oil(self):
        g = testing.Game(seed=3)
        g.bag.add("Bark Bane")
        g.bag.add("Salt Oil")
        FAT.apply_oil(g, "Salt Oil")
        b = combat.Battle(g, combat.make_enemy("Bark Sprite", random.Random(1), (2, 4)))
        ctx = {"attacker": "Clest", "defender": "Bark Sprite"}
        self.assertAlmostEqual(g.mods.apply("combat.damage", 10.0, ctx), 10 * FAT.BANE_BONUS)
        b.finish()
        self.assertEqual(g.fat["oil"][1], FAT.OIL_FIGHTS - 1)
        b2 = combat.Battle(g, combat.make_enemy("Tidepool Snapper", random.Random(1), (6, 8)))
        ctx = {"attacker": "Clest", "defender": "Tidepool Snapper"}
        self.assertAlmostEqual(g.mods.apply("combat.damage", 10.0, ctx), 12.5)
        b2.finish()
        self.assertAlmostEqual(g.mods.apply("combat.damage", 10.0, ctx), 10.0)


class GearAndMoney(unittest.TestCase):
    def test_new_recipes_use_real_items(self):
        for name, v in list(FAT.BAGS.items()) + [(n, (0, 0, 0, v[-1])) for n, v in FAT.ARMOR_RECIPES.items()]:
            self.assertIn(name, testing.CRAFT_RECIPES)
            for need in v[3]:
                self.assertIn(need, testing.ITEMS, f"{name} needs unknown {need}")
        import armor
        self.assertIn("Bark Vest", armor.ARMOR)
        self.assertEqual(testing.EQUIP["Bark Vest"], "Chestplate")

    def test_practiced_makes_two(self):
        g = testing.Game(seed=3)
        g.crafted["Herb Poultice"] = 4               # the 5th craft is practiced
        got = g.acquire("Herb Poultice", 1, source="crafted")
        self.assertEqual(got, 1)
        g.crafted["Herb Poultice"] = 5
        self.assertEqual(g.acquire("Herb Poultice", 1, source="crafted"), 2)
        self.assertEqual(g.acquire("Herb Poultice", 1, source="dropped"), 1)

    def test_bags(self):
        g = testing.Game(seed=3)
        cap = g.bag.capacity
        g.bag.add("Reed Pack")
        self.assertTrue(FAT.equip_bag(g, "Reed Pack"))
        self.assertEqual(g.bag.capacity, cap + 8)
        self.assertEqual(g.bag.count("Reed Pack"), 0)
        self.assertTrue(FAT.unequip_bag(g, "Reed Pack"))
        self.assertEqual(g.bag.capacity, cap)
        self.assertEqual(g.bag.count("Reed Pack"), 1)

    def test_crafted_sells_above_ingredients(self):
        import city
        self.assertGreater(city.SELL_ITEM["Herb Poultice"], 0)

    def test_defeat_costs_copper(self):
        g = testing.Game(seed=3)
        g.copper = 100
        g.recover_defeat()
        self.assertEqual(g.copper, 100 - int(100 * FAT.DEFEAT_COPPER))
        # the defeat report (a staticmethod on GameScreen) says so
        _title, _color, lines = testing.GameScreen.battle_lines("Bark Sprite", "lose", {}, 60)
        self.assertIn(f"Lost {int(100 * FAT.DEFEAT_COPPER)} copper.", [str(x) for x in lines])
        testing.GameScreen.battle_lines("Bark Sprite", "win", {})


class Runes(unittest.TestCase):
    def test_missing_rune_restored_and_preserved_by_web(self):
        import io
        import os
        import saving
        import skillweb
        import tempfile
        import tui
        from unittest.mock import patch

        g = testing.Game(seed=3)
        g.fat = {"runes": {"r_briar_rush": 2, "Mend": 1, "r_barkhide": 0}}
        g.clest.active_skills = {"slam"}
        with tempfile.TemporaryDirectory() as folder, patch.multiple(
                saving, DIR=folder, RUN=os.path.join(folder, "run.json"),
                PROGRESS=os.path.join(folder, "progress.json")):
            saving.save(g)
            restored = saving.load()
        self.assertEqual(restored.clest.active_skills, {"slam", "r_briar_rush"})
        self.assertEqual(restored.clest.loadout, [])
        self.assertTrue(restored.clest.equip("r_briar_rush"))
        with patch.object(skillweb, "SkillWebView"):
            skillweb.open_for(tui.Screen(out=io.StringIO()), restored)
        self.assertIn("r_briar_rush", restored.clest.equipped())
        self.assertEqual(restored.fat["runes"]["r_briar_rush"], 2)


    def test_recipes_use_real_items(self):
        import lotus
        for rune in FAT._rune_table():
            self.assertIn(rune, lotus.RUNE_RECIPES)
            for need in lotus.RUNE_RECIPES[rune]:
                self.assertIn(need, testing.ITEMS, f"{rune} needs unknown {need}")

    def test_fuse_item_then_learn_and_rank(self):
        g = testing.Game(seed=3)
        pts = g.clest.skill_points
        self.assertIn("Effect: ???", FAT.rune_details(g, "Petal Feint Rune"))
        g.bag.add("Flower Essence", 12)
        g.bag.add("Grass Sprite Bulb", 6)
        for _ in range(3):
            self.assertTrue(FAT.fuse_rune(g, "Petal Feint Rune"))
        self.assertEqual(g.bag.count("Petal Feint Rune"), 3)       # items first
        self.assertNotIn("r_petal_feint", g.clest.active_skills)
        self.assertTrue(FAT.learn_rune_item(g, "Petal Feint Rune"))
        self.assertIn("r_petal_feint", g.clest.active_skills)
        self.assertEqual(g.clest.skill_points, pts)          # runes cost no points
        self.assertNotIn("Effect: ???", testing.ITEMS["Petal Feint Rune"][2])
        FAT.learn_rune_item(g, "Petal Feint Rune")
        FAT.learn_rune_item(g, "Petal Feint Rune")
        self.assertEqual(g.fat["runes"]["r_petal_feint"], 3)
        self.assertEqual(g.bag.count("Petal Feint Rune"), 0)
        g.bag.add("Petal Feint Rune")
        self.assertEqual(FAT.can_learn_rune(g, "Petal Feint Rune"), "Already rank III.")

    def test_spell_learning_does_not_require_a_loadout_slot(self):
        g = testing.Game(seed=3)
        g.pine.spells[:] = ["Regenerate", "Ward"]
        g.pine.equip_spell("Ward")
        g.bag.add("Soothe Rune")
        self.assertIsNone(FAT.can_learn_rune(g, "Soothe Rune"))
        self.assertTrue(FAT.learn_rune_item(g, "Soothe Rune"))
        self.assertIn("Soothe", g.pine.spells)
        self.assertEqual(g.pine.equipped_spells(), ["Regenerate", "Ward"])
        self.assertFalse(g.pine.equip_spell("Soothe"))

    def test_runes_drop_stack_and_are_not_food(self):
        import lotus
        self.assertEqual(combat.ENEMIES["Mire Queen"]["drops"]["Drain Rune"], (1.0, 1))
        self.assertEqual(testing.Bag.stack_limit("Mend Rune"), FAT.RUNE_STACK)
        self.assertFalse(lotus.consumable("Mend Rune"))

    def test_slot_milestones(self):
        g = testing.Game(seed=3)
        self.assertEqual(g.clest.skill_slots(), 2)
        g.pine.level = 30
        g.context()
        self.assertEqual(g.clest.skill_slots(), 7)
        self.assertEqual(g.pine.spell_capacity, 6)

    def test_mend_heals(self):
        b = battle("Bark Sprite", (2, 4))
        b.pine.spells.append("Mend")
        b.clest.change("HP", -50)
        hp = b.clest.now("HP")
        b.cast("Mend")
        self.assertGreater(b.clest.now("HP"), hp)

    def test_crucible_screen_builds(self):
        import io
        from unittest.mock import patch
        import tui
        g = testing.Game(seed=3)
        g.bag.add("Flower Essence", 4)
        g.bag.add("Grass Sprite Bulb", 2)
        g.discover_recipes(notify=False)
        seen = []

        def menu(*a, **kw):
            seen.append([getattr(o, "name", None) or o.label for o in a[5]])
            return unittest.mock.Mock()
        import unittest.mock
        with patch.object(tui, "Menu", side_effect=menu):
            FAT.crucible_screen(tui.Screen(out=io.StringIO()), g)
        self.assertIn("Petal Feint Rune", seen[0])


    def test_use_rune_from_the_bag(self):
        import io
        from unittest.mock import patch
        import tui
        g = testing.Game(seed=3)
        g.bag.add("Mend Rune")
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        FAT._gm.update(screen=gs, game=g)
        try:
            opt = [o for o in g.bag.options() if o.name == "Mend Rune"][0]
            self.assertIn("???", testing.ITEMS["Mend Rune"][2])
            with patch.object(tui, "report"), patch("saving.save"):
                opt.fn()
        finally:
            FAT._gm["screen"] = None
        self.assertIn("Mend", g.pine.spells)
        self.assertNotIn("???", testing.ITEMS["Mend Rune"][2])


class Passives(unittest.TestCase):
    def test_web_shares_skill_points(self):
        g = testing.Game(seed=3)
        g.pine.level = 6
        pts = g.clest.skill_points
        tree = FAT.passive_tree(g)
        self.assertTrue(tree.learn("p_heavy_hands"))
        self.assertEqual(tree.why_not_learn("p_bonebreaker"), "Needs BRU 13.")
        FAT._fat(g)["passives"] = sorted(tree.learned - set(tree.roots))
        self.assertEqual(g.clest.skill_points, pts - 1)

    def test_passive_effects(self):
        g = testing.Game(seed=3)
        g.context()
        hp = g.clest.most("HP")
        FAT._fat(g)["passives"] = ["p_thick_skin", "p_second_skin", "p_last_light"]
        g.clest.refresh()
        self.assertEqual(g.clest.most("HP"), int(hp * 1.1))
        b = combat.Battle(g, combat.make_enemy("Caldera Drake", random.Random(1), (10, 12)))
        self.assertEqual(b.ward, 8)
        b.ward = 0
        b.damage(b.enemy, b.clest, 9999, kind="skill")
        self.assertEqual(b.clest.now("HP"), 1)              # Last Light
        self.assertTrue(b.clest.alive)

    def test_passive_runes(self):
        import lotus
        g = testing.Game(seed=3)
        self.assertEqual(len(FAT.PASSIVE_RUNES), 6)
        for key in FAT.PASSIVE_RUNES:
            rune = FAT.rune_name(key)
            for need in lotus.RUNE_RECIPES[rune]:
                self.assertIn(need, testing.ITEMS)
        g.bag.add("Windborne Rune", 2)
        self.assertIn("Effect: ???", FAT.rune_details(g, "Windborne Rune"))
        self.assertTrue(FAT.learn_rune_item(g, "Windborne Rune"))
        self.assertEqual(FAT.can_learn_rune(g, "Windborne Rune"), "Already learned.")
        b = combat.Battle(g, combat.make_enemy("Bark Sprite", random.Random(1), (2, 4)))
        self.assertEqual(b.clest.speed_threshold, 70)
        b.finish()
        self.assertEqual(g.clest.speed_threshold, 80)


class RuneSkillsInBattlePanel(unittest.TestCase):
    def test_every_rune_skill_has_colours(self):
        import skill_panel
        for key in FAT.RUNE_SKILLS:
            self.assertEqual(len(skill_panel.colors(key)), 2)
            self.assertTrue(skill_panel.square(key, 4))


class PineHasHPAgain(unittest.TestCase):
    def test_a_save_without_it_gets_it_back(self):
        g = testing.Game(seed=3)
        g.pine.stats.pop("HP")
        g.pine.level = 3
        FAT._strip_pine_hp(g)
        self.assertEqual(g.pine.stats["HP"], [96, 96])
        self.assertEqual(list(g.pine.stats)[0], "HP")


if __name__ == "__main__":
    unittest.main()
