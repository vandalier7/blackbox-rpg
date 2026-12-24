"""Camp ambushes, interrupted journeys and inn recovery."""
import io
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import city
import combat
import game
import rules
import saving
import tui
import worldmap


class InterruptionTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.scr = tui.Screen(out=io.StringIO())
        self.scr.size = Mock(return_value=(80, 24))
        self.gs = game.GameScreen(self.scr, self.g)
        self.g._autosave = None
        self.g.world.here.enemies = {"Grass Sprite": .5}

    def test_vulnerability_reveal_and_no_star_attacks(self):
        g = self.g
        p = g.world.here
        p.star = "Flower Overgrowth"
        p.enemies[p.star] = 1
        p.explored = .59
        describe = lambda: game.describe_patch(g, g.world.area, g.world.x, g.world.y, styled=True)[1]
        self.assertFalse(any(row.text == "Camp Vulnerability" for row in describe()))
        p.explored = .60
        self.assertTrue(any(row.text == "Camp Vulnerability" for row in describe()))
        self.assertNotIn(p.star, rules.interruption_rates(p, g.mods, g.context()))
        p.enemies = {p.star: 1}
        self.assertEqual(rules.vulnerability(p, g.mods, g.context()), 0)
        self.assertIsNone(rules.rest_ambush(p, 180, g.mods, g.rng, g.context()))
        self.assertIsNone(rules.travel_ambush(p, 20, g.mods, g.rng, g.context()))

    def test_rest_timing_is_late_weighted_and_cannot_run(self):
        g = self.g
        p = g.world.here
        p.enemies = {"Grass Sprite": 1}
        rng = random.Random(3)
        times = [hit[0] for _ in range(4000)
                 if (hit := rules.rest_ambush(p, 240, g.mods, rng, g.context()))]
        self.assertGreater(len(times), 100)
        self.assertGreater(sum(t >= 180 for t in times) / len(times), .5)
        b = combat.Battle(g, combat.make_enemy("Grass Sprite", g.rng), can_run=False)
        b.say = Mock()
        before = g.rng.getstate()
        self.assertFalse(b.run_away())
        self.assertIsNone(b.result)
        self.assertEqual(before, g.rng.getstate())

    def test_pine_defeat_ends_regular_and_bonus_turns(self):
        for bonus in (False, True):
            with self.subTest(bonus=bonus):
                g = game.Game(seed=5)
                b = combat.Battle(g, combat.make_enemy("Grass Sprite", g.rng))
                screen = combat.BattleScreen.__new__(combat.BattleScreen)
                screen.b, screen.say, screen.draw = b, Mock(), Mock()
                b.order_of_turns = Mock(return_value=[b.enemy, b.clest])
                screen.seeker_menu = Mock(return_value=combat.DEFEND)
                b.seeker_defend = Mock()
                def enemy_turn():
                    g.pine.stats["HP"][0] = 0
                b.enemy_turn = Mock(side_effect=enemy_turn)
                if bonus:
                    b.order_of_turns.return_value = [b.clest]
                    b.end_round = Mock(side_effect=lambda: setattr(b, "extra", b.enemy))
                    b.announce_extra = Mock()
                else:
                    b.end_round = Mock()
                with patch("combat.time.sleep"), patch.object(tui, "sfx"):
                    self.assertEqual(screen.run(), "lose")
                self.assertTrue(g.clest.alive)
                self.assertFalse(g.pine.alive)
                b.enemy_turn.assert_called_once()
                if not bonus:
                    b.seeker_defend.assert_not_called()
                    b.end_round.assert_not_called()
                g.recover_defeat()
                self.assertEqual(g.city_pos, city.INN)
                self.assertEqual(g.pine.now("HP"), g.pine.most("HP"))

    def test_loading_a_fallen_party_member_recovers_at_inn(self):
        for member in ("Clest", "Pine"):
            with self.subTest(member=member), tempfile.TemporaryDirectory() as tmp, patch.multiple(
                saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"),
                PROGRESS=str(Path(tmp)/"progress.json")
            ):
                g = game.Game(seed=5)
                g.member(member).stats["HP"][0] = 0
                g.bag.add("Wood", 2)
                g.clock.paused = True
                before = g.clock.now()
                expected = g.defeat_minutes()     # back to the city from here
                saving.save(g)
                loaded = saving.load()
                self.assertEqual(loaded.city_pos, city.INN)
                self.assertTrue(loaded.clest.alive and loaded.pine.alive)
                self.assertEqual(loaded.bag.count("Wood"), g.bag.count("Wood"))
                self.assertEqual((loaded.clock.now() - before) // 60, expected)
                saving.save(loaded)
                self.assertEqual(saving.load().clock.now(), loaded.clock.now())

    def test_defeat_returns_to_inn_and_survives_reload(self):
        g = self.g
        gate = g.spot
        g.enter_city("The City")
        g.city = None
        g.world.change_area("Looming Forest")
        p = g.world.here
        p.explored = .8
        g.bag.add("Wood", 13)
        g.clest.stats["HP"][0] = 0
        g.clest.stats["SP"][0] = 0
        before = g.clock.now()
        inventory = dict(g.bag.items)
        minutes = g.recover_defeat()
        self.assertEqual(g.city, "The City")
        self.assertEqual(g.city_pos, city.INN)
        self.assertEqual(g.spot, gate)
        self.assertEqual(g.clest.now("HP"), g.clest.most("HP"))
        self.assertEqual(g.clest.now("SP"), g.clest.most("SP"))
        self.assertEqual(g.bag.items, inventory)
        self.assertEqual(p.explored, .8)
        self.assertEqual(g.clock.now() - before, minutes * 60)
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            saving, DIR=tmp, RUN=str(Path(tmp)/"run.json"),
            PROGRESS=str(Path(tmp)/"progress.json")
        ):
            saving.save(g)
            loaded = saving.load()
            self.assertEqual(loaded.city_pos, city.INN)
            self.assertEqual(loaded.last_city_exit, gate)

    def test_ambush_interrupts_sleep_with_no_flee(self):
        g = self.g
        before = g.clock.now()
        with patch.object(rules, "rest_ambush", return_value=(150, "Grass Sprite")), \
             patch.object(tui, "wait"), patch.object(tui, "notify"), \
             patch.object(tui, "report"), patch.object(self.gs, "fight", return_value=("win", {})) as fight:
            self.assertEqual(self.gs.rest(), game.REBUILD)
        fight.assert_called_once_with("Grass Sprite", can_run=False)
        self.assertFalse(g.resting)
        self.assertEqual(g.clock.now() - before, 150 * 60)
        self.assertIn("Grass Sprite", g.met)

    def test_travel_resumes_without_prompt(self):
        # An encounter is reported before the remaining travel; no arrival report.
        for outcome, title in (("win", "Victory"), ("run", "Escaped")):
            with self.subTest(outcome=outcome):
                g = self.g
                start = g.spot
                side = next(s for s in worldmap.SIDES
                            if g.world.neighbor(s) and g.world.neighbor(s)[0] == "patch")
                kind, dest = g.world.neighbor(side)
                panel = SimpleNamespace(pick=side, done=False, _fit=Mock(), draw_map=Mock())
                def map_factory(*args, **kw):
                    return SimpleNamespace(painter=Mock(), run=lambda: kw["on_travel"](panel, kind, dest))
                before = g.clock.now()
                sequence = []
                def wait(*args, **kw):
                    self.assertFalse(kw["dim_below"])
                    sequence.append("wait")
                def report(*args, **kw):
                    self.assertEqual(g.spot, start)
                    self.assertEqual(g.clock.now() - before, 8 * 60)
                    self.assertEqual(kw["title"], title)
                    sequence.append("report")
                with patch.object(worldmap, "MapPanel", side_effect=map_factory), \
                     patch.object(rules, "travel_ambush", return_value=(8, "Grass Sprite")), \
                     patch.object(self.gs, "fight", return_value=(outcome, {})), \
                     patch.object(tui, "confirm", return_value=True), patch.object(tui, "wait", side_effect=wait), \
                     patch.object(tui, "report", side_effect=report), patch.object(tui, "report_choice") as choice:
                    self.assertEqual(self.gs.travel(), game.REBUILD)
                choice.assert_not_called()
                self.assertEqual(sequence, ["wait", "report", "wait"])
                self.assertEqual(g.spot, (start[0], *dest))
                self.assertEqual(g.clock.now() - before, 20 * 60)

    def test_ordinary_travel_has_no_report(self):
        g = self.g
        start = g.spot
        side = next(s for s in worldmap.SIDES
                    if g.world.neighbor(s) and g.world.neighbor(s)[0] == "patch")
        kind, dest = g.world.neighbor(side)
        panel = SimpleNamespace(pick=side, done=False, _fit=Mock(), draw_map=Mock())
        def map_factory(*args, **kw):
            return SimpleNamespace(painter=Mock(), run=lambda: kw["on_travel"](panel, kind, dest))
        before = g.clock.now()
        with patch.object(worldmap, "MapPanel", side_effect=map_factory), \
             patch.object(rules, "travel_ambush", return_value=None), \
             patch.object(tui, "confirm", return_value=True), patch.object(tui, "wait") as wait, \
             patch.object(tui, "report") as report:
            self.assertEqual(self.gs.travel(), game.REBUILD)
        wait.assert_called_once()
        self.assertFalse(wait.call_args.kwargs["dim_below"])
        report.assert_not_called()
        self.assertEqual(g.spot, (start[0], *dest))
        self.assertEqual(g.clock.now() - before, game.COST["travel"] * 60)
        self.assertEqual(g.healed, {})

    def test_exploration_calms_travel_and_foraging(self):
        g = self.g
        p = g.world.here
        p.enemies = {"Grass Sprite": .5}
        ctx = dict(g.context(), activity="travel")
        risk = {}
        for explored in (0.0, 0.5, 1.0):
            p.explored = explored
            risk[explored] = rules.interruption_rates(p, g.mods, ctx)["Grass Sprite"]
        self.assertAlmostEqual(risk[0.5] / risk[0.0], 0.625)
        self.assertAlmostEqual(risk[1.0] / risk[0.0], 0.25)
        fights = {}
        for explored in (0.0, 1.0):
            p.explored = explored
            rng = random.Random(1)
            fights[explored] = sum(len(rules.encounter_points(
                p, 600, g.mods, rng, dict(g.context(), activity="forage")))
                for _ in range(300))
        self.assertLess(fights[1.0], fights[0.0] * 0.5)

    def test_explore_greys_out_when_fully_explored(self):
        def explore_option():
            return next(o for o in self.gs.menu_options()
                        if getattr(o, "label", None) == "Explore")
        self.g.world.here.explored = 0.5
        self.assertTrue(explore_option().enabled)
        self.g.world.here.explored = 1.0
        self.assertFalse(explore_option().enabled)

    def test_defeated_traveler_never_arrives_or_gets_loot(self):
        g = self.g
        side = next(s for s in worldmap.SIDES
                    if g.world.neighbor(s) and g.world.neighbor(s)[0] == "patch")
        kind, dest = g.world.neighbor(side)
        panel = SimpleNamespace(pick=side, done=False, _fit=Mock(), draw_map=Mock())
        def map_factory(*args, **kw):
            return SimpleNamespace(painter=Mock(), run=lambda: kw["on_travel"](panel, kind, dest))
        def lose(screen):
            g.clest.stats["HP"][0] = 0
            return "lose"
        before = g.clock.now()
        inventory = dict(g.bag.items)
        with patch.object(worldmap, "MapPanel", side_effect=map_factory), \
             patch.object(rules, "travel_ambush", return_value=(8, "Grass Sprite")), \
             patch.object(combat.BattleScreen, "run", lose), \
             patch.object(self.gs, "defeat_narration") as narration, \
             patch.object(tui, "confirm", return_value=True), patch.object(tui, "wait"), \
             patch.object(tui, "report"), patch.object(tui, "report_choice") as choice:
            self.assertEqual(self.gs.travel(), game.REBUILD)
        choice.assert_not_called()
        self.assertTrue(panel.done)
        self.assertEqual(g.city, "The City")
        self.assertEqual(g.city_pos, city.INN)
        self.assertEqual(g.bag.items, inventory)
        enemy, minutes = self.gs._defeat_arrival
        self.assertEqual(enemy, "Grass Sprite")
        self.assertGreaterEqual(minutes, 24 * 60)     # route back x1.5 + a day
        self.assertEqual(g.clock.now() - before, (8 + minutes) * 60)
        narration.assert_called_once_with(["Clest"], ["Pine"], "The City")

    def test_defeat_narration_and_fade_report_order(self):
        g, screen = self.g, self.scr
        for size in ((80,24),(120,40),(166,42)):
            with self.subTest(size=size):
                screen.size.return_value = size
                screen.brightness = 1
                recorded = []
                def capture():
                    rows = screen._compose(*size)
                    recorded.append(rows)
                    return None
                with patch.object(game.time, "sleep"), patch.object(screen, "render", side_effect=capture), patch.object(tui, "_flush_input"):
                    self.gs.defeat_narration(["Pine"], ["Clest"], "The City")
                self.assertTrue(all(c[0]==" " and c[1][1]=="black" for r in recorded[0] for c in r))
                self.assertIn("Clest drags Pine's unconscious body away", " ".join("".join(c[0] for c in r).strip() for r in recorded[-2]))
                self.assertEqual(screen.brightness, 0)
                self.gs._defeat_arrival = ("Grass Sprite", 3001)
                sequence = []
                def fade():
                    self.assertTrue(any(p.title == "Inn" for p in screen.layers))
                    self.assertEqual(screen.brightness, 0)
                    screen.brightness = 1
                    sequence.append("fade")
                def report(scr, lines, **kwargs):
                    self.assertEqual(sequence, ["fade"])
                    self.assertEqual(screen.brightness, 1)
                    self.assertEqual(kwargs["title"], "Defeat")
                    self.assertTrue(any(getattr(getattr(l, "detail", None), "value", "") == "2d 2h 01m" for l in lines))
                    sequence.append("report")
                with patch.object(screen, "fade_from_black", side_effect=fade), patch.object(tui, "report", side_effect=report), patch("tui.menus.read_key",return_value="esc"):
                    self.gs.defeat_arrival()
                self.assertEqual(sequence, ["fade","report"])
                self.assertIsNone(self.gs._defeat_arrival)

    def test_fade_scales_terminal_art_and_text(self):
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(80,24))
        panel = tui.Panel(scr, 0, 0, 10, 4, bg="#204060", border=None)
        panel.write(0, "X", fg="#ffffff")
        scr.brightness = 0
        self.assertEqual(scr._compose(80,24)[0][0], (" ", ("black","black",False)))
        scr.brightness = .5
        self.assertEqual(scr._compose(80,24)[0][0][1][:2], ("#808080","#102030"))
        scr.brightness = 1
        self.assertEqual(scr._compose(80,24)[0][0][1][:2], ("#ffffff","#204060"))

    def test_day_night_risk_and_crossing_boundary(self):
        g = self.g
        p = g.world.here
        p.day_vulnerability, p.night_vulnerability = .05, .20
        ctx = dict(g.context(), danger=1)
        self.assertAlmostEqual(rules.vulnerability(p, g.mods, dict(ctx, night=False)), .05)
        self.assertAlmostEqual(rules.vulnerability(p, g.mods, dict(ctx, night=True)), .20)
        # One hour of day, three of night.
        ctx["start_time"] = 18 * 3600
        self.assertAlmostEqual(rules.rest_vulnerability(p, 240, g.mods, ctx), .1625)
        # Two hours of night, two of day.
        ctx["start_time"] = 2 * 3600
        self.assertAlmostEqual(rules.rest_vulnerability(p, 240, g.mods, ctx), .125)
        # A zero-risk daytime cannot contain an ambush.
        p.day_vulnerability = 0
        p.night_vulnerability = 1
        ctx["start_time"] = 18 * 3600
        rng = random.Random(10)
        hits = [hit for _ in range(200)
                if (hit := rules.rest_ambush(p, 240, g.mods, rng, ctx))]
        self.assertTrue(hits)
        self.assertTrue(all(60 <= minute < 240 for minute, _ in hits))

    def test_patch_vulnerability_persisted_and_legacy_migrated(self):
        g = self.g
        p = g.world.here
        expected = rules.assign_vulnerability(p)
        config = p.config()
        restored = worldmap.Patch(p.kind, p.seed)
        restored.restore(config, p.progress())
        self.assertEqual(rules.assign_vulnerability(restored), expected)
        del config["day_vulnerability"]
        del config["night_vulnerability"]
        restored.restore(config, p.progress())
        self.assertEqual(rules.assign_vulnerability(restored), expected)

    def test_day_night_risk_visible_and_fits(self):
        g = self.g
        p = g.world.here
        p.explored = .6
        p.day_vulnerability, p.night_vulnerability = .05, .20
        _, lines = game.describe_patch(g, g.world.area, g.world.x, g.world.y, styled=True)
        line = next(row for row in lines if row.text == "Camp Vulnerability")
        self.assertEqual(line.value, "5% 20%")
        for size in ((80, 24), (120, 40), (166, 42)):
            self.scr.size.return_value = size
            self.gs.patch.apply_layout(*size)
            self.gs.draw_patch(self.gs.patch)
            rows = ["".join(cell[0] for cell in row) for row in self.gs.patch.grid]
            self.assertTrue(any(("Vuln." in row or "Vulnerability" in row) and
                                "5%" in row and "20%" in row for row in rows), rows)
            i = next(i for i,row in enumerate(rows) if "Exploration" in row)
            self.assertIn("60%", rows[i])
            self.assertTrue(self.gs.patch.bars[0].row == i)
            v = next(i for i,row in enumerate(rows) if "Vuln" in row)
            self.assertEqual(rows[v-1][1:-1].strip(), "")
            self.assertTrue(rows[next(i for i,r in enumerate(rows) if "Resources" in r)-1][1:-1].strip()=="")
            self.assertTrue(rows[next(i for i,r in enumerate(rows) if "Enemies" in r)-1][1:-1].strip()=="")
            for hour, color, pct in ((10, "yellow", "5%"), (20, "#a8c9ff", "20%")):
                g.clock.set(hour*3600)
                self.gs.animate_vulnerability(1.0)
                cells = self.gs.patch.grid
                r=next(i for i,row in enumerate(cells) if pct in "".join(c[0] for c in row) and "Vuln" in "".join(c[0] for c in row))
                text="".join(c[0] for c in cells[r])
                self.assertEqual(cells[r][text.index(pct)][1][0], color)
                self.gs.animate_vulnerability(1.5)
                self.assertEqual(cells[r][text.index(pct)][1][0], "gray")
