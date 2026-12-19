"""Critical hits: Clest's base 10% chance and x1.5 damage (COMBAT_DESIGN.md)."""
import unittest
from unittest.mock import Mock

import combat
import game


class CritTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.c = self.g.clest
        self.b = combat.Battle(self.g, combat.make_enemy("Flower Overgrowth", self.g.rng))
        self.b.say = lambda *a, **k: None
        self.b.rng = Mock()
        self.b.rng.randint.return_value = 0

    def test_base_chance_and_no_enemy_crits(self):
        self.assertAlmostEqual(self.c.crit_chance, 0.10)
        self.assertAlmostEqual(self.b.crit_chance(self.c, self.b.enemy), 0.10)
        self.assertAlmostEqual(self.b.crit_chance(self.c, self.b.enemy, 0.70), 0.80)
        self.assertEqual(self.b.crit_chance(self.c, self.b.enemy, 5), 1.0)
        self.assertEqual(self.b.enemy.crit_chance, 0.0)
        self.assertFalse(self.b.crits(self.b.enemy, self.c))
        self.b.rng.random.assert_not_called()

    def test_crit_multiplies_raw_damage_before_defenses(self):
        e = self.b.enemy
        e.defense, e.resistance = 2, 0
        hp = e.now("HP")
        self.assertEqual(self.b.damage(self.c, e, 20, crit=True), 28)   # 20 x 1.5 - 2
        self.assertEqual(hp - e.now("HP"), 28)
        self.assertEqual(self.b.damage(self.c, e, 20), 18)

    def test_attack_rolls_crit_and_says_so(self):
        said = []
        self.b.say = lambda text, *a, **k: said.append(text)
        self.b.hit_chance = lambda a, d: 1.0
        self.b.rng.random.side_effect = [0.0, 0.05]   # hit, then crit (< 10%)
        normal = self.c.atk
        self.b.enemy.defense, self.b.enemy.resistance = 0, 0
        dmg = self.b.seeker_attack()
        self.assertEqual(dmg, int(normal * 1.5))
        self.assertTrue(said[-1].startswith("CRITICAL HIT!"))
        self.b.rng.random.side_effect = [0.0, 0.5]    # hit, no crit
        self.assertEqual(self.b.seeker_attack(), int(normal))
        self.assertTrue(said[-1].startswith("Clest strikes!"))

    def test_crit_chance_mod_hook(self):
        self.g.mods.add("stat.crit_chance", add=0.15)
        self.assertAlmostEqual(self.c.crit_chance, 0.25)


if __name__ == "__main__":
    unittest.main()
