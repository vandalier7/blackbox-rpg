"""How close Clest and Pine are, as a lotus bud that opens in five steps: the
small picture at the top of the Lotus home. lotus.closeness says how far."""
import math
from functools import lru_cache

import pygame

# how far each pair of petals leans out, at every step; the last one stands in the middle
OPEN = ((0, 0, 0, 0, 0), (0, 0, 0, 14, 0), (0, 0, 34, 14, 0), (0, 58, 32, 14, 0), (80, 54, 28, 14, 0))
WIDE, HIGH, FOOT = 33, 25, 19                # the picture, and the row it grows from
MARKS, FINE = 23, 8                          # the row of the five marks; pictures between two steps
EDGE, ROOT, TIP = (196, 70, 130), (255, 206, 226), (236, 104, 166)
PAD, SHADE, DARK = (52, 104, 66), (34, 72, 50), (88, 92, 98)
GLOW = (255, 214, 130)
GLAD = 2.6                                   # how long it is happy about something


def petal(s, lean, long, wide, light):
    a = math.radians(lean)
    ux, uy, dots = math.sin(a), -math.cos(a), {}
    for y in range(FOOT+3):
        for x in range(WIDE):
            dx, dy = x - WIDE//2, y+.5 - FOOT
            u, v = (dx*ux + dy*uy)/long, dy*ux - dx*uy
            if 0 <= u <= 1 and abs(v) <= wide*math.sin(math.pi*u**.8)**.8 + .3:
                dots[x, y] = u
    for (x, y), u in dots.items():
        inside = all((x+i, y+j) in dots for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        color = [p + (q-p)*u for p, q in zip(ROOT, TIP)] if inside else EDGE
        s.set_at((x, y), [int(c*light) for c in color])


@lru_cache(maxsize=48)
def picture(eighths, px):
    """It at `eighths` of a step from the bud on, each of its pixels px wide."""
    s = pygame.Surface((WIDE, HIGH), pygame.SRCALPHA)
    step, k = divmod(eighths, FINE)
    k = (k/FINE)**2*(3 - 2*k/FINE)
    for i in range(-9, 10):
        s.set_at((WIDE//2+i, FOOT-1), PAD)
        s.set_at((WIDE//2+i, FOOT), PAD)
        if abs(i) < 9:
            s.set_at((WIDE//2+i, FOOT+1), SHADE)
    far = eighths/FINE/4
    for a, b in zip(OPEN[step], OPEN[min(4, step+1)]):
        lean = a + (b-a)*k
        for side in (-1, 1) if lean else (0,):
            petal(s, side*lean, 12 + 3*far - lean/22, 2.6 + .5*far, .8 + .2*(1-lean/90))
    for n in range(5):
        s.fill(TIP if n <= step else DARK, (WIDE//2 - 10 + n*5, MARKS, 2, 2))
    return pygame.transform.scale(s, (WIDE*px, HIGH*px))


def draw(target, middle, top, px, bond, glad, now):
    """bond: (step from 1, how far it is to the next); glad: seconds that it is
    still happy about something."""
    step, k = bond
    big = picture((step-1)*FINE + int(k*FINE), px)
    left = middle - big.get_width()//2
    target.blit(big, (left, top))
    if glad > 0:
        t = GLAD - glad
        for n in range(7):                   # sparks rise out of it
            up = t*9 - n*1.6
            if 0 < up < 17:
                x = WIDE//2 + round(math.sin(n*2.4 + up*.2)*11)
                target.fill(GLOW, (left + x*px, top + round(FOOT-4-up)*px, px, px))
