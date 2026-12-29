"""Hunter's Mark. The charge runs in live combat, with no arrow flourish."""
from dataclasses import replace

from . import attacks

CHARGE = 1.
DURATION = 6.


def sequence(deadeye):
    reach, _, nock, level, third, most, aim, loose, end = deadeye
    draw = reach, nock, level, third, most
    hold = CHARGE*attacks.SPEED-sum(step.long for step in draw)
    return (*draw, replace(aim, long=hold), loose, end)


def bar(d, x, y, px, age):
    if age > CHARGE+.08:
        return
    filled = min(16, int(age*16/CHARGE+1e-6))
    left, top = x-8*px, y-22*px
    d.fill("#523931", (left, top, 16*px, px))
    if filled:
        d.fill("#ffbf49" if filled < 16 else "#fffcc5", (left, top, filled*px, px))


def reticle(d, x, y, px):
    for i in range(-4, 5):
        for j in range(-4, 5):
            distance = abs(i)+abs(j)
            if distance in (0, 3) or (distance == 4 and not i*j):
                d.fill("#ff4835" if i*j else "#ffe494", (x+i*px, y+j*px, px, px))
