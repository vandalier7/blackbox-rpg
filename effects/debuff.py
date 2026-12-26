"""Dark slime pours over the receiver's head and runs down the body."""

from .body import animate, mix, pulse, smooth
from .particles import DURATION

# How far each column runs, as a share of the body. Neighbours differ, so the
# lower edge hangs in thick drips.
RUNS = (.50, .62, .62, .40, .34, .74, .74, .46, .38, .56, .56, .36, .84, .84, .44, .52)


def play(view, who, *, color="magenta", duration=DURATION, intensity=5, sfx="debuff"):
    if intensity <= 0:
        return
    dark, shine = mix(color, "#1c0630", .45), mix(color, "#ffffff", .45)

    def draw(body, t):
        body.layer.opacity = fade = 1-smooth((t-.75)/.25)*.9
        # The rest sinks into shadow, deepest right under the slime.
        body.shade(lambda x, y: pulse(t)*(.7-.5*body.down(y)))
        for x, top in body.tops.items():
            run = RUNS[(x-body.left) % len(RUNS)]
            down = body.top+round(smooth(t/.7)*run*body.tall)
            for y in range(top, down+1):
                if (x, y) not in body.pixels:
                    continue
                if y == top:
                    tone = shine
                elif y >= down-1:
                    tone = color                 # the heavy end of a drip
                else:
                    body.mix((x, y), dark, .85*fade)
                    continue
                body.paint(x, y, tone)

    animate(view, who, draw, duration, sfx)
