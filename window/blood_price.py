"""Blood Price lives on the Greatsword, independent of Clest's parry boons."""
import math
from dataclasses import dataclass, replace
from functools import lru_cache

import pygame

from . import attacks, poses, sword_cast, wield

COST, DURATION, CHARGES = .15, 8., 3
MULTIPLIER = 1.5


@dataclass
class Enchantment:
    until: float = 0.
    charges: int = 0
    refund: float = 0.

    def active(self, weapon, now):
        return weapon == "Greatsword" and self.charges > 0 and now < self.until

    def apply(self, now, clest):
        self.until, self.charges = now+DURATION, CHARGES
        cost = clest.hp*COST
        self.refund = cost/CHARGES
        clest.hp -= cost

    def recover(self, clest, maximum):
        """One third of the original payment, even if HP changed since casting."""
        if clest.down is None:
            clest.hp = min(maximum, clest.hp+self.refund)


# Preserve the original five self-cast beats. Tilt the point and its glint together.
def steps(skill, normal, tilt):
    base = poses.of("Greatsword", cast=True).steps
    if not tilt:
        return base
    over, point, low = ((31, -6), (26, -11), (32, -3)) if tilt > 0 else (
        (31, 29), (26, 29), (31, 28))
    return (base[0],
            replace(base[1], fx=(attacks.Effect(attacks.trail((-10, 5), over, 1, 13, (13, 9)), .22, tilt > 0),)),
            replace(base[2], fx=(poses.late(poses.glint(*point, 7), .02, .26),)),
            base[3],
            replace(base[4], fx=(attacks.Effect(attacks.trail(low, (2, -15), -1, 10, (13, 9)), .2, tilt > 0),)))


@attacks.hats.kept(48)
def tilted(up, n, px, left):
    p = wield.Pixels()
    step = poses.of("Greatsword", cast=True).steps[n]
    if n in (0, 4):
        who, dx, _ = step.pose(p)
    else:
        angle = ((36, 60, 36) if up else (-49, -60, -45))[n-1]
        x, y = 15, (6 if up else 11)
        wield.greatblade(p.back, x, y, angle)
        for distance in (0, 3):
            a = math.radians(angle)
            wield.grip(p, x-1-round(distance*math.cos(a)), y-round(-distance*math.sin(a)))
        who, dx = (3, "back", "dip")[n-1], 0
    if up:
        p.back.update(p.over)
        p.over.clear()
    colors = wield.look("Greatsword")[1]
    def layer(spots):
        return wield.layer({(x+dx, y): k for (x, y), k in spots.items()},
                           colors, attacks.SIDE, attacks.TOP, 18)
    out = layer(p.back)
    body = sword_cast.rear_body(who) if up else attacks.body(who)
    out.blit(body, (attacks.SIDE-4+dx, attacks.TOP))
    out.blit(layer(p.over), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


@lru_cache(96)
def aura(sprite, px, bright):
    """Expand the visible steel by the ink outline, then one more native pixel."""
    size = sprite.get_width()//px, sprite.get_height()//px
    native = pygame.transform.scale(sprite, size)
    steel = pygame.mask.Mask(size)
    for key in "lmd":
        mask = pygame.mask.from_threshold(native, wield.STEEL[key], (1, 1, 1, 255))
        steel.draw(mask, (0, 0))
    def expand(mask):
        result = mask.copy()
        for offset in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            result.draw(mask, offset)
        return result
    outline = expand(steel)
    ring = expand(outline)
    ring.erase(outline, (0, 0))
    glow = ring.to_surface(setcolor=(255, 33, 44, 143 if bright else 107), unsetcolor=(0, 0, 0, 0))
    glow = pygame.transform.scale(glow, sprite.get_size())
    glow.blit(sprite, (0, 0))
    return glow


def crimson(effect):
    def draw(surface, x, y, t, aim):
        effect.draw(surface, x, y, t, aim)
        # The slash has a bright rim and a shaded interior.
        pixels = pygame.PixelArray(surface)
        pixels.replace(attacks.WHITE, (248, 43, 29))
        for color in (attacks.BLUE, (122, 178, 227), (88, 137, 196)):
            pixels.replace(color, (139, 11, 23))
        pixels.close()
    return replace(effect, draw=draw)
