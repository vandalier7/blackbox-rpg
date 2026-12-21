from .particles import DURATION, particles

SHAPES = (("10", "11", "11"), ("01", "11"), ("1", "1"))


def play(view, who, *, color="#ff792e", duration=DURATION, intensity=5, sfx="debuff"):
    particles(view, who, "flame", color, intensity, 5, SHAPES,
              duration=duration, sfx=sfx)
