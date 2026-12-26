"""Songs load in the background: the game never waits for one."""
import threading
import time
import unittest
from unittest.mock import Mock, patch

import sound


class FakeChannel:
    def __init__(self, index):
        self.busy = False

    def get_busy(self):
        return self.busy

    def play(self, clip, loops=0):
        self.busy = clip

    def stop(self):
        self.busy = False

    def set_volume(self, volume):
        pass


class MusicLoadingTests(unittest.TestCase):
    def setUp(self):
        self.go, self.asked = threading.Event(), []
        self.addCleanup(self.go.set)

        def slow(path):
            self.asked.append((path, threading.current_thread() is threading.main_thread()))
            if path not in sound._cache:
                self.go.wait(5)
                if "broken" in path:
                    raise ValueError("not a song")
                sound._cache[path] = Mock(get_length=lambda: 100)
            return sound._cache[path]
        for p in (patch.object(sound, "_mixer", Mock(Channel=FakeChannel)), patch.object(sound, "_get", slow),
                  patch.dict(sound._cache, clear=True), patch.object(sound, "_muted", False)):
            p.start()
            self.addCleanup(p.stop)
        self.audio = sound.AreaAudio()
        self.audio.rng = Mock(random=lambda: 0)          # every song starts right away

    def finish(self):
        self.go.set()
        for thread in list(self.audio.loading.values()):
            thread.join(5)

    def test_night_does_not_hold_up_the_game(self):
        began = time.monotonic()
        self.audio.update(1, "Lush Expanse", "night.mp3", ["crickets.mp3"])
        self.audio.update(2, "Lush Expanse", "night.mp3", ["crickets.mp3"])
        self.assertLess(time.monotonic() - began, 1)
        self.assertIsNone(self.audio.current_music)
        self.assertEqual(sorted(main for _, main in self.asked), [False, False])   # once each
        self.finish()
        self.audio.update(3, "Lush Expanse", "night.mp3", ["crickets.mp3"])
        self.assertTrue(self.audio.current_music.channel.busy)
        self.assertIn("crickets.mp3", self.audio.ambience)

    def test_a_song_that_is_no_longer_wanted_stays_silent(self):
        self.audio.update(1, "Lush Expanse", "night.mp3", [])
        self.audio.update(2, "Lush Expanse", None, [])
        self.finish()
        self.audio.update(3, "Lush Expanse", None, [])
        self.assertIsNone(self.audio.current_music)

    def test_a_sound_effect_that_is_not_loaded_yet_does_not_wait(self):
        with patch.object(sound, "_ready", True), patch.object(sound, "_loading", set()), \
                patch.object(sound, "LATE", 60):
            began = time.monotonic()
            sound.play("purchase")
            sound.play("purchase")                       # (asked for twice, loaded once)
            self.assertLess(time.monotonic() - began, 1)
            self.assertEqual(len(self.asked), 1)
            self.go.set()
            until = time.monotonic() + 5
            while sound._loading and time.monotonic() < until:
                time.sleep(.005)
            time.sleep(.02)
            sound._cache["purchase"].play.assert_called_once()

    def test_a_sound_effect_that_comes_too_late_stays_silent(self):
        with patch.object(sound, "_ready", True), patch.object(sound, "_loading", set()), \
                patch.object(sound, "LATE", 0):
            sound.play("purchase")
            self.go.set()
            until = time.monotonic() + 5
            while sound._loading and time.monotonic() < until:
                time.sleep(.005)
            time.sleep(.02)
            sound._cache["purchase"].play.assert_not_called()

    def test_attaching_does_not_make_sounds(self):
        with patch.object(sound, "_ready", True), patch.object(sound, "UI_SOUNDS", {}):
            sound.attach(Mock(core=None))
        self.assertEqual(self.asked, [])

    def test_a_broken_file_is_tried_once(self):
        for now in (1, 2):
            self.audio.update(now, "Lush Expanse", None, ["broken.mp3"])
            self.finish()
        self.audio.update(3, "Lush Expanse", None, ["broken.mp3"])
        self.assertEqual(self.audio.ambience, {})
        self.assertEqual([main for _, main in self.asked].count(False), 1)


if __name__ == "__main__":
    unittest.main()
