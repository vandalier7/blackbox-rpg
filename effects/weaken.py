"""Two staggered downward chevrons."""
import tui
from .particles import DURATION, overlay

CHEVRON = ("10001", "11011", "11111", "01110", "00100")


def play(view, who, *, color="#924bc3", duration=DURATION, intensity=2, sfx="debuff"):
    if duration <= 0 or intensity <= 0:
        return
    if sfx:
        tui.sfx(sfx)
    x, y = view._corner(who)
    w, h = view._size(who)
    with overlay(view, who) as layer:
        for i in range(16):
            with view.scr.lock:
                layer.clear()
                for j in range(2):
                    t = i - 3*j
                    if 0 <= t < 13:
                        left = x + round((w-5)*(.15+.7*j))
                        top = 2*y + (2*h-5)//2 + j*3 - 2
                        view._stamp(layer, left, top + min(3, t//2)-3, CHEVRON, color)
                layer.opacity = min(1., (i+1)/3, (16-i)/4)
                view.scr.render()
            view.playout_wait(duration/16)
