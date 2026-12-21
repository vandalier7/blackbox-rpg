"""Test-build side quests (testcontent/sidequests.py).
Run from rpg/:  python -m unittest testcontent.test_sidequests -v"""
import io
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

import testing as T          # installs testcontent
import combat
import saving
import story
import tui
from testcontent import sidequests as S


# Rescues need humans.py's enemies (stand-ins if it isn't there).
for _name in ("Bandit", "Hedge Mage", "Deserter", "Poacher"):
    if _name not in combat.ENEMIES:
        combat.ENEMIES[_name] = dict(combat.ENEMIES["Grass Sprite"])


def fresh(seed=7, humans=True):
    """A game with the main story played up to the end of the Looming
    Forest quest (side quests open then)."""
    g = T.Game(seed=seed, weapon="Sword")
    last = "strangers" if humans and "strangers" in g.quests.quests \
        else "looming"          # humans show up after "Strangers on the Road"
    g.quests.start(story.FIRST_QUEST, g)
    with patch.object(tui, "sfx"):
        while True:
            q = g.quests.active()[0]
            g.quests.skip(q.id, g)
            if q.id == last:
                break
            g.quests.start(q.next, g)
    if humans and not hasattr(g, "humans_unlocked"):
        g.humans_unlocked = lambda: True       # (a build without humans.py)
    return g


class FakeScreen:
    """Just enough of GameScreen to run its patched methods headless."""

    def __init__(self, g):
        self.game = g
        self.scr = Mock()
        self.started = []
        self.played = []

    def start_quest(self, qid):
        self.started.append(qid)
        return self.game.quests.start(qid, self.game)

    def play_convo(self, title, convo):
        self.played.append(title)

    def check_quests(self):
        return self.game.quests.check(self.game)

    def show_recipe_discoveries(self):
        pass

    def autosave(self):
        pass


class ContentTests(unittest.TestCase):
    def test_everything_named_exists(self):
        """Every item, enemy, recipe and miniboss a quest names is real."""
        for q in S.SIDE_QUESTS:
            for s in q.steps:
                if isinstance(s, S.HuntStep) and s.enemy in combat.ENEMIES:
                    self.assertIn(s.enemy, combat.ENEMIES, q.id)
                    self.assertIn(s.area, T.RULES, q.id)
                if isinstance(s, S.DeliverStep):
                    for item in s.items:
                        self.assertIn(item, T.ITEMS, q.id)
            where = S.SIDE[q.id]
            self.assertTrue(where.get("area") in T.RULES
                            or where.get("city") in T.CITIES, q.id)
        for item in ("Swamp Lily", "Sea Glass", "Cap Mushroom", "Rune Shard",
                     "Magma Core", "Matron Cinder", "Hermit Conch",
                     "Roc Plume", "Ironbark", "Ember Flask", "Glade Dew",
                     "Antidote Salts", "Lily Draught"):
            self.assertIn(item, T.ITEMS)
        self.assertIn("Grilled Cap", T.RECIPES)
        self.assertIn("Kelp Crisps", T.RECIPES)
        self.assertIn("Sap Poultice", T.CRAFT_RECIPES)

    def test_tutorial_area_has_none(self):
        self.assertFalse([q for q in S.SIDE_QUESTS
                          if S.SIDE[q.id].get("area") == "Lush Expanse"])

    def test_outsiders_talk_with_pine_on_the_right(self):
        """Owner rule: when someone else talks, Pine sits right."""
        for name, v in vars(S).items():
            if not (isinstance(v, list) and name.isupper() and v
                    and isinstance(v[0], (str, tuple))):
                continue
            who = {l[0] for l in v if isinstance(l, tuple)}
            if who - {S.PINE, S.PINE_R, S.CLEST}:
                self.assertNotIn(S.PINE, who, name)
            else:
                self.assertNotIn(S.PINE_R, who, name)

    def test_no_menu_or_key_talk(self):
        words = ("menu", "press f", "f8", "hotkey", "inventory", "journal", "forage:")
        for name, v in vars(S).items():
            if isinstance(v, list) and name.isupper():
                for line in v:
                    text = line[1] if isinstance(line, tuple) else line
                    if not isinstance(text, str):
                        continue
                    for w in words:
                        self.assertNotIn(w, text.lower(), name)


class FlowTests(unittest.TestCase):
    def test_closed_before_the_forest_quest(self):
        g = T.Game(seed=7, weapon="Sword")
        g.quests.start(story.FIRST_QUEST, g)
        self.assertFalse(S.ready(g))
        g.go_to_patch("Mucky Swamp", 1, 1)
        self.assertEqual(S.notice_givers(g), [])

    def test_giver_shows_up_and_talk_starts_it(self):
        g = fresh()
        area = g.world.get("Mucky Swamp")
        x, y = next(iter(area.cells()))
        g.go_to_patch("Mucky Swamp", x, y)
        self.assertEqual(S.notice_givers(g), ["Someone is sitting in the mud here."])
        self.assertEqual(S.notice_givers(g), [])          # not twice in a row
        self.assertEqual([q.id for q in S.givers_here(g)], ["side_mosk"])
        # elsewhere, no one
        other = next(c for c in area.cells() if c != (x, y))
        g.go_to_patch("Mucky Swamp", *other)
        self.assertEqual(S.givers_here(g), [])
        S.notice_givers(g)                          # the game checks each step
        # coming back to the patch tells you again
        g.go_to_patch("Mucky Swamp", x, y)
        self.assertEqual(S.notice_givers(g), ["Someone is sitting in the mud here."])
        g.go_to_patch("Lush Expanse", *next(iter(g.world.get("Lush Expanse").cells())))
        S.notice_givers(g)
        g.go_to_patch("Mucky Swamp", *other)
        self.assertTrue(S.notice_givers(g))        # arriving in the area: told

    def test_talk_option_in_the_actions(self):
        g = fresh()
        scr = FakeScreen(g)
        x, y = next(iter(g.world.get("Mucky Swamp").cells()))
        g.go_to_patch("Mucky Swamp", x, y)
        S.notice_givers(g)
        screen = T.GameScreen.__new__(T.GameScreen)
        screen.game, screen.scr = g, scr.scr
        screen.start_quest = scr.start_quest
        opts = T.GameScreen.menu_options(screen)
        self.assertEqual(opts[0].label, "Talk to Mosk")
        self.assertFalse(opts[1].selectable)              # set apart from the rest
        self.assertTrue(opts[0].enabled)
        self.assertEqual(opts[0].fn(), T.REBUILD)
        self.assertEqual(g.quests["side_mosk"].state, "active")
        opts = T.GameScreen.menu_options(screen)
        self.assertEqual(opts[0].label, "Talk to Mosk")   # hear it again

    def test_played_lilies(self):
        g = fresh()
        x, y = next(iter(g.world.get("Mucky Swamp").cells()))
        g.go_to_patch("Mucky Swamp", x, y)
        S.notice_givers(g)
        g.quests.start("side_mosk", g)
        copper = g.copper
        g.bag.add("Swamp Lily", 4, force=True)
        g.go_to_patch("Mucky Swamp", *[c for c in g.world.area.cells()
                                       if c != (x, y)][0])
        g.quests.check(g)
        self.assertEqual(g.quests["side_mosk"].step, 1)   # not handed in yet
        g.go_to_patch("Mucky Swamp", x, y)
        g.quests.check(g)
        self.assertEqual(g.quests["side_mosk"].state, "done")
        self.assertEqual(g.bag.count("Swamp Lily"), 0)
        self.assertEqual(g.copper, copper + 120)

    def test_hunt_counts_only_in_the_area(self):
        g = fresh()
        g.go_to_patch(*g.wren_spot)
        g.quests.start("side_wren", g)
        g.go_to_patch("Mucky Swamp", 1, 1)
        g.register_victory("Bark Sprite", {})
        self.assertEqual(g.side_quests["kills"].get("side_wren", 0), 0)
        g.go_to_patch("Looming Forest", *g.wren_spot[1:])
        for _ in range(4):
            g.register_victory("Bark Sprite", {})
            g.register_victory("Grass Sprite", {})
        g.quests.check(g)
        self.assertEqual(g.quests["side_wren"].state, "done")   # at Wren's
        self.assertGreaterEqual(g.bag.count("Ironbark"), 3)

    def test_wren_waits_on_her_stump(self):
        g = fresh()
        g.go_to_patch(*g.wren_spot)
        self.assertEqual(S.notice_givers(g), ["Wren is back on her stump."])
        self.assertEqual([q.id for q in S.givers_here(g)], ["side_wren"])

    def test_city_place_starts_and_hands_in(self):
        g = fresh()
        g.go_to_city("Gullhaven")
        screen = FakeScreen(g)
        S._ui["screen"] = screen
        try:
            self.assertTrue(S._visit_place(None, g, "fishmonger"))
            self.assertEqual(screen.started, ["side_perla"])
            self.assertFalse(S._visit_place(None, g, "fishmonger"))  # shop
            S._have(g, "Kelp", 2)
            S._have(g, "Sea Salt", 2)
            story._cook(g, "Kelp Crisps", 2)
            g.quests.check(g)
            copper = g.copper
            self.assertTrue(S._visit_place(None, g, "fishmonger"))
            self.assertEqual(g.quests["side_perla"].state, "done")
            self.assertEqual(g.copper, copper + 120)
            self.assertEqual(g.bag.count("Kelp Crisps"), 0)
        finally:
            S._ui["screen"] = None

    def test_guild_board_in_other_cities(self):
        g = fresh()
        g.go_to_city("The City")
        self.assertFalse(S._guild_board(None, g, "guild"))   # the old board
        g.go_to_city("Cairnmoor")
        screen = FakeScreen(g)
        S._ui["screen"] = screen
        try:
            with patch.object(tui.Menu, "run", return_value=-10):
                self.assertTrue(S._guild_board(Mock(), g, "guild"))
            self.assertEqual(screen.started, ["side_roc"])
        finally:
            S._ui["screen"] = None


class SkipTests(unittest.TestCase):
    """Skipping every side quest: each step ends really done, rewards paid,
    and the quest ends as a played one does."""

    def test_every_quest_skips(self):
        for q0 in S.SIDE_QUESTS:
            with self.subTest(q0.id):
                g = fresh()
                where = S.SIDE[q0.id]
                if where.get("area"):
                    if where.get("fixed"):
                        g.go_to_patch(*where["fixed"](g))
                    else:
                        cells = list(g.world.get(where["area"]).cells())
                        g.go_to_patch(where["area"], *cells[0])
                        if where.get("rescue"):     # on a patch of its own
                            S.notice_givers(g)
                            g.go_to_patch(where["area"], *cells[1])
                    S.notice_givers(g)
                    self.assertIsNotNone(S.spot_of(g, q0.id))
                else:
                    g.go_to_city(where["city"])
                g.quests.start(q0.id, g)
                copper = g.copper
                screen = T.GameScreen.__new__(T.GameScreen)
                screen.game, screen.scr = g, Mock()
                screen.show_recipe_discoveries = Mock()
                screen.autosave = Mock()
                with patch.object(tui, "sfx"), patch.object(tui, "toast"):
                    self.assertTrue(T.GameScreen.skip_quest(screen))
                q = g.quests[q0.id]
                self.assertEqual(q.state, "done")
                self.assertTrue(q.convo.seen)
                self.assertIn(q.id, g.side_quests["paid"])
                self.assertGreater(g.copper, copper)
                last = q.steps[-1]
                items = getattr(last, "items", None) or {}
                for item in items:
                    self.assertEqual(g.bag.count(item), 0, item)
                # every step's own check holds afterwards, except hand-in
                # items (used up) and hunts/finds (they're flags/counters)
                for s in q.steps[:-1]:
                    if not isinstance(s, S.HuntStep) and s.check.__name__ != "<lambda>":
                        self.assertTrue(s.check(g), (q.id, s.goal))
                # standing where a played quest would end
                if where.get("city"):
                    self.assertEqual(g.city, where["city"])
                else:
                    self.assertEqual(tuple(g.spot), tuple(S.spot_of(g, q.id)))

    def test_f8_prefers_the_local_side_quest(self):
        g = fresh()
        g.go_to_patch(*g.wren_spot)
        g.quests.start("side_wren", g)
        self.assertEqual(S.local_active(g).id, "side_wren")
        g.go_to_city("Gullhaven")
        self.assertIsNone(S.local_active(g))


class RescueTests(unittest.TestCase):
    def test_no_rescue_before_humans(self):
        g = fresh(humans=False)
        g.humans_unlocked = lambda: False
        self.assertFalse(S.available(g, "side_hobb"))

    def test_rescue_is_on_its_own_patch_and_fights(self):
        g = fresh()
        area = g.world.get("Mucky Swamp")
        cells = list(area.cells())
        g.go_to_patch("Mucky Swamp", *cells[0])
        S.notice_givers(g)
        self.assertEqual([q.id for q in S.givers_here(g)], ["side_mosk"])
        g.go_to_patch("Mucky Swamp", *cells[1])
        self.assertEqual(S.notice_givers(g), ["Someone is screaming here."])
        self.assertEqual([q.id for q in S.givers_here(g)], ["side_juno"])
        screen = T.GameScreen.__new__(T.GameScreen)
        screen.game, screen.scr = g, Mock()
        screen.start_quest = lambda qid: g.quests.start(qid, g)
        calls = []

        def fight(name, can_run=True, ambush=None, opening=None):
            calls.append((name, ambush, opening))
            return ("run", {}) if len(calls) == 1 else ("win", {})
        screen.fight = fight
        opts = T.GameScreen.menu_options(screen)
        self.assertEqual(opts[0].label, "Step in")
        copper = g.copper
        self.assertEqual(opts[0].fn(), T.REBUILD)     # ran away
        self.assertEqual(calls[0], ("Hedge Mage", False,
                                    "The hedge mage turns his hex on Clest!"))
        g.quests.check(g)
        self.assertEqual(g.quests["side_juno"].state, "active")
        opts = T.GameScreen.menu_options(screen)
        self.assertEqual(opts[0].label, "Step in")     # try again
        opts[0].fn()
        g.quests.check(g)
        self.assertEqual(g.quests["side_juno"].state, "done")
        self.assertEqual(g.copper, copper + 80)
        self.assertEqual([o.label for o in T.GameScreen.menu_options(screen)
                          if o.label == "Step in"], [])


class SaveTests(unittest.TestCase):
    def test_round_trip(self):
        g = fresh()
        x, y = next(iter(g.world.get("Mucky Swamp").cells()))
        g.go_to_patch("Mucky Swamp", x, y)
        S.notice_givers(g)
        g.quests.start("side_mosk", g)
        g.quests.start("side_wren", g)
        g.go_to_patch("Looming Forest", *g.wren_spot[1:])
        g.register_victory("Bark Sprite", {})
        with tempfile.TemporaryDirectory() as d, \
                patch.object(saving, "DIR", d), \
                patch.object(saving, "RUN", os.path.join(d, "run.json")), \
                patch.object(saving, "PROGRESS", os.path.join(d, "p.json")):
            saving.save(g)
            h = saving.load()
        self.assertEqual(h.quests["side_mosk"].state, "active")
        self.assertEqual(h.side_quests["kills"]["side_wren"], 1)
        self.assertEqual(tuple(h.side_quests["spots"]["side_mosk"]),
                         ("Mucky Swamp", x, y))
        speakers = {sp.name: sp for sp, _ in h.quests["side_mosk"].convo.lines}
        self.assertEqual(speakers["Mosk"].color, "green")


if __name__ == "__main__":
    unittest.main()
