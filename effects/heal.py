"""Staggered crosses rendered by the blocking effect layer."""

import math
import tui
from .particles import DURATION, overlay

HEAL_CROSS = ("00100", "00100", "11111", "00100", "00100")
SMALL_CROSS = ("010", "111", "010")
HEAL_STAGGER = 0.2           # seconds before the second cross
HEAL_RISE_SPEED = 10.5         # mini pixels per second


def play(view, who, *, color="#62ff91", duration=DURATION, intensity=2,
         sfx=None, stagger=HEAL_STAGGER, speed=HEAL_RISE_SPEED):
    if duration <= 0 or intensity <= 0:
        return
    if sfx:
        tui.sfx(sfx)
    p, row, col = view._pos(who)
    w, h = view._size(who)
    shape = SMALL_CROSS if w <= 8 else HEAL_CROSS
    stride = len(shape[0])+1
    columns = min(intensity, max(1, (w+1)//stride))
    x = p.x+p.ix+col+max(0, (w-columns*stride+1)//2)
    top = 2*(p.y+p.ix)
    start_y = top+2*min(row+h, p.ih)-len(shape)
    total = duration
    stagger = min(stagger, total/intensity)
    lifetime = total-(intensity-1)*stagger
    frames = math.ceil(total*25)
    with overlay(view, who) as layer:
        for f in range(frames):
            with view.scr.lock:
                layer.clear()
                for i in range(intensity):
                    age = f*total/frames-i*stagger
                    if 0 <= age < lifetime:
                        py = max(top, start_y-int(age*speed))
                        view._stamp(layer, x+(i%columns)*stride, py, shape, color)
                view.scr.render()
            view.playout_wait(total/frames)
