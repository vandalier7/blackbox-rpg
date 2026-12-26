"""A ring of light rises around the receiver and leaves the outline shining."""

import math
from .body import animate, mix, smooth
from .particles import DURATION

SWEEP = .72                     # share of the time the ring needs to get up
TRAIL = 6                       # mini pixels of light it drags along


def play(view, who, *, color="cyan", duration=DURATION, intensity=5, sfx="buff"):
    if intensity <= 0:
        return
    bright = mix(color, "#ffffff", .6)

    def draw(body, t):
        up = smooth(t/SWEEP)
        middle = (body.left+body.right)/2
        wide, deep = (body.right-body.left)/2+2.5, 2.4
        ring = body.bottom-1-up*(body.tall+1)
        edge = body.outline
        if t > SWEEP:
            body.layer.opacity = 1-smooth((t-SWEEP)/(1-SWEEP))*.9
            for x, y in edge:
                body.paint(x, y, bright)
            return
        # Dark where the light hasn't been yet, tinted right behind it.
        body.shade(lambda x, y: .55*smooth(t/.15) if y < ring else 0)
        for x, y in body.pixels:
            below = y-ring
            if 0 <= below < TRAIL:
                body.mix((x, y), color, .8*(1-below/TRAIL))
        for x, y in edge:                        # what it passed stays lit
            if y >= ring+TRAIL-2:
                body.paint(x, y, color)
        steps = round(wide*10)
        for i in range(steps):
            angle = i*math.tau/steps
            x, y = round(middle+math.cos(angle)*wide), round(ring+math.sin(angle)*deep)
            front = math.sin(angle) > .15
            if front or (x, y) not in body.pixels:      # the far side is behind
                body.paint(x, y, bright if front else color)

    animate(view, who, draw, duration, sfx)
