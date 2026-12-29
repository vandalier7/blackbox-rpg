"""The buff looks of the battles (effects/boons.py) for real-time fights.

They are drawn by the same functions, on a picture of their own instead of the
battle's character cells: glow() gives that picture, as big as attacks.scaled's."""
import math

import pygame

from effects import boons
from effects.body import Body, rgb
from . import attacks, hats, sword_cast, twin_cast, wield

LONG, RATE = 1., 20                          # seconds and pictures a second, as in battle
CASTS = {one.tilted: one.body for one in (sword_cast, twin_cast)}     # a skill's cast_pose -> her body in it
SIZE = 16+2*attacks.SIDE, 16+attacks.TOP+attacks.LOW


class Figure(Body):
    """Her in one pose, for the looks. picture: her body with the weapon, or
    None: then only the light around her is drawn and not her own colors."""
    facing = 1                               # (whoever looks to the left is flipped at the end)

    def __init__(self, body, x, y, picture):
        spots = [(i, j) for i in range(body.get_width()) for j in range(body.get_height()) if body.get_at((i, j)).a > 127]
        self.pixels = {(x+i, y+j): tuple(body.get_at((i, j)))[:3] for i, j in spots}
        self.hidden = {at for at, color in self.pixels.items() if not picture or tuple(picture.get_at(at))[:3] != color}
        rows = {}
        for i, j in self.pixels:
            a, b = rows.get(j, (i, i))
            rows[j] = min(a, i), max(b, i)
        self._edges = rows
        self.left, self.right = min(a for a, _ in rows.values()), max(b for _, b in rows.values())
        self.top, self.bottom = min(rows), max(rows)
        self.tall, self.wide = self.bottom-self.top+1, self.right-self.left+1
        self.middle = (self.left+self.right)/2
        self.outline = [(i, j) for i, j in self.pixels
                        if any((i+a, j+b) not in self.pixels for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        self.layer, self.opacity = self, 1.  # (the looks set body.layer.opacity)
        self.now, self.light = {}, {}

    def paint(self, x, y, color, k=1):
        self.light[x, y] = rgb(color), k

    def picture(self, look, t, color, bright, strength):
        self.now, self.light, self.opacity = {}, {}, 1.
        look(self, t, color, bright)
        out = pygame.Surface(SIZE, pygame.SRCALPHA)
        for at, tone in self.now.items():
            if at not in self.hidden:
                out.set_at(at, [max(0, min(255, round(v))) for v in tone])
        for at, (tone, k) in self.light.items():
            alpha = round(255*max(0, min(1, k*self.opacity*strength)))
            if alpha and out.get_rect().collidepoint(at):
                out.set_at(at, (*tone, alpha))
        return out


@hats.kept(64)
def figure(pose, cast, n, away):
    """pose: a level one; cast: a skill's own pose (its picture n,
    away: from behind); neither: she just stands there."""
    if cast:
        return Figure(CASTS[cast](away, n), attacks.SIDE-4, attacks.TOP, cast(away, n, 1, False))
    found = pose and pose(wield.Pixels())    # (some real-time poses are only drawn there: None)
    if found:
        who, dx, up = found
        return Figure(attacks.body(who), attacks.SIDE-4+dx, attacks.TOP-up, None)
    return Figure(sword_cast.rear_body(0) if away else attacks.body(0), attacks.SIDE-4, attacks.TOP, None)


@hats.kept(256)
def glow(status, frame, strength, pose, cast, n, away, px, left):
    look, color = boons.STATUSES[status]
    bright = boons.mix(color, "#ffffff", .62)
    s = figure(pose, cast, n, away).picture(look, min(1, frame/(LONG*RATE-1)), color, bright, strength)
    return pygame.transform.scale_by(pygame.transform.flip(s, left, False), px)


# ---------------------------------------------------------------- while it lasts
ENDING = 1.5                                 # seconds: the light around her flickers that long before it is over
SIDES = (1, 0), (-1, 0), (0, 1), (0, -1)


def her(picture, weapon):
    """The mask of her alone, out of a picture (art pixels) of her with that weapon."""
    size = picture.get_size()
    colors = wield.look(weapon)[1]
    metal, ink = pygame.mask.Mask(size), pygame.mask.from_threshold(picture, wield.INK[:3], (1, 1, 1, 255))
    for key, color in colors.items():
        if key not in "ef":                   # (her hands)
            metal.draw(pygame.mask.from_threshold(picture, tuple(color)[:3], (1, 1, 1, 255)), (0, 0))
    whole = pygame.mask.from_surface(picture)
    body = whole.copy()
    body.erase(metal, (0, 0))
    body.erase(ink, (0, 0))
    out = body.copy()
    for at in SIDES:                         # and the dark line around her
        near = pygame.mask.Mask(size)
        near.draw(body, at)
        out.draw(near.overlap_mask(whole, (0, 0)), (0, 0))
    return out


def around(picture, weapon, t, left, color, steady=False):
    """A thin light around her, not around her weapon, with a bright spot that
    runs along it. picture: hers in art pixels; t: seconds since the boon began,
    left: until it ends."""
    out = pygame.Surface(picture.get_size(), pygame.SRCALPHA)
    if not steady and left < ENDING and int(left*8) % 2:
        return out
    body, edge, tone = her(picture, weapon), pygame.mask.Mask(picture.get_size()), rgb(color)
    for at in SIDES:
        edge.draw(body, at)
    edge.erase(pygame.mask.from_surface(picture), (0, 0))
    if steady:
        return edge.to_surface(out, setcolor=(*tone, 255), unsetcolor=None)
    boxes = body.get_bounding_rects()
    if not boxes:
        return out
    x, y = max(boxes, key=lambda box: box.w*box.h).center
    for box in edge.get_bounding_rects():
        for i in range(box.left, box.right):
            for j in range(box.top, box.bottom):
                if edge.get_at((i, j)):
                    turn = (math.atan2(j-y, i-x)/math.tau - t*.8) % 1
                    out.set_at((i, j), (255, 255, 255, 255) if turn > .9 else (*tone, round(120+100*turn)))
    return out
