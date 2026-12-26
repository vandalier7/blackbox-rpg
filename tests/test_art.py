"""Enemy portraits and weapon pictures from the owner's art packs."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import combat
import game
import icons
import pixelart


def _size(cells):
    return max(len(r) for r in cells), len(cells)


class EnemyPortraits(unittest.TestCase):
    def test_every_mapped_file_exists(self):
        for enemy, art in icons.ENEMY_ART.items():
            path = os.path.join(icons.PORTRAIT_DIR, art + ".png")
            self.assertTrue(os.path.exists(path), f"{enemy}: {art}.png")

    def test_every_base_enemy_has_a_portrait(self):
        for enemy in combat.ENEMIES:
            cells = icons.portrait([enemy, "enemy"])
            self.assertIsNotNone(cells, enemy)
            self.assertNotEqual(icons.portrait_paths(enemy)[-1],
                                icons.portrait_paths(enemy)[0], enemy)

    def test_big_portraits_shrink_to_battle_size(self):
        icons.clear_cache()
        self.assertEqual(_size(icons.portrait("Grass Sprite")), (16, 8))
        self.assertEqual(_size(icons.portrait("Grass Sprite", half=True)), (8, 4))
        # existing 16x16 art is untouched
        self.assertEqual(_size(icons.portrait("clest")), (16, 8))

    def test_lookup_ignores_case(self):
        self.assertIsNotNone(icons.portrait("rock sprite"))


class WeaponPictures(unittest.TestCase):
    def test_every_mapped_file_exists(self):
        for item, art in {**icons.ITEM_ART, **icons.CLASS_ART}.items():
            path = os.path.join(icons.ITEM_DIR, art + ".png")
            self.assertTrue(os.path.exists(path), f"{item}: {art}.png")

    def test_base_weapons_get_pictures(self):
        for item in ("Sword", "Bow", "Dual Blades", "Bandit's Knife"):
            cells = game.GameScreen._item_cells(item)
            self.assertIsNotNone(cells, item)
            self.assertEqual(_size(cells)[1], 8, item)

    def test_colour_art_keeps_its_colours(self):
        img = pixelart.load(os.path.join(icons.ITEM_DIR,
                                         icons.ITEM_ART["Sword"] + ".png"))
        self.assertFalse(icons.is_grey(img))


if __name__ == "__main__":
    unittest.main()
