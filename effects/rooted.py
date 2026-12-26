"""Roots break out of the ground and wind up around the receiver's body."""

import math
from .body import animate, mix, pulse, smooth
from .particles import DURATION


def play(view, who, *, color="#fff450", duration=DURATION, intensity=4, sfx="debuff"):
    if intensity <= 0:
        return
    dark, bark = mix(color, "#2a1804", .62), mix(color, "#6b3d12", .3)

    def draw(body, t):
        grown = smooth(t/.6)
        body.layer.opacity = 1-smooth((t-.8)/.2)*.95
        high = body.tall*.66
        tip = body.bottom-grown*high
        front = set()
        for strand in (0, math.pi):              # two of them, crossing
            rows = max(1, round(high*14))
            for i in range(round(rows*grown)+1):
                up = i/rows
                y = body.bottom-up*high
                left, right = body.edges(round(y))
                angle = strand+.5+up*math.tau*.95
                half = (right-left)/2+1.4-.4*smooth((t-.55)/.15)     # then they squeeze
                x = (left+right)/2+math.cos(angle)*half
                near = math.sin(angle) > -.15
                for dy in (0, 1) if up < .85*grown else (0,):         # thin at the tips
                    spot = round(x), round(y)+dy
                    if spot[1] > body.bottom+1:
                        continue
                    if near:
                        body.paint(*spot, color if dy == 0 else bark)
                        front.add(spot)
                    elif spot not in body.pixels:
                        body.paint(*spot, dark)
        # Where they split the ground.
        for side in (-1, 1):
            for i in range(round(4*smooth(t/.25))):
                x = round(body.middle+side*(body.wide/2-1+i))
                body.paint(x, body.bottom+(1 if i < 3 else 0), bark)
        # The roots throw shadows, and everything they hold is darker.
        fade = pulse(t, .15, .2)
        near = {(x+dx, y+dy) for x, y in front for dx, dy in ((0, 1), (1, 1), (0, 2), (-1, 1))}
        body.shade(lambda x, y: fade*(.78 if (x, y) in near else
                                      .5 if y > tip else .5*max(0, 1-(tip-y)/5)))

    animate(view, who, draw, duration, sfx)
