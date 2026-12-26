"""Clest looks different with every class of weapon (window/wield.py)."""
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

import icons
import tui
from items import weapons
from window import app, wield


class Wield(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.window = app.Window((1280, 800))
        cls.before, tui.core.backend = tui.core.backend, cls.window
        cls.addClassCleanup(lambda: setattr(tui.core, "backend", cls.before))
        cls.cells = icons.portrait(["clest"])
        cls.picture = cls.window.painter.picture(cls.cells, 1)[0]

    def tearDown(self):
        wield.game = None

    def look(self, name):
        return pygame.image.tobytes(wield.dressed(name, self.picture), "RGBA")

    def test_every_class_has_a_look_of_its_own(self):
        self.assertEqual({weapon.cls for weapon in weapons.WEAPONS.values()}, set(wield.LOOKS))
        self.assertEqual(len({self.look(name) for name in wield.LOOKS}), len(wield.LOOKS))

    def test_all_of_a_class_look_the_same(self):
        for name, weapon in weapons.WEAPONS.items():
            self.assertEqual(self.look(name), self.look(weapon.cls), name)

    def test_a_window_has_her_new_picture_and_a_terminal_the_old_one(self):
        def solid(cells):
            return pygame.image.tobytes(self.window.painter.picture(cells, 1)[0], "RGBA")
        tui.core.backend = None
        self.assertNotEqual(solid(icons.portrait(["clest"])), solid(self.cells))
        tui.core.backend = self.window
        self.assertIs(icons.portrait(["clest"]), self.cells)
        self.assertEqual(wield.body("Barehanded", self.picture).get_at((11, 11)), self.picture.get_at((11, 11)))

    def test_nothing_is_cut_off_and_nothing_hides_her_eyes(self):
        for name in wield.LOOKS:
            s = wield.dressed(name, self.picture)
            self.assertFalse(any(s.get_at((x, y)).a for y in range(s.get_height()) for x in (0, s.get_width()-1)), name)
            self.assertLessEqual({tuple(s.get_at((x, 0))) for x in range(s.get_width()) if s.get_at((x, 0)).a},
                                 {(*wield.INK, 255)}, name)          # (its outline at most)
            for x in (5, 6, 7, 11, 12):
                for y in (6, 7, 8):
                    self.assertEqual(s.get_at((x+wield.SIDE, y+wield.TOP)), self.picture.get_at((x, y)), name)

    def test_what_she_equips_is_drawn_and_only_on_her(self):
        import game
        wield.game = g = game.Game(seed=5)
        painter = self.window.painter
        seen = set()
        for name in ("Greatsword", "Bow", None):
            g.equipment["Clest"]["Weapon"] = name
            big, _, side, top = painter.with_weapon(self.cells, 2)
            self.assertEqual(big.get_size(), (32 + 2*side, 32 + top))
            seen.add(pygame.image.tobytes(big, "RGBA"))
        self.assertEqual(len(seen), 3)
        self.assertEqual(painter.with_weapon(icons.portrait(["pine"]), 2)[2:], (0, 0))
        half = painter.with_weapon(icons.portrait(["clest"], True), 1)
        self.assertEqual(half[0].get_size(), (8 + 2*half[2], 8 + half[3]))

    def test_she_carries_it_with_both_hands_free_or_leaves_it(self):
        import game
        from window import moves
        wield.game = g = game.Game(seed=5)

        def looks(how):
            return pygame.image.tobytes(self.window.painter.with_weapon(self.cells, 2, how=how)[0], "RGBA")
        bare, seen = set(), set()
        for name in wield.LOOKS:
            g.equipment["Clest"]["Weapon"] = None if name == "Barehanded" else name
            bare.add(looks("bare"))
            seen.add(looks("rest"))
            if name != "Barehanded":
                self.assertNotEqual(looks("rest"), looks(None), name)
                s = wield.dressed(name, self.picture, shape=moves.rest(name)[1])
                self.assertFalse(any(s.get_at((x, y)).a for y in range(s.get_height()) for x in (0, s.get_width()-1)), name)
        self.assertEqual((len(bare), len(seen)), (1, len(wield.LOOKS)))

    def wear(self, name):
        wield.game.equipment["Clest"]["Headgear"] = name

    def test_headgear_shows_and_other_armor_never(self):
        import game
        import enchanting
        from items.armor import ARMOR
        from window import attacks, hats, poses
        painter = self.window.painter
        wield.game = g = game.Game(seed=5)

        def seen(cells=self.cells):
            return [pygame.image.tobytes(s, "RGBA") for s in (
                painter.picture(cells, 1)[0], painter.with_weapon(cells, 2)[0], painter.with_weapon(cells, 2, how="rest")[0],
                *(attacks.body(who) for who in ("stand", "low", "dip", "back", "back_hand", 2)),
                attacks.scaled("rest", None, "Sword", 2), attacks.posed(attacks.sword_cut, "Sword")[0])] + [
                str(poses.figure(attacks.sword_cut)[0])]
        without = seen()
        for slot in ("Chestplate", "Leg Plates", "Boots"):
            g.equipment["Clest"][slot] = next(n for n, a in ARMOR.items() if a.slot == slot)
        self.assertEqual(seen(), without)
        looks = {}
        for name in [n for n, a in ARMOR.items() if a.slot == "Headgear"]:
            self.wear(name)
            looks.setdefault(hats.worn(), []).append(seen())
            for a, b in zip(looks[hats.worn()][-1], without):
                self.assertNotEqual(a, b, name)
            self.assertEqual(seen(icons.portrait(["clest"])), seen())            # (a kept picture and a new one)
            self.assertEqual(painter.hers(self.cells), (wield.held(), 1))
        self.assertEqual(set(looks), set(hats.LOOKS.values()))
        self.assertTrue(all(one == same[0] for same in looks.values() for one in same))
        self.wear(enchanting.make(g, "Iron Helm", "Common", [None]))
        self.assertEqual(hats.worn(), "iron_helm")
        self.wear(None)
        self.assertEqual(seen(), without)

    def test_headgear_is_off_in_the_lotus_and_leaves_her_face_alone(self):
        import game
        from window import attacks, hats
        wield.game = game.Game(seed=5)
        painter = self.window.painter
        bare = attacks.picture("stand")
        faces = {who: attacks.picture(who) for who in ("stand", "low", "dip", "back", "back_hand")}
        for name in ("Leather Cap", "Chain Coif", "Iron Helm"):
            self.wear(name)
            with hats.off():
                self.assertIs(attacks.picture("stand"), bare)
                self.assertEqual(pygame.image.tobytes(painter.picture(self.cells, 1)[0], "RGBA"),
                                 pygame.image.tobytes(self.picture, "RGBA"))
            self.assertTrue(hats.worn())
            for who, face in faces.items():  # (from her eyes down)
                s, top = attacks.picture(who), 8 if who in ("low", "dip") else 6
                self.assertEqual(s.get_size(), face.get_size())
                self.assertTrue(all(s.get_at((x, y)) == face.get_at((x, y)) for y in range(top, 16) for x in range(s.get_width())), (name, who))

    def test_a_terminal_shows_no_headgear(self):
        import game
        wield.game = game.Game(seed=5)
        self.addCleanup(lambda: setattr(tui.core, "backend", self.window))
        tui.core.backend = None
        before = icons.portrait(["clest"])
        self.wear("Iron Helm")
        self.assertIs(icons.portrait(["clest"]), before)


if __name__ == "__main__":
    unittest.main()
