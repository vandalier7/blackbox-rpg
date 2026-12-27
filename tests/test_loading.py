"""Pictures made ahead of time and the fade to another place (needs pygame)."""
import copy
import os
import time
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
try:
    import pygame
    from window import app
    from window.loading import Loader, Shelf
except ImportError:
    pygame = None

import city
import game
import tui
import worldmap
from tui import core
from testcontent import ahead, cityhud, isomap, world, worldfit, worldview


class SlowLoader:
    """Its pictures are ready when the test says so."""
    is_ready = False

    def __init__(self):
        self.asked = []

    def prepare(self, who, items):
        self.asked = items

    def ready(self, scene):
        return self.is_ready

    def close(self):
        pass


@unittest.skipIf(pygame is None, "pygame is not installed")
class LoadingTests(unittest.TestCase):
    def setUp(self):
        self.window = app.Window((1280, 800))
        tui.core.backend = self.window
        self.addCleanup(setattr, tui.core, "backend", None)
        self.screen = tui.Screen()
        self.game = game.Game(seed=5)

    def main(self):
        gs = game.GameScreen(self.screen, self.game)
        gs.features = None
        return gs

    def travel(self, gs):
        return isomap.travel(gs, worldmap.MapPanel(
            self.screen, self.game.world, info=gs.info, bounds=lambda c, r: gs._cols(c, r)["map"],
            describe=lambda area, x, y: game.describe_patch(self.game, area, x, y, styled=True)))

    def signs(self, items):
        self.window.painter.open()
        return [self.window.painter.sign(item, size) for item, size in items]

    def shown(self, panel):
        return self.signs([(panel.art[0], (panel.iw, panel.ih))])[0]

    # ---- the fade
    def light(self):
        """How much brighter than the empty window it is."""
        return sum(pygame.transform.average_color(self.window.display)[:3]) - sum(app.PAPER)

    def test_a_new_place_fades_out_waits_for_its_pictures_and_fades_in(self):
        loader = self.window.loader = SlowLoader()
        loader.is_ready = True
        gs = self.main()
        self.screen.render()
        now = time.monotonic()
        self.window.frame(now)
        bright = self.light()
        old = self.window.shown
        self.window.new_place()
        start = self.window.change["at"]
        loader.is_ready = False
        gs.refresh()
        self.screen.render()
        self.window.frame(start + .25)
        self.assertIs(self.window.shown, old)            # the old place, half as bright
        self.assertTrue(bright*.3 < self.light() < bright*.7)
        self.window.frame(start + app.FADE)
        self.window.key_ready()                          # the game waits for a key there
        self.window.frame(start + 1)
        first = pygame.image.tobytes(self.window.display, "RGB")
        self.window.frame(start + 1.25)
        self.assertNotEqual(first, pygame.image.tobytes(self.window.display, "RGB"))     # the sign moves
        self.assertIs(self.window.shown, old)
        loader.is_ready = True
        self.window.frame(start + 1.3)
        self.assertIsNot(self.window.shown, old)
        self.window.frame(start + 1.4)
        self.window.frame(start + 1.4 + app.FADE/2)
        self.assertTrue(bright*.3 < self.light() < bright*.7)
        self.window.frame(start + 1.4 + app.FADE)
        self.assertIsNone(self.window.change)
        self.assertAlmostEqual(self.light(), bright, delta=3)

    def test_keys_during_a_fade_do_nothing(self):
        self.window.loader = SlowLoader()
        self.window.keys.put("enter")
        self.window.new_place()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r", mod=0))
        self.window.events()
        self.assertFalse(self.window.key_ready())
        self.window.change = None
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r", mod=0))
        self.window.events()
        self.assertTrue(self.window.key_ready())

    def test_a_picture_that_never_comes_does_not_stop_the_game(self):
        self.window.loader = SlowLoader()
        self.main()
        self.screen.render()
        now = time.monotonic()
        self.window.frame(now)
        self.assertIsNone(self.window.shown)
        self.window.frame(now + app.PATIENCE + .1)
        self.assertIsNotNone(self.window.shown)

    def test_nothing_half_built_is_shown_while_a_save_loads(self):
        loader = self.window.loader = SlowLoader()
        loader.is_ready = True
        self.window.painter.open()
        self.window.start_dark()                         # the window opens on the lotus
        start = self.window.change["at"]
        self.main()                                      # panels, but no menu to use yet
        self.screen.render()
        self.window.frame(start + app.PATIENCE + 1)
        self.assertIsNone(self.window.shown)
        self.window.key_ready()                          # now the game waits for a key
        self.window.frame(start + app.PATIENCE + 1.1)
        self.assertIsNotNone(self.window.shown)

    def test_continue_goes_dark_before_the_save_is_read(self):
        import saving
        order, saved = [], Mock()
        from testcontent import slotmenu

        def pick(menu, buttons, at=None):
            menu.cards = [slotmenu.card(1)]
            return 1
        with patch.object(slotmenu, "card", return_value={"slot": 1, "state": "empty"}), \
                patch.object(slotmenu.SlotMenu, "pick", autospec=True, side_effect=pick), \
                patch.object(game, "_start_choice", return_value="go"), \
                patch.object(game.os.path, "exists", return_value=True), \
                patch.object(game.os.path, "getmtime", return_value=0), \
                patch.object(saving, "exists", return_value=True), \
                patch.object(saving, "select_slot"), \
                patch.object(saving, "load", side_effect=lambda: order.append("load") or saved), \
                patch.object(tui.core, "new_place", side_effect=lambda **kw: order.append(kw)):
            self.assertIs(game.start_menu(self.screen), saved)
        self.assertEqual(order, [{"loading": True}, "load"])
        self.assertIs(saved.just_loaded, True)           # (a save at their Lotus opens inside)

    def test_no_fade_without_the_window_or_its_loader(self):
        self.window.new_place()
        self.assertIsNone(self.window.change)
        tui.core.backend = None
        tui.core.new_place()

    # ---- when something goes wrong
    def test_a_glow_that_slips_through_is_drawn(self):
        cells = [[(" ", (None, None, False))] * self.window.cols for _ in range(self.window.rows)]
        cells[2][2] = ("━", (tui.glow("yellow"), None, False))
        self.window.present(self.screen, cells)
        self.assertTrue(self.window.frame())
        self.assertEqual(core._dim_color(tui.glow("#ffffff")), core._dim_color("#ffffff"))

    def test_an_error_while_drawing_ends_the_game_before_the_window_is_gone(self):
        ended = []

        def play():
            try:
                tui.core.backend.present(self.screen, [])
                tui.read_key()
            finally:
                ended.append(tui.core.backend)
        with patch.object(app.Window, "frame", side_effect=ValueError("broken")):
            with self.assertRaisesRegex(ValueError, "broken"):
                app.run(play, (1280, 800))
        self.assertIsInstance(ended[0], app.Window)      # it never drew in the terminal
        self.assertIsNone(tui.core.backend)

    # ---- what is made ahead
    def test_the_loader_makes_what_was_asked_and_drops_the_rest(self):
        painter = self.window.painter
        loader = Loader(painter)
        self.addCleanup(loader.close)
        item = {"kind": "scene", "patch": "grass", "look": "day"}
        loader.prepare("place", [(dict(item, patch=kind), (40, 10)) for kind in ("trees", "dirt", "pond")])
        loader.prepare("place", [(item, (40, 10))])
        sign, end = painter.sign(item, (40, 10)), time.monotonic() + 5
        while not loader.done.get(sign) and time.monotonic() < end:
            time.sleep(.01)
        self.assertTrue(loader.done.get(sign))
        self.assertLessEqual(len(loader.done), 2)

    def test_shelves_drop_the_oldest(self):
        shelf = Shelf(2)
        shelf.put("a", 1), shelf.put("b", 2)
        shelf.get("a")
        shelf.put("c", 3)
        self.assertEqual([shelf.get(k) for k in "abc"], [1, None, 3])

    def test_the_exit_you_stand_at_is_made_ahead_and_nothing_else_changes(self):
        loader = self.window.loader = SlowLoader()
        g, w = self.game, self.game.world
        worldfit.generate_all(w)
        gs = self.main()
        (w.x, w.y, _), to = next(spot for spot in w.area.exits.items() if spot[1] in w.rules)
        w.area.reveal(w.x, w.y)
        panel = self.travel(gs)
        dice, before = g.rng.getstate(), copy.deepcopy((w.config(), w.progress()))
        ahead.main_screen(gs)
        asked = self.signs(loader.asked)
        self.assertEqual((g.rng.getstate(), (w.config(), w.progress())), (dice, before))
        self.assertIn(self.shown(panel), asked)
        w.change_area(to)
        panel.draw_map()
        self.assertIn(self.shown(panel), asked)
        panel.close()

    def test_an_area_nobody_has_been_to_stays_unbuilt(self):
        loader = self.window.loader = SlowLoader()
        w = self.game.world
        gs = self.main()
        (w.x, w.y, _), to = next(spot for spot in w.area.exits.items() if spot[1] in w.rules)
        self.assertNotIn(to, w.areas)
        self.travel(gs).close()
        self.assertNotIn(to, w.areas)
        self.assertIn(to, [item.get("area") for item, _ in loader.asked])

    def test_the_city_you_stand_before_is_made_ahead(self):
        loader = self.window.loader = SlowLoader()
        g, w = self.game, self.game.world
        self.addCleanup(world.use_city, "The City")
        gs = self.main()
        (w.x, w.y, _), name = next(spot for spot in w.area.exits.items() if spot[1] not in w.rules)
        self.travel(gs).close()
        asked = self.signs(loader.asked)
        g.enter_city(name)
        side = next(side for (_, _, side), to in w.area.exits.items() if to == name)
        spec, orient = worldfit.city_view(name, worldfit.OPPOSITE[side])
        area = city.CityArea(spec=spec)
        panel = city._MapPanel(self.screen, area, g, view_spec=spec, orient=orient,
                               layout=lambda c, r: cityhud.geom(c, r)["map"])
        info = tui.InfoPanel(self.screen, 0, 0, 1, 1, title="Info", layout=lambda c, r: cityhud.geom(c, r)["info"])
        look = cityhud.CityLook(g, area, panel, info, spec["layout"], orient)
        look.draw()
        self.assertIn(self.shown(panel), asked)

    def test_every_patch_of_every_city_can_be_shown(self):
        """A patch without a service crashed the window (an empty list of places)."""
        self.window.painter.open()
        loader = self.window.loader = Loader(self.window.painter)
        self.addCleanup(loader.close)
        self.addCleanup(world.use_city, "The City")
        empty = 0
        for name in ("The City", *cityhud.BACKDROPS):
            world.use_city(name)
            spec, orient = worldfit.city_view(name, "west")
            area = city.CityArea(name, dict(spec, gate_to="Lush Expanse"))
            self.game.city, self.game.city_pos = name, world.city_spec(name)["gate"]
            panel = city._MapPanel(self.screen, area, self.game, view_spec=spec, orient=orient,
                                   layout=lambda c, r: cityhud.geom(c, r)["map"])
            info = tui.InfoPanel(self.screen, 0, 0, 1, 1, title="Info",
                                 layout=lambda c, r: cityhud.geom(c, r)["info"])
            look = cityhud.CityLook(self.game, area, panel, info, spec["layout"], orient)
            for cell in isomap.spots(area):
                panel.cursor = orient(cell)
                look.draw()
                empty += not info.art[0]["places"]
                for p in (panel, info):
                    hash(self.window.painter.sign(p.art[0], (p.iw, p.ih)))
                loader.ready(app.art.Scene(self.screen))
            info.close()
            panel.close()
        self.assertGreater(empty, 0)

    def test_a_picture_without_a_usable_sign_is_left_to_the_window(self):
        self.window.painter.open()
        loader = Loader(self.window.painter)
        self.addCleanup(loader.close)
        for bad in ({"kind": "scene", "patch": ["meadow"], "look": "day"}, {"kind": "land"}):
            self.assertTrue(loader.ready(Mock(hosts=[((0, 0, 40, 20), [bad])])))

    def test_zooming_into_the_picked_area_is_made_ahead(self):
        loader = self.window.loader = SlowLoader()
        g = self.game
        worldfit.generate_all(g.world)
        for area in g.world.areas.values():
            for cell in area.cells():
                area.patch(*cell).seen = True
        gs = self.main()
        view = worldview.WorldMap(self.screen, g, info=gs.info, bounds=lambda c, r: gs._cols(c, r)["map"],
                                  describe_patch=lambda area, x, y: game.describe_patch(g, area, x, y, styled=True),
                                  describe_area=lambda area: game.describe_area(g, area))
        view.gs = gs
        view.draw_view()
        for name in (view.sel, *view.cities()):
            view.focus(name)
            view.draw_view()
            asked = self.signs(loader.asked)
            to = isomap.toward(view, 0, 1) or isomap.toward(view, 0, -1)
            view.zoom(name)
            view.draw_view()
            self.assertIn(self.shown(view), asked, name)
            view.mode = "world"
            view.focus(to)
            view.draw_view()
            self.assertIn(self.shown(view), asked, to)
        view.close()

    def test_the_next_time_of_day_is_made_shortly_before_it_comes(self):
        g = self.game
        for hour, want in ((12, None), (15.5, "dusk"), (18, "night"), (21, None), (3, "dawn"), (5, "day")):
            g.clock.set(int((48 + hour) * 3600))
            self.assertEqual(ahead.look_soon(g), want, hour)


if __name__ == "__main__":
    unittest.main()
