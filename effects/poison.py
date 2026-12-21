from .particles import DURATION, particles

SHAPES = (("010", "101", "010"), ("11", "11"), ("1",))


def play(view, who, *, color="#a3ef44", duration=DURATION, intensity=5, sfx="debuff"):
    particles(view, who, "bubble", color, intensity, 5, SHAPES,
              duration=duration, sfx=sfx)
