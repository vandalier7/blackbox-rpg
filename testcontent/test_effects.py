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
        b.game.equipment.setdefault("Clest", {})["Weapon"] = "Dual Blades"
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

    def timeline(self, view, act):
        """Run act and note every sound, drawn effect frame and message, with
        the marks, DEF and HP the screen shows for Clest at that moment."""
        b, events = view.b, []
        shown = lambda: ([m.name for m in view.marks(b.clest)], view.stat(b.clest, "defense"),
                         view.now(b.clest, "HP"))
        view.automatic = True
        with patch.object(view, "playout_wait", lambda s: events.append(("frame", *shown()))), \
                patch.object(type(view), "typing", False), \
                patch("sound.play", lambda key: events.append(("sound", key))), \
                patch("tui.sfx", lambda key: events.append(("sound", key))), \
                patch.object(view.log, "add", side_effect=lambda text, *a: events.append(
                    ("say", str(text), *shown()))):
            with view.action_effects():
                act()
        return events

    def split(self, events, words):
        at = next(i for i, e in enumerate(events) if e[0] == "say" and words in e[1])
        return events[:at], events[at]

    def test_a_cast_shows_its_effect_and_sound_before_the_status(self):
        import battle_skills
        for key, name, words in (("roar", "Roar", "[Roar]"), ("r_barkhide", "Barkhide", "DEF +"),
                                 ("fortress", "Fortress", "[Fortress]"),
                                 ("stonewall", "Ward", "can't be Stunned")):
            with self.subTest(key):
                scr, b, view = screen(1)
                self.addCleanup(view.close)
                b.acting = b.clest
                before = b.clest.defense
                early, message = self.split(self.timeline(
                    view, lambda: battle_skills.use(b, key)), words)
                self.assertEqual(early[0][0], "sound")       # sound and effect together,
                self.assertEqual([e[0] for e in early[1:]], ["frame"]*20)     # once,
                self.assertTrue(all(e[1:3] == ([], before) for e in early[1:]))  # no status yet
                self.assertIn(name, message[2])              # and then it is there

    def test_enemy_buffs_wards_and_heals_wait_too(self):
        from testcontent import enemies as E
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        foe, b.acting = b.enemy, b.enemy
        defense = foe.defense
        frames = []
        play = effects.boons.Boon.play

        def watch(boon, v, who, **options):
            frames.append((who, [m.name for m in v.marks(who)], v.stat(who, "defense")))
            play(boon, v, who, **options)
        with patch.object(effects.boons.Boon, "play", watch):
            early, _ = self.split(self.timeline(
                view, lambda: E.SKILLS["bark_skin"].do(b, E.SKILLS["bark_skin"])), "hardens")
        self.assertEqual(frames, [(foe, [], defense)])
        self.assertEqual(sum(e[0] == "frame" for e in early), 20)
        self.assertGreater(view.stat(foe, "defense"), defense)
        self.assertEqual([m.name for m in view.marks(foe)], ["Hardened"])

        b.acting = b.pine
        if "Ward" not in b.pine.spells:
            b.pine.spells.append("Ward")
        for _ in range(2):                                   # the second one refills it
            early, message = self.split(self.timeline(view, lambda: b.cast("Ward")), "<Ward>")
            self.assertEqual(early[0], ("sound", "ward_up"))
            self.assertEqual(sum(e[0] == "frame" for e in early), 20)
            self.assertEqual(message[2], ["Ward"])

        b.clest.change("HP", -60)
        hurt = b.clest.now("HP")

        def mend():
            b.heal(b.clest, 30, "Mend")
            b.say("mended")
        early, message = self.split(self.timeline(view, mend), "mended")
        self.assertEqual(early[0], ("sound", "heal"))
        self.assertTrue(all(e[3] == hurt for e in early[1:]))
        self.assertEqual(message[4], b.clest.now("HP"))

    def test_lifesteal_follows_the_hit_it_came_from(self):
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        b.acting = b.clest
        b.clest.change("HP", -60)
        b.enemy.stats["HP"][:] = [1000, 1000]
        b.game.mods.add("combat.lifesteal", fn=lambda v, ctx: .5, source="test")
        self.addCleanup(b.game.mods.remove_source, "test")
        healed = []
        with patch.object(b, "hits", return_value=True), \
                patch.object(effects.heal, "healed", lambda *a, **k: healed.append(a[2])):
            events = self.timeline(view, b.seeker_attack)
        self.assertEqual(len(healed), 1)
        message = next(e for e in events if e[0] == "say")
        self.assertEqual(message[4], b.clest.now("HP")-healed[0])

    def test_every_good_status_has_its_own_look(self):
        import statuses
        names = (statuses.GOOD_STATUSES | {"Ward", "Regen"})
        self.assertFalse(names-set(effects.boons.STATUSES))
        scr, b, view = screen(1)
        self.addCleanup(view.close)
        view.draw()
        before = scr._compose(138, 44)
        view.playout_wait = lambda s: None
        with patch.object(tui, "sfx"), patch.object(scr, "render"):
            for name in names:
                effects.status(view, (b.clest, b.enemy), name, duration=.4)
        self.assertEqual(scr._compose(138, 44), before)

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
            # The stars go round: seen on both sides of the head.
            x, _ = view._corner(b.pine)
            w, _ = view._size(b.pine)
            spots = {c.args[1] for c in stamp.call_args_list if c.args[-1] == "#ffd451"}
            self.assertLess(min(spots), x+w*.25)
            self.assertGreater(max(spots), x+w*.75)
