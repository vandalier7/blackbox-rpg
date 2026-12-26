"""Skills, statuses, cooldowns, attack SP and loadouts in battle."""
import unittest
from unittest.mock import Mock

import battle_skills
import combat
import game


class BattleSkillTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.c = self.g.clest
        self.e = combat.make_enemy("Rock Sprite", self.g.rng)   # no thorns
        self.b = combat.Battle(self.g, self.e)
        self.b.say = Mock()
        self.b.rng = Mock()
        self.b.rng.randint.return_value = 0
        self.b.rng.random.return_value = 0.5     # hits, no crit
        self.b.rng.uniform.return_value = 0
        self.b.hit_chance = lambda a, d: 0.99
        self.e.stats["HP"] = [999, 999]
        self.e.defense, self.e.resistance = 0, 0
        self.c.active_skills = set(battle_skills.HANDLERS)

    def wield(self, weapon):
        self.g.equipment.setdefault("Clest", {})["Weapon"] = weapon

    def clest_turn(self, skill=None):
        if skill:
            self.b.pending_skill = skill
        return self.b.play_turn(self.c, lambda: combat.SKILL if skill else combat.ATTACK)

    # ---- 1: SP
    def test_attack_sp_costs_and_regen(self):
        self.c.stats["SP"] = [100, 100]
        self.wield("Sword")
        self.assertEqual(self.b.attack_cost(), 3)
        for roll, cost in ((-1, 2), (0, 3), (1, 4)):
            self.b.rng.randint.return_value = roll
            self.c.stats["SP"][0] = 50
            self.b.seeker_attack()
            self.assertEqual(self.c.now("SP"), 50 - cost)
        self.wield("Greatsword")
        self.assertEqual(self.b.attack_cost(), 4)
        self.c.stats["SP"][0] = 3
        self.assertFalse(self.b.can_attack())
        self.c.stats["SP"][0] = 50
        sp_enemy = self.e.now("SP")
        self.e.stats["SP"][0] = 0
        self.b.advance_speed = Mock()
        self.b.end_round()
        self.assertEqual(self.c.now("SP"), 51)
        self.assertEqual(self.e.now("SP"), combat.SP_REGEN)
        self.g.mods.add("combat.attack_sp", add=-1)
        self.assertEqual(self.b.attack_cost(), 3)

    # ---- 2: skills and cooldowns
    def test_bash_cooldown_counts_clest_turns_after_the_cast(self):
        self.wield("Greatsword")
        self.c.stats["SP"] = [100, 100]
        hp = self.e.now("HP")
        self.clest_turn("bash")
        self.assertEqual(hp - self.e.now("HP"), int(1.3 * self.c.atk + 8))
        self.assertEqual(self.c.now("SP"), 94)
        self.assertEqual(self.b.cooldowns["bash"], 2)         # next turn: 2 left
        self.assertTrue(self.b.skill_problem("bash"))
        self.clest_turn()
        self.assertEqual(self.b.cooldowns["bash"], 1)
        self.clest_turn()
        self.assertEqual(self.b.cooldowns["bash"], 0)
        self.assertIsNone(self.b.skill_problem("bash"))

    def test_weapon_sp_and_once_per_battle_checks(self):
        self.wield("Sword")
        self.assertIn("Needs", self.b.skill_problem("bash"))
        self.c.stats["SP"][0] = 0
        self.assertIn("SP", self.b.skill_problem("precise"))
        self.c.stats["SP"][0] = 50
        self.assertIn("50%", self.b.skill_problem("second_wind"))
        self.c.stats["HP"][0] = 10
        self.assertIsNone(self.b.skill_problem("second_wind"))
        self.clest_turn("second_wind")
        self.assertGreater(self.c.now("HP"), 10)
        self.c.stats["HP"][0] = 10
        self.assertIn("Once", self.b.skill_problem("second_wind"))

    def test_skill_mod_keys(self):
        self.wield("Greatsword")
        self.g.mods.add("skill.sp_cost", fn=lambda v, ctx: v - 1 if ctx["skill"] == "bash" else v)
        self.g.mods.add("weapon.atk", add=5)
        self.g.mods.add("skill.power", add=10)
        self.g.mods.add("skill.cooldown", add=1)
        sp, hp = self.c.now("SP"), self.e.now("HP")
        self.clest_turn("bash")
        self.assertEqual(sp - self.c.now("SP"), 5)
        self.assertEqual(hp - self.e.now("HP"), int(1.3 * self.c.atk + 8 + 10))
        self.assertEqual(self.b.cooldowns["bash"], 3)

    # ---- 3: statuses
    def test_body_slam_stuns_for_one_enemy_turn(self):
        self.clest_turn("slam")
        self.assertTrue(self.b.statuses.has(self.e, "Stunned"))
        self.b.enemy_turn = Mock()
        self.b.play_turn(self.e)
        self.b.enemy_turn.assert_not_called()
        self.assertFalse(self.b.statuses.has(self.e, "Stunned"))
        self.b.play_turn(self.e)
        self.b.enemy_turn.assert_called_once()

    def test_roar_at_full_health_uses_effective_ten(self):
        self.g.mods.add("attr.TEN", add=6)
        self.clest_turn("roar")
        self.assertAlmostEqual(self.c.effective_attrs()["BRU"], 18)

    def test_roar_raises_bru_through_mods_for_two_turns(self):
        self.c.stats["HP"][0] = self.c.most("HP") * 3 // 10        # 30% HP
        atk = self.c.atk
        self.clest_turn("roar")
        self.assertAlmostEqual(self.c.effective_attrs()["BRU"], 22)  # +120% of TEN
        self.assertGreater(self.c.atk, atk)
        self.assertTrue(any(src.startswith("status:") for _, src, _, _ in self.g.mods.listing()))
        self.clest_turn()
        self.assertTrue(self.b.statuses.has(self.c, "Roar"))
        self.clest_turn()
        self.assertFalse(self.b.statuses.has(self.c, "Roar"))
        self.assertEqual(self.c.effective_attrs()["BRU"], 10)

    def test_finish_clears_every_status_mod(self):
        self.clest_turn("berserk")
        self.b.statuses.add("Exposed", self.e, 3)
        self.assertTrue(self.g.mods.listing())
        self.b.finish()
        # gear enchants are permanent mods (enchanting.py), not battle ones
        self.assertEqual([m for m in self.g.mods.listing() if m[1] != "enchant"], [])
        self.assertEqual(self.c.effective_attrs()["BRU"], 10)

    def test_guarded_exposed_and_unbroken(self):
        self.b.statuses.add("Guarded", self.c, 1, "enemy", cut=0.5)
        self.c.stats["HP"][0] = 100
        self.assertEqual(self.b.damage(self.e, self.c, 22), 8)      # (11 - 2 DEF) x 95% RES
        self.e.defense = 4
        self.b.statuses.add("Exposed", self.e, 3)
        self.assertEqual(self.b.damage(self.c, self.e, 10, kind="skill"), 8)
        self.b.statuses.add("Unbroken", self.c, 3)
        self.c.stats["HP"][0] = 5
        self.b.damage(self.e, self.c, 500)
        self.assertEqual(self.c.now("HP"), 1)
        self.assertFalse(self.b.statuses.has(self.c, "Unbroken"))

    def test_steadfast_blocks_stun_and_bleeding_stacks(self):
        self.b.statuses.add("Steadfast", self.c, 3)
        self.assertIsNone(self.b.statuses.add("Stunned", self.c, 1))
        for _ in range(7):
            self.b.statuses.add("Bleeding", self.e, 3, "round")
        self.assertEqual(self.b.statuses.get(self.e, "Bleeding").data["stacks"], 5)
        hp = self.e.now("HP")
        self.b.statuses.end_round()
        self.assertEqual(hp - self.e.now("HP"), 15)

    def test_every_skill_runs(self):
        self.c.stats["HP"] = [20, 100]
        self.c.stats["SP"] = [999, 999]
        for key in battle_skills.HANDLERS:
            with self.subTest(key):
                self.b.cooldowns.clear()
                self.b.used_once.clear()
                import active_skills
                self.wield((active_skills.SKILLS[key].weapons or ("Sword",))[0])
                self.c.stats["HP"][0] = 20
                self.assertIsNone(self.b.skill_problem(key))
                self.clest_turn(key)
                self.b.play_turn(self.e)
                self.b.finish()

    # ---- 4: Precise Strike
    def test_precise_strike_crit_chance(self):
        self.wield("Dual Blades")
        self.assertAlmostEqual(self.b.crit_chance(self.c, self.e, 0.70), 0.80)
        self.b.rng.random.side_effect = [0.0, 0.75]   # hit, crit under 80%
        hp = self.e.now("HP")
        self.clest_turn("precise")
        self.assertEqual(hp - self.e.now("HP"), int((0.9 * self.c.atk + 5) * 1.5))

    # ---- 5: slots
    def test_slots_and_loadout(self):
        c = self.c
        self.assertEqual(c.skill_slots(), 2)
        c.loadout = []
        self.assertTrue(c.equip("bash"))
        self.assertTrue(c.equip("slam"))
        self.assertFalse(c.equip("roar"))
        self.g.mods.add("seeker.skill_slots", add=1)
        self.assertTrue(c.equip("roar"))
        self.g.mods.add("seeker.skill_slots", add=20)
        self.assertEqual(c.skill_slots(), 7)
        c.unequip("slam")
        self.assertEqual(c.equipped(), ["bash", "roar"])
        c.active_skills.discard("bash")
        self.assertEqual(c.equipped(), ["roar"])

    def test_loadout_is_saved(self):
        import saving
        self.c.loadout = ["bash", "slam"]
        data = saving._enc_fighter(self.c)
        fresh = game.Game(seed=1)
        saving._dec_fighter(fresh.clest, data)
        self.assertEqual(fresh.clest.loadout, ["bash", "slam"])


if __name__ == "__main__":
    unittest.main()


class SkillPanelTests(unittest.TestCase):
    def setUp(self):
        import io
        import tui
        self.g = game.Game(seed=5)
        self.c = self.g.clest
        self.c.active_skills = {"bash", "lunge", "roar"}
        self.c.loadout = ["bash", "lunge", "roar"]
        self.g.mods.add("seeker.skill_slots", add=1)
        self.g.equipment.setdefault("Clest", {})["Weapon"] = "Greatsword"
        self.tui = tui
        self.scr = tui.Screen(out=io.StringIO())

    def screen(self, size):
        self.scr.size = Mock(return_value=size)
        gs = game.GameScreen(self.scr, self.g)
        b = combat.Battle(self.g, combat.make_enemy("Grass Sprite", self.g.rng))
        return combat.BattleScreen(self.scr, gs, b), b

    def cells(self, size, bs, row):
        x, y, w, h = bs.skills_layout(*size)
        return self.scr._compose(*size)[y + row][x:x + w]

    def test_ready_square_colored_cooling_grey_with_marks(self):
        import skill_panel
        size = (120, 40)
        bs, b = self.screen(size)
        self.assertTrue(bs.skills.big())
        b.cooldowns["bash"] = 1
        bs.skills.draw()
        bash_top = self.cells(size, bs, 1)
        self.assertEqual(bash_top[0][1][1], skill_panel.GREY)            # square
        self.assertIn("Bash", "".join(c[0] for c in bash_top))
        marks = self.cells(size, bs, 2)
        self.assertEqual("".join(c[0] for c in marks[4:6]), "●·")
        self.assertEqual(marks[4][1][0], skill_panel.GREY)
        roar_top = self.cells(size, bs, 5)
        self.assertEqual(roar_top[0][1][1], "#3b8eea")                    # TEN blue
        roar_marks = self.cells(size, bs, 6)
        self.assertEqual("".join(c[0] for c in roar_marks[4:8]), "●●●●")
        self.assertEqual(roar_marks[4][1][0], "#3b8eea")
        lunge = self.cells(size, bs, 3)                                    # hybrid
        self.assertNotEqual(lunge[0][1][1], lunge[2][1][0])
        b.finish(); bs.close()

    def test_small_window_uses_one_row_and_marks_replace_names(self):
        size = (80, 24)
        bs, b = self.screen(size)
        self.assertFalse(bs.skills.big())
        b.cooldowns["bash"] = 2
        bs.skills.draw()
        text = "".join(c[0] for c in self.cells(size, bs, 0))
        self.assertIn("··", text)
        self.assertNotIn("Bash", text)
        b.finish(); bs.close()

    def test_picking_skill_moves_into_the_panel(self):
        size = (120, 40)
        bs, b = self.screen(size)
        from unittest.mock import patch
        keys = iter(["s", "enter", "s", "s", "enter"])   # Skill is 2nd
        with patch("tui.menus.read_key", side_effect=lambda: next(keys)), \
                patch.object(self.tui, "read_key", side_effect=lambda: next(keys)):
            self.assertEqual(bs.seeker_menu(), combat.SKILL)
        self.assertEqual(b.pending_skill, "roar")
        b.finish(); bs.close()
