"""Clest's and Pine's status screens: two rings of tabs (status_tabs.py)."""
import io
import unittest
from unittest.mock import Mock, patch

import game
import lotus
import tui
from testcontent import fatten

TAB_BAR = 1             # the row under the frame's top edge
SIZES = [(80, 24), (120, 40), (138, 44), (166, 42), (190, 50)]


class StatusTabs(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.save_now = Mock()

    def play(self, who, keys, size=(120, 40), preferred=None):
        """Press the keys; returns what stood on screen before each one."""
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=size)
        gs = game.GameScreen(scr, self.g)
        seen, left = [], iter([*keys, "esc"])

        def read(*_a, **_k):
            seen.append(["".join(c[0] for c in row) for row in scr._compose(*size)])
            return next(left)
        with patch.object(tui, "read_key", read), patch("tui.menus.read_key", read), \
                patch.object(tui.core, "terminal_size", return_value=size):
            gs.member_window(who, "yellow", preferred=preferred)
        return seen

    def test_right_edge_rolls_through_every_tab_and_back(self):
        """Each tab is recognised by something only it shows."""
        # Gear has two columns, Stats three, Skills one (nothing spare), Passives two
        shots = self.play(self.g.clest, ["right"] * 8)
        marks = ["Chestplate"] * 2 + ["Crit Rate"] * 3 + ["Equipped"] + ["Passive runes"] * 2 + ["Chestplate"]
        for i, (shot, mark) in enumerate(zip(shots, marks, strict=True)):
            self.assertIn(mark, "\n".join(shot), i)
        shots = self.play(self.g.pine, ["right"] * 7)
        for i, mark in enumerate(["Bags 0/3", "Vitals", "Vitals", "Vitals", "Equipped",
                                  "Consumed", "Consumed", "Bags 0/3"]):
            self.assertIn(mark, "\n".join(shots[i]), i)

    def test_left_edge_goes_back(self):
        self.assertIn("Passive runes", "\n".join(self.play(self.g.clest, ["left"])[1]))
        self.assertIn("Consumed", "\n".join(self.play(self.g.pine, ["left"])[1]))

    def test_left_and_right_undo_each_other_across_tabs(self):
        for who in (self.g.clest, self.g.pine):
            shots = self.play(who, ["right"] * 8 + ["left"] * 8)
            for a, b in zip(shots[1:9], reversed(shots[8:16])):
                self.assertEqual(a[TAB_BAR], b[TAB_BAR])

    def test_fits_every_size(self):
        self.g.clest.active_skills = set(list(__import__("active_skills").SKILLS))
        fatten._fat(self.g)["passives"] = [k for k in fatten.PASSIVE_NODES if k.startswith("p_")]
        lotus.state(self.g)["consumed"] = {k: 2 for k in list(game.ITEMS)[:60]}
        self.g.buffs["Clest"] = {"Fulfillment": [self.g.clock.now() + 3600] * 2}
        for size in SIZES:
            for who in (self.g.clest, self.g.pine):
                keys = ["up", "right", "up"] * 10
                with self.subTest(size=size, who=who.name):
                    self.assertEqual(len(self.play(who, keys, size)), 31)

    def test_long_list_keeps_the_cursor_in_view(self):
        items = sorted(game.ITEMS)[:60]
        lotus.state(self.g)["consumed"] = {k: 1 for k in items}
        shot = self.play(self.g.pine, ["left", "up"])[-1]
        # "up" from the row level with Bags' first slot wraps to the last item
        self.assertIn(items[-1][:12], "\n".join(row[:88] for row in shot))
        self.assertIn("▲", "\n".join(shot))

    def test_equip_and_unequip_from_gear(self):
        gear = self.g.equipment["Clest"]
        old, new = "Sword", "Axe"
        gear["Weapon"] = old
        self.g.bag.add(new)
        self.play(self.g.clest, ["enter", "enter", "enter"])
        self.assertEqual(gear["Weapon"], new)
        self.assertEqual(self.g.bag.count(old), 1)
        self.play(self.g.clest, ["enter", "down", "enter"])
        self.assertNotIn("Weapon", gear)

    def test_bag_sent_from_the_inventory(self):
        self.g.bag.add("Reed Pack")
        self.play(self.g.pine, ["enter", "enter"], preferred="Reed Pack")
        self.assertEqual(fatten.bags_on(self.g), ["Reed Pack"])


if __name__ == "__main__":
    unittest.main()
