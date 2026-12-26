"""The quest editor (quest_editor.py), what it writes (quests/made.py) and its scenes (window/planned.py)."""
import copy
import json
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
try:
    import pygame
    import quest_editor
    from window import cutscene, planned, spoken, stage
except ImportError:
    pygame = None

import combat
import cutscenes
import game
import story
import tui
from quests import made, side
from testcontent.battlehud import patch_ground


def scene(lines=None, **more):
    return {"name": "Test", "place": "meadow", "look": "day", "patch": None, "things": [],
            "cast": [{"who": "Pine", "x": -11, "left": False}, {"who": "Clest", "x": 11, "left": True}, {"who": "Mia", "x": 80, "left": True}],
            "lines": lines or [quest_editor.line("Pine", "One two three.")], **more}


def step(kind, **more):
    return {**quest_editor.Editor.new_step(kind), **more}


@unittest.skipIf(pygame is None, "pygame is not installed")
class MadeQuests(unittest.TestCase):
    """In a real game, with every kind of step."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "quest_edits.json")
        for of, name in ((made, "problems"), (made, "built"), (side, "SIDE"), (cutscenes, "SCENES"), (story, "QUESTS")):
            was = getattr(of, name)
            kept = copy.copy(was)
            self.addCleanup(self.put_back, was, kept)
        self.nexts = {q.id: q.next for q in story.QUESTS}
        self.addCleanup(lambda: [setattr(q, "next", self.nexts[q.id]) for q in story.QUESTS if q.id in self.nexts])
        for name in ("available", "count_kill"):
            self.addCleanup(setattr, side, name, getattr(side, name))

    @staticmethod
    def put_back(was, kept):
        was.clear()
        was.extend(kept) if isinstance(was, list) else was.update(kept)

    def add(self, *quests):
        base = {"desc": "", "kind": "side", "after": None, "area": "Looming Forest", "city": None, "place": None, "giver": "Old Tam", "hint": "", "scene": "s1"}
        data = {"people": {"Old Tam": {"art": "genericMan1", "color": "green"}}, "scenes": {"s1": scene()}, "quests": [{**base, **q} for q in quests]}
        made.write(data, self.path)
        with patch.object(made, "PATH", self.path):
            made.apply(vars(game))

    def play(self, g, id):
        side.st(g)["spots"][id] = ("Looming Forest", *g.world.get("Looming Forest").cells()[0])
        g.quests.start(id, g)
        for _ in range(20):
            q = g.quests[id]
            if q.state == "done":
                return
            if q.current.skip:
                q.current.skip(g)
            self.assertTrue(q.current.check(g), q.now)
            q.convo.seen = True
            g.quests.check(g)
        self.fail(f"{id} doesn't end")

    def test_every_step(self):
        enemy, item = "Bark Sprite", "Wood"
        steps = [step("hunt", enemy=enemy, area="Looming Forest", n=2), step("gather", item=item, n=3, copper=5, goal="Wood, please"),
                 step("cook", item="Toasted Radish"), step("craft", item="Resin Torch"), step("reach", area="Lush Expanse"),
                 step("visit", city="The City", place="trader", give={item: 1}), step("talk", scene="s1"), step("back", give={item: 2}, copper=40, items={"Ironbark": 1})]
        self.add({"id": "made_1", "title": "All of it", "steps": steps},
                 {"id": "made_2", "title": "At the end", "kind": "main", "steps": [step("reach", area="Lush Expanse", scene="s1")]})
        self.assertEqual(made.problems, [])
        g = game.Game(3)
        self.play(g, "made_1")
        self.play(g, "made_2")
        self.assertIn("Ironbark", g.bag.names() if hasattr(g.bag, "names") else str(vars(g.bag)))
        self.assertIn("made_2", [q.next for q in story.QUESTS])
        self.assertEqual(sorted(cutscenes.SCENES["made_1"]), [0, 7])

    def test_a_save_from_when_it_was_longer(self):
        self.add({"id": "made_1", "title": "Short", "steps": [step("talk"), step("gather", item="Wood", n=1)]})
        g = game.Game(3)
        g.quests.start("made_1", g)
        g.quests["made_1"].step = 5
        g.quests.check(g)
        self.assertEqual(g.quests["made_1"].step, 1)

    def test_a_bad_quest_is_left_out(self):
        self.add({"id": "made_1", "title": "Bad", "steps": [step("gather", item="Nope")]}, {"id": "made_2", "title": "Good", "steps": [step("talk")]})
        self.assertEqual([title for title, _ in made.problems], ["Bad"])
        self.assertEqual([id for id in made.built if id.startswith("made_")], ["made_2"])

    def test_no_file_changes_nothing(self):
        before = list(story.QUESTS)
        with patch.object(made, "PATH", self.path):
            made.apply(vars(game))
        self.assertEqual((story.QUESTS, made.problems), (before, []))


@unittest.skipIf(pygame is None, "pygame is not installed")
class TheEditor(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "quest_edits.json")
        pygame.init()
        self.display = pygame.display.set_mode((1280, 760))
        self.addCleanup(setattr, tui.core, "backend", tui.core.backend)
        tui.core.backend = quest_editor.Silent()
        for table in (cutscene.ACTS, spoken.WORDS):
            self.addCleanup(MadeQuests.put_back, table, dict(table))
        self.now = 10.
        self.editor = quest_editor.Editor(self.display, self.path)

    def frame(self, *events, n=1):
        for k in range(n):
            self.now += 1/30
            with patch("time.monotonic", lambda: self.now):
                self.editor.frame(list(events) if not k else [], self.now, 1/30)

    def mouse(self, *at, button=1):
        E = pygame.event.Event
        self.frame(E(pygame.MOUSEMOTION, pos=at[0]))
        self.frame(E(pygame.MOUSEBUTTONDOWN, pos=at[0], button=button))
        for pos in at[1:]:
            self.frame(E(pygame.MOUSEMOTION, pos=pos))
        self.frame(E(pygame.MOUSEBUTTONUP, pos=at[-1], button=button))

    def key(self, key, mod=0):
        self.frame(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod))

    def spot(self, x):
        px, x0, y0 = self.editor.theatre.measure()
        return x0 + round(x*px), y0 - 8*px

    def test_everything_they_can_do(self):
        """Every action, from everybody who can do it: planned, shown and picked."""
        for name, action in planned.ACTIONS.items():
            for who in action.whose or ("Clest", "Pine", "Mia"):
                with self.subTest(action=name, who=who):
                    how = planned.usual(name, who, at=.2)
                    if name == "spot":
                        how["on"] = "Pine"
                    e = self.editor
                    e.open_scene(e.book.scene(like=scene([{**quest_editor.line("Pine", "One two three."), "do": [how]}, quest_editor.line("Clest", "Yes.")])))
                    e.chosen = "do", 0
                    for e.t in (0., .4, 1.):
                        self.frame()

    def test_every_place_and_thing(self):
        e = self.editor
        for place in stage.SETS:
            with self.subTest(place=place):
                e.open_scene(e.book.scene(like=scene(place=place)))
                self.frame()
        e.new_scene()
        for name, *_ in e.things():
            with self.subTest(thing=name):
                e.s["things"] = []
                e.add_thing(name)
                self.frame()

    def test_drag_to_stand_and_to_walk(self):
        e = self.editor
        e.new_scene()
        self.frame(n=2)
        self.mouse(self.spot(11), self.spot(20), self.spot(30))
        self.assertAlmostEqual(e.s["cast"][1]["x"], 30, delta=1)
        self.mouse(self.spot(-11), self.spot(-20), self.spot(-30), button=3)
        walk, = e.s["lines"][0]["do"]
        self.assertEqual((walk["do"], walk["who"]), ("walk", "Pine"))
        self.assertAlmostEqual(walk["to"], -30, delta=1)
        self.key(pygame.K_z, pygame.KMOD_CTRL)
        self.assertEqual(e.s["lines"][0]["do"], [])
        self.key(pygame.K_y, pygame.KMOD_CTRL)
        self.assertEqual(len(e.s["lines"][0]["do"]), 1)
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), e.data)

    def test_playing(self):
        """All lines, one after the other; nobody jumps from where a walk brought them."""
        e = self.editor
        walk = planned.usual("walk", "Pine", at=0., to=-30)
        e.open_scene(e.book.scene(like=scene([{**quest_editor.line("Pine", "One two."), "do": [walk]}, quest_editor.line(None, ""), quest_editor.line("Clest", "Yes.")])))
        e.start(0)
        seen, last = set(), None
        for _ in range(900):
            self.frame()
            if not e.playing:
                break
            seen.add(e.line)
            x = e.theatre.painter.stages.at["pine"]
            self.assertLess(abs(x - (x if last is None else last)), 3)
            last = x
        self.assertFalse(e.playing)
        self.assertEqual(seen, {0, 1, 2})
        self.assertAlmostEqual(last, -30, delta=1)
        e.start(0, full=True)
        self.frame(n=5)
        self.key(pygame.K_ESCAPE)
        self.assertFalse(e.full)

    def test_storyboard_and_the_games_own(self):
        e = self.editor
        e.new_scene()
        e.board = True
        self.frame(n=3)
        self.assertTrue(e.small)
        for quest, talk in [(q, t) for q in story.QUESTS for t in list(cutscenes.SCENES.get(q.id, {}))[:1]][:3]:
            e.scene_picked((quest.id, talk))
            self.frame(n=3)
            e.copy_watched()
            self.frame(n=2)
            self.assertEqual(len(e.s["lines"]), len(e.show().lines))

    def test_the_background_is_the_patch_they_are_on(self):
        """Another one in a game than the one picked here; the places indoors stay."""
        e = self.editor
        e.quest = e.book.quest()["id"]
        e.q["area"] = "Looming Forest"
        e.new_scene(e.quest)
        self.assertEqual(e.s["patch"], "trees")
        cutscene.ACTS["x"] = planned.act(e.s)
        g = game.Game(3)
        cells = {g.world.get("Looming Forest").patch(*c).kind: c for c in g.world.get("Looming Forest").cells()}
        self.assertGreater(len(cells), 1)
        for kind, cell in cells.items():
            g.go_to_patch("Looming Forest", *cell)
            play = cutscenes.Play(e.show().lines, "Dual Blades", "x", "day", patch_ground(g))
            self.assertEqual(cutscene.Stages.places(play)[0][2], kind)
        self.assertEqual(cutscene.Stages.places(cutscenes.Play(e.show().lines, "Dual Blades", "x", "day"))[0][2], "trees")
        for e.s["patch"] in e.world.patches:
            self.frame()

    def test_a_file_it_cannot_read_is_left_alone(self):
        with open(self.path, "w") as f:
            f.write("{oops")
        e = self.editor = quest_editor.Editor(self.display, self.path)
        e.new_scene()
        self.frame(n=2)
        with open(self.path) as f:
            self.assertEqual(f.read(), "{oops")

    def test_quest_form(self):
        e = self.editor
        e.quest = e.book.quest()["id"]
        for kind in made.STEPS:
            e.q["steps"].append(e.new_step(kind))
        self.frame(n=2)
        e.q.update(city=e.world.cities[0], place=e.world.places[e.world.cities[0]][0][0], giver="Hollis", scene=e.book.scene())
        self.frame(n=2)
        for s in e.q["steps"]:
            s.update(enemy=e.world.enemies[0], area=e.world.areas[0], city=e.world.cities[0], item=e.world.items[0], items={i: 2 for i in e.world.items[:6]})
        self.frame(n=2)
        e.q["kind"] = "main"
        self.frame()
        for size in ((1000, 600), (1920, 1080)):
            e.desk.fit(pygame.display.set_mode(size))
            self.frame()


if __name__ == "__main__":
    unittest.main()
