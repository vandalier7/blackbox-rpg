import os
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import pygame
    import image_search
except (ImportError, SystemExit):
    pygame = None


@unittest.skipUnless(pygame, "needs pygame")
class ImageSearch(unittest.TestCase):
    def setUp(self):
        pygame.display.init()
        pygame.font.init()
        self.display = pygame.display.set_mode((1280, 760))
        self.place = tempfile.TemporaryDirectory()
        self.root = self.place.name
        for name, color in (("skills/Fire Ball.png", (230, 40, 30)), ("skills/Group Heal.png", (60, 200, 70)),
                            ("items/potion_01a.png", (220, 50, 50)), ("items/potion_01b.png", (60, 90, 230)),
                            ("items/05_Materials/Wood/icons/materials_log.png", (120, 80, 45)),
                            ("portraits/evenBabierLynx.png", (240, 240, 240))):
            self.make(name, color)
        with open(os.path.join(self.root, "broken.png"), "w") as f:
            f.write("no picture")
        with open(os.path.join(self.root, "drawing.ase"), "w") as f:
            f.write("x")
        self.library = image_search.Library(self.root)

    def tearDown(self):
        self.place.cleanup()

    def make(self, name, color):
        path = os.path.join(self.root, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        s = pygame.Surface((16, 16), pygame.SRCALPHA)
        s.fill(color, (2, 2, 12, 12))
        pygame.image.save(s, path)

    def names(self, *a, **k):
        return [p.name for p in self.library.search(*a, **k)[0]]

    def test_names_folders_typos_and_related_words(self):
        self.assertEqual(len(self.names()), 8)
        self.assertEqual(self.names("lynx"), ["evenBabierLynx"])
        self.assertEqual(self.names("wood"), ["materials_log"])
        self.assertEqual(self.names("flame"), ["Fire Ball"])
        self.assertEqual(self.library.search("potoin")[1], ["potion"])
        self.assertEqual(self.names("xyzzyq"), [])
        self.assertEqual(self.names("", "items"), ["potion_01a", "potion_01b", "materials_log"])
        self.assertEqual(self.names("", "items/05_Materials"), ["materials_log"])

    def test_colors(self):
        self.library.read_some(5)
        self.assertEqual(self.names("potion", None, "blue"), ["potion_01b"])
        self.assertEqual(set(self.names("", None, "red")), {"Fire Ball", "potion_01a"})
        self.assertEqual(self.names("", None, "brown"), ["materials_log"])

    def test_new_files_are_found(self):
        self.assertFalse(self.library.scan())
        self.make("skills/New One.png", (0, 0, 0))
        self.assertTrue(self.library.scan())
        self.assertEqual(self.names("new one"), ["New One"])

    def test_window(self):
        s = image_search.Searcher(self.display, self.root)
        got = []
        old, image_search.copy = image_search.copy, lambda text: got.append(text) or True
        try:
            def key(k, mod=0):
                return pygame.event.Event(pygame.KEYDOWN, key=k, mod=mod)
            s.frame([])
            s.frame([pygame.event.Event(pygame.TEXTINPUT, text="fire")])
            s.frame([])
            self.assertEqual([p.name for p in s.found], ["Fire Ball"])
            s.frame([key(pygame.K_RETURN)])
            self.assertTrue(got[0].endswith("Fire Ball.png"))
            s.frame([key(pygame.K_BACKSPACE)])
            self.assertEqual(s.text, "fir")
            s.frame([key(pygame.K_ESCAPE)])
            s.frame([])
            self.assertEqual(len(s.found), 8)
            for k in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT, pygame.K_UP):
                s.frame([key(k)])
            for name in ("broken", "drawing"):
                s.chosen = next(p for p in s.found if p.name == name)
                s.frame([])
            s.frame([pygame.event.Event(pygame.QUIT)])
            self.assertTrue(s.closed)
        finally:
            image_search.copy = old


if __name__ == "__main__":
    unittest.main()
