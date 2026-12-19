"""Skill web states, learn rules and what the view draws."""
import io
import unittest
from unittest.mock import Mock, patch

import skillweb
import tui
from skillweb import LEARNED, UNDISCOVERED, UNLOCKED


class SkillTreeTests(unittest.TestCase):
    def setUp(self):
        self.tree = skillweb.demo_tree()

    def test_start_roots_learned_first_ring_unlocked_rest_hidden(self):
        t = self.tree
        self.assertEqual({k for k in t.nodes if t.state(k) == LEARNED}, set(t.roots))
        self.assertEqual({k for k in t.nodes if t.state(k) == UNLOCKED},
                         {"bash", "precise", "slam", "roar"})
        for key in ("crush", "lunge", "flurry", "fury"):
            self.assertEqual(t.state(key), UNDISCOVERED)

    def test_learning_a_node_unlocks_the_ones_after_it(self):
        t = self.tree
        self.assertFalse(t.learn("crush"))
        self.assertTrue(t.learn("bash"))
        self.assertEqual(t.state("crush"), UNLOCKED)
        self.assertEqual(t.state("lunge"), UNLOCKED)        # either parent will do
        self.assertEqual(t.state("flurry"), UNDISCOVERED)
        self.assertTrue(t.learn("lunge"))
        self.assertFalse(t.learn("lunge"))

    def test_learn_needs_points(self):
        t = skillweb.SkillTree(skillweb.DEMO_NODES, skillweb.DEMO_EDGES,
                               ("BRU", "DEX", "VIT", "TEN"), points=1)
        self.assertEqual(t.why_not_learn("crush"), "Learn a skill before it first.")
        self.assertTrue(t.learn("bash"))
        self.assertEqual(t.points, 0)
        self.assertEqual(t.why_not_learn("roar"), "Not enough Skill Points.")
        self.assertEqual(t.why_not_learn("bash"), "Already learned.")

    def test_unlimited_points_never_run_out(self):
        t = self.tree
        for _ in range(3):
            for key in t.nodes:
                t.learn(key)
        self.assertEqual(t.learned, set(t.nodes))
        self.assertIsNone(t.points)

    def test_levels_three_and_four(self):
        t = self.tree
        by_depth = {}
        for key, d in t.depth.items():
            by_depth.setdefault(d, set()).add(key)
        self.assertEqual([len(by_depth[d]) for d in range(5)], [4, 4, 8, 8, 8])
        self.assertEqual(t.before("pounce"), ["lunge"])
        self.assertEqual(sorted(t.before("whirlwind")), ["riposte", "shatter"])
        self.assertEqual(t.branches("whirlwind"), ("BRU", "DEX"))
        self.assertEqual(t.branches("cataclysm"), ("BRU",))
        for key in ("bash", "crush", "shatter"):
            t.learn(key)
        self.assertEqual(t.state("whirlwind"), UNLOCKED)
        self.assertEqual(t.state("berserk"), UNLOCKED)
        self.assertEqual(t.state("pounce"), UNDISCOVERED)

    def test_attribute_requirements(self):
        attrs = {"BRU": 9, "DEX": 10, "VIT": 10, "TEN": 10}
        t = skillweb.SkillTree(skillweb.DEMO_NODES, skillweb.DEMO_EDGES,
                               ("BRU", "DEX", "VIT", "TEN"), attrs=attrs)
        for key, stat in (("bash", "BRU"), ("precise", "DEX"),
                          ("slam", "VIT"), ("roar", "TEN")):
            self.assertEqual(t.requires(key), [(stat, 10)])
        self.assertEqual(t.why_not_learn("bash"), "Needs BRU 10.")
        self.assertFalse(t.learn("bash"))
        self.assertTrue(t.learn("precise"))
        attrs["BRU"] = 10
        self.assertTrue(t.learn("bash"))

    def test_game_tree_uses_base_attributes(self):
        import game
        g = game.Game(seed=1)
        g.pine.level = 3
        g.clest.attrs["VIT"] = 9
        t = skillweb.game_tree(g.clest)
        self.assertEqual(t.why_not_learn("slam"), "Needs VIT 10.")
        self.assertIsNone(t.why_not_learn("bash"))

    def test_branches_and_hybrids(self):
        t = self.tree
        self.assertEqual(t.branches("crush"), ("BRU",))
        self.assertEqual(t.branches("lunge"), ("BRU", "DEX"))
        self.assertEqual(t.branches("fury"), ("BRU", "TEN"))
        self.assertEqual(sorted(t.before("lunge")), ["bash", "precise"])

    def test_edge_colors(self):
        t = self.tree
        self.assertEqual(skillweb.edge_color(t, "BRU", "DEX"), skillweb.EDGE_LEARNED)
        self.assertEqual(skillweb.edge_color(t, "BRU", "bash"), skillweb.EDGE_OPEN)
        self.assertIsNone(skillweb.edge_color(t, "bash", "crush"))
        t.learn("bash")
        self.assertEqual(skillweb.edge_color(t, "BRU", "bash"), skillweb.EDGE_LEARNED)
        self.assertEqual(skillweb.edge_color(t, "bash", "crush"), skillweb.EDGE_OPEN)

    def test_node_colors(self):
        t = self.tree
        for key in ("bash", "precise", "lunge"):
            t.learn(key)
        px = skillweb.node_pixels(t, "lunge", 2)
        bru, dex = skillweb.STAT_HEX["BRU"], skillweb.STAT_HEX["DEX"]
        self.assertEqual(px[-2, -2], bru)       # top-left faces Brutality
        self.assertEqual(px[2, 2], dex)         # bottom-right faces Dexterity
        self.assertEqual(px[2, -2], px[-2, 2])  # the diagonal is the blend
        self.assertNotIn(px[2, -2], (bru, dex))
        grey = skillweb.node_pixels(t, "crush", 1)
        self.assertEqual(set(grey.values()),
                         {skillweb.UNLOCKED_RING, skillweb.UNLOCKED_FILL})
        self.assertEqual(skillweb.node_pixels(t, "bulwark", 1), {})


class SkillWebViewTests(unittest.TestCase):
    def compose(self, size, keys, answer=True):
        """Run the view on `keys`; a callable key runs on the view instead."""
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=size)
        tree = skillweb.demo_tree()
        shots = []
        keys = iter(keys)
        holder = {}

        def read():
            shots.append(["".join(c[0] for c in row) for row in scr._compose(*size)])
            key = next(keys)
            while callable(key):
                key(holder["view"])
                key = next(keys)
            return key

        self.confirm = Mock(return_value=answer)
        with patch.object(tui, "read_key", side_effect=read), \
                patch.object(tui, "confirm", self.confirm), \
                patch.object(skillweb.sound, "play"):
            holder["view"] = view = skillweb.SkillWebView(scr, tree)
            view.run()
        return tree, view, shots

    @staticmethod
    def finish_reveal(view):
        view.reveal = (view.reveal[0], view.reveal[1] - view.REVEAL_SECONDS)

    def test_learn_from_the_keyboard(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            tree, view, shots = self.compose(
                size, ("up", "enter", "enter", "up", self.finish_reveal, "up", "esc", "esc"))
            self.assertEqual(tree.state("bash"), LEARNED, size)
            self.assertEqual(view.selected, "crush", size)
            self.assertIn("A heavy blow", "\n".join(shots[2]), size)   # unlocked: details shown
            self.assertIn("Learned [Bash].", "\n".join(shots[3]), size)
            self.assertIn("Skill Points: unlimited", shots[0][1], size)

    def test_reveal_blocks_input_and_hides_new_nodes(self):
        def check(view):
            self.assertEqual(view.reveal[0], {"crush", "lunge", "fury"})
            self.assertEqual(view.selected, "bash")      # the "up" was ignored
            view.reveal = (view.reveal[0], view.reveal[1] - 0.5 * view.REVEAL_SECONDS)
            view.draw()
            self.finish_reveal(view)

        tree, view, shots = self.compose(
            (120, 40), ("up", "enter", "enter", "up", check, "up", "esc", "esc"))
        self.assertIsNone(view.reveal)
        self.assertEqual(view.selected, "crush")

    def test_enter_asks_first_with_no_as_default(self):
        tree, view, shots = self.compose((120, 40), ("up", "enter", "enter", "esc", "esc"),
                                         answer=False)
        self.assertEqual(tree.state("bash"), UNLOCKED)
        self.assertTrue(self.confirm.call_args.kwargs["default_no"])
        self.assertEqual(self.confirm.call_args.args[1], "Learn [Bash] for 1 Skill Point?")
        self.assertEqual(self.confirm.call_args.kwargs["note"], "Remaining Skill Points: unlimited")

    def test_enter_on_a_learned_node_zooms_out(self):
        tree, view, shots = self.compose((120, 40), ("enter", "enter", "esc"))
        self.assertFalse(view.zoomed)
        self.confirm.assert_not_called()

    def test_cannot_walk_onto_undiscovered_nodes(self):
        tree, view, shots = self.compose((120, 40), ("up", "up", "esc"))
        self.assertEqual(view.selected, "bash")


class GameSkillWebTests(unittest.TestCase):
    def test_pine_levels_give_skill_points(self):
        import game, lotus
        g = game.Game(seed=1)
        self.assertEqual(g.clest.skill_points, 0)
        lotus.state(g)["xp"] = lotus.xp_to_next(g.pine.level) - 0.001
        lotus.consume(g, "Wood", "common")
        self.assertGreaterEqual(g.pine.level, 2)
        self.assertEqual(g.clest.skill_points, g.pine.level - 1)

    def test_learning_in_game_spends_points_and_saves(self):
        import game, saving
        g = game.Game(seed=1)
        g.pine.level = 2                      # one skill point
        self.assertEqual(g.clest.skill_points, 1)
        scr = tui.Screen(out=io.StringIO())
        scr.size = Mock(return_value=(120, 40))
        keys = iter(("up", "enter", "enter", "esc", "esc"))
        with patch.object(tui, "read_key", side_effect=lambda: next(keys)), \
                patch.object(tui, "confirm", Mock(return_value=True)), \
                patch.object(skillweb.sound, "play"), \
                patch.object(skillweb.SkillWebView, "REVEAL_SECONDS", 0.0001):
            skillweb.open_for(scr, g)
        self.assertEqual(g.clest.active_skills, {"bash"})
        self.assertEqual(g.clest.skill_points, 0)
        data = saving._enc_fighter(g.clest)
        fresh = game.Game(seed=1)
        fresh.pine.level = 2
        saving._dec_fighter(fresh.clest, data)
        self.assertEqual(fresh.clest.active_skills, {"bash"})
        self.assertEqual(fresh.clest.skill_points, 0)
        self.assertEqual(skillweb.game_tree(fresh.clest).state("crush"), UNLOCKED)

    def test_old_saves_without_skills_still_load(self):
        import game, saving
        g = game.Game(seed=1)
        data = saving._enc_fighter(g.clest)
        data.pop("active_skills")
        data["skill_points"] = 0               # stored by an earlier build
        fresh = game.Game(seed=1)
        fresh.pine.level = 2                   # Pine levelled before skills existed
        saving._dec_fighter(fresh.clest, data)
        self.assertEqual(fresh.clest.active_skills, set())
        self.assertEqual(fresh.clest.skill_points, 1)


if __name__ == "__main__":
    unittest.main()
