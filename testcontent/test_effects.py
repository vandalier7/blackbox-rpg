import unittest
from unittest.mock import patch

from testcontent.test_battleview import screen
import effects
import tui


class BattleEffects(unittest.TestCase):
    def test_status_frames_and_cleanup(self):
        for size in ((80, 24), (120, 40), (166, 42)):
            scr, b, view = screen(3, size)
            self.addCleanup(view.close)
            view.draw()
            before = scr._compose(*size)
            waits = []
            view.playout_wait = waits.append
            with patch.object(tui, "sfx") as sound:
                for name in ("Bleeding", "Poisoned", "Burning"):
                    waits.clear()
                    view.on_status_tick(b.enemies[1], name)
                    self.assertGreater(len(waits), 1)
                    self.assertAlmostEqual(sum(waits), 1.0)
                    self.assertEqual(scr._compose(*size), before)
                sound.assert_not_called()
                view.on_status(b.pine, "Burning")
                sound.assert_called_once_with("debuff")

    def test_custom_effects(self):
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        view.draw()
        waits = []
        view.playout_wait = waits.append
        with patch.object(tui, "sfx") as sound:
            for effect in (effects.buff, effects.debuff, effects.poison, effects.bleed, effects.burn):
                waits.clear()
                effect.play(view, b.pine, intensity=3, color="red", duration=.2, sfx=None)
                self.assertAlmostEqual(sum(waits), .2)
            sound.assert_not_called()
            effects.heal.play(view, b.pine, intensity=1, color="cyan", duration=.5, sfx="heal")
            sound.assert_called_once_with("heal")
            self.assertAlmostEqual(sum(waits), .7)
            self.assertFalse(view.popups)

    def test_briar_rush_plays_one_bleed_after_final_hit(self):
        import battle_skills
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        b.acting = b.clest
        b.game.equipment.setdefault("Clest", {})["Weapon"] = "Dagger"
        b.enemy.stats["HP"][:] = [1000, 1000]
        view.draw()
        events = []

        def status(view, who, name, **options):
            self.assertIn("total damage", view.log.entries[-1][-1])
            self.assertIs(who, b.enemy)
            self.assertEqual(options["duration"], 1.0)
            events.append(name)

        with patch.object(view, "playout_wait"), patch.object(scr, "render"), \
                patch("effects.status", status), patch("sound.play"), \
                patch("tui.sfx", lambda key: events.append(key) if key == "hit" else None), \
                patch("tui.read_key", return_value="enter"), patch.object(b, "hits", return_value=True), \
                patch.object(b, "crits", return_value=False), patch.object(b.rng, "random", return_value=0):
            battle_skills.use(b, "r_briar_rush")
        self.assertEqual(events, ["hit"]*3 + ["Bleeding"])
        self.assertEqual(b.statuses.get(b.enemy, "Bleeding").data["stacks"], 3)

    def test_status_grouping_resets_per_action_and_respects_targets(self):
        _, b, view = screen(2)
        self.addCleanup(view.close)
        a, other = b.enemies
        with patch("effects.status") as play:
            with view.action_effects():
                view.on_status(a, "Bleeding")
                view.on_status(other, "Bleeding")
                view.on_status(a, "Poisoned")
                view.on_status(a, "Bleeding")
            with view.action_effects():
                view.on_status(a, "Bleeding")
        self.assertEqual([c.args[1:] for c in play.call_args_list],
                         [(a, "Bleeding"), (other, "Bleeding"),
                          (a, "Poisoned"), (a, "Bleeding")])

    def test_effect_durations_and_stun_rotation(self):
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        view.draw()
        waits = []
        view.playout_wait = waits.append
        with patch.object(scr, "render"), patch.object(tui, "sfx"):
            for effect in (effects.buff, effects.debuff, effects.heal, effects.bleed,
                           effects.poison, effects.burn):
                waits.clear()
                effect.play(view, b.pine)
                self.assertAlmostEqual(sum(waits), 1.0)
            waits.clear()
            with patch.object(view, "_stamp", wraps=view._stamp) as stamp:
                view.on_status(b.pine, "Stunned")
            self.assertAlmostEqual(sum(waits), 1.0)
            dots = [c.args[1:3] for c in stamp.call_args_list if c.args[-1] in ("white", "#ffd451")]
            x, y = dots[0]
            self.assertEqual({(a-x,b-y) for a,b in dots[:8]},
                             {(0,0),(3,0),(6,0),(6,3),(6,6),(3,6),(0,6),(0,3)})
            self.assertEqual(len(waits), 5)
            for delay in waits:
                self.assertAlmostEqual(delay, .2)
            self.assertEqual(dots[::8], [(x+i, y) for i in range(5)])
