"""Rock Sprite encounter, drop and existing-world compatibility."""
import random
import unittest
from unittest.mock import Mock

import combat
import game
import lotus
import worldmap


class RockSpriteTests(unittest.TestCase):
    def test_dirt_spawn(self):
        area = Mock(civilized=False)
        for kind in game.PATCH_CONTENT:
            p = worldmap.Patch(kind, 1)
            game.populate(area, p, random.Random(1))
            self.assertEqual("Rock Sprite" in p.enemies, kind == "dirt")
            if kind == "dirt":
                self.assertIn("Muddle Sprite", p.enemies)
                self.assertTrue(0.18 <= p.enemies["Rock Sprite"] <= 0.28)

    def test_existing_world(self):
        g = game.Game(seed=5)
        area = g.world.area
        patches = [p for row in area.grid for p in row if p.kind == "dirt"]
        self.assertTrue(patches)
        for p in patches:
            p.enemies.pop("Rock Sprite", None)
        old = [(dict(p.resources), dict(p.enemies), p.explored) for p in patches]
        world = worldmap.World.restore(game.RULES, game.PATCH_COLORS,
                                       g.world.config(), g.world.progress(),
                                       populate=game.populate)
        restored = game.Game(world=world)
        patches = [p for row in restored.world.area.grid for p in row if p.kind == "dirt"]
        for p, (resources, enemies, explored) in zip(patches, old):
            self.assertEqual(p.resources, resources)
            self.assertEqual(p.explored, explored)
            self.assertEqual({k:v for k,v in p.enemies.items() if k != "Rock Sprite"}, enemies)
            self.assertTrue(0.18 <= p.enemies["Rock Sprite"] <= 0.28)

    def test_drops_and_consumption(self):
        g = game.Game(seed=5)
        enemy = combat.make_enemy("Rock Sprite", g.rng)
        self.assertIn(enemy.level, range(3, 6))
        b = combat.Battle(g, enemy)
        b.rng = Mock()
        b.rng.random.return_value = 0
        b.rng.randint.side_effect = lambda lo, hi: hi
        self.assertEqual(b.roll_drops(), {"Rock Essence": 1, "Lesser Golem Core": 1})
        b.rng.random.return_value = 0.99
        self.assertEqual(b.roll_drops(), {"Rock Essence": 1})
        for name, rarity in (("Rock Essence", "Common"), ("Lesser Golem Core", "Uncommon")):
            self.assertEqual(game.ITEMS[name][:2], ("Material", rarity))
            self.assertTrue(lotus.consumable(name))
            self.assertGreater(lotus.xp_for(g, name, rarity, 0), 0)


if __name__ == "__main__":
    unittest.main()
