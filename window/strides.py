"""How Clest walks: her picture with only its feet moving, and a squish.

There are no drawings for it. Of a step, one foot slides from the front to the
back under her, the other one swings past it a pixel off the ground, and her
body is a pixel higher meanwhile. She is squashed a little as a foot lands and
stretched a little in mid-step. Straight up or down the screen the feet stay
where they are and take turns to vanish, one each squish (TURN), and she sways
a pixel towards the one she stands on. The rest of her picture stays as it is
drawn, no pixel is added.

Her picture comes without the row of her soles (row SOLES of her 16x16), so
that headgear, weapons and light on it stay as they are."""
import math

import pygame

from .walk import STEP

SOLES = 15                                   # the row of her picture with the soles in it
INK = (13, 13, 13)
FLAT, WIDE = .09, .07                        # how much shorter and wider she is as a foot lands
TALL, THIN = .04, .03                        # and how much taller and thinner in mid-step
# up and down the screen: steps (squishes) until the other foot vanishes, and art pixels she sways
TURN, SWAY = 1, 1


def step(who):
    """How far she is in a step, 0 to 1."""
    return who.walked/STEP % 1


def up(who):
    """Art pixels her body is off its place."""
    return 1 if who.moving and not upright(who) and .2 < step(who) < .8 else 0


def upright(who):
    """Whether she walks straight up or down the screen."""
    a, b = who.facing
    return abs(a-b) < .35


def feet(who):
    """Her feet on the ground and off it: (column of her picture, pixels up)."""
    if upright(who):                         # (nothing is added to her picture: a foot is there or not)
        both, turn = ((5, 0), (9, 0)), who.walked/STEP/TURN
        return (both[int(turn) % 2],) if .2 < turn % 1 * TURN < TURN-.2 else both
    high = up(who)
    far = 3 - min(6, int(step(who)*7))
    return (7+far, 0), (7-far, high)         # the one that carries her, and the other


def sway(who):
    """Art pixels she is to the right of her place: towards the foot she stands on."""
    if not who.moving or not upright(who):
        return 0.
    return -SWAY*math.sin(math.pi*who.walked/STEP/TURN) * (-1 if who.left else 1)


def shape(who):
    """Her width and height."""
    if not who.moving:
        return 1., 1.
    z = math.sin(math.pi*step(who))
    k = (1-z)**1.4 * min(1, who.walked/STEP*2)       # (she sets off without one)
    return 1 + WIDE*k - THIN*z, 1 - FLAT*k + TALL*z


def place(target, s, who, x, y, px, middle, down):
    """A picture of her in her shape of the moment, art pixels already px big.
    (x, y): the window's pixel at the middle of her feet, under her soles.
    middle, down: where that is in the picture, in its pixels."""
    w, h = shape(who)
    size = round(s.get_width()*w), round(s.get_height()*h)
    target.blit(pygame.transform.scale(s, size), (x - round(middle*w) + round(sway(who)*px), y - round(down*h)))


def draw(target, s, who, x, y, px, side=0, top=0, ink=INK):
    """Her on her way. s: her picture without her soles, px big, with side and
    top art pixels of room around it, turned the way she looks."""
    out = pygame.Surface((s.get_width(), max(s.get_height() + px, (top+SOLES+2)*px)), pygame.SRCALPHA)
    high = up(who)
    for foot, off in feet(who):
        column = side + (14-foot if who.left else foot)
        out.fill(ink, (column*px, (top+SOLES+1-high)*px, 2*px, (1+high-off)*px))
    out.blit(s, (0, (1-high)*px))
    place(target, out, who, x, y, px, (side+8)*px, (top+SOLES+2)*px)
