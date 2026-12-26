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
    line = "".join(c[0] if c else " " for c in screen._compose(w, h)[h - 1])
    return " ".join(line.split())          # key caps have padding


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
        self.assertEqual(seen["child"], ("heavy", "> Child"))
        self.assertEqual(seen["parent"], ("round", UI.QUIET_BORDER, "Parent"))
        self.assertIn("Enter choose", seen["hint"])
        self.assertEqual(parent.title, "Parent")              # put back after
        self.assertNotIn("Enter choose", bottom(s))           # hints gone with it

    def test_party_menus_use_plain_markers(self):
        for name in ("Clest", "Pine"):
            screen = scr()
            menu = tui.Menu(screen, 2, 2, 24, 5, [tui.Option("Wait", lambda: -1)],
                            title=name, border="round")
            def read():
                rows = screen._compose(*screen.size())
                visible = ["".join(c[0] if c else " " for c in row) for row in rows]
                self.assertIn("> " + name, visible[2])
                self.assertIn("> Wait", visible[3])
                return "enter"
            with patch.object(M, "read_key", read):
                menu.run()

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
    def test_party_columns_and_compact_layout(self):
        g = testing.Game(seed=3)
        g.pine.spells = ["Regenerate", "Ward"]
        g.pine.spell_loadout = list(g.pine.spells)
        g.quests.start("opening", g)
        for size in ((80, 24), (120, 40), (166, 42)):
            s = scr()
            s.size = lambda: size
            gs = testing.GameScreen(s, g)
            gs.refresh()
            cells = s._compose(*size)
            def panel(p):
                return ["".join(c[0] if c else " " for c in line[p.x:p.x+p.w])
                        for line in cells[p.y:p.y+p.h]]
            clest, pine = map(panel, gs.members)
            for key in ("HP", "SP", "Skills"):
                self.assertTrue(any(key in line for line in clest))
            for key in ("HP", "MP", "XP", "Spells"):
                self.assertTrue(any(key in line for line in pine))
            if size[0] >= 120:
                for left, right in zip(("BRU", "DEX", "VIT"), ("ATK", "DEF", "SPD")):
                    self.assertTrue(any(left in line and right in line for line in clest))
                self.assertEqual(sum("Regenerate" in line or "Ward" in line for line in pine), 2)

    def test_grouped_and_points_called_out(self):
        g = testing.Game(seed=3)
        g.clest.points = 2
        s = scr()
        gs = testing.GameScreen(s, g)
        gs.refresh()
        w, h = s.size()
        text = "\n".join("".join(c[0] if c else " " for c in row) for row in s._compose(w, h))
        for word in ("HP", "SP", "MP", "Build", "Fighting", "Growth", "Spells",
                     "2 points to spend"):
            self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
