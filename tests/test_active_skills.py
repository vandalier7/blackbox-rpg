import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import active_skills  # noqa: E402
import skillweb  # noqa: E402
import weapons  # noqa: E402


START = dict.fromkeys(weapons.ATTRS, weapons.START_ATTR)


class ActiveSkillsTest(unittest.TestCase):
    def test_every_web_node_has_a_skill(self):
        skills = set(active_skills.SKILLS)
        nodes = set(skillweb.DEMO_NODES) - set(weapons.ATTRS)
        self.assertEqual(skills, nodes)

    def test_rings_follow_distance_from_the_roots(self):
        tree = skillweb.demo_tree()
        for key, skill in active_skills.SKILLS.items():
            self.assertEqual(tree.depth[key], skill.ring, key)

    def test_names_are_unique(self):
        names = [s.name for s in active_skills.SKILLS.values()]
        self.assertEqual(len(names), len(set(names)))

    def test_first_ring_matches_the_confirmed_design(self):
        s = active_skills.SKILLS
        self.assertTrue(all(s[k].confirmed for k in ("bash", "precise", "slam", "roar")))
        self.assertFalse(any(x.confirmed for x in s.values() if x.ring > 1))
        self.assertEqual((s["bash"].sp, s["bash"].cooldown), (6, 2))
        self.assertEqual((s["precise"].sp, s["precise"].cooldown, s["precise"].crit), (8, 2, 70))
        self.assertEqual((s["slam"].sp, s["slam"].cooldown, s["slam"].status), (10, 4, ("Stunned", 1)))
        self.assertEqual((s["roar"].sp, s["roar"].cooldown), (5, 4))
        for key, weapon, scale, stat, coeff in (
                ("bash", "Greatsword", 1.3, "BRU", 0.8),
                ("precise", "Dual Blades", 0.9, "DEX", 0.5),
                ("slam", "Sword", 0.5, "VIT", 1)):
            atk = weapons.weapon_for(weapon).atk(START)
            self.assertAlmostEqual(s[key].damage(START, weapon, defense=99),
                                   scale * atk + coeff * START[stat])
        self.assertFalse(s["bash"].usable_with("Sword"))
        self.assertTrue(s["slam"].usable_with("Bow"))

    def test_wam_uses_basic_attack(self):
        for cls in ("Greatsword", "Barehanded", "Hammer"):
            self.assertEqual(active_skills.wam(cls, START), weapons.weapon_for(cls).atk(START))
        for key in ("lunge", "guard"):
            skill = active_skills.SKILLS[key]
            self.assertEqual(skill.cooldown, 3)
            self.assertAlmostEqual(skill.damage(START, "Sword", attack=80)
                                   - skill.damage(START, "Sword", attack=30), 50)

    def test_second_ring_purchase(self):
        for key, skill in active_skills.SKILLS.items():
            if skill.ring != 2:
                continue
            tree = skillweb.demo_tree()
            tree.learned.update(tree.before(key))
            branches = tree.branches(key)
            minimum = 20 if len(branches) == 1 else 15
            tree.attrs = dict.fromkeys(branches, minimum)
            tree.points = 1
            self.assertFalse(tree.learn(key), key)
            tree.points = 2
            for stat in branches:
                tree.attrs[stat] -= 1
                self.assertFalse(tree.learn(key), key)
                tree.attrs[stat] += 1
            self.assertTrue(tree.learn(key), key)
            self.assertEqual(tree.points, 0)

    def test_skills_are_well_formed(self):
        classes = {w.cls for w in weapons.WEAPONS.values()}
        for key, s in active_skills.SKILLS.items():
            self.assertGreaterEqual(s.sp, 0, key)
            self.assertGreaterEqual(s.cooldown, 0, key)
            self.assertGreaterEqual(s.hits, 1, key)
            if s.weapons is not None:
                self.assertTrue(set(s.weapons) <= classes, key)
            if s.status:
                self.assertIn(s.status[0], active_skills.STATUSES, key)
            for cls in (s.weapons or classes):
                dmg = s.damage(START, cls, hp_frac=0.5, defense=2)
                if s.power:
                    self.assertGreater(dmg, 0, (key, cls))
                else:
                    self.assertIsNone(dmg)

    def test_web_shows_skill_names_and_details(self):
        nodes = active_skills.web_nodes(skillweb.DEMO_NODES)
        self.assertEqual(set(nodes), set(skillweb.DEMO_NODES))
        for key, (name, x, y, details) in nodes.items():
            self.assertEqual((x, y), skillweb.DEMO_NODES[key][1:3])
        self.assertEqual(nodes["BRU"], skillweb.DEMO_NODES["BRU"])
        self.assertIn("SP: 6", nodes["bash"][3])
        self.assertIn("Proposed", nodes["cataclysm"][3])
        self.assertEqual(nodes["cuts"][0], "Thousand Cuts")


if __name__ == "__main__":
    unittest.main()
