"""The curse words, and what builds say instead (tui/censor.py)."""
import re
import unittest
from unittest.mock import patch

import cutscenes
import tui
from quests import mire_lines, story
from quests.main import QUESTS
from tui import censor
from tui.talk import _typed
from window import spoken


class CensorTests(unittest.TestCase):
    def test_on_in_builds_only_unless_the_flag_says_so(self):
        for flag, built, said in ((None, False, "Shit"), (None, True, "Crap"), (True, False, "Crap"), (False, True, "Shit")):
            with patch.object(censor, "CENSOR", flag), patch.object(tui.core, "BUILT", built):
                self.assertEqual(censor.clean("Shit"), said)

    def test_capitals_endings_and_articles(self):
        with patch.object(censor, "CENSOR", True):
            for written, said in {
                "Shithead. We don't": "Idiot. We don't", "SHITHEAD!": "IDIOT!", "shitheads": "idiots",
                "Shit--": "Crap--", "SHIT": "CRAP", "shitty": "crappy", "bullshit": "bullcrap", "Bullshit.": "Bullcrap.",
                "BULLSHIT": "BULLCRAP", "What a shithead": "What an idiot", "A shithead": "An idiot", "A SHITHEAD": "AN IDIOT",
                "a \u00a5shithead": "an \u00a5idiot", "a shit day": "a crap day", "a bullshit job": "a bullcrap job",
                "Ashitaka": "Ashitaka", "a hat": "a hat",
            }.items():
                self.assertEqual(censor.clean(written), said)

    def test_the_colored_words_of_a_cutscene_stay_colored(self):
        lines = {"boar": (story.OPENING.lines, 1, "Idiot"), "ori": (tui.Conversation(mire_lines.FOUND).lines, 22, "Crap")}
        with patch.object(censor, "CENSOR", True):
            for scene, (said, n, word) in lines.items():
                play = cutscenes.Play(said, "Sword", scene)
                chars = play.timed[n][1]
                self.assertTrue(chars.startswith(word), chars)
                looks = spoken.dressed(scene, n, chars)
                self.assertEqual(looks[:len(word)], [("shake", spoken.COLORS["red"])]*len(word))
                self.assertEqual(looks[len(word)], (None, None))
                play.start(n)
                self.assertEqual(play.when(said[n][1][:4]), 0)

    def test_what_is_written_and_saved_stays(self):
        with patch.object(censor, "CENSOR", True):
            self.assertIn("Shithead", story.OPENING.lines[1][1])
            self.assertEqual("".join(_typed("Shit--")[0]), "Crap--")
            self.assertEqual(tui.wrap("a shithead", 40), ["an idiot"])

    def test_no_cutscene_says_one(self):
        with patch.object(censor, "CENSOR", True):
            for quest in QUESTS:
                for n in cutscenes.SCENES.get(quest.id, {}):
                    for _, chars, *_ in cutscenes.Play(cutscenes.talk(quest, n), "Sword").timed:
                        self.assertIsNone(re.search("shit", chars, re.I))


if __name__ == "__main__":
    unittest.main()
