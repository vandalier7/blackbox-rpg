"""Search and input focus for the spoiler-aware handbook."""
import io
import unittest
from unittest.mock import Mock, patch

import game
import help_screen
import tui


class HelpTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.quests.start("opening", self.g)
        self.scr = tui.Screen(out=io.StringIO())
        self.scr.size = Mock(return_value=(80, 24))

    def names(self, query):
        return [e.name for e in help_screen.search(self.g, query)]

    def test_search_word_prefix_and_spoiler_gates(self):
        self.assertEqual(self.names("CAM"), ["Camping", "Building a Camp"])
        self.assertEqual(self.names("bu cam"), ["Building a Camp"])
        self.assertEqual(self.names("ward"), [])
        self.assertEqual(self.names("starred"), [])
        self.assertEqual(self.names("audio"), [])
        self.g.quests["opening"].step = 2
        self.assertIn("Extending a Campfire", self.names("cam"))
        self.g.world.here.explored = .6
        self.assertIn("Camp Vulnerability", self.names("cam"))
        self.g.quests["honest_living"].state = "active"
        self.g.quests["honest_living"].step = 4
        self.assertEqual(self.names("ward"), ["Ward"])
        self.assertTrue(all(entry.body == "" for entry in help_screen.ENTRIES))

    def test_two_focus_modes_and_open_empty_article(self):
        h = help_screen.HelpScreen(self.scr,self.g)
        for c in "cam":
            h.handle(c)
        self.assertEqual(h.focus, "search")
        h.handle("down")
        self.assertEqual(h.index, 0)
        h.handle("enter")
        self.assertEqual(h.focus, "list")
        h.handle("down")
        h.handle("enter")
        self.assertEqual(h.article.name, "Building a Camp")
        self.assertEqual(h.article.body, "")
        h.handle("esc")
        self.assertEqual(h.focus, "search")
        self.assertEqual(h.query, "cam")
        h.handle("backspace")
        self.assertIsNone(h.article)
        self.assertEqual(h.query, "ca")
        h.handle("esc")
        self.assertTrue(h.done)

    def test_popup_layout_and_actual_screen(self):
        for size in ((80,24),(120,40),(166,42)):
            self.scr.size.return_value = size
            h=help_screen.HelpScreen(self.scr,self.g)
            keys=iter(["c","a","m","enter","down","enter","esc","esc"])
            def read():
                key=next(keys)
                if key=="esc" and h.focus=="list":
                    rows=["".join(cell[0] for cell in row)
                          for row in self.scr._compose(*size)]
                    self.assertTrue(any("Building a Camp" in row for row in rows))
                    self.assertTrue(any("Results" in row for row in rows))
                    self.assertTrue(any("Search" in row for row in rows))
                    self.assertEqual(h.reader.title,"Building a Camp")
                return key
            with patch.object(tui,"read_key",side_effect=read):
                h.run()
            self.assertTrue(h.done)

    def test_help_audio_grouped_in_actions(self):
        gs=game.GameScreen(self.scr,self.g)
        for city in (None,"The City"):
            self.g.city=city
            options=gs.menu_options()
            names=[o.label for o in options]
            self.assertEqual(names[-3:],["","Help","Audio"])
            self.assertTrue(options[-2].enabled)
