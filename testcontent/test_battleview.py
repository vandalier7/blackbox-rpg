"""[TEST] the full-screen battle view (testcontent/battleview.py)."""
import io
import time
import unittest
from unittest.mock import patch

import testing  # noqa: F401  (installs the test content)
import combat
import tui
from testcontent import battlehud
from testcontent import battleview as BV
from testcontent import squads as SQ


def screen(n=3, size=(138, 44)):
    g = testing.Game(seed=3)
    scr = tui.Screen(out=io.StringIO())
    scr.size = lambda: size
    gs = testing.GameScreen(scr, g)
    group = SQ.make_pack(g, ["Bark Sprite", "Bark Sprite", "Thistle Bee"][:n], (2, 4))
    b = combat.Battle(g, group if n > 1 else group[0])
    return scr, b, combat.BattleScreen(scr, gs, b)


def text(scr):
    w, h = scr.size()
    return "\n".join("".join(c[0] if c else " " for c in row) for row in scr._compose(w, h))


class Layout(unittest.TestCase):
    def test_big_screens_get_the_full_view(self):
        scr, b, s = screen()
        self.assertIsInstance(s, BV.FullScreen)
        self.assertTrue(s.full)
        s.draw()
        out = text(scr)
        for word in ("Party", "Enemies 3/3", "Bark Sprite A", "Bark Sprite B",
                     "Thistle Bee", "Next: ", "HP 100/100"):
            self.assertIn(word, out)
        s.close()

    def test_small_screens_keep_the_old_layout(self):
        scr, b, s = screen(size=(76, 23))
        self.assertFalse(s.full)
        self.assertTrue(hasattr(s, "cols"))
        s.close()

    def test_nobody_overlaps_on_stage(self):
        for n in (1, 2, 3):
            for size in ((138, 44), (100, 30)):
                scr, b, s = screen(n, size)
                boxes = []
                for who in [b.clest, b.pine] + b.enemies:
                    _p, row, col = s._pos(who)
                    boxes.append((row, col))
                    self.assertGreaterEqual(row, 0)
                    self.assertLessEqual(col + s.pr_w, s.stage.iw)
                    self.assertLessEqual(row + s.pr_h, s.stage.ih)
                for i, (r1, c1) in enumerate(boxes):
                    for r2, c2 in boxes[i + 1:]:
                        apart = abs(r1 - r2) >= s.pr_h or abs(c1 - c2) >= s.pr_w
                        self.assertTrue(apart, (n, size, boxes))
                s.close()

    def test_menu_tracks_actor(self):
        scr, b, s = screen()
        b.acting = b.clest
        keys = iter(["enter", "enter"])
        with patch.object(tui.menus, "read_key", lambda: next(keys)):
            self.assertEqual(s.seeker_menu(), combat.ATTACK)
        clest_box = s._cmd_layout(5)(138, 44)
        b.acting = b.pine
        keys = iter(["down", "down", "enter"])
        with patch.object(tui.menus, "read_key", lambda: next(keys)):
            self.assertEqual(s.pine_menu(), ("wait",))
        pine_box = s._cmd_layout(5)(138, 44)
        self.assertLess(pine_box[0], clest_box[0])
        self.assertLess(pine_box[1], clest_box[1])
        s.close()


    def test_meters_and_floating_menus_clear_every_sprite(self):
        for size in ((80, 24), (100, 30), (120, 40), (166, 42)):
            for count in (1, 2, 3):
                scr, b, view = screen(count, size)
                b.pine.stats["MP"][0] = 25
                view.draw()
                frame = scr._compose(*size)
                for actor in (b.clest, b.pine):
                    b.acting = actor
                    x, y, w, h = view._cmd_layout(6)(*size)
                    for fighter in [b.clest, b.pine] + b.enemies:
                        st, row, col = view._pos(fighter)
                        left, top = st.x + col, st.y + row
                        self.assertTrue(x+w <= left or x >= left+view.pr_w)
                        meter = frame[top+view.pr_h][left+view.pr_w//2-2:left+view.pr_w//2+2]
                        self.assertEqual("".join(cell[0] for cell in meter), "\u2584"*4)
                        self.assertEqual(meter[0][1][1], "black")
                        meter = frame[top+view.pr_h+1][left+view.pr_w//2-2:left+view.pr_w//2+2]
                        if fighter is b.pine:
                            self.assertEqual(meter[0][1][0], "#55b5f6")
                            self.assertEqual(meter[-1][1][0], "#27313c")
                view.close()

    def test_pine_escape_ends_the_turn_and_respects_no_run(self):
        scr, b, view = screen(2)
        b._pine_declaration = ("run",)
        with patch.object(b, "say"), patch.object(b.rng, "random", return_value=0), patch.object(time, "sleep"):
            self.assertEqual(b.play_turn(b.pine), "ran")
        self.assertEqual(b.result, "run")
        view.close()
        scr, b, view = screen(1)
        b.can_run = False
        b._pine_declaration = ("run",)
        with patch.object(b, "say"):
            self.assertIsNone(b.play_turn(b.pine))
        self.assertIsNone(b.result)
        view.close()


class SpriteFeedback(unittest.TestCase):
    def test_triangle_for_each_target(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            scr, b, view = screen(3, size)
            for who in [b.clest, b.pine] + b.enemies:
                view._selecting = who
                view.draw()
                st, row, col = view._pos(who)
                self.assertGreaterEqual(row, 2)
                x = st.x + col + (view.pr_w - 5)//2
                y = st.y + row - 2
                lines = text(scr).splitlines()
                self.assertEqual(lines[y][x:x+5], "\u2580\u2588\u2588\u2588\u2580")
                self.assertEqual(lines[y+1][x:x+5], "  \u2580  ")
            view.close()

    def test_speed_bar_keeps_its_reading_when_the_fight_is_decided(self):
        def win(b):
            for foe in b.enemies:
                foe.stats["HP"][0] = 0

        def lose(b):
            b.clest.stats["HP"][0] = 0
        # (the terminal's bar, then the window's; ahead = the round is confirmed)
        for draw in (lambda v: v._draw_speed(), battlehud.draw_speed):
            for end in (win, lose):
                for ahead in (False, True):
                    scr, b, view = screen()
                    b.speed_counter = b.enemy_speed_counter = 7
                    view.speed_ahead = ahead
                    draw(view)
                    before, art = text(scr), view.speed_bar.art
                    self.assertNotIn("Speed tied", before)
                    end(b)
                    draw(view)
                    self.assertIsNone(b.speed_leader()[0])
                    self.assertEqual(text(scr), before)
                    self.assertEqual(view.speed_bar.art, art)
                    view.close()

    def test_even_speed_still_reads_as_tied(self):
        scr, b, view = screen()
        with patch.object(b, "speed_leader", return_value=(None, 0)):
            view._draw_speed()
            self.assertIn("Speed tied", text(scr))
        view.close()

    def test_focus_changes_do_not_modify_portrait_pixels(self):
        # A turn cue used to spray random particles over the focused actor,
        # which looked like transient holes when the triangle appeared.
        for size in ((80, 24), (120, 40), (166, 42)):
            scr, b, view = screen(3, size)
            b.acting = None
            view.draw()
            before = scr._compose(*size)
            frames = []
            render = scr.render

            def capture():
                frames.append(scr._compose(*size))
                render()

            with patch.object(scr, "render", capture), patch.object(
                    view, "particles") as particles:
                for actor in (b.clest, b.pine, b.clest):
                    b.acting = actor
                    view._turn_cue(actor)
                particles.assert_not_called()
            self.assertEqual(len(frames), 3)
            for frame in frames:
                for who in [b.clest, b.pine, *b.enemies]:
                    p, row, col = view._pos(who)
                    x, y = p.x+p.ix+col, p.y+p.ix+row
                    w, h = view._size(who)
                    for yy in range(y, y+h):
                        self.assertEqual(frame[yy][x:x+w], before[yy][x:x+w])
            view.close()

    def test_ward_on_pine_with_live_skill_panel(self):
        scr, b, view = screen(3, (120, 40))
        b.pine.spells = ["Ward"]
        b.pine.spell_loadout = list(b.pine.spells)
        frames = []
        keys = iter(["enter", "enter", "down", "enter"])
        def key():
            frames.append(text(scr))
            return next(keys)
        with patch("tui.menus.read_key", key), patch("tui.read_key", return_value="enter"), patch("time.sleep"):
            b.play_turn(b.pine)
        self.assertIn("Ward > Pine", frames[-1])
        self.assertIn("\u2580\u2588\u2588\u2588\u2580", frames[-1])
        self.assertEqual((b.ward, b.pine_ward), (0, 15))
        self.assertIs(b.clest, b.game.clest)
        view.close()

    def test_attack_first_remembers_confirmed_foe(self):
        scr, b, view = screen(3)
        b.acting = b.clest
        first, second, third = b.enemies
        frames = []
        keys = iter(["right", "enter", "right", "enter"])
        def key():
            frames.append((b.target, getattr(view, "_selecting", None), text(scr)))
            return next(keys)
        with patch("tui.menus.read_key", key), patch.object(view, "_turn_cue"), patch.object(
                view, "particles") as particles:
            self.assertEqual(view.seeker_menu(), combat.ATTACK)
            particles.assert_not_called()
        self.assertEqual([f[1] for f in frames], [None, None, first, second])
        self.assertNotIn("> Bark Sprite", frames[1][2])
        self.assertIs(b.target, second)
        b.target = third  # Pine used a different target
        with patch("tui.menus.read_key", side_effect=["enter", "left", "esc", "enter", "enter"]), patch.object(
                view, "_turn_cue"):
            self.assertEqual(view.seeker_menu(), combat.ATTACK)
        self.assertIs(b.target, second)
        second.stats["HP"][0] = 0
        with patch("tui.menus.read_key", side_effect=["enter", "enter"]), patch.object(view, "_turn_cue"):
            self.assertEqual(view.seeker_menu(), combat.ATTACK)
        self.assertIs(b.target, first)
        view.close()

    def test_cancel_then_pick_enemy(self):
        scr, b, view = screen(3)
        b.acting = b.clest
        with patch("tui.menus.read_key", side_effect=["enter", "right", "esc",
                                                   "enter", "right", "enter"]), patch("time.sleep"):
            self.assertEqual(view.seeker_menu(), combat.ATTACK)
        self.assertIs(b.target, b.enemies[1])
        view.close()

    def test_speed_and_damage_clear_sprite_pixels(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            scr, b, view = screen(3, size)
            view.draw()
            before = scr._compose(*size)
            for i, foe in enumerate(b.enemies):
                view.changed(foe, -31-i)
            view._start_pops()
            with patch("tui.read_key", side_effect=AssertionError), patch.object(view, "banner") as banner:
                b.announce_extra(b.clest)
            banner.assert_not_called()
            after = scr._compose(*size)
            for label in ("SPEED +1", "-31", "-32", "-33"):
                self.assertIn(label, text(scr))
            for row, col in view.spots().values():
                x, y = view.stage.x+col, view.stage.y+row
                for r in range(y, y+view.pr_h+2):
                    self.assertEqual(before[r][x:x+view.pr_w], after[r][x:x+view.pr_w])
            view.close()


class PixelCompositing(unittest.TestCase):
    def test_two_halves_keep_the_exact_colors_below(self):
        scr = tui.Screen(out=io.StringIO())
        art = scr.add(tui.Layer(0, 0, 4, 2))
        art.put(0, 0, "\u2580", fg="#123456", bg="#abcdef")
        art.put(1, 0, "\u2584", fg="#fedcba", bg="#654321")
        art.put(2, 0, "\u2588", fg="#998877")
        art.put(3, 0, "X", fg="white", bg="gray")
        overlay = scr.add(tui.PixelOverlay(0, 0, 4, 2))
        for x in range(4):
            overlay.paint(x, 1 if x == 1 else 0, "#62ff91")
        frame = scr._compose(4, 2)
        self.assertEqual(frame[0][0], ("\u2580", ("#62ff91", "#abcdef", False)))
        self.assertEqual(frame[0][1], ("\u2580", ("#654321", "#62ff91", False)))
        self.assertEqual(frame[0][2], ("\u2580", ("#62ff91", "#998877", False)))
        self.assertEqual(frame[0][3], art.grid[0][3])  # don't overwrite text
        art.put(0, 0, "\u2580", fg="red", bg="blue")
        self.assertEqual(scr._compose(4, 2)[0][0][1][1], "blue")
        overlay.clear()
        self.assertEqual(scr._compose(4, 2)[0], art.grid[0])

    def test_stacked_masks_and_default_background(self):
        scr = tui.Screen(out=io.StringIO())
        low = scr.add(tui.PixelOverlay(1, 1, 2, 2))
        high = scr.add(tui.PixelOverlay(1, 1, 2, 2))
        low.paint(0, 1, "red")
        low.paint(-1, 0, "white")
        low.paint(1, 4, "white")
        self.assertEqual(scr._compose(4, 4)[1][1], ("\u2584", ("red", None, False)))
        high.stamp(0, 0, ("10", "01"), "green")
        frame = scr._compose(4, 4)
        self.assertEqual(frame[1][1], ("\u2580", ("green", "red", False)))
        self.assertEqual(frame[1][2], ("\u2584", ("green", None, False)))
        scr.remove(high)
        self.assertEqual(scr._compose(4, 4)[1][1], ("\u2584", ("red", None, False)))

    def test_heal_blocks_and_restores_sprite(self):
        from effects import heal
        for size in ((76, 23), (80, 24), (120, 40), (166, 42)):
            scr, b, view = screen(1, size)
            view.draw()
            before = scr._compose(*size)
            existing = list(scr.layers)
            frames, waits = [], []

            def capture(delay):
                layer = [v for v in scr.layers if v not in existing][-1]
                frames.append({(x, 2*y+i) for (x,y), pair in layer.pixels.items()
                               for i, color in enumerate(pair) if color == "#62ff91"})
                waits.append(delay)

            with patch.object(scr, "render"), patch.object(view, "playout_wait", capture):
                with view.action_effects():
                    view.changed(b.pine, 37)
                    self.assertFalse(frames)
                self.assertAlmostEqual(sum(waits), 1.0)
                lit = [f for f in frames if f]
                self.assertGreater(len(lit), len(frames)/2)
                # the light wells up from the feet
                self.assertLess(min(y for _,y in lit[-1]), min(y for _,y in lit[0]))
                self.assertEqual(scr._compose(*size), before)
                self.assertFalse(view.popups)
            view.close()

    def test_shading_preserves_black_and_skips_transparent_halves(self):
        from tui.core import _dim_color
        cells = [[("\u2580", ("#000000", tui.INHERIT, False)),
                  ("\u2584", ("black", None, False))]]
        pixels = list(BV.FullScreen._sprite_pixels(cells))
        self.assertEqual([(x, y, _dim_color(c, factor=.75)) for x, y, c in pixels],
                         [(0, 0, "#000000"), (1, 1, "#000000")])

    def test_only_a_big_heal_gets_the_big_animation(self):
        from effects import heal
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        most = b.clest.most("HP")
        with patch.object(heal, "play") as big, patch.object(heal, "light") as small:
            heal.healed(view, b.clest, most*heal.BIG-1)
            self.assertEqual((big.call_count, small.call_count), (0, 1))
            heal.healed(view, b.clest, most*heal.BIG)
            self.assertEqual((big.call_count, small.call_count), (1, 1))

    def test_effects_stay_on_the_receiver_and_clean_up(self):
        import effects
        scr, b, view = screen(2)
        self.addCleanup(view.close)
        view.draw()
        before = scr._compose(*scr.size())
        existing = list(scr.layers)
        x, y = view._corner(b.pine)
        own = {(x+dx, 2*y+dy) for dx, dy, _ in view._sprite_pixels(view._cells(b.pine))}
        dots = lambda layer: {(layer.x+x, 2*(layer.y+y)+i) for (x,y), pair in layer.pixels.items()
                              for i, color in enumerate(pair) if isinstance(color, str)}
        changed = []
        def capture(delay):
            skin, light = [v for v in scr.layers if v not in existing]
            self.assertTrue(skin.unlit)
            self.assertLessEqual(dots(skin), own)      # only the character is recolored
            if inside:
                self.assertLessEqual(dots(light), own)
            changed.append(scr._compose(*scr.size()) != before)
        for effect, inside in ((effects.bleed, True), (effects.poison, True), (effects.weaken, True),
                               (effects.debuff, True), (effects.stun, False), (effects.rooted, False),
                               (effects.burn, False), (effects.buff, False), (effects.heal, False)):
            changed.clear()
            with patch.object(scr, "render"), patch.object(view, "playout_wait", capture):
                effect.play(view, b.pine, sfx=None)
            self.assertGreater(sum(changed), len(changed)*.7, effect.__name__)
            self.assertEqual(scr._compose(*scr.size()), before)


class HitsFly(unittest.TestCase):
    def test_shot_travels_then_goes_away(self):
        scr, b, s = screen(2)
        frames, before = [], len(scr.layers)
        with patch.object(time, "sleep", lambda t: frames.append(len(scr.layers))):
            s.shoot(b.enemies[1], b.clest)
        self.assertGreaterEqual(len(frames), BV.SHOT_FRAMES)
        self.assertGreater(frames[0], before)
        self.assertEqual(len(scr.layers), before)     # its layers are gone
        s.close()

    def test_every_attack_marks_its_target_and_cleans_up(self):
        for size in ((76, 23), (100, 30), (166, 42)):
            scr, b, s = screen(3, size)
            s.draw()
            foe = b.enemies[1]
            overlays = lambda: [v for v in scr.layers if isinstance(v, tui.PixelOverlay)]
            before = overlays()
            for style in s.ATTACK_EFFECTS:
                for a, c, miss, crit in ((b.clest, foe, False, False), (foe, b.clest, False, True),
                                         (b.pine, foe, True, False)):
                    marked = []
                    def wait(_):
                        marked.append(any(getattr(v, "unlit", False) and v.pixels for v in scr.layers))
                    s._crit = crit
                    with patch.object(s, "playout_wait", wait), patch.object(scr, "render"), \
                            patch.object(s, "attack_style", lambda who: style):
                        s.shoot(a, c, miss)
                    seen = not miss and bool(s._cells(c))    # (small windows may not draw them)
                    self.assertEqual(any(marked), seen, (size, style))
                    self.assertEqual(overlays(), before, (size, style))
            s.close()

    def test_path_goes_from_one_to_the_other(self):
        path = BV.FullScreen._path((10, 5), (40, 20))
        self.assertEqual(path[0], (10, 11))
        self.assertEqual(path[-1], (40, 40))

    def test_impact_still_lands_the_hit(self):
        scr, b, s = screen(2)
        b.acting = b.enemies[0]
        with patch.object(time, "sleep"):
            s.impact(b.clest)
        self.assertIs(s._hit, b.clest)
        s.close()


class OneVictory(unittest.TestCase):
    def test_loot_shows_on_the_battlefield_and_not_again(self):
        scr, b, s = screen(2)
        for e in b.enemies:
            e.stats["HP"][0] = 0
        shown = []
        import tui.popups as P
        orig = P._ReportPanel.__init__

        def init(panel, screen_, lines, title, *a, **kw):
            shown.append(title)
            return orig(panel, screen_, lines, title, *a, **kw)
        with patch.object(P._ReportPanel, "__init__", init), \
                patch.object(tui.menus, "read_key", lambda: "enter"), \
                patch("tui.popups.read_key", lambda *a, **k: "enter"), \
                patch.object(time, "sleep"), patch.object(s, "say") as say, \
                patch.object(s, "banner") as banner:
            s.check_result()
            say.assert_not_called()
            banner.assert_not_called()
            drops = b.roll_drops()                     # what GameScreen.fight asks for
            title, color, lines = s.gs.battle_lines("Bark Sprite", "win", drops)
            tui.report(scr, lines, title=title)        # the menu's card: skipped
        self.assertEqual(b.result, "win")
        self.assertEqual(shown, ["Victory"])
        s.close()


class AttackChains(unittest.TestCase):
    def play_pair(self, weapon, rolls=(True, True), split=False, lethal=False):
        from testcontent import turnflow
        scr, b, view = screen(2)
        b.game.equipment.setdefault("Clest", {})["Weapon"] = weapon
        view.draw()
        targets = b.enemies[:2] if split else [b.enemies[0]] * 2
        if lethal:
            targets[0].stats["HP"][0] = 1
        hp = sum(e.now("HP") for e in b.enemies)
        clock, launches, hits, stops = [], [], [], []
        bar = view._bar[id(view.foes), "foe0", "HP"]

        def sound(name):
            if name == "whoosh":
                launches.append(sum(clock))
            elif name == "hit":
                hits.append(bar.value)

        def stop(*args):
            clock.append(.2)
            stops.append(sum(clock))

        picks = [turnflow.Declaration(b.clest, combat.ATTACK, t) for t in targets]
        with patch.object(b, "order_of_turns", return_value=[b.clest]), patch.object(b, "end_round"), \
                patch.object(view, "playout_wait", clock.append), patch.object(scr, "render"), \
                patch.object(view, "_hitstop", stop), patch("tui.sfx", sound), patch("sound.play"), \
                patch.object(b, "hits", side_effect=rolls), patch("tui.read_key", return_value="enter"):
            turnflow.resolve(b, picks, b.clest)
        total = hp - sum(e.now("HP") for e in b.enemies)
        if not lethal:
            self.assertIn(f"{total} total damage", view.log.entries[-1][-1])
            self.assertEqual(len(launches), 2)
            self.assertEqual(len(hits), sum(rolls))
        self.assertIsNone(view.queued_basic)
        self.assertIsNone(view._combo)
        view.close()
        return launches, hits, stops

    def test_repeat_skills_share_the_chain_clock(self):
        import battle_skills
        for key, count in (("flurry", 3), ("cuts", 5), ("whirlwind", 2),
                           ("rampage", 4), ("r_briar_rush", 3)):
            with self.subTest(skill=key):
                scr, b, view = screen(1)
                b.acting = b.clest
                b.game.equipment.setdefault("Clest", {})["Weapon"] = "Sword"
                b.clest.stats["HP"][0] = 1
                b.enemy.stats["HP"][:] = [1000, 1000]
                view.draw()
                clock, launches, hp = [], [], []
                bar = view._bar[id(view.foes), "foe0", "HP"]
                def sound(name):
                    if name == "hit":
                        hp.append(b.enemy.now("HP"))
                        self.assertEqual(bar.value, hp[-1])
                    if name == "whoosh" and not launches:
                        self.assertEqual(b.enemy.now("HP"), 1000)
                    if name == "whoosh":
                        launches.append(sum(clock))
                with patch.object(view, "playout_wait", clock.append), patch.object(scr, "render"), \
                        patch("tui.sfx", sound), patch("sound.play"), patch.object(b, "crits", return_value=False), \
                        patch("tui.read_key", return_value="enter"), patch.object(b, "hits", side_effect=[True] * (count-1) + [False]):
                    battle_skills.use(b, key)
                self.assertEqual(len(launches), count)
                self.assertAlmostEqual(launches[1] - launches[0], .1)
                self.assertEqual(len(hp), count if key == "whirlwind" else count - 1)
                self.assertTrue(all(a > b for a, b in zip([1000] + hp, hp)))
                self.assertEqual(hp[-1], b.enemy.now("HP"))
                total = 1000 - b.enemy.now("HP")
                self.assertIn(f"{total} total damage", view.log.entries[-1][-1])
                view.close()

    def test_enemy_trail_survives_repeated_redraws(self):
        scr, b, view = screen(1)
        view.draw()
        bar = view._bar[id(view.foes), "foe0", "HP"]
        start = bar.value
        b.enemy.change("HP", -20)
        view.draw()
        view.draw()
        self.assertEqual((bar.fill, bar.ghost), (start - 20, start))
        t = bar._tween[-1]
        bar._tick(t + bar.duration / 2)
        view.draw()
        self.assertLess(bar.ghost, start)
        self.assertGreater(bar.ghost, bar.fill)
        bar._tick(t + bar.duration + .01)
        self.assertEqual(bar.ghost, bar.fill)
        view.close()

    def test_chain_timing_and_damage(self):
        for weapon, interval in (("Bow", .1), ("Sword", .1), ("Greatsword", .2), ("Spear", .2)):
            with self.subTest(weapon=weapon):
                launches, hits, _ = self.play_pair(weapon)
                self.assertAlmostEqual(launches[1], interval)
                self.assertGreater(hits[0], hits[1])
        launches, hits, stops = self.play_pair("Hammer")
        self.assertGreater(launches[1], stops[0] + .15)

    def test_dead_target_is_not_retargeted(self):
        launches, hits, _ = self.play_pair("Sword", lethal=True)
        self.assertEqual(launches, [0, .1])
        self.assertEqual(len(hits), 1)

    def test_misses_and_split_targets(self):
        for rolls in ((True, False), (False, True), (False, False)):
            self.play_pair("Bow", rolls)
        self.play_pair("Sword", split=True)

    def test_projectile_paths(self):
        scr, b, view = screen()
        for effect in (view._projectile, view._parabolic):
            with patch.object(view, "_trajectory_offset", side_effect=[-2, 2]):
                a = list(effect(b.clest, b.enemy, False))
                c = list(effect(b.clest, b.enemy, False))
            self.assertNotEqual(a, c)
            x, y = view._centre(b.enemy)
            for frames in (a, c):
                self.assertIn((x, 2*y), frames[-1][0])
        view.close()

    def test_angles(self):
        scr, b, view = screen()
        for effect in (view._slash, view._long_blades):
            last = None
            for _ in range(20):
                pixels = list(effect(b.clest, b.enemy, False))
                self.assertNotEqual(last, pixels)
                last = pixels
        view.close()


if __name__ == "__main__":
    unittest.main()
