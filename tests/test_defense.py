"""DEF and RES retain precision until the final HP change."""
import io
import unittest
from unittest.mock import Mock, patch
import attributes
import combat
import game
import tui


class DefenseTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.c = self.g.clest
        self.b = combat.Battle(self.g, combat.make_enemy("Flower Overgrowth", self.g.rng))
        self.b.rng = Mock()
        self.b.rng.randint.return_value = 0
        self.b.rng.random.return_value = .7

    def test_attribute_scaling_and_precision(self):
        self.assertEqual(self.c.defense,2)
        self.assertEqual(self.c.resistance,5)
        self.c.attrs.update(VIT=11,TEN=11)
        self.assertAlmostEqual(self.c.defense,2.2)
        self.assertAlmostEqual(self.c.resistance,5.5)
        self.assertEqual(self.b.damage(self.b.enemy,self.c,10.9),8)
        self.b.ward=15.0
        self.assertEqual(self.b.damage(self.b.enemy,self.c,10.9),0)
        self.assertAlmostEqual(self.b.ward,4.1)
        self.assertEqual(self.b.damage(self.b.enemy,self.c,14.4),7)
        self.assertAlmostEqual(self.b.last_absorbed,4.1)

    def test_minimum_perfect_defend_and_fixed_thorns(self):
        self.c.attrs.update(VIT=200,TEN=250)
        self.assertEqual(self.c.resistance,100)
        self.assertEqual(self.b.damage(self.b.enemy,self.c,2),1)
        self.b.defending=True
        self.b.rng.random.return_value=.99
        self.assertEqual(self.b.damage(self.b.enemy,self.c,2),0)
        self.assertEqual(self.b.damage(self.b.enemy,self.c,2,kind="thorns"),2)
        self.b.ward=15
        self.assertEqual(self.b.damage(self.b.enemy,self.c,2),0)

    def test_monster_attack_buff_and_ward(self):
        for name, base in (("Grass Sprite",9),("Flower Sprite",17),
                           ("Rock Sprite",12),("Muddle Sprite",13),
                           ("Flower Overgrowth",20)):
            self.assertEqual(combat.ENEMIES[name]["atk"],base)
        self.g.equipment["Clest"]["Weapon"]="Dual Blades"
        self.assertEqual(self.c.atk,20)
        self.b.ward=15
        self.assertEqual(self.b.damage(self.b.enemy,self.c,self.b.enemy.atk),2)
        self.assertEqual(self.b.ward,0)
        self.assertEqual(self.b.damage(self.b.enemy,self.c,self.b.enemy.atk),17)

    def test_miniboss_defense_and_resistance(self):
        target = self.b.enemy
        target.resistance=20
        self.assertEqual(self.b.damage(self.c,target,11.9),8)
        self.assertEqual(combat.make_enemy("Rock Sprite",self.g.rng).defense,4)

    def test_preview_and_status_show_def_res(self):
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO())
            scr.size=Mock(return_value=size)
            gs=game.GameScreen(scr,self.g)
            def read():
                rows=["".join(cell[0] for cell in row)
                      for row in scr._compose(*size)]
                self.assertTrue(any("DEF" in r for r in rows))
                self.assertTrue(any("RES" in r and "5%" in r for r in rows))
                return "esc"
            with patch("tui.menus.read_key",side_effect=read):
                attributes.spend_screen(scr,self.g)
            with patch.object(tui,"read_key",side_effect=read):
                gs.member_window(self.c,"yellow")


if __name__=="__main__":
    unittest.main()
