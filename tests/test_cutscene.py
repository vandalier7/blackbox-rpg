"""The opening as a cutscene, and holding Esc to skip a talk."""
import copy
import io
import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import cutscenes
from quests import gates, story
from quests.main import QUESTS
from window import app, attacks, cutscene, figures, gestures, home, moves, spoken, stage


class CutsceneTests(unittest.TestCase):
    def talks(self):
        for quest in QUESTS:
            for n, (scene, _, _) in cutscenes.SCENES.get(quest.id, {}).items():
                yield quest, n, scene, cutscenes.talk(quest, n)

    def test_every_line_can_be_acted_out_with_every_weapon(self):
        for quest, n, scene, lines in self.talks():
            act = cutscene.ACTS[scene]
            self.assertEqual(len(act.lines), len(lines), scene)
            for weapon in story.WEAPON_TEXT:
                play = cutscenes.Play(lines, weapon, scene)
                for line in range(len(lines)):
                    play.start(line)
                    for tenth in range(70):
                        shot = stage.shot(act, play, play.began + tenth/10)
                        for kind, _, _, more in shot.props + shot.behind:
                            if kind == "weapon":
                                stage.weapon(*more)
                            elif kind == "thing":
                                stage.thing(more)

    def test_sounds_and_gestures_wait_for_words_that_are_said(self):
        class Play(cutscenes.Play):
            def when(play, words):
                self.assertIn(words, play.timed[play.line][1])
                return super().when(words)
        for quest, n, scene, lines in self.talks():
            act, play = cutscene.ACTS[scene], Play(lines, "Dual Blades", scene)
            for line in range(len(lines)):
                play.start(line)
                for word, *_ in act.cues.get(line, ()):
                    if word:
                        play.when(word)
                for tenth in range(0, 70, 3):
                    stage.shot(act, play, play.began + tenth/10)

    def test_the_words_that_shake_wave_or_have_a_color_are_said(self):
        depends = {"That's it?!"}            # (on the money they have)
        for _, _, scene, lines in self.talks():
            play = cutscenes.Play(lines, "Sword", scene)
            for line, words in spoken.WORDS[scene].items():
                for word, how in words.items():
                    if word not in depends:
                        self.assertIn(word, play.timed[line][1], scene)
                    for each in how.split():
                        self.assertIn(each, (*spoken.MOTIONS, *spoken.COLORS))

    def test_loud_words_skills_and_money_look_their_part(self):
        red, gold = spoken.COLORS["red"], spoken.COLORS["gold"]
        looks = spoken.dressed("burnt", 5, "It was the SAME mushroom!")
        self.assertEqual(looks[11:15], [("shake", red)]*4)
        self.assertEqual({look for n, look in enumerate(looks) if not 11 <= n < 15}, {(None, None)})
        looks = spoken.dressed("no such scene", 0, "I HAVE 5 copper. [Bash]")
        self.assertEqual((looks[0], looks[2], looks[7], looks[-1]),
                         ((None, None), ("shake", None), (None, spoken.COLORS["copper"]), ("wave", gold)))

    def test_a_step_that_is_done_finds_its_cutscene(self):
        quest = copy.deepcopy(next(q for q in QUESTS if q.id == "opening"))
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["boar"])
            quest.convo.seen = True
            for steps, scenes in ((1, ["wood"]), (2, ["camp"])):       # (nothing is said once she has her weapon)
                for _ in range(steps):
                    quest.convo.add(quest.steps[quest.step].lines)
                    quest.step += 1
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], scenes)
                quest.convo.seen = True
            quest.convo.add(["Something else."])
            self.assertEqual(cutscenes.staged(quest), [])

    def test_every_gesture_works_for_anybody_from_either_side(self):
        """Mirrored: the same thing, the other way around."""
        how = {"shrug": (.2,), "shout": (1, (.1,)), "cough": (.2,), "twirl": (.2,), "shine": (), "dizzy": (), "devastated": (), "walk_in": (), "walk_off": (.5,),
               "hand": (8, -8), "wave": (8, -8), "wag": (8, -8), "point": (.2, .6), "poke": (.2, 1, .5), "salute": (), "press": (12, -8, (.2, .5)),
               "scurry": (.2, 1), "hold": ("bulb", 8, -8), "count_coins": (.2,), "throw": ("bulb", .2, (0,)), "gather": ("bulb", .2, (0,)),
               "eat": ("toasted", "bitten", .2, 1), "present": (8, -6), "practice": (.2,), "blade": (), "threat": (.2,), "push_aside": (.4, "b"),
               "wield": ("point",), "perform": ("flourish", .2), "take_out": (.2,), "put_away": (),
               "pose_as": (figures.mia_dip,), "action": ("notes", .2, "mia")}
        self.assertEqual(set(how), {name for name, (_, kind, _) in gestures.GESTURES.items() if kind != "bloom"})     # (that one is a thing, and test_purple_seed.py's)
        lines = [(cutscenes.tui.Speaker("Kroy"), "Oh, hey! Did not think anyone else came out this way.")]
        play = cutscenes.Play(lines, "Spear", "boar")
        for name, args in how.items():
            act = lambda who, *more: stage.Act((lambda x: gestures.GESTURES[name][0](x, who, *more),), {}, ("meadow",), cast={"a": -11, "b": 11})
            for tenth in range(30):
                now = play.began + tenth/10
                left = stage.shot(act("a", *args), play, now)
                right = stage.shot(act("b", *("a" if a == "b" else a for a in args)), play, now)
                self.assertEqual([kind for kind, *_ in left.props], [kind for kind, *_ in right.props], name)
                self.assertAlmostEqual(left.marks["a"], -right.marks["b"])
                for (kind, x, y, _), (_, x2, y2, _) in zip(left.props, right.props):
                    if kind not in ("coin", "wave"):         # (a pile has no sides)
                        self.assertAlmostEqual(x, -x2, msg=name)
                    self.assertAlmostEqual(y, y2, msg=name)

    def test_the_weapon_picked_in_the_main_menu_is_remembered_and_bought(self):
        import tempfile
        import saving
        with tempfile.TemporaryDirectory() as there, patch.object(saving, "DIR", there):
            self.assertEqual(cutscenes.weapon(), "Dual Blades")
            saving.save_demo(other=1)
            saving.save_demo(cutscene_weapon="Spear")
            self.assertEqual((cutscenes.weapon(), saving.load_demo()["other"]), ("Spear", 1))
            saving.save_demo(cutscene_weapon="Spoon")
            self.assertEqual(cutscenes.weapon(), "Dual Blades")
            saving.save_demo(cutscene_weapon="Staff")        # (gone: a Spear now)
            self.assertEqual(cutscenes.weapon(), "Spear")
        lines = story.with_weapon(story.OPENING.lines, "Spear")
        self.assertIn("Pine buys a spear anyway. The cheapest one on the stall.", [text for _, text in lines])
        self.assertEqual(len(lines), len(story.OPENING.lines))

    def test_every_weapon_has_its_holds_and_moves(self):
        app.Window((1100, 760))              # (pictures need a display)
        self.addCleanup(pygame.quit)
        for name in story.WEAPON_TEXT:
            for how in moves.HOLDS:
                held = moves.hold(name, how)
                self.assertIs(held[1], moves.hold(name, how)[1])         # (made once: they are drawn once)
                self.assertGreater(moves.tip(held)[0], 0)
            self.assertGreater(moves.arm(name)[0].get_width(), 2)
            for what in moves.MOVES:
                made = moves.move(name, what, .5, 2.)
                self.assertTrue(made, (name, what))
                self.assertIsNone(moves.perform(name, made, -.1))
                self.assertIsNone(moves.perform(name, made, attacks.length(made)))
                for n in range(int(attacks.length(made)*20)):
                    attacks.show(pygame.Surface((300, 200)), moves.perform(name, made, n/20, (60, 9)), 100, 100, 1)

    def test_a_point_stops_before_the_nose_whatever_is_pointed(self):
        lines = [(cutscenes.tui.Speaker("Clest"), "No.")]
        for name in story.WEAPON_TEXT:
            play = cutscenes.Play(lines, name)
            shot = stage.shot(stage.Act((lambda x: gestures.blade(x, "clest"),), {}, ("meadow",)), play, play.began+1)
            pose = shot.poses["clest"]
            self.assertEqual(shot.marks["clest"] + pose.dx - moves.tip(pose.hold)[0], shot.marks["pine"] + gestures.NOSE, name)

    def test_she_draws_her_weapon_before_she_uses_it(self):
        """In her hands, on her, or on the way: never from one to the other at once, unless it is dark and they are somewhere else then."""
        def state(pose, name):
            if pose.act:
                made = pose.act[3]
                return "way" if any(made.steps[0].pose is moves.move(name, how).steps[0].pose for how in ("draw", "stow")) else "hands"
            return "on her" if pose.hold and moves.free(pose.hold) else "hands"
        for quest, n, scene, lines in self.talks():
            act = cutscene.ACTS[scene]
            for name in story.WEAPON_TEXT:
                play, was, place = cutscenes.Play(lines, name, scene), None, None
                for line in range(act.since, len(lines)):
                    play.start(line)
                    for t in range(0, 180):
                        shot = stage.shot(act, play, play.began + t/30)
                        now = state(shot.poses["clest"], name)
                        if shot.set == place:
                            self.assertFalse({was, now} == {"hands", "on her"}, (scene, line, t/30, name))
                        was, place = now, shot.set

    def test_both_her_hands_are_free_while_she_carries_it(self):
        play = cutscenes.Play([(cutscenes.tui.Speaker("Clest"), "No.")], "Hammer")
        shot = stage.shot(stage.Act((lambda x: gestures.hand(x, "clest", 8, -8),), {}, ("meadow",)), play, play.began+1)
        pose = shot.poses["clest"]
        self.assertEqual((pose.hold, pose.away), (moves.rest("Hammer"), 1))
        self.assertTrue(moves.free(pose.hold))
        self.assertFalse(moves.free(moves.hold("Hammer", "point")))
        self.assertIsNone(moves.rest("Barehanded"))

    def test_the_list_knows_the_time_of_day_of_the_quest(self):
        self.assertEqual([look for _, _, look in cutscenes.SCENES["opening"].values()], ["dusk"]*2 + ["night"]*4)
        self.assertEqual([look for _, _, look in cutscenes.SCENES["bet"].values()], ["dawn", "day", "afternoon", "afternoon", "dusk", "dusk"])

    def test_the_whole_bet_is_cutscenes(self):
        quest = copy.deepcopy(next(q for q in QUESTS if q.id == "bet"))
        quest.game = Mock(starting_weapon="Spear")
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["cakeish"])
            quest.convo.seen = True
            quest.convo.add(story.bet_pond(quest.game))
            quest.step = 1
            (scene, lines, _), = cutscenes.staged(quest)
            self.assertEqual((scene, len(lines)), ("rivals", len(story.BET_POND)))
            self.assertTrue(any("a basic Spear resting on her shoulder" in text for _, text in lines))
            quest.convo.seen = True
            rest = quest.convo.lines[:]
            import game
            for found, name in ((9, "draw"), (0, "barely")):         # a real game: other words than in the list
                g = game.Game(seed=5)
                g.to_pond()
                g.features = lambda: [((n, 0), f"Thing {n}") for n in range(found)]
                quest.convo.lines[:] = rest
                quest.convo.seen = True
                quest.convo.add(story.bet_ending(g))
                quest.step = 2
                (scene, lines, look), = cutscenes.staged(quest)
                self.assertEqual((scene, len(lines), look), (name, 25, "afternoon"))
                self.assertEqual("Thing" in lines[6][1], found > 0)
            for step, talk, name in ((3, story.BET_COOKED, "caramel"), (4, story.BET_EATEN, "half")):
                quest.convo.seen = True
                quest.convo.add(talk)
                quest.step = step
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], [name])
            quest.convo.seen = True
            quest.convo.add(["Something else."])
            self.assertEqual(cutscenes.staged(quest), [])

    def test_the_whole_silver_debt_is_cutscenes(self):
        import game
        import lotus
        quest = copy.deepcopy(next(q for q in QUESTS if q.id == "silver_debt"))
        self.assertEqual(cutscenes.talk(quest, (0, "poor"))[4][1], "Still?!")
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            for copper in (0, 5, 700):                               # what they say depends on it
                g = game.Game(seed=5)
                g.copper = copper
                g.quests.finish("opening", g)
                g.quests.quests["silver_debt"] = q = copy.deepcopy(quest)
                story.silver_start(g)
                (scene, lines, _), = cutscenes.staged(q)
                self.assertEqual((scene, len(lines)), ("no money", len(cutscene.ACTS["no money"].lines)))
                g.clest.active_skills = {"r_petal_feint": 1}
                for n, name in enumerate(("rent", "a loan", "consume", "grown", "a new move", "thanks"), 1):
                    q.convo.seen = True
                    said = q.steps[n-1].lines
                    q.convo.add(said(g) if callable(said) else said)
                    q.step = n
                    self.assertEqual([scene for scene, *_ in cutscenes.staged(q)], [name])

    def test_the_whole_silvers_worth_is_cutscenes(self):
        quest = copy.deepcopy(next(q for q in QUESTS if q.id == "silver_worth"))
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["owed"])
            told = ((1, quest.steps[0].lines, ["no pearls"]), (1, story.PEARL_TRADE, ["back already"]), (2, story.PEARL_REPAID, ["square"]))
            for step, lines, scenes in told:
                quest.convo.seen = True
                quest.convo.add(lines)
                quest.step = step
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], scenes)
            quest.convo.seen = True          # all paid at the first visit
            quest.convo.add(story.PEARL_TRADE)
            quest.convo.add(story.PEARL_REPAID)
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["back already", "square"])

    def test_the_whole_honest_living_is_cutscenes(self):
        quest = copy.deepcopy(next(q for q in QUESTS if q.id == "honest_living"))
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["a plan"])
            for n, step in enumerate(quest.steps, 1):
                quest.convo.seen = True
                quest.convo.add(step.lines)
                quest.step = n
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], [cutscenes.SCENES["honest_living"][n][0]])

    def test_the_whole_east_road_is_cutscenes(self):
        quest = copy.deepcopy(gates.EAST_ROAD)
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["one loaf"])
            for n, step in enumerate(quest.steps, 1):
                quest.convo.seen = True
                quest.convo.add(step.lines)
                quest.step = n
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], [cutscenes.SCENES["east_road"][n][0]])

    def test_the_whole_looming_forest_is_cutscenes(self):
        quest = copy.deepcopy(next(q for q in QUESTS if q.id == "looming"))
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual(quest.convo.lines, [])                  # (it begins with Wren)
            for n, step in enumerate(quest.steps, 1):
                quest.convo.seen = True
                quest.convo.add(step.lines)
                quest.step = n
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], [cutscenes.SCENES["looming"][n][0]])

    def test_the_whole_strangers_is_cutscenes(self):
        import game
        g = game.Game(seed=5)
        g.quests.start("strangers", g)
        quest = g.quests["strangers"]
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["smoke"])
            for n, step in enumerate(quest.steps, 1):                # (which way the cart is depends on the game)
                quest.convo.seen = True
                quest.convo.add(step.lines(g) if callable(step.lines) else step.lines)
                quest.step = n
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], [cutscenes.SCENES["strangers"][n][0]])

    def test_the_whole_steel_is_cutscenes(self):
        import game
        from quests import story
        for bag, more in ({"Rock Essence": 1}, []), ({}, ["nothing"]):
            g = game.Game(seed=5)
            g.bag.items.clear()
            g.bag.items.update(bag)
            g.quests.start("steel", g)
            quest = g.quests["steel"]
            with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
                self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], ["a knife"])
                for n, (lines, scenes) in enumerate(((story.steel_lotus(g), ["an open slot"] + more), (story.STEEL_END, ["okay"])), 1):
                    quest.convo.seen = True
                    quest.convo.add(lines)
                    quest.step = n
                    self.assertEqual([scene for scene, *_ in cutscenes.staged(quest)], scenes)

    def test_the_whole_mire_is_cutscenes(self):
        import game
        from quests import mire, mire_lines
        g = game.Game(seed=5)
        g.quests.start("mire", g)
        quest, scenes = g.quests["mire"], cutscenes.SCENES["mire"]
        def said(*talks):
            quest.convo.add([line for talk in talks for line in talk])
            found = [scene for scene, *_ in cutscenes.staged(quest)]
            quest.convo.seen = True
            quest.convo.heard = len(quest.convo.lines)
            return found
        with patch.object(cutscenes.tui.core, "backend", Mock(skippable=False)):
            self.assertEqual(said(), [])                             # (it starts without a word)
            self.assertEqual(said(mire_lines.REST), ["day off"])
            for n, step in enumerate(quest.steps, 1):
                quest.step = n
                self.assertEqual(said(step.lines), [scenes[n][0]])
                if n == 5:                                           # ("again" is said again after "her hand")
                    self.assertEqual(said(mire_lines.LOST), ["his little face"])
                    for i, lines in enumerate(mire.LOSSES):
                        self.assertEqual(said(lines), [scenes[f"LOSS_{i}"][0]])
                        self.assertEqual(said(lines, mire_lines.STAKE), [scenes[f"LOSS_{i}"][0], "a stake"])

    def test_outside_looks_like_the_patch_they_are_on(self):
        from window import arena
        lines, w = [(cutscenes.tui.Speaker("Pine"), "That should do it.")], app.Window((1100, 760))
        self.addCleanup(pygame.quit)
        w.painter.open()
        def places(scene, patch):
            return cutscene.Stages.places(cutscenes.Play(lines, "Sword", scene, "day", patch))
        self.assertEqual(places("sticky", None), (("meadow", "day", "trees"),))
        self.assertEqual(places("a torch", "pond"), (("camp", "day", "pond"),))
        self.assertEqual(places("one loaf", "pond"), (("city", "day", None),))
        self.assertEqual({patch for *_, patch in places("boar", "pond")}, {None})
        for kind in arena.ARENAS:
            for look in stage.LAND:
                far, near = stage.field(130, 50, 41, look, kind)
                self.assertEqual(far.get_size(), near.get_size())

    def test_the_open_land_goes_on_without_a_seam(self):
        for w in (130, 240, 320):
            for look in stage.LAND:
                for layer in stage.meadow(w, 50, 41, look):
                    first, again = (pygame.image.tobytes(layer.subsurface((x, 0, w, 50)), "RGBA") for x in (0, layer.get_width() - w))
                    self.assertEqual(first, again)

    def test_the_menu_shows_the_quests_and_one_opens_at_a_time(self):
        quests = [q for q in QUESTS if q.id in cutscenes.SCENES]
        scr = cutscenes.tui.Screen(out=io.StringIO())
        with patch.object(scr, "size", return_value=(120, 14)):
            menu = cutscenes.Gallery(scr, quests)
            closed = [option.label for option in menu.options]
            self.assertEqual(closed, ["► " + q.title for q in quests])
            menu.options[4].fn()
            self.assertEqual([option.label.strip() for option in menu.options],
                             closed[:4] + ["▼ " + quests[4].title, "Play all"] + [name for _, name, _ in cutscenes.SCENES[quests[4].id].values()] + closed[5:])
            self.assertEqual((menu.index, menu.h, menu.top), (4, 14, 4))
            menu.options[1].fn()
            self.assertEqual(menu.selected.label, "▼ " + quests[1].title)
            self.assertEqual((menu.options[2].fn(), menu.picked), (-1, [0, 1, (2, "well"), 3, 4]))
            menu.options[1].fn()
            self.assertEqual([option.label for option in menu.options], closed)

    def test_nothing_of_the_face_is_left_in_the_shadow(self):
        import icons
        w = app.Window((1100, 760))
        self.addCleanup(pygame.quit)
        w.painter.open()
        for name in home.FACES:
            s = w.painter.homes.seated(w.painter.picture(icons.portrait(name, False), 1)[0].copy(), cutscene.Who(name, stage.upright(eyes="gone")))
            seen = {tuple(s.get_at((x, y))[:3]) for x in range(s.get_width()) for y in range(9)}
            self.assertFalse(seen & set(home.FACE), name)
            self.assertTrue({home.GLOOM[7], home.GLOOM[8]} <= seen, name)

    def test_everybody_can_be_drawn_in_every_pose_and_action(self):
        app.Window((1100, 760))
        self.addCleanup(pygame.quit)
        target = pygame.Surface((400, 300))
        for who, actions in figures.ACTIONS.items():
            for name, steps in actions.items():
                for left in (False, True):
                    for n in range(int(sum(step.long for step in steps)*20)):
                        pose = stage.upright(left=left)._replace(shape=steps[0].pose, act=(steps, n/20), mouth=n % 2 > 0)
                        figures.show(target, who, pose, 200, 150, 2, (1, 1, 1))


class WalkTests(unittest.TestCase):
    def test_nobody_walks_while_sitting(self):
        """However early Enter goes on to the next line."""
        import icons
        w = app.Window((1100, 760))
        self.addCleanup(pygame.quit)
        w.painter.open()
        stages, now, sat = w.painter.stages, 1000., []
        person = cutscene.Stages.person

        def drawn(stages, cells, name, pose, *how):
            if abs(stages.shot_marks[name]-stages.at[name]) > .4 and not pose.stand:
                sat.append((stages.play.scene, stages.play.line, name))
            return person(stages, cells, name, pose, *how)
        act = cutscene.Stages.act

        def acted(stages, target, shot, *how):
            stages.shot_marks = shot.marks
            act(stages, target, shot, *how)
        with patch.object(cutscene.Stages, "person", drawn), patch.object(cutscene.Stages, "act", acted), \
                patch.object(cutscene.sound, "play"):
            for quest in QUESTS:
                for n, (scene, _, look) in cutscenes.SCENES.get(quest.id, {}).items():
                    lines = cutscenes.talk(quest, n)
                    play = cutscenes.Play(lines, "Dual Blades", scene, look)
                    item = {"kind": "stage", "rows": 30, "live": play, "faces": {name: icons.portrait(name, False) for name in cutscene.ACTS[scene].cast}}
                    for line in range(len(lines)):
                        play.start(line)
                        play.began = now
                        for _ in range(12 if line % 2 else int((play.timed[line][3] + .6)*10)):
                            stages.draw(w.display, w.display.get_rect(), item, now, .1)
                            now += .1
        self.assertEqual(set(sat), set())


class HoldTests(unittest.TestCase):
    def setUp(self):
        self.window = app.Window((1100, 760))
        self.addCleanup(pygame.quit)
        self.now = 100.
        clock = patch.object(app.time, "monotonic", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)

    def key(self, kind):
        pygame.event.post(pygame.event.Event(kind, key=pygame.K_ESCAPE, mod=0, unicode=""))
        self.window.events()

    def test_a_tap_does_nothing_and_a_hold_skips_once(self):
        w = self.window
        w.skippable = True
        self.key(pygame.KEYDOWN)
        self.now += .3
        self.assertIsNone(w.skipping())
        self.key(pygame.KEYUP)
        self.assertTrue(w.keys.empty())
        self.key(pygame.KEYDOWN)
        self.now += 1
        self.assertAlmostEqual(w.skipping(), .5)
        self.now += .61
        w.skipping()
        self.assertEqual(w.keys.get_nowait(), "skip")
        w.skippable = False
        self.key(pygame.KEYDOWN)                 # it repeats: the next screen must not hear it
        self.assertTrue(w.keys.empty())
        self.key(pygame.KEYUP)
        self.key(pygame.KEYDOWN)
        self.assertEqual(w.keys.get_nowait(), "esc")


if __name__ == "__main__":
    unittest.main()
