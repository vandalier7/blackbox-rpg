"""The Lotus as a home in the game's own window: walking, what lights up, Enter."""
import math
import os
import random
import threading
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
try:
    import pygame
    from window import app
except ImportError:
    pygame = None

import game
import lotus
import tui
from items import cheats

if pygame:
    from testcontent import homehud
    from window import homeware
    from window.home import Growth, Homes
    from window.catalogue import CATALOGUE
    from window.homesounds import Ear
    from window.together import CHATS, Call, LONE, MEET, SCENES, SEATS, SOLO, Pat, Together
    from window.walk import BODY, Walker

WAYS = [{"up"}, {"down"}, {"left"}, {"right"}, {"up", "left"}, {"up", "right"}, {"down", "left"}, {"down", "right"}]


def options(unlocked=True):
    out = {label: tui.Option(label, lambda: None) for label in (*homehud.STATIONS, *homehud.HEARTH) if label != "Hearth"}
    if not unlocked:
        out["Craft"].fn = out["Alchemy"].fn = out["Enchant"].fn = None
    return out


@unittest.skipIf(pygame is None, "pygame is not installed")
class PlaceTests(unittest.TestCase):
    def places(self):
        for unlocked in (True, False):
            yield homehud.inside(options(unlocked))
        for rings in range(5):
            yield homehud.outside(options(), 0, rings)
            if rings:
                yield homehud.inside(options(), 0, rings, homehud.FIRST_EXTRAS)

    def test_nobody_starts_inside_of_something(self):
        for place in self.places():
            for who in place.people:
                self.assertFalse(who.stuck(place.room, place.solids), (place, who.name))

    def test_everything_can_be_walked_to_and_lights_up(self):
        for place in self.places():
            found, me = set(), place.played
            place.other().stroll = lambda *a: None
            place.other().a = place.other().b = -50
            seen, todo = set(), [(me.a, me.b)]
            while todo:                      # every spot that eight ways lead to
                a, b = todo.pop()
                for ways in WAYS:
                    me.a, me.b, me.va, me.vb = a, b, 0, 0
                    for _ in range(8):
                        place.step(.02, ways)
                    if place.front:
                        found.add(place.front)
                    self.assertFalse(me.stuck(place.room, place.solids))
                    key = round(me.a*5), round(me.b*5)
                    if key not in seen:
                        seen.add(key)
                        todo.append((me.a, me.b))
            self.assertEqual(found, set(place.spots))

    def test_a_long_walk_stays_out_of_everything(self):
        for place in self.places():
            rng, ways = random.Random(3), set()
            place.rng = random.Random(4)
            for i in range(6000):
                if i % 25 == 0:
                    ways = rng.choice(WAYS + [set()])
                if i % 400 == 0:
                    place.switch()
                place.step(1/60, ways)
                doorway = place.away or place.trip and place.trip.stage != "go"
                for who in [place.played] if doorway else place.people:
                    self.assertFalse(who.stuck(place.room, place.solids), (i, who.name, who.a, who.b))

    def test_what_is_behind_them_does_not_light_up(self):
        place = homehud.inside(options())
        me = place.played
        me.a, me.b, me.facing = 2.5, 1.3, (0, -1)
        place.look()
        self.assertEqual(place.front, "Cook")
        me.facing = 0, 1
        place.look()
        self.assertIsNone(place.front)

    def test_locked_stations_are_not_there(self):
        place = homehud.inside(options(False))
        self.assertNotIn("Craft", place.spots)
        self.assertNotIn("workbench", [t[0] for t in place.things])
        self.assertNotIn("still", [t[0] for t in place.things])

    def test_water_and_pads(self):
        place = homehud.outside(options())
        self.assertTrue(place.wet(5, 7))
        self.assertFalse(place.wet(6.5, 3.9))            # on a pad
        self.assertFalse(place.wet(.5, 5.5))             # on land
        self.assertEqual(place.height(5.5, 4), homehud.LIFT)     # before the door

    def test_a_ring_on_every_side_at_the_owners_levels(self):
        g = Mock()
        for lv, room, garden in ((1, 7, 9), (3, 7, 9), (4, 9, 9), (6, 9, 11), (8, 11, 11), (12, 11, 13), (16, 13, 13),
                                 (24, 13, 15), (32, 15, 15), (40, 15, 17)):
            g.pine.level = lv
            place = homehud.inside(options(), 0, lotus.rings(g, "Room"))
            self.assertEqual(place.room, (room, room))
            hearth = place.spots["Hearth"]
            self.assertEqual((hearth.a, hearth.b), (room/2, room/2))
            self.assertEqual(homehud.outside(options(), 0, lotus.rings(g, "Garden")).room, (garden, garden))

    def test_only_magical_things_are_brewed(self):
        self.assertLessEqual(game.ALCHEMY, set(game.CRAFT_RECIPES))
        for item in ("Health Potion", "Imp Horn Elixir", "Wisp Light Tonic"):
            self.assertTrue(game.GameScreen.is_brew(item))
        for item in ("Herb Poultice", "Muck Oil", "Spore Bomb", "Reed Smoke", "Resin Torch"):
            self.assertFalse(game.GameScreen.is_brew(item))

    def test_the_furniture_stays_where_it_is(self):
        first = {t[0]: t[2:] for t in homehud.inside(options()).things}
        for rings in range(1, 5):
            for name, _, a, b in homehud.inside(options(), 0, rings).things:
                if name not in ("mirror", "threshold"):
                    self.assertAlmostEqual(a-rings, first[name][0])
                    self.assertAlmostEqual(b-rings, first[name][1])

    def test_everything_placed_can_be_drawn(self):
        for place in self.places():
            for name, *_ in place.things:
                self.assertIn(name, homeware.WARES)

    def test_they_use_furniture_together_and_get_up_again(self):
        for name, a, b, make in (*((*extra, homehud.inside) for extra in homehud.FIRST_EXTRAS),
                                 *((*extra, homehud.outside) for extra in homehud.FIRST_OUTSIDE)):
            for scene in range(len(SCENES[name])):
                for played in (0, 1):
                    place = make(options(), played, 1, ((name, a, b),))
                    side = scene in LONE[name][1] if name in LONE else None      # (who sits is what the scene is about)
                    used = place.together = Together(name, a+1.5, b+1.5, place, side)
                    used.scene = scene
                    for _ in range(600):
                        place.step(.03, ())
                    self.assertTrue(all(who.pose for who in place.people), (name, scene))
                    if SCENES[name][scene][1] == float("inf"):
                        self.assertEqual(used.scene, scene)              # nothing ends a nap
                    place.step(.03, ("left",))
                    for _ in range(60):
                        place.step(.03, ())
                    self.assertIsNone(place.together)
                    for who in place.present:            # (one may have gone out already)
                        self.assertEqual((who.pose, who.z), (None, 0))
                        self.assertFalse(who.stuck(place.room, place.solids) and not place.trip)

    def test_one_of_them_can_have_it_alone(self):
        for name, a, b, make in (*((*extra, homehud.inside) for extra in homehud.FIRST_EXTRAS),
                                 *((*extra, homehud.outside) for extra in homehud.FIRST_OUTSIDE)):
            for played, who in enumerate(("clest", "pine")):
                for scene in range(len(SOLO[name][who])):
                    place = make(options(), played, 1, ((name, a, b),))
                    place.rng.seed(scene)
                    used = place.together = Together(name, a+1.5, b+1.5, place, alone=True)
                    used.scene, other = scene, place.other()
                    was, far = (other.a, other.b), 0
                    for _ in range(600):
                        place.step(.03, ())
                        far = max(far, math.dist(was, (other.a, other.b)))
                    self.assertTrue(place.played.pose, (name, who))
                    self.assertIsNone(other.pose)
                    self.assertGreater(far, .5)                          # (the other one goes about)
                    place.step(.03, ("left",))
                    for _ in range(60):
                        place.step(.03, ())
                    self.assertIsNone(place.together)
                    self.assertFalse(place.played.stuck(place.room, place.solids))

    def test_every_meeting_ends_by_itself(self):
        for place in (homehud.inside(options()), homehud.outside(options())):
            for scene in range(len(SCENES[MEET])):
                me, other = place.played, place.other()
                other.a, other.b = me.a, me.b                      # (side by side, as when you walk up)
                place.together = Together.meet(place)
                place.together.scene = scene
                for _ in range(900):
                    place.step(.03, ())
                self.assertIsNone(place.together)
                self.assertFalse(any(who.pose for who in place.people))

    def test_the_players_hand(self):
        place = homehud.inside(options())
        me = place.played
        place.patted = Pat(me)
        a, deepest = me.a, 0
        with patch.object(tui, "sfx"):
            for i in range(200):
                if i == 30:
                    place.patted.press()
                place.step(.02, ("left",) if place.patted else ())
                deepest = max(deepest, me.squish)
        self.assertEqual((deepest, round(me.a, 6), me.squish, me.pose, place.patted), (Pat.DEEP, a, 0, None, None))

    def test_the_outside_is_the_same_everywhere(self):
        self.assertEqual(homehud.outside(options()).things, homehud.outside(options()).things)


@unittest.skipIf(pygame is None, "pygame is not installed")
class HomeTests(unittest.TestCase):
    def setUp(self):
        self.window = app.Window((1280, 800))
        tui.core.backend = self.window
        self.addCleanup(setattr, tui.core, "backend", None)
        self.g = game.Game(seed=5)
        self.g.save_now = Mock()
        for name in ("sfx",):
            p = patch.object(tui, name)
            p.start()
            self.addCleanup(p.stop)

    def visit(self, act, **kw):
        """Run the Lotus in a thread, as the window does. act(home) from here."""
        homes, screen = [], tui.Screen()
        real = homehud.Home.run

        def run(home):
            homes.append(home)
            return real(home)
        failed = []

        def work():
            try:
                lotus.run(screen, self.g, wild=True, **kw)
            except BaseException as error:
                failed.append(error)
        with patch.object(homehud.Home, "run", run):
            thread = threading.Thread(target=work, daemon=True)
            thread.start()
            self.wait(lambda: homes and self.window.pulse or failed)
            if not failed:
                act(homes[0])
            thread.join(5)
        self.assertEqual(failed, [])
        self.assertFalse(thread.is_alive())
        self.assertIsNone(self.window.pulse)

    def wait(self, done):
        end = time.time() + 5
        while not done():
            self.assertLess(time.time(), end)
            time.sleep(.005)

    def press(self, key, down=True):
        kind = pygame.KEYDOWN if down else pygame.KEYUP
        pygame.event.post(pygame.event.Event(kind, key=key, unicode="", mod=0))
        self.window.events()

    def test_walk_to_the_stove_and_cook(self):
        cook = Mock()

        def act(home):
            me = home.place.played
            self.press(pygame.K_UP)
            for _ in range(90):
                self.window.beat(1/60)
            self.press(pygame.K_UP, False)
            me.a, me.b, me.facing = 2.5, 1.3, (0, -1)
            self.window.beat(1/60)
            self.assertEqual(home.place.label, ("Cook", True))
            self.window.frame()
            self.press(pygame.K_RETURN)
            self.wait(lambda: cook.called and self.window.pulse)
            self.press(pygame.K_ESCAPE)
        self.visit(act, cook=cook)
        cook.assert_called_once()

    def test_she_has_no_weapon_in_any_scene_at_home(self):
        from window import catalogue
        for name, scene, long, *_ in catalogue.CATALOGUE:
            for t in range(int(min(long, 30)*10)):
                for pose in scene(t/10, False)[:2] if scene.__code__.co_argcount > 1 else scene(t/10)[:2]:
                    if hasattr(pose, "armed"):
                        self.assertFalse(pose.armed or pose.hold, name)
                        self.assertIn(pose.act and pose.act[0], (None, "Barehanded"), name)

    def test_clest_has_her_weapon_only_in_the_scenes_that_use_it(self):
        from window import scenes, wield
        seen, around = [], wield.around

        def drawn(target, name, *more):
            seen.append(name)
            return around(target, name, *more)

        def act(home):
            clest = next(who for who in home.place.people if who.name == "clest")
            with patch.object(wield, "around", drawn):
                for pose, armed in ((None, False), (scenes.upright(), False), (scenes.upright(armed=True), True)):
                    seen.clear()
                    clest.pose = pose
                    self.window.frame()
                    self.assertEqual(any(seen), armed, pose)
            clest.pose = None
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_the_hearth_consumes_and_has_an_empty_seed_page(self):
        self.g.bag.add("Glowing Moss")
        seen = []
        real = tui.Menu.run

        def run(menu):
            seen.append((menu.title, [o.label for o in menu.options if isinstance(o, tui.Option)]))
            if menu.title == "Hearth":
                if len(seen) == 1:
                    menu.options[1].fn()             # Seed
                menu.options[0].fn()                 # Consume
                return homehud.BACK
            return -1 if menu.title in ("Seed", "Materials") else real(menu)

        def act(home):
            me = home.place.played
            me.a, me.b, me.facing = 3.5, 4.7, (0, -1)
            self.window.beat(1/60)
            self.assertEqual(home.place.label, ("Hearth", True))
            self.press(pygame.K_RETURN)
            self.wait(lambda: len(seen) == 3 and self.window.pulse)
            self.press(pygame.K_ESCAPE)
        with patch.object(tui.Menu, "run", run):
            self.visit(act)
        self.assertEqual([title for title, _ in seen], ["Hearth", "Seed", "Materials"])

    def test_the_lotus_levels_up(self):
        self.g.pine.level, before = 1, dict(self.g.pine.stats)["HP"][1]
        lotus.grant_xp(self.g, lotus.xp_to_next(1) + 4)
        self.assertEqual((lotus.level(self.g), lotus.state(self.g)["xp"]), (2, 4))
        self.assertEqual(self.g.pine.stats["HP"][1], before + lotus.LEVEL_GAIN["HP"])
        self.assertEqual(self.g.clest.skill_points, 1)

    def test_bonus_points_every_five_levels_once(self):
        g = self.g
        g.pine.level, g.clest.points = 4, 0
        lotus.state(g)["xp"] = 0
        lotus.grant_xp(g, lotus.xp_to_next(4))
        self.assertEqual(g.clest.points, 3 + 2)
        self.assertEqual(lotus.pay_bonuses(g), 0)
        lotus.state(g).pop("bonuses")                # a save from before there were any
        g.pine.level = 12
        self.assertEqual((lotus.pay_bonuses(g), lotus.pay_bonuses(g)), (4, 0))
        self.assertEqual(lotus.pine_points(g), 11*3 + 4)

    def test_the_bloom_shows_what_each_level_gives(self):
        gives = {lv: lotus.rewards(lv) for lv in range(1, 41)}
        self.assertEqual(gives[1], {"usual": [], "left": [], "right": []})
        self.assertEqual({lv for lv in gives if "Room +1" in gives[lv]["left"]}, {4, 8, 16, 32})
        self.assertEqual({lv for lv in gives if "Garden +1" in gives[lv]["right"]}, {6, 12, 24, 40})
        roots = [lv for lv in gives if lotus.HEARTROOT in gives[lv]["right"]]
        self.assertEqual((len(roots), roots[0], roots[-1]), (12, 3, 36))     # four stations, three upgrades each
        self.assertEqual({lv for lv in gives if "+1 spell slot" in gives[lv]["right"]}, {7, 14, 21, 28})
        self.assertTrue(all(len(gives[lv][side]) < 3 for lv in gives for side in ("left", "right")))
        self.assertIn("+2 points", gives[10]["left"])

    def test_walking_along_the_rewards(self):
        import io
        from testcontent import lotusmenus
        backend, tui.core.backend = tui.core.backend, None       # (the terminal draws it itself)
        try:
            scr = tui.Screen(out=io.StringIO())
            bloom = lotusmenus.BloomPanel(scr, lambda: (9, 45, 60), lotus.xp_to_next, lotus.rewards,
                                          lambda: ("", ""), layout=lambda c, r: (0, 0, 78, 40))
            self.assertEqual(bloom.where(), (9.5, 10.15))
            bloom.selected, bloom.focus = (10, -1), True
            self.assertEqual(list(bloom.gifts(10)), [-3, -2, -1, 1, 2])
            self.assertTrue(bloom.move("left") and bloom.move("left"))
            self.assertEqual(bloom.selected, (10, -3))
            self.assertFalse(bloom.move("left"))                 # (back to the materials)
            self.assertTrue(bloom.move("down"))
            self.assertEqual(bloom.selected, (11, -1))
            bloom.selected = 2, 1
            self.assertFalse(bloom.move("up"))
            bloom.draw()
        finally:
            tui.core.backend = backend

    def test_level_up_sounds_when_the_flower_opens(self):
        from testcontent import lotusmenus
        backend, tui.core.backend = tui.core.backend, None
        heard, before = [], tui.core.on_sound
        try:
            tui.core.on_sound = heard.append
            for start, end in (((9, 45), (10, 0)), ((9, 45), (10, 30)), ((2, 0), (5, 0))):
                have = [*start, 0]
                bloom = lotusmenus.BloomPanel(tui.Screen(out=io.StringIO()), lambda: tuple(have), lotus.xp_to_next,
                                              lotus.rewards, lambda: ("", ""), layout=lambda c, r: (0, 0, 78, 40))
                have[:2] = end
                heard.clear()
                frames = 0
                while bloom.shown < end[0]:
                    self.assertEqual(heard, [])
                    bloom.step(1/60, frames/60)
                    frames += 1
                self.assertEqual(heard, ["quest"])               # (in the very step that opens it, once)
                self.assertLess(frames/60, 1.6)
                for i in range(120):
                    bloom.step(1/60, 9)
                self.assertEqual((bloom.shown, heard), (bloom.where()[0], ["quest"]))
        finally:
            tui.core.backend, tui.core.on_sound = backend, before

    def test_enter_sits_down_and_h_pats(self):
        lotus.state(self.g)["furniture"] = {"couch": None}
        self.g.pine.level = 5
        lotus.saw_rings(self.g, "Room", 1)

        def act(home):
            me, other = home.place.people
            other.rest = 99
            me.a, me.b, me.facing = 6.6, 3.2, (1, 0)
            self.window.beat(1/60)
            self.assertEqual(home.place.label, ("Low table", True))
            self.press(pygame.K_RETURN)
            self.wait(lambda: home.place.together)
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_h, unicode="h", mod=0))
            self.window.events()
            self.wait(lambda: home.place.patted)
            for i in range(400):
                self.window.beat(1/60)
                if i % 20 == 0:
                    self.window.frame()
            self.assertTrue(me.pose)
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def place(self, *extra):
        place = homehud.inside(options(), 0, 2, extra)
        place.other().rest = 1e9
        return place

    def go(self, place, until, most=2000):
        for _ in range(most):
            place.step(.02, ())
            if until():
                return
        self.fail("it never came to that")

    def test_a_call_brings_the_other_one_over(self):
        from window.together import CHATS, MEET, Call
        place = self.place()
        me, other = place.people
        me.a, me.b, other.a, other.b = 8.4, 4.5, 2.5, 4.4
        place.call = Call(place)
        self.go(place, lambda: place.together)
        self.assertEqual((place.together.name, place.together.book, place.call), (MEET, CHATS, None))
        self.go(place, lambda: not place.together)
        self.assertEqual((me.pose, other.pose, other.z), (None, None, 0))
        self.assertIsNotNone(place.said)

    def test_alone_they_wait_and_the_other_one_may_say_no(self):
        from window.together import REST, SCENES, SOLO, Call, Together
        for name, a, b in (("couch", -1, 6), ("table", 6, 1), ("stool", 6, 4)):
            place = self.place((name, a, b))
            me, other = place.people
            x, y = next((x, y) for what, _, x, y in place.things if what == name)
            tg = place.together = Together(name, x, y, place, alone=True)
            self.go(place, lambda: tg.settled)
            self.assertFalse(tg.playing)
            tg.act(place.rng)
            self.assertTrue(tg.playing)
            place.call = Call(place)
            place.call.yes = False
            self.assertFalse(tg.playing)
            self.go(place, lambda: not place.call)
            self.assertTrue(tg.alone and place.refused)
            self.assertIsNone(other.pose)
            self.go(place, lambda: tg.playing, int(REST/.02)+5)      # (by itself, after a while)
            self.assertIs(tg.book, SOLO[name]["clest"])
            place.call = Call(place)
            self.assertTrue(place.call.yes)                  # never no twice in a row
            self.go(place, lambda: len(tg.parts) == 2 and all(p.stage == "sit" for p in tg.parts.values()))
            self.assertIs(tg.book, SCENES[name])
            self.go(place, lambda: tg.t > 1)
            place.step(.02, ("left",))
            self.go(place, lambda: not place.together)

    def test_nobody_flies_to_the_furniture(self):
        import random
        from window.together import HOP, Together
        from window.walk import SPEED
        rng = random.Random(3)
        for out, name, a, b in ((False, "couch", -1, 6), (False, "table", 6, 1), (False, "stool", 6, 4), (True, "bath", 8, 0)):
            for n in range(12):
                place = (homehud.outside if out else homehud.inside)(options(), n % 2, 1, ((name, a, b),))
                place.rng = rng
                for who in place.people:
                    place.somewhere(who)
                x, y = next((x, y) for what, _, x, y in place.things if what == name)
                tg = place.together = Together(name, x, y, place)
                was = {who: (who.a, who.b) for who in place.people}
                for _ in range(1500):
                    place.step(.02, ())
                    for who, part in tg.parts.items():
                        far = math.dist(was[who], (who.a, who.b))
                        if part.stage == "go":
                            self.assertLessEqual(far, SPEED*.02+1e-6)
                        if part.start:       # the hop itself is a short one
                            self.assertLess(math.dist(*part.start), 1.7, (name, n, who.name))
                        was[who] = who.a, who.b
                    if all(p.stage == "sit" for p in tg.parts.values()):
                        break
                else:
                    self.fail((name, n, [(w.name, w.a, w.b, p.stage) for w, p in tg.parts.items()]))

    def test_the_farther_away_the_less_they_join(self):
        place = self.place()
        me, other = place.people
        me.a, me.b, shares = 8.5, 5.5, []
        for a, b in ((8.4, 6.6), (8.5, 9.5), (2.5, 9.5), (.5, .5)):
            other.a, other.b = a, b
            shares.append(sum(place.joins() for _ in range(600))/600)
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertGreater(shares[0], .75)
        self.assertLess(shares[-1], .2)
        place.gone()
        self.assertFalse(any(place.joins() for _ in range(100)))

    def test_the_other_one_goes_out_and_comes_back(self):
        for make in (homehud.inside, homehud.outside):
            place = make(options(), 0, 1)
            other = place.other()
            other.rest = 1e9
            place.leave()
            self.go(place, lambda: place.away)
            self.assertEqual(place.present, [place.played])
            self.assertNotEqual(place.front, homehud.MEET)
            place.back = .1
            self.go(place, lambda: not place.away and not place.trip)
            self.assertEqual((other.shown, other.z), (1, 0))
            self.assertFalse(other.stuck(place.room, place.solids))

    def test_a_call_reaches_the_other_side_of_the_door(self):
        from window.together import CHATS, Call, Together
        place = self.place(("stool", 6, 4))
        me, other = place.people
        me.a, me.b = 9.5, 4.5
        place.gone()
        place.call = Call(place)
        self.go(place, lambda: place.together)
        self.assertIs(place.together.book, CHATS)
        for yes in (False, True):
            place = self.place(("stool", 6, 4))
            x, y = next((x, y) for what, _, x, y in place.things if what == "stool")
            tg = place.together = Together("stool", x, y, place, alone=True)
            place.gone()
            self.go(place, lambda: tg.settled)
            place.call = Call(place)
            place.call.yes = yes
            self.go(place, lambda: not place.call)
            self.assertEqual((place.away, bool(tg.alone)), (not yes, not yes))
            if yes:
                self.go(place, lambda: len(tg.parts) == 2 and all(p.stage == "sit" for p in tg.parts.values()))

    def test_tab_goes_to_wherever_they_are(self):
        def act(home):
            clest = home.place.played
            home.place.people[1].rest = 1e9
            home.through_the_door()
            self.assertTrue(home.place.out and home.place.away)
            clest = home.place.played
            stood = clest.a, clest.b = 7.2, 4.1
            self.press(pygame.K_TAB)
            self.wait(lambda: home.place.played.name == "pine")
            self.assertTrue(not home.place.out and home.place.away)
            self.assertFalse(home.place.played.stuck(home.place.room, home.place.solids))
            home.swap()
            self.assertEqual((home.place.played.name, home.place.out), ("clest", True))
            self.assertEqual((home.place.played.a, home.place.played.b), stood)
            home.place.arrive()
            while home.place.trip:
                home.place.step(.02, ())
            self.assertFalse(home.place.away)
            home.swap()                                      # they are right here
            self.assertEqual((home.place.played.name, home.place.out), ("pine", True))
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def listen(self, place):
        """What it sounds like: a list that fills up while place steps."""
        heard = []
        place.ear = Ear(lambda name, volume: heard.append(name))
        return heard

    def test_every_scene_has_its_sounds(self):
        books = [(name, None, SCENES[name]) for name in SCENES] + [(MEET, None, CHATS)]
        books += [(name, who, book) for name in SOLO for who, book in SOLO[name].items()]
        files = set(os.listdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sounds")))
        for name, alone, book in books:
            for i, (_, length) in enumerate(book):
                place = homehud.outside(options(), alone == "pine", 1, homehud.FIRST_OUTSIDE) if name == "bath" else \
                    homehud.inside(options(), alone == "pine", 1, homehud.FIRST_EXTRAS)
                place.other().rest = 1e9
                a, b = (0, 0) if name == MEET else next((a, b) for thing, _, a, b in place.things if thing == name)
                tg = place.together = Together(name, a, b, place, alone=bool(alone), book=book)
                tg.scene, tg.playing = i, True
                for who, part in tg.parts.items():
                    part.stage = "sit"
                    who.a, who.b, who.z = part.seat.a, part.seat.b, part.seat.z
                heard = self.listen(place)
                for _ in range(int(min(length, 12)/.03) - 2):
                    place.step(.03, ())
                self.assertTrue(heard, (name, alone, i))
                self.assertLess(len(heard), 7*min(length, 12), (name, alone, i))
                self.assertFalse({f"{sound}.wav" for sound in heard} - files, (name, alone, i))

    def test_the_call_the_door_and_the_hand_are_heard(self):
        place = homehud.inside(options(), 0, 1, homehud.FIRST_EXTRAS)
        heard = self.listen(place)
        place.call = Call(place)
        place.step(.03, ())
        self.assertIn("home_clest_call", heard)
        place.trip = Mock(stage="leave")
        place.ear.hear(place, .03)
        self.assertIn("home_door", heard)

    def test_every_scene_can_be_drawn(self):
        for e in CATALOGUE:                  # those the game doesn't play at the moment, too
            for t in range(int(min(e.long, 14)*10)):
                if e.who.endswith("alone"):
                    self.assertEqual(len(e.scene(t/10, e.who == "pine alone")), 2)
                    continue
                for swap in (e.who == "pine",) if e.where == "stool" else (False, True) if e.where == "couch" else (None,):
                    her, him, _ = e.scene(t/10) if swap is None else e.scene(t/10, swap)
                    self.assertTrue(her.thin and him.thin)

    def test_the_catalogue_has_every_scene_and_the_game_no_sweet_one(self):
        places = {"meet", "call", "couch", "table", "bath", "stool"}
        played = {scene for book in (*SCENES.values(), CHATS, *(b for one in SOLO.values() for b in one.values())) for scene, _ in book}
        for e in CATALOGUE:
            self.assertIn(e.where, places)
            self.assertIn(e.kind, ("awkward", "playful", "quiet", "sweet"))
            self.assertEqual(e.scene in played, e.used, e.name)
            self.assertFalse(e.used and e.kind == "sweet", e.name)
        for book in (*SCENES.values(), CHATS, *(b for one in SOLO.values() for b in one.values())):
            self.assertTrue(book)

    def test_what_needs_more_closeness_waits(self):
        place = homehud.inside(options())
        place.close = 1
        with patch.dict("window.together.NEEDS", {SCENES[MEET][0][0]: 3}):
            self.assertNotIn(0, Together.meet(place).scenes)
            place.close = 3
            self.assertIn(0, Together.meet(place).scenes)

    def test_closeness_follows_the_story_but_does_not_show_yet(self):
        self.assertEqual(lotus.closeness(self.g), (1, 0))
        for quest in self.g.quests.quests.values():
            quest.state = "done"
        self.assertGreater(lotus.closeness(self.g)[0], 2)
        self.visit(lambda home: (self.assertIsNone(home.place.bond), self.press(pygame.K_ESCAPE)))

    def test_out_of_the_door_and_away(self):
        def act(home):
            me = home.place.played
            me.a, me.b, me.facing = 6.6, 3.5, (1, 0)
            self.window.beat(1/60)
            self.assertEqual(home.place.front, homehud.DOOR)
            self.press(pygame.K_TAB)                     # Pine goes first
            self.wait(lambda: home.place.played.name == "pine")
            home.place.people[1].a, home.place.people[1].b, home.place.people[1].facing = 6.6, 3.5, (1, 0)
            home.place.people[0].a = 3
            self.window.beat(1/60)
            self.press(pygame.K_RETURN)
            self.wait(lambda: home.place.out)
            self.assertEqual(home.place.played.name, "pine")
            self.window.beat(1/60)
            self.window.frame()
            lamp = home.place.spots["Leave"]
            me = home.place.played
            me.a, me.b, me.facing = lamp.a0-.3, (lamp.b0+lamp.b1)/2, (1, 0)
            self.window.beat(1/60)
            self.assertEqual(home.place.front, "Leave")
            self.press(pygame.K_RETURN)
        self.visit(act)

    def test_a_quest_can_keep_a_station_shut(self):
        self.g.mods.add("lotus.service.allowed", source="test", fn=lambda ok, ctx: ctx["service"] == "Skills")

        def act(home):
            me = home.place.played
            me.a, me.b, me.facing = .4, 3.5, (-1, 0)
            self.window.beat(1/60)
            self.assertEqual(home.place.label, ("Skills", True))
            me.a, me.b, me.facing = 1.3, 1.5, (-1, 0)
            self.window.beat(1/60)
            self.assertEqual(home.place.label, ("Sleep", False))
            self.press(pygame.K_RETURN)
            self.press(pygame.K_ESCAPE)
        with patch.object(self.g, "spend") as spend:
            self.visit(act)
        spend.assert_not_called()

    def test_the_room_grows_right_after_the_level_up(self):
        self.g.pine.level = 3

        def act(home):
            me = home.place.played
            me.a, me.b = 5., 5.2
            home.options["Sleep"] = tui.Option("Sleep", lambda: setattr(self.g.pine, "level", 4))
            home.use("Sleep")
            self.assertEqual(home.place.room, (9, 9))
            self.assertEqual((home.place.played.a, home.place.played.b), (6., 6.2))
            self.assertEqual(self.window.pulse, home.place.step)
            self.assertEqual(home.place.growth.rings, 1)
            home.place.ready = lambda: True
            for _ in range(20):
                home.place.step(.05, {"left"})
            self.assertEqual(me.a, 5.)                   # (everybody watches)
            self.assertEqual(lotus.rings_seen(self.g, "Room"), 0)
            self.assertEqual(home.build(False).growth.rings, 1)      # not to its end: it would play again
            while home.place.growth:
                home.place.step(.05, ())
            self.assertEqual(lotus.rings_seen(self.g, "Room"), 1)
            self.assertIsNone(home.build(False).growth)
            self.assertIsNone(home.build(True).growth)
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_tiles_chime_as_they_come_and_climb(self):
        for rings, size in ((1, 9), (4, 15)):
            growth, notes = Growth(rings, size), []
            while not growth.over:
                growth.step(.016)
                note = growth.chime()
                if note:
                    notes.append((growth.t, note))
            self.assertEqual(growth.whens, [])
            self.assertTrue(8 < len(notes) < 45)
            self.assertTrue(all(b[0]-a[0] >= growth.GAP for a, b in zip(notes, notes[1:])))
            self.assertLess(notes[0][1], 3)
            self.assertGreater(notes[-1][1], 6)
            for note in range(1, growth.NOTES+1):
                self.assertTrue(os.path.exists(f"sounds/home_tile{note}.wav"))

    def choose(self, now, name):
        """Point an Arranging at a piece."""
        a, b = next(t[2:] for t in now.home.place.things if homeware.base(t[0]) == name)
        now.a, now.b = int(a) - now.home.place.rings, int(b) - now.home.place.rings
        return now

    def test_where_furniture_fits(self):
        self.g.pine.level = 5
        lotus.saw_rings(self.g, "Room", 1)

        def act(home):
            home.arrange()
            now = self.choose(home.place.arranging, "couch")
            now.key("enter")
            self.assertEqual((now.name, now.held, now.why), ("couch", True, None))
            self.assertEqual(now.problem(3, 3), "Something is there.")
            self.assertEqual(now.problem(7, 3), "It blocks the door.")
            self.assertEqual(now.problem(-1, 3), "It blocks the way to the mirror.")
            for way in range(2):             # they really can use all of it wherever it fits
                now.way = way
                (a0, a1), (b0, b1) = now.range()
                good = [(a, b) for a in range(a0, a1+1) for b in range(b0, b1+1) if not now.problem(a, b)]
                self.assertGreater(len(good), 5)
                for spot in good:
                    place = home.build(False, extra=(now.ware, *spot), without="couch")
                    for name in ("couch", "table", "stool"):
                        thing = next(t for t in place.things if homeware.base(t[0]) == name)
                        place.together = Together(thing[0], *thing[2:], place)
                        for _ in range(260):
                            place.step(.04, ())
                        self.assertTrue(all(p.stage == "sit" for p in place.together.parts.values()), (way, spot, name))
                        place.together = None
                        for who in place.people:
                            who.pose, who.z = None, 0
                        place.aside()
            now.key("esc")
            now.key("esc")
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_moving_furniture_and_putting_it_away(self):
        self.g.pine.level = 5
        lotus.saw_rings(self.g, "Room", 1)

        def there(place):
            return {homeware.base(name): (homeware.turn(name), a-1.5, b-1.5) for name, _, a, b in place.things
                    if homeware.base(name) in homehud.PIECES}

        def act(home):
            before = there(home.place)
            self.assertEqual(before["nest"], (0, 0, 0))
            self.window.keys.put("f")
            self.wait(lambda: home.place.arranging)
            now = self.choose(home.place.arranging, "couch")
            self.assertEqual(now.under()[1], "Moss couch")
            now.key("enter")
            now.key("right")                     # it hangs over the next tile, but isn't there yet
            self.assertNotIn("couch", there(home.place))
            now.key("r")
            self.assertEqual((now.way, now.size()), (1, (2, 1)))
            spot = next((a, b) for a in range(1, 6) for b in range(-1, 7) if not now.problem(a, b))
            now.go(*spot)
            me = home.place.played               # somebody is in the way
            me.a, me.b = spot[0]+1.5, spot[1]+1.5
            now.key("enter")
            self.assertFalse(now.held)
            self.assertEqual(there(home.place)["couch"], (1, *spot))
            self.assertFalse(home.place.played.stuck(home.place.room, home.place.solids))
            now.key("enter")
            now.key("x")                         # away with it
            self.assertEqual((now.held, now.stored()), (False, ["couch"]))
            self.assertNotIn("couch", there(home.place))
            self.choose(now, "table").key("enter")
            now.key("right")
            now.key("esc")                       # the table goes back
            self.assertEqual(there(home.place), {k: v for k, v in before.items() if k != "couch"})
            now.key("tab")
            self.assertEqual((now.name, now.held, now.why), ("couch", True, None))      # out of storage, to a free spot
            now.key("enter")
            self.assertIn("couch", there(home.place))
            self.choose(now, "nest").key("enter")            # the bed is a station: it moves, but stays out
            now.key("x")
            self.assertTrue(now.held)
            now.key("r")
            now.go(0, 0)
            self.assertIsNone(now.why)
            now.key("enter")
            self.assertEqual(there(home.build(False))["nest"], (1, 0, 0))
            self.assertEqual(next(t[1] for t in home.place.things if t[0] == "nest@1"), "Sleep")
            self.g.save_now.reset_mock()
            now.key("esc")
            self.g.save_now.assert_called_once()
            self.assertIsNone(home.place.arranging)
            self.assertEqual(self.window.pulse, home.place.step)
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_a_station_works_wherever_it_stands(self):
        self.g.pine.level = 5
        lotus.saw_rings(self.g, "Room", 1)
        lotus.state(self.g)["furniture"] = {"cookfire": [2, -1, 1], "dummy": [1, 7, 3]}

        def act(home):
            names = {t[0]: t[1] for t in home.place.things}
            self.assertEqual((names["cookfire@1"], names["dummy@1"]), ("Cook", "Attributes"))
            self.assertIn("Cook", home.place.spots)
            self.assertEqual(home.furniture(False)["nest"], [0, 0, 0])
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_the_piece_in_their_hands_is_shown_as_it_is_turned(self):
        self.g.pine.level = 5
        lotus.saw_rings(self.g, "Room", 1)
        self.window.painter.open()

        def act(home):
            home.arrange()
            now = self.choose(home.place.arranging, "couch")
            now.key("enter")
            homes, seen = Homes(self.window.painter), []
            for _ in range(3):
                target = pygame.Surface((400, 300))
                item = home.item(home.place)
                homes.carry(target, item, homes.stage(item), now.look, home.place, 0, 0, 1, 0)
                seen.append(pygame.image.tobytes(target, "RGB"))
                now.key("r")
            self.assertNotEqual(seen[0], seen[1])
            self.assertEqual(seen[0], seen[2])           # only its two front sides
            now.key("esc")
            now.key("esc")
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_a_key_in_the_middle_of_a_frame(self):
        """The game's thread sets a piece down, or stops arranging, while the
        window's thread draws it (a crash of 2026-12-25)."""
        self.g.pine.level = 5
        lotus.saw_rings(self.g, "Room", 1)
        self.window.painter.open()

        def act(home):
            homes = Homes(self.window.painter)
            target = pygame.Surface((800, 600))
            for last in (["enter"], ["esc"], ["esc", "esc"], ["x"]):
                home.arrange()
                now = self.choose(home.place.arranging, "couch")
                now.key("enter")
                self.assertTrue(now.look.held)
                place, item = home.place, home.item(home.place)
                squares, keys = homes.squares, list(last)

                def meanwhile(*args, **more):
                    while keys:
                        now.key(keys.pop(0))
                    place.arranging = None
                    return squares(*args, **more)
                with patch.object(homes, "squares", meanwhile):
                    homes.draw(target, target.get_rect(), item, 1., .02)
                self.assertFalse(now.look.held)
                if home.place.arranging:
                    home.arranged()
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_the_bath_stays_on_dry_ground(self):
        def act(home):
            home.through_the_door()
            home.arrange()
            now = self.choose(home.place.arranging, "bath")
            now.key("enter")
            self.assertIsNone(now.problem(8, 0))
            self.assertEqual(now.problem(4, 7), "It needs dry ground.")
            self.assertEqual(now.problem(3, 3), "Something is there.")
            self.assertEqual(now.problem(1, 7), "Something is there.")
            now.key("esc")
            now.key("esc")
            home.through_the_door()
            self.assertEqual(set(home.furniture(False)) & set(homehud.EXTRAS), set())        # not in the first small room
            self.press(pygame.K_ESCAPE)
        self.visit(act)

    def test_turned_scenes_are_the_same_in_the_mirror(self):
        for name in SEATS:
            for way in range(4 if homeware.BACKS[name][1] else 2):
                ware = homeware.turned(name, way)
                make = homehud.outside if name == "bath" else homehud.inside
                for scene in range(len(SCENES[name])):
                    place = make(options(), 0, 3, ((ware, 7, 7) if name != "bath" else (ware, 8, -2),))
                    a, b = next(t[2:] for t in place.things if t[0] == ware)
                    side = scene in LONE[name][1] if name in LONE else None
                    used = place.together = Together(ware, a, b, place, side)
                    used.scene = scene
                    for _ in range(330):
                        place.step(.03, ())
                    self.assertTrue(all(who.pose for who in place.people), (ware, scene))
                    self.assertIsInstance(used.props, list)

    def test_the_cheat_is_worth_exactly_one_level(self):
        item = cheats.LEVEL
        for level, xp in ((1, 0), (3, 7.35), (12, 0.1)):
            self.g.pine.level, lotus.state(self.g)["xp"] = level, xp
            worth = lotus.batch_xp(self.g, [(item, "Legendary")]*2)
            self.assertAlmostEqual(worth, lotus.xp_to_next(level) - xp + lotus.xp_to_next(level+1))
            for more in (1, 2):
                self.assertEqual(lotus.consume(self.g, item, "Legendary")[1], 1)
                self.assertEqual((self.g.pine.level, lotus.state(self.g)["xp"]), (level+more, 0))

    def test_a_save_at_their_lotus_opens_inside(self):
        screen = game.GameScreen.__new__(game.GameScreen)
        screen.game = self.g
        with patch.object(self.g, "at_wild_lotus", return_value=True), patch.object(self.g, "wild_lotus_allowed", return_value=True):
            self.g.city = None
            for claimed in (True, False):
                self.g.world.here.lotus_claimed = claimed
                self.assertEqual(screen.at_home(), claimed)

    def test_keys_let_go_while_the_window_is_away(self):
        self.press(pygame.K_LEFT)
        self.assertTrue(self.window.held)
        pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        self.window.events()
        self.assertFalse(self.window.held)

    def test_pictures_can_be_made_ahead(self):
        painter = self.window.painter
        painter.open()
        for place, extra in ((homehud.inside(options()), {"inside": homehud.ROOM}),
                             (homehud.outside(options()), {"outside": homehud.pool()})):
            item = {"kind": "home", "look": "night", "things": place.things, "faces": {}, "live": place, **extra}
            hash(painter.sign(item, (100, 40)))
            self.assertGreater(len(list(painter.prepare(item, (100, 40)))), 5)


if __name__ == "__main__":
    unittest.main()
