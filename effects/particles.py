"""Shared mini-pixel renderer. All timing follows battle playout speed."""

from contextlib import contextmanager
import math
import random

import tui
from tui.core import _dim_color


def shade_target(view, who, layer):
    x, y = view._corner(who)
    for dx, dy, color in view._sprite_pixels(view._cells(who)):
        view._stamp(layer, x+dx, 2*y+dy, ("1",), _dim_color(color, factor=.75))


@contextmanager
def overlay(view, who):
    """Dim the receiver only, keeping the source artwork untouched."""
    shade = view._layer()
    shade.terminal_only = True     # (a window's effects glow instead)
    try:
        shade_target(view, who, shade)
        layer = view._layer()
        try:
            yield layer
        finally:
            view.scr.remove(layer)
    finally:
        view.scr.remove(shade)
        view.scr.render()


SPARKS = (("1",), ("11",), ("010", "111", "010"))
FRAME_TIME = .035
DURATION = 1.0


def particles(view, who, kind="burst", color="yellow", n=8, frames=4,
              shapes=SPARKS, *, duration=None, sfx=None):
    if duration is None:
        duration = frames*FRAME_TIME
    if n <= 0 or frames <= 0 or duration <= 0:
        return
    try:
        cx, cy = view._centre(who)
        x0, y0 = view._corner(who)
        w, h = view._size(who)
    except (KeyError, AttributeError):
        return
    if sfx:
        tui.sfx(sfx)
    rng = random.Random()
    seeds = [(x0+rng.randrange(max(1, w)), 2*y0+rng.randrange(max(1, 2*h)),
              rng.random()*math.tau, rng.choice(shapes)) for _ in range(n)]
    with overlay(view, who) as layer:
        steps = max(frames, round(duration*20))
        for step in range(steps):
            f = 1 + step*(frames-1)/max(1, steps-1)
            with view.scr.lock:
                layer.clear()
                for sx, sy, angle, mask in seeds:
                    if kind == "burst":
                        x, y = cx+round(math.cos(angle)*f*2), 2*cy+round(math.sin(angle)*f*2)
                    elif kind == "rise":
                        x, y = sx, sy-round(f*2)
                    elif kind == "bubble":
                        x, y = sx+round(math.sin(angle+f)), sy-round(f)
                    elif kind == "flame":
                        x, y = sx+round(math.sin(angle+f*2)), sy-round(2*f)
                        if f == frames:
                            mask = ("1",)
                    else:
                        x, y = sx, sy+round(f)
                    view._stamp(layer, x, y, mask, rng.choice((color, color, "white")))
                view.scr.render()
            view.playout_wait(duration/steps)
