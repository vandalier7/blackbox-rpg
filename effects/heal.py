"""Healing. A big heal wells up as green light with crosses all around the
receiver; a small one is two crosses rising past the shoulders."""

from .body import animate, mix, pulse, smooth
from .particles import DURATION

BIG = .25                        # share of max HP that earns the big one
GREEN = "#62ff91"

# Where the big heal's crosses stand: pixels out from the body's side (-1 left,
# 1 right, 0 above the head), and how high up the body.
AROUND = ((-1, .1), (1, .34), (-1, .56), (1, .82), (-1, 1.0), (0, 1.16))


def healed(view, who, amount, **options):
    """The animation that fits how much HP came back. Only looks differ."""
    big = amount >= BIG*max(1, who.most("HP"))
    (play if big else light)(view, who, **options)


def cross(body, x, y, size, color, heart):
    for i in range(-size, size+1):
        body.paint(x+i, y, color)
        body.paint(x, y+i, color)
    body.paint(x, y, heart)


def play(view, who, *, color=GREEN, duration=DURATION, intensity=2, sfx=None):
    if intensity <= 0:
        return
    white = mix(color, "#ffffff", .75)

    def draw(body, t):
        rise = smooth(t/.55)
        level = body.bottom+1-rise*(body.tall+4)
        fade = 1-smooth((t-.74)/.26)
        # Dark until the light gets there, then a soft green.
        body.shade(lambda x, y: .55*smooth(t/.12) if y < level else 0)
        for x, y in body.pixels:
            if y >= level:
                body.mix((x, y), color, fade*max(.75*(1-(y-level)/6), .2))
        body.layer.opacity = fade
        for x, y in body.outline:
            if y >= level:
                body.paint(x, y, color)
        # Each cross opens as the light passes it and floats on up.
        for side, high in AROUND:
            age = t-.5*min(1, high)*.9-.04
            if age <= 0:
                continue
            size = 2 if .06 < age and body.wide > 8 else 1
            x = round(body.middle+side*(body.wide/2+2+(high*7 % 1.5)))
            y = round(body.bottom-high*body.tall-age*4)
            cross(body, x, y, size, color, white)

    animate(view, who, draw, duration, sfx)


def light(view, who, *, color=GREEN, duration=DURATION, intensity=2, sfx=None):
    if intensity <= 0:
        return
    white = mix(color, "#ffffff", .6)

    def draw(body, t):
        size = 2 if body.wide > 8 else 1
        body.layer.opacity = 1-smooth((t-.75)/.25)
        crosses = []
        for i in range(min(2, intensity)):       # one after the other
            age = t-.2*i
            if age >= 0:
                x = body.left+size-1 if i == 0 else body.right-size+1
                crosses.append((x, round(body.bottom-size-age*body.tall*.85)))
        # They light up the part of the body they pass.
        fade = pulse(t, .1, .25)
        for x, y in body.pixels:
            near = max((1-(abs(x-cx)+abs(y-cy))/8 for cx, cy in crosses), default=0)
            body.mix((x, y), color, .5*fade*max(0, near))
        for x, y in crosses:
            cross(body, x, y, size, color, white)

    animate(view, who, draw, duration, sfx)
