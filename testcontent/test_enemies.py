"""Tests for the test build's new enemies (testcontent/enemies.py).
Run from rpg/:  python -m unittest testcontent.test_enemies -v"""
import random
import unittest
from unittest.mock import Mock

import testing                       # installs the test content
import battle_skills
import combat
import testcontent.enemies as en


def battle(name, seed=1):
    g = testing.Game(seed=seed)
    g.equipment.setdefault("Clest", {})["Weapon"] = "Sword"
    g.clest.refresh(fill=True)
    e = combat.make_enemy(name, g.rng)
    b = combat.Battle(g, e)
    b.log = []
    b.say = lambda text, icon=None, color=None: b.log.append(text)
    return g, b


def fight(b, rounds=60):
    """A plain headless fight: Clest attacks (defends when low on SP)."""
    def choose():
        return combat.ATTACK if b.can_attack() else combat.DEFEND
    for _ in range(rounds):
        for f in b.order_of_turns():
            if b.result or not f.alive:
                continue
            b.play_turn(f, choose)
            if not (b.clest.alive and b.pine.alive):
                b.result = "lose"
            elif not b.enemy.alive:
                b.result = "win"
        if b.result:
            break
        b.end_round()
        if not b.clest.alive:
            b.result = "lose"
        while b.extra and not b.result:
            who, b.extra = b.extra, None
            b.play_turn(who, choose)
            if not b.enemy.alive:
                b.result = "win"
            elif not b.clest.alive:
                b.result = "lose"
        if b.result:
            break
    b.finish()
    return b.result


class EnemyTests(unittest.TestCase):
    def test_installed(self):
        for name in en.ENEMIES:
            self.assertIn(name, combat.ENEMIES)
            for item in en.ENEMIES[name]["drops"]:
                self.assertIn(item, testing.ITEMS, item)
            for k in en.ENEMIES[name]["kit"]:
                self.assertIn(k, en.SKILLS)
        for kind, foes in en.SPAWNS.items():
            self.assertTrue(set(foes) <= set(testing.PATCH_CONTENT[kind]["enemies"]))

    def test_every_enemy_fights_and_cleans_up(self):
        used = set()
        for name in en.ENEMIES:
            for seed in range(6):
                g, b = battle(name, seed)
                if seed % 2:   # start some fights hurt, so low-HP skills (Swallow) come up
                    b.enemy.stats["HP"][0] = b.enemy.most("HP") * 45 // 100
                result = fight(b)
                self.assertIn(result, ("win", "lose", None), name)
                self.assertEqual(b.statuses.active, [], name)
                self.assertFalse([m for m in g.mods.mods
                                  if str(m.source).startswith("status:")], name)
                for line in b.log:
                    for k in en.ENEMIES[name]["kit"]:
                        if line.startswith(en.SKILLS[k].name + "!"):
                            used.add(k)
        once = {k for k, sk in en.SKILLS.items() if sk.once}
        self.assertEqual(set(en.SKILLS) - used - once, set(), "skills never used")

    def test_low_hp_once_skills(self):
        for name, key in (("Cinder Matron", "rekindle"), ("Caldera Drake", "enrage"),
                          ("Spore Puff", "burst")):
            g, b = battle(name)
            en._state(b)["turn"] = 1
            self.assertFalse(en.usable(b, key))
            b.enemy.stats["HP"][0] = 1
            self.assertTrue(en.usable(b, key))
            en.use(b, key)
            self.assertFalse(en.usable(b, key))          # once per battle
            b.finish()

    def test_old_enemies_unchanged(self):
        g, b = battle("Rock Sprite")
        self.assertNotIsInstance(b.enemy, en.Foe)
        self.assertIsNone(en._kit(b.enemy))

    def test_cooldown_counts_own_turns_after_cast(self):
        g, b = battle("Crag Hawk")
        b.enemy.stats["SP"] = [999, 999]
        st = en._state(b)
        st["turn"] = 1
        en.use(b, "dive")                      # cd 2
        for turn, ok in ((2, False), (3, False), (4, True)):
            st["turn"] = turn
            self.assertEqual(en.usable(b, "dive"), ok, turn)

    def test_statuses_change_numbers_through_mods(self):
        g, b = battle("Stone Warden")
        base_def, c = b.enemy.defense, b.clest
        b.statuses.add("Hardened", b.enemy, 2, "own", **{"def": 6})
        self.assertEqual(b.enemy.defense, base_def + 6)
        spd = c.spd
        en.inflict(b, "Slowed", c, 2, spd=30)
        self.assertEqual(c.spd, spd - 30)
        self.assertIn("Slowed", b.statuses.cleanse(c))       # Defiance clears it
        self.assertEqual(c.spd, spd)
        b.finish()
        self.assertEqual(b.enemy.defense, base_def)

    def test_rooted_blocks_running(self):
        g, b = battle("Bark Sprite")
        en.inflict(b, "Rooted", b.clest, 2)
        b.rng = Mock(random=Mock(return_value=0.0))
        self.assertFalse(b.run_away())
        b.finish()

    def test_poison_stacks_and_burn_hurts_at_round_end(self):
        g, b = battle("Mire Toad")
        c = b.clest
        en.inflict(b, "Poisoned", c, 3, "round", dmg=3)
        en.inflict(b, "Poisoned", c, 3, "round", dmg=3)
        en.inflict(b, "Burning", c, 3, "round", dmg=2)
        b.advance_speed = lambda: None
        hp = c.now("HP")
        b.end_round()
        self.assertEqual(hp - c.now("HP"), 3 * 2 + 2)
        b.finish()

    def test_thorn_armor_reflects_after_clests_turn(self):
        g, b = battle("Old Bramblehide")
        b.statuses.add("Thorn Armor", b.enemy, 3, "own", frac=0.3)
        b.hit_chance = lambda a, d: 1.0
        hp = b.clest.now("HP")
        b.play_turn(b.clest, lambda: combat.ATTACK)
        self.assertLess(b.clest.now("HP"), hp)
        b.finish()

    def test_minibosses_placed_in_their_areas(self):
        g = testing.Game(seed=3)
        for boss, (area, kinds) in en.MINIBOSSES.items():
            if area not in testing.RULES:
                continue                       # areas thread hasn't added it
            a = g.world.get(area)
            stars = [a.patch(*c) for c in a.cells() if a.patch(*c).star == boss]
            self.assertEqual(len(stars), 1, boss)


if __name__ == "__main__":
    unittest.main()
