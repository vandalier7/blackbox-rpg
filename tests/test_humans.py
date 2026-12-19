"""Humans (humans.py), villages, and the quest that introduces them."""
import random
import sys
import types
import unittest
from unittest.mock import patch

import combat
import game
import humans
import rules
import story
import tui


def through_looming(g):
    g.quests.start("opening", g)
    with patch.object(tui, "sfx"):
        while g.quests["looming"].state != "done":
            q = g.quests.active()[0]
            g.quests.skip(q.id, g)
            g.quests.start(q.next, g)
    g.quests.start(story.HUMANS_QUEST, g)


class HumanEnemyTests(unittest.TestCase):
    def test_four_humans_one_per_attribute(self):
        roles = {n: combat.ENEMIES[n]["role"] for n in humans.HUMANS}
        self.assertEqual(sorted(roles.values()), ["BRU", "DEX", "TEN", "VIT"])
        for name in humans.HUMANS:
            self.assertTrue(humans.is_human(name))
            for item in combat.ENEMIES[name]["gear"]:
                self.assertIn(item, game.EQUIP, item)
            for item in combat.ENEMIES[name]["drops"]:
                self.assertIn(item, game.ITEMS, item)
        self.assertFalse(humans.is_human("Grass Sprite"))

    def test_spawn_where_listed_never_in_the_tutorial(self):
        g = game.Game(seed=3)
        lush = g.world.get("Lush Expanse")
        forest = g.world.get("Looming Forest")
        for x, y in lush.cells():
            self.assertFalse(any(humans.is_human(e) for e in lush.patch(x, y).enemies))
        wild = [forest.patch(*c) for c in forest.cells()
                if forest.patch(*c).kind != humans.VILLAGE]
        for p in wild:
            self.assertIn("Bandit", p.enemies)
            self.assertLess(p.enemies["Bandit"], 0.1)          # rare

    def test_scale_by_area(self):
        self.assertEqual(humans.levels_for("Charred Hillside"), (3, 5))
        self.assertEqual(humans.levels_for("Somewhere", {"Somewhere": (7, 9)}), (7, 9))
        e = combat.make_enemy("Bandit", random.Random(1), (7, 7))
        self.assertEqual(e.level, 7)
        self.assertGreater(e.atk, combat.ENEMIES["Bandit"]["atk"])

    def test_held_back_until_the_story(self):
        g = game.Game(seed=3)
        forest = g.world.get("Looming Forest")
        p = next(forest.patch(*c) for c in forest.cells()
                 if forest.patch(*c).kind != humans.VILLAGE)
        p.enemies = {"Bandit": 1.0}
        self.assertFalse(g.humans_unlocked())
        ctx = dict(g.context())
        self.assertEqual(rules.encounter_points(p, 120, g.mods, random.Random(1), ctx), [])
        self.assertEqual(rules.interruption_rates(p, g.mods, ctx), {})
        ctx["humans"] = True
        self.assertTrue(rules.encounter_points(p, 120, g.mods, random.Random(1), ctx))
        self.assertIn("Bandit", rules.interruption_rates(p, g.mods, ctx))


class AmbushTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)

    def test_forced_and_no_ambush(self):
        kind, lines = humans.opening(self.g, "Bandit", ambush=True)
        self.assertEqual(kind, "ambush")
        self.assertEqual(lines[0], humans.WARNINGS["Bandit"])
        kind, lines = humans.opening(self.g, "Bandit", ambush=False, text="Help!")
        self.assertIsNone(kind)
        self.assertEqual([t for t, _ in lines], ["Help!"])

    def test_dex_and_knowing_the_patch_help(self):
        g = self.g
        low = humans.dodge_chance(g)
        g.world.here.explored = 1.0
        g.clest.attrs["DEX"] += 10
        high = humans.dodge_chance(g)
        self.assertGreater(high, low)
        self.assertLessEqual(high, humans.AMBUSH["max"])

    def test_ambush_gives_a_free_turn_before_round_one(self):
        g = self.g
        b = combat.Battle(g, combat.make_enemy("Bandit", g.rng, (2, 2)), can_run=False)
        b.opening, b.opening_lines = humans.opening(g, "Bandit", ambush=True)
        b.say = lambda *a, **k: None
        screen = combat.BattleScreen.__new__(combat.BattleScreen)
        screen.b, screen.say, screen.draw = b, b.say, lambda: None
        order = []
        real = b.play_turn

        def play(f, choose=None):
            order.append(f.name)
            b.result = "win"                  # stop after the first turn
            return real(f, lambda: combat.ATTACK)
        b.play_turn = play
        with patch.object(tui, "sfx"), patch.object(combat.time, "sleep"):
            screen.run()
        self.assertEqual(order[0], "Bandit")

    def test_hedge_mage_hexes(self):
        g = self.g
        b = combat.Battle(g, combat.make_enemy("Hedge Mage", g.rng, (2, 2)))
        b.say = lambda *a, **k: None
        b.enemy_turn()
        self.assertTrue(b.statuses.has(g.clest, "Exposed"))


class LootTests(unittest.TestCase):
    def test_coin_and_gear(self):
        g = game.Game(seed=5)
        b = combat.Battle(g, combat.make_enemy("Bandit", g.rng, (3, 3)))
        b.rng = random.Random(0)
        with patch.dict(combat.ENEMIES["Bandit"], gear={"Sword": 1.0}), \
                patch.object(humans, "PRE_ENCHANT_CHANCE", 0.0):
            drops = b.roll_drops()
        self.assertEqual(drops["Sword"], 1)
        coin = drops[humans.COIN]
        self.assertGreaterEqual(coin, 6 + 2 * humans.COIN_PER_LEVEL)
        copper = g.copper
        g.register_victory("Bandit", drops)
        self.assertEqual(g.copper, copper + coin)
        self.assertEqual(g.bag.count("Sword"), 1 + (g.starting_weapon == "Sword"))
        self.assertEqual(g.bag.count(humans.COIN), 0)
        title, _, lines = game.GameScreen.battle_lines("Bandit", "win", drops)
        self.assertEqual(title, "Victory")

    def test_pre_enchanted_through_the_hook(self):
        fake = types.ModuleType("enchanting")
        fake.pre_enchant = lambda g, item, rng, rarity=None: "Enchanted " + item
        with patch.dict(sys.modules, {"enchanting": fake}), \
                patch.object(humans, "PRE_ENCHANT_CHANCE", 1.0):
            self.assertEqual(humans.maybe_enchant(None, "Sword", random.Random(1)),
                             "Enchanted Sword")
        with patch.object(humans, "PRE_ENCHANT_CHANCE", 1.0), \
                patch.dict(sys.modules, {"enchanting": None}):
            self.assertEqual(humans.maybe_enchant(None, "Sword", random.Random(1)), "Sword")


class VillageTests(unittest.TestCase):
    def test_every_base_wild_area_but_the_tutorial_has_one(self):
        g = game.Game(seed=11)
        for name in ("Looming Forest", "Mucky Swamp", "Charred Hillside"):
            g.world.get(name)
            spot = g.village_spot(name)
            self.assertIsNotNone(spot, name)
            area = g.world.get(name)
            p = area.patch(*spot[1:])
            self.assertEqual(p.enemies, {})
            self.assertEqual(p.explored, 1.0)
        self.assertIsNone(g.village_spot("Lush Expanse"))

    def test_camp_always_lit(self):
        g = game.Game(seed=11)
        g.world.get("Looming Forest")
        g.go_to_patch(*g.village_spot("Looming Forest"))
        self.assertTrue(g.at_village())
        self.assertTrue(g.camped)
        self.assertEqual(g.camp_time(), "always lit")
        g.bag.add("Wood", 3)
        self.assertFalse(g.extend_camp(1))
        self.assertEqual(g.bag.count("Wood"), 3)
        self.assertEqual(g.camp_remaining(), game.CAMP_LIFE)
        summary, _ = game.describe_patch(g, g.world.area, g.world.x, g.world.y)
        self.assertIn("Fernhold", summary)

    def test_old_saves_get_a_village(self):
        g = game.Game(seed=11)
        forest = g.world.get("Looming Forest")
        x, y = g.village_spot("Looming Forest")[1:]
        forest.patch(x, y).kind = "trees"                 # as an old save
        self.assertIsNone(g.village_spot("Looming Forest"))
        g.ensure_villages()
        self.assertIsNotNone(g.village_spot("Looming Forest"))


class StrangersQuestTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=7, weapon="Sword")
        through_looming(self.g)
        self.q = self.g.quests[story.HUMANS_QUEST]

    def check(self):
        with patch.object(tui, "sfx"):
            return self.g.quests.check(self.g)

    def test_follows_looming(self):
        self.assertEqual(self.g.quests["looming"].next, story.HUMANS_QUEST)
        self.assertEqual(self.q.state, "active")
        self.assertIn("Fernhold", self.q.now)

    def test_played_through(self):
        g = self.g
        self.assertFalse(g.humans_unlocked())
        g.go_to_patch(*story.fernhold(g))
        self.check()
        self.assertEqual(self.q.step, 1)
        cart = g.cart_spot
        _, vx, vy = story.fernhold(g)
        self.assertLessEqual(max(abs(cart[1] - vx), abs(cart[2] - vy)), 1)
        self.assertIsNone(story.story_fight(g))           # not there yet
        g.go_to_patch(*cart)
        self.check()
        self.assertEqual(self.q.step, story.HUMANS_QUEST_STEP)
        enemy, kw, won = story.story_fight(g)
        self.assertEqual(enemy, "Bandit")
        self.assertTrue(kw["ambush"])
        self.assertFalse(kw["can_run"])
        self.assertFalse(g.humans_unlocked())
        won(g)
        self.check()
        self.assertTrue(g.humans_unlocked())
        self.assertIsNone(story.story_fight(g))
        self.assertEqual(g.bag.count(story.SATCHEL), 1)
        copper = g.copper
        g.go_to_patch(*story.fernhold(g))
        self.check()
        self.assertEqual(self.q.state, "done")
        self.assertEqual(g.copper, copper + story.HOLLIS_PAY)
        self.assertEqual(g.bag.count(story.SATCHEL), 0)

    def test_skip_matches_playing(self):
        g = self.g
        copper = g.copper
        with patch.object(tui, "sfx"):
            g.quests.skip(story.HUMANS_QUEST, g)
        self.assertEqual(self.q.state, "done")
        self.assertTrue(self.q.convo.seen)
        self.assertTrue(g.cart_bandit_beaten and g.satchel_returned)
        self.assertEqual(g.copper, copper + story.HOLLIS_PAY)
        self.assertEqual(g.bag.count(story.SATCHEL), 0)
        self.assertEqual(tuple(g.spot), tuple(story.fernhold(g)))
        self.assertTrue(g.humans_unlocked())
        self.assertEqual(g.main_quest_info()[1], "All current main quests complete.")

    def test_skip_mid_fight_step(self):
        g = self.g
        g.go_to_patch(*story.fernhold(g))
        self.check()
        g.go_to_patch(*g.cart_spot)
        self.check()
        with patch.object(tui, "sfx"):
            g.quests.skip(story.HUMANS_QUEST, g)
        self.assertEqual(self.q.state, "done")
        self.assertTrue(g.satchel_returned)

    def test_screen_starts_the_cart_fight_as_an_ambush(self):
        import io
        from unittest.mock import Mock
        g = self.g
        g.go_to_patch(*story.fernhold(g))
        self.check()
        g.go_to_patch(*g.cart_spot)
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(120, 40))
        gs = game.GameScreen(scr, g)
        seen = []

        def run(bs):
            seen.append((bs.b.enemy.name, bs.b.opening, bs.b.can_run, bs.b.enemy.level))
            bs.b.enemy.change("HP", -999)
            return "win"
        with patch.object(combat.BattleScreen, "run", run), \
                patch.object(combat.BattleScreen, "close", lambda bs: None), \
                patch.object(gs, "play_convo"), patch.object(tui, "report"), \
                patch.object(tui, "toast"), patch.object(tui, "sfx"), \
                patch.object(g, "save_now"):
            gs.check_quests()
        self.assertEqual(seen, [("Bandit", "ambush", False, 2)])
        self.assertTrue(g.cart_bandit_beaten)
        self.assertEqual(self.q.step, story.HUMANS_QUEST_STEP + 1)

    def test_dialogue_stays_in_world(self):
        g = self.g
        texts = []
        for part in (story.STRANGERS_0, story.strangers_1(g), story.STRANGERS_2,
                     story.STRANGERS_3, story.STRANGERS_4):
            for line in part:
                texts.append(line if isinstance(line, str) else line[1])
        for word in ("Explore", "Camp:", "Hunt", "F8", "menu", "(", "Lotus:"):
            self.assertFalse(any(word in t for t in texts), word)


if __name__ == "__main__":
    unittest.main()
