"""Responsive HUD grouping and alignment regressions."""
import io
import unittest
from unittest.mock import Mock

import game
import tui


class HUDLayoutTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.quests.start("opening", self.g)
        self.screen = tui.Screen(out=io.StringIO())
        self.screen.size = Mock(return_value=(80, 24))
        self.gs = game.GameScreen(self.screen, self.g)

    def rows(self, panel):
        return ["".join(cell[0] for cell in row) for row in panel.grid]

    def test_bounded_and_centered(self):
        for c, r in [(80, 24), (120, 40), (166, 42), (210, 60)]:
            layout = self.gs._cols(c, r)
            x, y, w, h = layout["frame"]
            self.assertLessEqual(w, self.gs.MAX_W)
            self.assertLessEqual(h, self.gs.MAX_H)
            self.assertLessEqual(abs(c - (2*x + w)), 1)
            self.assertLessEqual(abs(r - (2*y + h)), 1)
            boxes = [layout[key] for key in ("actions", "party", "patch", "info")]
            for a, b in zip(boxes, boxes[1:]):
                self.assertEqual(a[0] + a[2] + 1, b[0])
            self.assertEqual(self.gs.action_layout(10)(c, r)[:3], boxes[0][:3])
            self.assertEqual(self.gs._member_box(c, r, 0)[1] +
                             self.gs._member_box(c, r, 0)[3] + 1,
                             self.gs._member_box(c, r, 1)[1])

    def test_centered_labels_and_readable_stats(self):
        for panel, role, stats in [(self.gs.members[0], "Seeker", ("HP", "SP")),
                                   (self.gs.members[1], "Keeper L1", ("HP", "MP"))]:
            content = self.rows(panel)
            self.assertTrue(any(role in row for row in content))
            if role == "Seeker":
                self.assertFalse(any(" L1" in row or "Lv" in row or "Level" in row for row in content))
            for stat in stats:
                self.assertTrue(any(stat in row and "/" in row for row in content))
        p = self.gs.header
        line = self.rows(p)[0]
        self.assertLessEqual(abs(len(line)-len(line.lstrip()) -
                                 (len(line)-len(line.rstrip()))), 1)
        self.gs.info.show("Travel", "Pick a neighboring patch.")
        row = next(row for row in self.rows(self.gs.info) if "Main Quest" in row)
        self.assertLessEqual(abs(row.index("Main Quest") -
                                 (len(row)-row.index("Main Quest")-len("Main Quest"))), 1)

    def test_wide_patch_uses_centered_bounded_measure(self):
        self.screen.size.return_value = (166, 42)
        self.gs.patch.apply_layout(166, 42)
        p = self.gs.patch
        row = next(row for row in self.rows(p) if "Resources" in row)
        self.assertLessEqual(abs(row.index("Resources") -
                                 (len(row)-row.index("Resources")-len("Resources"))), 1)
        self.assertTrue(any("Enemies" in row for row in self.rows(p)))
        self.assertLessEqual(p.bars[0].width, 38)


if __name__ == "__main__":
    unittest.main()
