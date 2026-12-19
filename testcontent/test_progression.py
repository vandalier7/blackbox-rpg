"""Enemy progression after the Looming Forest (test build). Run from rpg/:
python -m unittest testcontent.test_progression"""
import unittest

import humans
import testing
from testcontent import world as W

INTRO = {"Grass Sprite", "Flower Sprite", "Rock Sprite", "Dust Sprite",
         "Bark Sprite", "Thistle Bee", "Flower Overgrowth"}


def pool(area):
    out = set()
    for x, y in area.cells():
        out |= set(area.patch(x, y).enemies)
    return out


class ProgressionTests(unittest.TestCase):
    def test_new_areas_use_their_own_pools(self):
        for seed in range(4):
            g = testing.Game(seed=seed)
            swamp = pool(g.world.get("Mucky Swamp"))
            hill = pool(g.world.get("Charred Hillside"))
            for area, own, regional in (
                    (swamp, {"Mire Toad", "Reed Stalker", "Thicket Lurker", "Spore Puff"}, "Muddle Sprite"),
                    (hill, {"Crag Hawk", "Stone Warden", "Obsidian Crawler"}, "Ember Sprite")):
                self.assertTrue(own <= area, (seed, own - area))
                self.assertIn(regional, area)
                self.assertFalse(area & INTRO, seed)
                others = {e for e in area if not humans.is_human(e)} - own - {regional}
                self.assertFalse(others, seed)

    def test_saved_patches_keep_everything_but_enemies(self):
        g = testing.Game(seed=2)
        area = g.world.get("Mucky Swamp")
        patch = area.patch(*next(c for c in area.cells() if area.patch(*c).kind == "dirt"))
        patch.enemies.update({"Rock Sprite": 0.2, "Dust Sprite": 0.15})
        patch.known_enemies = ["Rock Sprite", "Muddle Sprite"]
        res, explored = dict(patch.resources), patch.explored
        W.retune_world(g.world)
        self.assertNotIn("Rock Sprite", patch.enemies)
        self.assertEqual(patch.known_enemies, ["Muddle Sprite"])
        self.assertEqual((dict(patch.resources), patch.explored), (res, explored))
        rate = patch.enemies["Reed Stalker"]
        W.retune_world(g.world)
        self.assertEqual(patch.enemies["Reed Stalker"], rate)   # stable

    def test_banded_enemies_roll_across_the_band_and_get_tougher(self):
        import random, combat
        r = random.Random(1)
        levels = {combat.make_enemy("Sand Skitter", r, (6, 8)).level for _ in range(60)}
        self.assertEqual(levels, {6, 7, 8})
        lush = combat.make_enemy("Grass Sprite", random.Random(2), None)
        wild = combat.make_enemy("Grass Sprite", random.Random(2), (lush.level, lush.level))
        self.assertGreater(wild.most("HP"), lush.most("HP"))
        self.assertTrue(getattr(wild, "kit", None))            # sprites get skills
        self.assertFalse(getattr(lush, "kit", None))           # but not in the tutorial

    def test_levels(self):
        L = testing.AREA_LEVELS
        self.assertEqual(L["Looming Forest"], (2, 4))
        self.assertEqual(L["Mucky Swamp"], (4, 6))
        self.assertEqual(L["Charred Hillside"], (4, 6))
        self.assertEqual(L["Sunken Fen"], (6, 8))          # two areas out
        self.assertEqual(L["Cinder Caldera"], (9, 11))     # kept: already higher
        self.assertNotIn("Lush Expanse", L)

    def test_each_level_adds_more(self):
        import random, combat
        from unittest.mock import patch
        from testcontent import enemies as EN, fatten as FAT
        lo = combat.ENEMIES["Mire Toad"]["level"][0]
        with patch.object(EN, "BAND_SCALE", {0: (1.0, 1.0)}), \
                patch.object(FAT, "REGULAR_HP", 1.0), patch.object(FAT, "REGULAR_ATK", 1.0):
            base = combat.make_enemy("Mire Toad", random.Random(1), (lo, lo))     # level growth only
            up = combat.make_enemy("Mire Toad", random.Random(1), (lo + 2, lo + 2))
        # base game +2 ATK / +6 HP a level, plus the fatten plan's +3 / +10
        self.assertEqual(up.atk - base.atk, 10)
        self.assertEqual(up.most("HP") - base.most("HP"), 32)


if __name__ == "__main__":
    unittest.main()
