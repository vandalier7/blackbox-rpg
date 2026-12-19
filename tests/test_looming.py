"""Into the Looming Forest: crafting a Resin Torch for Wren."""
import unittest
from unittest.mock import patch

import game
import lotus
import story
import tui


def through_honest_living(g):
    g.quests.start("opening", g)
    with patch.object(tui, "sfx"):
        while g.quests["honest_living"].state != "done":
            q = g.quests.active()[0]
            g.quests.skip(q.id, g)
            g.quests.start(q.next, g)
    g.quests.start("looming", g)


def unlock_crafting(g):
    q = g.quests["looming"]
    q.state, q.step = "active", game.CRAFT_QUEST_STEP


class CraftingLockTests(unittest.TestCase):
    def test_locked_until_the_quest_teaches_it(self):
        g = game.Game(seed=7)
        g.bag.add("Wood", 4)
        g.bag.add("Amber Resin", 2)
        self.assertFalse(g.crafting_unlocked())
        self.assertNotIn("Resin Torch", g.known_recipes)   # no toast yet
        self.assertEqual(g.craft("Resin Torch"), 0)
        through_honest_living(g)
        self.assertFalse(g.crafting_unlocked())       # meeting Wren first
        g.pending_recipe_discoveries.clear()
        g.bag.add("Wood", 2)
        g.bag.add("Amber Resin", 1)
        g.city = None
        with patch.object(tui, "sfx"):
            g.world.change_area("Looming Forest")
            g.quests.check(g)                         # met Wren, has materials
        self.assertEqual(g.quests["looming"].step, 2)
        self.assertTrue(g.crafting_unlocked())
        self.assertIn("Resin Torch", g.known_recipes)
        self.assertIn("Resin Torch", g.pending_recipe_discoveries)
        self.assertEqual(g.craft("Resin Torch"), 1)

    def test_unlocked_after_skipping(self):
        g = game.Game(seed=7)
        through_honest_living(g)
        with patch.object(tui, "sfx"):
            g.quests.skip("looming", g)
        self.assertTrue(g.crafting_unlocked())


class CraftingTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=7)
        unlock_crafting(self.g)

    def test_recipe_is_discovered_from_its_materials(self):
        g = self.g
        self.assertEqual(g.can_craft("Resin Torch"), 0)
        g.bag.add("Wood", 4)
        self.assertNotIn("Resin Torch", g.known_recipes)
        g.bag.add("Amber Resin", 1)
        self.assertIn("Resin Torch", g.known_recipes)
        self.assertEqual(g.recipe_notice("Resin Torch"),
                         "Resin Torch: Recipe Discovered!\n"
                         "Go to Camp or Lotus to Craft this item.")
        self.assertEqual(g.can_craft("Resin Torch"), 1)

    def test_craft_uses_ingredients(self):
        g = self.g
        g.bag.add("Wood", 5)
        g.bag.add("Amber Resin", 3)
        self.assertEqual(g.can_craft("Resin Torch"), 2)
        self.assertEqual(g.craft("Resin Torch", 2), 2)
        self.assertEqual(g.bag.count("Resin Torch"), 2)
        self.assertEqual(g.bag.count("Wood"), 1)
        self.assertEqual(g.bag.count("Amber Resin"), 1)
        self.assertEqual(g.crafted, {"Resin Torch": 2})
        self.assertEqual(g.craft("Resin Torch"), 0)      # one wood left

    def test_pine_wont_eat_crafted_things(self):
        self.assertFalse(lotus.consumable("Resin Torch"))
        self.assertTrue(lotus.consumable("Amber Resin"))


class LoomingQuestTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=7, weapon="Hammer")
        through_honest_living(self.g)
        self.q = self.g.quests["looming"]

    def check(self):
        with patch.object(tui, "sfx"):
            return self.g.quests.check(self.g)

    def test_follows_honest_living(self):
        self.assertEqual(next(q for q in story.QUESTS if q.id == "honest_living").next,
                         "looming")
        self.assertEqual(self.q.next, "strangers")
        self.assertEqual(self.q.state, "active")
        self.assertEqual(self.g.main_quest_info()[1].splitlines()[0],
                         "Into the Looming Forest")

    def test_played_through(self):
        g, q = self.g, self.q
        copper = g.copper
        g.city = None
        g.go_to_patch("Lush Expanse", g.world.x, g.world.y)
        self.check()
        self.assertEqual(q.step, 0)                  # not in the forest yet
        g.world.change_area("Looming Forest")
        self.check()
        self.assertEqual(q.step, 1)
        self.assertEqual(g.wren_spot, g.spot)
        self.assertIn("Amber Resin (0/1)", q.now)
        g.bag.add("Wood", 2)
        g.bag.add("Amber Resin", 1)
        self.check()
        self.assertEqual(q.step, 2)
        # walk away from Wren before crafting
        forest = g.world.area
        other = next(c for c in forest.cells() if (forest.name, *c) != g.wren_spot)
        g.go_to_patch(forest.name, *other)
        self.assertEqual(g.craft("Resin Torch"), 1)
        self.check()
        self.assertEqual(q.step, 3)
        self.check()
        self.assertEqual(q.step, 3)                  # Wren isn't here
        g.go_to_patch(*g.wren_spot)
        self.check()
        self.assertEqual(q.state, "done")
        self.assertTrue(g.wren_paid)
        self.assertEqual(g.bag.count("Resin Torch"), 0)
        self.assertEqual(g.copper, copper + story.WREN_PAY)

    def test_skip_matches_playing(self):
        g = self.g
        copper = g.copper
        with patch.object(tui, "sfx"):
            g.quests.skip("looming", g)
        self.assertEqual(self.q.state, "done")
        self.assertTrue(self.q.convo.seen)
        self.assertEqual(g.copper, copper + story.WREN_PAY)
        self.assertTrue(g.wren_paid)
        self.assertEqual(g.crafted, {"Resin Torch": 1})
        self.assertEqual(g.bag.count("Resin Torch"), 0)
        self.assertEqual(g.bag.count("Amber Resin"), 0)
        self.assertIn("Resin Torch", g.known_recipes)
        self.assertIsNone(g.city)
        self.assertEqual(g.spot, g.wren_spot)
        forest = g.world.get("Looming Forest")
        self.assertEqual(g.wren_spot,
                         (forest.name, *forest.entry_from("Lush Expanse")))
        # the next main quest, Strangers on the Road, starts from here
        self.assertEqual(g.main_quest_info()[1], "No active main quest.")

    def test_dialogue_stays_in_world(self):
        """Clest, Pine and Wren never name menus or keys."""
        lines = [t for convo in (story.LOOMING_0, story.LOOMING_1,
                                 story.LOOMING_2, story.LOOMING_3,
                                 story.LOOMING_4)
                 for t in convo if isinstance(t, tuple)]
        for _, text in lines:
            for word in ("Craft", "Forage", "menu", "Inventory", "press"):
                self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
