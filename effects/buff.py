from .particles import DURATION, particles, SPARKS

SHAPES = SPARKS


def play(view, who, *, color="cyan", duration=DURATION, intensity=5, sfx="buff"):
    particles(view, who, "rise", color, intensity, 3, SHAPES,
              duration=duration, sfx=sfx)
