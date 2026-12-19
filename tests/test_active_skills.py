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
        # Greatsword: BRU x 2 + WAM 8 + 5
        self.assertEqual(s["bash"].damage(START, "Greatsword"), 33)
        self.assertEqual(s["precise"].damage(START, "Dagger"), 28)
        self.assertEqual(s["slam"].damage(START, "Sword", defense=2), 17)
        self.assertFalse(s["bash"].usable_with("Sword"))
        self.assertTrue(s["slam"].usable_with("Bow"))

    def test_wam_is_the_flat_constant(self):
        self.assertEqual(active_skills.wam("Greatsword"), 8)
        self.assertEqual(active_skills.wam("Barehanded"), 0)
        self.assertEqual(active_skills.wam("Hammer"), 5)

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
