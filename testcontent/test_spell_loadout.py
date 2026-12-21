"""Regression coverage for the Lotus spell loadout and visible speed race."""
import io
import unittest
from unittest.mock import patch

import game
import combat
import lotus
import saving
import tui
from testcontent import turnflow
from testcontent.test_battleview import screen, text


class Loadout(unittest.TestCase):
    def test_equip_reorder_and_learned_spells_persist(self):
        g = game.Game(seed=3)
        p = g.pine
        self.assertEqual(p.spell_slots(), 2)
        self.assertEqual(p.equipped_spells(), ["Regenerate"])
        p.spells += ["Ward", "Mend"]
        scr = tui.Screen(out=io.StringIO())
        scr.size = lambda: (120, 40)
        keys = iter(["down", "enter", "left", "esc"])
        shown = []
        def read():
            shown.append(text(scr))
            return next(keys)
        with patch.object(tui.menus, "read_key", read), patch.object(tui, "sfx"):
            lotus.spell_loadout_screen(scr, g)
        self.assertEqual(p.equipped_spells(), ["Ward", "Regenerate"])
        self.assertEqual(p.spells, ["Regenerate", "Ward", "Mend"])
        self.assertTrue(any("Spell Slots" in frame and "1. Ward" in frame for frame in shown))
        self.assertFalse(p.equip_spell("Mend"))
        p.level = 8
        self.assertTrue(p.equip_spell("Mend"))
        p.unequip_spell("Regenerate")
        saved = saving._enc_fighter(p)
        restored = game.Game(seed=4).pine
        saving._dec_fighter(restored, saved)
        self.assertEqual(restored.equipped_spells(), ["Ward", "Mend"])
        self.assertIn("Regenerate", restored.spells)

    def test_legacy_save_and_empty_loadout(self):
        p = game.Game(seed=3).pine
        data = saving._enc_fighter(p)
        data["spells"] = ["Ward", "Regenerate"]
        data.pop("spell_loadout")
        saving._dec_fighter(p, data)
        self.assertEqual(p.equipped_spells(), ["Ward", "Regenerate"])
        data["spell_loadout"] = []
        saving._dec_fighter(p, data)
        self.assertEqual(p.equipped_spells(), [])

    def test_declared_spell_must_be_equipped(self):
        scr, b, view = screen(1, (120, 40))
        try:
            b.pine.spells.append("Ward")
            b._pine_declaration = ("spell", "Ward", b.clest)
            mp = b.pine.now("MP")
            with patch.object(b, "say"):
                b.keeper_turn()
            self.assertEqual(b.ward, 0)
            self.assertEqual(b.pine.now("MP"), mp)
            # Ward is learned but has no hotkey, so 2 does not seek it.
            keys = iter(["2", "1", "enter", "enter"])
            with patch.object(tui.menus, "read_key", lambda: next(keys)), patch.object(tui, "sfx"):
                pick = turnflow.choose(view, b.pine, [])
            self.assertEqual(pick.choice, ("spell", "Regenerate"))
        finally:
            view.close()


class SpeedRace(unittest.TestCase):
    def test_switching_leader_preserves_both_counters_and_excludes_pine(self):
        scr, b, view = screen(2)
        try:
            a, e = b.enemies
            c = b.clest.spd
            b.pine.spd = 999
            a.spd, e.spd = c - 30, c - 50
            b.advance_speed()
            self.assertEqual((b.speed_counter, b.enemy_speed_counter), (30, 0))
            a.spd, e.spd = c + 60, c + 30
            b.advance_speed()
            self.assertEqual((b.speed_counter, b.enemy_speed_counter), (30, 60))
            a.stats["HP"][0] = 0
            e.spd = c + 50
            b.advance_speed()
            self.assertIs(b.extra, e)
            self.assertEqual((b.speed_counter, b.enemy_speed_counter), (30, 10))
            b.extra = None
            e.spd = c
            b.advance_speed()
            self.assertIsNone(b.speed_leader()[0])
            self.assertEqual((b.speed_counter, b.enemy_speed_counter), (30, 10))
            e.spd = c - 60
            b.advance_speed()
            self.assertIs(b.extra, b.clest)
            self.assertEqual((b.speed_counter, b.enemy_speed_counter), (10, 10))
        finally:
            view.close()

    def test_bar_color_position_fill_at_supported_sizes(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            with self.subTest(size=size):
                scr, b, view = screen(2, size)
                try:
                    for foe in b.enemies:
                        foe.spd = b.clest.spd - 10
                    b.speed_counter = 40
                    view.draw()
                    p = view.speed_bar
                    self.assertEqual(p.y, view.logp.y + view.logp.h + 1)
                    cells = scr._compose(*size)
                    left = p.x + (p.iw - 20)//2
                    bar = cells[p.y][left:left + 20]
                    self.assertEqual([ch for ch, _ in bar], ["\u2580"] * 20)
                    self.assertEqual([style[0] for _, style in bar],
                                     ["#62ff91"] * 10 + ["#39404a"] * 10)
                    self.assertIn("Clest", "".join(ch for ch, _ in cells[p.y+1]))
                    foe = b.enemies[-1]
                    foe.spd = b.clest.spd + 20
                    b.enemy_speed_counter = 50
                    view.draw()
                    cells = scr._compose(*size)
                    self.assertEqual(cells[p.y][left][1][0], "#ff536d")
                    self.assertIn(foe.name, "".join(ch for ch, _ in cells[p.y+1]))
                finally:
                    view.close()


if __name__ == "__main__":
    unittest.main()
