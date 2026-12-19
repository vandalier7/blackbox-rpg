"""Time-of-day SFX fire once when actions cross their entry boundary."""
import unittest
from unittest.mock import patch

import game
import sound
import tui


class TimeSoundTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)

    def test_dawn_and_night_only(self):
        with patch.object(tui, "sfx") as sfx:
            self.g.clock.set(3 * 3600 + 59 * 60)
            self.g.spend(1)  # 04:00: dawn
            self.g.spend(1)
            self.g.clock.set(16 * 3600 + 59 * 60)
            self.g.spend(1)  # 17:00: dusk (silent)
            self.g.spend(120)  # 19:00: night
            self.g.spend(1)
            self.g.clock.set(23 * 3600 + 59 * 60)
            self.g.spend(1)  # midnight: still night
            self.assertEqual([c.args for c in sfx.call_args_list], [("dawn",), ("night",)])

    def test_skipping_over_dawn_still_plays_sound(self):
        with patch.object(tui, "sfx") as sfx:
            self.g.clock.set(23 * 3600)
            self.g.spend(8 * 60)  # next day, 07:00
            sfx.assert_called_once_with("dawn")

    def test_sound_events_are_mapped(self):
        self.assertEqual(sound.UI_SOUNDS["dawn"], "dawn")
        self.assertEqual(sound.UI_SOUNDS["night"], "night")

    def test_load_sound_uses_current_day_or_night(self):
        for hour, expected in ((0, "night"), (4, "dawn"), (6, "dawn"),
                               (12, "dawn"), (17, "dawn"), (19, "night")):
            with self.subTest(hour=hour), patch.object(tui, "sfx") as sfx:
                self.g.clock.set(hour * 3600)
                self.g.play_load_sound()
                sfx.assert_called_once_with(expected)


if __name__ == "__main__":
    unittest.main()
