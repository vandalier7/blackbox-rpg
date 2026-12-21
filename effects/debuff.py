from .particles import DURATION, particles

SHAPES = (("1",), ("1", "1"))


def play(view, who, *, color="magenta", duration=DURATION, intensity=5, sfx="debuff"):
    particles(view, who, "drip", color, intensity, 3, SHAPES,
              duration=duration, sfx=sfx)
