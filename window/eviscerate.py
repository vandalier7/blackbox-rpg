"""Eviscerate: cut to the raised knives, plunge, then tear outward."""
from functools import lru_cache

import pygame

from . import attacks, wield

NORTH = 15
WINDUP, PLUNGE, RIP, RECOVER = .10, .26, .26, .11
STOP = .07
RIP_DAMAGE = 20


def steps(skill, normal, tilt):
    # The contact holds include the normal hitstop.
    return (attacks.Step("prepare", attacks.twins_coil, WINDUP*attacks.SPEED),
            attacks.Step("hit", attacks.twins_down, (PLUNGE-STOP)*attacks.SPEED, land=0.),
            attacks.Step("hit", attacks.twins_up, (RIP-STOP)*attacks.SPEED, land=0.),
            attacks.Step("recover", attacks.twins_land, RECOVER*attacks.SPEED))


class RedTrail:
    """Use the basic swing's pixel geometry with the two preview colors."""
    def __init__(self, surface):
        self.surface = surface

    def set_at(self, point, color):
        self.surface.set_at(point, (255, 52, 56) if color == attacks.BLUE else (255, 226, 217))


@lru_cache(12)
def knives(n, frame):
    pair = {}
    if n < 2:
        gap, height = (13, 2) if n == 0 else (5, 17)
        wield.thinblade(pair, 7-gap, height, "down")
        wield.thinblade(pair, 7+gap, height, "back")
    else:
        height = 12 if n == 2 else 9
        wield.thinblade(pair, -6, height, "back")
        wield.thinblade(pair, 20, height, "down")
    out = pygame.Surface((64, 64), pygame.SRCALPHA)
    if frame < 2 and n in (1, 2):
        red = RedTrail(out)
        for side in (-1, 1):
            stab = (side, -5)
            if n == 1:
                path = attacks.trail((9*side, -24), stab, side, 4, (0, -17))
            else:
                path = attacks.trail(stab, (22*side, -15), -side, 4, (0, -20))
            path(red, 32, 32, (.06, .129)[frame], None)
    blades = wield.layer(pair, wield.look("Dual Blades")[1], 24, 16, 24)
    out.blit(blades, (0, 32-(15, 11, 14, 13)[n]-15-16))
    return out


def draw(d, x, y, px, n, elapsed, over):
    if over:
        frame = 0 if elapsed < .07 else 1 if elapsed < .13 else 2
        d.blit(pygame.transform.scale_by(knives(n, frame), px), (x-32*px, y+(NORTH-32)*px))
    else:
        body = attacks.body("dip" if n == 1 else 0)
        d.blit(pygame.transform.scale_by(body, px), (x-12*px, y+((0, 4, 1, 2)[n]-15)*px))
