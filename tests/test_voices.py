"""The voices of conversations: what is planned, and what is played."""
import io
import json
import os
import random
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import cutscenes
import sound
import tui
import voices
from quests import mire_lines, side, story
from tui.talk import _typed, timeline


def planned(text):
    chars, waits, fast = _typed(text)
    times, end = timeline(waits, fast, 45)
    return voices.plan(chars, times, end, random.Random(1)), times, end


class PlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sound._mixer:
            sound._mixer.init(44100, -16, 2, 512)

    def test_every_line_of_the_game_can_be_said(self):
        lines = [line for module in (story, side, mire_lines) for value in vars(module).values()
                 for line in (value.lines if isinstance(value, tui.Conversation) else value if isinstance(value, list) else ())
                 if isinstance(line, tuple) and len(line) == 2 and isinstance(line[0], tui.Speaker) and isinstance(line[1], str)]
        self.assertGreater(len(lines), 50)
        for _, text in lines:
            said, _, end = planned(text)
            self.assertTrue(said or not voices.WORD.search(text), text)
            for a, b in zip(said, said[1:]):
                self.assertGreaterEqual(b.at - a.at, voices.PACE - .001, text)
                self.assertLessEqual(a.at + a.room, b.at + .001, text)
            if said:
                self.assertLess(said[-1].at, end + voices.SPILL, text)

    def test_moods_and_endings(self):
        end = lambda text: (planned(text)[0][-1].kind, planned(text)[0][-1].mood)
        self.assertEqual(end("We camp here."), ("fall", "calm"))
        self.assertEqual(end("Cook what?"), ("rise", "calm"))
        self.assertEqual(end("Give it back!"), ("fall", "loud"))
        self.assertEqual(end("...In a boar."), ("fall", "quiet"))
        self.assertEqual(end("Since you lost your knife--")[0], "quick")    # cut off

    def test_in_the_cutscene_every_word_starts_and_ends(self):
        for speaker, text in story.OPENING.lines:
            if not speaker.name:
                continue
            chars, waits, fast = _typed(text)
            times, end = timeline(waits, fast, 45)
            said = voices.plan_words(chars, times, end, random.Random(2))
            found = list(voices.WORD.finditer(chars))
            self.assertEqual(len(said), len(found), text)
            bank = voices._load(voices.words_of(speaker.name)) if sound._mixer and sound._mixer.get_init() else None
            for word, m in zip(said, found):
                self.assertGreaterEqual(word.at, times[m.start()] - .001, text)
                self.assertLess(word.at - times[m.start()], .5, text)
                if bank:
                    pcm = voices.compose(bank, word, 44100, 2)
                    loud = max(map(abs, pcm))
                    self.assertGreater(loud, 1000)
                    self.assertLess(max(map(abs, pcm[:80])), loud*.1)
                    self.assertLess(max(map(abs, pcm[-80:])), loud*.1)
                    self.assertAlmostEqual(len(pcm)/88200, word.room, delta=.006)

    def test_nothing_to_say(self):
        for text in ("...", "", "?!"):
            self.assertEqual(planned(text)[0], [])

    def test_vowels(self):
        said = lambda word: "".join(v for _, v in voices.syllables(word))
        self.assertEqual([said(w) for w in ("I", "boar", "meadow", "fire", "Mhm", "you")], ["a", "o", "io", "a", "u", "u"])


class PlayTests(unittest.TestCase):
    def setUp(self):
        if not sound._mixer:
            self.skipTest("no pygame")
        was = sound._ready
        sound._mixer.init(44100, -16, 2, 512)
        sound._ready = True
        self.addCleanup(setattr, sound, "_ready", was)
        self.addCleanup(voices.hush)
        on = patch.object(voices, "ON", True)
        on.start()
        self.addCleanup(on.stop)

    def test_everybody_has_a_voice(self):
        names = {s.name for module in (story, side, mire_lines) for s in vars(module).values()
                 if isinstance(s, tui.Speaker) and s.name}
        for name in names:
            self.assertEqual(voices.file_of(name), name.lower().replace(" ", "_"))
        self.assertIsNotNone(voices.file_of("Somebody New"))
        for file in voices._files:
            index = json.loads((voices.DIR/f"{file}.json").read_text())
            for mood in ("calm", "loud", "quiet"):
                for kind in ("quick", "stress", "fall", "rise"):
                    for vowel in "aeiou":
                        self.assertGreaterEqual(len(index[mood][kind][vowel]), 2)

    def test_a_line_plays_and_stops(self):
        chars, waits, fast = _typed("We camp in the meadow tonight. I'll cook.")
        speech = voices.speak("Pine", chars, *timeline(waits, fast, 45))
        until = time.time() + 5
        while speech.channel is None and time.time() < until:
            time.sleep(.01)
        self.assertTrue(speech.channel.get_busy())
        channel = speech.channel
        voices.hush()
        time.sleep(.25)
        self.assertFalse(channel.get_busy())

    def test_switched_off_there_are_only_the_ticks(self):
        with patch.object(voices, "ON", False):
            self.assertIsNone(voices.speak("Pine", "Hello.", [0.]*6, 1.))
            play = cutscenes.Play(story.OPENING.lines, "Dual Blades")
            play.start(1)
            play.speak()
            self.assertIsNone(play.voice)

    def test_an_interrupted_line_never_starts_late(self):
        speech = voices.Speech("pine", [])
        speech.said = planned("Hello there.")[0]
        speech.stop()
        speech.start(voices._load("pine"))
        self.assertIsNone(speech.channel)

    def test_no_take_twice_in_a_row(self):
        bank = {"calm": {"quick": {"a": [voices.array("h", [k, k]) for k in (1, 2)]}}}
        said = [voices.Syllable(n, 1, "a", "quick", "calm", 1) for n in range(12)]
        out = [v for v in voices.string(bank, said, 10, 1, random.Random(3)) if v]
        self.assertTrue(all(a != b for a, b in zip(out[::2], out[2::2])))


class HookTests(unittest.TestCase):
    def test_conversations_talk_and_narration_ticks(self):
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80, 24))
        spoken, handle = [], Mock()
        say = lambda name, *_: (spoken.append(name), handle if name else None)[1]
        with patch.object(tui.core, "on_voice", say), patch.object(tui.core, "on_cast", None), \
                patch.object(tui.talk, "_sfx") as sfx:
            panel = tui.ConversationPanel(scr, tui.Conversation([(story.CLEST, "Hello."), "It rains."]), 0, 0, 60, 20)
            panel._type_tick(time.monotonic()+9)
            self.assertNotIn("talk", [c.args[0] for c in sfx.call_args_list])
            panel._start(1)
            panel._type_tick(time.monotonic()+9)
            self.assertIn("talk", [c.args[0] for c in sfx.call_args_list])
        self.assertEqual(spoken, ["Clest", None])

    def test_the_mouth_moves_with_the_syllables(self):
        play = cutscenes.Play(story.OPENING.lines, "Dual Blades")
        play.start(1)
        first = play.said[1][0]
        self.assertEqual(play.mouth(play.began + first.at + .02), "pine")
        self.assertIsNone(play.mouth(play.began + first.at + first.room - .005))
        play.done = True
        self.assertIsNone(play.mouth(play.began + first.at + .02))


if __name__ == "__main__":
    unittest.main()
