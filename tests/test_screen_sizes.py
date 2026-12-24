"""Every big screen uses one of the three shared sizes (screen_sizes.py)."""
import io
import unittest
from unittest.mock import Mock, patch

import attributes
import city
import enchanting
import game
import help_screen
import lotus
import screen_sizes
import skillweb
import tui
from testcontent import fatten

SIZES = [(120, 40), (138, 44), (166, 42), (190, 50), (237, 63)]
CORNERS = "╔╗╚╝", "╭╮╰╯", "┏┓┗┛", "┌┐└┘"


class _Seen(Exception):
    """Raised at the first key wait, once the screen has been drawn."""


def snapshot(size, open_screen):
    """The composed cells when the screen first waits for a key."""
    g = game.Game(seed=5)
    g.quests.start("opening", g)
    g.save_now = Mock()
    scr = tui.Screen(out=io.StringIO())
    scr.size = Mock(return_value=size)
    gs = game.GameScreen(scr, g)
    seen = []

    def read(resize=True):
        seen.append(scr._compose(*size))
        raise _Seen

    with patch.object(tui.core, "_read_key", side_effect=read), \
            patch.object(tui.core, "terminal_size", return_value=size):
        try:
            open_screen(scr, g, gs)
        except _Seen:
            return seen[0]
    raise AssertionError("the screen never waited for a key")


CONVO = [("Pine", "left", "A line. " * 40), ("Clest", "right", "Short.")]


def conversation(scr, g, gs):
    speakers = {n: tui.Speaker(n, side) for n, side, _ in CONVO}
    gs.play_convo("Talk", tui.Conversation([(speakers[n], t) for n, _, t in CONVO]))


def cook(scr, g, gs):
    g.city = "Test City"          # indoors, so no campfire is needed
    gs.cook()


SCREENS = {
    "frame": {
        "main": lambda scr, g, gs: tui.read_key(),
        "city": lambda scr, g, gs: city.run(scr, g),
        "shop": lambda scr, g, gs: city.shop_screen(scr, g, "weaponsmith"),
        "lotus": lambda scr, g, gs: lotus.run(scr, g, party_screen=gs),
        "clest": lambda scr, g, gs: gs.member_window(g.clest, "yellow"),
        "pine": lambda scr, g, gs: gs.member_window(g.pine, "cyan"),
    },
    "window": {
        "cook": cook,
        "craft": lambda scr, g, gs: gs.craft(),
        "attributes": lambda scr, g, gs: attributes.spend_screen(scr, g),
        "crucible": lambda scr, g, gs: fatten.crucible_screen(scr, g),
        "enchant": lambda scr, g, gs: enchanting.screen(scr, g),
        "skill loadout": lambda scr, g, gs: lotus.loadout_screen(scr, g),
        "spell loadout": lambda scr, g, gs: lotus.spell_loadout_screen(scr, g),
        "help": lambda scr, g, gs: help_screen.HelpScreen(scr, g).run(),
    },
    "full": {
        "skill web": lambda scr, g, gs: skillweb.open_for(scr, g),
        "conversation": conversation,
    },
}


class ScreenSizeTests(unittest.TestCase):
    def test_sizes_fit_and_center(self):
        for c, r in SIZES + [(80, 24)]:
            for rule in (screen_sizes.full, screen_sizes.frame, screen_sizes.window):
                x, y, w, h = rule(c, r)
                self.assertGreaterEqual(min(x, y), 0)
                self.assertLessEqual(abs(c - (2 * x + w)), 1)
                self.assertLessEqual(abs(r - (2 * y + h)), 1)

    def test_every_big_screen_is_drawn_at_its_shared_size(self):
        for kind, screens in SCREENS.items():
            for name, open_screen in screens.items():
                for size in SIZES:
                    with self.subTest(screen=name, size=size):
                        cells = snapshot(size, open_screen)
                        x, y, w, h = getattr(screen_sizes, kind)(*size)
                        found = "".join(cells[row][col][0] for row, col in (
                            (y, x), (y, x + w - 1), (y + h - 1, x), (y + h - 1, x + w - 1)))
                        self.assertIn(found, CORNERS)


if __name__ == "__main__":
    unittest.main()
