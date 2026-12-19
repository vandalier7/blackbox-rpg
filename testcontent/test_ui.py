"""[TEST] the UI pass (testcontent/ui.py)."""
import io
import unittest
from unittest.mock import patch

import testing
import tui
from tui import menus as M
from testcontent import ui as UI


def scr():
    s = tui.Screen(out=io.StringIO())
    s.size = lambda: (138, 44)
    return s


def bottom(screen):
    w, h = screen.size()
    return "".join(c[0] if c else " " for c in screen._compose(w, h)[h - 1])


class Focus(unittest.TestCase):
    def test_one_bright_cursor(self):
        s = scr()
        seen = {}

        def inner():
            child = tui.Menu(s, 10, 10, 20, 5, [tui.Option("B", lambda: -1)], title="Child")
            keys = iter(["enter"])

            def rk():
                seen["parent"] = (parent.border, parent.border_color, parent.title)
                seen["child"] = (child.border, child.title)
                seen["hint"] = bottom(s)
                return next(keys)
            with patch.object(M, "read_key", rk):
                child.run()
            return -1

        parent = tui.Menu(s, 2, 2, 20, 6, [tui.Option("A", inner)], title="Parent",
                          border="round", border_color="yellow")
        with patch.object(M, "read_key", lambda: "enter"):
            parent.run()
        self.assertEqual(seen["child"], ("heavy", "▶ Child"))
        self.assertEqual(seen["parent"], ("round", UI.QUIET_BORDER, "Parent"))
        self.assertIn("Enter choose", seen["hint"])
        self.assertEqual(parent.title, "Parent")              # put back after
        self.assertNotIn("Enter choose", bottom(s))           # hints gone with it

    def test_disabled_option_says_why(self):
        s = scr()
        shown = []
        keys = iter(["enter", "down", "enter"])
        menu = tui.Menu(s, 2, 2, 30, 6, [
            tui.Option("Rest", enabled=False, desc="Too dangerous here."),
            tui.Option("Back", lambda: -1)], title="Camp")

        def rk():
            shown.append(bottom(s))
            return next(keys)
        with patch.object(M, "read_key", rk):
            menu.run()
        self.assertTrue(any("Too dangerous here." in line for line in shown))


class PartyCards(unittest.TestCase):
    def test_grouped_and_points_called_out(self):
        g = testing.Game(seed=3)
        g.clest.points = 2
        s = scr()
        gs = testing.GameScreen(s, g)
        gs.refresh()
        w, h = s.size()
        text = "\n".join("".join(c[0] if c else " " for c in row) for row in s._compose(w, h))
        for word in ("Vitals", "Build", "Fighting", "Growth", "Spells",
                     "2 points to spend"):
            self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
