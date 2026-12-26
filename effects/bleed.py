"""A slash opens across the receiver and bleeds down the body."""

from .body import animate, mix, pulse, smooth
from .particles import DURATION

# How far the blood runs from each spot of the cut, as a share of the body.
RUNS = (0, .30, 0, 0, .50, .50, 0, .22, 0, 0, .42, 0, .36, .36, 0, 0)


def play(view, who, *, color="#ff394d", duration=DURATION, intensity=2, sfx="debuff"):
    if intensity <= 0:
        return
    deep, flash = mix(color, "#3a0010", .5), mix(color, "#ffffff", .8)

    def draw(body, t):
        left, right = body.left+1, body.right-1

        def cut(x):                              # from the shoulder to the hip
            return body.top+body.tall*(.36+.3*(x-left)/max(1, right-left))

        # The body pales into shadow, except around the wound.
        body.shade(lambda x, y: pulse(t, .12)*min(.68, .1*abs(y-cut(x))))
        opened = left+(right-left)*smooth(t/.16)
        body.layer.opacity = 1-smooth((t-.78)/.22)*.95
        for x in range(left, right+1):
            if x > opened:
                break
            y = round(cut(x))
            run = round(RUNS[(x-left) % len(RUNS)]*body.tall*smooth((t-.14)/.6))
            for down in range(run+1):
                spot = x, y+down
                if spot not in body.pixels:
                    continue
                last = down >= run-1 and run > 2
                body.paint(*spot, color if last or down < 2 else deep)
            if (x, y) in body.pixels:
                body.paint(x, y, flash if t < .24 else color)
                if (x, y-1) in body.pixels and .1 < (x-left)/max(1, right-left) < .9:
                    body.paint(x, y-1, color if t < .24 else deep)

    animate(view, who, draw, duration, sfx)
