"""[TEST] the Help screen's articles (testcontent/helpdocs.py)."""
import unittest

import testing
import help_screen as H
from testcontent import helpdocs as D


class Help(unittest.TestCase):
    def test_every_entry_has_an_article_that_fits(self):
        for e in H.ENTRIES:
            self.assertTrue(e.body, e.name)
            import tui
            self.assertLessEqual(len(tui.wrap(e.body, 52)), 18, e.name)

    def test_names_unique_and_searchable(self):
        names = [e.name for e in H.ENTRIES]
        self.assertEqual(len(names), len(set(names)))
        g = testing.Game(seed=3)
        g.quests.start("opening", g)
        for e in H.search(g, ""):
            self.assertTrue(e.known(g))
        self.assertIn("Controls", [e.name for e in H.search(g, "cont")])


if __name__ == "__main__":
    unittest.main()
