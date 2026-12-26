"""Underline styles survive rendering, compositing and wrapping."""
import io
import unittest
from unittest.mock import Mock

import tui
from tui import core


class UnderlineTests(unittest.TestCase):
    def test_sgr_and_reset(self):
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(12, 4))
        panel = tui.Panel(scr, 0, 0, 12, 4, border=None)
        panel.write(0, "Under", fg="yellow", underline=True, bold=True)
        panel.write(0, "normal", col=5)
        scr.render()
        self.assertIn("\x1b[0;1;4;38;2;242;200;75mUnder", scr.out.getvalue())
        self.assertIn("\x1b[0mnormal", scr.out.getvalue())

    def test_dim_and_background_inheritance(self):
        src = tui.Layer(0, 0, 2, 1)
        src.put(0, 0, "x", "yellow", tui.INHERIT, underline=True)
        dest = tui.Layer(0, 0, 2, 1)
        dest.fill(bg="blue")
        dest.blit(0, 0, src.grid)
        cell = dest.grid[0][0]
        self.assertEqual(cell[1], ("yellow", "blue", False, True))
        self.assertTrue(core._dim_cell(cell)[1][3])
        scr = tui.Screen(out=io.StringIO())
        scr.add(dest)
        scr.add(src)
        self.assertEqual(scr._compose(2, 1)[0][0][1], ("yellow", "blue", False, True))

    def test_wrapped_detail_and_reports(self):
        rows = tui.DetailLine("A longer line", underline=True).wrap(5)
        self.assertTrue(all(row.underline for row in rows))
        report = tui.ReportLine("Title", heading=True, underline=True)
        self.assertTrue(report.detail.underline)
        self.assertEqual(core._sgr(("white", None, False)), "\x1b[0;38;2;232;232;234m")
