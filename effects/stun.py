"""Clockwise dotted halo with a bright leading dot."""

import math
import tui
from .particles import DURATION, overlay

FRAME_TIME = .2
SIDE = 7
EDGE = SIDE - 1
RING = ([(i, 0) for i in range(EDGE)] +
        [(EDGE, i) for i in range(EDGE)] +
        [(EDGE-i, EDGE) for i in range(EDGE)] +
        [(0, EDGE-i) for i in range(EDGE)])


def play(view, who, *, color="#ffd451", duration=DURATION, intensity=8, sfx="debuff"):
    if duration <= 0 or intensity <= 0:
        return
    if sfx:
        tui.sfx(sfx)
    x, y = view._corner(who)
    w, _ = view._size(who)
    x += (w-SIDE)//2
    y = 2*y
    count = min(intensity, len(RING))
    with overlay(view, who) as layer:
        for frame in range(math.ceil(duration/FRAME_TIME)):
            with view.scr.lock:
                layer.clear()
                for i in range(count):
                    dx, dy = RING[(frame+i*len(RING)//count) % len(RING)]
                    view._stamp(layer, x+dx, y+dy, ("1",), color if i else "white")
                view.scr.render()
            view.playout_wait(min(FRAME_TIME, duration-frame*FRAME_TIME))
