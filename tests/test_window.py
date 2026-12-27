"""The game's own window: grid, keys, and art under menus (needs pygame)."""
import os
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
try:
    import pygame
    from window import app, art
except ImportError:
    pygame = None

import battle_skills
import game
import combat
import status_icons
import tui
import worldmap
from window import campfire
from testcontent import battlehud, camphud, cityhud, isomap, turnflow, worldview


@unittest.skipIf(pygame is None, "pygame is not installed")
class WindowTests(unittest.TestCase):
    def setUp(self):
        self.window = app.Window((1280, 800))
        tui.core.backend = self.window
        self.addCleanup(setattr, tui.core, "backend", None)
        self.screen = tui.Screen()

    def battle(self):
        g = game.Game(seed=5)
        b = combat.Battle(g, combat.make_enemy("Grass Sprite", g.rng))
        return combat.BattleScreen(self.screen, game.GameScreen(self.screen, g), b)

    def test_every_size_gives_the_game_its_smallest_grid(self):
        for size in ((1280, 800), (1366, 768), (1920, 1080), (2560, 1440), (1200, 1000)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()
            cols, rows = self.window.size()
            self.assertGreaterEqual((cols, rows), (120, 40), size)
            self.assertGreaterEqual(rows, 40, size)
            self.assertLessEqual(cols * self.window.grid.cw, size[0])
            self.assertLessEqual(rows * self.window.grid.ch, size[1])

    def test_it_opens_in_full_screen_unless_given_a_size(self):
        self.assertFalse(self.window.display.get_flags() & pygame.FULLSCREEN)
        whole = app.Window()
        self.assertTrue(whole.display.get_flags() & pygame.FULLSCREEN)
        self.assertEqual(whole.display.get_size(), pygame.display.get_desktop_sizes()[0])
        whole.toggle_fullscreen()
        self.assertFalse(whole.display.get_flags() & pygame.FULLSCREEN)

    def test_her_status_screen_shows_what_she_has_equipped(self):
        """Gear: Clest herself between the slots, whole with every weapon."""
        from window import wield
        g = game.Game(seed=5)
        g.save_now = Mock()
        self.addCleanup(setattr, wield, "game", wield.game)
        wield.game = g
        gear, pictures = g.equipment["Clest"], []
        for size in ((1280, 800), (1920, 1080)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()

            def read():
                figure = [x for x in self.screen.layers if x.visible and x.art][-1]
                kinds = [item["kind"] for item in figure.art]
                self.assertEqual(kinds, ["paper", "figure"])
                area = pygame.Rect(50, 50, figure.w*self.window.grid.cw, figure.h*self.window.grid.ch)
                target = pygame.Surface(area.inflate(100, 100).size)
                target.fill((1, 2, 3))
                with patch.object(art, "glow", return_value=pygame.Surface((1, 1))), \
                        patch.object(self.window.painter, "shadow"):
                    self.window.painter.figure(target, area, figure.art[1], 0, 0)
                shown = pygame.mask.from_threshold(target, (1, 2, 3), (1, 1, 1))
                shown.invert()
                parts = shown.get_bounding_rects()
                self.assertTrue(area.contains(parts[0].unionall(parts)), (gear["Weapon"], size))
                pictures.append(pygame.image.tobytes(target, "RGB"))
                return "esc"
            for name in ("Sword", "Greatsword", "Axe", "Dual Blades", "Spear", "Bow", "Hammer"):
                gear["Weapon"] = name
                with patch.object(tui, "read_key", read):
                    game.GameScreen(self.screen, g).member_window(g.clest, "yellow")
        self.assertEqual(len(set(pictures)), 14)

    def test_a_resize_to_the_same_size_keeps_the_picture(self):
        self.window._latest = latest = [], None
        pygame.event.post(pygame.event.Event(pygame.VIDEORESIZE, size=(1280, 800), w=1280, h=800))
        self.window.events()
        self.assertIs(self.window._latest, latest)

    def test_keys_have_the_terminal_names(self):
        for key, char, want in ((pygame.K_UP, "", "up"), (pygame.K_RETURN, "\r", "enter"),
                                (pygame.K_ESCAPE, "\x1b", "esc"), (pygame.K_f, "F", "F"),
                                (pygame.K_LSHIFT, "", None)):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=char, mod=0))
            self.window.events()
            got = tui.read_key() if self.window.key_ready() else None
            self.assertEqual(got, want)

    def test_closing_the_window_ends_the_game(self):
        self.window.closed = True
        with self.assertRaises(SystemExit):
            tui.read_key()

    def test_battle_art_is_drawn_and_menus_cover_it(self):
        view = self.battle()
        view.draw()
        kinds = [i["kind"] for i in view.stage.art]
        self.assertEqual(kinds.count("sprite"), 3)
        self.assertEqual([i["kind"] for i in view.frame.art], ["arena"])
        self.assertEqual(view.frame.art[0]["patch"], view.ground)
        view.ground = None                   # a kind of patch without a scenery
        view.draw()
        self.assertEqual([i["kind"] for i in view.frame.art], ["field"])
        self.screen.render()
        self.assertTrue(self.window.frame())
        st = view.stage
        menu = tui.Panel(self.screen, st.x + 5, st.y + 3, 10, 4)
        self.screen.render()
        scene = art.Scene(self.screen)
        def darkness(x, y):
            return next((k for px, py, w, h, k in scene.glass
                         if px <= x < px+w and py <= y < py+h), 0)
        self.assertEqual(darkness(menu.x + 3, menu.y + 1), 1)
        self.assertEqual(darkness(st.x + 30, st.y + 3), 0)
        menu.glass = .5                     # see-through only when asked
        scene = art.Scene(self.screen)
        self.assertEqual(darkness(menu.x + 3, menu.y + 1), .5)
        menu.glass = None
        self.screen.render()
        self.assertTrue(self.window.frame())
        cw, ch = self.window.grid.cw, self.window.grid.ch
        x, y = self.window.left + (menu.x+3)*cw + 2, self.window.top + (menu.y+1)*ch + 2
        self.assertEqual(self.window.display.get_at((x, y))[:3], app.PAPER)
        view.close()

    def test_art_lies_beneath_or_over_text_and_text_is_see_through(self):
        panel = tui.Panel(self.screen, 0, 0, 20, 6, border=None)
        cw, ch = self.window.grid.cw, self.window.grid.ch
        shot = lambda x, y: self.window.display.get_at(
            (self.window.left + x*cw + 1, self.window.top + y*ch + 1))[:3]
        panel.write(0, "\u2588\u2588", fg="#ff0000")
        block = [[("\u2588", ("#00ff00", None, False))] * 4] * 2
        item = {"kind": "sprite", "who": 1, "cells": block, "x": 0, "y": 0, "phase": 0, "still": True}
        for over, want in ((False, (255, 0, 0)), (True, (0, 255, 0))):
            panel.art = [dict(item, over=over)]
            self.screen.render()
            self.window.frame()
            self.assertEqual(shot(0, 0), want)       # under or over the text
            self.assertEqual(shot(3, 0), (0, 255, 0))    # beside it
        panel.close()

    def test_statuses_are_drawn_under_the_bars_with_their_number(self):
        view = self.battle()
        b = view.b
        foe = b.enemies[0]
        b.statuses.active.append(battle_skills.Status("Bleeding", foe, 2, "round", stacks=5))
        b.statuses.active.append(battle_skills.Status("Stunned", foe, 1, "round"))
        view.draw()
        items = [i for i in view.stage.art if i["kind"] == "statuses"]
        self.assertEqual([sorted(i["marks"]) for i in items if i["who"] == id(foe)],
                         [[("Bleeding", 5), ("Stunned", 1)]])
        area = pygame.Rect(0, 0, 1200, 500)
        painter = self.window.painter
        for count in (1, 5, 9):
            names = list(status_icons.ICONS)[:count]
            for x in (0, 60, 120):              # never past the edges
                target = pygame.Surface((1400, 600), pygame.SRCALPHA)
                item = {"who": 1, "marks": [(n, 12) for n in names], "x": x, "y": 30}
                for now in (10, 11, 12.5):      # settled, and the next page
                    painter.statuses(target, area, item, now, .02)
                drawn = target.get_bounding_rect()
                self.assertTrue(drawn.w)
                self.assertTrue(area.inflate(24, 24).contains(drawn), (count, x, drawn))

    def test_effects_recolor_the_sprite_without_lighting_it(self):
        import effects.heal
        view = self.battle()
        view.draw()
        seen = []
        view.playout_wait = lambda *a: seen.append(art.Scene(self.screen))
        effects.heal.play(view, view.b.clest, duration=.4)
        self.assertTrue(any(s.pixels for s in seen))
        self.assertTrue(any(s.tints for s in seen))
        x, y = view._corner(view.b.clest)
        own = {(x+dx, 2*y+dy) for dx, dy, _ in view._sprite_pixels(view._cells(view.b.clest))}
        self.assertLessEqual({p[:2] for s in seen for p in s.tints}, own)
        view.close()

    def test_battle_panels_are_terminal_panels_with_pictures(self):
        view = self.battle()
        view.b.pine.spells = view.b.pine.spell_loadout = ["Ward", "Regenerate"]
        view.draw()
        words = lambda p: "\n".join("".join(c[0] if c else " " for c in row) for row in p.grid)
        self.assertIn("Clest", words(view.party))
        self.assertIn("\u256d", words(view.party))               # a line border
        self.assertEqual([i["kind"] for i in view.party.art()].count("portrait"), 2)
        self.assertIn("Attack", words(view.stage))              # over the enemy
        self.assertIn("Regenerate", words(view.spell_box))
        self.assertNotIn("2 Regenerate", words(view.spell_box))
        self.screen.render()
        self.assertTrue(self.window.frame())
        view.close()

    def test_enemy_panel_shows_the_target_or_everyone(self):
        view = self.battle()
        b = view.b
        words = lambda: "\n".join("".join(c[0] if c else " " for c in row) for row in view.foes.grid)
        b.statuses.active.append(battle_skills.Status("Bleeding", b.enemies[0], 2, "round", stacks=3, dmg=1))
        view.draw()                                             # alone: all about it
        for part in ("Enemy", "Grass Sprite", "ATK", "EVA", "Next: Attack", "Bleeding 3"):
            self.assertIn(part, words())
        b.enemies += [combat.make_enemy("Rock Sprite", b.game.rng) for _ in range(2)]
        for e in b.enemies:
            e.intent = "attack"
        for foes in (3, 2):
            del b.enemies[foes:]
            view._selecting = None
            view._load_sprites()
            view.draw()
            self.assertIn(f"Enemies {foes}/{foes}", words())
            self.assertNotIn("EVA", words())
            self.assertIn("Rock Sprite", words())
            self.assertEqual(words().count("Next: "), foes)
            self.assertNotIn("/", words().replace(f"{foes}/{foes}", ""))      # no HP
            view._selecting = b.enemies[1]
            view.draw()
            self.assertIn("Target", words())
            self.assertIn("EVA", words())
            self.assertNotIn("Grass Sprite", words())
        view._selecting = b.pine                                # an ally: back to everyone
        view.draw()
        self.assertIn("Enemies 2/2", words())
        view.close()

    def test_a_big_boss_fits_with_its_name_and_bars(self):
        view = self.battle()
        view._big = lambda: True
        view.draw()
        meter = next(i for i in view.stage.art if i["kind"] == "meter" and i["who"] == id(view.b.enemies[0]))
        self.assertEqual(view._size(view.b.enemies[0]), (32, 16))
        self.assertLessEqual(meter["y"] + 1.5, view.stage.ih + .1)
        self.assertGreaterEqual(view.spots()[id(view.b.enemies[0])][0], 2)
        view.close()

    def test_speed_card_crosses_from_its_owners_side_and_hides_no_panel(self):
        view = self.battle()
        view.draw()
        self.screen.render()
        before = art.Scene(self.screen).glass
        for who, way in ((view.b.clest, 1), (view.b.enemies[0], -1)):
            at = []

            def wait(seconds):
                scene = art.Scene(self.screen)
                card = scene.hosts[-1][1][0]
                self.assertEqual((card["kind"], card["way"]), ("swoop", way))
                self.assertEqual(scene.glass, before)
                at.append(card["at"])
                self.window._stale = True
                self.assertTrue(self.window.frame())
            view.playout_wait = wait
            layers = len(self.screen.layers)
            view.speed_popup(who)
            self.assertEqual(at, sorted(at))
            self.assertGreater(at[-1], .9)
            self.assertEqual(len(self.screen.layers), layers)
        view.close()

    def test_background_follows_the_time_the_fight_began(self):
        g = game.Game(seed=5)
        for hour, look in ((3, "night"), (4, "dawn"), (6, "day"), (16, "day"), (17, "dusk"), (19, "night")):
            g.clock.set(hour * 3600)
            b = combat.Battle(g, combat.make_enemy("Grass Sprite", g.rng))
            view = combat.BattleScreen(self.screen, game.GameScreen(self.screen, g), b)
            g.clock.set(hour * 3600 + 12 * 3600)            # it doesn't jump mid-fight
            view.draw()
            self.assertEqual(view.frame.art[0]["look"], look, hour)
            self.screen.render()
            self.window._stale = True
            self.assertTrue(self.window.frame())
            view.close()

    def test_everyone_stands_on_the_ground_of_every_battlefield(self):
        from window import arena, land
        self.assertEqual(set(arena.ARENAS), set(land.SCENERY))
        for size in ((1280, 800), (1200, 800), (1366, 705), (1920, 1080)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()
            self.screen.layers.clear()
            for big in (False, True):
                view = self.battle()
                if big:                          # (as if it had been one from the start)
                    view._big = lambda: True
                    view.ground_at = None, 0
                for kind in arena.ARENAS:
                    view.ground = kind
                    view.draw()
                    item = view.frame.art[0]
                    ground = item["horizon"] + view.frame.y - view.stage.y
                    for who in (view.b.clest, view.b.pine, *view.b.enemies):
                        feet = view.spots()[id(who)][0] + len(view._cells(who))
                        self.assertGreaterEqual(feet - ground, 2, (size, kind, who.name))
                    self.screen.render()
                    self.window._stale = True
                    self.assertTrue(self.window.frame())
                view.close()

    def test_info_box_always_says_something(self):
        view = self.battle()
        words = lambda: "".join(c[0] if c else " " for row in view.infop.grid for c in row)
        self.assertTrue(view.infop.visible)
        self.assertIn(battlehud.TIPS[0][0], words())
        view.infop.show("Bash", "Hits hard.")
        self.assertIn("Hits hard.", words())
        view.infop.show()
        self.assertTrue(view.infop.visible)
        self.assertIn(battlehud.TIPS[0][0], words())
        view.close()

    def test_speed_bar_shows_the_round_early_and_the_boost_drains_it(self):
        view = self.battle()
        b = view.b
        need = b.clest.speed_threshold
        b.speed_leader = lambda: (b.clest, need * .75)
        view.playout_wait = Mock()
        turnflow.speed_push(view)
        self.assertEqual(b.speed_counter, 0)                # only the picture moved
        self.assertEqual(battlehud.speed_state(view), (b.clest, need*.75, need))
        b.advance_speed()                                   # now it is real, not counted twice
        self.assertEqual(battlehud.speed_state(view), (b.clest, need*.75, need))
        turnflow.speed_push(view)
        b.advance_speed()
        self.assertIs(b.extra, b.clest)
        self.assertEqual(battlehud.speed_state(view)[1], need*1.5)
        seen = []

        def wait(seconds):
            card, bar = next(l.art for l in self.screen.layers
                             if isinstance(l.art, list) and l.art[0]["kind"] == "swoop")
            seen.append(bar["drain"])
            self.window._stale = True
            self.window.frame()
        view.playout_wait = wait
        b.announce_extra(b.extra)
        self.assertEqual((seen[0], seen[-1]), (0, 1))
        b.extra = None
        self.assertEqual(battlehud.speed_state(view)[1], b.speed_counter)
        self.assertEqual(b.speed_counter, need*.5)          # the spillover stays
        self.assertEqual(view.speed_bar.art[0]["value"], .5)
        view.close()

    def test_speed_wave_starts_at_the_left_and_again_for_spillover(self):
        at = self.window.painter.speed_at
        self.assertEqual(at([.5, .8, 10], 10), (.5, 0))     # it runs over what is there
        shown, head = at([.5, .8, 10], 10.3)
        self.assertTrue(.5 < shown == head < .8)
        self.assertEqual(at([.5, .8, 10], 11), (.8, None))
        self.assertEqual(at([1, 1.4, 10], 10), (1, 1))      # the spillover's own left
        shown, head = at([1.4, .4, 10], 10.1)               # going down there is no wave
        self.assertTrue(.4 < shown < 1.4 and head is None)

    def main(self):
        g = game.Game(seed=5)
        gs = game.GameScreen(self.screen, g)
        gs.features = None
        gs.refresh()
        return g, gs

    @staticmethod
    def words(panel):
        return ["".join(cell[0] if cell else " " for cell in row) for row in panel.grid]

    def test_main_screen_panels_do_not_overlap(self):
        for size in ((1280, 800), (1200, 800), (1920, 1080)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()
            self.screen.layers.clear()
            g, gs = self.main()
            menu = tui.Panel(self.screen, 0, 0, 1, 1, layout=gs.action_layout(14))
            menu.apply_layout(*self.screen.size())
            seen = {}
            for p in (menu, *gs.members, gs.patch, gs.info, gs.quests):
                for x in range(p.x, p.x + p.w):
                    for y in range(p.y, p.y + p.h):
                        self.assertNotIn((x, y), seen, (size, p.title, seen.get((x, y))))
                        seen[x, y] = p.title
            fx, fy, fw, fh = gs._cols(*self.screen.size())["frame"]
            self.assertTrue(all(fx < x < fx + fw - 1 and fy < y < fy + fh - 1 for x, y in seen))

    def test_main_screen_writes_the_time_on_the_picture(self):
        g, gs = self.main()
        self.assertIn("Lush Expanse · ", gs.patch.title)
        self.assertIn(g.time_text(), self.words(gs.header)[-1])
        scene = gs.header.art[0]                 # the scenery of the patch, as on the map
        self.assertEqual(scene["patch"], g.world.area.patch(g.world.x, g.world.y).kind)
        g.clock.set(18 * 3600)
        self.assertTrue(any(tick(0) for tick in gs.header._tickers))
        self.assertEqual(gs.header.art[0]["look"], "dusk")
        self.assertIn("Dusk", self.words(gs.header)[-1])
        self.assertIsNone(gs.info.footer)
        self.assertIn("Main", "".join(self.words(gs.quests)))

    def test_the_main_menu_has_a_button_for_everything(self):
        g, gs = self.main()
        roles = lambda: [o.role for o in gs.menu_options()]
        usual = ["Clest", "Pine", "Explore", "Hunt", "Travel", "Camp", "Map", "Bag", "Journal", "Settings"]
        self.assertEqual(roles(), usual)
        waits = tui.Option("Talk to Nan", lambda: None)
        waits.fade = True
        listed = game.GameScreen.menu_options
        with patch.object(game.GameScreen, "menu_options", lambda s: [waits, tui.Separator()] + listed(s)):
            g, gs = self.main()
            self.assertEqual(roles(), ["Talk to Nan"] + usual)
            for size in ((1280, 800), (1200, 800), (1920, 1080)):
                self.window.display = pygame.display.set_mode(size)
                self.window.fit()
                cols, rows = self.screen.size()
                front = gs.home.items(cols, rows)[1]
                boxes = [tile["box"] for tile in front["tiles"]] + [front["quest"]["box"], front["explored"]["box"]]
                for i, (x, y, w, h) in enumerate(boxes):
                    self.assertTrue(x >= 0 and y >= 0 and x+w <= cols and y+h <= rows, size)
                    for x2, y2, w2, h2 in boxes[:i]:
                        self.assertTrue(x+w <= x2 or x2+w2 <= x or y+h <= y2 or y2+h2 <= y, size)
                self.window.frame()

    def press(self, gs, *keys):
        """The main menu with these keys pressed in it."""
        menu = gs.action_menu(gs.menu_options(), 0)
        for key in keys:
            self.window.keys.put(key)
        return menu, menu.run()

    def test_arrows_go_over_the_buttons_and_around(self):
        g, gs = self.main()
        menu, result = self.press(gs, "esc")
        self.assertEqual((menu.selected.role, result), ("Explore", -1))
        for keys, role in ((("right",), "Hunt"), (("down", "down", "left"), "Map"), (("down", "down"), "Clest"),
                           (("up",), "Journal"), (("right", "right"), "Journal")):
            self.assertEqual(self.press(gs, *keys, "esc")[0].selected.role, role)

    def test_explore_opens_the_cards(self):
        from testcontent import explorehud
        g, gs = self.main()
        with patch.object(game.GameScreen, "allowed", lambda *a: True), \
                patch.object(explorehud, "run", Mock(return_value=None)) as opened:
            self.press(gs, "enter", "esc")
            g.world.here.explored = 1                # nothing left to explore: there are still cards
            self.press(gs, "enter", "esc")
        self.assertEqual(opened.call_count, 2)

    def test_screens_cover_the_main_menu_and_give_it_back(self):
        g, gs = self.main()
        home, seen = gs.home, []
        look = lambda *a, **k: seen.append((home.shown, gs.info.visible, gs.quests.visible))
        self.assertEqual((home.shown, gs.info.visible, gs.patch.visible), (True, False, False))
        with patch.object(tui.TabbedMenu, "run", look):
            gs.inventory()
        with patch.object(combat.BattleScreen, "run", lambda s: look() or "run"):
            gs.fight("Grass Sprite")
        self.assertEqual(seen, [(False, True, True), (False, True, False)])
        self.assertEqual((home.shown, gs.info.visible, gs.bg.visible, gs.fighting), (True, False, False, False))
        g.city = "The City"
        gs.refresh()
        self.assertFalse(home.shown)

    def test_only_esc_on_the_main_menu_asks_to_quit(self):
        g, gs = self.main()
        for i, option in enumerate(gs.menu_options()):
            found = gs.menu_options()
            found[i].enabled, found[i].fn = True, lambda: -1      # (a screen left after a change)
            menu = gs.action_menu(found, 0)
            menu.index = i
            self.window.keys.put("enter")
            self.assertEqual(menu.run(), game.REBUILD, option.role)

    def test_nothing_is_drawn_under_the_main_menu(self):
        g, gs = self.main()
        scene = art.Scene(self.screen)
        self.assertEqual([item["kind"] for _, items in scene.hosts for item in items], ["scene", "front"])

    def test_the_tour_after_the_bet_points_at_the_new_places(self):
        g, gs = self.main()
        shown = []
        with patch.object(tui, "focuser", lambda spot, title, text: shown.append((title, spot.x, spot.y, spot.w))):
            gs.patch_tour()
        self.assertEqual([title for title, *_ in shown], ["Exploration", "Resources and enemies"])
        self.assertTrue(all(w > 20 for *_, w in shown))

    def test_quests_make_room_for_long_info(self):
        g, gs = self.main()
        tall = gs.info.h
        gs.info.show("Short.", "One line.")
        self.assertEqual(gs.info.h, tall)
        gs.info.show("Long.", "\n".join(f"line {i}" for i in range(24)))
        self.assertGreater(gs.info.h, tall)
        self.assertEqual(gs.info.y + gs.info.h, gs.quests.y)
        self.assertIn("line 23", "".join(self.words(gs.info)))
        gs.info.show("Short.", "One line.")
        self.assertEqual(gs.info.h, tall)

    def test_every_kind_of_patch_draws(self):
        g, gs = self.main()
        kinds = set()
        for x, y in g.world.area.cells():
            patch = g.world.area.patch(x, y)
            patch.seen, patch.explored = True, 1
            g.world.x, g.world.y = x, y
            kinds.add((patch.kind, bool(patch.lotus)))
            for lit in (0, 3600):
                g.camps[g.spot] = g.clock.now() + lit
                gs.refresh()
                self.window.frame()
        self.assertGreater(len(kinds), 2)

    def test_clouds_pass_behind_the_hills(self):
        painter = self.window.painter
        back, stars, mist, clouds, hills = painter._field(art.FIELDS["day"], (500, 180), 100, 0)
        self.assertEqual(hills.get_at((250, 99)).a, 255)
        self.assertEqual(hills.get_at((250, 0)).a, 0)
        self.assertEqual(hills.get_at((250, 99))[:3], back.get_at((250, 99))[:3])

    def camp(self, *keys, wood=3):
        """The camp menu with these keys pressed in it: (game, screen, menu)."""
        g, gs = self.main()
        g.camps[g.spot] = g.clock.now() + 3600 * 5
        if wood:
            g.bag.add("Wood", wood)
        g.save_now = Mock()
        made = []
        real = camphud.CampMenu

        def keep(*args):
            made.append(real(*args))
            return made[-1]
        for key in keys:
            self.window.keys.put(key)
        with patch.object(camphud, "CampMenu", keep):
            gs.camp()
        return g, gs, made[0]

    def test_camp_is_a_scene_with_a_card_for_each_option(self):
        for size in ((1280, 800), (1200, 800), (1920, 1080)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()
            self.screen.layers.clear()
            g, gs, menu = self.camp("right", "right", "esc")
            self.assertEqual([o.label for o in menu.options], ["Cook", "Craft", "Rest", "Extend Fire"])
            seen = set()
            for p in (menu.scene, *menu.cards):
                cells = {(x, y) for x in range(p.x, p.x + p.w) for y in range(p.y, p.y + p.h)}
                self.assertFalse(cells & seen, size)
                seen |= cells
                self.assertTrue(menu.x < p.x and p.x + p.w < menu.x + menu.w
                                and menu.y < p.y and p.y + p.h < menu.y + menu.h, size)
            for option, card in zip(menu.options, menu.cards):
                self.assertIn(option.label, self.words(card)[-2])
                self.assertIsNotNone(status_icons.picture_file(card.art[1]["picture"]), option.label)
            self.assertEqual(gs.hud["camp_choice"], 2)       # opens there next time
            for layer in (menu, menu.scene, *menu.cards):
                self.assertNotIn(layer, self.screen.layers)
            self.assertNotIn("place_center", vars(gs))

    def test_camp_shows_the_patch_it_is_on(self):
        from window import arena
        g, gs, menu = self.camp("esc")
        now = 10.0
        for kind in arena.ARENAS:
            g.world.here.kind = kind
            menu.draw_scene(menu.scene)
            back = menu.scene.art[0]
            self.assertEqual((back["kind"], back["patch"]), ("arena", kind))
            feet = menu.scene.art[2]["y"] + 8
            self.assertLessEqual(back["horizon"], feet - 2)      # ground behind their feet
        area = pygame.Rect(0, 0, 880, 540)
        frame = pygame.Surface(area.size)
        self.window.painter.arena(frame, area, back, now, .02)
        lit = frame.copy()
        self.window.painter.arena(frame, area, {k: v for k, v in back.items() if k != "fire"}, now, .02)
        x, y = int(back["fire"][0]*10), int(back["fire"][1]*20)
        self.assertGreater(lit.get_at((x, y))[0], frame.get_at((x, y))[0])
        self.assertEqual(lit.get_at((x, 40)), frame.get_at((x, 40)))
        g.world.here.kind = "nowhere"                            # one nobody has drawn yet
        menu.draw_scene(menu.scene)
        self.assertEqual(menu.scene.art[0]["kind"], "field")

    def test_the_campfire_is_the_ring_of_stones(self):
        g, gs, menu = self.camp("esc")
        frames = gs.camp_frames()
        self.assertEqual(len(frames), campfire.FRAMES)
        self.assertTrue(any(menu.scene.art[1]["cells"] is f for f in frames))
        self.assertEqual({(len(f), len(f[0])) for f in frames}, {(campfire.HEIGHT // 2, campfire.WIDTH)})
        for t in range(campfire.FRAMES):                     # the stones stay put, the flames move
            self.assertEqual(campfire.frame(t)[12:], campfire.frame(0)[12:])
        self.assertNotEqual(campfire.frame(0), campfire.frame(4))

    def test_camp_shows_the_hour_and_locks_what_is_not_there_yet(self):
        g, gs, menu = self.camp("right", "enter", "esc")     # Craft: not yet
        self.assertTrue(menu.cards[1].art[1]["off"])
        g.clock.set(g.clock.now() + (18 * 3600 - g.clock.now()) % 86400)
        self.assertTrue(menu.tick(0))
        self.assertEqual(menu.scene.art[0]["look"], "dusk")
        self.assertIn("Dusk", self.words(menu.scene)[0])

    def test_camp_stays_after_each_thing_done_there(self):
        with patch.object(game.GameScreen, "rest", autospec=True) as rest, \
                patch.object(game.Game, "crafting_unlocked", return_value=True):
            rest.side_effect = lambda gs: gs.game.spend(180) and game.REBUILD
            # Cook, Esc; Craft, Esc; Rest; Extend Fire, Esc; Extend Fire with 2; Esc
            g, gs, menu = self.camp("enter", "esc", "right", "enter", "esc", "right", "enter",
                                    "right", "enter", "esc",
                                    "enter", "up", "enter", "enter", "enter", "esc")
        self.assertEqual(rest.call_count, 1)
        self.assertEqual(menu.index, 3)
        self.assertEqual(g.bag.count("Wood"), 1)
        self.assertIn("6h 00m", menu.options[3].desc)
        self.assertFalse(self.window.key_ready())            # it took every key

    def test_camp_closes_when_the_fire_dies_or_the_story_goes_on(self):
        from testcontent import fatten
        with patch.object(game.GameScreen, "rest", autospec=True) as rest:
            rest.side_effect = lambda gs: gs.game.spend(6 * 60)
            g, gs, menu = self.camp("right", "right", "enter")
            self.assertFalse(g.camped)
            rest.side_effect = None
            with patch.object(fatten, "story_waits", return_value=True):
                self.camp("right", "right", "enter")

    def test_story_waits_for_a_finished_step(self):
        from testcontent import fatten
        g, gs = self.main()
        g.quests.start("opening", g)
        self.assertFalse(fatten.story_waits(gs))
        g.bag.add("Wood", 20)
        self.assertTrue(fatten.story_waits(gs))

    def travel_map(self, g, gs):
        return isomap.travel(gs, worldmap.MapPanel(
            self.screen, g.world, info=gs.info, bounds=lambda c, r: gs._cols(c, r)["map"],
            describe=lambda area, x, y: game.describe_patch(g, area, x, y, styled=True)))

    def test_e_shows_how_much_is_explored(self):
        g, gs = self.main()
        panel = self.travel_map(g, gs)
        painter = self.window.painter
        area = pygame.Rect(0, 0, 880, 740)

        def written():
            words = Mock(side_effect=painter.words)
            with patch.object(painter, "words", words):
                painter.land(pygame.Surface(area.size), area, panel.art[0], 10.0, .02)
            return {call.args[0] for call in words.call_args_list}
        g.world.here.explored = .37
        for keys, on in ((("e", "esc"), True), (("esc",), True), (("e", "esc"), False)):
            panel = self.travel_map(g, gs)                   # it stays as it was left
            for key in keys:
                self.window.keys.put(key)
            panel.run()
            panel = self.travel_map(g, gs)
            self.assertEqual(panel.art[0]["percent"], on)
            self.assertEqual("37%" in written(), on)

    def test_travel_shows_the_first_area_as_a_tilted_land(self):
        for size in ((1280, 800), (1200, 800), (1920, 1080)):
            self.window.display = pygame.display.set_mode(size)
            self.window.fit()
            self.screen.layers.clear()
            g, gs = self.main()
            world, area = g.world, g.world.area
            kinds = set()
            panel = self.travel_map(g, gs)
            for x, y in area.cells():
                world.x, world.y = x, y
                area.reveal(x, y)
                panel.pick = None
                panel.draw_map()
                item = panel.art[0]
                kinds.add(item["cells"][item["at"]][0])
                self.assertEqual(set(item["cells"]), {c for c in area.cells() if area.patch(*c).seen})
                self.assertEqual(set(item["keys"]), {s for s in worldmap.SIDES if world.neighbor(s)})
                panel.choose(item["keys"][0])
                panel.draw_map()
                kind, value = panel.target()
                item = panel.art[0]
                self.assertTrue(item["picked"] == value if kind == "patch" else any(way[5] for way in item["exits"]))
                self.assertFalse(any(row.strip("│▲▼ ") for row in self.words(panel)[1:-1]))    # only the picture
                self.screen.render()
                self.window.frame()
            self.assertEqual(kinds, {"grass", "meadow", "trees", "pond", "dirt"})
            panel.close()

    def test_a_picked_patch_shows_its_scenery_in_the_info_panel(self):
        g, gs = self.main()
        panel = self.travel_map(g, gs)
        panel.choose(panel.art[0]["keys"][0])
        panel.draw_map()
        x, y = panel.target()[1]
        self.assertEqual(gs.info.art[0]["patch"], g.world.area.patch(x, y).kind)
        rows = self.words(gs.info)
        self.assertFalse(any(row.strip("│▲▼ ") for row in rows[1:1 + isomap.PREVIEW_H]))
        self.screen.render()
        self.window.frame()
        panel.close()
        gs.info.show("Something else")
        self.assertIsNone(gs.info.art)
        self.assertEqual(gs.info.headroom, 0)

    def test_clest_faces_the_way_she_walks(self):
        g, gs = self.main()
        area, world = g.world.area, g.world
        for cell in area.cells():
            area.patch(*cell).seen = True
        world.x, world.y = next((x, y) for x, y in area.cells()
                                if area.inside(x+1, y) and area.inside(x+1, y+1))
        panel = self.travel_map(g, gs)
        turned = []
        for dx, dy in ((0, 0), (1, 0), (0, 1), (0, -1), (-1, 0)):
            world.x, world.y = world.x + dx, world.y + dy
            panel.draw_map()
            self.screen.render()
            self.window.frame()
            turned.append(bool(self.window.painter.lands.facing.get("left")))
        self.assertEqual(turned, [False, False, True, False, True])
        panel.close()

    def hop(self, keys=(), start=0, stop=1):
        """Travel to a neighbor: (panel, Clest's spots on the way)."""
        g, gs = self.main()
        panel = self.travel_map(g, gs)
        self.assertTrue(panel.choose(next(s for s in worldmap.SIDES if (g.world.neighbor(s) or [0])[0] == "patch")))
        panel.draw_map()
        lands, spots = None, []

        def on_the_way(seconds):
            nonlocal lands
            self.assertAlmostEqual(seconds, .4*(stop-start))
            begin = panel.going["since"]
            for i in range(11):
                self.window.frame(begin + seconds*i/10)
                state = self.window.painter.state
                spots.append(tuple(state["land hero", g.world.area.name, axis] for axis in "xy"))
            for key in keys:
                self.window.keys.put(key)
        with patch.object(isomap, "time", Mock(monotonic=time.monotonic, sleep=on_the_way)):
            self.assertTrue(isomap.hop(panel, start, stop, .4, 20))
        return g, panel, spots

    def test_clest_hops_to_the_next_patch_while_the_time_passes(self):
        g, panel, spots = self.hop()
        self.assertEqual(spots[0], (g.world.x, g.world.y))
        self.assertAlmostEqual(sum(abs(a-b) for a, b in zip(spots[-1], panel.target()[1])), 0)
        self.assertEqual(len(set(spots)), 11)

    def test_a_fight_on_the_way_leaves_clest_where_it_happened(self):
        g, panel, spots = self.hop(stop=.4)
        panel.draw_map()
        self.assertEqual(panel.art[0]["hop"], panel.going)
        self.assertAlmostEqual(sum(abs(a-b) for a, b in zip(spots[-1], (g.world.x, g.world.y))), .4)
        g.world.move(panel.pick)
        panel.draw_map()
        self.assertNotIn("hop", panel.art[0])

    def test_the_next_direction_can_be_picked_during_the_hop(self):
        _, panel, _ = self.hop(["enter", "right", "enter"])      # a held enter doesn't close the map
        self.assertTrue(self.window.keys.empty())
        isomap.next_keys(panel)
        self.assertEqual([self.window.keys.get() for _ in range(2)], ["right", "enter"])
        self.assertTrue(self.window.keys.empty())

    def test_every_patch_type_has_its_own_scenery_at_every_hour(self):
        from window import land
        for look in land.TINT:
            pictures = set()
            for kind in land.SCENERY:
                field = {**art.FIELDS[look], **art.FIELDS[look].get("bright", {})}
                s = land.scenery(kind, look, field["sky"], None, 170, 140)
                pictures.add(pygame.image.tobytes(s, "RGB"))
            self.assertEqual(len(pictures), len(land.SCENERY))
        import city
        kinds = {kind for rule in game.RULES.values() for kind in (*rule.patches, *(rule.requires or ()))}
        for kind in (kinds | set(city.COLORS)) - set(city.OPEN_GROUND):
            self.assertTrue(land.knows(kind), kind)

    def test_the_map_is_tilted_everywhere(self):
        """The world, every area and every city, with everything revealed."""
        g, gs = self.main()
        seen = []

        def look(view):
            view.gs = gs
            view.toggle_reveal()
            for name in view.known():
                view.mode = "world"
                view.focus(name)
                view.draw_view()
                self.assertEqual(view.art[0]["kind"], "world")
                self.assertEqual(view.art[0]["selected"], name)
                self.assertIn(name, gs.info.summary)
                self.screen.render()
                self.window._stale = True
                self.assertTrue(self.window.frame())
                view.zoom(name)
                view.draw_view()
                self.assertEqual(view.art[0]["kind"], "land" if name in g.world.areas else "town")
                if name in g.world.areas:
                    self.assertEqual(gs.info.art[0]["patch"], view.area.patch(view.cx, view.cy).kind)
                self.screen.render()
                self.window._stale = True
                self.assertTrue(self.window.frame())
                seen.append(name)
            view.close()
        with patch.object(gs, "run_map", look):
            gs.look_map()
        self.assertEqual(len(seen), len(g.world.areas) + 4)

    def test_world_arrows_go_where_they_point_on_the_screen(self):
        g, gs = self.main()

        def look(view):
            view.toggle_reveal()
            spot = {name: isomap.on_screen(view, name) for name in view.known()}
            for name in spot:
                view.sel = name
                for side, (dx, dy) in worldmap.SIDES.items():
                    to = view.pick_area(dx, dy)
                    if to:
                        self.assertGreater((spot[to][0]-spot[name][0])*dx + (spot[to][1]-spot[name][1])*dy, 0)
            view.close()
        with patch.object(gs, "run_map", look):
            gs.look_map()

    def visit(self, name, keys, **kw):
        """Walk around in a city; the art of its map before each key."""
        import city
        from testcontent import world
        g = game.Game(seed=5)
        g.city = name
        self.addCleanup(world.use_city, "The City")
        g.city_pos = kw.pop("pos", None) or world.city_spec(name)["gate"]
        g.clock.set(kw.pop("hour", 12)*3600)
        seen, todo = [], iter(keys)

        def read():
            self.window._stale = True
            self.assertTrue(self.window.frame())
            for layer in self.screen.layers:
                seen.extend(item for item in getattr(layer, "art", None) or () if item["kind"] == "town")
            return next(todo)
        with patch.object(tui, "read_key", side_effect=read), patch.object(tui, "sfx"), \
                patch.object(city, "shop_screen") as shop:
            city.run(self.screen, g, **kw)
        return g, seen, shop

    def test_every_service_of_every_city_has_a_building(self):
        from testcontent import world
        from window import buildings
        for name in ("The City", *world.NEW_CITIES):
            for keys in world.city_spec(name)["layout"].values():
                for key in keys:
                    self.assertIn(key, buildings.BUILDINGS)

    def test_cities_are_drawn_at_every_hour(self):
        from testcontent import world
        for name in ("The City", *world.NEW_CITIES):
            for hour, look in ((5, "dawn"), (12, "day"), (18, "dusk"), (22, "night")):
                _, seen, _ = self.visit(name, ["esc"], hour=hour)
                self.assertEqual((seen[0]["city"], seen[0]["look"]), (name, look))

    def test_walking_in_a_city_keeps_its_rules(self):
        """The same minutes, spot and shop as in the terminal."""
        import city
        ends = []
        from testcontent import world
        world.use_city("The City")           # (two places on a patch still work)
        shared = patch.dict(city.LAYOUT, {(3, 0): ["weaponsmith", "armorsmith"]})
        shared.start()
        self.addCleanup(shared.stop)
        for backend in (self.window, None):
            tui.core.backend = backend
            if backend:
                g, seen, shop = self.visit("The City", ["enter", "right", "enter", "esc", "esc"], pos=(3, 0))
                self.assertEqual(seen[1]["choice"], "weaponsmith")
                self.assertEqual(len(seen[1]["signs"]), 2)
            else:
                import io
                g = game.Game(seed=5)
                g.city, g.city_pos = "The City", (3, 0)
                world.use_city("The City")
                g.clock.set(12*3600)
                scr = tui.Screen(out=io.StringIO())
                scr.size = Mock(return_value=(120, 40))
                with patch.object(tui, "read_key", side_effect=["enter", "right", "enter", "esc", "esc"]), \
                        patch.object(city, "shop_screen") as shop:
                    city.run(scr, g)
            ends.append((g.clock.now(), tuple(g.city_pos), [c.args[2] for c in shop.call_args_list]))
        self.assertEqual(ends[0], ends[1])

    def test_walking_in_a_city_opens_no_panel(self):
        """The time goes by in the strip; the city stays lit and in view."""
        ways = []
        real = cityhud.CityLook.step

        def step(look, way, k):
            real(look, way, k)
            ways.append((k, len(self.screen.layers)))
        with patch.object(tui, "wait") as wait, patch.object(cityhud.CityLook, "step", step):
            g, seen, shop = self.visit("The City", ["left", "enter", "esc", "esc"])
        wait.assert_not_called()
        self.assertEqual(ways[-1][0], 1)
        self.assertEqual(len({layers for _, layers in ways}), 1)
        self.assertGreater(len(ways), 5)

    def test_clest_walks_through_the_streets(self):
        import city
        from testcontent import worldfit
        spec, orient = worldfit.city_view("The City", "east")
        area = city.CityArea(spec=spec)
        g = game.Game(seed=5)
        panel, info = tui.Panel(self.screen, 0, 0, 60, 30), tui.InfoPanel(self.screen, 60, 0, 30, 30)
        look = cityhud.CityLook(g, area, panel, info, spec["layout"], orient)
        for goal in city.LAYOUT:
            way = look.path(city.GATE, goal)
            g.city_pos = city.GATE
            self.assertEqual(len(way) - 1, city.steps_to(g, goal))
            self.assertEqual((way[0], way[-1]), (orient(city.GATE), orient(goal)))
            for a, b in zip(way, way[1:]):
                self.assertEqual(abs(a[0]-b[0]) + abs(a[1]-b[1]), 1)

    def test_the_terminal_gets_no_art(self):
        tui.core.backend = None
        self.screen = tui.Screen(out=Mock())
        self.screen.size = Mock(return_value=(128, 40))
        view = self.battle()
        view.draw()
        self.assertIsNone(view.stage.art)
        view.close()


if __name__ == "__main__":
    unittest.main()
