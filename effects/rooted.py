"""Crooked roots grow up around the receiver's feet."""
import tui
from .particles import DURATION, overlay

ROOTS = (
    ("10", "10", "10", "11", "01", "01", "011"),
    ("00010", "00010", "00110", "01100", "01100", "11100", "11110", "01111", "00111", "00011"),
    ("001", "001", "011", "010", "110"),
    ("00001", "00001", "00001", "00001", "00011", "00110", "01110", "11100", "11000"),
)


def play(view, who, *, color="#fff450", duration=DURATION, intensity=4, sfx="debuff"):
    if duration <= 0 or intensity <= 0:
        return
    if sfx:
        tui.sfx(sfx)
    x, y = view._corner(who)
    w, h = view._size(who)
    with overlay(view, who) as layer:
        for i in range(20):
            with view.scr.lock:
                layer.clear()
                for j, mask in enumerate(ROOTS):
                    rows = min(len(mask), i+1-(j%2))
                    if rows:
                        left = x + round((w+2)*j/3) - len(mask[-1])//2 - 1
                        view._stamp(layer, left, 2*(y+h)-rows+(j==1), mask[-rows:], color)
                layer.opacity = min(1., (20-i)/5)
                view.scr.render()
            view.playout_wait(duration/20)
