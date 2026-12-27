"""The main menu, drawn over the scenery of the patch: big buttons with an
icon each. testcontent/mainmenu.py decides what is on it and where; here it is
only painted. Everything is measured in cells, so it grows with the window.
"""
import math

import pygame

import icons
from . import campfire
from .text import rgb

GOLD, INK, MUTED, DARK = (242, 200, 74), (232, 232, 236), (158, 158, 168), (12, 12, 13)
EDGE, OFF, OFF_EDGE, RED = (84, 76, 56), (92, 92, 100), (44, 44, 50), (232, 92, 80)
RING = (120, 96, 34)                         # around the picked button
WARM = (120, 96, 40)                         # the edge of Clest's button and the quest
SIDE = (159, 180, 216)                       # a side quest's name
FOUND, FOUND_EMPTY, FOUND_EDGE = (150, 165, 195), (44, 47, 57), (84, 88, 100)
KEY = (52, 52, 62)
FADE = .25                                   # seconds to black, and back

ICONS = {name: rows.split() for name, rows in {
    "explore": "...####..... ..#....#.... .#......#... #........#.. #........#.. #........#.. #........#.. .#......#... ..#....##... ...####.###. .........### ..........##",
    "hunt": "...##..##... ...##..##... ...##..##... ##........## ##.####...## ...######... ..########.. ..########.. ..########.. ...##..##... ............ ............",
    "travel": ".....##..... .#########.. .##########. .#########.. .....##..... ..#########. .##########. ..#########. .....##..... .....##..... .....##..... ...######...",
    "camp": "......#..... .....##..... .....###.... ...#.####... ..##.####... ..#######.#. .#########.. .####..####. .###....###. ..##....##.. ............ .##########.",
    "map": "............ .##......... .####..####. .#..####..#. .#..#..#..#. .#..#..#..#. .#..#..#..#. .#..#..#..#. .####..####. .##......##. ............ ............",
    "bag": "....####.... ...#....#... ...#....#... ..########.. .##########. .##########. .###....###. .#...##...#. .##########. .##########. .##########. ..########..",
    "journal": "............ .####..####. #....##....# #.##.##.##.# #....##....# #.##.##.##.# #....##....# #.##.##.##.# #....##....# .####..####. .....##..... ............",
    "lotus": "............ .....##..... ....####.... .#..####..#. .##.####.##. .##########. ############ ############ .##########. ..########.. ............ ............",
    "talk": ".##########. ############ ############ ##.##.##.### ############ ############ .##########. ...###...... ...##....... ...#........ ............ ............",
    "settings": ".....##..... .##..##..##. .##########. ..########.. ..###..###.. ####....#### ####....#### ..###..###.. ..########.. .##########. .##..##..##. .....##.....",
    "quest": ".##......... .########... .##########. .##########. .########... .##########. .##########. .##......... .##......... .##......... .##......... ####........",
    "village": "............ .....##..... ....####.... ...######... ..########.. .##########. ############ ..########.. ..###..###.. ..###..###.. ..###..###.. ............",
}.items()}

# The scenery behind it: clear on the right, dark on the left where the buttons are.
FROM, OVER, DIMMEST, CLEAREST = .26, .52, .05, .88      # (parts of the width; of the light)
FIRE_AT = .775, .75                          # the middle of the fire's foot, as parts of the picture
FIRE_LIGHT = {"day": .18}                    # how much it lights up; .6 at any other time


def smooth(k):
    k = max(0, min(1, k))
    return k*k*(3 - 2*k)


class Backdrop:
    """What Land.view adds to a scene that lies behind the menu."""

    def __init__(self):
        self.shades, self.lights, self.flames = {}, {}, None

    def shade(self, w, h):
        if (w, h) not in self.shades:
            self.shades.clear()
            strip = pygame.Surface((w, 1))
            for x in range(w):
                k = DIMMEST + (CLEAREST-DIMMEST)*smooth((x/w - FROM)/OVER)
                strip.set_at((x, 0), (round(255*k),)*3)
            self.shades[w, h] = pygame.transform.scale(strip, (w, h))
        return self.shades[w, h]

    def light(self, strength):
        """How much brighter each pixel around the fire is."""
        if strength not in self.lights:
            s = pygame.Surface((92, 52))
            for y in range(52):
                for x in range(92):
                    k = max(0, 1 - (((x-46)/46)**2 + ((y-26)/26)**2)**.5) * strength
                    s.set_at((x, y), (min(255, round(255*k)),)*3)
            self.lights[strength] = s
        return self.lights[strength]

    def draw(self, land, p, item, now):
        p.s.blit(self.shade(p.w, p.h), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        x, y = round(p.w*FIRE_AT[0]), round(p.h*FIRE_AT[1])
        if item.get("lotus"):
            land.big_lotus(p, x, y, item["look"], now)
        elif item.get("fire"):
            lit = self.light(FIRE_LIGHT.get(item["look"], .6))
            box = lit.get_rect(center=(x, y - 5))
            ground = pygame.Surface(box.size)
            ground.blit(p.s, (0, 0), box)
            ground.blit(lit, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            glow = lit.copy()
            glow.fill((70, 34, 8), special_flags=pygame.BLEND_RGB_MULT)
            p.s.blit(ground, box, special_flags=pygame.BLEND_RGB_ADD)
            p.s.blit(glow, box, special_flags=pygame.BLEND_RGB_ADD)
            if self.flames is None:
                self.flames = []
                for t in range(campfire.FRAMES):
                    s = pygame.Surface((campfire.WIDTH, campfire.HEIGHT), pygame.SRCALPHA)
                    for j, row in enumerate(campfire.frame(t)):
                        for i, color in enumerate(row):
                            if color:
                                s.set_at((i, j), color)
                    self.flames.append(s)
            flame = self.flames[int(now*10) % len(self.flames)]
            p.s.blit(flame, (x - campfire.WIDTH//2, y - campfire.HEIGHT))


class Front:
    """Draws {"kind": "front"}; mainmenu.Home.items says what is in it."""

    def __init__(self, painter):
        self.painter, self.grid = painter, painter.grid
        self.texts, self.pictures = {}, {}

    # ---- pieces
    def box(self, area, spot):
        x, y, w, h = spot
        cw = self.grid.cw
        return pygame.Rect(area.x + round(x*cw), area.y + round(y*2*cw), round(w*cw), round(h*2*cw))

    def text(self, words, color, scale=1.0, bold=True, outline=False):
        key = words, color, scale, bold, outline
        s = self.texts.get(key)
        if s is None:
            if len(self.texts) > 300:
                self.texts.clear()
            s = self.painter.outlined(words, color, scale) if outline else \
                self.grid.font(bold, scale).render(words, True, color)
            self.texts[key] = s
        return s

    def put(self, target, words, color, at, scale=1.0, bold=True, side="midleft", fit=None, outline=False):
        while fit and scale > .6 and self.grid.font(bold, scale).size(words)[0] > fit:
            scale = round(scale - .05, 2)
        s = self.text(words, color, scale, bold, outline)
        target.blit(s, s.get_rect(**{side: at}))
        return s.get_width()

    def icon(self, name, color):
        n = max(1, round(self.grid.cw/3))
        key = name, color, n
        if key not in self.pictures:
            s = pygame.Surface((12*n, 12*n), pygame.SRCALPHA)
            for y, row in enumerate(ICONS[name]):
                for x, dot in enumerate(row):
                    if dot == "#":
                        s.fill(color, (x*n, y*n, n, n))
            self.pictures[key] = s
        return self.pictures[key]

    def button(self, target, box, edge, picked=False):
        cw = self.grid.cw
        thick, r = max(1, round(cw/6)), round(cw*.8)
        if picked:
            pygame.draw.rect(target, RING, box.inflate(cw*.8, cw*.8), max(1, round(cw/4)), border_radius=r+3)
        pygame.draw.rect(target, GOLD if picked else DARK, box, border_radius=r)
        pygame.draw.rect(target, GOLD if picked else edge, box, thick, border_radius=r)

    def bar(self, target, key, box, value, color, empty, dt):
        value = max(0, min(1, value))
        shown = self.painter.ease((key, "now"), value, dt, 14)
        late = self.painter.ease((key, "late"), value, dt, 3)
        target.fill(empty, box)
        for part, tone in ((late, (232, 232, 234)), (shown, color)):
            if part > 0:
                target.fill(tone, (box.x, box.y, max(1, round(box.w*part)), box.h))

    # ---- the whole menu
    def draw(self, target, area, item, now, dt):
        cw = self.grid.cw
        for tile in item["tiles"]:
            box = self.box(area, tile["box"])
            (self.person if tile.get("who") else self.tile)(target, box, tile, now, dt)
        self.quest(target, self.box(area, item["quest"]["box"]), item["quest"])
        x, y, _, _ = self.box(area, item["help_at"])
        for i, line in enumerate(item["help"]):
            self.put(target, line, MUTED, (x, y + round(i*2.2*cw)), .97, False, "topleft")
        x, y, _, _ = self.box(area, item["keys_at"])
        for key, what in (("Arrows", "move"), ("Enter", "open"), ("Esc", "quit")) if item["keys"] else ():
            name = self.text(key, INK, .92)
            plate = pygame.Rect(x, y, name.get_width() + round(1.6*cw), round(2.3*cw))
            pygame.draw.rect(target, KEY, plate, border_radius=round(cw*.4))
            target.blit(name, name.get_rect(center=plate.center))
            x = plate.right + round(.8*cw)
            x += self.put(target, what, MUTED, (x, plate.centery), .92, False) + round(2.2*cw)
        right, y, _, _ = self.box(area, item["place_at"])
        for words, color, scale, down in item["place"]:
            self.put(target, words, rgb(color), (right, y + round(down*2*cw)), scale, side="topright", outline=True)
        if item["explored"]:
            self.explored(target, self.box(area, item["explored"]["box"]), item["explored"], dt)
        self.fade(target, area, item["fade"], now)

    def fade(self, target, area, fade, now):
        """fade: [way, when it began]; its time starts with its first picture."""
        way, since = fade
        if way is None:
            return
        if since is None:
            fade[1] = since = now
        k = min(1, max(0, now-since)/FADE)
        if way == "in":
            if k >= 1:
                fade[0] = None
                return
            k = 1-k
        if k > 0:
            self.painter.pane(target, tuple(area), k)

    def tile(self, target, box, tile, now, dt):
        cw = self.grid.cw
        picked, on = tile["picked"], tile["on"]
        edge = EDGE if on else OFF_EDGE
        ink, tone = INK, GOLD
        if tile["calls"] and on:             # somebody waits here: it breathes
            k = .5 + .5*math.cos(now*2.6)
            edge = tuple(round(a + (b-a)*k) for a, b in zip(EDGE, GOLD))
        if picked:
            ink = tone = DARK if on else (60, 56, 40)
        elif not on:
            ink = tone = OFF
        if picked and not on:                # here, but nothing to pick
            pygame.draw.rect(target, RING, box.inflate(cw*.8, cw*.8), max(1, round(cw/4)), border_radius=round(cw*.8)+3)
            self.button(target, box, OFF_EDGE)
            ink = tone = MUTED
        else:
            self.button(target, box, edge, picked)
        picture = self.icon(tile["icon"], tone)
        target.blit(picture, picture.get_rect(midleft=(box.x + round(1.7*cw), box.centery)))
        x, right = box.x + round(7.3*cw), box.right - round(1.3*cw)
        sub, bad = tile["sub"], tile["short"]
        below = tile["below"]
        color = ink if picked else RED if bad else MUTED if on else OFF
        if sub and not below:
            right -= self.put(target, sub, color, (right, box.centery), .92, side="midright") + cw
        up = round(1.05*cw) if sub and below else 0
        self.put(target, tile["label"], ink, (x, box.centery - up), 1.3, fit=right - x)
        if sub and below:
            self.put(target, sub, color, (x, box.centery + round(1.5*cw)), .92)

    def person(self, target, box, tile, now, dt):
        cw = self.grid.cw
        picked, who = tile["picked"], tile["who"]
        self.button(target, box, who["edge"], False)
        if picked:                           # (gold behind the bars would drown them)
            pygame.draw.rect(target, GOLD, box, max(2, round(cw/4)), border_radius=round(cw*.8))
            pygame.draw.rect(target, RING, box.inflate(cw*.8, cw*.8), max(1, round(cw/4)), border_radius=round(cw*.8)+3)
        face = self.painter.picture(icons.portrait([who["name"].lower()]), max(1, cw//2))[0]
        target.blit(face, face.get_rect(midleft=(box.x + round(1.2*cw), box.centery)))
        x, right = box.x + 10*cw, box.right - round(1.3*cw)
        self.put(target, who["name"], who["color"] if tile["on"] else OFF, (x, box.y + round(2.2*cw)), 1.23)
        if who["points"]:
            words = self.text(str(who["points"]), DARK, 1)
            plate = pygame.Rect(0, 0, max(3*cw, words.get_width() + cw), round(2.5*cw))
            plate.midright = right, box.y + round(2.4*cw)
            pygame.draw.rect(target, GOLD, plate, border_radius=round(cw*.5))
            target.blit(words, words.get_rect(center=plate.center))
        y = box.y + round(4.8*cw)
        for stat, now_, most, color, empty in who["bars"]:
            wide = right - x - round(4*cw)
            self.bar(target, (who["name"], stat, "front"), pygame.Rect(x, y, wide, round(.95*cw)),
                     now_/max(1, most), rgb(color), rgb(empty), dt)
            self.put(target, f"{now_:g}", rgb(color), (right, y + round(.48*cw)), 1, side="midright")
            y += round(2.1*cw)
        if who["xp"] is not None:
            self.bar(target, (who["name"], "xp", "front"), pygame.Rect(x, y, right-x, max(2, round(cw/3))),
                     who["xp"], (160, 92, 184), (46, 38, 54), dt)
        size = max(4, round(1.15*cw))
        if who["buffs"]:                     # one square for each, what they are is in the help line
            left, top = (x, y - round(.35*cw)) if who["xp"] is None else (right - len(who["buffs"])*round(1.5*size), box.y + round(1.7*cw))
            for i in range(len(who["buffs"])):
                spot = pygame.Rect(left + i*round(1.5*size), top, size, size)
                pygame.draw.rect(target, (62, 84, 62), spot)
                pygame.draw.rect(target, (108, 220, 116), spot, max(1, cw//8))

    def quest(self, target, box, quest):
        cw = self.grid.cw
        self.button(target, box, WARM)
        picture = self.icon("quest", GOLD)
        target.blit(picture, picture.get_rect(midleft=(box.x + round(1.7*cw), box.centery)))
        x, y = box.x + round(7.3*cw), box.y + quest["pad"]*2*cw
        for words, look in quest["rows"]:
            color, scale, bold = {"title": (INK, 1.2, True), "side": (SIDE, 1, True), "text": (MUTED, .97, False)}[look]
            self.put(target, words, color, (x, y + round(1.25*cw)), scale, bold, fit=box.right - x - cw)
            y += round(quest["step"]*2*cw)

    def explored(self, target, box, found, dt):
        cw = self.grid.cw
        self.button(target, box, FOUND_EDGE)
        self.put(target, "Explored", INK, (box.x + round(1.5*cw), box.centery), 1.08)
        self.put(target, found["text"], INK, (box.right - round(1.5*cw), box.centery), 1.08, side="midright")
        bar = pygame.Rect(box.x + round(12.7*cw), 0, box.w - round(20*cw), round(1.6*cw))
        bar.centery = box.centery
        self.bar(target, found["key"], bar, found["value"], FOUND, FOUND_EMPTY, dt)
