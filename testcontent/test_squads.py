"""[TEST] fights against up to 3 enemies (testcontent/squads.py)."""
import io
import random
import unittest
from unittest.mock import patch

import testing  # noqa: F401  (installs the test content)
import combat
import tui
from testcontent import squads as SQ


def pack(names, levels=(6, 8), seed=3):
    g = testing.Game(seed=seed)
    group = SQ.make_pack(g, names, levels)
    return g, combat.Battle(g, group)


def play(b, rounds=60):
    """A whole fight, headless, like BattleScreen.run."""
    def check():
        if not b.clest.alive:
            b.result = "lose"
        elif not any(e.alive for e in b.enemies):
            b.result = "win"
    for _ in range(rounds):
        for f in b.order_of_turns():
            if b.result or not f.alive:
                continue
            b.play_turn(f, lambda: combat.ATTACK)
            check()
        if b.result:
            break
        b.end_round()
        while b.extra and b.result is None:
            who, b.extra = b.extra, None
            b.play_turn(who, lambda: combat.ATTACK)
            check()
        if b.result:
            break
    b.finish()
    return b.result


class Names(unittest.TestCase):
    def test_duplicates_get_letters_but_still_look_up(self):
        g, b = pack(["Bark Sprite", "Bark Sprite", "Thistle Bee"], (2, 4))
        names = [e.name for e in b.enemies]
        self.assertEqual([str(n) for n in names], ["Bark Sprite A", "Bark Sprite B", "Thistle Bee"])
        self.assertEqual(names[0], "Bark Sprite")
        self.assertNotEqual(names[0], names[1])
        self.assertIn(names[1], combat.ENEMIES)
        self.assertIs(combat.ENEMIES.get(names[1]), combat.ENEMIES["Bark Sprite"])

    def test_one_enemy_is_unchanged(self):
        g = testing.Game(seed=3)
        e = combat.make_enemy("Bark Sprite", g.rng, (2, 4))
        b = combat.Battle(g, e)
        self.assertIs(b.enemy, e)
        self.assertEqual(b.enemies, [e])
        self.assertEqual(type(e.name), str)


class Rules(unittest.TestCase):
    def test_everyone_takes_turns(self):
        g, b = pack(["Bark Sprite", "Thistle Bee", "Dust Sprite"], (2, 4))
        order = b.order_of_turns()
        for e in b.enemies:
            self.assertTrue(any(f is e for f in order))

    def test_enemy_is_whoever_acts(self):
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        seen = []
        orig = combat.Battle.enemy_turn
        with patch.object(combat.Battle, "enemy_turn",
                          lambda self: (seen.append(self.enemy), orig(self))[1]):
            for e in b.enemies:
                b.play_turn(e)
        self.assertIs(seen[0], b.enemies[0])
        self.assertIs(seen[1], b.enemies[1])

    def test_clest_hits_the_target(self):
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        b.clest.stats["SP"] = [99, 99]
        b.target = b.enemies[1]
        hp = [e.now("HP") for e in b.enemies]
        with patch.object(b, "hits", lambda a, d: True):
            b.play_turn(b.clest, lambda: combat.ATTACK)
        self.assertEqual(b.enemies[0].now("HP"), hp[0])
        self.assertLess(b.enemies[1].now("HP"), hp[1])

    def test_target_moves_on_when_it_falls(self):
        g, b = pack(["Bark Sprite", "Thistle Bee", "Dust Sprite"], (2, 4))
        b.target = b.enemies[0]
        b.enemies[0].stats["HP"][0] = 0
        SQ.retarget(b)
        self.assertIs(b.target, b.enemies[1])
        self.assertTrue(SQ.cycle_target(b, 1))
        self.assertIs(b.target, b.enemies[2])
        self.assertTrue(SQ.cycle_target(b, 1))
        self.assertIs(b.target, b.enemies[1])      # skips the fallen one

    def test_statuses_stay_on_their_holder(self):
        g, b = pack(["Bark Sprite", "Bark Sprite"], (2, 4))
        a, c = b.enemies
        b.statuses.add("Blunted", a, 3, "own")
        hit_a = g.mods.apply("combat.damage", 10.0, b.ctx(attacker=a.name, defender="Clest"))
        hit_c = g.mods.apply("combat.damage", 10.0, b.ctx(attacker=c.name, defender="Clest"))
        self.assertLess(hit_a, hit_c)

    def test_whole_fights_end(self):
        for seed in range(8):
            g, b = pack(["Bark Sprite", "Thistle Bee", "Dust Sprite"], (2, 4), seed)
            b.clest.stats["HP"] = [999, 999]
            for e in b.enemies:
                e.stats["HP"] = [12, 12]
            self.assertEqual(play(b), "win")
            self.assertFalse(any(e.alive for e in b.enemies))

    def test_every_enemy_gets_sp_back(self):
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        for e in b.enemies:
            e.stats["SP"][0] = 0
        b.end_round()
        for e in b.enemies:
            self.assertEqual(e.now("SP"), combat.SP_REGEN)


class Rewards(unittest.TestCase):
    def test_each_kill_is_credited(self):
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        for e in b.enemies:
            e.stats["HP"][0] = 0
        events = []
        with patch.object(g, "event", lambda kind, **kw: events.append(kw.get("enemy"))):
            drops = b.roll_drops()
            g.register_victory("Bark Sprite", drops)
        self.assertEqual(sorted(e for e in events if e), ["Bark Sprite", "Thistle Bee"])


class Packs(unittest.TestCase):
    def test_bosses_and_humans_fight_alone(self):
        g = testing.Game(seed=3)
        for _ in range(50):
            self.assertEqual(SQ.pick_pack(g, "Old Bramblehide", (6, 8), ["Bark Sprite"]),
                             ["Old Bramblehide"])

    def test_sizes(self):
        g = testing.Game(seed=3)
        sizes = {len(SQ.pick_pack(g, "Mire Toad", (6, 8), ["Mire Toad", "Spore Puff"]))
                 for _ in range(300)}
        self.assertEqual(sizes, {1, 2, 3})
        self.assertEqual(SQ.pack_sizes(None), (0.0, 0.0))
        self.assertLessEqual(len(SQ.pick_pack(g, "Grass Sprite", None, ["Grass Sprite"])), 1)

    def test_members_are_weaker(self):
        g = testing.Game(seed=3)
        solo = SQ.make_pack(g, ["Bark Sprite"], (2, 2))[0]
        duo = SQ.make_pack(g, ["Bark Sprite", "Bark Sprite"], (2, 2))[0]
        self.assertLess(duo.most("HP"), solo.most("HP"))


class Harder(unittest.TestCase):
    def test_the_chief_brings_his_men(self):
        g = testing.Game(seed=3)
        names = SQ.pick_pack(g, "Bandit Chief", None)
        self.assertEqual(names, ["Bandit Chief", "Bandit", "Bandit"])
        group = SQ.make_pack(g, names, None)
        self.assertTrue(all(e.level == group[0].level for e in group))
        b = combat.Battle(g, group)
        self.assertEqual([str(e.name) for e in b.enemies],
                         ["Bandit Chief", "Bandit A", "Bandit B"])

    def test_bosses_get_furious_once(self):
        g, b = pack(["Old Bramblehide"], (6, 8))
        e = b.enemies[0]
        atk, spd = e.atk, e.spd
        e.stats["HP"][0] = e.most("HP") // 2
        b.play_turn(b.clest, lambda: combat.DEFEND)
        self.assertTrue(e.phased)
        self.assertGreater(e.atk, atk)
        self.assertEqual(e.spd, spd + SQ.PHASE_SPD)
        b.play_turn(b.clest, lambda: combat.DEFEND)
        self.assertEqual(e.spd, spd + SQ.PHASE_SPD)        # only once

    def test_ordinary_enemies_never_get_furious(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        b.enemies[0].stats["HP"][0] = 1
        b.play_turn(b.clest, lambda: combat.DEFEND)
        self.assertFalse(getattr(b.enemies[0], "phased", False))

    def test_later_packs_hit_closer_to_full(self):
        g = testing.Game(seed=3)
        low = SQ.make_pack(g, ["Mire Toad", "Mire Toad"], (2, 2))[0]
        g2 = testing.Game(seed=3)
        solo = combat.make_enemy("Mire Toad", g2.rng, (6, 6))
        g3 = testing.Game(seed=3)
        high = SQ.make_pack(g3, ["Mire Toad", "Mire Toad"], (6, 6))[0]
        self.assertAlmostEqual(high.most("HP") / solo.most("HP"), SQ.PACK_SCALE_HIGH[2][0], 1)
        self.assertLess(SQ.PACK_SCALE[2][0], SQ.PACK_SCALE_HIGH[2][0])
        del low


class HitsEveryone(unittest.TestCase):
    def setUp(self):
        self.g, self.b = pack(["Bark Sprite", "Thistle Bee", "Dust Sprite"], (2, 4))
        self.b.clest.stats["SP"] = [99, 99]
        for e in self.b.enemies:
            e.stats["HP"] = [500, 500]

    def hp(self):
        return [e.now("HP") for e in self.b.enemies]

    def test_sweeping_blow_hits_all_three(self):
        import battle_skills
        b = self.b
        b.target = b.enemies[1]
        with patch.object(b, "hits", lambda a, d: True):
            battle_skills.HANDLERS["r_sweep"](b, __import__("active_skills").SKILLS["r_sweep"], "[x]")
        self.assertTrue(all(h < 500 for h in self.hp()))
        hit = 500 - b.enemies[1].now("HP")
        self.assertGreater(hit, 500 - b.enemies[0].now("HP"))   # the target takes the most

    def test_piercing_thrust_hits_one_more(self):
        import battle_skills
        import active_skills
        b = self.b
        with patch.object(b, "hits", lambda a, d: True):
            battle_skills.HANDLERS["r_pierce"](b, active_skills.SKILLS["r_pierce"], "[x]")
        self.assertEqual(sum(1 for h in self.hp() if h < 500), 2)

    def test_thornburst_hits_every_enemy(self):
        from testcontent import fatten as FAT
        b = self.b
        FAT.RUNE_SPELLS["Thornburst"][2](b, 1.0)
        self.assertTrue(all(h < 500 for h in self.hp()))

    def test_whirlwind_spills_over(self):
        import battle_skills
        b = self.b
        with patch.object(b, "hits", lambda a, d: True):
            battle_skills.use(b, "whirlwind")
        self.assertTrue(all(h < 500 for h in self.hp()))


class Screen(unittest.TestCase):
    def test_draws_three_and_aims(self):
        g, b = pack(["Bark Sprite", "Thistle Bee", "Dust Sprite"], (2, 4))
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        s = combat.BattleScreen(gs.scr, gs, b)
        self.assertIsInstance(s, SQ.SquadScreen)
        self.assertEqual(len(s.spots()) if s.full else len(s.cols), 5 if s.full else 3)
        s.draw()
        keys = iter(["enter", "right", "enter"])
        with patch.object(tui.menus, "read_key", lambda: next(keys)):
            choice = s.seeker_menu()
        self.assertEqual(choice, combat.ATTACK)
        self.assertIs(b.target, b.enemies[1])
        s.close()


class PineIsBack(unittest.TestCase):
    def test_knocked_out_is_not_a_defeat_and_he_gets_up(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        b.pine.stats["HP"][0] = 0
        b.play_turn(b.enemies[0])                   # notices he's down
        self.assertFalse(b.pine.alive)
        for _ in range(SQ.PINE_GETS_UP):
            b.end_round()
        self.assertTrue(b.pine.alive)
        self.assertEqual(b.pine.now("HP"), round(b.pine.most("HP") * SQ.PINE_UP_HP))

    def test_clest_can_help_him_up(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        b.pine.stats["HP"][0] = 0
        b.play_turn(b.clest, lambda: SQ.HELP)
        self.assertTrue(b.pine.alive)

    def test_screen_loses_only_when_clest_falls(self):
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        s = combat.BattleScreen(gs.scr, gs, b)
        b.pine.stats["HP"][0] = 0
        with patch.object(s, "say"):
            s.check_result()
            self.assertIsNone(b.result)
            b.clest.stats["HP"][0] = 0
            s.check_result()
        self.assertEqual(b.result, "lose")
        s.close()

    def test_won_fight_leaves_him_standing(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        b.pine.stats["HP"][0] = 0
        b.result = "win"
        b.finish()
        self.assertTrue(b.pine.alive)

    def test_aimed_attacks_hit_pine(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        e = b.enemies[0]
        e.intent, e.intent_target = "attack", b.pine
        e.stats["SP"][0] = 99
        hp = b.pine.now("HP")
        with patch.object(b, "hits", lambda a, d: True):
            b.play_turn(e)
        self.assertLess(b.pine.now("HP"), hp)

    def test_only_striking_moves_are_aimed(self):
        self.assertTrue(SQ.strikes("attack"))
        self.assertFalse(SQ.strikes("rest"))
        from testcontent import enemies as E
        hitters = [k for k in E.SKILLS if SQ.strikes(k)]
        self.assertTrue(hitters)
        self.assertLess(len(hitters), len(E.SKILLS))

    def test_ward_and_heal_on_himself(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        if "Ward" not in b.pine.spells:
            b.pine.spells.append("Ward")
        b.pine.stats["MP"][0] = 99
        SQ.cast_on(b, "Ward", b.pine)
        self.assertGreater(b.pine_ward, 0)
        self.assertEqual(b.ward, 0)                 # not Clest's
        e = b.enemies[0]
        hp = b.pine.now("HP")
        dmg = b.damage(e, b.pine, 5)
        self.assertEqual(dmg, 0)
        self.assertEqual(b.pine.now("HP"), hp)
        g.bag.add("Health Potion")
        b.pine.stats["HP"][0] = 10
        SQ.item_on(b, "Health Potion", b.pine)
        self.assertGreater(b.pine.now("HP"), 10)

    def test_a_hit_through_pines_ward_draws_the_real_clest(self):
        for size in ((138, 44), (76, 23)):
            for ward in (5, 500):                   # it breaks, it holds
                g, b = pack(["Bark Sprite"], (2, 4))
                scr = tui.Screen(out=io.StringIO())
                scr.size = lambda: size
                s = combat.BattleScreen(scr, testing.GameScreen(scr, g), b)
                clest, e = b.clest, b.enemies[0]
                b.pine.stats["HP"] = [200, 200]
                b.pine_ward, b.ward = ward, 7
                e.intent, e.intent_target, e.atk = "attack", b.pine, 40
                e.stats["SP"][0] = 99
                draw, drawn = s.draw, []
                s.draw = lambda: (drawn.append((b.clest, b.ward)), draw())
                with patch.object(b, "hits", lambda a, d: True), \
                        patch("time.sleep"), patch.object(tui, "read_key", lambda *a: "enter"):
                    b.play_turn(e)
                s.close()
                self.assertTrue(drawn)
                self.assertTrue(all(who is clest and w == 7 for who, w in drawn))
                self.assertIs(b.clest, clest)
                self.assertEqual(b.ward, 7)         # hers is untouched
                self.assertEqual(b.pine.now("HP") < 200, ward == 5)
                self.assertLess(b.pine_ward, ward)

    def test_player_picks_pines_turn(self):
        g, b = pack(["Bark Sprite"], (2, 4))
        g.bag.add("Health Potion")
        b.clest.stats["HP"][0] = 10
        b._pine_declaration = ("item", "Health Potion", b.clest)
        b.play_turn(b.pine)
        self.assertGreater(b.clest.now("HP"), 10)


class PineMenu(unittest.TestCase):
    def menu(self, keys, spells=("Regenerate",)):
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        b.pine.spells[:] = list(spells)
        b.pine.spell_loadout = list(spells)
        b.pine.stats["MP"][0] = 99
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        s = combat.BattleScreen(gs.scr, gs, b)
        it = iter(keys)
        with patch.object(tui.menus, "read_key", lambda: next(it)):
            act = s.pine_menu()
        s.close()
        return b, act

    def test_wait(self):
        b, act = self.menu(["down", "down", "enter"])
        self.assertEqual(act, ("wait",))

    def test_buff_asks_who(self):
        b, act = self.menu(["enter", "enter", "down", "enter"])
        self.assertEqual(act, ("spell", "Regenerate", b.pine))

    def test_back_out_and_choose_again(self):
        b, act = self.menu(["enter", "esc", "down", "down", "enter"])
        self.assertEqual(act, ("wait",))


class Zap(unittest.TestCase):
    def test_small_screens_shoot_too(self):
        import time
        g, b = pack(["Bark Sprite", "Thistle Bee"], (2, 4))
        scr = tui.Screen(out=io.StringIO())
        scr.size = lambda: (76, 23)
        gs = testing.GameScreen(scr, g)
        s = combat.BattleScreen(scr, gs, b)
        self.assertFalse(s.full)
        n = len(scr.layers)
        with patch.object(time, "sleep"):
            s.shoot(b.enemies[1], b.pine)
            b.acting = b.enemies[0]
            s.impact(b.clest)
        self.assertEqual(len(scr.layers), n)           # nothing stays drawn
        self.assertIs(s._hit, b.clest)
        s.close()


if __name__ == "__main__":
    unittest.main()
