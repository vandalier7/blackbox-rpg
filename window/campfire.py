"""The window's campfire: a ring of stones with a fire inside.

Drawn at the game's own pixel size, one color per pixel (None = see-through).
The terminal version keeps images/firepit-7.png.
"""
import math

FRAMES, WIDTH, HEIGHT = 8, 20, 14
FLAME = ((150, 44, 24), (214, 88, 28), (240, 150, 48), (250, 214, 120))    # edge to core
SPARK, DYING = (226, 130, 50), (150, 60, 34)
STONES = {"a": (92, 90, 98), "b": (122, 120, 128), "c": (62, 60, 70)}
BACK = ("..aa.ab.aa..",)
FRONT = (".bb..........bb.",
         "baac........baac",
         "aacbb.bbb.bbaacc",
         ".ccaacaaacaaccc.")
TONGUES = ((7.5, 10, 6, 2.2, 2), (12.8, 10, 5, 2, 4), (10, 11, 10, 3.2, 0))  # middle, foot, height, half width, sway


def put(grid, x, y, color):
    if 0 <= x < WIDTH and 0 <= y < HEIGHT:
        grid[y][x] = color


def stones(grid, left, top, rows):
    for y, row in enumerate(rows, top):
        for x, key in enumerate(row, left):
            if key != ".":
                put(grid, x, y, STONES[key])


def tongue(grid, turn, middle, foot, height, half, sway):
    """One flame; turn (0 to 2 pi) moves it through its loop."""
    height *= 1 + .12 * math.sin(turn + sway)
    for up in range(int(height) + 1):
        v = up / height
        wide = max(.5, half * (min(1, .72 + v * 1.4) if v < .2 else (1 - (v - .2) / .8) ** .8))
        center = middle + math.sin(turn - v * 3.4 + sway) * v * 1.5
        for x in range(WIDTH):
            off = abs(x + .5 - center) / wide
            if off <= 1:
                heat = (1 - off) * .75 + (1 - v) * .55
                put(grid, x, foot - up, FLAME[(heat >= .34) + (heat >= .62) + (heat >= .98)])


def frame(t):
    grid = [[None] * WIDTH for _ in range(HEIGHT)]
    stones(grid, 4, 9, BACK)
    for flame in TONGUES:
        tongue(grid, t / FRAMES * math.tau, *flame)
    stones(grid, 2, 10, FRONT)
    if t < 5:
        put(grid, 9 + t // 2 % 2, 4 - t, SPARK if t < 3 else DYING)
    return grid


def cells():
    """Every frame as the cells that Panel.image and the sprites take."""
    import pixelart
    import tui
    clear = (0, 0, 0, 0)
    frames = [pixelart.PixelImage(WIDTH, HEIGHT, [[(*c, 255) if c else clear for c in row] for row in frame(t)])
              for t in range(FRAMES)]
    return tui.load_frames(pixelart.Animation(frames), 1, "color")
