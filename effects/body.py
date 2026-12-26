"""Effects drawn from the receiver's own pixels, like a small shader.

An effect's draw(body, t) runs about 20 times a second with t going 0..1. It
can recolor the character itself (body.mix, body.shade: any pixel by any
amount) and draw light over it (body.paint). Work with body.left/right/top/
bottom, body.edges(y) and body.outline so it fits every sprite.
"""

import tui
from tui.core import _dim_color


def rgb(color):
    if isinstance(color, tuple):
        return color
    color = _dim_color(color, factor=1)          # names and numbers become #rrggbb
    return tuple(int(color[i:i+2], 16) for i in (1, 3, 5))


def blend(a, b, k):
    return tuple(x+(y-x)*k for x, y in zip(a, b))


def text(color):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in color)


def mix(a, b, k):
    """Color a with k (0..1) of color b in it."""
    return text(blend(rgb(a), rgb(b), k))


def smooth(t):
    t = max(0., min(1., t))
    return t*t*(3-2*t)


def pulse(t, start=.2, end=.25):
    """0 at both ends of the effect, 1 in between."""
    return smooth(t/start)*(1-smooth((t-1+end)/end))


VEILS = 8                        # how many steps of see-through light there are
NIGHT = (8, 8, 20)               # what shaded pixels fade into


class Body:
    """Mini pixels of who, counted from the top left of the picture."""

    def __init__(self, view, who):
        self.view = view
        self.who = who
        self.x, y = view._corner(who)
        self.y = 2*y
        self.w, h = view._size(who)
        self.h = 2*h
        # Clest in the middle of a pose: her body in it, and what a weapon or a hand hides.
        pixels, self.hidden = getattr(view, "_stance", {}).get(id(who), (None, ()))
        self.pixels = pixels or {(x, y): rgb(color) for x, y, color in view._sprite_pixels(view._cells(who))}
        if not self.pixels:                      # no picture: use its whole box
            self.pixels = {(x, y): rgb("gray") for x in range(self.w) for y in range(self.h)}
        self.left = min(x for x, _ in self.pixels)
        self.right = max(x for x, _ in self.pixels)
        self.top = min(y for _, y in self.pixels)
        self.bottom = max(y for _, y in self.pixels)
        self.tall, self.wide = self.bottom-self.top+1, self.right-self.left+1
        self.middle = (self.left+self.right)/2
        self.tops, self._edges = {}, {}          # column -> top pixel, row -> (left, right)
        for x, y in self.pixels:
            self.tops[x] = min(y, self.tops.get(x, y))
            a, b = self._edges.get(y, (x, x))
            self._edges[y] = min(a, x), max(b, x)
        self.outline = [(x, y) for x, y in self.pixels
                        if any((x+dx, y+dy) not in self.pixels
                               for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        self.now, self.layer, self.veils = {}, None, {}

    @property
    def facing(self):
        """1 for who looks to the right, -1 for enemies, who look to the left."""
        return -1 if any(self.who is e for e in self.view.b.enemies) else 1

    def edges(self, y):
        """Leftmost and rightmost pixel of a row (the nearest one with any)."""
        return self._edges[min(self._edges, key=lambda row: abs(row-y))]

    def down(self, y):
        """How far down the body a row is: 0 at the top, 1 at the feet."""
        return (y-self.top)/max(1, self.tall-1)

    # ---- the character itself
    def mix(self, spot, color, k):
        """Turn one pixel of the character k (0..1) towards a color."""
        if k > .02 and spot in self.pixels:
            self.now[spot] = blend(self.now.get(spot, self.pixels[spot]), rgb(color), min(1., k))

    def shade(self, amount):
        """Darken the character. amount(x, y) gives 0..1 for each pixel."""
        for spot in self.pixels:
            self.mix(spot, NIGHT, amount(*spot))

    def show(self, skin, clear=True):
        """Put the recolored pixels on their layer and start afresh."""
        if clear:
            skin.clear()
        for (x, y), color in self.now.items():
            if (x, y) not in self.hidden:
                self.view._stamp(skin, self.x+x, self.y+y, ("1",), text(color))
        self.now = {}

    def away(self, spots, reach):
        """{pixel: steps to the nearest of spots}, up to reach, sprite only."""
        found, edge = {}, {s for s in spots if -reach <= s[0] < self.w+reach
                           and -reach <= s[1] < self.h+reach}
        seen = set(edge)
        for step in range(reach+1):
            found.update((s, step) for s in edge if s in self.pixels)
            edge = {n for x, y in edge for n in ((x+1, y), (x-1, y), (x, y+1), (x, y-1))}-seen
            seen |= edge
        return found

    # ---- light over it
    def paint(self, x, y, color, k=1):
        """Light on one pixel. k: how solid it is, for glass and soft edges."""
        step = min(VEILS, round(k*VEILS))
        if step <= 0:
            return
        if step < VEILS and step not in self.veils:
            self.veils[step] = self.view._layer()        # (only the effects that need one)
        layer = self.layer if step == VEILS else self.veils[step]
        self.view._stamp(layer, self.x+x, self.y+y, ("1",), color)


def animate(view, who, draw, duration, sfx):
    """Play draw on who, or on several fighters at once (a tuple)."""
    if duration <= 0:
        return
    if sfx:
        tui.sfx(sfx)
    bodies = [Body(view, one) for one in (who if isinstance(who, tuple) else (who,))]
    frames = max(8, round(duration*20))
    skin = view._layer()
    skin.unlit = True                            # (a window gives it no glow)
    veils = {}                                   # strength -> its layer of see-through light
    layer = view._layer()
    for body in bodies:
        body.layer, body.veils = layer, veils
    try:
        for frame in range(frames):
            with view.scr.lock:
                layer.clear()
                layer.opacity = 1.
                skin.clear()
                for veil in veils.values():
                    veil.clear()
                for body in bodies:
                    draw(body, frame/(frames-1))
                    body.show(skin, clear=False)
                for step, veil in veils.items():
                    veil.opacity = layer.opacity*step/VEILS
                view.scr.render()
            view.playout_wait(duration/frames)
    finally:
        for one in (layer, *veils.values()):
            view.scr.remove(one)
        view.scr.remove(skin)
        view.scr.render()
