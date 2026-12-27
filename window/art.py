"""The high-res layer.

A screen leaves art on one of its layers: layer.art is a list of dicts, placed
in that layer's cells (fractions are fine). It goes beneath the text, or on
top of it with "over": True. Boxes above it are solid. To make one see-through
set its layer.glass: 0 is clear, 1 is solid, between is dark glass. Text given
a background color, like a selected line, keeps it either way.
Scene is a snapshot the window can draw while the game goes on.

kinds: "field"  sky and ground over the whole layer; look: a name in FIELDS;
                horizon: its row,
                clear: rows at the top without stars (they look like dots in text)
       "land"   an area as tilted blocks over its scenery (window/land.py);
                testcontent/isomap.py builds it
       "town"   a city as tilted blocks with its buildings (window/town.py)
       "world"  the whole world as small tilted blocks (window/atlas.py)
       "scene"  the scenery of one kind of patch alone, as a picture on a
                panel or on its first rows
       "front"  the main menu's buttons over a "scene" (window/front.py);
                testcontent/mainmenu.py builds it
       "slots"  the saves on the first menu, each with Clest in its patch
                (window/slots.py); testcontent/slotmenu.py builds it
       "arena"  a battlefield (window/arena.py), one for each kind of patch
       "home"   the Lotus from inside or outside, with whoever walks there
                (window/home.py); testcontent/homehud.py builds it
       "bloom"  the Lotus's levels and their rewards (window/bloom.py)
       "sprite" cells (a character picture), drawn as real pixels, the ones
                further down in front
       "debris" what hits leave on the ground (window/debris.py), behind or in
                front of each sprite by where it is on the ground. unit: how
                many of its pixels are in a cell
       "meter"  HP and a second bar under a sprite
       "statuses" status pictures in a row, each with a number in its corner
       "arrow"  whose turn it is, or the target
       "pop"    a number that floats up
       "paper"  a terminal panel's background, for a panel with pictures
       "portrait" a sprite at half size; "icon_at" a picture beside a word
       "figure" Clest with what she has equipped, in the middle of her box
       "swoop"  a card flying across the whole screen; at: 0 to 1, which its
                owner moves on (no new picture needed: it is read every frame)
       "speed"  the speed bar: value 1 is full, more is spillover. A wave pushes
                it up; drain: how much of a full bar the boost has used
       "bar"    a flat bar in the middle of its row; key: what it belongs to
"""

import math
import os
import random
import time

import pygame

import icons
import status_icons
from tui import core
from . import hats, moves, wield
from .text import PAPER, rgb


HUD = ("paper", "portrait", "figure", "bar", "icon_at", "swoop", "speed")
# The looks a "field" can have. To add one, copy an entry and change it.
# dim makes all of it darker: it stays behind what matters.
FIELDS = {
    "night": {"sky": ((7, 9, 24), (22, 27, 62), (58, 50, 98)),      # top to horizon
              "hills": ((31, 32, 70), (23, 25, 54)),                # far, near
              "ground": ((34, 40, 72), (19, 22, 42)),               # far, near
              "lines": (96, 124, 190), "light": (54, 58, 116),
              "mist": (150, 165, 215), "stars": ((8, 10, 20), (112, 120, 146)),
              "clouds": None, "dim": .42},
    "day": {"sky": ((44, 84, 128), (70, 112, 148), (128, 150, 152)),
            "hills": ((72, 104, 112), (52, 84, 74)),
            "ground": ((76, 100, 66), (34, 50, 38)),
            "lines": (150, 178, 120), "light": (44, 40, 22),
            "mist": (205, 215, 205), "stars": None,
            "clouds": (214, 226, 232), "dim": .5},
    "dawn": {"sky": ((40, 62, 112), (104, 100, 154), (206, 140, 164)),
             "hills": ((92, 82, 116), (58, 62, 88)),
             "ground": ((82, 88, 92), (32, 42, 48)),
             "lines": (170, 160, 170), "light": (56, 40, 44),
             "mist": (232, 204, 206), "stars": ((30, 32, 52), (92, 92, 116)),
             "clouds": (232, 180, 178), "dim": .46,
             "bright": {"stars": ((120, 116, 160), (214, 206, 226))}},
    "dusk": {"sky": ((34, 26, 70), (104, 48, 92), (214, 104, 54)),
             "hills": ((88, 46, 78), (52, 32, 58)),
             "ground": ((86, 58, 58), (34, 26, 38)),
             "lines": (190, 130, 110), "light": (92, 44, 14),
             "mist": (210, 150, 130), "stars": ((24, 18, 40), (100, 90, 104)),
             "clouds": (196, 104, 104), "dim": .44,
             "bright": {"stars": ((130, 62, 104), (230, 190, 190))}},
}
WHOLE = ("scene", "paper")   # these leave nothing of their layer uncovered
SOLID = 1                    # boxes hide the art unless they ask for less

# Damage numbers move in few, held frames, like the sprites.
POP_FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images", "fonts", "RacingSansOne-Regular.ttf")
POP_TALL, POP_THIN = 3, .1       # a settled digit's height, and what its strokes lose on each side (in cells)
POP_EDGE, POP_SOFT, POP_SHADE = .24, .12, .18   # its outline: how wide, how soft (in cells), how dark (of its color)
POP_LAP = .06               # how far each digit reaches over the one before it (in cells)
POP_PEAK, POP_CRIT = 1.35, 2.6   # how far past that size they swell
POP_FRAME = .08              # seconds a frame is held; each digit starts one frame after the last
POP_RISE, POP_PUSH = .6, .6  # float up (in cells); how much a swollen digit pushes the others aside
POP_SHAKE = 1.1             # how far a crit's digits shake at the peak (in cells)
POP_BLUR, POP_GHOSTS = .5, 12    # how much of the last jump is smeared, and in how many steps


def popped(frame, peak):
    """A digit's size at a frame: nothing, growing, the peak, nearly settled, 1.
    A crit is big for a single frame."""
    if frame < 0:
        return 0
    poses = (.8, peak) if peak >= POP_CRIT else (.5*peak, peak, 1 + .2*(peak-1))
    return poses[frame] if frame < len(poses) else 1


def ring(reach):
    """Steps all around a spot, that far away."""
    return [(round(reach*math.cos(a*math.pi/12)), round(reach*math.sin(a*math.pi/12))) for a in range(24)]


def soften(picture, reach):
    """A premultiplied picture, blurred. (Plain pygame has no blur of its own.)"""
    steps = range(-2*reach, 2*reach+1)
    parts = [math.exp(-(k/reach)**2/2) for k in steps]
    for across, down in ((1, 0), (0, 1)):
        out = pygame.Surface(picture.get_size(), pygame.SRCALPHA)
        for k, part in zip(steps, parts):
            faint = picture.copy()
            faint.fill((round(255*part/sum(parts)),)*4, special_flags=pygame.BLEND_RGBA_MULT)
            out.blit(faint, (k*across, k*down), special_flags=pygame.BLEND_RGBA_ADD)
        picture = out
    return picture


def shaking(frame, digit, peak):
    """Where the shake has a crit's digit at a frame (in cells): side to side,
    neighbours against each other. Only as long as it is swollen."""
    reach = POP_SHAKE * max(0, popped(frame, peak)-1) / (peak-1)
    return reach * (-1)**(frame+digit), reach * .5 * (1, -1, -1, 1)[(frame+2*digit) % 4]


class Scene:
    """What to draw: boxes with their art, effect pixels, and glass."""

    def __init__(self, screen):
        self.hosts, self.pixels, self.glass = [], [], []
        self.tints = []                      # recolored sprite pixels: they give no light
        layers = [l for l in screen.layers if l.visible and not l.terminal_only]
        self.shift, self.band = (0, 0), None
        if not any(l.art for l in layers):
            return
        effect = screen.frame_effect
        if hasattr(effect, "shift"):
            self.shift, self.band = effect.shift, effect.band
        cols, rows = screen.size()
        # How dark the pane over the art is at every cell. 1 hides the art.
        dark = [[1.0] * cols for _ in range(rows)]
        started = False
        for layer in layers:
            art = layer.art() if callable(layer.art) else layer.art
            edge = getattr(layer, "ix", 0)
            if callable(layer.art):
                edge = 0                     # (its paper goes under its border too)
            beneath = any(not item.get("over") for item in art or ())
            if art:
                started = True
                if (layer.x <= 0 and layer.y <= 0 and layer.x+layer.w >= cols and layer.y+layer.h >= rows
                        and any(item["kind"] in WHOLE and not item.get("rows") for item in art)):
                    self.hosts.clear()       # nothing beneath it can be seen
                self.hosts.append(((layer.x+edge, layer.y+edge, layer.w-2*edge, layer.h-2*edge),
                                   list(art)))
            if not started:
                continue
            if layer.spotlight is not None:  # only what it points at stays lit
                sx, sy, sw, sh, light = layer.spotlight
                dark = [[v if sx <= x < sx+sw and sy <= y < sy+sh else 1 - (1-v)*light
                         for x, v in enumerate(row)] for y, row in enumerate(dark)]
            if layer.dim_below:
                dark = [[1 - (1-v)*.35 for v in row] for row in dark]
            if isinstance(layer, core.PixelOverlay):
                if layer.opacity > 0:
                    dots = self.tints if getattr(layer, "unlit", False) else self.pixels
                    dots += [(layer.x+x, (layer.y+row)*2 + half, color, layer.opacity)
                             for (x, row), pair in layer.pixels.items()
                             for half, color in enumerate(pair)
                             if color is not core._UNPAINTED]
                continue
            pane = layer.glass if layer.glass is not None else 0 if beneath else SOLID
            x0, x1 = max(0, layer.x), min(cols, layer.x+layer.w)
            if x0 >= x1:
                continue
            for y in range(max(0, layer.y), min(rows, layer.y+layer.h)):
                cells = layer.grid[y-layer.y][x0-layer.x:x1-layer.x]
                row = dark[y]
                if beneath:                  # its own art lies right under it
                    row[x0:x1] = [1.0] * (x1-x0)     # (but not under its border)
                    if layer.y+edge <= y < layer.y+layer.h-edge:
                        inner = max(x0, layer.x+edge), min(x1, layer.x+layer.w-edge)
                        row[inner[0]:inner[1]] = [pane] * max(0, inner[1]-inner[0])
                elif None in cells:
                    row[x0:x1] = [v if cell is None else 1 - (1-v)*(1-pane)
                                  for v, cell in zip(row[x0:x1], cells)]
                elif pane:
                    row[x0:x1] = [1 - (1-v)*(1-pane) for v in row[x0:x1]]
        if screen.brightness < 1:
            light = max(0, screen.brightness)
            dark = [[1 - (1-v)*light for v in row] for row in dark]
        self.glass = panes(dark)


def panes(dark):
    """Equal neighbours joined into [(x, y, w, h, darkness)]."""
    out, open_ = [], {}
    for y, row in enumerate(dark):
        runs, start = {}, 0
        for x in range(1, len(row)+1):
            if x == len(row) or row[x] != row[start]:
                if row[start] > 0:
                    runs[start, x, row[start]] = y
                start = x
        for key in [k for k in open_ if k not in runs]:
            out.append((key[0], open_[key], key[1]-key[0], y-open_[key], key[2]))
            del open_[key]
        for key in runs:
            open_.setdefault(key, y)
    out += [(k[0], y, k[1]-k[0], len(dark)-y, k[2]) for k, y in open_.items()]
    return out


def glow(radius, color, strength=1.0, _made={}):
    """A soft round light to add onto the picture."""
    key = radius, color, round(strength, 1)
    s = _made.get(key)
    if s is None:
        small = pygame.Surface((96, 96))
        for r in range(48, 0, -1):
            k = (1 - r/48) ** 2 * strength
            pygame.draw.circle(small, tuple(min(255, int(v*k)) for v in color), (48, 48), r)
        s = pygame.transform.smoothscale(small, (max(2, radius*2),)*2)
        if len(_made) > 300:
            _made.clear()
        _made[key] = s
    return s


def mix(a, b, k):
    return tuple(round(x + (y-x)*k) for x, y in zip(a, b))


class Painter:
    """Draws scenes. Remembers bar lengths and positions between frames so
    everything moves smoothly at the window's own speed."""

    def __init__(self, grid):
        self.grid = grid
        self.state = {}
        self.sprites = {}
        self.fields = {}
        self.icons, self.written = {}, {}
        self.speeds = {}             # speed bar -> [from, to, when it changed]
        self.seen = {}               # (who, status) -> (number, when it changed)
        self.sheet = None
        self.shake = None            # a heavy hit (attacks.Shake), until it is over
        self.lands = self.towns = self.arenas = self.atlas = self.homes = self.blooms = self.stages = self.fronts = self.dealt = self.saves = None
        self.last = time.monotonic()

    def draw(self, target, scene, now):
        """Art, then dark glass, then the text, then art that goes over it."""
        dt = min(.1, now - self.last)
        self.last = now
        cw, ch = self.grid.cw, self.grid.ch
        still = bool(scene.pixels)           # effects are aimed at resting sprites
        for over in (False, True):
            for (x, y, w, h), items in scene.hosts:
                area = pygame.Rect(x*cw, y*ch, w*cw, h*ch)
                target.set_clip(area)
                debris = next((item for item in items if item["kind"] == "debris"), None)
                for kind in ("land", "town", "world", "scene", "arena", "home", "stage", "bloom", "field", "sprite", "meter", "statuses", "arrow", *HUD, "front", "slots", "cards", "pop"):
                    if kind == "sprite" and debris and not over:
                        self.crowd(target, area, items, debris, still, now, dt)
                        continue
                    for item in items:
                        if item["kind"] == kind and bool(item.get("over")) == over:
                            if still:
                                item = dict(item, still=True)
                            getattr(self, kind)(target, area, item, now, dt)
            target.set_clip(None)
            if over:
                break
            lifted = any(item["kind"] == "acting" and item["act"].lit for _, items in scene.hosts for item in items)
            if not lifted:
                self.effects(target, scene, now)
            for x, y, w, h, k in scene.glass:
                self.pane(target, (x*cw, y*ch, w*cw, h*ch), k)
            self.grid.put(target)
            for (x, y, w, h), items in scene.hosts:      # her attack: nothing cuts it off, no box and no bar
                for item in items:
                    if item["kind"] == "acting":
                        area = pygame.Rect(x*cw, y*ch, w*cw, h*ch)
                        self.acting(target, area, item, now, dt)
                        debris = next((other for other in items if other["kind"] == "debris"), None)
                        if debris:           # (what lies nearer than her goes over her)
                            near = self.before(items, debris, now)
                            self.debris(target, area, debris, now, near)
            if lifted:                       # (a buff plays on her while she poses: over her, not under)
                target.set_clip(None)
                self.effects(target, scene, now)
            if scene.shift != (0, 0) or scene.band:
                self.jolt(target, scene)

    def effects(self, target, scene, now):
        """The mini pixels of the effects."""
        for px, py, color, opacity in scene.tints:
            self.spark(target, px, py, color, opacity, now, False)
        # All the light first: on top of its neighbours it would show as a grid.
        for lit in (True, False):
            for px, py, color, opacity in scene.pixels:
                if not lit or len(scene.pixels) < 260:     # (big effects are bright enough)
                    self.spark(target, px, py, color, opacity, now, lit)

    def shaken(self, display, now):
        """A heavy hit (attacks.Shake) moves the finished picture, all of it.
        Returns whether it did."""
        off = self.shake and self.shake.at(now)
        if not off:
            self.shake = None
            return False
        old = display.copy()
        display.fill(PAPER)
        display.blit(old, [round(v*self.grid.cw) for v in off])
        return True

    def jolt(self, target, scene):
        """A critical hit: the whole picture jumps, with a white band."""
        cw = self.grid.cw
        dx, dy = scene.shift
        if dx or dy:
            old = target.copy()
            target.fill(PAPER)
            target.blit(old, (dx*cw, dy*2*cw))
        if scene.band:
            top, bottom = scene.band
            target.fill((255, 255, 255), (0, top*2*cw, target.get_width(), (bottom-top)*2*cw))

    def pane(self, target, rect, k):
        if k >= 1:
            target.fill(PAPER, rect)
            return
        size = rect[2:]
        if self.sheet is None or self.sheet.get_width() < size[0] or self.sheet.get_height() < size[1]:
            old = self.sheet.get_size() if self.sheet else (0, 0)
            self.sheet = pygame.Surface((max(size[0], old[0]), max(size[1], old[1]))).convert()
            self.sheet.fill(PAPER)
        self.sheet.set_alpha(round(255*k))
        target.blit(self.sheet, rect[:2], (0, 0, *size))

    # ---- ahead of time (loading.py)
    def open(self):
        """Everyone who makes pictures, before a second thread asks for them."""
        from .arena import Arenas
        from .atlas import Atlas
        from .cutscene import Stages
        from .home import Homes
        from .land import Land
        from .slots import Slots
        from .town import Town
        self.saves = self.saves or Slots(self)
        self.homes, self.stages = self.homes or Homes(self), self.stages or Stages(self)
        self.lands, self.towns = self.lands or Land(self), self.towns or Town(self)
        self.arenas, self.atlas = self.arenas or Arenas(self), self.atlas or Atlas(self)

    def sign(self, item, size):
        """What an item's pictures are made from: equal signs, equal pictures."""
        kind = item["kind"]
        return (self.lands.sign if kind == "land" else self.towns.sign if kind == "town" else
                self.atlas.sign if kind == "world" else self.lands.view_sign if kind == "scene" else
                self.homes.sign if kind == "home" else self.saves.sign if kind == "slots" else self.stages.sign if kind == "stage" else self.arenas.sign)(item, size)

    def sign_of_life(self, target, since):
        """A small lotus that bobs in the dark while pictures are made."""
        from .land import Pixels
        px = max(1, self.grid.cw // 2)
        p = Pixels(15, 14, True)
        self.lands.big_lotus(p, 7, 10 + 2*math.sin(since*6), "day", since*4)
        k = min(1, since*4) * .8
        p.s.fill((round(255*k),)*3 + (255,), special_flags=pygame.BLEND_RGBA_MULT)
        big = pygame.transform.scale(p.s, (p.w*px, p.h*px))
        target.blit(big, big.get_rect(center=target.get_rect().center))

    def prepare(self, item, size):
        """Makes an item's pictures, a piece at a time."""
        kind = item["kind"]
        return (self.lands.prepare if kind == "land" else self.towns.prepare if kind == "town" else
                self.atlas.prepare if kind == "world" else self.lands.prepare_view if kind == "scene" else
                self.homes.prepare if kind == "home" else self.saves.prepare if kind == "slots" else self.stages.prepare if kind == "stage" else self.arenas.grounds)(item, size)

    def land(self, target, area, item, now, dt):
        """A map's tilted land (land.py)."""
        if self.lands is None:
            from .land import Land
            self.lands = Land(self)
        self.lands.draw(target, area, item, now, dt)

    def town(self, *what):
        """A city (town.py)."""
        if self.towns is None:
            from .town import Town
            self.towns = Town(self)
        if what:
            self.towns.draw(*what)
        return self.towns

    def world(self, target, area, item, now, dt):
        """The world map (atlas.py)."""
        if self.atlas is None:
            from .atlas import Atlas
            self.atlas = Atlas(self)
        self.atlas.draw(target, area, item, now, dt)

    def scene(self, target, area, item, now, dt):
        """The scenery of one kind of patch (land.py, Land.view)."""
        if self.lands is None:
            from .land import Land
            self.lands = Land(self)
        self.lands.view(target, area, item, now)

    def front(self, target, area, item, now, dt):
        """The main menu (front.py)."""
        if self.fronts is None:
            from .front import Front
            self.fronts = Front(self)
        self.fronts.draw(target, area, item, now, dt)

    def slots(self, target, area, item, now, dt):
        """The saves on the first menu (slots.py)."""
        if self.saves is None:
            self.open()
        self.saves.draw(target, area, item, now, dt)

    def deck(self):
        if self.dealt is None:
            from .cards import Cards
            self.dealt = Cards(self)
        return self.dealt

    def cards(self, target, area, item, now, dt):
        """Explore's cards (cards.py)."""
        self.deck().draw(target, area, item, now, dt)

    def arena(self, target, area, item, now, dt):
        """A battlefield (arena.py)."""
        if self.arenas is None:
            from .arena import Arenas
            self.arenas = Arenas(self)
        self.arenas.draw(target, area, item, now)

    def home(self, target, area, item, now, dt):
        """The Lotus, inside or outside (home.py)."""
        if self.homes is None:
            from .home import Homes
            self.homes = Homes(self)
        with hats.off():                     # (at home she takes it off)
            self.homes.draw(target, area, item, now, dt)

    def stage(self, target, area, item, now, dt):
        """A cutscene (cutscene.py)."""
        if self.stages is None:
            self.open()
        self.stages.draw(target, area, item, now, dt)

    def skip_bar(self, target, full):
        """Fills while Esc is held during a talk (Window.skipping)."""
        cw, ch = self.grid.cw, self.grid.ch
        box = pygame.Rect(target.get_width() - 32*cw, ch, 30*cw, 3*ch)
        target.fill(PAPER, box)
        pygame.draw.rect(target, (110, 110, 118), box.inflate(-cw, -ch), 1)
        label = self.words("Skip", (240, 240, 240), 1)
        target.blit(label, label.get_rect(midleft=(box.x + 2*cw, box.centery)))
        bar = pygame.Rect(box.x + 8*cw, box.centery - cw//2, 20*cw, cw)
        target.fill((58, 58, 66), bar)
        target.fill((242, 200, 74), (*bar.topleft, round(bar.w*full), bar.h))

    def bloom(self, target, area, item, now, dt):
        """What the Lotus's levels give (bloom.py)."""
        if self.blooms is None:
            from .bloom import Bloom
            self.blooms = Bloom(self)
        self.blooms.draw(target, area, item, now, dt)

    # ---- the ground
    def field(self, target, area, item, now, dt):
        name, bright = item.get("look", "night"), float(item.get("bright", 0))
        look = FIELDS[name]
        if bright:                           # as a picture: not darkened
            look = {**look, **look.get("bright", {}), "dim": bright}
        key = area.size, item["horizon"], item.get("clear", 0), name, bright
        made = self.fields.get(key)
        if made is None:
            self.fields.clear()
            made = self.fields[key] = self._field(
                look, area.size, item["horizon"]*self.grid.ch, item.get("clear", 0)*self.grid.ch)
        back, stars, mist, clouds, hills = made
        target.blit(back, area)
        for sx, sy, size, phase in stars:
            k = .35 + .65 * (.5 + .5*math.sin(now*1.3 + phase))
            pygame.draw.rect(target, mix(*look["stars"], k),
                             (area.x+sx, area.y+sy, size, size))
        low = area.y + round((item["horizon"]-1.5) * self.grid.ch)
        high = area.y + round(item.get("clear", 0) * self.grid.ch)
        for drift, y, speed in ((clouds, high, .35), (hills, area.y, 0), (mist, low, .8)):
            shift = int(now * self.grid.cw * speed) % area.w
            for x in (area.x - shift, area.x - shift + area.w):
                if drift:
                    target.blit(drift, (x, y))
        if "fire" in item:                   # its light on the ground
            col, row, k = item["fire"]
            x, y = area.x + col*self.grid.cw, area.y + row*self.grid.ch
            k *= 1 + .1*math.sin(now*7) + .07*math.sin(now*11.3)
            for wide, color in ((28, (150, 72, 20)), (12, (170, 88, 32))):
                r = int(wide*self.grid.cw)
                target.blit(glow(r, color, k), (x-r, y-r), special_flags=pygame.BLEND_ADD)

    def _field(self, look, size, horizon, clear):
        w, h = size
        rng = random.Random(7)
        horizon = int(horizon)
        view = self.grid.ch * 18            # hills and mist keep their size
        strip = pygame.Surface((1, h))
        sky, ground, dim = look["sky"], look["ground"], look["dim"]
        for y in range(h):
            if y < horizon:
                k = y / max(1, horizon) * 2
                color = mix(sky[0], sky[1], k) if k < 1 else mix(sky[1], sky[2], k-1)
            else:
                color = mix(*ground, ((y-horizon) / max(1, h-horizon)) ** .6)
            strip.set_at((0, y), color)
        back = pygame.transform.scale(strip, size).convert()
        # Far hills, then the lines of the ground running to one point.
        ridge = pygame.Surface((w, max(1, horizon)), pygame.SRCALPHA)
        for depth, color in zip((.20, .11), look["hills"]):
            a, b, c = (rng.random()*6 for _ in range(3))
            line = [(x, horizon - view*depth*(.45 + .3*math.sin(x/w*7+a) + .16*math.sin(x/w*17+b)
                                          + .06*math.sin(x/w*41+c))) for x in range(0, w+8, 8)]
            shape = [(0, horizon), *line, (w, horizon)]
            pygame.draw.polygon(back, color, shape)
            pygame.draw.polygon(ridge, (255, 255, 255), shape)
        lines = pygame.Surface(size, pygame.SRCALPHA)
        for i in range(-14, 15):
            pygame.draw.aaline(lines, (*look["lines"], 44), (w/2 + i*w*.035, horizon), (w/2 + i*w*.16, h))
        for i in range(1, 9):
            y = horizon + (h-horizon) * (i/8) ** 2
            pygame.draw.line(lines, (*look["lines"], 34), (0, y), (w, y))
        back.blit(lines, (0, 0))
        back.blit(glow(int(w*.42), look["light"]), (w//2 - int(w*.42), horizon - int(w*.42)),
                  special_flags=pygame.BLEND_ADD)
        k = round(255*dim)
        back.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
        # The hills once more, cut out, to go over the clouds.
        ridge.blit(back, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        stars = [(rng.randrange(w), clear + rng.randrange(max(1, int((horizon-clear)*.8))),
                  rng.choice((1, 1, 2, 2, 3)), rng.random()*6.3) for _ in range(w // 16 if look["stars"] else 0)]
        soft = lambda color, a: tuple(round(v*dim) for v in color) + (a,)
        mist = pygame.Surface((w, max(4, int(view*.2))), pygame.SRCALPHA)
        for _ in range(7):
            mw, mh = int(w*rng.uniform(.12, .22)), int(view*rng.uniform(.05, .11))
            blob = pygame.Surface((32, 16), pygame.SRCALPHA)
            for r in range(8, 0, -1):
                pygame.draw.ellipse(blob, (*look["mist"], round((9-r)*4*dim)), (16-r*2, 8-r, r*4, r*2))
            mist.blit(pygame.transform.smoothscale(blob, (mw, mh)),
                      (rng.randrange(max(1, w-mw)), rng.randrange(max(1, mist.get_height()-mh))))
        clouds = look["clouds"] and self._clouds(rng, w, max(4, int((horizon-clear)*.75)),
                                                 lambda a: soft(look["clouds"], a))
        return back, stars, mist, clouds, ridge

    def _clouds(self, rng, w, h, color):
        """Flat clouds in big pixels, like the sprites. They wrap around."""
        px = self.grid.cw
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(6):
            wide = rng.randrange(14, 26)
            left = int(w * (i + rng.random()*.5) / 6)
            y = int(rng.uniform(.05, .8) * h) // px * px
            for row, (cut, a) in enumerate(((.34, 46), (.14, 64), (0, 52), (.2, 30))):
                a0 = round(wide * cut * rng.uniform(.7, 1.3))
                a1 = wide - round(wide * cut * rng.uniform(.7, 1.3))
                for x in range(a0, a1):
                    at = (left + x*px) % w
                    for edge in (at, at-w):  # (a pixel across the edge shows at both ends)
                        s.fill(color(a), (edge, y + row*px, px, px))
        return s

    # ---- who stands on it
    def picture(self, cells, scale):
        cells = icons.as_now(cells)          # (Clest: with what she has on her head)
        key = id(cells), scale
        found = self.sprites.get(key)
        if found is None or found[0] is not cells:
            small = pygame.Surface((len(cells[0]), len(cells)*2), pygame.SRCALPHA)
            for y, row in enumerate(cells):
                for x, cell in enumerate(row):
                    if cell is None or cell[0] not in "▀▄█":
                        continue
                    ch, style = cell
                    top = style[1] if ch == "▄" else style[0]
                    low = style[1] if ch == "▀" else style[0]
                    for dy, color in ((0, top), (1, low)):
                        if color not in (None, core.INHERIT):
                            small.set_at((x, y*2+dy), rgb(color))
            big = pygame.transform.scale_by(small, scale)
            # The outline is the same shape in one color, for the glow.
            halo = pygame.mask.from_surface(big).to_surface(
                setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
            if len(self.sprites) > 80:
                self.sprites.clear()
            found = self.sprites[key] = cells, big, halo
        return found[1:]

    def hers(self, cells):
        """The weapon to draw on this picture, and what part of her full size
        the picture is (1, or 2 for half). None, 1 if it isn't Clest's."""
        cells = icons.as_now(cells)
        for part in (1, 2):
            if cells is icons.portrait(["clest"], part == 2):
                return wield.held(), part
        return None, 1

    def with_weapon(self, cells, scale, far=wield.FAR, how=None):
        """picture(), and Clest with what she has equipped: big, halo, and how
        many of its pixels (left, top) are more than her picture's own.
        how: "rest": she carries it and has both hands free; "bare": without,
        and nothing on her head either."""
        if how == "bare" and hats.worn():
            with hats.off():
                return self.with_weapon(cells, scale, far, how)
        cells = icons.as_now(cells)
        name, part = self.hers(cells)
        if name and how == "bare":
            name = "Barehanded"
        shape = moves.rest(name)[1] if name and how == "rest" and moves.rest(name) else None
        if name is None:
            return *self.picture(cells, scale), 0, 0
        key = "armed", name, scale, part, far, shape, hats.worn()
        found = self.sprites.get(key)
        if found is None or found[0] is not cells:
            small = wield.dressed(name, self.picture(icons.portrait(["clest"]), 1)[0], far, shape)
            if part == 2:                    # (every other pixel, like icons.shrink)
                small = pygame.transform.scale_by(small, .5)
            big = pygame.transform.scale_by(small, scale)
            halo = pygame.mask.from_surface(big).to_surface(
                setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
            found = self.sprites[key] = cells, big, halo
        return *found[1:], wield.SIDE*scale//part, wield.TOP*scale//part

    def ease(self, key, value, dt, speed=9):
        was = self.state.get(key, value)
        k = 1 - math.exp(-dt*speed)
        now = was + (value-was)*k
        self.state[key] = value if abs(value-now) < .002 else now
        return self.state[key]

    def sprite(self, target, area, item, now, dt):
        cw = self.grid.cw
        big, halo, side, top = self.with_weapon(item["cells"], cw, how=item.get("weapon"))
        x = area.x + item["x"]*cw + self.ease((item["who"], "dx"), item.get("dx", 0), dt, 28)*cw
        y = area.y + item["y"]*2*cw
        w, h = big.get_width() - 2*side, big.get_height() - top      # (without what sticks out)
        self.shadow(target, x, y+h, w)
        hurt = item.get("hurt") and item["hurt"].at(now)
        if hurt:                             # one of Clest's attacks (attacks.py)
            dx, dy, light, wide, high = hurt
            s = pygame.transform.scale(big, (round(big.get_width()*wide), round(big.get_height()*high)))
            if light:
                s.fill((round(90*light),)*3, special_flags=pygame.BLEND_RGB_ADD)
            target.blit(s, (x + dx*cw - side + (big.get_width()-s.get_width())/2, y + h + dy*cw - s.get_height()))
            return
        if item.get("light"):
            color = rgb(item["light"])
            r = int(w*.95)
            k = .34 + .1*math.sin(now*3)
            target.blit(glow(r, color, k), (x + w/2 - r, y + h/2 - r), special_flags=pygame.BLEND_ADD)
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                edge = halo.copy()
                edge.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
                edge.set_alpha(150 + int(70*math.sin(now*3)))
                target.blit(edge, (x - side + ox*max(1, cw/5), y - top + oy*max(1, cw/5)))
        # Breathing: the picture grows a few real pixels, feet on the ground.
        breath = 0 if item.get("still") else (.5 + .5*math.sin(now*2.2 + item["phase"])) * cw * .45
        if breath >= .5:
            big = pygame.transform.scale(big, (big.get_width(), big.get_height() + round(breath)))
            y -= round(breath)
        target.blit(big, (x - side, y - top))

    def shadow(self, target, x, ground, w):
        s = pygame.Surface((int(w*1.05), max(4, int(w*.2))), pygame.SRCALPHA)
        for i in range(4):
            pygame.draw.ellipse(s, (0, 0, 0, 36+22*i), s.get_rect().inflate(-i*w*.16, -i*w*.035))
        target.blit(s, (x + (w-s.get_width())/2, ground - s.get_height()*.6))

    def feet(self, item, unit):
        """Where on the ground this sprite is, in debris's pixels: the row of
        its feet, its left and its right side."""
        w, h = len(item["cells"][0]), len(item["cells"])
        return (item["y"]+h)*2*unit - 1, item["x"]*unit, (item["x"]+w)*unit

    def crowd(self, target, area, items, debris, still, now, dt):
        """The sprites of a battle from the back to the front, and between them
        the dust and the earth that lie between them."""
        near = self.before(items, debris, now)       # (Clest in an attack comes later, and these with her)
        back = -math.inf
        sprites = [item for item in items if item["kind"] == "sprite" and not item.get("over")]
        for item in sorted(sprites, key=lambda item: self.feet(item, debris["unit"])[0]):
            front = self.feet(item, debris["unit"])[0]
            if front > back:
                self.debris(target, area, debris, now, lambda t: back <= t.depth < front and not near(t))
                back = front
            self.sprite(target, area, dict(item, still=True) if still else item, now, dt)
        self.debris(target, area, debris, now, lambda t: back <= t.depth and not near(t))

    def before(self, items, debris, now):
        """Which pieces of debris are in front of Clest in the middle of an
        attack, and of everyone else around them too."""
        unit = debris["unit"]
        act = next((item for item in items if item["kind"] == "acting"), None)
        if act is None:
            return lambda thing: False
        front = self.feet(act, unit)[0] + act["act"].place(now)[1]
        others = [self.feet(item, unit) for item in items if item["kind"] == "sprite"]
        return lambda t: t.depth >= round(front) and not any(
            t.depth < row and left < t.x+t.reach and t.x-t.reach < right for row, left, right in others)

    def debris(self, target, area, item, now, pick):
        """Dust and flying earth (window/debris.py), also up in the sky over the stage."""
        target.set_clip(None)
        item["debris"].draw(target, area.x, area.y, max(1, self.grid.cw//item["unit"]), now, pick)
        target.set_clip(area)

    def acting(self, target, area, item, now, dt):
        """Clest in the middle of an attack, wherever it has taken her: in
        front of everyone, their bars and the boxes, so a tall arc stays whole."""
        cw, act = self.grid.cw, item["act"]
        px = max(1, cw//self.hers(item["cells"])[1])
        dx, dy, high = act.place(now)
        x, y = round(area.x + item["x"]*cw + dx*px), round(area.y + item["y"]*2*cw + dy*px)
        self.shadow(target, x + act.lean()*px, y + 16*px, 16*px)
        act.draw(target, x, y - round(high*px), px, now)

    def meter(self, target, area, item, now, dt):
        cw = self.grid.cw
        x, y = area.x + item["x"]*cw, area.y + item["y"]*2*cw + cw
        w = item["w"]*cw
        number = item.get("text")
        for i, (name, value, color, empty) in enumerate(item["bars"]):
            tall = max(3, round(cw * (1.5 if number and i == 0 else .75 if i == 0 else .5)))
            self.fill_bar(target, (item["who"], name), pygame.Rect(x, y, w, tall), value,
                          rgb(color), rgb(empty), dt)
            if number and i == 0:
                s = self.words(number, (255, 255, 255), .75, shadow=True)
                target.blit(s, (round(x + (w-s.get_width())/2), round(y + (tall-s.get_height())/2)))
            y += tall + max(2, cw//4)

    def fill_bar(self, target, key, spot, value, tone, empty, dt):
        """What was just lost stays white for a moment."""
        x, y, w, tall = spot
        shown = self.ease((key, "now"), value, dt, 14)
        late = self.ease((key, "late"), value, dt, 3)
        r = tall // 2
        pygame.draw.rect(target, (8, 9, 16), spot.inflate(4, 4), border_radius=r+2)
        pygame.draw.rect(target, empty, spot, border_radius=r)
        if late > shown + .004:
            pygame.draw.rect(target, (240, 240, 240), (x, y, max(tall, w*late), tall), border_radius=r)
        if shown > 0:
            fill = pygame.Rect(x, y, max(tall, w*shown), tall)
            pygame.draw.rect(target, mix(tone, (0, 0, 0), .28), fill, border_radius=r)
            pygame.draw.rect(target, tone, (fill.x, fill.y, fill.w, tall*.68), border_radius=r)
            pygame.draw.rect(target, mix(tone, (255, 255, 255), .45),
                             (fill.x+r, fill.y+max(1, tall//6), max(1, fill.w-2*r), max(1, tall//6)))

    # ---- statuses
    PER_ROW = 5                      # more than this take turns
    TURN = 2.0

    def icon(self, name, size):
        """The status's own picture, or its mini pixels if it has none."""
        key = name, size
        s = self.icons.get(key)
        if s is None:
            path = status_icons.picture(name)
            if path:
                s = pygame.image.load(path).convert_alpha()
                if size != s.get_width():
                    s = pygame.transform.smoothscale(s, (size, size))
            else:
                mark = status_icons.Mark(name)
                shade = status_icons.shades(mark.color)
                dots = status_icons.SHAPES[mark.shape]
                n = size // 7
                s = pygame.Surface((size, size), pygame.SRCALPHA)
                x0, y0 = (size - 5*n)//2, (size - 4*n)//2
                lit = [(x0+x*n, y0+y*n, shade[c]) for y, row in enumerate(dots)
                       for x, c in enumerate(row) if c != "."]
                for edge, color in ((max(2, n//2), (255, 255, 255)), (max(1, n//4), (10, 10, 18))):
                    for x, y, _ in lit:
                        s.fill(color, (x-edge, y-edge, n+2*edge, n+2*edge))
                for x, y, color in lit:
                    s.fill(rgb(color), (x, y, n, n))
            self.icons[key] = s
        return s

    def outlined(self, text, color, scale):
        font = self.grid.font(True, scale)
        edge = max(1, self.grid.cw//8)
        words, dark = font.render(text, True, color), font.render(text, True, (8, 8, 14))
        s = pygame.Surface((words.get_width()+2*edge, words.get_height()+2*edge), pygame.SRCALPHA)
        for ox in (0, edge, 2*edge):
            for oy in (0, edge, 2*edge):
                s.blit(dark, (ox, oy))
        s.blit(words, (edge, edge))
        return s

    def statuses(self, target, area, item, now, dt):
        cw = self.grid.cw
        marks = item["marks"]            # [(name, number)]
        size = round(cw*3.5)
        if abs(size - 32) < 5:           # near its own size: leave it untouched
            size = 32
        gap = max(2, cw//4)
        hidden = 0
        if len(marks) > self.PER_ROW:
            n = self.PER_ROW - 1
            pages = -(-len(marks) // n)
            first = int(now / self.TURN) % pages * n
            hidden = len(marks) - len(marks[first:first+n])
            marks = marks[first:first+n]
        wide = len(marks)*(size+gap) - gap
        more = self.outlined(f"+{hidden}", (190, 196, 214), .8) if hidden else None
        if more:
            wide += gap + more.get_width()
        if item.get("beside"):           # to the left of a boss's bars
            x = area.x + item["x"]*cw - wide - cw
            y = area.y + item["y"]*2*cw
        else:
            x = area.x + item["x"]*cw - wide/2
            y = area.y + item["y"]*2*cw + cw*2.5
        x = max(area.x+2, min(area.right-wide-2, x))
        y = min(y, area.bottom-size-2)
        for name, number in marks:
            key = item["who"], name
            was = self.seen.get(key)
            if was is None or was[0] != number or was[2] < now - 3:
                # New or changed: it jumps. (A number ticking down doesn't.)
                fresh = was is None or was[2] < now - 3 or (number or 0) > (was[0] or 0)
                was = number, now if fresh else was[1]
            self.seen[key] = was[0], was[1], now
            jump = 1 + .7*max(0, 1-(now-was[1])*4)
            picture = self.icon(name, size)
            if jump > 1.01:
                picture = pygame.transform.scale_by(picture, jump)
            target.blit(picture, (x + (size-picture.get_width())/2, y + (size-picture.get_height())/2))
            if number is not None:
                s = self.outlined(str(number), (255, 255, 255), .95)
                target.blit(s, (x + size - s.get_width() + gap, y + size - s.get_height() + gap))
            x += size + gap
        if more:
            target.blit(more, (x, y + size*.35))

    def arrow(self, target, area, item, now, dt):
        cw = self.grid.cw
        color = rgb(item["color"])
        x = area.x + item["x"]*cw
        y = area.y + item["y"]*2*cw + (0 if item.get("still") else math.sin(now*4)*cw*.35)
        r, n = cw*2.1, 3
        target.blit(glow(int(cw*4), color, .5), (x-int(cw*4), y-int(cw*3)), special_flags=pygame.BLEND_ADD)
        big = pygame.Surface((int(r*2*n), int(r*1.5*n)), pygame.SRCALPHA)
        w, h = big.get_size()
        pygame.draw.polygon(big, (10, 10, 18), ((0, 0), (w, 0), (w/2, h)))
        e = r*n*.2
        pygame.draw.polygon(big, color, ((e*1.6, e*.8), (w-e*1.6, e*.8), (w/2, h-e*1.5)))
        pygame.draw.polygon(big, mix(color, (255, 255, 255), .45),
                            ((e*1.6, e*.8), (w-e*1.6, e*.8), (w/2, e*2.2)))
        target.blit(pygame.transform.smoothscale(big, (w//n, h//n)), (x-r, y-h/n/2))

    # ---- boxes
    def spot(self, area, item):
        cw = self.grid.cw
        return area.x + item["x"]*cw, area.y + item["y"]*2*cw

    def color(self, color, now):
        return rgb(color.at(now) if isinstance(color, core.PulseColor) else color)

    def words(self, text, color, scale, fit=None, shadow=False):
        """Text as a picture, narrowed to fit (in cells)."""
        key = text, color, scale, fit, shadow
        s = self.written.get(key)
        if s is None:
            size = scale
            while fit and size > .55 and self.grid.font(True, size).size(text)[0] > fit*self.grid.cw:
                size -= .05
            s = self.outlined(text, color, size) if shadow else \
                self.grid.font(True, size).render(text, True, color)
            if len(self.written) > 600:
                self.written.clear()
            self.written[key] = s
        return s

    def paper(self, target, area, item, now, dt):
        """What a panel is made of; pictures lie on it, its text goes on top."""
        target.fill(PAPER, area)

    def bar(self, target, area, item, now, dt):
        """Flat, like a terminal's. What was just lost stays white a moment."""
        cw = self.grid.cw
        x, y = self.spot(area, item)
        w, h = item["w"]*cw, round(cw*1.1)
        y += cw - h//2
        shown = self.ease((item["key"], "now"), item["value"], dt, 14)
        late = self.ease((item["key"], "late"), item["value"], dt, 3)
        for part, color in ((1, item["empty"]), (late, "white"), (shown, item["fg"])):
            if part > 0:
                target.fill(self.color(color, now), (x, y, max(1, round(w*part)), h))

    @staticmethod
    def speed_at(moved, now):
        """(how full the bar is, where its wave is or None). A wave starts at
        the far left, runs over what is filled, then pushes the end along."""
        start, to, t0 = moved
        if to <= start:
            return start + (to-start)*min(1, (now-t0)/.35), None
        left = math.floor(start)             # spillover starts over at the left
        k = (now-t0) / (.24 + .14*min(2, to-left))
        if k >= 1:
            return to, None
        head = left + (to-left)*(1 - (1-k)**1.7)
        return max(start, head), head

    def speed(self, target, area, item, now, dt):
        cw = self.grid.cw
        x, y = map(round, self.spot(area, item))
        w, h = round(item["w"]*cw), max(4, round(cw*.9))
        y += cw - h//2
        if len(self.speeds) > 20:
            self.speeds.clear()
        moved = self.speeds.setdefault(item["key"], [0, 0, 0])
        if "drain" in item:
            value = max(0, item["value"] - item["drain"])
            moved[:] = value, value, 0
        elif item["value"] != moved[1]:
            moved[:] = self.speed_at(moved, now)[0], item["value"], now
        shown, head = self.speed_at(moved, now)
        tone, spill = rgb(item["fg"]), rgb(item["spill"])
        turns = int(shown)                   # full bars, and what lies over them
        part = shown - turns
        # The glow may leave the bar's own two rows.
        clip = target.get_clip()
        target.set_clip(area.inflate(12*cw, 6*cw).clip(target.get_rect()))
        beat = (.5 + .5*math.sin(now*4.5)) if turns else 0
        if turns:
            self.halo(target, x, y, w, h, spill if turns > 1 or part else tone, .12 + .2*beat)
        edge = max(1, cw//5)
        target.fill(mix(tone, (0, 0, 0), .6 - .25*beat), (x-2*edge, y-2*edge, w+4*edge, h+4*edge))
        target.fill((8, 9, 16), (x-edge, y-edge, w+2*edge, h+2*edge))
        target.fill((38, 43, 52), (x, y, w, h))
        shade = lambda n: tone if n == 0 else spill if n % 2 else mix(spill, (255, 255, 255), .55)
        lively = lambda color: mix(color, (255, 255, 255), .2*beat)
        if turns:
            target.fill(lively(shade(turns-1)), (x, y, w, h))
        end = round(w*part)
        if end:
            target.fill(lively(shade(turns)), (x, y, end, h))
            if turns:
                target.fill((8, 9, 16), (x+end, y, edge, h))
        if turns:
            self.energy(target, x, y, w, h, shade(turns if part else turns-1), now)
        if head is not None:
            self.wave(target, x, y, w, h, head % 1 * w, shade(int(head)))
        elif moved[2] and now - moved[2] < .7 and shown:     # it lands with a flash
            k = max(0, 1 - (now-moved[2]-.3)/.4)
            r = round(cw*(1.5 + k))
            target.blit(glow(r, shade(turns), .5*k), (x + (end or w) - r, y + h//2 - r),
                        special_flags=pygame.BLEND_ADD)
        target.set_clip(clip)

    def wave(self, target, x, y, w, h, at, tone):
        """The front of light that pushes the speed bar, and its wake."""
        cw = self.grid.cw
        key = "wake", tone, cw
        wake = self.written.get(key)
        if wake is None:
            line = pygame.Surface((32, 1), pygame.SRCALPHA)
            for i in range(32):
                line.set_at((i, 0), (*mix(tone, (255, 255, 255), .4 + .6*i/31), round(255*(i/31)**1.6)))
            wake = self.written[key] = pygame.transform.smoothscale(line, (9*cw, h))
        long = min(wake.get_width(), round(at))
        if long > 0:
            target.blit(wake, (x + round(at) - long, y), (wake.get_width()-long, 0, long, h))
        for r, color, k in ((3*cw, tone, .6), (round(1.5*cw), (255, 255, 255), .5)):
            target.blit(glow(r, color, k), (x + at - r, y + h//2 - r), special_flags=pygame.BLEND_ADD)
        thick = max(2, cw//4)
        target.fill((255, 255, 255), (x + round(at) - thick//2, y, thick, h))

    def halo(self, target, x, y, w, h, tone, strength):
        """Soft light all around a bar."""
        out, step = 2*self.grid.cw, round(strength*8)
        key = "halo", tone, step, w, h
        s = self.written.get(key)
        if s is None:
            n = 16                           # drawn small, then blown up
            sw, sh = max(4, (w+2*out)*n//out), max(4, (h+2*out)*n//out)
            small = pygame.Surface((sw, sh))
            for i in range(n):
                k = ((i+1)/n)**2 * step/8 * .6
                pygame.draw.rect(small, tuple(int(v*k) for v in tone),
                                 (i, i, sw-2*i, sh-2*i), border_radius=n-i)
            s = self.written[key] = pygame.transform.smoothscale(small, (w+2*out, h+2*out))
        target.blit(s, (x-out, y-out), special_flags=pygame.BLEND_ADD)

    def energy(self, target, x, y, w, h, tone, now):
        """A full bar can't keep still: light runs through it, sparks rise."""
        cw = self.grid.cw
        for i in range(2):
            at = (now*.5 + i/2) % 1 * w
            r = 2*cw
            old = target.get_clip()
            target.set_clip(pygame.Rect(x, y, w, h).clip(old))
            target.blit(glow(r, (255, 255, 255), .35), (x + at - r, y + h//2 - r),
                        special_flags=pygame.BLEND_ADD)
            target.set_clip(old)
        dot = max(2, cw//4)
        for i in range(6):
            life = now*1.1 + i*.618
            n, k = int(life), life % 1       # a new place each time round
            sx = x + round((n*.7548 + i*.5698) % 1 * w)
            sy = y - k*cw*1.2 if i % 2 else y + h + k*cw*1.2
            size = max(1, round(dot*(1-k)))
            target.fill(mix(tone, (0, 0, 0), k*.6), (sx, round(sy), size, size))

    def swoop(self, target, area, item, now, dt):
        """In fast from one side, slow past the center, out the other side.
        Everything else gets darker the closer it is to the center."""
        cw = self.grid.cw
        s = 2*item["at"] - 1                         # -1 in, 0 center, 1 out
        way = .16*s + .84*s**5
        near = max(0, 1 - abs(way)/.75)
        near = near*near*(3 - 2*near)
        self.pane(target, tuple(area), .62*near)
        card = self.swoop_card(item)
        w, h = card.get_size()
        x = area.centerx + item["way"]*way*(area.w + w)/2 - w/2
        y = area.y + area.h*.46 - h/2
        # Streaks behind it, longer the faster it goes.
        tone, speed = rgb(item["fg"]), .16 + 4.2*s**4
        for i in range(9):
            length = int(cw*(5 + 7*((i*37) % 5)/4) * min(4, speed*2.2))
            sy = round(y + h*(.08 + .84*((i*53) % 9)/8))
            start = x + w/2 - item["way"]*(w*(.30 + .16*((i*29) % 7)/6))
            streak = self.streak(length, max(1, cw//5), tone, item["way"])
            target.blit(streak, (start - (length if item["way"] > 0 else 0), sy))
        target.blit(card, (round(x), round(y)))

    def streak(self, length, thick, tone, way):
        key = "streak", length // 8, thick, tone, way
        s = self.written.get(key)
        if s is None:
            line = pygame.Surface((2, 1), pygame.SRCALPHA)
            line.set_at((0, 0), (*tone, 0 if way > 0 else 150))
            line.set_at((1, 0), (*tone, 150 if way > 0 else 0))
            s = self.written[key] = pygame.transform.smoothscale(line, (max(2, length), thick))
        return s

    def swoop_card(self, item):
        cw = self.grid.cw
        key = "swoop", item["name"], item["way"], cw
        card = self.written.get(key)
        if card is not None:
            return card
        w, h, tone = cw*88, cw*20, rgb(item["fg"])
        card = pygame.Surface((w, h), pygame.SRCALPHA)
        card.fill((*mix(tone, (6, 7, 14), .86), 185))
        for y, tall in ((cw, max(2, cw//4)), (h-cw-max(2, cw//4), max(2, cw//4))):
            card.fill((*tone, 255), (0, y, w, tall))
        # Fade all four edges, before anything to read goes on.
        fade = pygame.Surface((22, 20), pygame.SRCALPHA)
        for i in range(22):
            for j in range(20):
                a = min(1, min(i, 21-i)/6) * min(1, (min(j, 19-j)+.4)/1.2)
                fade.set_at((i, j), (255, 255, 255, round(255*a*a*(3-2*a))))
        card.blit(pygame.transform.smoothscale(fade, (w, h)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        # Its owner on the side it comes from, then the words.
        px = max(1, round(cw*.75))
        if os.path.exists(item["logo"]):
            logo = pygame.image.load(item["logo"]).convert_alpha()
            logo.fill((*tone, 255), special_flags=pygame.BLEND_RGB_MAX)
            logo = pygame.transform.scale_by(logo, px)
        else:
            logo = self.grid.font(True, 2).render("SPEED BOOST", True, tone)
        name = self.outlined(item["name"], (255, 255, 255), 1.5)
        face = self.picture(
            item["cells"], cw if len(item["cells"][0]) <= 16 else cw//2)[0] if item["cells"] else None
        fw = face.get_width() + 3*cw if face else 0
        words = max(logo.get_width(), name.get_width())
        left = (w - fw - words)//2
        at = left + (fw if item["way"] > 0 else 0)
        if face:
            card.blit(face, (left if item["way"] > 0 else left+words+3*cw, (h-face.get_height())//2))
        tall = logo.get_height() + cw + name.get_height()
        shadow = logo.copy()
        shadow.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
        card.blit(shadow, (at + (words-logo.get_width())//2, (h-tall)//2 + max(1, px//2)))
        card.blit(logo, (at + (words-logo.get_width())//2, (h-tall)//2))
        card.blit(name, (at + (words-name.get_width())//2, (h-tall)//2 + logo.get_height() + cw))
        self.written[key] = card
        return card

    def portrait(self, target, area, item, now, dt):
        """A sprite at half size; big: at twice its size instead. weapon: see with_weapon()."""
        whole, cw = item.get("big"), self.grid.cw
        scale = cw*2 if whole else max(1, cw//2)
        big, _, side, top = self.with_weapon(item["cells"], scale, wield.FAR if whole else 0, item.get("weapon"))
        x, y = self.spot(area, item)
        if side and not whole:
            if y - top < area.y:             # (a border right above it: no room for a weapon)
                target.blit(self.picture(item["cells"], scale)[0], (x, y))
                return
            old = target.get_clip()          # the words beside it come first
            left, right = (1.5, 3.5) if item.get("weapon") == "rest" else (1, 1)
            target.set_clip(old.clip((x - left*cw, y - top, big.get_width() - 2*side + (left+right)*cw, big.get_height())))
            target.blit(big, (x - side, y - top))
            target.set_clip(old)
            return
        target.blit(big, (x - side, y - top))

    def figure(self, target, area, item, now, dt):
        """Clest in the middle of her box, weapon and all. She is the same size
        with every weapon, her pixels as big as those of the items' pictures, and
        steps aside only for a weapon that wouldn't fit."""
        wide, tall = wield.room()
        px = max(1, min(self.grid.cw, area.w//wide, area.h//tall))
        big, _, side, top = self.with_weapon(item["cells"], px)
        high = big.get_height() - top
        shown = big.get_bounding_rect()      # (without the empty space around it)
        x = area.centerx - big.get_width()//2
        x += max(0, area.x - x - shown.x) - max(0, x + shown.right - area.right)
        ground = min(area.bottom - px, max(area.centery + high//2, area.y + tall*px))
        light = glow(high, (40, 42, 60))           # (or her dark outline is lost on the dark paper)
        target.blit(light, light.get_rect(center=(area.centerx, ground - high//2)), special_flags=pygame.BLEND_RGB_ADD)
        self.shadow(target, x + side, ground, big.get_width() - 2*side)
        breath = round((.5 + .5*math.sin(now*2.2)) * px * .45)       # (as in a battle)
        target.blit(pygame.transform.scale(big, (big.get_width(), big.get_height() + breath)),
                    (x, ground - big.get_height() - breath))

    def icon_at(self, target, area, item, now, dt):
        """A small picture two cells wide, beside a word. With w and h it is
        as big as fits in that many cells, in whole pixels; off: greyed out."""
        if "w" in item:
            self.big_icon(target, area, item)
            return
        size = round(self.grid.cw*2)
        if "status" in item:
            target.blit(self.icon(item["status"], size), self.spot(area, item))
            return
        key = item["picture"], size, "file"
        s = self.icons.get(key)
        if s is None:
            path = status_icons.picture_file(item["picture"])
            s = pygame.image.load(path).convert_alpha() if path else pygame.Surface((32, 32), pygame.SRCALPHA)
            s = self.icons[key] = pygame.transform.smoothscale(s, (size, size))
        target.blit(s, self.spot(area, item))

    def big_icon(self, target, area, item):
        cw, ch = self.grid.cw, self.grid.ch
        room = pygame.Rect(area.x + item["x"]*cw, area.y + item["y"]*ch, item["w"]*cw, item["h"]*ch)
        key = item["picture"], room.size, bool(item.get("off"))
        s = self.icons.get(key)
        if s is None:
            path = status_icons.picture_file(item["picture"])
            s = pygame.image.load(path).convert_alpha() if path else pygame.Surface((32, 32), pygame.SRCALPHA)
            times = max(1, min(room.w // s.get_width(), room.h // s.get_height()))
            s = pygame.transform.scale(s, (s.get_width()*times, s.get_height()*times))
            if item.get("off"):
                s = pygame.transform.grayscale(s)
                s.fill((110, 110, 118, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.icons[key] = s
        target.blit(s, s.get_rect(center=room.center))

    def spark(self, target, px, py, color, opacity, now, light):
        cw = self.grid.cw
        if isinstance(color, core.PulseColor):
            color = color.at(now)
        tone = rgb(color)
        if light:
            r = int(cw*2.2)
            target.blit(glow(r, tone, .3*opacity), (px*cw+cw//2-r, py*cw+cw//2-r),
                        special_flags=pygame.BLEND_ADD)
        elif opacity >= 1:
            target.fill(tone, (px*cw, py*cw, cw, cw))
        else:
            dot = pygame.Surface((cw, cw))
            dot.fill(tone)
            dot.set_alpha(round(255*opacity))
            target.blit(dot, (px*cw, py*cw))

    def pop(self, target, area, item, now, dt):
        """Damage: every digit pops out of nothing, one after the other,
        swells past its size and settles. A crit swells much more."""
        age = time.monotonic() - item["t0"]
        if age >= item["time"]:
            return
        frame = int(age/POP_FRAME + 1e-6)
        age = frame*POP_FRAME
        cw, text, color = self.grid.cw, item["text"], rgb(item["fg"])
        peak = POP_CRIT if item.get("crit") else POP_PEAK
        sizes = [popped(frame-i, peak) for i in range(len(text))]
        # A swollen digit pushes its neighbours aside a little.
        push = [1 + POP_PUSH*max(0, size-1) for size in sizes]
        spots = [0]
        for i in range(1, len(text)):
            spots.append(spots[-1] + self.digit_step(text[i-1:i+1], color) * (push[i-1]+push[i])/2)
        ends = [self.pop_font(1).size(ch)[0]/2 * k for ch, k in zip(text, push)]
        left, right = spots[0]-ends[0], spots[-1]+ends[-1]
        x = area.x + item["x"]*cw - (left+right)/2
        x = max(area.x + cw - left, min(area.right - cw - right, x))
        rise = (1-(1-min(1, age/.35))**3) * cw*POP_RISE
        # They stand on this line and grow up from it.
        ground = area.y + item["y"]*2*cw + POP_TALL*cw/2 - rise
        fade = min(1, (item["time"]-age) / (item["time"]*.25))
        for i, (ch, spot) in enumerate(zip(text, spots)):
            dx, dy = shaking(frame-i, i, peak) if item.get("crit") else (0, 0)
            self.smeared(target, ch, color, frame-i, peak, x + spot + dx*cw, ground + dy*cw, fade)

    def smeared(self, target, ch, color, frame, peak, x, ground, fade):
        """One digit standing at x. When its size jumps, the sizes on the way
        there are mixed into a motion blur."""
        size, jump = popped(frame, peak), popped(frame, peak) - popped(frame-1, peak)
        blur = POP_BLUR if jump > 0 else POP_BLUR/2      # (a long smear would still look big)
        past = [size - jump*blur*k/(POP_GHOSTS-1) for k in range(POP_GHOSTS)]
        if max(past) <= .02:
            return
        if abs(jump) < .15:
            past = past[:1]
        looks = [self.digit(ch, color, size) for size in past if size > .02]
        w = max(s.get_width() for s, _ in looks)
        up, down = max(base for _, base in looks), max(s.get_height()-base for s, base in looks)
        mixed = pygame.Surface((w, up+down), pygame.SRCALPHA)
        part = round(255*fade/len(past))
        for s, base in looks:
            s = s.copy()
            s.fill((part,)*4, special_flags=pygame.BLEND_RGBA_MULT)
            mixed.blit(s, ((w-s.get_width())//2, up-base), special_flags=pygame.BLEND_RGBA_ADD)
        target.blit(mixed, (round(x-w/2), round(ground-up)), special_flags=pygame.BLEND_PREMULTIPLIED)

    def pop_font(self, size):
        """The digits' own font, for a digit that many times its settled size."""
        fonts = self.written.setdefault("pop fonts", {})
        if "unit" not in fonts:                  # points for a settled digit
            big = pygame.font.Font(POP_FONT, 200).render("0", True, (255, 255, 255))
            fonts["unit"] = 200 / big.get_bounding_rect().h * POP_TALL*self.grid.cw
        points = max(1, round(fonts["unit"]*size))
        if points not in fonts:
            fonts[points] = pygame.font.Font(POP_FONT, points)
        return fonts[points]

    def digit_step(self, pair, color):
        """From the middle of a digit to the middle of the next, by their shapes:
        they lie over each other just a little (at their settled size)."""
        key = pair, "pop step"
        if key not in self.written:
            for ch in pair:
                self.digit(ch, color, 1)
            one, two = (self.written[ch, color, "pop"][2] for ch in pair)
            step = one.get_size()[0]
            while step > 0 and not one.overlap(two, (step, 0)):
                step -= 1
            step += (two.get_size()[0] - one.get_size()[0]) / 2
            self.written[key] = step/POP_CRIT - POP_LAP*self.grid.cw
        return self.written[key]

    def digit(self, ch, color, size):
        """One outlined digit (premultiplied), and where in it the baseline is.
        Drawn once at the biggest size and shrunk from there."""
        key = ch, color, "pop"
        if key not in self.written:
            font, unit = self.pop_font(POP_CRIT), self.grid.cw*POP_CRIT
            thin, edge, soft = (max(1, round(unit*k)) for k in (POP_THIN, POP_EDGE, POP_SOFT))
            room = edge + 3*soft
            glyph = font.render(ch, True, (255, 255, 255)).convert_alpha()
            w, h = glyph.get_size()
            words = pygame.Surface((w+2*room, h+2*room), pygame.SRCALPHA)
            words.blit(glyph, (room, room))
            words = words.premul_alpha()
            full = words.copy()
            for ox, oy in ring(thin):            # only what stays covered when it is moved around
                words.blit(full, (ox, oy), special_flags=pygame.BLEND_RGBA_MIN)
            shape = pygame.mask.from_surface(words, 127)
            dark = words.copy()
            for ox, oy in ring(edge) + ring(edge/2):
                dark.blit(words, (ox, oy), special_flags=pygame.BLEND_RGBA_MAX)
            dark = soften(dark, soft)
            dark.fill((*(round(c*POP_SHADE) for c in color[:3]), 255), special_flags=pygame.BLEND_RGBA_MULT)
            words.fill((*color[:3], 255), special_flags=pygame.BLEND_RGBA_MULT)
            dark.blit(words, (0, 0), special_flags=pygame.BLEND_PREMULTIPLIED)
            self.written[key] = dark, font.get_ascent()+room, shape
        big, base, _ = self.written[key]
        k = size/POP_CRIT
        w, h = (max(1, round(v*k)) for v in big.get_size())
        return pygame.transform.smoothscale(big, (w, h)), round(base*k)
