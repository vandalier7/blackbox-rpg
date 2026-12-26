"""Regression coverage for the swamp quest and custom combat resources."""
import unittest
from unittest.mock import Mock, patch

import game
from quests import mire


class MireTests(unittest.TestCase):
    def setUp(self):
        self.g = g = game.Game(seed=42)
        self.q = g.quests.start("mire", g)
        g.mire["rested"] = True
        g.quests.check(g)
        g.city = "The City"
        mire.guild(g)
        g.quests.check(g)
        g.city = None
        w = g.world
        w.area = w.get(mire.AREA)
        for kind in ("trees", "pond"):
            w.x, w.y = next(c for c in w.area.cells() if w.area.patch(*c).kind == kind)
            g.quests.check(g)
        self.assertTrue(mire.trapped(g))
        self.screen = Mock(game=g)
        self.enemy = game.combat.make_enemy(mire.BOSS, g.rng, (4, 6))

    def test_sealed_swamp_encounters_and_marker(self):
        from quests import side
        g = self.g
        area, patch = g.world.area, g.world.here
        patch.enemies = {"Mire Toad": 100}
        pos = tuple(g.mire["boss"])
        self.assertEqual(side.map_marks(g, area)[0], {pos: (1, side.MARK_ACTIVE)})
        self.assertFalse(game.GameScreen.allowed(self.screen, "hunt"))
        ctx = g.context()
        rules = game.rules
        for activity in ("explore", "forage", "hunt"):
            self.assertEqual(rules.encounter_points(
                patch, 120, g.mods, g.rng, dict(ctx, activity=activity)), [])
        self.assertIsNone(rules.travel_ambush(patch, 20, g.mods, g.rng, ctx))
        self.assertIsNone(rules.rest_ambush(patch, 240, g.mods, g.rng, ctx))
        mire.fight(self.screen)
        self.assertEqual(self.screen.fight.call_args.args[0], mire.BOSS)
        mire.victory(g)
        self.assertNotIn(pos, side.map_marks(g, area)[0])
        self.assertTrue(rules.encounter_points(patch, 120, g.mods, g.rng, g.context()))

    def test_stillwater_retired(self):
        g = self.g
        self.assertIsNone(g.village_spot(mire.AREA))
        tile = g.world.here
        tile.kind = game.humans.VILLAGE
        tile.explored = 1.
        tile.enemies.clear()
        g.ensure_villages()
        self.assertEqual(tile.kind, "dirt")
        self.assertFalse(g.at_village())
        self.assertTrue(tile.enemies)

    def lose(self, damage):
        game.combat.starting_values(self.enemy, {"hp": self.g.mire["hp"]})
        b = game.combat.Battle(self.g, self.enemy)
        b.say = Mock()
        b.opening_effects()
        self.enemy.change("HP", -damage)
        b.finish()
        mire.recover(self.screen, self.enemy)

    def test_retreat_never_crosses_holes_or_turns(self):
        g = self.g
        g.mire["boss"] = (0, 0)
        cells = {(0, 0), (1, 0), (3, 0), (0, 1), (0, 2), (1, 2)}
        with patch.object(g.world.area, "inside", lambda x, y: (x, y) in cells):
            self.assertEqual(mire.retreat_patch(g), (0, 2))
            cells.add((0, 3))
            self.assertEqual(mire.retreat_patch(g), (0, 3))

    def test_stake_action_tracks_inventory(self):
        g = self.g
        def labels():
            return [o.label for o in mire.options(self.screen)]
        self.assertNotIn("Craft Resin Stake", labels())
        g.mire["help"] = True
        self.assertIn("Craft Resin Stake", labels())
        self.assertIn("Fight Parasite", labels())
        g.mire["stake"] = True
        g.bag.add("Resin Stake")
        self.assertNotIn("Craft Resin Stake", labels())
        g.bag.take("Resin Stake")
        g.world.x, g.world.y = mire.retreat_patch(g)
        self.assertIn("Craft Resin Stake", labels())
        mire.victory(g)
        self.assertNotIn("Craft Resin Stake", labels())

    def test_persistence_and_stake(self):
        g = self.g
        self.assertEqual(self.enemy.most("HP"), 800)
        self.lose(150)
        self.assertEqual(g.mire["hp"], 650)
        x, y = g.mire["boss"]
        self.assertEqual(sorted((abs(g.world.x - x), abs(g.world.y - y))), [0, 3])
        self.lose(150)
        self.assertTrue(g.mire["help"])
        g.bag.add("Wood", 2)
        g.bag.add("Amber Resin")
        with patch.object(game.tui, "notify"):
            mire.craft(self.screen)
        mire.fight(self.screen)
        self.assertEqual(self.screen.fight.call_args.kwargs["enemy_start"], {"HP": 600})
        self.lose(350)
        self.assertEqual(g.mire["hp"], 350)
        mire.victory(g)
        g.quests.check(g)
        self.assertFalse(mire.trapped(g))
        self.assertEqual(g.bag.count("Unusual Seed"), 1)
        self.assertEqual(g.bag.count("Resin Stake"), 0)
        g.city = "The City"
        mire.guild(g)
        g.quests.check(g)
        self.assertEqual(self.q.step, 6)
        from quests import side
        area = g.world.get("Lush Expanse")
        gate = area.entry_from("The City")
        self.assertIn(gate, side.map_marks(g, area)[0])
        g.go_to_patch(area.name, *next(c for c in area.cells() if c != gate))
        g.quests.check(g)
        self.assertEqual(self.q.step, 6)
        g.go_to_patch(area.name, *gate)
        g.quests.check(g)
        self.assertEqual(self.q.step, 7)
        self.assertTrue(g.mire["returned"])
        self.assertEqual(g.bag.count("Ori's Boot"), 0)

    def test_threshold_counts_nonconsecutive_fights(self):
        self.lose(199)
        self.lose(200)
        self.assertFalse(self.g.mire.get("help"))
        self.lose(199)
        self.assertTrue(self.g.mire["help"])

    def test_retreat_counts_toward_stake(self):
        self.lose(150)
        self.enemy.opening_hp = self.enemy.now("HP")
        mire.retreat(self.screen, self.enemy)
        self.assertTrue(self.g.mire["help"])

    def test_resource_overrides(self):
        self.enemy.stats["MP"] = [50, 50]
        game.combat.starting_values(self.enemy, {"hp": 2000, "sp": 0, "mp": 7})
        self.assertEqual(self.enemy.stats["HP"], [800, 800])
        self.assertEqual(self.enemy.stats["SP"], [0, 80])
        self.assertEqual(self.enemy.stats["MP"], [7, 50])

    def test_brandish_and_constriction(self):
        from enemies import ai
        from testcontent import turnflow
        b = game.combat.Battle(self.g, self.enemy, False)
        b.say = Mock()
        b.hit_chance = lambda *_: 1
        b.acting = self.enemy
        ai.use(b, "brandish")
        for kind in ("attack", "skill"):
            ctx = dict(attacker="Clest", kind=kind)
            self.assertEqual(self.g.mods.apply("combat.damage", 100, ctx), 50)
        effects = []
        b.impact = lambda t: effects.append((t, self.enemy.attack_effect))
        key = "constriction"
        self.enemy.intent = key
        b.play_turn(self.enemy)
        state = ai._state(b)
        self.assertIsNone(self.enemy.intent)
        self.assertTrue(self.enemy.constriction_pending)
        self.assertEqual(effects, [(b.clest, "Constriction")])
        self.assertEqual(self.enemy.attack_effect, "Long Blades")
        b.order_of_turns = lambda: [b.clest]
        b.clest_act = Mock()
        hp = b.clest.now("HP")
        turnflow.resolve(b, [], bonus=b.clest)
        self.assertFalse(b.statuses.has(b.clest, "Stunned"))
        self.assertEqual(b.clest.now("HP"), hp)
        b.say.reset_mock()
        b.play_turn(self.enemy)
        b.say.assert_not_called()
        self.assertFalse(b.statuses.has(b.clest, "Stunned"))
        self.assertEqual(effects, [(b.clest, "Constriction")] * 2)
        self.assertEqual(state["ready"][key], state["turn"] + 7)
        self.assertFalse(ai.usable(b, key))
        self.assertLess(b.clest.now("HP"), hp)
        hp = b.clest.now("HP")
        turnflow.resolve(b, [])
        self.assertEqual(b.clest.now("HP"), hp)
        self.assertFalse(b.statuses.has(b.clest, "Stunned"))
        b.clest_act.assert_not_called()
        turnflow.resolve(b, [turnflow.Declaration(b.clest, game.combat.ATTACK)])
        b.clest_act.assert_called_once()

    def test_second_constriction_ends_speed_bonus(self):
        from enemies import ai
        from testcontent import turnflow
        b = game.combat.Battle(self.g, self.enemy, False)
        b.say = Mock()
        b.hit_chance = lambda *_: 1
        self.enemy.intent = "constriction"
        b.order_of_turns = lambda: [self.enemy]
        turnflow.resolve(b, [], bonus=self.enemy)
        before = ai._state(b)["turn"]
        self.assertTrue(self.enemy.constriction_pending)
        b.enemy_turn = Mock()
        turnflow.resolve(b, [], bonus=self.enemy)
        b.enemy_turn.assert_not_called()
        self.assertFalse(self.enemy.constriction_pending)
        self.assertEqual(ai._state(b)["turn"], before + 1)
        self.assertIn("constriction", ai._state(b)["ready"])

    def test_constriction_dims_receiver(self):
        import io
        from testcontent import battleview as bv
        scr = game.tui.Screen(out=io.StringIO())
        scr.size = lambda: (120, 40)
        b = game.combat.Battle(self.g, self.enemy)
        view = game.combat.BattleScreen(scr, game.GameScreen(scr, self.g), b)
        self.addCleanup(view.close)
        self.enemy.attack_effect = "Constriction"
        b.acting = self.enemy
        view.draw()
        before = scr._compose(*scr.size())
        for target in (b.pine, b.clest):
            waits, dimmed = [], []
            def wait(seconds):
                waits.append(seconds)
                dimmed.append(any(getattr(v, "unlit", False) and v.pixels for v in scr.layers))
            view.playout_wait = wait
            with patch.object(bv.strikes, "Mark", wraps=bv.strikes.Mark) as mark, \
                    patch.object(game.tui, "sfx") as sound, \
                    patch.object(bv, "Reaction", wraps=bv.Reaction) as reaction:
                view.impact(target)
                self.assertIs(mark.call_args.args[2], target)
                self.assertTrue(any(dimmed))
                self.assertAlmostEqual(sum(waits), 41 * bv.SHOT_FRAME)
                sound.assert_not_called()
                view._finish_chain()
                sound.assert_called_once_with("hit")
                reaction.assert_called_once_with(view, target, False)
                view.draw()
            self.assertEqual(scr._compose(*scr.size()), before)

    def test_constriction_fades_before_hit(self):
        from testcontent import battleview as bv
        view = object.__new__(bv.FullScreen)
        view.b = Mock(clest=self.g.clest)
        view.scr = Mock()
        view._corner = lambda _: (12, 6)
        view._cells = lambda _: [[("█", ("red", None, False))]]
        view._centre = lambda _: (20, 10)
        view._size = lambda _: (16, 8)
        layer = game.tui.PixelOverlay(0, 0, 40, 20)
        view._layer = lambda: layer
        view.draw = view._start_pops = Mock()
        view._unhurt = {}
        palette = bv.attack_palette("Constriction", "red")
        with patch.object(game.tui, "sfx") as sound, patch.object(bv, "Reaction"):
            shot = view._strike(self.enemy, self.g.clest, "Constriction",
                                palette, False, False, True, True)
            frames = []
            for delay in shot:
                if delay is None:
                    break
                base = (" ", (None, "#993333", False))
                cells = [[base]*40 for _ in range(20)]
                layer._composite(cells, 40, 20, 0)
                xs = {x for row in cells for x, cell in enumerate(row) if cell != base}
                frames.append((layer.opacity, len(xs)))
            self.assertEqual(frames[0], (0, 0))
            self.assertEqual(frames[-1], (0, 0))
            self.assertLess(frames[30][1], frames[10][1])
            sound.assert_not_called()
            next(shot)
            sound.assert_called_once_with("hit")
            shot.close()

    def test_root_blocks_escape_without_reducing_evasion(self):
        b = game.combat.Battle(self.g, self.enemy)
        b.say = Mock()
        before = b.clest.evasion
        b.statuses.add("Rooted", b.clest, 2)
        self.assertEqual(b.clest.evasion, before)
        with patch.object(b.rng, "random", return_value=0):
            self.assertFalse(b.run_away())
            b._pine_declaration = ("run",)
            b.keeper_turn()
            self.assertIsNone(b.result)
            b.statuses.remove(b.statuses.get(b.clest, "Rooted"))
            self.assertTrue(b.run_away())

    def test_regrowth_and_retreat(self):
        g = self.g
        b = game.combat.Battle(g, self.enemy)
        self.assertTrue(b.statuses.has(self.enemy, "Regrowth"))
        b.end_round()
        b.finish()
        self.enemy.change("HP", -300)
        mire.leave_fight(g, self.enemy)
        self.assertEqual(g.mire["hp"], 500)
        g.bag.add("Wood", 2)
        g.bag.add("Amber Resin")
        with patch.object(game.tui, "notify"):
            mire.craft(self.screen)
        b = game.combat.Battle(g, self.enemy)
        self.assertTrue(b.statuses.has(self.enemy, "Regrowth"))
        b.say = Mock()
        b.opening_effects()
        self.assertEqual(self.enemy.now("HP"), 600)
        from testcontent import turnflow
        pick = turnflow.Declaration(b.pine, ("item", "Resin Stake"))
        b.order_of_turns = lambda: [b.clest, b.pine]
        b.clest_act = Mock()
        events = []
        b.say.side_effect = lambda text, *_: events.append(text)
        b.fx = Mock(action_effects=None)
        b.fx.on_status.side_effect = lambda who, name: events.append((who, name))
        turnflow.resolve(b, [pick], bonus=b.clest)
        index = events.index((self.enemy, "Regrowth removed"))
        self.assertIn("no longer heals", events[index + 1])     # the effect, then the words
        self.assertEqual(events[index], (self.enemy, "Regrowth removed"))
        b.clest_act.assert_not_called()
        self.assertFalse(b.statuses.has(self.enemy, "Regrowth"))
        self.assertEqual(self.enemy.now("HP"), 400)
        self.assertFalse(mire.can_stake(b))
        b.finish()
        self.assertNotIn("Regrowth", mire.persistent_statuses(g))
        game.combat.starting_values(self.enemy, {"HP": 300})
        mire.leave_fight(g, self.enemy)
        mire.fight(self.screen)
        self.assertEqual(self.screen.fight.call_args.kwargs["enemy_start"], {"HP": 300})
        self.assertTrue(mire.trapped(g))

    def test_pine_inventory_pierces(self):
        import io
        from testcontent import turnflow
        g = self.g
        g.bag.add("Resin Stake")
        g.mire["stake"] = True
        b = game.combat.Battle(g, self.enemy)
        scr = game.tui.Screen(out=io.StringIO())
        scr.size = lambda: (120, 40)
        view = game.combat.BattleScreen(scr, game.GameScreen(scr, g), b)
        self.addCleanup(view.close)
        view.playout_wait = lambda *_: None
        with patch("tui.menus.read_key", side_effect=["down", "enter", "enter"]), patch("tui.sfx"):
            pick = turnflow.choose(view, b.pine, [])
        self.assertEqual(pick.choice, ("item", "Resin Stake"))
        b.say = Mock()
        b.order_of_turns = lambda: [b.pine, b.clest]
        with patch.object(view, "_strike", wraps=view._strike) as strike, patch("tui.sfx"):
            turnflow.resolve(b, [pick])
        self.assertEqual(strike.call_args.args[:3], (b.pine, self.enemy, "Pierce"))
        self.assertEqual(self.enemy.now("HP"), 600)
        frames = list(view._pierce(b.pine, self.enemy, False))
        self.assertEqual(sum(bool(contact) for _, contact in frames), 1)
        self.assertFalse(frames[-1][0])

    def test_big_boss_stands_alone_and_resizes(self):
        import io
        from testcontent import squads
        g = self.g
        self.assertEqual(squads.pick_pack(g, mire.BOSS, (4, 6)), [mire.BOSS])
        other = game.combat.make_enemy("Mire Toad", g.rng)
        b = game.combat.Battle(g, [other, self.enemy])
        self.assertEqual(b.enemies, [self.enemy])
        size = (120, 40)
        scr = game.tui.Screen(out=io.StringIO())
        scr.size = lambda: size
        view = game.combat.BattleScreen(scr, game.GameScreen(scr, g), b)
        self.addCleanup(view.close)
        for size in ((120, 40), (80, 24), (166, 42)):
            scr.render()
            view.draw()
            frame = scr._compose(*size)
            # Where there is no room for its name it has its tag.
            self.assertTrue(any(word in "".join(c[0] for c in row)
                                for row in frame for word in ("Regrowth", "RGR")))
            cells = view._cells(self.enemy)
            w, h = view._size(self.enemy)
            self.assertEqual((len(cells[0]), len(cells)), (w, h))
            if size[1] >= 40:
                self.assertEqual((w, h), (32, 16))
            _, y, x = view._pos(self.enemy)
            self.assertLessEqual(y+h+2, view.stage.ih)
            self.assertLessEqual(x+w, view.stage.iw)

    def test_opening_regrowth_plays_heal_once(self):
        import io
        from effects import heal
        g = self.g
        scr = game.tui.Screen(out=io.StringIO())
        scr.size = lambda: (120, 40)
        gs = game.GameScreen(scr, g)
        for hp, gain in ((800, 0), (550, 100), (780, 20), (0, 0)):
            with self.subTest(hp=hp):
                game.combat.starting_values(self.enemy, {"HP": hp})
                b = game.combat.Battle(g, self.enemy)
                view = game.combat.BattleScreen(scr, gs, b)
                b.say = Mock()
                try:
                    with patch.object(heal, "healed") as animation:
                        b.opening_effects()
                        b.opening_effects()
                        self.assertEqual(self.enemy.now("HP"), hp + gain)
                        if gain:
                            animation.assert_called_once_with(view, self.enemy, gain)
                            self.assertIn(f"+{gain} HP", b.say.call_args.args[0])
                        else:
                            animation.assert_not_called()
                finally:
                    view.close()
                    b.finish()
