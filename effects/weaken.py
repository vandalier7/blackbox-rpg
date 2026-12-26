"""Strength drains out: arrows of light slide down the body, leaving it dull."""

from .body import animate, mix, rgb, smooth
from .particles import DURATION


def play(view, who, *, color="#924bc3", duration=DURATION, intensity=2, sfx="debuff"):
    if intensity <= 0:
        return
    bright, dull = mix(color, "#ffffff", .35), mix(color, "#0c0818", .72)

    def draw(body, t):
        fade = 1-smooth((t-.8)/.2)
        slope = .75
        span = body.tall+body.wide*slope/2+4
        fronts = [body.top-2+span*smooth((t-.17*i)/.66) for i in range(max(2, min(3, intensity)))]
        for x, y in body.pixels:
            # Each arrow is a V as wide as the body, lowest in its middle.
            v = y+abs(x-body.middle)*slope
            if v < fronts[0]:                    # drained: grey and dark
                own = body.pixels[x, y]
                grey = sum(own)/3
                body.mix((x, y), (grey, grey, grey), .75*fade)
                body.mix((x, y), dull, (.72-.3*body.down(y))*fade)
        body.layer.opacity = fade
        for i, front in enumerate(fronts):
            if t <= .17*i:
                continue
            for x, y in body.pixels:
                behind = front-(y+abs(x-body.middle)*slope)
                if 0 <= behind < 1:
                    body.paint(x, y, bright)
                elif 1 <= behind < 2.6:
                    body.paint(x, y, color)
                elif 2.6 <= behind < 6:
                    body.mix((x, y), rgb(color), .6*(1-(behind-2.6)/3.4)*fade)

    animate(view, who, draw, duration, sfx)
