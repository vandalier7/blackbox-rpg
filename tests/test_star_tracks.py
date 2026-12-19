"""Starred monster clues respect 20 percent, Chebyshev radius and defeat."""
import io
import tempfile
import unittest
from unittest.mock import Mock, patch
import game
import combat
import saving
import tui


class TracksTests(unittest.TestCase):
    def setUp(self):
        self.g=game.Game(seed=5)
        self.a=self.g.world.area
        self.center=next(c for c in self.a.cells() if self.a.patch(*c).star)
        self.boss=self.a.patch(*self.center)

    def test_filled_circle_boss_labels(self):
        label = "● Flower Overgrowth ●"
        self.assertEqual(combat.enemy_label("Flower Overgrowth"), label)
        self.assertEqual(combat.enemy_label("Rock Sprite"), "Rock Sprite")
        self.g.world.x, self.g.world.y = self.center
        self.boss.star_known = True
        self.boss.seen = True
        self.g.pine.spells.append("Ward")
        _, rows = game.describe_patch(self.g, self.a, *self.center, styled=True)
        self.assertIn(label, [row.text for row in rows])
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO());scr.size=Mock(return_value=size)
            gs=game.GameScreen(scr,self.g)
            def read():
                composed=scr._compose(*size)
                self.assertTrue(any(label in "".join(c[0] for c in row)
                                    for row in composed))
                return "esc"
            with patch("tui.menus.read_key",side_effect=read):
                gs.hunt()
            battle=combat.Battle(self.g,combat.make_enemy(self.boss.star,self.g.rng))
            bs=combat.BattleScreen(scr,gs,battle)
            composed=scr._compose(*size)
            self.assertTrue(any(label in "".join(c[0] for c in row)
                                for row in composed),size)
            bs.close()

    def test_miniboss_first_and_ward_lock_explained(self):
        self.g.world.x,self.g.world.y=self.center
        self.boss.seen=self.boss.star_known=True
        self.boss.explored=1
        scr=tui.Screen(out=io.StringIO());scr.size=Mock(return_value=(120,40))
        gs=game.GameScreen(scr,self.g)
        for learned in (False, True):
            if learned:
                self.g.pine.spells.append("Ward")
            with patch.object(tui,"Menu") as menu:
                gs.hunt()
            first=menu.call_args.kwargs["options"][0]
            self.assertEqual(first.label,combat.enemy_label(self.boss.star))
            self.assertEqual(first.enabled,learned)
            self.assertEqual(first.fg,"yellow")
            if not learned:
                self.assertIn("<Ward>",first.details)

    def test_miniboss_inset_card_fits_patch(self):
        self.g.world.x,self.g.world.y=self.center
        self.boss.seen=self.boss.star_known=True
        self.boss.explored=1
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO());scr.size=Mock(return_value=size)
            gs=game.GameScreen(scr,self.g)
            panel=gs.patch
            composed=scr._compose(*size)
            rows=["".join(c[0] for c in row[panel.x:panel.x+panel.w])
                  for row in composed[panel.y:panel.y+panel.h]]
            hunt=next(i for i,r in enumerate(rows) if "Hunt" in r)
            self.assertIn("╰",rows[hunt+1][1:-1])
            self.assertTrue(any("╭" in r[1:-1] for r in rows[1:hunt]))
            self.assertTrue(any("Flower" in r and "●" in r for r in rows[1:hunt]))
            self.assertTrue(any("Overgrowth" in r and "●" in r for r in rows[1:hunt]))
            self.assertLessEqual(abs(2*rows[hunt].index("Hunt")+4-panel.w),2)

    def test_radius_threshold_and_defeat(self):
        bx,by=self.center
        found=False
        for x,y in self.a.cells():
            p=self.a.patch(x,y);p.seen=True;p.explored=.199
            self.assertFalse(game.star_tracks(self.a,x,y))
            p.explored=.2
            expected=0<max(abs(bx-x),abs(by-y))<=2
            clues=game.star_tracks(self.a,x,y)
            self.assertEqual(bool(clues),expected)
            if expected:
                found=True
                _,direction,message=clues[0]
                self.assertEqual(direction,("N" if by<y else "S" if by>y else "")+("W" if bx<x else "E" if bx>x else ""))
                self.assertIn("vines",message)
                self.assertIn("Tracks:",game.describe_patch(self.g,self.a,x,y)[1])
                _,details=game.describe_patch(self.g,self.a,x,y,styled=True)
                self.assertTrue(any(isinstance(row,game.TrackArrow) and row.direction==direction for row in details))
                p.seen=False
                self.assertFalse(game.star_tracks(self.a,x,y))
                p.seen=True
        self.assertTrue(found)
        self.boss.star_dead=True
        for c in self.a.cells():
            self.assertFalse(game.star_tracks(self.a,*c))

    def test_eight_pixel_arrow_shapes(self):
        self.assertEqual(game.TRACK_ARROWS["SE"],("001","011","111"))
        self.assertEqual(len(set(game.TRACK_ARROWS.values())),8)
        for direction, shape in game.TRACK_ARROWS.items():
            side=5 if len(direction)==1 else 3
            self.assertEqual(len(shape),side)
            self.assertTrue(all(len(row)==side for row in shape))
            rows=game.TrackArrow(direction).wrap(15)
            self.assertEqual(len(rows),(side+1)//2)
            self.assertTrue(all(len(row.cells)==side for row in rows))
        self.assertEqual(tuple(row[1:4] for row in game.TRACK_ARROWS["W"]),
                         ("001","011","111","011","001"))

    def test_existing_save_and_hud_layout(self):
        bx,by=self.center
        x,y=next(c for c in self.a.cells() if 0<max(abs(c[0]-bx),abs(c[1]-by))<=2)
        self.g.world.x,self.g.world.y=x,y
        p=self.a.patch(x,y);p.seen=True;p.explored=.2
        expected=game.star_tracks(self.a,x,y)
        with tempfile.TemporaryDirectory() as d, patch.multiple(saving,DIR=d,RUN=d+"/run.json",PROGRESS=d+"/progress.json"):
            saving.save(self.g)
            loaded=saving.load()
            self.assertEqual(game.star_tracks(loaded.world.area,x,y),expected)
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO());scr.size=Mock(return_value=size)
            gs=game.GameScreen(scr,self.g)
            composed=scr._compose(*size)
            self.assertTrue(any("Tracks:" in "".join(cell[0] for cell in row) for row in composed),size)


if __name__=="__main__":
    unittest.main()
