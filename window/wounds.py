"""Bleeding for real-time fights. The owner wants little blood: no wound, only a
reddish moment and a few drops whenever it hurts."""
import pygame

BLOOD, DEEP = (226, 60, 74), (150, 28, 48)


def flush(picture, beat):
    """Somebody's picture turns a little red, changed in place. beat: seconds
    since it last hurt."""
    k = max(0, 1-beat/.3)
    if k:
        picture.fill((255, round(255-95*k), round(255-90*k), 255), special_flags=pygame.BLEND_RGBA_MULT)


def drip(d, x, y, px, beat, side):
    """A few drops that fall from it whenever it hurts."""
    if beat >= .42:
        return
    for far, up in (9, 9), (7, 5), (4, 11):
        q = beat/.42
        i = side*(5+far*q)
        z = 7+up*4*q*(1-q)-7*q*q
        pygame.draw.rect(d, BLOOD if q < .6 else DEEP, (x+round(i*px), y-round(z*px), px, px))
