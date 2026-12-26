"""Stars circle the receiver's head, passing behind it, while it blacks out."""

import math
from .body import animate, mix, pulse
from .particles import DURATION

STAR = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
TURNS = 1.25                    # rounds in one effect
TAIL = 7                        # pixels of light behind each star


def play(view, who, *, color="#ffd451", duration=DURATION, intensity=3, sfx="debuff"):
    if intensity <= 0:
        return
    stars = min(3, intensity)
    white, dusk = mix(color, "#ffffff", .7), mix(color, "#50300a", .6)

    def draw(body, t):
        fade = pulse(t, .12, .2)
        height = body.top+body.tall*.2
        left, right = body.edges(round(height))
        middle, wide, deep = (left+right)/2, (right-left)/2+2, max(2., body.tall*.11)
        # The head goes dark, the feet stay as they are.
        body.shade(lambda x, y: fade*max(0, .72-.95*body.down(y)))
        body.layer.opacity = fade

        def spot(angle):
            return round(middle+math.cos(angle)*wide), round(height+math.sin(angle)*deep)

        for star in range(stars):
            angle = math.tau*(t*TURNS+star/stars)
            for i in range(TAIL, -1, -1):
                a = angle-i*.13
                x, y = spot(a)
                front = math.sin(a) > -.1
                tone = color if i < TAIL/2 else dusk
                for dx, dy in STAR if i == 0 else ((0, 0),):
                    if front or (x+dx, y+dy) not in body.pixels:     # else behind the head
                        body.paint(x+dx, y+dy, tone if i else white if dx == dy == 0 else color)

    animate(view, who, draw, duration, sfx)
