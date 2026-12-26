"""Clest's own attacks (window/attacks.py), and how a battle plays them."""
import dataclasses
import io
import itertools
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

import combat
import sound
import testing
import tui
from effects.body import Body
from testcontent import squads
from window import app, attacks, poses, wield

WEAPONS = [name for name in wield.LOOKS if attacks.of(name)]


class Attacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.window = app.Window((1280, 800))
        cls.before, tui.core.backend = tui.core.backend, cls.window
        cls.addClassCleanup(lambda: setattr(tui.core, "backend", cls.before))

    def test_every_class_has_one(self):
        self.assertEqual(set(wield.LOOKS), set(WEAPONS))
        self.assertIs(attacks.of("Thornbrand"), attacks.ATTACKS["Sword"])

    def test_all_poses_can_be_drawn_and_nothing_is_cut_off(self):
        for name in WEAPONS:
            for step in attacks.of(name).steps:
                s, _ = attacks.posed(step.pose, name)
                box = s.get_bounding_rect()
                self.assertTrue(0 < box.left and 0 < box.top and box.right < s.get_width() and box.bottom < s.get_height(),
                                (name, step.what))

    def test_each_hits_once_lands_in_time_and_ends_in_a_recovery(self):
        for name in WEAPONS:
            steps = attacks.of(name).steps
            self.assertEqual(steps[-1].what, "recover", name)
            for step in steps:
                self.assertEqual(step.land is not None, step.what == "hit", name)
                self.assertLess(step.land or 0, step.long, name)

    def test_the_poses_of_the_combos_can_be_drawn_and_all_openers_fit_their_final_hit(self):
        for name, openers in attacks.COMBOS.items():
            for attack in openers:
                self.assertEqual((attack.far, attack.ranged), (attacks.of(name).far, attacks.of(name).ranged), name)
                self.assertEqual(attack.steps[-1].what, "recover", name)
                for step in attack.steps + ((attack.loads,) if isinstance(attack.loads, attacks.Step) else ()):
                    s, _ = attacks.posed(step.pose, name)
                    box = s.get_bounding_rect()
                    self.assertTrue(0 < box.left and 0 < box.top and box.right < s.get_width() and box.bottom < s.get_height(), name)

    def test_combos_join_at_the_recovery_or_at_the_hit(self):
        sword = attacks.ATTACKS["Sword"]
        names = lambda: [s.what for _, steps in attacks.string("Sword", 3) for s in steps]
        with patch.dict(attacks.COMBOS, clear=True):
            self.assertEqual(names(), ["prepare", "hit", "recover"]*3)
        opener = dataclasses.replace(sword, loads=False)
        with patch.dict(attacks.COMBOS, Sword=(opener, opener)):
            self.assertEqual(names(), ["prepare", "hit", "recover", "hit", "recover", "hit", "recover"])
        with patch.dict(attacks.COMBOS, Sword=(sword, dataclasses.replace(opener, joins="hit"))):
            self.assertEqual(names(), ["prepare", "hit", "recover", "prepare", "hit", "hit", "recover"])

    def test_an_opener_can_have_the_next_one_load_differently(self):
        pull = attacks.Step("prepare", attacks.sword_low, .4)
        with patch.dict(attacks.COMBOS, Sword=(dataclasses.replace(attacks.ATTACKS["Sword"], loads=pull),)):
            first, final = (steps for _, steps in attacks.string("Sword", 2))
        self.assertIs(final[0], pull)
        self.assertEqual(final[1:], attacks.of("Sword").steps[1:])
        self.assertEqual(first, attacks.of("Sword").steps)

    def test_the_arcs_end_at_the_point_of_the_blade(self):
        rows = [(name, row) for name in ("Sword", "Greatsword") for row in attacks.string(name, 1) + attacks.string(name, 2)]
        rows += [(name, attacks.string(name, 2)[0]) for name in ("Spear", "Hammer", "Barehanded")]
        for name, (attack, steps) in rows:
            hit = next(s for s in steps if s.what == "hit")
            arc = pygame.Surface((120, 90), pygame.SRCALPHA)
            for fx in hit.fx:            # (just before it is gone: only its end is left)
                fx.draw(arc, 50, 50, .17, None)
            pic, dx = attacks.posed(hit.pose, name)
            blade = pygame.Surface(arc.get_size(), pygame.SRCALPHA)
            blade.blit(pic, (50-attacks.SIDE+dx, 50-attacks.TOP))
            self.assertTrue(pygame.mask.from_surface(arc).overlap(pygame.mask.from_surface(blade), (0, 0)), (name, hit.pose))

    def test_a_combo_adds_to_the_front(self):
        for name in WEAPONS:
            for count in range(1, 6):
                row = attacks.string(name, count)
                self.assertEqual(len(row), count)
                self.assertEqual(row[-1][0], attacks.of(name))
                self.assertEqual(row[-1][1][-1].what, "recover")

    def test_the_dual_blades_chain_one_cut_into_the_other(self):
        self.assertEqual([s.what for s in attacks.of("Dual Blades").steps], ["hit", "recover"])
        poses = [s.pose.__name__ for _, steps in attacks.string("Dual Blades", 3) for s in steps]
        self.assertEqual(poses, ["twins_up", "twins_land", "twins_down", "twins_coil", "twins_up", "twins_land"])
        self.assertIs(attacks.of("Dual Blades").steps[0].pose, attacks.twins_up)

    def test_scenes_only_show_the_final_hit(self):
        for name in WEAPONS:                 # (a combo needs the room behind her, where somebody stands)
            self.assertEqual({attack for _, attack in attacks.swings(name, 1., 3)[0]}, {attacks.of(name)})

    def test_scenes_time_her_hits(self):
        for name in WEAPONS:
            cutting, hits = attacks.swings(name, 1., 2, .45)
            self.assertAlmostEqual(hits[0], 1.)
            self.assertGreaterEqual(cutting[1][0]-cutting[0][0], attacks.length(cutting[0][1])-1e-9)
            self.assertIsNone(attacks.swinging(name, cutting[0][0]-.01, cutting))
            for i in range(100):
                act = attacks.swinging(name, i*.03, cutting)
                if act:
                    attacks.show(self.window.display, act, 100, 100, 3, left=i % 2 == 0, light=(1.2, .8, .5))


class InBattle(unittest.TestCase):
    def setUp(self):
        self.window = app.Window((1366, 768))
        before, tui.core.backend = tui.core.backend, self.window
        self.addCleanup(lambda: setattr(tui.core, "backend", before))
        self.addCleanup(lambda: setattr(wield, "game", None))
        for what in (patch.object(tui, "sfx"), patch.object(sound, "play")):
            what.start()
            self.addCleanup(what.stop)
        g = wield.game = testing.Game(seed=3)
        scr = tui.Screen(out=io.StringIO())
        self.b = combat.Battle(g, squads.make_pack(g, ["Rock Sprite", "Bark Sprite"], (2, 4)))
        self.view = combat.BattleScreen(scr, testing.GameScreen(scr, g), self.b)
        self.view.draw()
        self.b.acting = self.b.clest
        self.waited, self.places = 0., []

        def wait(seconds):
            self.waited += seconds
            if self.view._act:
                self.places.append(self.view._act.path[1])
            scr.render()
            self.window.frame()
        self.view.playout_wait = wait

    def equip(self, name):
        self.b.game.equipment["Clest"]["Weapon"] = name

    def test_each_weapon_stops_once_for_the_damage_and_leaves_nothing(self):
        v = self.view
        for name in WEAPONS:
            self.equip(None if name == "Barehanded" else name)
            for crit in (False, True):
                self.waited, v._crit = 0., crit
                chain = v._play_chain(self.b.clest, self.b.enemies[1], False, None)
                self.assertEqual(len([v._act.step.what for _ in chain]), 1, name)
                self.assertIsNone(v._act)
                self.assertFalse(v._hurts)
                self.assertIsNone(v.scr.frame_effect)
                long = attacks.length(attacks.of(name)) + (0 if attacks.of(name).ranged else attacks.DASH+attacks.BACK)
                long = (long + attacks.of(name).freeze*(1.5 if crit else 1))/attacks.SPEED
                if crit:                     # (the jolt of the screen may take a little longer)
                    self.assertTrue(long-1e-6 < self.waited < long+.15, name)
                else:
                    self.assertAlmostEqual(self.waited, long, msg=name)
        v._crit = False

    def test_a_heavy_hit_freezes_her_and_shakes_the_screen_until_it_is_over(self):
        act = attacks.Act("Hammer")
        act.show(attacks.of("Hammer").steps[1], 10.)
        act.freeze(10.1, .2)
        self.assertAlmostEqual(act.time(10.25), act.time(10.1))
        self.assertAlmostEqual(act.time(10.5), act.time(10.1)+.2)
        act.freeze(11., .2)                  # and once more
        self.assertAlmostEqual(act.time(12.), 12-.4)
        painter = self.window.painter
        for name, heavy in (("Hammer", True), ("Sword", False)):
            self.equip(name)
            painter.shake = None
            for _ in self.view._play_chain(self.b.clest, self.b.enemies[0], False, None):
                pass
            self.assertEqual(painter.shake is not None, heavy, name)
        painter.shake = attacks.Shake((1, 3), 5., .1)
        self.assertTrue(painter.shaken(self.window.display, 5.05))
        self.assertFalse(painter.shaken(self.window.display, 6.))
        self.assertIsNone(painter.shake)

    def test_every_critical_hit_has_its_white_band(self):
        for name in WEAPONS:
            self.equip(None if name == "Barehanded" else name)
            for crit in (False, True):
                bands, wait = [], self.view.playout_wait
                self.view._crit = crit
                with patch.object(self.view, "playout_wait", lambda s: (
                        bands.append(getattr(self.view.scr.frame_effect, "band", None)), wait(s))):
                    for _ in self.view._play_chain(self.b.clest, self.b.enemies[0], False, None):
                        pass
                self.assertEqual(sum(band is not None for band in bands), crit, name)
                self.assertIsNone(self.view.scr.frame_effect)
        self.view._crit = False

    def test_a_miss_does_no_damage_and_hurts_nobody(self):
        self.equip("Dual Blades")
        with patch.object(self.view, "_hurt") as hurt:
            self.assertEqual(list(self.view._play_chain(self.b.clest, self.b.enemies[0], True, None)), [])
        hurt.assert_not_called()

    def test_two_hits_in_a_row_go_from_one_enemy_to_the_other(self):
        from testcontent.battleview import Basic
        self.equip("Sword")
        self.view.queued_basic = Basic(self.b.clest, self.b.enemies[0], False, False)
        self.assertEqual(len(list(self.view._play_chain(self.b.clest, self.b.enemies[1], False, None))), 1)
        self.assertEqual(len(set(self.places)), 3)           # one, the other, home
        self.assertEqual(self.places[-1], (0., 0.))

    def test_she_winds_up_while_she_hops_to_an_enemy(self):
        poses, go = [], attacks.Act.go

        def gone(act, to, now, long, rate=1., step=None):
            go(act, to, now, long, rate, step)
            poses.append((to != (0., 0.), act.step and act.step.pose, act.effects))
        for name in attacks.COMBOS:
            self.equip(None if name == "Barehanded" else name)
            for count in (1, 2):
                poses.clear()
                strikes = self.view._strikes(self.b.clest, self.b.enemies[0], False, 1)*count
                with patch.object(attacks.Act, "go", gone):
                    list(self.view._weapon_chain(name, self.b.clest, strikes))
                attack, steps = attacks.string(name, count)[0]
                ready = attacks.windup(attack, steps)
                self.assertEqual(ready.what, "prepare")
                self.assertEqual(poses, [] if attack.ranged else [(True, ready.pose, ()), (False, None, ())], name)

    def test_two_hits_on_one_enemy_are_a_combo(self):
        from testcontent.battleview import Basic
        for name in attacks.COMBOS:
            self.equip(name)
            self.waited = 0.
            self.view.queued_basic = Basic(self.b.clest, self.b.enemies[1], False, False)
            self.assertEqual(len(list(self.view._play_chain(self.b.clest, self.b.enemies[1], False, None))), 1)
            long = sum(s.long + (s.land is not None)*attack.freeze for attack, steps in attacks.string(name, 2) for s in steps)
            hops = 0 if attacks.of(name).ranged else attacks.DASH + attacks.BACK
            self.assertAlmostEqual(self.waited, (long + hops)/attacks.SPEED, msg=name)

    def test_every_hit_has_its_impact_but_a_miss_has_none(self):
        hits = {step.pose.__name__ for name in WEAPONS for _, steps in attacks.string(name, 2)
                for step in steps if step.land is not None}
        self.assertEqual(hits, set(attacks.IMPACTS))
        for name in WEAPONS:
            for count in (1, 2):
                for attack, steps in attacks.string(name, count):
                    step = next(s for s in steps if s.land is not None)
                    for impacts in (True, False):
                        act = attacks.Act(name)
                        act.impacts = impacts
                        act.show(step, 10.)
                        self.assertEqual(len(act.effects), len(step.fx) + (impacts and step.pose.__name__ in attacks.IMPACTS))
                        for i in range(40):
                            act.draw(self.window.display, 300, 300, 3, 10+i*.02)

    def test_debris_outlives_the_attack_is_kicked_around_settles_and_fades(self):
        from window.debris import Bit, Debris
        self.equip("Hammer")
        for _ in self.view._play_chain(self.b.clest, self.b.enemies[0], False, None):
            pass
        self.assertIsNone(self.view._act)
        self.assertTrue(any(item["kind"] == "debris" for item in self.view.stage.art))
        d, o = Debris(), pygame.Surface((400, 300))
        bits = lambda: [t for t in d.things if isinstance(t, Bit)]
        d.burst(1., 60, 40, slam=1., earth=12, feet=30, dust=1.)
        d.draw(o, 0, 100, 3, .9)
        self.assertFalse(d.things)               # (it waits for the end of the freeze)
        now = 1.
        while not all(t.lain for t in bits()) or not bits():
            d.draw(o, 0, 100, 3, now)
            now += 1/60
            self.assertLess(now, 4)
        self.assertEqual(len(bits()), 12)        # all of it lies still before any of it is gone
        d.burst(now, 60, 40, slam=1., earth=0)
        d.draw(o, 0, 100, 3, now+.05)
        self.assertTrue(any(t.y > 0 for t in bits()))
        for i in range(300):
            d.draw(o, 0, 100, 3, now+i/60)
        self.assertFalse(d.things)

    def test_debris_is_behind_whoever_stands_nearer(self):
        from window.debris import Bit, Debris
        self.view._debris = Debris()
        self.view.draw()
        painter, cw = self.window.painter, self.window.grid.cw
        for acting in (False, True):
            if acting:
                self.view._act = attacks.Act(self.b.clest.weapon.name)
                self.view.draw()
            items, seen = self.view.stage.art, {}
            debris = next(item for item in items if item["kind"] == "debris")
            clest = next(item for item in items if item.get("who") == id(self.b.clest) and "cells" in item)
            self.assertEqual(clest["kind"], "acting" if acting else "sprite")
            row, left, right = painter.feet(clest, debris["unit"])
            area = pygame.Rect(0, 0, *self.window.display.get_size())
            for off in (-1, 0, 1):           # a chunk in the air, right over the middle of her
                bit = Bit((left+right)//2, 6, 0, 0, row+off, 3, (255, 0, 255), 9)
                self.view._debris.things, self.view._debris.now = [bit], 5.
                o = pygame.Surface(area.size)
                only = [item for item in items if item is clest or item is debris]
                painter.crowd(o, area, only, debris, True, 5., 0.)
                if acting:
                    painter.acting(o, area, clest, 5., 0.)
                    painter.debris(o, area, debris, 5., painter.before(only, debris, 5.))
                seen[off] = pygame.mask.from_threshold(o, (255, 0, 255), (3, 3, 3)).count()
            whole = (3*max(1, cw//debris["unit"]))**2
            self.assertEqual((seen[0], seen[1]), (whole, whole))
            self.assertLess(seen[-1], whole/2)

    def test_a_critical_hit_throws_up_twice_as_much(self):
        from window.debris import Bit, Debris
        self.equip("Greatsword")
        thrown = []
        for crit in (False, True):
            self.view._debris, self.view._crit = Debris(), crit
            with patch.object(self.view._debris, "burst", wraps=self.view._debris.burst) as burst:
                for _ in self.view._play_chain(self.b.clest, self.b.enemies[0], False, None):
                    pass
            d = Debris()
            d.begin(*burst.call_args.args[1:])
            thrown.append(sum(isinstance(t, Bit) for t in d.things))
        self.assertEqual(thrown, [5, 9])

    def test_a_miss_kicks_up_nothing(self):
        self.equip("Greatsword")
        list(self.view._play_chain(self.b.clest, self.b.enemies[0], True, None))
        self.assertIsNone(self.view._debris)

    def test_no_bar_or_box_cuts_off_a_tall_arc(self):
        self.equip("Greatsword")
        chain = self.view._play_chain(self.b.clest, self.b.enemies[0], False, None)
        next(chain)
        top, (cw, ch) = self.view.speed_bar.y, (self.window.grid.cw, self.window.grid.ch)
        above = self.window.display.subsurface((0, 0, self.window.display.get_width(), self.window.top + top*ch))
        seen = pygame.mask.from_threshold(above, attacks.WHITE, (3, 3, 3)).count()
        self.assertGreater(seen, 40*(cw//2)**2)
        chain.close()

    def test_an_attack_that_is_broken_off_leaves_nothing(self):
        self.equip("Hammer")
        chain = self.view._play_chain(self.b.clest, self.b.enemies[0], False, None)
        next(chain)
        self.assertIsNotNone(self.view._act)
        chain.close()
        self.assertIsNone(self.view._act)

    def test_skills_and_everybody_else_keep_their_effects(self):
        self.equip("Sword")
        self.assertTrue(self.view._acts(self.b.clest))
        self.assertIsNone(self.view._acts(self.b.pine))
        self.assertIsNone(self.view._acts(self.b.enemies[0]))
        with patch.object(self.b, "_animation_skill", "bash", create=True):
            self.assertIsNone(self.view._acts(self.b.clest))

    # ---- the poses for a buff (window/poses.py)
    def buffed(self, acting, name="Steadfast", executing=None):
        """She gets a buff; what was seen: [(pose, does its effect play)]."""
        import battle_skills
        v, b, seen = self.view, self.b, []
        b.acting, b._executing_skill = acting, executing
        wait = v.playout_wait

        def watch(seconds):
            step = v._act and v._act.step
            seen.append((step and step.pose.__name__, bool(v._stance)))
            wait(seconds)
        with patch.object(v, "playout_wait", watch):
            battle_skills.StatusBook.add(b.statuses, name, b.clest, 2)
        b._executing_skill = None
        return seen

    def test_she_poses_for_a_buff_with_each_weapon(self):
        v, b = self.view, self.b
        for name in poses.BUFFS:
            self.equip(None if name == "Barehanded" else name)
            for who, how in ((b.pine, "receive"), (b.clest, "cast")):
                self.waited = 0.
                self.window.painter.shake = None
                seen = self.buffed(who, "Steadfast", "roar" if how == "cast" else None)
                buff = poses.BUFFS[name][how]
                shown = [key for key, _ in itertools.groupby(pose for pose, _ in seen)]
                self.assertEqual(shown, [step.pose.__name__ for step in buff.steps])
                held = next(step.pose.__name__ for step in buff.steps if step.what == "hit")
                self.assertEqual({pose for pose, on in seen if on}, {held})
                self.assertAlmostEqual(self.waited, sum(step.long for step in buff.steps))
                self.assertEqual(bool(self.window.painter.shake), bool(buff.shakes), name)
                self.assertIsNone(v._act)
                self.assertFalse(v._stance)

    def test_no_pose_for_what_nobody_gives_her(self):
        b = self.b
        self.equip("Sword")
        for who, name, key in ((b.enemies[0], "Unbroken", None), (b.clest, "Steadfast", None), (b.pine, "Exposed", None)):
            self.assertEqual({pose for pose, _ in self.buffed(who, name, key)}, {None}, name)
        self.view.hd = False                 # a terminal
        self.equip("Sword")
        self.assertEqual({pose for pose, _ in self.buffed(b.pine)}, {None})

    def test_a_broken_effect_leaves_no_pose(self):
        self.equip("Axe")
        with patch("effects.status", side_effect=ZeroDivisionError), self.assertRaises(ZeroDivisionError):
            self.buffed(self.b.pine)
        self.assertIsNone(self.view._act)
        self.assertFalse(self.view._stance)

    def test_the_buff_colors_the_body_in_its_pose_but_not_what_is_before_it(self):
        for name, both in poses.BUFFS.items():
            for buff in both.values():
                for step in buff.steps:
                    self.assertNotIn(step.pose.__name__, attacks.IMPACTS)        # (they throw up no earth)
                    pixels, hidden = poses.figure(step.pose)
                    self.assertGreater(len(pixels), 90)
                    self.assertLessEqual(hidden, set(pixels))
        view = self.view
        view._stance = {id(self.b.clest): ({(3, 3): (9, 9, 9), (4, 3): (9, 9, 9)}, {(4, 3)})}
        body, skin = Body(view, self.b.clest), view._layer()
        body.shade(lambda x, y: 1)
        body.show(skin)
        self.assertEqual(sum(color is not tui.core._UNPAINTED for pair in skin.pixels.values() for color in pair), 1)
        view.scr.remove(skin)


if __name__ == "__main__":
    unittest.main()
