"""Every battle status has a picture and a tag of its own."""
import pathlib
import re
import unittest

import game  # noqa: F401  (installs the battle content)
import status_icons as SI
from statuses import GOOD_STATUSES, STATUSES

ROOT = pathlib.Path(__file__).resolve().parent.parent


class StatusIconTests(unittest.TestCase):
    def test_every_status_in_the_code_has_a_picture(self):
        used = set(STATUSES) | GOOD_STATUSES
        for path in ROOT.rglob("*.py"):
            if not path.name.startswith("test_"):
                used |= set(re.findall(r'statuses\.add\("([^"]+)"', path.read_text("utf-8")))
        self.assertEqual(used - set(SI.ICONS), set())

    def test_window_pictures_exist(self):
        for name in SI.PICTURES:
            self.assertIn(name, SI.ICONS)
            self.assertIsNotNone(SI.picture(name), name)

    def test_pictures_are_five_by_four_and_distinct(self):
        for name, art in SI.SHAPES.items():
            self.assertEqual([len(row) for row in art], [SI.WIDTH] * 4, name)
        looks = {n: v for n, v in SI.ICONS.items() if n != "Counterguard"}
        self.assertEqual(len({v[:2] for v in looks.values()}), len(looks))
        self.assertEqual(len({v[2] for v in looks.values()}), len(looks))

    def test_every_status_gets_a_turn_when_they_do_not_fit(self):
        widths = [6, 6, 7, 6, 8]
        seen, pages = set(), SI.page(widths, 20, 0)[1]
        for i in range(pages):
            shown = SI.page(widths, 20, i * SI.PAGE_TIME)[0]
            seen |= set(range(shown.start, shown.stop))
        self.assertEqual(seen, set(range(5)))


if __name__ == "__main__":
    unittest.main()
