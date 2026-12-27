"""The first menu of the game's own window: each save as a picture; and what
the built game leaves out."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

import game
import saving
import tui
from testcontent import slotmenu
from window import app, hats, land, wield


class Slots(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in (("DIR", folder.name), ("RUN", ""), ("PROGRESS", "")):
            p = patch.object(saving, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.window = app.Window((1280, 800))
        self.addCleanup(setattr, tui.core, "backend", tui.core.backend)
        tui.core.backend = self.window
        self.screen = tui.Screen()
        slotmenu._read.clear()

    def files(self):
        out = {}
        for name in os.listdir(saving.DIR):
            with open(os.path.join(saving.DIR, name), "rb") as f:
                out[name] = f.read()
        return out

    def save(self, slot, change=lambda g: None):
        g = game.Game(seed=5, weapon="Sword")
        change(g)
        saving.select_slot(slot)
        self.assertEqual(saving.save(g), [])
        return g

    def start(self, *keys):
        """start_menu with these keys: what it returns and what was on the cards."""
        seen, keys = [], iter(keys)

        def key(*a, **kw):
            seen.append([item for layer in self.screen.layers if layer.visible and layer.art for item in layer.art])
            self.window._stale = True
            self.window.frame()
            return next(keys)
        with patch.object(tui.menus, "read_key", key):
            return game.start_menu(self.screen), seen

    def test_a_card_shows_what_the_save_holds_and_changes_nothing(self):
        def change(g):
            g.equipment["Clest"].update(Weapon="Bow", Headgear="Iron Helm")
            g.pine.level = 7
            g.clock.set(86400 + 22*3600)
        g = self.save(2, change)
        before = self.files()
        card = slotmenu.card(2)
        self.assertEqual((card["state"], card["patch"], card["place"]), ("saved", g.world.here.kind, g.world.area.name))
        self.assertEqual((card["weapon"], card["hat"], card["lotus"], card["look"]), ("Bow", "iron_helm", 7, "night"))
        self.assertTrue(card["time"].startswith("Day 2 · 22:00"), card["time"])
        self.assertEqual(slotmenu.card(1), {"slot": 1, "state": "empty"})
        self.assertEqual(before, self.files())

    def test_enchanted_and_old_gear_and_cities(self):
        def change(g):
            g.enchanted = {"Staff +1": {"base": "Staff", "slots": []}, "Leather Cap +1": {"base": "Leather Cap", "slots": []}}
            g.equipment["Clest"].update(Weapon="Staff +1", Headgear="Leather Cap +1")
            g.city = "The City"
        self.save(1, change)
        card = slotmenu.card(1)
        self.assertEqual((card["weapon"], card["hat"], card["place"]), ("Spear", "leather_cap", "The City"))
        self.assertTrue(land.knows(card["patch"]))

    def test_every_city_has_a_scenery(self):
        from testcontent import cityhud
        for kind in ("road", *cityhud.BACKDROPS.values()):
            self.assertTrue(land.knows(kind), kind)

    def test_a_broken_save_is_no_crash(self):
        self.save(1)
        with open(saving.PROGRESS, "w") as f:
            f.write("{")
        self.save(3)
        os.remove(saving.RUN)
        self.assertEqual([slotmenu.card(slot)["state"] for slot in saving.SLOTS], ["broken", "empty", "broken"])
        self.assertIsNone(self.start("right", "right", "esc")[0])

    def test_each_card_has_its_own_clest(self):
        self.save(1, lambda g: g.equipment["Clest"].update(Weapon="Bow"))
        self.save(2, lambda g: g.equipment["Clest"].update(Weapon="Hammer", Headgear="Chain Coif"))
        self.window.painter.open()
        slots, seen = self.window.painter.saves, set()
        for slot in (1, 2):
            p = land.Pixels(80, 60)
            slots.clest(p, dict(slotmenu.card(slot), slot=1), 40, 50, 0)
            seen.add(pygame.image.tobytes(p.s, "RGB"))
        self.assertEqual(len(seen), 2)
        self.assertIsNone(wield.game)
        self.assertIsNone(hats.worn())

    def test_the_menu_loads_the_picked_slot(self):
        self.save(2, lambda g: setattr(g, "copper", 77))
        g, seen = self.start("right", "enter", "enter")
        self.assertEqual(g.copper, 77)
        self.assertTrue(all(items[0]["kind"] == "slots" for items in seen))
        self.assertEqual([c["state"] for c in seen[0][0]["cards"]], ["empty", "saved", "empty"])
        self.assertFalse([layer for layer in self.screen.layers if layer.art])        # it is gone afterwards

    def test_going_around_and_quitting(self):
        g, seen = self.start("left", "right", "right", "right", "down", "right", "up", "down", "enter")
        self.assertIsNone(g)
        self.assertEqual([b["label"] for b in seen[0][0]["buttons"]][0::2], ["View cutscenes", "Quit"])
        self.assertTrue(seen[-1][0]["buttons"][2]["picked"])

    def test_a_built_game_has_no_cutscenes_and_no_function_keys(self):
        event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F1, unicode="", mod=0)
        self.assertEqual(app.key_name(event), "f1")
        with patch.object(tui.core, "BUILT", True):
            for i in range(1, 13):
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, f"K_F{i}"), unicode="", mod=0))
            self.window.events()
            self.assertFalse(self.window.key_ready())
            _, seen = self.start("esc")
            self.assertEqual([b["label"] for b in seen[0][0]["buttons"]], ["Quit"])
        _, seen = self.start("esc")
        self.assertEqual(len(seen[0][0]["buttons"]), 3)

    def test_the_loader_makes_its_pictures(self):
        from window.loading import MADE_OF
        self.save(1)
        menu = slotmenu.SlotMenu(self.screen, "Clest & Pine")
        self.addCleanup(menu.close)
        menu.cards = [slotmenu.card(slot) for slot in saving.SLOTS]
        menu.buttons = [(None, "Quit")]
        painter, item = self.window.painter, menu.item(160, 45)
        painter.open()
        self.assertIn("slots", MADE_OF)
        self.assertEqual(len(list(painter.prepare(item, (160, 45)))), 1)
        hash(painter.sign(item, (160, 45)))
        with patch.object(land, "scenery", side_effect=AssertionError("made while drawing")):
            painter.saves.scenery(item["cards"][0])


if __name__ == "__main__":
    unittest.main()
