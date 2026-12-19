"""Pine evaluates danger rather than spending Ward on every enemy."""
import unittest
from unittest.mock import Mock
import combat
import game


class KeeperAITests(unittest.TestCase):
    def setUp(self):
        self.g=game.Game(seed=5)
        self.g.equipment["Clest"]["Weapon"]="Dagger"
        self.g.pine.spells.append("Ward")

    def battle(self,name):
        b=combat.Battle(self.g,combat.make_enemy(name,self.g.rng))
        b.say=Mock()
        b.rng=Mock()
        b.rng.random.return_value=0.999
        return b

    def test_regenerate_is_guaranteed_and_saves_mana_in_easy_battle(self):
        b=self.battle("Grass Sprite")
        b.enemy.stats["HP"][0]=5
        b.keeper_ai()
        self.assertEqual(b.regen,1)
        self.assertEqual(b.ward,0)
        self.assertEqual(b.pine.now("MP"),47)
        b.rng.random.assert_not_called()
        b.clest.stats["HP"][0]=80
        b.keeper_ai()
        self.assertEqual(b.regen,2)
        self.assertEqual(b.pine.now("MP"),44)

    def test_dangerous_boss_prefers_ward(self):
        b=self.battle("Flower Overgrowth")
        b.keeper_ai()
        self.assertEqual(b.ward,15)
        self.assertEqual(b.pine.now("MP"),40)
        self.assertEqual(b.regen,0)
        b.keeper_ai()
        self.assertEqual(b.regen,1)
        self.assertEqual(b.pine.now("MP"),37)

    def test_armor_and_enemy_hp_affect_assessment(self):
        b=self.battle("Rock Sprite")
        before=b.keeper_assess()
        self.g.clest.attrs["VIT"]=100
        self.g.clest.attrs["TEN"]=100
        armored=b.keeper_assess()
        self.assertLess(armored["net_loss"],before["net_loss"])
        self.assertLessEqual(armored["ward_value"],1)
        b.keeper_ai()
        self.assertEqual(b.regen,1)
        self.assertEqual(b.ward,0)
        b.enemy.stats["HP"][0]=1
        self.assertEqual(b.keeper_assess()["rounds"],1)

    def test_immediate_danger_uses_ward_even_when_enemy_almost_dead(self):
        b=self.battle("Flower Overgrowth")
        b.enemy.stats["HP"][0]=1
        b.clest.stats["HP"][0]=20
        b.keeper_ai()
        self.assertEqual(b.ward,15)

    def test_hold_manual_order_and_insufficient_mana(self):
        b=self.battle("Flower Overgrowth")
        b.hold=True
        b.keeper_turn()
        self.assertEqual(b.ward,0)
        self.assertEqual(b.regen,0)
        b.order=("spell","Regenerate")
        b.keeper_turn()
        self.assertEqual(b.regen,1)
        b.hold=False
        b.clest.stats["HP"][0]=60
        b.pine.stats["MP"][0]=4
        b.keeper_turn()
        self.assertEqual(b.regen,2)
        self.assertEqual(b.pine.now("MP"),1)


if __name__=="__main__":
    unittest.main()

