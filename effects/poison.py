"""The receiver fills up with poison: a bubbling level rises inside the body."""

import math
from .body import animate, mix, pulse, smooth
from .particles import DURATION

# (place across the body, start, speed, big) of the bubbles inside.
BUBBLES = ((.22, .0, 1.5, True), (.68, .3, 1.3, True), (.45, .55, 1.7, False),
           (.84, .7, 1.5, False), (.34, .8, 1.2, True))


def play(view, who, *, color="#a3ef44", duration=DURATION, intensity=5, sfx="debuff"):
    if intensity <= 0:
        return
    murk, foam = mix(color, "#0c3a1c", .55), mix(color, "#ffffff", .5)
    bubbles = BUBBLES[:max(2, intensity)]

    def draw(body, t):
        fade = pulse(t, .08, .22)
        level = body.bottom+1-body.tall*.72*smooth(t/.62)

        def surface(x):
            return level+1.1*math.sin(x*.8+t*16)

        body.shade(lambda x, y: .6*fade*(1-body.down(y)*.6) if y < surface(x) else 0)
        for x, y in body.pixels:
            depth = y-surface(x)
            if depth >= 0:                       # murkier the deeper it gets
                body.mix((x, y), mix(color, murk, min(1, depth/(body.tall*.5))), .74*fade)
        body.layer.opacity = fade
        for x in range(body.left, body.right+1):
            y = math.ceil(surface(x))
            if (x, y) in body.pixels:
                body.paint(x, y, foam)
        for place, start, speed, big in bubbles:
            rise = (start+t*speed) % 1
            x = round(body.left+place*(body.wide-1)+math.sin(t*12+place*9)*.6)
            y = round(body.bottom-rise*(body.bottom-level))
            dots = ((0, -1), (-1, 0), (1, 0), (0, 1)) if big else ((0, 0),)
            for dx, dy in dots:
                spot = x+dx, y+dy
                if spot in body.pixels and spot[1] > surface(spot[0]):
                    body.paint(*spot, foam if dy < 0 or not big else color)

    animate(view, who, draw, duration, sfx)
