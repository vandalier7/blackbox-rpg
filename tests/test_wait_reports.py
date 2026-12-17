"""Wait cards and result reports stay readable, bordered and responsive."""
import io
import json
import unittest
from unittest.mock import Mock, patch

import game
import tui
from tui import popups


class WaitReportTests(unittest.TestCase):
    def setUp(self):
        self.scr = tui.Screen(io.StringIO())
        self.scr.size = Mock(return_value=(80, 24))

    @staticmethod
    def rows(panel):
        return ["".join(c[0] for c in r) for r in panel.grid]

    def test_wait_has_border_without_explicit_title(self):
        frames = []
        statuses = []
        def render():
            for p in self.scr.layers:
                frames.append(self.rows(p))
                self.assertEqual(p.border, "round")
        self.scr.render = render
        with patch.object(popups, "_flush_input"), patch.object(popups.time, "sleep"):
            tui.wait(self.scr, "traveling", seconds=0, hold=0,
                     start=.2, until=.5,
                     status=lambda k: statuses.append(k) or f"+{round(k*20)} min")
        self.assertTrue(frames)
        self.assertTrue(all(r[0].startswith("╭") and r[-1].endswith("╯")
                            for r in frames))
        self.assertAlmostEqual(statuses[-1], .5)
        self.assertIn("+10 min", " ".join(frames[-1]))

    def test_embedded_wait_bar_is_framed_and_stable(self):
        p = tui.Panel(self.scr, 0, 0, 34, 6, border=None)
        bar = p.wait_bar(0, "cooking", slots=3, done_text="Done")
        bar.set(.5)
        before = self.rows(p)
        bar.set(1)
        after = self.rows(p)
        self.assertIn("╭", before[0])
        self.assertIn("╯", before[2])
        self.assertEqual(before[0], after[0])
        self.assertEqual(before[2], after[2])
        self.assertIn("Done", after[1])

    def test_report_styles_and_scroll_resize(self):
        lines = tui.report_groups(
            ("Gathered", [tui.ReportLine("Lesser Golem Core", "bright_green", value="+1")]),
            ("Time", [tui.ReportLine("Now", "gray", value="07:09")]))
        self.assertIn("Lesser Golem Core", json.dumps(lines))
        p = popups._ReportPanel(self.scr, lines + [f"Outcome {i}" for i in range(30)],
                                "Exploring", "green", None, None)
        self.assertLessEqual(p.h, 22)
        self.assertGreater(p.max_scroll, 0)
        rows = self.rows(p)
        idx = next(i for i,r in enumerate(rows) if "Lesser Golem Core" in r)
        self.assertEqual(p.grid[idx][rows[idx].index("Lesser Golem Core")][1][0],
                         "bright_green")
        self.assertTrue(rows[idx].rstrip(" │").endswith("+1"))
        p.move_scroll(100)
        self.assertTrue(any("Outcome 29" in row for row in self.rows(p)))
        p.apply_layout(35, 16)
        self.assertLessEqual(p.w, 33)
        self.assertLessEqual(p.h, 14)
        p.move_scroll(100)
        self.assertTrue(any("Outcome 29" in row for row in self.rows(p)))

    def test_timed_popups_center_on_outer_frame(self):
        g = game.Game(seed=5)
        gs = game.GameScreen(self.scr, g)
        g._autosave = None
        gs.refresh = Mock()
        with patch.object(tui, "wait") as wait, patch.object(tui, "report") as report:
            gs.timed("traveling", 20, report=["Arrived."])
        for callback in (wait.call_args.kwargs["place"], report.call_args.kwargs["place"]):
            for c, r in ((80, 24), (133, 39), (166, 42)):
                fx, fy, fw, fh = gs._cols(c, r)["frame"]
                x, y = callback(c, r, 34, 10)
                self.assertEqual((x, y), (fx + (fw - 34) // 2, fy + (fh - 10) // 2))

    def test_game_battle_report_uses_rarity_and_values(self):
        title, color, rows = game.GameScreen.battle_lines(
            "Rock Sprite", "win", {"Lesser Golem Core": 1})
        self.assertEqual((title, color), ("Victory", "green"))
        drop = next(r for r in rows if "Lesser Golem Core" in r)
        self.assertEqual(drop.detail.fg, "bright_green")
        self.assertEqual(drop.detail.value, "+1")


if __name__ == "__main__":
    unittest.main()
