"""Side-quest marks on the map (test build). Run from rpg/:
python -m unittest testcontent.test_quest_marks"""
import unittest

import worldmap
from testcontent import sidequests as S
from testcontent.test_sidequests import fresh


class QuestMarkTests(unittest.TestCase):
    def setUp(self):
        self.g = fresh()
        self.area = self.g.world.get("Looming Forest")

    def test_giver_patch_is_marked_while_waiting(self):
        g = self.g
        g.quests["side_wren"]            # Wren has a fixed spot
        marks, _ = S.map_marks(g, self.area, now=S.FADE_SECONDS / 2)
        spot = S.spot_of(g, "side_wren")
        if spot is None:
            self.skipTest("no wren spot in this setup")
        self.assertEqual(marks[tuple(spot)[1:3]][1], S.MARK_WAITING)

    def test_waiting_dot_fades_and_swaps_color_each_fade_out(self):
        P = S.FADE_SECONDS
        self.assertEqual(S.waiting_color(P * 0.5), S.MARK_WAITING)        # bright gold
        self.assertEqual(S.waiting_color(P * 1.5), S.MARK_WAITING_ALT)    # bright red
        self.assertEqual(S.waiting_color(P * 2.5), S.MARK_WAITING)        # gold again
        dim = S.waiting_color(P * 1.0)                                    # fade-out
        self.assertLess(int(dim[1:3], 16), 0x40)
        self.assertLess(int(dim[3:5], 16), 0x40)

    def test_footer_shows_the_most_recent_side_quest(self):
        g = self.g
        self.assertIsNone(S.footer_section(g))
        g.quests.start("side_wren", g)
        S.note_viewed(g, "side_wren")
        heading, body = S.footer_section(g)
        self.assertEqual(heading, "Side Quest")
        self.assertTrue(body.startswith(g.quests["side_wren"].title))
        S.note_viewed(g, "not_a_side_quest")
        self.assertEqual(S.st(g)["recent"], "side_wren")
        g.quests.finish("side_wren", g)               # nothing active: no part
        self.assertIsNone(S.footer_section(g))

    def test_active_quest_turns_the_mark_cyan(self):
        g = self.g
        spot = S.spot_of(g, "side_wren") or (self.area.name, 1, 1)
        S.st(g)["spots"]["side_wren"] = tuple(spot)
        self.area.patch(*tuple(spot)[1:3]).seen = True
        g.quests.start("side_wren", g)
        marks, _ = S.map_marks(g, self.area)
        self.assertEqual(marks[tuple(spot)[1:3]][1], S.MARK_ACTIVE)

    def test_finished_quest_is_not_marked(self):
        g = self.g
        spot = (self.area.name, 1, 1)
        S.st(g)["spots"]["side_wren"] = spot
        g.quests.finish("side_wren", g)
        marks, _ = S.map_marks(g, self.area)
        self.assertNotIn((1, 1), marks)

    def test_exit_toward_an_area_with_a_quest_is_tinted(self):
        g = self.g
        for name in ("Lush Expanse", "Looming Forest"):
            area = g.world.get(name)
            _, exits = S.map_marks(g, area)
            for (x, y, side), target in area.exits.items():
                has = any(S.SIDE[q.id].get("area") == target and
                          S.quest_state_here(g, q.id)
                          for q in S.side_quests(g.quests))
                self.assertEqual((x, y, side) in exits, has)

    def test_painter_draws_marks_and_tints(self):
        g = self.g
        painter = worldmap.MapPainter(g.world.colors, patch_px=5)
        painter.mark_source = lambda area: ({(1, 1): (1, "#ffd23f")},
                                            {k: "#ffd23f" for k in area.exits})
        area = g.world.get("Looming Forest")
        area.patch(1, 1).seen = True
        img = painter.paint(area, None)
        n, gap = painter.patch_px, painter.gap_px
        px = img.pixels[gap + 1 * painter.step + n // 2][gap + 1 * painter.step + n // 2]
        self.assertEqual(px, worldmap._rgb("#ffd23f"))
        out = painter.with_exit_markers(img, area)
        self.assertEqual(out.width, img.width + 2 * worldmap.EXIT_MARKER_PAD)


if __name__ == "__main__":
    unittest.main()
