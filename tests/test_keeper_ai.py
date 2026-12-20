"""Pine executes only player-declared commands."""
import unittest
from unittest.mock import Mock
import combat
import game


class KeeperDeclarationTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.pine.spells.append("Ward")
        self.g.pine.equip_spell("Ward")
        self.b = combat.Battle(self.g, combat.make_enemy("Flower Overgrowth", self.g.rng))
        self.b.say = Mock()

    def test_no_order_waits_even_in_danger(self):
        b = self.b
        b.clest.stats["HP"][0] = 10
        b.keeper_turn()
        self.assertEqual(b.ward, 0)
        self.assertEqual(b.regen, 0)
        self.assertEqual(b.pine.now("MP"), 50)

    def test_regenerate_is_six_mp(self):
        b = self.b
        b._pine_declaration = ("spell", "Regenerate", b.clest)
        b.play_turn(b.pine)
        self.assertEqual(b.regen, 1)
        self.assertEqual(b.pine.now("MP"), 44)

    def test_player_can_choose_ward(self):
        b = self.b
        b._pine_declaration = ("spell", "Ward", b.clest)
        b.play_turn(b.pine)
        self.assertEqual(b.ward, 15)
        self.assertEqual(b.pine.now("MP"), 40)

    def test_insufficient_mp_does_not_cast(self):
        b = self.b
        b.pine.stats["MP"][0] = 5
        b._pine_declaration = ("spell", "Regenerate", b.clest)
        b.play_turn(b.pine)
        self.assertEqual(b.regen, 0)
        self.assertEqual(b.pine.now("MP"), 5)

    def test_pine_can_target_himself(self):
        b = self.b
        b._pine_declaration = ("spell", "Regenerate", b.pine)
        b.play_turn(b.pine)
        self.assertEqual(b.pine_regen, 1)
        self.assertEqual(b.regen, 0)
