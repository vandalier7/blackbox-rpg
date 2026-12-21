"""Two separated blood drops falling over the receiver."""

import tui
from .particles import DURATION, overlay

DROP = ("010", "010", "111", "111", "010")


def play(view, who, *, color="#ff394d", duration=DURATION, intensity=2, sfx="debuff"):
    if duration <= 0 or intensity <= 0:
        return
    if sfx:
        tui.sfx(sfx)
    x, y = view._corner(who)
    w, h = view._size(who)
    travel = max(3, 2*h-len(DROP)-1)
    with overlay(view, who) as layer:
        frames = max(8, round(duration*20))
        for frame in range(frames):
            with view.scr.lock:
                layer.clear()
                for i in range(intensity):
                    px = x+round((i+.5)*w/intensity-1.5)
                    py = 2*y+i%2+round(travel*(frame/(frames-1))**2)
                    view._stamp(layer, px, py, DROP, color)
                view.scr.render()
            view.playout_wait(duration/frames)
