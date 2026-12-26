"""The quest after the mire: the bloom takes Pine's seed as they walk in."""
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import cutscenes
import game
import lotus
import saving
import tui
from quests import made
from quests.skips import skip_to_own_lotus

SEED = "Unusual Seed"
ACT = "made:purple_seed_1"


class PurpleSeed(unittest.TestCase):
    def setUp(self):
        self.g = g = game.Game(seed=7, weapon="Hammer")
        g.bag.add(SEED)
        g.quests.start("purple_seed", g)
        self.q = g.quests["purple_seed"]

    def test_only_inside(self):
        """Standing in front of the door is not enough, and it is planted at once."""
        g = self.g
        skip_to_own_lotus(g)
        g.quests.check(g)
        self.assertEqual((self.q.step, lotus.planted(g)), (0, None))
        g._in_lotus = True
        g.quests.check(g)
        self.assertEqual((self.q.step, lotus.planted(g)["name"], g.bag.count(SEED)), (1, SEED, 0))
        with patch.object(tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(self.q)], [ACT])
        lotus.planted(g)["seen"] = True
        g.quests.check(g)
        self.assertEqual(self.q.state, "done")

    def test_skipping_plants_it_too(self):
        self.g.quests.skip("purple_seed", self.g)
        self.assertEqual((self.q.state, lotus.planted(self.g)["name"], self.g.bag.count(SEED)), ("done", SEED, 0))

    def test_the_door_plays_it_before_the_room(self):
        """GameScreen.wild_lotus: the talk first, then the Lotus; and nothing of it is left on when they leave."""
        g, order = self.g, []
        g.quests.finish("honest_living", g)
        skip_to_own_lotus(g)
        screen = Mock(game=g)
        screen.check_quests = lambda: order.append(("talk", bool(g.quests.check(g))))
        with patch.object(lotus, "run", lambda *a, **k: order.append("room")):
            game.GameScreen.wild_lotus(screen)
        self.assertEqual(order, [("talk", True), "room"])
        self.assertFalse(g._in_lotus)

    def test_the_bloom_takes_it_wherever_it_stands(self):
        from window import cutscene, stage
        play = cutscenes.Play(cutscenes.talk(self.q, 1, "Hammer"), "Hammer", ACT, "dusk")
        play.start(3)
        def flower(seconds):
            shot = stage.shot(cutscene.ACTS[ACT], play, play.began+seconds)
            return next(more for kind, _, _, more in shot.behind if kind == "thing"), any(more == "seed" for _, _, _, more in shot.props)
        self.assertEqual([flower(t) for t in (.1, 1., 2.5, 4.)], [("hearth", False), ("hearth", True), ("hearth shut", False), ("hearth seed", False)])

    def test_it_comes_after_the_mire(self):
        import story
        self.assertEqual(next(q for q in story.QUESTS if q.id == "mire").next, "purple_seed")

    def test_made_quests_have_the_step_and_the_planting(self):
        step = {"kind": "home", "goal": None, "scene": None, "copper": 0, "items": {}, "n": 1, "plant": SEED}
        entry = {"id": "x", "title": "X", "kind": "main", "scene": None, "steps": [step]}
        self.assertEqual(made.missing(entry, {"item": game.ITEMS}), [])
        self.assertTrue(made.missing({**entry, "steps": [{**step, "plant": "Nope"}]}, {"item": game.ITEMS}))
        s, = made.build(entry, made.empty()).steps
        s.skip(self.g)
        self.assertTrue(s.check(self.g))
        s.on_done(self.g)
        self.assertFalse(s.check(self.g))
        self.assertEqual(lotus.planted(self.g)["name"], SEED)

    def test_what_comes_with_the_game_joins_the_owners_file_once(self):
        """Theirs stays as it is; what they delete or change stays deleted or changed."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "quest_edits.json")
            shutil.copy(os.path.join(os.path.dirname(made.PATH), made.ADDS), folder)
            mine = {"id": "made_1", "title": "Mine", "kind": "main", "steps": []}
            made.write({**made.empty(), "scenes": {"s1": {"name": "Mine"}}, "quests": [mine]}, path)
            data = made.read(path)
            self.assertEqual([q["id"] for q in data["quests"]], ["purple_seed", "made_1"])
            self.assertEqual((data["quests"][1], data["scenes"]["s1"]), (mine, {"name": "Mine"}))
            data["quests"][0]["title"] = "Changed"
            made.write(data, path)
            self.assertEqual(made.read(path), data)
            data["quests"].pop(0)
            del data["scenes"]["purple_seed_1"]
            made.write(data, path)
            self.assertEqual(made.read(path), data)
            old = {"name": "Not today", "lines": []}
            for name, kept in (("Not today", False), ("Theirs", True)):          # (a newer version, unless they changed it)
                with open(os.path.join(folder, made.ADDS), encoding="utf-8") as f:
                    adds = json.load(f)
                with open(os.path.join(folder, made.ADDS), "w", encoding="utf-8") as f:
                    json.dump({**adds, "was": {"purple_seed_1": [made.fingerprint(old)]}}, f)
                made.write({**data, "scenes": {"purple_seed_1": {**old, "name": name}}}, path)
                self.assertEqual(made.read(path)["scenes"]["purple_seed_1"]["lines"] == [], kept)
            with open(path, "w") as f:
                f.write("{")
            self.assertEqual(made.read(path), made.empty())


if __name__ == "__main__":
    unittest.main()
