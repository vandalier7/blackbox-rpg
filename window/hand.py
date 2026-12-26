"""The player's own hand, that pats Clest or Pine: the hand of the petpet meme,
from the side, drawn anew in art pixels. Nothing comes behind the wrist."""
import math

import pygame

INK = 34, 18, 20
TONES = (255, 238, 224), (246, 218, 200), (230, 190, 170), (196, 146, 128), (138, 88, 78), (70, 36, 34)
STEPS = 12                                   # pictures in one pat
SCALE = .62                                  # the shapes below are those of the meme, this much smaller
W, H = 34, 24
LEFT, PAD = 6, 3                             # room around it
OVER = round(23*SCALE + LEFT), round(10.5*SCALE + PAD)      # what of the picture lies right over the head's top

# The five poses of the meme, and when in a pat: a row of circles (x, y, radius)
# from the wrist to the fingertips, the same to the tip of the thumb, and how
# dark the hollow between them is, with its middle
POSES = (
    (.05, ((3, 16, 7), (8, 14.5, 9), (15, 9.5, 5), (22, 8, 3.6), (28, 9.5, 2.9), (33.5, 14.5, 1.3)),
     ((8, 18, 7.5), (14, 21.5, 5), (20, 22.5, 3.6), (26, 23, 2.6)), (0, 19, 14)),
    (.3, ((3, 17, 7), (8, 15.5, 9), (16, 10.5, 4.5), (23, 9.2, 3.2), (29, 11, 2.6), (33.5, 15, 1.4)),
     ((8, 19, 7.5), (13, 23, 4.8), (18, 26.5, 3.8), (21.5, 28, 3.3)), (0, 19, 15)),
    (.48, ((3, 16.5, 7), (8, 14, 9.5), (16, 10, 6), (23, 11, 4), (28, 14, 3), (32.5, 17.5, 1.3)),
     ((8, 18, 8), (14, 22.5, 5), (20, 25, 3.8), (26, 26.5, 3.2)), (0, 19, 15)),
    (.64, ((3, 18, 7), (8, 14, 9.5), (16, 11, 6.5), (22, 10.5, 4.8), (27, 13.5, 3.4), (31, 17.5, 1.5)),
     ((8, 19, 7.5), (14, 21, 5.5), (20, 20.5, 4.3), (28, 18.8, 2.4)), (1, 19, 14.5)),
    (.82, ((3, 16, 7), (8, 12, 9.5), (16, 8, 6.2), (23, 7, 4.3), (28, 10, 2.7), (32, 12.5, 1.3)),
     ((8, 17, 7), (14, 18, 5.5), (20, 16.5, 4.2), (28, 13.5, 2.2)), (1, 19, 11)))


def press(p):
    """How far down a head is, 1 = all the way, at a point of a pat (0 to 1):
    quickly down, a moment there, and up past its own height."""
    p %= 1
    if p < .22:
        return math.sin(p/.22*math.pi/2)
    if p < .42:
        return 1
    if p < .64:
        return 1 - 1.4*(p-.42)/.22
    return -.4*(1 - (p-.64)/.36)


def lift(p):
    """How far the hand is off the head meanwhile, 0 to 1."""
    p %= 1
    return math.sin((p-.45)/.55*math.pi) if p > .45 else 0


def pose(p):
    """The two rows of circles and the hollow at a point of a pat."""
    p = (p-POSES[0][0]) % 1 + POSES[0][0]
    after = [*POSES[1:], (POSES[0][0]+1, *POSES[0][1:])]
    for (t0, *one), (t1, *two) in zip(POSES, after):
        if p <= t1:
            k = (p-t0)/(t1-t0)
            k = k*k*(3-2*k)

            def mix(a, b):
                return tuple(mix(x, y) for x, y in zip(a, b)) if isinstance(a, tuple) else a + (b-a)*k
            return [mix(a, b) for a, b in zip(one, two)]


def limb(circles):
    """{pixel: how far down its side it is, -1 to 1}"""
    spots = {}
    for (x0, y0, r0), (x1, y1, r1) in zip(circles, circles[1:]):
        for i in range(17):
            t = i/16
            cx, cy, r = ((a+(b-a)*t)*SCALE for a, b in ((x0, x1), (y0, y1), (r0, r1)))
            r, cx, cy = max(r, 1.1), cx+LEFT, cy+PAD
            for x in range(max(0, int(cx-r-1)), min(W, int(cx+r+2))):
                for y in range(max(0, int(cy-r-1)), min(H, int(cy+r+2))):
                    if math.hypot(x+.5-cx, y+.5-cy) < r:
                        spots.setdefault((x, y), []).append((abs(x+.5-cx), (y+.5-cy)/r))
    lone = [(x, y) for x, y in spots if sum((x+i, y+j) in spots for i, j in ((0, 1), (0, -1), (1, 0), (-1, 0))) < 2]
    return {spot: min(near)[1] for spot, near in spots.items() if spot not in lone}


def hand(step):
    fingers, thumb, (dark, hx, hy) = pose(step/STEPS)
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    top, low = limb(fingers), limb(thumb)
    spots = {**low, **top}
    for x, y in spots:
        for i, j in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            if (x+i, y+j) not in spots and 0 <= x+i < W and 0 <= y+j < H:
                s.set_at((x+i, y+j), INK)
    for (x, y), v in spots.items():
        tone = 0 if v < -.55 else 1 if v < .3 else 2 if v < .62 else 3
        if (x, y) not in top:
            tone = 4 if v > .8 else tone
        elif x < 13*SCALE + LEFT:            # the back of the hand rounds off into the thumb
            tone = min(tone, 1)
        elif v > .62:                        # inside the hand
            tone = 4
        if dark > .4 and math.hypot(((x+.5-LEFT)/SCALE - hx)/(5.5*dark), ((y+.5-PAD)/SCALE - hy)/(1.7*dark)) < 1:
            tone = 5
        s.set_at((x, y), TONES[tone])
    return s
