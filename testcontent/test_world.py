"""Test-build world: new areas, cities and patch types.
Run from rpg/:  python -m unittest testcontent.test_world -v"""
import importlib
import io
import os
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch

import testing as T          # installs testcontent
import city
import combat
import saving
import tui
from testcontent import world as W

OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}


def run_city(g, keys, size=(120, 40), fake_shops=True):
    """city.run with scripted keys; returns the screen text at each key."""
    scr = tui.Screen(out=io.StringIO())
    scr.size = Mock(return_value=size)
    shots, it = [], iter(keys)

    def read(*a, **k):
        shots.append("\n".join("".join(c[0] for c in row)
                               for row in scr._compose(*size)))
        return next(it, "esc")
    with ExitStack() as stack:
        for name in ("tui", "tui.menus", "tui.popups"):
            stack.enter_context(patch.object(importlib.import_module(name),
                                             "read_key", side_effect=read))
        if fake_shops:
            stack.enter_context(patch.object(city, "shop_screen"))
        city.run(scr, g)
    return shots


def stand_at_exit(g, area_name, target):
    area = g.world.get(area_name)
    g.world.area = area
    (x, y, _side), = [k for k, v in area.exits.items() if v == target]
    g.world.x, g.world.y = x, y


class WorldTests(unittest.TestCase):
    def test_exits_lead_both_ways(self):
        for name, rule in T.RULES.items():
            for side, target in rule.exits.items():
                if target in W.NEW_CITIES:
                    spec = W.NEW_CITIES[target]
                    self.assertEqual((spec["gate_to"], spec["gate_side"]),
                                     (name, OPP[side]))
                elif target != "The City":
                    self.assertEqual(T.RULES[target].exits.get(OPP[side]), name)

    def test_every_area_generates_with_known_content(self):
        for seed in range(10):
            g = T.Game(seed=seed)
            for name in T.RULES:
                area = g.world.get(name)
                self.assertEqual(len(area.exits), len(T.RULES[name].exits))
                for c in area.cells():
                    p = area.patch(*c)
                    self.assertIn(p.kind, T.PATCH_COLORS)
                    for e in p.enemies:
                        self.assertIn(e, combat.ENEMIES)
                    for i in p.resources:
                        self.assertIn(i, T.ITEMS)

    def test_new_kinds_have_music_colors_and_levels(self):
        for name in W.NEW_AREAS:
            self.assertIn(name, T.AREA_LEVELS)
            for kind in set(T.RULES[name].patches) | set(T.RULES[name].requires):
                self.assertIn((name, kind), T.PATCH_MUSIC)

    def test_patch_traits(self):
        g = T.Game(seed=1)
        self.assertEqual(g.mods.apply("explore.time", 60, {"patch": "dunes"}), 75)
        self.assertEqual(g.mods.apply("explore.time", 60, {"patch": "grass"}), 60)
        day = g.mods.apply("encounter.chance", 0.2, {"patch": "mushroom"})
        night = g.mods.apply("encounter.chance", 0.2,
                             {"patch": "mushroom", "night": True})
        self.assertAlmostEqual(day, 0.2)
        self.assertAlmostEqual(night, 0.28)

    def test_each_city_has_its_own_map(self):
        g = T.Game(seed=3)
        for name, spec in W.NEW_CITIES.items():
            stand_at_exit(g, spec["gate_to"], name)
            g.enter_city(name)
            for size in ((80, 24), (120, 40), (166, 42)):
                shots = run_city(g, ["esc"], size)
                self.assertIn(name, shots[0])
                self.assertNotIn("The City", shots[0])
            self.assertEqual(tuple(g.city_pos), spec["gate"])
            self.assertIs(city.LAYOUT, spec["layout"])
            g.city = None
        stand_at_exit(g, "Lush Expanse", "The City")
        g.enter_city("The City")
        shots = run_city(g, ["esc"])
        self.assertIn("The City", shots[0])
        self.assertEqual(tuple(g.city_pos), W._installed["main_city"]["gate"])
        self.assertTrue(city.PLACES["gate"]["desc"].endswith("Lush Expanse."))

    def test_main_city_is_flipped_when_playing(self):
        g = T.Game(seed=3)
        stand_at_exit(g, "Lush Expanse", "The City")
        g.enter_city("The City")
        shots = run_city(g, ["left"]*3 + ["up"]*3 + ["esc"])
        self.assertIn("East Gate", shots[0])
        self.assertIn("Guild Hall", shots[-1])
        # Browsing the reflected layout does not change the canonical save cell.
        self.assertEqual(tuple(g.city_pos), W.city_spec("The City")["gate"])

    def test_new_place_opens(self):
        g = T.Game(seed=3)
        stand_at_exit(g, W.CITY_GATE_AREAS["Gullhaven"], "Gullhaven")
        g.enter_city("Gullhaven")
        run_city(g, ["esc"])
        g.city_pos = (1, 0)                      # the harbor
        shots = run_city(g, ["enter", "esc", "esc", "esc"], fake_shops=False)
        self.assertTrue(any("Harbor" in s for s in shots))

    def test_defeat_wakes_in_that_citys_inn(self):
        g = T.Game(seed=3)
        stand_at_exit(g, "Windworn Highlands", "Cairnmoor")
        g.enter_city("Cairnmoor")              # remembers its gate
        run_city(g, ["esc"])
        g.city = None
        stand_at_exit(g, "Lush Expanse", "The City")   # lost far away
        g.recover_defeat()
        run_city(g, ["esc"])
        inn = next(p for p, k in W.NEW_CITIES["Cairnmoor"]["layout"].items()
                   if "inn" in k)
        self.assertEqual(tuple(g.city_pos), inn)
        self.assertEqual(g.world.area.name, "Windworn Highlands")

    def test_save_and_load_in_new_area(self):
        d = tempfile.mkdtemp()
        with patch.object(saving, "DIR", d), \
                patch.object(saving, "RUN", os.path.join(d, "run.json")), \
                patch.object(saving, "PROGRESS", os.path.join(d, "progress.json")):
            g = T.Game(seed=11)
            for name in ("Looming Forest", "Hollowroot Weald",
                         "Windworn Highlands"):
                g.world.change_area(name)
            saving.save(g)
            g2 = saving.load()
        self.assertEqual(g2.world.area.name, "Windworn Highlands")
        self.assertEqual(g2.mods.apply("explore.time", 60, {"patch": "dunes"}), 75)
        # gear enchants are permanent mods (enchanting.py)
        self.assertEqual([m for m in g2.mods.listing() if m[1] != "enchant"
                          and not str(m[1]).startswith(("gate:", "fatten:"))], [])

    def test_tutorial_area_keeps_original_content(self):
        for seed in range(10):
            g = T.Game(seed=seed)
            area = g.world.get(W.TUTORIAL_AREA)
            for c in area.cells():
                p = area.patch(*c)
                self.assertLessEqual(set(p.enemies), W.TUTORIAL_ENEMIES)
                self.assertLessEqual(set(p.resources), W.TUTORIAL_RESOURCES)
                self.assertLessEqual(set(p.max_resources), W.TUTORIAL_RESOURCES)
        # the same patch kinds elsewhere still get the new content
        g = T.Game(seed=0)
        forest = g.world.get("Looming Forest")
        found = {e for c in forest.cells() for e in forest.patch(*c).enemies}
        self.assertTrue(found - W.TUTORIAL_ENEMIES)

    def test_tutorial_area_drops_are_original(self):
        g = T.Game(seed=0)
        drops = {"Grass Essence": 1, "Sprite Dust": 1}
        lush = g.mods.apply("combat.drops", dict(drops),
                            {"area": W.TUTORIAL_AREA, "enemy": "Grass Sprite"})
        forest = g.mods.apply("combat.drops", dict(drops),
                              {"area": "Looming Forest", "enemy": "Grass Sprite"})
        self.assertEqual(lush, {"Grass Essence": 1})
        self.assertEqual(forest, drops)
        self.assertIn("Sprite Dust", combat.ENEMIES["Grass Sprite"]["drops"])


if __name__ == "__main__":
    unittest.main()
