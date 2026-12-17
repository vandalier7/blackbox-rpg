"""tui.images - pixel-art images in panels (needs pixelart.py)."""

import math
import os
import random
import shutil
import sys
import textwrap
import threading
import time

IS_WIN = os.name == "nt"
if IS_WIN:
    import msvcrt
else:
    import select
    import termios
    import tty

from .core import INHERIT, _centered
from .panel import Panel

# ---------------------------------------------------------------- images

def load_image(source, scale=1, mode="grey"):
    """Path or pixelart.PixelImage -> cell grid (first frame if animated).
    Needs pixelart.py. mode: 'bw', 'grey' (default) or 'color'.
    Transparent pixels show the background of whatever is behind them."""
    return load_frames(source, scale, mode)[0]


def load_frames(source, scale=1, mode="grey"):
    """Path, pixelart.PixelImage or pixelart.Animation -> list of cell
    grids, one per frame. name-N.png files are split into N frames."""
    import pixelart
    if isinstance(source, str):
        source = pixelart.load_animation(source)
    if isinstance(source, pixelart.PixelImage):
        source = pixelart.Animation([source])
    return [pixelart.to_cells(f, mode, transparent_bg=INHERIT)
            for f in source.scaled(scale).frames]


def image_panel(screen, source, x=None, y=None, title=None, scale=1,
                mode="grey", border="single", padding=0, layout=None,
                frame_ms=100, **panel_kw):
    """A panel sized to fit an image (a path, pixelart.PixelImage or
    pixelart.Animation). Animated files (name-N.png) play automatically.
    With no x/y it is centered and stays centered when the window resizes.
    mode: 'bw', 'grey' (default) or 'color'."""
    import pixelart
    frames = load_frames(source, scale, mode)
    if isinstance(source, pixelart.Animation):
        frame_ms = source.frame_ms
    cells = frames[0]
    pad = padding
    b = 2 if border else 0
    w = max((len(r) for r in cells), default=0) + b + pad * 2
    h = len(cells) + b + pad * 2
    if title:
        w = max(w, len(title) + 4)
    if layout is None:
        if x is None or y is None:
            layout = lambda c, r: (*_centered(c, r, w, h), w, h)
        else:
            layout = lambda c, r: (x, y, w, h)
    still = len(frames) == 1
    p = Panel(screen, 0, 0, w, h, title=title, border=border, layout=layout,
              on_draw=(lambda p: p.image(cells, align="center")) if still
              else None, **panel_kw)
    if not still:
        p.play(frames, frame_ms, align="center")
    return p
