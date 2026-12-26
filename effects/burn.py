"""A fire at the receiver's feet that flares up around the body."""

import math
from .body import animate, mix, pulse, smooth
from .particles import DURATION


def play(view, who, *, color="#ff792e", duration=DURATION, intensity=5, sfx="debuff"):
    if intensity <= 0:
        return
    size = min(1.2, .75+.05*intensity)
    edge, core = mix(color, "#a01010", .55), mix(color, "#ffe04a", .75)
    heart = mix(core, "#ffffff", .55)

    def draw(body, t):
        # Catches quickly, flickers, then sinks back to the ground.
        strength = size*smooth(t/.25)*(1-smooth((t-.7)/.3))
        # Scorched: darkest at the top, away from the light of the fire.
        body.shade(lambda x, y: pulse(t)*(.62-.45*body.down(y)))
        middle, half = (body.left+body.right)/2, (body.right-body.left)/2+1
        for x in range(body.left-1, body.right+2):
            side = min(1., abs(x-middle)/half)
            # Tall at the sides and low in front, so the face stays visible.
            reach = .2+.55*math.exp(-((side-.7)/.22)**2)
            flicker = (.17*math.sin(x*1.9+t*17)+.09*math.sin(x*.8-t*25))*(1.15-side)
            height = round(body.tall*strength*max(.08, reach+flicker))
            for up in range(1 if side > .85 else 0, height):     # (round at the ground)
                left = (height-up)/max(1, height)       # 1 at the ground, 0 at the tip
                tone = (heart if left > .85 and side < .6 else core if left > .6
                        else color if left > .25 else edge)
                body.paint(x, body.bottom-up, tone)

    animate(view, who, draw, duration, sfx)
