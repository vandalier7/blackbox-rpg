"""Conversation view: who sits where, and scrolling."""
import inspect
import io
import unittest
from unittest.mock import Mock, patch

import game
import story
import tui
import tui.talk as talk


class SideTests(unittest.TestCase):
    def test_main_characters_sit_right_when_others_talk(self):
        """In a scene with someone else, Pine sits right (PINE_R)."""
        npcs = {story.KROY, story.MIA, story.TRADER, story.GUILD, story.WREN}
        g = game.Game(seed=7)
        for name, v in vars(story).items():
            if isinstance(v, list):
                lines = v
            elif inspect.isfunction(v) and v.__module__ == "story" \
                    and name != "bet_ending":   # ends after they've left
                try:
                    lines = v(g)
                except Exception:
                    continue
            else:
                continue
            if not isinstance(lines, list):
                continue
            who = {l[0] for l in lines if isinstance(l, tuple)}
            if who & npcs:
                self.assertNotIn(story.PINE, who, name)
        self.assertEqual(story.CLEST.side, "right")


class ScrollTests(unittest.TestCase):
    def test_each_press_scrolls_three_rows_one_at_a_time(self):
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80, 24))
        convo = tui.Conversation([(story.CLEST, f"Line {i}.") for i in range(40)],
                                 seen=True)
        panel = tui.ConversationPanel(scr, convo, 0, 0, 60, 20)
        panel.scroll = 0
        seen = []
        keys = iter(["down", "down", "up", "enter"])
        real = panel.draw_convo

        def draw():
            real()
            seen.append(panel.scroll)
        with patch.object(panel, "draw_convo", side_effect=draw), \
                patch.object(talk, "read_key", side_effect=lambda: next(keys)), \
                patch.object(talk.time, "sleep") as sleep:
            panel.run()
        steps = [s for i, s in enumerate(seen) if i == 0 or s != seen[i - 1]]
        self.assertEqual(steps, [0, 1, 2, 3, 4, 5, 6, 5, 4, 3])
        self.assertEqual(sleep.call_count, 6)        # between rows only

    def test_stops_at_the_ends(self):
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80, 24))
        convo = tui.Conversation([(story.CLEST, "Hi.")], seen=True)
        panel = tui.ConversationPanel(scr, convo, 0, 0, 60, 20)
        keys = iter(["up", "down", "enter"])
        with patch.object(talk, "read_key", side_effect=lambda: next(keys)), \
                patch.object(talk.time, "sleep") as sleep:
            panel.run()
        self.assertEqual(panel.scroll, 0)
        sleep.assert_not_called()


class TypingTests(unittest.TestCase):
    def test_ellipsis_dots_type_twice_as_fast(self):
        chars, waits, fast = talk._typed("Well... fine.")
        self.assertEqual(chars, "Well... fine.")
        dots = [i for i, ch in enumerate(chars) if ch == "."][:3]
        self.assertTrue(all(fast[i] for i in dots))
        for i in dots:
            self.assertAlmostEqual(waits[i], 0.16)     # was 0.32
        last = chars.rindex(".")
        self.assertFalse(fast[last])                   # a lone full stop
        self.assertAlmostEqual(waits[last], 0.32)

    def test_pause_marker_after_an_ellipsis_is_not_sped_up(self):
        chars, waits, fast = talk._typed("Hm...\u00a5 ok")
        self.assertAlmostEqual(waits[4], 0.16 + 0.45)

    def test_two_dots_are_not_an_ellipsis(self):
        chars, waits, fast = talk._typed("Hm.. ok")
        self.assertFalse(any(fast))

    def test_cut_off_detection(self):
        self.assertTrue(talk._cut_off("Since you lost your dagger--"))
        self.assertTrue(talk._cut_off("Wait--\u00a5"))
        self.assertFalse(talk._cut_off("Mine does not-- ...okay."))
        self.assertFalse(talk._cut_off("Fine."))

    def _panel(self, lines):
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80, 24))
        convo = tui.Conversation(lines)
        return tui.ConversationPanel(scr, convo, 0, 0, 60, 20)

    def test_line_ending_in_dashes_moves_on_without_a_key(self):
        panel = self._panel([(story.PINE, "Since you lost--"),
                             (story.CLEST, "I didn't lose it.")])
        with patch.object(talk, "_sfx"):
            t = panel._next_at
            for _ in range(200):                  # type the first line out
                t += 0.05
                panel._type_tick(t)
                if panel.index == 1:
                    break
        self.assertEqual(panel.index, 1)
        self.assertEqual(panel.shown, 0 if panel.typing else panel.shown)

    def test_normal_line_waits_for_a_key(self):
        panel = self._panel([(story.PINE, "Hello."), (story.CLEST, "Hi.")])
        with patch.object(talk, "_sfx"):
            t = panel._next_at
            for _ in range(400):
                t += 0.05
                panel._type_tick(t)
        self.assertEqual(panel.index, 0)

    def test_last_line_ending_in_dashes_does_not_run_off_the_end(self):
        panel = self._panel([(story.PINE, "Wait--")])
        with patch.object(talk, "_sfx"):
            t = panel._next_at
            for _ in range(200):
                t += 0.05
                panel._type_tick(t)
        self.assertEqual(panel.index, 0)
        self.assertFalse(panel.finished)


if __name__ == "__main__":
    unittest.main()
