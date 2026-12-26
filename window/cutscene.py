"""The stage of a cutscene, drawn: a place seen from the side, with Clest, Pine
and whoever else is in it acting there. What it shows is in stage.py, their
acting in opening.py, starting.py, bet.py, silver.py, pearls.py, honest.py, eastroad.py, looming.py, strangers.py, steel.py and mire.py, by name in ACTS.
Which words shake, wave or have a color is in spoken.py.

An item: {"kind": "stage", "rows": how many, "top": rows of black above it, "faces": {"clest": cells, ...},
  "live": a cutscene.Play, read here every frame}

The backdrops are drawn once, ahead of time (loading.py). What the two do is a
function of the line being said and the seconds since it began, so a line can
be cut short at any time: whoever isn't where they belong yet walks there.
"""
import math
from collections import namedtuple

import pygame

import sound
from tui.core import wrap

from . import attacks, bet, campfire, eastroad, figures, hats, homesounds, honest, looming, mire, moves, opening, pearls, planned, silver, spoken, stage, starting, steel, strangers, wield
from .art import glow
from .land import Pixels
from .loading import Shelf
from .scenes import Pose
from .text import Grid, PAPER, rgb

SMALLEST = 50                                # art pixels from top to bottom, at least
FEET = 9                                     # of them under their feet
FADE = .35                                   # out, and in again, when the place changes
LIGHT = {"street": (1, .9, .8), "black": (1, .94, .9), "hut": (1, .92, .9), "guild": (1, .92, .84), "day": (.94, .94, .9), "afternoon": (.98, .92, .82), "dawn": (.92, .84, .88), "dusk": (.84, .76, .84), "night": (.62, .64, .82)}
FIRELIGHT = (1, .88, .74)                    # of whoever is by the campfire, once it is dark
ACTS = {**opening.ACTS, **starting.ACTS, **bet.ACTS, **silver.ACTS, **pearls.ACTS, **honest.ACTS, **eastroad.ACTS, **looming.ACTS, **strangers.ACTS, **steel.ACTS, **mire.ACTS}
planned.register(ACTS)                       # and those made in the quest editor
STOP = .2                                    # seconds until they stand still, or are at full pace
BOB = {"clest": 0., "pine": 1.2}             # nobody walks in step
SHADE = .45                                  # what is out of the light of a spot
Who = namedtuple("Who", "name pose")

# the words: as in the terminal, with an outline, on a see-through panel in the stage's pixels
LETTERS = 1.4                                # their size, next to the game's other letters
INK, QUIET, OUTLINE = (212, 209, 201), (120, 117, 114), (17, 15, 22)      # the words; the keys; around both
WIDE, WIDEST = 30, 90                        # letters in a row: over somebody, in the lower bar
OVER_HEAD, OVER_BUBBLE = 18, 33              # art pixels from their feet to the words
PANEL = 95                                   # how dark it is, of 255
MARGIN = 1                                   # art pixels of it around the words, at least
KEYS = "enter: next   hold esc: skip"


class Ear(homesounds.Ear):
    """Hears what the two do, like the one in their Lotus: a bubble pops, a
    blade cuts. each Act has the rest, and voices.py says the words."""

    def __init__(self, play=None):
        super().__init__(play)
        self.line, self.t, self.step = 0, 0., 0
        self.busy = None                     # who is talking: no gasp or laugh of theirs on top

    def make(self, name, of=None, volume=1.):
        if of is None or of != self.busy and of in ("clest", "pine"):     # (only they have a voice)
            super().make(name, of, volume)

    def listen(self, play, shot, walking, now, dt):
        self.now += dt
        t = now - play.began
        since = self.t if play.line == self.line and self.t <= t else -1
        for word, after, name, volume in ACTS[play.scene].cues.get(play.line, ()):
            after = after(play) if callable(after) else after
            if since < (play.when(word) if word else 0) + after <= t:
                self.play(name, volume)
        self.line, self.t = play.line, t
        self.busy = play.talking(now) if play.voice else None
        self.heads = {name: shot.marks[name] + shot.poses[name].dx for name in shot.poses}
        self.things([(*prop, None) for prop in shot.props if prop[0] in ("bubble", "slash", "whoosh")], None)
        for name, pose in shot.poses.items():
            was = self.poses.get(name)
            self.poses[name] = pose
            if was and was.up <= 1 < pose.up:
                self.make("hop")
        step = int(now*9/math.pi)            # (as they bob, see act())
        if walking and step != self.step:
            self.make("land", volume=.35)
        self.step = step

    def near(self, x):
        return min(self.heads, key=lambda name: abs(self.heads[name]-x))


class Words:
    """What is being said, over whoever says it. In the black bar below: what nobody
    says, and with their name, those who aren't to be seen."""

    def __init__(self, grid):
        self.small, self.big = grid, Grid(round(grid.cw*LETTERS))
        self.rows, self.letters = Shelf(12), Shelf(300)
        self.line = self.over = None         # the line, and how high over their feet its words are

    def row(self, grid, text, color):
        """(a row of letters with its outline, how far that sticks out)"""
        key = grid.cw, text, color
        edge = max(1, round(grid.cw/8))
        s = self.rows.get(key)
        if s is None:
            s = pygame.Surface((len(text)*grid.cw + 2*edge, grid.ch + 2*edge), pygame.SRCALPHA)
            around = [(a, b) for a in (-edge, 0, edge) for b in (-edge, 0, edge) if a or b]
            for ink, places in (OUTLINE, around), (color, [(0, 0)]):
                for i, ch in enumerate(text):
                    if ch != " ":
                        for a, b in places:
                            s.blit(grid.glyph(ch, ink), (i*grid.cw + edge + a, edge + b))
            self.rows.put(key, s)
        return s, edge

    def write(self, target, grid, text, color, x, y):
        if text:
            s, edge = self.row(grid, text, color)
            target.blit(s, (x-edge, y-edge))

    def letter(self, grid, ch, color):
        """(its outline, itself, how far that sticks out)"""
        key = grid.cw, ch, color
        edge = max(1, round(grid.cw/8))
        found = self.letters.get(key)
        if found is None:
            size = grid.cw + 2*edge, grid.ch + 2*edge
            line, ink = (pygame.Surface(size, pygame.SRCALPHA) for _ in range(2))
            for a in (0, edge, 2*edge):
                for b in (0, edge, 2*edge):
                    line.blit(grid.glyph(ch, OUTLINE), (a, b))
            ink.blit(grid.glyph(ch, color), (edge, edge))
            found = self.letters.put(key, (line, ink))
        return *found, edge

    def say(self, target, grid, text, looks, n, x, y, now):
        """A row of what is said. looks: of each letter (spoken.py); n: which letter of the line is the first."""
        self.write(target, grid, "".join(" " if any(look) else ch for ch, look in zip(text, looks)), INK, x, y)
        lively = []
        for i, (ch, (motion, color)) in enumerate(zip(text, looks)):
            if ch != " " and (motion or color):
                line, ink, edge = self.letter(grid, ch, color or INK)
                a, b = spoken.moved(motion, n+i, now, grid.cw)
                lively.append((line, ink, (x + i*grid.cw - edge + a, y - edge + b)))
        for layer in (0, 1):                 # (no outline over the letter next to it)
            for each in lively:
                target.blit(each[layer], each[2])

    def panel(self, w, h, px):
        """Black that lets the stage through, its corners a pixel in. As big as
        the whole line from the start, so it doesn't grow with the typing."""
        key = "panel", w, h, px
        s = self.rows.get(key)
        if s is None:
            s = pygame.Surface((w*px, h*px), pygame.SRCALPHA)
            s.fill((0, 0, 0, PANEL))
            for a in (0, w-1):
                for b in (0, h-1):
                    s.fill((0, 0, 0, 0), (a*px, b*px, px, px))
            self.rows.put(key, s)
        return s

    def height(self, act, play, name):
        """Over their bubble, if they have one at any time in this line: words don't jump."""
        if self.line != (play, play.line, play.began):
            self.line, self.over = (play, play.line, play.began), OVER_HEAD
            for n in range(int((play.timed[play.line][3] + 4)*8)):
                s = stage.shot(act, play, play.began + n/8)
                if any(kind == "bubble" and abs(x-s.marks[name]) < 6 for kind, x, *_ in s.props):
                    self.over = OVER_BUBBLE
                    break
            self.over -= s.poses[name].dy    # (they stand on something)
        return self.over

    def draw(self, target, area, spot, act, play, at, faces, foot, px, now):
        """area: with the bars, spot: the stage; at: where everybody is; foot: the y of the ground under them."""
        grid, (name, chars, _, _) = self.big, play.timed[play.line]
        seen = name in at and faces.get(name)
        rows = wrap(chars, min(WIDE if seen else WIDEST, spot.w//grid.cw - 6))
        who = play.speakers[play.line].name if name and not seen else ""
        wide, tall = max(map(len, [who, *rows]))*grid.cw, (len(rows) + bool(who))*grid.ch
        w, h = (-(-side//px) + 2*MARGIN for side in (wide, tall))           # the panel, in art pixels
        if seen:
            x = spot.centerx + (round(at[name]*px) - w//2*px)
            y = foot - (self.height(act, play, name) - MARGIN + h)*px
        else:
            x = spot.centerx - w*px//2
            y = (spot.bottom + area.bottom - round(1.2*self.small.ch) - h*px)//2
        x = max(spot.x + px, min(spot.right - px - w*px, x))
        y = max(spot.y + px, y)
        if seen:                             # (the bar is black already)
            target.blit(self.panel(w, h, px), (x, y))
        x, y = x + (w*px-wide)//2, y + (h*px-tall)//2
        if who:
            self.write(target, grid, who, tuple(round(v*.8) for v in rgb(play.speakers[play.line].color)), x + (wide-len(who)*grid.cw)//2, y)
            y += grid.ch
        left, n = play.shown(now), 0
        looks = spoken.dressed(play.scene, play.line, chars)
        for r, row in enumerate(rows):
            inset = 0 if seen else (wide - len(row)*grid.cw)//2
            n = chars.find(row, n)           # (where this row begins in the line)
            self.say(target, grid, row[:max(0, left)], looks[n:n+len(row)], n, x+inset, y + r*grid.ch, now)
            left -= len(row)+1
            n += len(row)
        self.write(target, self.small, KEYS, QUIET, spot.centerx - len(KEYS)*self.small.cw//2, area.bottom - round(1.2*self.small.ch))


class Stages:
    def __init__(self, painter):
        self.painter = painter
        self.made, self.people, self.big = Shelf(6), Shelf(120), Shelf(120)
        self.play, self.words = None, Words(painter.grid)

    # ---- ahead of time
    def measure(self, item, size):
        """(art pixel, columns, rows of them)"""
        grid = self.painter.grid
        tall = item["rows"]*grid.ch
        px = max(grid.cw, tall//SMALLEST)
        return px, -(-size[0]*grid.cw//px), -(-tall//px)

    def sign(self, item, size):
        return ("stage", self.places(item["live"]), *self.measure(item, size))

    @staticmethod
    def places(play):
        """((a set, its time of day, the kind of patch it looks like or None), ...)"""
        act = ACTS[play.scene]
        return tuple((name, "dusk" if play.scene == "boar" else play.look, (play.patch or act.patch) if name in stage.OUTSIDE and act.patch is not False else None) for name in act.sets)

    def prepare(self, item, size):
        px, w, h = self.measure(item, size)
        for name, look, patch in self.places(item["live"]):
            key = name, look, patch, px, w, h
            if not self.made.get(key):
                self.made.put(key, [pygame.transform.scale(s, (s.get_width()*px, s.get_height()*px))
                                    for s in (stage.field(w, h, h-FEET, look, patch) if patch else stage.SETS[name](w, h, h-FEET, look))])
            yield key

    # ---- every frame
    def begin(self, play):
        self.play = play
        self.act_, self.looks = ACTS[play.scene], {name: how for name, *how in self.places(play)}
        self.set, self.leaving = self.act_.sets[0], None
        self.at, self.cam, self.dark, self.shut = None, 0., 0., 0.
        self.speed = stage.PACE if stage.shot(self.act_, play, play.began).walk else 0.
        self.ear = Ear()

    def draw(self, target, area, item, now, dt):
        play = item["live"]
        if play is not self.play:
            self.begin(play)
        px, w, h = self.measure(item, (area.w//self.painter.grid.cw, 0))
        shot = stage.shot(self.act_, play, now)
        self.shut += max(-dt/FADE, min(dt/FADE, shot.dark-self.shut))
        light = self.change(shot, now) * (1-self.shut)
        if self.at is None:
            self.at = dict(shot.marks)
        far, near = self.made.get((self.set, *self.looks[self.set], px, w, h)) or self.missing(item, area, px, w, h)
        if self.set == shot.set:
            step = stage.PACE*dt/STOP      # the place moves only while they walk, wherever that ends
            self.speed += max(-step, min(step, stage.PACE*shot.walk - self.speed))
            self.cam += self.speed*dt
            if self.set == "street":
                self.cam = min(self.cam, stage.TRAVEL)
        spot = pygame.Rect(area.x, area.y + item.get("top", 0)*self.painter.grid.ch, area.w, item["rows"]*self.painter.grid.ch)
        target.fill(PAPER, area)
        old = target.get_clip()
        target.set_clip(spot.clip(old))
        for layer, slow in (far, .25), (near, 1):       # each starts over after its own extra width
            scroll = self.cam*slow
            if self.set != "street":
                scroll %= layer.get_width()//px - w
            target.blit(layer, spot, (round(scroll*px), 0, *spot.size))
        self.dark += max(-dt*4, min(dt*4, bool(shot.spot)-self.dark))
        if self.dark > 0:
            target.fill((round(255*(1 - self.dark*(1-SHADE))),)*3, spot, special_flags=pygame.BLEND_RGB_MULT)
        self.act(target, shot, spot.centerx, spot.y + (h-FEET)*px, px, item["faces"], now, dt)
        if light < 1:
            target.fill((round(255*light),)*3, spot, special_flags=pygame.BLEND_RGB_MULT)
            target.fill([round(v*(1-light)) for v in PAPER], spot, special_flags=pygame.BLEND_RGB_ADD)
        target.set_clip(old)
        self.words.draw(target, area, spot, self.act_, play, self.at, item["faces"], spot.y + (h-FEET)*px, px, now)

    def missing(self, item, area, px, w, h):
        for _ in self.prepare(item, (area.w//self.painter.grid.cw, 0)):
            pass
        return self.made.get((self.set, *self.looks[self.set], px, w, h))

    def change(self, shot, now):
        """Another place: dark, and light again. How light it is, 0..1."""
        if self.leaving is None:
            if shot.set == self.set:
                return 1
            self.leaving = now
        since = now - self.leaving
        if since < FADE:
            return 1 - since/FADE
        if self.set != shot.set:
            self.set, self.cam, self.at = shot.set, 0., None
        if since >= 2*FADE:
            self.leaving = None
            return 1
        return since/FADE - 1

    def act(self, target, shot, x0, y0, px, faces, now, dt):
        homes = self.painter.homes
        walking = {}
        for name, mark in shot.marks.items():
            far = mark - self.at[name]
            walking[name] = abs(far) > .4 or self.speed > 0
            haste = shot.haste.get(name, 44.) if isinstance(shot.haste, dict) else shot.haste      # (each their own: planned.py)
            self.at[name] += max(-haste*dt, min(haste*dt, far))
        look = self.looks[self.set][0]
        light = LIGHT.get(self.set) or LIGHT[look]
        if self.set == "camp" and look != "day":
            light = FIRELIGHT
        self.ear.listen(self.play, shot, any(walking.values()), now, dt)
        for prop in shot.behind:
            self.prop(target, light, prop, x0, y0, px, now)
        order = {name: n for n, name in enumerate(shot.poses)}
        armed = shot.poses.get("clest")
        first = armed and armed.armed and not armed.act and not armed.hold       # what she holds passes behind the others, not over their faces
        for name, pose in sorted(shot.poses.items(), key=lambda each: not first or each[0] != "clest"):
            n = order[name]
            if not faces.get(name):
                continue                     # (no picture of them: only heard)
            bob = BOB.get(name, n*1.7)
            if abs(shot.marks[name]-self.at[name]) > .4 and not shot.walk:      # they look where they go
                pose = pose._replace(left=shot.marks[name] < self.at[name], stand=True, legs=False)     # (on their feet)
            lit = 1 if shot.spot in (None, name) else 1 - self.dark*(1-SHADE)
            weapon = self.play.weapon if name == "clest" and pose.armed else None
            shape, room = None, (wield.SIDE, wield.TOP, 0)
            if pose.hold:                    # (some other way than at rest: moves.py)
                (weapon, shape), room = pose.hold, moves.ROOM
            s = self.person(faces[name], name, pose, [v*lit for v in light], px, weapon)
            x = x0 + round((self.at[name] + pose.dx)*px)
            shade = pygame.Surface((13*px, 5*px), pygame.SRCALPHA)
            pygame.draw.ellipse(shade, (0, 0, 0, 90), shade.get_rect())
            if pose.shape:                   # (Kroy, Mia, and Pine when he does something big)
                up = pose.up + (round(2*abs(math.sin(now*9 + bob))) if walking[name] else 0)
                target.blit(shade, (x - 13*px//2 + figures.ahead(pose)[0]*px, y0 - 3*px))
                figures.show(target, name, pose, x - 8*px, y0 - (16+up)*px, px, [v*lit for v in light],
                             not walking[name] and not pose.act and not up and math.sin(now*2 + bob*5/3) > .35)
                continue
            if pose.act:                     # (she shows what she can do)
                target.blit(shade, (x - 13*px//2 + attacks.ahead(pose.act, pose.left)*px, y0 - 3*px))
                attacks.show(target, pose.act, x - 8*px, y0 - 16*px, px, pose.left, [v*lit for v in light])
                continue
            target.blit(shade, (x - 13*px//2, y0 + (pose.dy-3)*px))     # (on what they stand on)
            up = pose.up + (round(2*abs(math.sin(now*9 + bob))) if walking[name] else 0)
            left, top = x - s.get_width()//2, y0 - (16+up-pose.dy)*px
            nod = px if not walking[name] and not pose.up and math.sin(now*2 + bob*5/3) > .35 else 0
            neck = 12*px
            with wield.around(target, weapon, x - 8*px, top, px, pose.left, [v*lit for v in light], pose.thin, shape=shape, room=room):
                target.blit(s, (left, top+neck), (0, neck, s.get_width(), s.get_height()))
                target.blit(s, (left, top+nod), (0, 0, s.get_width(), neck))
        for prop in shot.props:
            self.prop(target, light, prop, x0, y0, px, now)

    def person(self, cells, name, pose, light, px, weapon):
        pose = pose._replace(up=0, dx=0, act=None)
        key = id(cells), name, pose, tuple(round(v, 2) for v in light), px, weapon, hats.worn()
        s = self.people.get(key)
        if s is None:
            s = self.painter.homes.seated(self.painter.picture(cells, 1)[0].copy(), Who(name, pose), weapon)
            s = pygame.transform.flip(s, bool(pose.left), False)
            if pose.thin < 4:                # turning: seen more from the side
                thin = pygame.transform.scale(s, (s.get_width()*pose.thin//4, s.get_height()))
                s.fill((0, 0, 0, 0))
                s.blit(thin, ((s.get_width()-thin.get_width())//2, 0))
            s.fill([round(255*v) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
            s = self.people.put(key, pygame.transform.scale(s, (s.get_width()*px, s.get_height()*px)))
        return s

    def smoke(self, target, x, y, wind, px, now):
        """Of the campfire. wind 0..1: how much of it goes to the right, where Pine is."""
        puff = pygame.Surface((2*px, 2*px))
        for n in range(7 + round(13*wind)):
            t = (now*(.3 + .25*wind) + n*.618) % 1
            across = wind*28*t + 2*math.sin(t*7 + n*2)
            up = 22*t*(1-wind) + wind*(2*math.sin(t*5+n) + 9*max(0, t-.6)) - (n*5 % 7 - 3)*wind
            puff.fill((128, 124, 134) if n % 3 else (156, 152, 160))
            puff.set_alpha(round(190*(1-t)*min(1, t*8)*(.6 + .4*wind)))
            target.blit(puff, (x + round(across)*px, y - round(up)*px))

    def fire(self, target, x, y, px, now):
        n = int(now*8) % campfire.FRAMES
        s = self.big.get(("fire", n, px))
        if s is None:
            grid = campfire.frame(n)
            s = pygame.Surface((campfire.WIDTH, campfire.HEIGHT), pygame.SRCALPHA)
            for j, row in enumerate(grid):
                for i, color in enumerate(row):
                    if color:
                        s.set_at((i, j), color)
            s = self.big.put(("fire", n, px), pygame.transform.scale(s, (s.get_width()*px, s.get_height()*px)))
        r = round((17 + .8*math.sin(now*7))*px)
        target.blit(glow(r, (255, 150, 70), .22), (x-r, y-6*px-r), special_flags=pygame.BLEND_ADD)
        target.blit(s, (x - s.get_width()//2, y - s.get_height()))

    def prop(self, target, light, prop, x0, y0, px, now):
        kind, x, y, more = prop
        if callable(x):                      # (it goes with somebody: from where they all are right now)
            x = x(self.at)
        if kind == "smoke":
            self.smoke(target, x0 + x*px, y0 + y*px, more, px, now)
            return
        if kind == "fire":
            self.fire(target, x0 + x*px, y0 + y*px, px, now)
            return
        if kind not in ("weapon", "coin", "thing", "body"):
            self.painter.homes.prop(target, light, (kind, x, y, more), x0, y0, px)
            return
        light = tuple(round(min(1, v), 2) for v in light) if kind in ("weapon", "body") else None      # (as they are)
        key = kind, more, px, light
        s = self.big.get(key)
        if s is None:
            s = stage.weapon(*more) if kind == "weapon" else stage.thing(more) if kind in ("thing", "body") else stage.coin()
            if light:
                s = s.copy()
                s.fill([round(255*v) for v in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
            s = self.big.put(key, pygame.transform.scale(s, (s.get_width()*px, s.get_height()*px)))
        if kind == "weapon":                 # (x, y) is where it is held
            gx, gy = stage.grip(*more)
            x, y = round(x)-gx, round(y)-gy
        elif kind in ("thing", "body"):                # (its middle)
            x, y = round(x) - s.get_width()//px//2, round(y) - s.get_height()//px//2
        target.blit(s, (x0 + round(x)*px, y0 + round(y)*px))
