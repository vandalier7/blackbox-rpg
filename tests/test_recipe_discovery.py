"""Recipes unlock on first acquisition of every material, persist and notify once."""
import io
import json
import tempfile
import unittest
from unittest.mock import Mock, patch
import game
import lotus
import saving
import tui


class RecipeDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.g=game.Game(seed=5)

    def test_rune_discovery_uses_one_of_each_ever_acquired(self):
        g=self.g
        self.assertNotIn("Ward Rune",g.known_recipes)
        g.bag.add("Rock Essence",1)
        self.assertNotIn("Ward Rune",g.known_recipes)
        g.bag.take("Rock Essence",1)
        g.bag.add("Lesser Golem Core",1)
        self.assertIn("Ward Rune",g.known_recipes)
        self.assertEqual(g.pending_recipe_discoveries,["Ward Rune"])
        self.assertEqual(g.recipe_notice("Ward Rune"),
                         "Ward Rune: Recipe Discovered!\nGo to Rune Crucible to Synthesize this item.")
        self.assertFalse(lotus.can_fuse(g,"Ward Rune"))
        g.bag.add("Rock Essence",3)
        self.assertTrue(lotus.can_fuse(g,"Ward Rune"))
        self.assertEqual(g.pending_recipe_discoveries,["Ward Rune"])

    def test_cooking_notifies_once_and_persists(self):
        g=self.g
        self.assertFalse(g.known_recipes)
        g.bag.add("Grass Sprite Bulb",1)
        g.bag.add("Muddle Residue",1)
        self.assertEqual(g.known_recipes,{"Toasted Radish","Mud Cake"})
        scr=tui.Screen(out=io.StringIO());scr.size=Mock(return_value=(80,24))
        gs=game.GameScreen(scr,g)
        with patch.object(tui,"toast") as toast:
            gs.show_recipe_discoveries()
            self.assertEqual(toast.call_count,2)
            self.assertIn("Toasted Radish: Recipe Discovered!",toast.call_args_list[0].args[1])
            gs.show_recipe_discoveries()
            self.assertEqual(toast.call_count,2)
        g.bag.take("Grass Sprite Bulb")
        with tempfile.TemporaryDirectory() as d, patch.multiple(saving,DIR=d,RUN=d+"/run.json",PROGRESS=d+"/progress.json"):
            saving.save(g)
            loaded=saving.load()
            self.assertEqual(loaded.known_recipes,g.known_recipes)
            self.assertFalse(loaded.pending_recipe_discoveries)
            # Old save without discovery fields migrates from ingredient history.
            with open(saving.PROGRESS,encoding="utf-8") as f:data=json.load(f)
            data["game"].pop("known_recipes")
            data["game"].pop("pending_recipe_discoveries")
            with open(saving.PROGRESS,"w",encoding="utf-8") as f:json.dump(data,f)
            migrated=saving.load()
            self.assertEqual(migrated.known_recipes,g.known_recipes)
            self.assertFalse(migrated.pending_recipe_discoveries)


if __name__=="__main__":
    unittest.main()
