import random
import tempfile
import unittest
from unittest.mock import patch, Mock
import combat, game, lotus, saving, worldmap

class HonestLivingTests(unittest.TestCase):
    def setUp(self):
        self.g=game.Game(seed=5)
        self.a=self.g.world.area
        self.lp=next(c for c in self.a.cells() if self.a.patch(*c).lotus)
        self.bp=next(c for c in self.a.cells() if self.a.patch(*c).star)
    def test_exact_blob_and_marker(self):
        x,y=self.lp
        self.assertEqual({c for c in self.a.cells() if self.a.patch(*c).kind=="dirt"},
                         {(x+dx-1,y+dy-1) for dx,dy in self.g.ROCK_PATTERN})
        p=self.a.patch(*self.lp)
        p.seen=False
        for n in (3,5):
            painter=worldmap.MapPainter(game.PATCH_COLORS,patch_px=n)
            img=painter.paint(self.a)
            ox=1+x*(n+1)+n//2;oy=1+y*(n+1)+n//2
            self.assertNotEqual(img.pixels[oy][ox],worldmap._rgb("#ff70bd"))
            p.seen=True
            img=painter.paint(self.a)
            self.assertEqual(img.pixels[oy][ox],worldmap._rgb("#ff70bd"))
            if n==5:
                self.assertEqual(img.pixels[oy-1][ox],worldmap._rgb("#ff70bd"))
            p.seen=False
    def test_quest_progress(self):
        g=self.g;q=g.quests.start("honest_living",g)
        g.city="The City";g.city_visits["guild"]=1;g.quests.check(g);self.assertEqual(q.step,1)
        self.assertTrue(g.accept_commission());self.a.patch(*self.lp).seen=False;g.quests.check(g);self.assertEqual(q.step,2)
        g.city=None;self.a.patch(*self.lp).seen=True;g.quests.check(g);self.assertEqual(q.step,3)
        g.world.x,g.world.y=self.lp
        self.assertTrue(g.claim_lotus());g.quests.check(g);self.assertEqual(q.step,4)
        for n in range(4):
            b=combat.Battle(g,combat.make_enemy("Rock Sprite",g.rng))
            b.rng=Mock();b.rng.random.return_value=.99;b.rng.randint.return_value=1
            drops=b.roll_drops();self.assertEqual(drops["Rock Essence"],1)
            self.assertEqual("Lesser Golem Core" in drops,n==3)
            g.register_victory("Rock Sprite",drops)
        g.quests.check(g);self.assertEqual(q.step,5)
        self.assertTrue(lotus.fuse(g,"Ward Rune",wild=True))
        self.assertFalse(g.sell_to_trader("Ward Rune",10));self.assertFalse(lotus.consumable("Ward Rune"))
        self.assertTrue(g.learn_rune("Ward Rune"));self.assertEqual(g.bag.count("Rock Essence"),1);self.assertEqual(g.bag.count("Ward Rune"),0)
        g.quests.check(g)
        boss=self.a.patch(*self.bp);boss.explored=1;g.discover_star(boss);g.quests.check(g);self.assertEqual(q.step,7)
        g.world.x,g.world.y=self.bp
        b=combat.Battle(g,combat.make_enemy(boss.star,g.rng));self.assertEqual((b.enemy.most("HP"),b.enemy.atk),(120,20))
        g.register_victory(boss.star,b.roll_drops());g.quests.check(g);self.assertEqual(q.step,8)
        self.assertTrue(boss.star_dead);self.assertFalse(g.can_hunt_star(boss))
        g.city="The City";money=g.copper
        self.assertTrue(g.deliver_vine());self.assertFalse(g.deliver_vine());self.assertEqual(g.copper,money+300)
        g.quests.check(g);self.assertEqual(q.state,"done")
        with tempfile.TemporaryDirectory() as d, patch.object(saving,"DIR",d), patch.object(saving,"RUN",d+"/run.json"), patch.object(saving,"PROGRESS",d+"/progress.json"):
            saving.save(g);r=saving.load();self.assertTrue(r.star_defeated());self.assertTrue(r.lotus_claimed());self.assertIn("Ward",r.pine.spells);self.assertEqual(r.rock_quest_kills,4)
    def test_ward_and_defend_order(self):
        g=self.g;g.pine.spells.append("Ward")
        b=combat.Battle(g,combat.make_enemy("Flower Overgrowth",g.rng));b.say=lambda *args:None
        b.rng=Mock();b.rng.randint.return_value=0;b.rng.random.return_value=.95
        b.cast("Ward");self.assertEqual(b.ward,15);self.assertEqual(g.pine.now("MP"),40)
        b.defending=True
        self.assertEqual(b.damage(b.enemy,g.clest,12),0);self.assertEqual(b.ward,3)
        b.cast("Ward");self.assertEqual(b.ward,15)
        b.rng.random.return_value=.2
        self.assertEqual(b.damage(b.enemy,g.clest,25),3);self.assertEqual(b.ward,0)
        b.rng.random.return_value=.7;self.assertEqual(b.damage(b.enemy,g.clest,12),9)
        b.rng.random.return_value=.99;self.assertEqual(b.damage(b.enemy,g.clest,12),0)
        b.defending=False;b.rng.randint.return_value=1
        self.assertEqual(b.damage(b.enemy,g.clest,12),10)
        hp=g.clest.now("HP");b.thorn_action();self.assertEqual(g.clest.now("HP"),hp-2)

    def test_ward_single_hit_messages(self):
        g=self.g;b=combat.Battle(g,combat.make_enemy("Flower Overgrowth",g.rng))
        b.say=Mock();b.impact=Mock();b.hits=Mock(return_value=True)
        b.enemy.atk=12  # controlled damage to exercise full and partial Ward absorption
        b.rng=Mock();b.rng.random.return_value=.5;b.rng.randint.return_value=0
        b.ward=15
        hp=g.clest.now("HP")
        b.enemy_turn()
        b.impact.assert_called_once_with(g.clest)
        b.say.assert_called_once_with("Ward absorbs 12 damage.","defend","cyan")
        self.assertEqual(g.clest.now("HP"),hp)
        b.say.reset_mock();b.impact.reset_mock()
        b.enemy_turn()
        b.impact.assert_called_once_with(g.clest)
        b.say.assert_called_once_with("Ward destroyed!\nClest receives 6 damage.","attack",combat.THEIRS)
        self.assertEqual(g.clest.now("HP"),hp-6)
        b.say.reset_mock();b.impact.reset_mock();b.ward=2
        b.thorn_action()
        b.impact.assert_called_once_with(g.clest)
        b.say.assert_called_once_with("Ward absorbs 2 damage.","defend","cyan")
        self.assertEqual(b.ward,0)
