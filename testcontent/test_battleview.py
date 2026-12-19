"""[TEST] the full-screen battle view (testcontent/battleview.py)."""
import io
import time
import unittest
from unittest.mock import patch

import testing  # noqa: F401  (installs the test content)
import combat
import tui
from testcontent import battleview as BV
from testcontent import squads as SQ


def screen(n=3, size=(138, 44)):
    g = testing.Game(seed=3)
    scr = tui.Screen(out=io.StringIO())
    scr.size = lambda: size
    gs = testing.GameScreen(scr, g)
    group = SQ.make_pack(g, ["Bark Sprite", "Bark Sprite", "Thistle Bee"][:n], (2, 4))
    b = combat.Battle(g, group if n > 1 else group[0])
    return scr, b, combat.BattleScreen(scr, gs, b)


def text(scr):
    w, h = scr.size()
    return "\n".join("".join(c[0] if c else " " for c in row) for row in scr._compose(w, h))


class Layout(unittest.TestCase):
    def test_big_screens_get_the_full_view(self):
        scr, b, s = screen()
        self.assertIsInstance(s, BV.FullScreen)
        self.assertTrue(s.full)
        s.draw()
        out = text(scr)
        for word in ("Party", "Enemies 3/3", "Bark Sprite A", "Bark Sprite B",
                     "Thistle Bee", "Next: ", "HP 100/100"):
            self.assertIn(word, out)
        s.close()

    def test_small_screens_keep_the_old_layout(self):
        scr, b, s = screen(size=(80, 24))
        self.assertFalse(s.full)
        self.assertTrue(hasattr(s, "cols"))
        s.close()

    def test_nobody_overlaps_on_stage(self):
        for n in (1, 2, 3):
            for size in ((138, 44), (100, 30)):
                scr, b, s = screen(n, size)
                boxes = []
                for who in [b.clest, b.pine] + b.enemies:
                    _p, row, col = s._pos(who)
                    boxes.append((row, col))
                    self.assertGreaterEqual(row, 0)
                    self.assertLessEqual(col + s.pr_w, s.stage.iw)
                    self.assertLessEqual(row + s.pr_h, s.stage.ih)
                for i, (r1, c1) in enumerate(boxes):
                    for r2, c2 in boxes[i + 1:]:
                        apart = abs(r1 - r2) >= s.pr_h or abs(c1 - c2) >= s.pr_w
                        self.assertTrue(apart, (n, size, boxes))
                s.close()

    def test_menus_open_in_the_command_box(self):
        scr, b, s = screen()
        b.acting = b.clest
        keys = iter(["enter"])
        with patch.object(tui.menus, "read_key", lambda: next(keys)):
            self.assertEqual(s.seeker_menu(), combat.ATTACK)
        self.assertEqual(s._cmd_layout(6)(138, 44), s.geom(138, 44)["cmd"])
        s.close()


class HitsFly(unittest.TestCase):
    def test_shot_travels_then_goes_away(self):
        scr, b, s = screen(2)
        frames = []
        with patch.object(time, "sleep", lambda t: frames.append(len(scr.layers))):
            s.shoot(b.enemies[1], b.clest)
        self.assertGreaterEqual(len(frames), BV.SHOT_FRAMES)
        self.assertEqual(len(scr.layers), frames[0] - 1)    # the layer is gone
        s.close()

    def test_path_goes_from_one_to_the_other(self):
        path = BV.FullScreen._path((10, 5), (40, 20))
        self.assertEqual(path[0], (10, 11))
        self.assertEqual(path[-1], (40, 40))

    def test_impact_still_lands_the_hit(self):
        scr, b, s = screen(2)
        b.acting = b.enemies[0]
        with patch.object(time, "sleep"):
            s.impact(b.clest)
        self.assertIs(s._hit, b.clest)
        s.close()


class OneVictory(unittest.TestCase):
    def test_loot_shows_on_the_battlefield_and_not_again(self):
        scr, b, s = screen(2)
        for e in b.enemies:
            e.stats["HP"][0] = 0
        shown = []
        import tui.popups as P
        orig = P._ReportPanel.__init__

        def init(panel, screen_, lines, title, *a, **kw):
            shown.append(title)
            return orig(panel, screen_, lines, title, *a, **kw)
        with patch.object(P._ReportPanel, "__init__", init), \
                patch.object(tui.menus, "read_key", lambda: "enter"), \
                patch("tui.popups.read_key", lambda *a, **k: "enter"), \
                patch.object(time, "sleep"), patch.object(s, "say"):
            s.check_result()
            drops = b.roll_drops()                     # what GameScreen.fight asks for
            title, color, lines = s.gs.battle_lines("Bark Sprite", "win", drops)
            tui.report(scr, lines, title=title)        # the menu's card: skipped
        self.assertEqual(b.result, "win")
        self.assertEqual(shown, ["Victory"])
        s.close()


if __name__ == "__main__":
    unittest.main()
