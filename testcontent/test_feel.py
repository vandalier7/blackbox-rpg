"""[TEST] player-facing fun (testcontent/feel.py)."""
import random
import unittest

import testing  # noqa: F401  (installs the test content)
import battle_skills
import combat
from testcontent import enemies as E
from testcontent import feel as F


def battle(name, levels, seed=1):
    g = testing.Game(seed=3)
    return combat.Battle(g, combat.make_enemy(name, random.Random(seed), levels))


class Intents(unittest.TestCase):
    def test_battle_starts_with_an_intent(self):
        b = battle("Caldera Drake", (10, 12))
        self.assertIsNotNone(F.intent_name(b))
        self.assertIn("Next: ", battle_skills.status_line(b, b.enemy))

    def test_enemy_does_what_it_showed(self):
        used = []
        orig = E.use
        E.use = lambda b, k: (used.append(k), orig(b, k))
        try:
            for seed in range(30):
                b = battle("Caldera Drake", (10, 12), seed)
                b.clest.stats["HP"] = [9999, 9999]
                for _ in range(4):
                    shown = b.enemy.intent
                    used.clear()
                    b.enemy_turn()
                    if shown in E.SKILLS and E.SKILLS[shown].weight < F.EMERGENCY_WEIGHT:
                        self.assertEqual(used, [shown])
                    elif shown in ("attack", "rest"):
                        self.assertEqual(used, [])
                    b.end_round()
        finally:
            E.use = orig

    def test_emergency_waits_for_next_hint(self):
        b = battle("Caldera Drake", (10, 12))
        b.enemy.intent = "attack"
        b.enemy.stats["HP"][0] = 1
        b.enemy_turn()
        self.assertFalse(b.statuses.has(b.enemy, "Enraged"))
        self.assertEqual(b.enemy.intent, "enrage")

    def test_plain_enemy_shows_attack_or_rest(self):
        b = battle("Grass Sprite", None)
        self.assertIn(F.intent_name(b), ("Attack", "Rest"))
        b.enemy.stats["SP"][0] = 0
        F.plan(b)
        self.assertEqual(F.intent_name(b), "Rest")


class NextUnlock(unittest.TestCase):
    def test_next_milestone(self):
        self.assertEqual(F.next_unlock(1), (5, "Skill slot"))
        self.assertEqual(F.next_unlock(5), (8, "Spell slot"))
        self.assertIsNone(F.next_unlock(30))

    def test_lotus_status_shows_it(self):
        import io
        from unittest.mock import patch
        import lotus
        import tui
        from testcontent import fatten as FAT
        g = testing.Game(seed=3)
        scr = tui.Screen(out=io.StringIO())
        FAT._crucible["ctx"] = (scr, g, False)
        try:
            panel = lotus.tui.Panel(scr, 0, 0, 30, 9, title="Pine")
            with patch.object(type(panel).__mro__[1], "write") as w:
                panel.clear_content()
        finally:
            FAT._crucible["ctx"] = None
        self.assertEqual(w.call_args[0][:2], (2, "Lv 5: Skill slot"))


class LessFriction(unittest.TestCase):
    def test_bag_reopens_where_you_were_after_feeding(self):
        import io
        from unittest.mock import patch
        import tui
        g = testing.Game(seed=3)
        for _ in range(3):
            g.bag.add("Toasted Radish")
        gs = testing.GameScreen(tui.Screen(out=io.StringIO()), g)
        seen = []

        def run(menu):
            seen.append((menu.current.name, menu.index))
            if len(seen) == 1:
                o = [o for o in menu.options if o.name == "Toasted Radish"][0]
                menu.index = menu.options.index(o)
                o.fn()

        with patch.object(tui.TabbedMenu, "run", run), patch.object(tui, "report"), \
                patch.object(tui.Menu, "run", lambda m: m.options[0].fn()):
            gs.inventory()
        self.assertEqual(len(seen), 2)               # opened again, then closed
        self.assertEqual(seen[1][1], 1)              # on the same item
        self.assertEqual(g.bag.items["Toasted Radish"], 2)


if __name__ == "__main__":
    unittest.main()
