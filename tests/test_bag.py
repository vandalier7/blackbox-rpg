"""Stacked bags, overflow recovery, and legacy save migration."""
import io
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

import game
import saving
import tui


class BagTests(unittest.TestCase):
    def test_stack_sizes_and_capacity(self):
        bag = game.Bag(capacity=8)    # bag-full rules, at the old size
        for name, expected in {
            "Wood": 10, "Charcoal Lump": 10, "Grass Essence": 99,
            "Rock Essence": 99, "Flower Essence": 99, "Lesser Golem Core": 99,
            "Muddle Residue": 99, "Glowing Moss": 99, "Amber Resin": 99,
            "Grass Sprite Bulb": 99, "Pond Pearl": 99, "Old Coin": 99,
            "Toasted Radish": 20, "Mud Cake": 20, "Ward Rune": 99,
            "Ley Vine": 99, "Dual Blades": 1, "Sword": 1,
        }.items():
            self.assertEqual(bag.stack_limit(name), expected)
        self.assertEqual(game.ITEMS["Grass Sprite Bulb"][0], "Material")
        self.assertEqual(bag.add("Wood", 22), 22)
        self.assertEqual([o.amount for o in bag.options()], [10, 10, 2])
        self.assertEqual(bag.add("Sword", 9), 5)
        self.assertEqual(bag.used_slots, 8)
        self.assertEqual(bag.add("Wood", 10), 8)
        self.assertEqual(bag.add("Pond Pearl", 1), 0)
        self.assertNotIn("Pond Pearl", bag.ever)
        self.assertEqual(bag.add("Ley Vine", 100), 100)
        self.assertEqual([o.amount for o in bag.options("Quest")], [99, 1])
        self.assertEqual(bag.used_slots, 8)
        self.assertEqual(bag.options("Material", stacked=False)[0].amount, 30)

    def test_legacy_save_and_capacity(self):
        g = game.Game(seed=5)
        g.bag.items.update({"Wood": 100, "Ley Vine": 3})
        with tempfile.TemporaryDirectory() as d, patch.multiple(
                saving, DIR=d, RUN=d+"/run.json", PROGRESS=d+"/progress.json"):
            g.bag.capacity = 20          # a bag bigger than the default
            saving.save(g)
            loaded = saving.load()
            self.assertEqual(loaded.bag.capacity, 20)
            with open(saving.PROGRESS, encoding="utf-8") as f:
                data = json.load(f)
            data["bag"].pop("capacity")
            with open(saving.PROGRESS, "w", encoding="utf-8") as f:
                json.dump(data, f)
            loaded = saving.load()
            self.assertEqual(loaded.bag.capacity, game.Bag.DEFAULT_CAPACITY)
            self.assertEqual(loaded.bag.items, g.bag.items)
            self.assertEqual(loaded.bag.used_slots, 11)
            # an old save that stored the old 8-slot bag gets the new size
            data["bag"]["capacity"] = 8
            with open(saving.PROGRESS, "w", encoding="utf-8") as f:
                json.dump(data, f)
            self.assertEqual(saving.load().bag.capacity, game.Bag.DEFAULT_CAPACITY)

    def make_screen(self, size):
        g = game.Game(seed=5)
        g.bag.items = {"Wood": 72, "Ley Vine": 1}
        g.bag.capacity = 8               # full-bag screens, at the old size
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=size)
        return g, scr, game.GameScreen(scr, g)

    def test_make_space_real_menu_and_layout(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            g, scr, gs = self.make_screen(size)
            # Choose Make Space, select the first full Wood stack, cancel,
            # then select the same stack and confirm dropping it.
            keys = iter(("enter", "down", "enter", "down", "enter",
                         "enter", "enter"))
            snapshots = []
            def read():
                rows = ["".join(cell[0] for cell in row)
                        for row in scr._compose(*size)]
                snapshots.append(rows)
                return next(keys)
            with patch("tui.menus.read_key", side_effect=read):
                received = g.acquire("Pond Pearl", 1)
            self.assertEqual(received, 1)
            self.assertEqual(g.bag.count("Wood"), 62)
            self.assertEqual(g.bag.count("Ley Vine"), 1)
            self.assertEqual(g.bag.count("Pond Pearl"), 1)
            self.assertEqual(g.bag.used_slots, 8)
            self.assertTrue(any("Make Space" in r and "Leave" in r
                                for r in snapshots[0]))
            self.assertTrue(any("Bag 8/8" in r for r in snapshots[1]))
            self.assertTrue(any("Wood" in r and "x 10" in r
                                for r in snapshots[1]))
            self.assertTrue(any("Drop Entire Stack" in r for r in snapshots[3]))
            self.assertTrue(any("Cancel" in r for r in snapshots[3]))

    def test_incoming_stacks_above_bag_and_popup_spacing(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            g, scr, gs = self.make_screen(size)
            keys = iter(("enter", "esc", "right", "enter"))
            snapshots = []
            def read():
                snapshots.append(["".join(cell[0] for cell in row)
                                  for row in scr._compose(*size)])
                return next(keys)
            with patch("tui.menus.read_key", side_effect=read):
                self.assertEqual(g.acquire("Charcoal Lump", 22), 0)
            prompt, bag = snapshots[:2]
            title = next(i for i,r in enumerate(bag) if "Bag Full!" in r)
            heading = next(i for i,r in enumerate(bag) if "Incoming" in r)
            capacity = next(i for i,r in enumerate(bag) if "Bag 8/8" in r)
            incoming = bag[heading+1:title]
            self.assertLess(heading, title)
            self.assertIn("─", bag[heading])
            self.assertIn("─", bag[title])
            self.assertEqual(sum("Charcoal Lump" in r and "x 10" in r
                                 for r in incoming), 2)
            self.assertEqual(sum("Charcoal Lump" in r and "x 2" in r
                                 for r in incoming), 1)
            self.assertTrue(any("Wood" in r for r in bag[capacity+1:]))
            last_text = max(i for i,r in enumerate(prompt)
                            if "dropped, but Bag is" in r or "full!" in r)
            choices = next(i for i,r in enumerate(prompt) if "Make Space" in r)
            self.assertGreaterEqual(choices-last_text, 2)

    def test_leave_and_escape(self):
        g, scr, gs = self.make_screen((80, 24))
        with patch("tui.menus.read_key", side_effect=["enter", "esc", "right", "enter"]):
            self.assertEqual(g.acquire("Pond Pearl", 3), 0)
        self.assertEqual(g.bag.count("Wood"), 72)
        self.assertEqual(g.bag.count("Pond Pearl"), 0)

    def test_partial_acquisition(self):
        g, scr, gs = self.make_screen((80, 24))
        with patch("tui.menus.read_key", side_effect=["right", "enter"]):
            self.assertEqual(g.acquire("Wood", 11), 8)
        self.assertEqual(g.bag.count("Wood"), 80)
        self.assertEqual(g.acquire("Ley Vine", 2), 2)


if __name__ == "__main__":
    unittest.main()

