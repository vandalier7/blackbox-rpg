"""The item editor (item_editor.py) and what it saves (items/edits.py)."""
import io
import json
import os
import random
import tempfile
import unittest
from unittest.mock import Mock, patch

import combat
import city
import enchanting
import game
import icons
import item_editor
import lotus
import rules
import saving
import tui
from items import edits
from testcontent import ui

MOSS = {"rarity": "Rare", "desc": "Cold.", "art": "leaf_01a", "sell": 44, "regrow": (6, 30),
        "found": {"trees": (3, 9)}, "drops": {"Bark Sprite": (.5, 2)}}


class Edited(unittest.TestCase):
    """Every test gets its own edits file, and the game back as it was."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "item_edits.json")
        old = patch.object(edits, "PATH", self.path)
        old.start()
        self.addCleanup(old.stop)
        self.kept = dict(edits._edits)
        self.addCleanup(self.put_back)
        edits.problem = ""
        for name in list(edits._edits):
            del edits._edits[name]
            edits._show(name)

    def put_back(self):
        touched = {*edits._edits, *self.kept}
        edits._edits.clear()
        edits._edits.update(self.kept)
        edits.problem = ""
        for name in touched:
            edits._show(name)

    def again(self):
        """What the next start of the game does with the file."""
        names = set(edits._edits)
        edits._edits.clear()
        for name in names:
            edits._show(name)
        edits._edits.update(edits._read())
        for name in edits._edits:
            edits._show(name)


class SavedEditsTests(Edited):
    def test_a_new_material_is_everywhere_the_game_looks(self):
        edits.save({"Moon Moss": MOSS})
        self.again()
        self.assertEqual(game.ITEMS["Moon Moss"], ("Material", "Rare", "Cold."))
        self.assertEqual(game.PATCH_CONTENT["trees"]["resources"]["Moon Moss"], (3, 9))
        self.assertEqual(combat.ENEMIES["Bark Sprite"]["drops"]["Moon Moss"], (.5, 2))
        self.assertEqual(city.SELL_ITEM["Moon Moss"], 44)
        self.assertEqual(icons.ITEM_ART["Moon Moss"], "leaf_01a")
        g = game.Game(seed=5)
        before = g.bag.used_slots
        g.bag.add("Moon Moss", 4)
        self.assertEqual(g.bag.used_slots, before + 1)     # they stack
        self.assertTrue(lotus.consumable("Moon Moss"))
        self.assertTrue(enchanting.pool_for(g, "Moon Moss"))
        area = game.worldmap.World(game.RULES, start="Looming Forest", colors=game.PATCH_COLORS,
                                   seed=3, populate=game.populate).area
        amounts = [p.resources["Moon Moss"] for row in area.grid for p in row if p.kind == "trees"]
        self.assertTrue(amounts and all(3 <= n <= 9 for n in amounts))

    def test_an_edit_keeps_only_what_changed_and_can_be_taken_back(self):
        before = edits.record("Kelp")
        edits.save({"Kelp": {**before, "desc": "Green.", "found": {"pond": (1, 2)}}})
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"materials": {"Kelp": {"desc": "Green.", "found": {"pond": [1, 2]}}}})
        self.assertNotIn("Kelp", game.PATCH_CONTENT["tidepool"]["resources"])
        self.assertIn("Kelp", game.PATCH_CONTENT["pond"]["resources"])
        edits.revert(["Kelp"])
        self.assertEqual(edits.record("Kelp"), before)
        self.assertEqual(edits._live("Kelp"), before)
        self.assertEqual(edits.changed("Kelp"), "")

    def test_every_material_survives_being_shown(self):
        for name in edits.names():
            before = edits._live(name)
            edits._show(name)
            self.assertEqual(edits._live(name), before)

    def test_deleting(self):
        edits.save({"Moon Moss": MOSS})
        edits.delete("Moon Moss", keep=True)     # a save has some
        self.again()
        self.assertIn("Moon Moss", game.ITEMS)
        self.assertNotIn("Moon Moss", game.PATCH_CONTENT["trees"]["resources"])
        self.assertNotIn("Moon Moss", edits.names())
        edits.delete("Moon Moss")
        self.assertNotIn("Moon Moss", game.ITEMS)
        self.assertNotIn("Moon Moss", city.SELL_ITEM)
        with self.assertRaises(ValueError):
            edits.delete("Wood")

    def test_a_broken_file_is_neither_used_nor_written_over(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{ not json")
        self.assertEqual(edits._read(), {})
        self.assertTrue(edits.problem)
        with self.assertRaises(OSError):
            edits.save({"Moon Moss": MOSS})
        self.assertNotIn("Moon Moss", game.ITEMS)
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{ not json")

    def test_saves_made_before_get_the_new_places(self):
        self.addCleanup(saving.select_slot, 1)       # (back to the real folder)
        with tempfile.TemporaryDirectory() as folder, patch.object(saving, "DIR", folder):
            saving.select_slot(1)
            g = game.Game(seed=5)
            g.world.get("Looming Forest")
            saving.save(g)
            edits.save({"Moon Moss": {**MOSS, "found": {"trees": (3, 9), "grass": (1, 4)}}})

            def amounts(loaded):
                return {name: [p.resources.get("Moon Moss") for row in area.grid for p in row
                               if p.kind in ("trees", "grass")] for name, area in loaded.world.areas.items()}
            loaded = saving.load()
            first = amounts(loaded)
            self.assertFalse(any(first["Lush Expanse"]))     # the tutorial keeps its own materials
            self.assertTrue(any(first["Looming Forest"]))
            for area in loaded.world.areas.values():
                for row in area.grid:
                    for p in row:
                        if p.resources.get("Moon Moss"):
                            p.resources["Moon Moss"] = 1     # picked almost clean
            picked = amounts(loaded)
            saving.save(loaded)
            self.assertEqual(amounts(saving.load()), picked)     # and it stays so

    def test_patches_already_made(self):
        area = game.worldmap.World(game.RULES, start="Looming Forest", colors=game.PATCH_COLORS,
                                   seed=3, populate=game.populate).area
        world = Mock(areas={area.name: area})
        trees = [p for row in area.grid for p in row if p.kind == "trees"]
        others = [dict(p.resources) for p in trees]
        edits.save({"Moon Moss": MOSS})
        edits.refresh_world(world)
        rolls = [p.resources["Moon Moss"] for p in trees]
        self.assertTrue(all(3 <= n <= 9 for n in rolls))
        self.assertGreater(len(set(rolls)), 1)
        trees[0].resources["Moon Moss"] = 0
        edits.refresh_world(world)
        self.assertEqual(trees[0].resources["Moon Moss"], 0)     # not filled up again
        edits.delete("Moon Moss", keep=True)
        edits.refresh_world(world)
        self.assertEqual([p.resources for p in trees], others)


class ScreenTests(Edited):
    def run_keys(self, *keys, size=(140, 46)):
        """Play keys into the editor; the last picture of the screen as text."""
        left = [k for part in keys for k in (part[1:] if part.startswith("'") else [part])]
        screen = tui.Screen(out=io.StringIO())
        screen.size = Mock(return_value=size)
        seen = []

        class Done(BaseException):
            pass

        def read(resize=True):
            seen[:] = ["".join(cell[0] for cell in row) for row in screen._compose(*size)]
            if not left:
                raise Done
            return left.pop(0)
        with patch.object(tui.core, "_read_key", side_effect=read), \
                patch.object(tui.core, "terminal_size", return_value=size), \
                patch.object(item_editor.Data, "in_a_save", return_value=False):
            self.library = item_editor.Library(screen, item_editor.Data())
            try:
                self.library.run()
            except Done:
                pass
            finally:
                ui._stack.clear()
                ui._hide_hints()
                tui.popups._toasts.clear()
        return "\n".join(seen)

    def names(self):
        return [o.name for o in self.library.options if o.name in self.library.data.records]

    def test_searching(self):
        text = self.run_keys("'swamp lily")
        self.assertEqual(self.names(), ["Swamp Lily"])
        self.assertIn("A pale flower", text)
        self.run_keys("'rare vent")                  # every word, anywhere
        self.assertIn("Ember Glass", self.names())
        self.run_keys("'zzz", "enter", "esc")
        self.assertGreater(len(self.names()), 50)

    def test_sorting(self):
        price = lambda n: self.library.data.price(self.library.data.records[n])
        self.run_keys("right", "right")
        prices = [price(n) for n in self.names()]
        self.assertEqual(prices, sorted(prices, reverse=True))
        self.run_keys("right", "right", "tab")
        prices = [price(n) for n in self.names()]
        self.assertEqual(prices, sorted(prices))
        self.run_keys("tab")
        self.assertEqual(self.names(), sorted(self.names(), key=str.lower, reverse=True))

    def test_making_one(self):
        self.run_keys("enter", "'Moon Moss", "enter",
                      "right", "right", "down", "enter", "'Cold.", "enter",
                      "down", "down", "'44",
                      "down", "enter", "'6", "enter", "'30", "enter", "enter",
                      "down", "enter", "'trees", "enter", "'3", "enter", "'9", "enter", "enter",
                      "down", "down", "enter", "'bark", "enter", "'50", "enter", "'2", "enter", "enter",
                      "down", "down", "enter")
        self.assertEqual(edits.record("Moon Moss"), {**MOSS, "art": None})

    def test_names_that_cannot_be(self):
        data = item_editor.Data()
        self.assertTrue(data.name_problem("kelp"))
        self.assertTrue(data.name_problem("Grass Sprite"))
        self.assertTrue(data.name_problem("Moss\u00b2"))
        self.assertFalse(data.name_problem("Widow's Moss"))

    def test_leaving_without_saving_asks(self):
        text = self.run_keys("'kelp", "enter", "right", "esc")
        self.assertIn("Throw the changes away", text)
        self.run_keys("'kelp", "enter", "right", "esc", "down", "enter")
        self.assertEqual(edits.changed("Kelp"), "")
        self.run_keys("'kelp", "enter", "right", "esc", "enter")
        self.assertEqual(edits.record("Kelp")["rarity"], "Uncommon")

    def test_several_at_once(self):
        self.run_keys("down", " ", " ", "enter", "down", "enter", "'70", "enter", "enter", "enter")
        changed = [n for n in edits.names() if edits.changed(n)]
        self.assertEqual(len(changed), 2)
        self.assertEqual({edits.record(n)["sell"] for n in changed}, {70})

    def test_the_time_to_grow_back(self):
        self.assertIn("1 to 2 days  usual", self.run_keys("'amber resin", "enter"))
        text = self.run_keys("down", " ", " ", "enter", *["down"] * 3, "enter",
                             "'0", "enter", "'0", "enter", "enter", "enter")
        changed = [n for n in edits.names() if edits.changed(n)]
        self.assertEqual([edits.record(n)["regrow"] for n in changed], [(0, 0)] * 2)
        self.assertEqual({rules.regrow_range(n, "Common") for n in changed}, {(0, 0)})
        self.assertIn("never", self.run_keys("'" + changed[0].lower(), "enter"))
        edits.revert(changed)
        self.assertNotIn(changed[0], rules.REGROW_ITEMS)

    def test_every_material_opens_at_every_size(self):
        n = len(edits.names())
        for size in ((120, 40), (190, 50)):
            text = self.run_keys(*["down"] * n, size=size)
            self.assertIn("Materials", text)
        for name in random.Random(1).sample(edits.names(), 6):
            self.assertIn("Edit", self.run_keys("'" + name.lower(), "enter", size=(120, 40)))

    def test_text_box(self):
        box = item_editor.TextBox(tui.Screen(out=io.StringIO()), "t", "one two " * 20)
        for k in ("home", "up", "X", "end", "tab", "Y", "left", "delete"):
            box.key(k)
            box.draw_text()
        self.assertEqual(box.text_.count("X"), 1)
        self.assertEqual(box.text_.count("\n"), 1)
        self.assertNotIn("Y", box.text_)


if __name__ == "__main__":
    unittest.main()
