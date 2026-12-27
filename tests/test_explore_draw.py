"""Explore as a card draw: the rules (testcontent/draws.py) and its screen (needs pygame)."""
import os
import random
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
try:
    import pygame
    from window import app
except ImportError:
    pygame = None

import combat
import game
import rules
import saving
import tui
from testcontent import draws, explorehud, squads


def at(g, area="Looming Forest", kind="trees", test=lambda found: True):
    """Go to a patch of this kind whose hidden finds pass the test."""
    a = g.world.get(area)
    for x, y in a.cells():
        if a.patch(x, y).kind == kind and test({r for _, r in draws.hidden(g, (area, x, y))}):
            g.go_to_patch(area, x, y)
            return g.world.here
    raise AssertionError("no such patch")


class DrawRules(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.g.started = True

    def rest(self):
        self.g.clest.stats["SP"][0] = self.g.clest.most("SP")

    def test_a_draw_is_four_cards_for_sp_and_an_hour(self):
        at(self.g)
        self.rest()
        sp, minutes = self.g.clest.now("SP"), self.g.clock.now()
        with patch.object(self.g, "regen"):
            dealt = draws.draw(self.g)
        self.assertEqual((len(dealt.cards), self.g.clest.now("SP"), self.g.clock.now()),
                         (4, sp - draws.SP, minutes + draws.MINUTES*60))
        self.assertEqual(self.g.world.here.explored, 0)      # only finish() explores
        draws.finish(self.g, dealt)
        self.assertGreater(self.g.world.here.explored, .2)

    def test_pity_keeps_its_word_and_only_counts_where_there_is_one(self):
        at(self.g, test=lambda found: found == {"Rare"})
        since = {"Uncommon": 0, "Rare": 0}
        for _ in range(80):
            self.rest()
            self.g.bag.items.clear()
            cards = draws.finds(self.g, "Any", 4, lambda name: True, self.g.rng)
            for card in cards:
                draws.take(self.g, card)
            for rarity in since:
                since[rarity] = 0 if any(c.rarity == rarity for c in cards) else since[rarity] + 1
                self.assertLess(since[rarity], draws.PITY[rarity], rarity)
        self.assertNotIn("Legendary", draws.state(self.g)["pity"])

    def test_the_first_area_holds_nothing_rare_and_one_enemy_at_most(self):
        at(self.g, "Lush Expanse", "grass")
        for _ in range(150):
            self.rest()
            self.g.bag.items.clear()
            cards = draws.draw(self.g).cards
            self.assertLessEqual(sum(c.kind == "enemy" for c in cards), 1)
            self.assertFalse({c.rarity for c in cards} & set(draws.DOTS))
        self.assertEqual(draws.dots(self.g), [])

    def test_a_dot_shows_once_the_patch_shows_it_has_one(self):
        here = at(self.g, test=lambda found: found == {"Rare"})
        self.assertEqual(draws.dots(self.g), [])
        here.explored = draws.SHOWN_AT["Rare"]
        self.assertEqual([r for r, _ in draws.dots(self.g)], ["Rare"])

    def test_materials_always_brings_wood(self):
        at(self.g)
        for _ in range(20):
            self.g.clest.stats["SP"][0] = 0
            dealt = draws.draw(self.g, "Materials")
            self.assertTrue({c.name for c in dealt.cards} & {"Wood", "Dry Kindling"}, dealt.cards)
            self.g.world.here.resources["Wood"] = 0      # none left: kindling

    def test_tired_means_commons_at_most_and_pity_stays(self):
        at(self.g, test=lambda found: found == {"Rare"})
        s = draws.state(self.g)
        s["pity"], s["luck"] = {"Uncommon": 3, "Rare": 9}, 1
        for i in range(60):
            self.g.clest.stats["SP"][0] = 4
            self.g.bag.items.clear()
            with patch.object(self.g, "regen"):
                dealt = draws.draw(self.g, ("Any", "Food", "Materials", "Gear")[i % 4])
            self.assertEqual((self.g.clest.now("SP"), len(dealt.cards)), (0, 4))
            self.assertLessEqual({c.rarity for c in dealt.cards}, {"Trash", "Common"})
        self.assertEqual((s["pity"], s["luck"]), ({"Uncommon": 3, "Rare": 9}, 1))

    def test_amounts(self):
        rng = random.Random(1)
        self.assertEqual({draws.amount("Snapped Twigs", rng) for _ in range(99)}, {2, 3, 4, 5})
        self.assertEqual({draws.amount("Lost Gear", rng) for _ in range(99)}, {1})
        self.g.bag.items.clear()
        draws.take(self.g, draws.Card("item", "Trash", "Snapped Twigs", amount=4))
        self.assertEqual(self.g.bag.count("Snapped Twigs"), 4)

    def test_what_does_not_fit_is_left_behind(self):
        self.g.bag.capacity, self.g.bag.items = 0, type(self.g.bag.items)()
        said = draws.take(self.g, draws.Card("item", "Trash", "Snapped Twigs", amount=4))
        self.assertEqual(said, [("Snapped Twigs x4 left behind", "Trash")])

    def test_trash_makes_something(self):
        for name, (_, _, n, made) in draws.TRASH.items():
            self.assertEqual(game.CRAFT_RECIPES[made]["needs"], {name: n})
            self.assertIn(made, game.ITEMS)

    def test_squares_tell_how_much_is_left(self):
        here = at(self.g)
        one = lambda name: next(s for s in draws.squares(self.g) if s["name"] == name)
        name = next(iter(here.max_resources))
        foe = next(iter(here.enemies))
        here.explored = 0
        here.known_resources.clear()
        here.known_enemies.clear()
        self.assertIsNone(one(foe)["left"] if rules.enemy_stars(here.enemies[foe]) < 5 else None)
        here.known_resources.add(name)
        here.known_enemies.add(foe)
        self.assertEqual(one(name)["left"], rules.resource_stars(here.resources[name]))
        self.assertEqual(one(foe)["left"], rules.enemy_stars(here.enemies[foe]))
        here.resources[name] = 0
        self.assertEqual(one(name)["left"], 0)
        self.assertTrue(draws.about(self.g, one(name))["gone"])

    def test_a_legend_is_found_once_and_can_be_worn(self):
        here = at(self.g, test=lambda found: "Legendary" in found)
        name = next(n for n, r in draws.hidden(self.g) if r == "Legendary")
        draws.take(self.g, draws.find(self.g, name, 1, self.g.rng))
        self.assertEqual(self.g.bag.count(name), 1)
        self.assertNotIn(name, draws.pool(self.g))
        self.assertTrue(next(s for s in draws.squares(self.g) if s["name"] == name)["have"])
        self.assertEqual(game.EQUIP[name], "Weapon")
        self.assertIsNotNone(here)

    def test_whetstone_lasts_one_fight(self):
        g = self.g
        chance = lambda: g.mods.apply("stat.crit_chance", 0, {"who": "Clest"})
        before = chance()
        draws.INSTANT["Whetstone"](g, 1)
        fight = combat.Battle(g, combat.make_enemy("Grass Sprite", g.rng))
        self.assertAlmostEqual(chance(), before + draws.WHETSTONE_CRIT)
        fight.finish()
        self.assertAlmostEqual(chance(), before)
        self.assertEqual(draws.state(g)["sharp"], 0)

    def test_a_page_is_a_skill_point_and_is_saved(self):
        g = self.g
        points = g.clest.skill_points
        draws.INSTANT["Seeker's Page"](g, 1)
        draws.state(g)["pity"]["Rare"] = 7
        with tempfile.TemporaryDirectory() as d, patch.multiple(
                saving, DIR=d, RUN=d + "/run.json", PROGRESS=d + "/progress.json"):
            self.assertEqual(saving.save(g), [])
            loaded = saving.load()
        self.assertEqual(loaded.clest.skill_points, points + 1)
        self.assertEqual(draws.state(loaded)["pity"]["Rare"], 7)


@unittest.skipIf(pygame is None, "pygame is not installed")
class DrawScreen(unittest.TestCase):
    def setUp(self):
        self.window = app.Window((1280, 800))
        tui.core.backend = self.window
        self.addCleanup(setattr, tui.core, "backend", None)
        self.screen = tui.Screen()
        self.g = game.Game(seed=5)
        self.g.started = True
        self.gs = game.GameScreen(self.screen, self.g)
        at(self.g)
        self.gs.refresh()
        for target, name, new in ((game.GameScreen, "allowed", lambda *a: True),
                                  (game.GameScreen, "autosave", lambda *a: None)):
            p = patch.object(target, name, new)
            p.start()
            self.addCleanup(p.stop)

    def play(self, outcome):
        """A draw with two enemies in it. Returns (screen, the enemies fought)."""
        C, fought = draws.Card, []
        cards = [C("item", "Common", "Wood", amount=3), C("enemy", "Common", "Bark Sprite", level=3),
                 C("item", "Trash", "Frayed Cloth", amount=2), C("enemy", "Common", "Grass Sprite", level=2)]

        def run(screen):
            b = screen.b
            fought.extend((e.name, e.level) for e in getattr(b, "enemies", [b.enemy]))
            return outcome
        view = explorehud.Explore(self.gs)
        self.addCleanup(view.panel.close)
        with patch.object(draws, "draw", lambda *a: draws.Draw(cards, .25, 60, 10)), \
                patch.object(combat.BattleScreen, "run", run):
            for _ in range(3):
                self.window.keys.put("enter")
            view.go("Any")
        self.window.frame()
        return view, fought

    def test_every_enemy_card_is_in_the_fight_and_a_win_gives_the_rest(self):
        view, fought = self.play("win")
        self.assertEqual(sorted(fought), [("Bark Sprite", 3), ("Grass Sprite", 2)])
        self.assertEqual(view.show.order, [0, 1, 3, 2])
        self.assertEqual((self.g.bag.count("Wood") >= 3, self.g.bag.count("Frayed Cloth")), (True, 2))
        self.assertIsNone(squads._pending["dealt"])

    def test_running_loses_the_cards_still_face_down(self):
        view, _ = self.play("run")
        self.assertEqual(self.g.bag.count("Frayed Cloth"), 0)
        self.assertIsNone(view.show.flip[2])
        self.assertEqual((view.show.lost, view.show.beaten, view.show.done), ((2,), False, True))
        self.assertIn(("The other cards are lost", "Trash"), view.show.said)

    def test_plain_cards_open_one_after_the_other(self):
        view = explorehud.Explore(self.gs)
        self.addCleanup(view.panel.close)
        cards = [draws.Card("item", "Trash", "Frayed Cloth") for _ in range(4)]
        with patch.object(draws, "draw", lambda *a: draws.Draw(cards, .25, 60, 10)):
            view.go("Any")
        gaps = [b-a for a, b in zip(view.show.flip, view.show.flip[1:])]
        self.assertTrue(all(abs(gap - explorehud.QUICK) < .01 for gap in gaps), gaps)

    def test_the_table_is_cleared_before_the_next_draw(self):
        drawn = []
        def go(view, name):
            drawn.append(name)
            view.show.done = True
        with patch.object(explorehud.Explore, "go", go), patch.object(self.window, "flush_keys"):
            for key in ("enter", "left", "enter", "right", "enter", "esc"):
                self.window.keys.put(key)
            explorehud.run(self.gs)
        self.assertEqual(drawn, ["Any", "Materials"])

    def test_they_can_look_through_what_lies_here(self):
        view = explorehud.Explore(self.gs)
        self.addCleanup(view.panel.close)
        here, show = self.g.world.here, view.show
        name = next(iter(here.max_resources))
        here.known_resources.add(name)
        view.renew()
        self.assertGreater(len(show.info["found"]), show.across)     # (two rows)
        last = len(show.info["found"]) - 1
        self.assertFalse(view.look("up"))
        self.assertFalse(view.look("right"))             # (that is for the banners)
        show.at = len(show.banners) - 1
        self.assertTrue(view.look("right"))              # past the last one
        view.renew()
        self.window.frame()
        self.assertEqual((show.look, show.info["about"]["name"]), (0, name))
        for key, at in (("up", 0), ("right", 1), *(("right", i) for i in (2, 3, 4, 4)), ("down", last), ("down", last), ("right", last)):
            view.look(key)
            self.assertEqual(show.look, at, key)
        view.renew()
        self.window.frame()
        self.assertEqual(show.info["about"]["name"], "Not met yet")
        for _ in range(last % show.across + 1):
            self.assertTrue(view.look("left"))
        self.assertIsNone(show.look)                     # out at the left edge

    def test_the_banners_do_not_wrap(self):
        with patch.object(self.window, "flush_keys"):
            for key in ("left", "left", *("right",)*9, *("left",)*2, "esc", "esc"):
                self.window.keys.put(key)
            view = explorehud.Explore(self.gs)
            view.run()
        # right stops at the end of the first row; two lefts and an esc leave it
        self.assertEqual(view.show.at, len(view.show.banners) - 1)

    def test_looking_never_draws_and_works_on_a_dealt_table(self):
        drawn = []
        def go(view, name):
            drawn.append(name)
            view.show.done = True
        with patch.object(explorehud.Explore, "go", go), patch.object(self.window, "flush_keys"):
            for key in (*("right",)*4, "enter", "enter", "right", "right", "esc", "enter", "esc"):
                self.window.keys.put(key)
            explorehud.run(self.gs)
        self.assertEqual(drawn, [draws.banners(self.g.world.here)[-1]])

    def test_what_is_not_found_keeps_its_name(self):
        here = at(self.g, test=lambda found: found == {"Rare"})
        for one in draws.squares(self.g):
            said = draws.about(self.g, one)
            self.assertNotIn(one["name"], " ".join(str(v) for v in said.values()))
            self.assertEqual(said["rarity"], one["rarity"] if one["shown"] else None)
        here.known_resources.update(here.max_resources)
        here.known_enemies.update(here.enemies)
        for one in draws.squares(self.g):
            if one["have"]:
                self.assertEqual(draws.about(self.g, one)["name"], one["name"])

    def test_low_on_sp_warns_before_every_draw(self):
        drawn = []
        def go(view, name):
            drawn.append(name)
            view.show.done = True
        self.g.clest.stats["SP"][0] = 3
        with patch.object(explorehud.Explore, "go", go), patch.object(self.window, "flush_keys"):
            for keys, count in ((("enter", "esc"), 0), (("enter", "right", "enter"), 0), (("enter", "enter"), 1),
                                (("enter",)*5, 2)):
                drawn.clear()
                for key in (*keys, "esc"):
                    self.window.keys.put(key)
                explorehud.run(self.gs)
                self.assertEqual(len(drawn), count, keys)

    def test_the_banners_follow_what_a_quest_allows(self):
        only = lambda gs, what: what in ("forage", "forage.material")
        with patch.object(game.GameScreen, "allowed", only):
            view = explorehud.Explore(self.gs)
            self.addCleanup(view.panel.close)
            view.renew()
        self.assertEqual([name for name, on in view.show.banners if on], ["Materials"])
        self.assertEqual(view.show.banners[view.show.at][0], "Materials")

    def test_it_paints_at_every_size(self):
        for size in ((1280, 800), (1366, 768), (1920, 1080), (2560, 1440)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()
            self.screen.layers.clear()
            gs = game.GameScreen(self.screen, self.g)
            gs.refresh()
            view = explorehud.Explore(gs)
            self.screen.render()
            self.window.frame()
            view.panel.close()


if __name__ == "__main__":
    unittest.main()
