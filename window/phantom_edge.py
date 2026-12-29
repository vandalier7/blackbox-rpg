"""One delayed Greatsword, anchored where the basic attack was released."""
from dataclasses import dataclass
from functools import lru_cache

import pygame

from . import attacks, wield

DURATION = 6.
POWER = .4
# Half of sweep, lift and slam respectively, rounded to the preview's 25 fps.
DELAYS = (.28, .32, .36)
FRAME = .04
PAD = 64


@lru_cache(192)
def layer(pose, diagonal, fx, frame, front, left, px):
    """Paint only the original blade and slash, on the same grid as Clest."""
    image = pygame.Surface((2*PAD, 2*PAD), pygame.SRCALPHA)
    gear = wield.Pixels()
    if diagonal:
        x, y, angle, length, _, (dx, dy) = diagonal
        wield.greatblade(gear.back, x, y, angle, length)
    else:
        _, dx, _ = pose(gear)
        dy = 0
    points = gear.front if front else gear.back
    if points:
        blade = wield.layer(points, wield.look("Greatsword")[1], PAD, PAD, PAD)
        image.blit(blade, (dx-8, dy-15))
    t = frame*FRAME*attacks.SPEED
    for effect in fx:
        if effect.under != front and t < effect.long:
            attacks.glare(image, effect, t+attacks.EARLY, PAD-8, PAD-15, 1, None, False)
    box = image.get_bounding_rect()
    if not box.width:
        return None
    if left:
        image = pygame.transform.flip(image, True, False)
        box.x = 2*PAD-box.right
    image = image.subsurface(box).copy()
    for x in range(box.w):
        for y in range(box.h):
            c = image.get_at((x, y))
            if c.a:
                color = (151, 255, 255, 220) if c.r > 220 else (21, 185, 246, 180) if c.r > 75 else (37, 114, 203, 155)
                image.set_at((x, y), color)
    return pygame.transform.scale_by(image, px), box.x-PAD, box.y-PAD


@dataclass
class Echo:
    origin: tuple
    left: bool
    tilt: int
    target: object
    attack: object
    steps: tuple
    power: float
    contact: float
    wind: float
    land: float
    hold: float
    freeze: float
    follow: float
    landed: bool = False

    @property
    def end(self):
        return self.contact+(self.hold+self.follow-self.land)/attacks.SPEED

    def draw(self, d, x0, y0, px, now, front, poses):
        age = (now-self.contact)*attacks.SPEED+self.land
        if age < -self.wind or now >= self.end:
            return
        if age < 0:
            step, frame = self.steps[0], 0
        elif age < self.hold:
            step = self.steps[1]
            frame = int((age-min(self.freeze, max(0, age-self.land)))/(FRAME*attacks.SPEED))
        else:
            step, frame = self.steps[2], 0
        diagonal = poses[self.tilt][step.pose.__name__] if self.tilt else None
        part = layer(step.pose, diagonal, step.fx, frame, front, self.left, px)
        if part:
            pic, dx, dy = part
            x, y = self.origin
            d.blit(pic, (x0+round((x+dx)*px), y0+round((y+dy)*px)))
