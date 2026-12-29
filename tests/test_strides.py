"""Clest's walk: only her feet move, and she never leaves the ground."""
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
try:
    import pygame
    from window import strides
    from window.walk import STEP, Walker
except ImportError:
    pygame = None

PX = 4


@unittest.skipIf(pygame is None, "pygame is not installed")
class StridesTests(unittest.TestCase):
    def drawn(self, part, left=False, facing=(1., 0.), steps=3):
        who = Walker("clest", 1, 1, left)
        who.va, who.walked, who.facing = 3., STEP*(steps+part), facing
        her, out = pygame.Surface((16*PX, 15*PX), pygame.SRCALPHA), pygame.Surface((30*PX, 30*PX), pygame.SRCALPHA)
        her.fill((255, 0, 0), (2*PX, 0, 12*PX, 15*PX))
        strides.draw(out, her, who, 15*PX, 25*PX, PX)
        return out

    def test_a_foot_is_on_the_ground_all_the_time(self):
        for i in range(40):
            for left, facing in ((False, (1., 0.)), (True, (0., 1.)), (False, (.7, .7)), (True, (-.7, -.7))):
                out = self.drawn(i/40, left, facing)
                self.assertEqual(out.get_bounding_rect().bottom, 25*PX, i)
                self.assertTrue(any(out.get_at((x, 25*PX-1))[:3] == strides.INK for x in range(30*PX)), i)

    def test_squashed_as_a_foot_lands_and_taller_in_mid_step(self):
        lands, middle = (self.drawn(part).get_bounding_rect().h for part in (0, .5))
        self.assertLess(lands, 16*PX)
        self.assertGreater(middle, 16*PX)

    def test_up_and_down_her_feet_take_turns(self):
        def seen(steps):
            who = Walker("clest", 1, 1)
            who.va, who.walked, who.facing = 3., STEP*steps, (.7, .7)
            return [x for x, off in strides.feet(who)]
        self.assertEqual([seen(n*strides.TURN) for n in (4, 4.5, 5, 5.5)], [[5, 9], [5], [5, 9], [9]])

    def test_up_and_down_no_pixel_is_added(self):
        for i in range(40):
            who = Walker("clest", 1, 1)
            who.va, who.walked, who.facing = 3., STEP*(3+i/10), (.7, .7)
            self.assertEqual(strides.up(who), 0)
            self.assertLessEqual({x for x, off in strides.feet(who)}, {5, 9})

    def test_she_sways_to_the_foot_she_stands_on(self):
        for left in (False, True):
            for steps, foot in (.5*strides.TURN, 5), (1.5*strides.TURN, 9):
                who = Walker("clest", 1, 1, left)
                who.va, who.walked, who.facing = 3., STEP*steps, (.7, .7)
                self.assertEqual(strides.feet(who), ((foot, 0),))
                column = 14-foot if left else foot
                self.assertEqual(round(strides.sway(who)), -1 if column < 7 else 1)
                who.facing = 1., 0.
                self.assertEqual(strides.sway(who), 0)

    def test_standing_still_changes_nothing(self):
        self.assertEqual(strides.shape(Walker("clest", 1, 1)), (1, 1))


if __name__ == "__main__":
    unittest.main()
