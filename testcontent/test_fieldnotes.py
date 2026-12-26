import io
import unittest
from unittest.mock import patch
import testing
import tui
from testcontent import fieldnotes as notes
from testcontent.test_sidequests import fresh
from testcontent.test_battleview import screen, text


class FieldNotes(unittest.TestCase):
    def setUp(self):
        self.g = testing.Game(seed=2)
        self.s = tui.Screen(out=io.StringIO())
        self.s.size = lambda: (80, 24)

    def test_journal_and_bag_resizing(self):
        g, s = self.g, self.s
        g.quests.start("opening", g)
        g.met.add("Bark Sprite")
        g.bag.capacity = 1000
        for name in testing.ITEMS:
            g.bag.add(name)
        g.bag.capacity = g.bag.used_slots
        gs = testing.GameScreen(s, g)
        for size in ((80, 24), (120, 40), (166, 42)):
            s.size = lambda: size
            keys = iter(["right", "right", "right", "esc"])
            views = []
            def read():
                views.append(text(s))
                return next(keys)
            with patch("tui.menus.read_key", read):
                gs.journal()
            self.assertIn("Bark Bane", views[2])
            self.assertNotIn("Mire Queen", views[2])
            self.assertIn("Full patches", views[3])
            keys = iter(["left", "esc"])
            with patch("tui.menus.read_key", read):
                gs.inventory()
            self.assertIn("Bag ", views[-1])
            self.assertRegex(views[-1], r"Esc +back")

    def test_completion_excludes_holes(self):
        area = self.g.world.area
        for xy in area.cells():
            area.patch(*xy).explored = 1
        self.assertEqual(notes.progress(area)[0], 100)
        self.g.world.here.explored = .999
        self.assertEqual(notes.progress(area)[0], 99)

    def test_arrival_once_before_save(self):
        g = self.g
        g.go_to_patch("Looming Forest", 1, 1)
        gs = testing.GameScreen(self.s, g)
        start = g.copper
        with patch.object(g.rng, "random", side_effect=[.01, .9]), patch.object(
                g, "save_now") as save, patch.object(tui, "wait"), patch.object(tui, "toast") as toast:
            gs.timed("traveling", 10, then=lambda: setattr(g.world, "x", 2))
            self.assertEqual(g.copper, start + 3)
            toast.assert_called_once()
            save.assert_called_once()

    def test_wren_skip(self):
        g = fresh()
        g.go_to_patch(*g.wren_spot)
        g.quests.start("side_wren", g)
        g.quests.skip("side_wren", g)
        self.assertEqual(g.bag.count("Sweeping Blow Rune"), 1)

    def test_no_double_credit(self):
        scr, b, view = screen(2)
        events = []
        with patch.object(b.game, "event", lambda kind, **kw: events.append(kw.get("enemy"))), patch.object(
                tui, "report"):
            view.victory_card()
            b.game.register_victory("Bark Sprite", b.roll_drops())
        self.assertEqual(events.count("Bark Sprite"), 2)
        view.close()

    def test_yield(self):
        gs = testing.GameScreen(self.s, self.g)
        self.g.cooked["Toasted Radish"] = 4
        self.assertEqual(gs.recipe_info("Toasted Radish")[1].text, "Next batch x2")

