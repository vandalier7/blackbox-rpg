"""Reloading a save must only switch on the quest mods that belong now."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game
import saving


class ModReloadTests(unittest.TestCase):
    def test_passed_steps_mods_stay_off(self):
        g = game.Game(seed=5)
        q = g.quests.start("silver_debt", g)
        q.step = 3          # steps 1-2 (both "lotus locked") are behind us
        # the state an old save was left in: those mods still switched on
        g.quests._mods_on(g, q, q.steps[2].mods + q.current.mods)
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp) / "run.json"),
            PROGRESS=str(Path(tmp) / "progress.json")
        ):
            # a save written by the old code listed every same-named mod
            saving.save(g)
            g = saving.load()
            q = g.quests["silver_debt"]
            self.assertEqual(q.step, 3)
            self.assertTrue(g.mods.apply("city.place.allowed", True, {"place": "lotus"}))
            on = [m.name for s in q.steps for m in s.mods if m.on]
            self.assertEqual(on, ["lotus only Consume/Leave"])


if __name__ == "__main__":
    unittest.main()
