"""Explore's cards, painted: the draw itself, its effects, and the panel on the
right. testcontent/explorehud.py decides what is dealt and when each card
opens (Show); every frame here is only a look at those times.

Cards are 96x134 of their own pixels, the effects have the scenery's pixels.
"""
import math
import random

import pygame

import icons
from .front import DARK, EDGE, FOUND, FOUND_EMPTY, GOLD, ICONS, INK, MUTED, OFF, RED, Front
from .text import rgb

WHITE, NIGHT, FOE = (255, 255, 255), (8, 6, 12), (255, 72, 52)
COLORS = {"Trash": (143, 143, 127), "Common": (222, 222, 228), "Uncommon": (95, 225, 95), "Rare": (95, 205, 255),
          "Epic": (226, 110, 236), "Legendary": (255, 206, 84)}
ORDER = tuple(COLORS)
CW, CH = 96, 134                             # a card, in its own pixels
FLIP, LAND, SLIDE = .16, .14, .12            # seconds
HEAVE, HOLD = .24, .08                       # before the fight the enemies rear up and slam down; then nothing moves
STRIKE, SLASH = .08, .42                     # the blade goes through, the halves fall apart
WARNING = "Low on SP: commons at most", "Draw anyway", "Not now"
SWEEP = .18                                  # Clear: the cards leave
DROP = .12                                   # the banners leave
PANEL = 29                                   # the panel on the right, in cells
POUCH = ("...##.##....", "...#######..", "....#####...", ".....###....", "...ooooooo..", "....#####...",
         "..########..", ".#########+.", "##########++", "#########+++", "########++++", ".#######+++.")
# The lotus on the back: angle, length, half width, color, which of the four beats lights it.
PETALS = ((-165, 30, 6, (120, 92, 160), 0), (-15, 30, 6, (120, 92, 160), 0), (-145, 32, 7, (150, 110, 186), 1),
          (-35, 32, 7, (150, 110, 186), 1), (-120, 34, 7, (184, 134, 206), 2), (-60, 34, 7, (184, 134, 206), 2),
          (-90, 37, 8, (224, 176, 226), 3))
BEATS = (.08, .30, .50, .68)
# How dark it gets around a rare card: (how much, seconds to get there, seconds it stays after).
HUSH = {"Rare": (.35, .12, .35), "Epic": (.62, .15, .5), "Legendary": (.9, .2, 2.6)}
SHAKE = {"Uncommon": (6, .2), "Rare": (10, .24), "Epic": (15, .32), "Legendary": (26, .55)}
FLASH = {"Uncommon": ((200, 255, 200), .2, 2), "Rare": ((190, 235, 255), .35, 2), "Epic": ((250, 200, 255), .45, 2),
         "Legendary": ((255, 250, 220), .85, 4)}


def mix(a, b, k):
    return tuple(round(x + (y-x)*k) for x, y in zip(a, b))


def clamp(v):
    return max(0, min(1, v))


def bump(t, start, force, life=.2):
    """A jolt: (x, y) at time t."""
    if not start <= t < start+life:
        return 0, 0
    k, n = force*(1 - (t-start)/life), int((t-start)*25 + .01)
    return k*(1, -1, .7, -.7)[n % 4], k*(-.8, .6, -.6, .5)[n % 4]


class Cards:
    """Draws {"kind": "cards", "show": Show}."""

    def __init__(self, painter):
        self.painter, self.grid = painter, painter.grid
        self.front = Front(painter)
        self.faces, self.backs, self.glows, self.small = {}, {}, {}, {}
        self.plates, self.lines, self.lamp = {}, {}, None
        self.low = self.light = self.sheet = self.half = None
        self.under_at = self.cut_at = None       # when under() last painted; which slash has cut the picture

    # ================================================================ where things are
    def places(self, area):
        """(the panel, card size, [left of each slot], top) in pixels."""
        cw = self.grid.cw
        panel = pygame.Rect(area.right - round((PANEL+3.4)*cw), area.y + round(3.5*cw), round(PANEL*cw), area.h - round(7*cw))
        left, room = area.x + round(3.4*cw), panel.x - area.x - round(6*cw)
        k = max(1, min(room // (4*CW + 27), int(area.h*.52) // CH))
        gap = min(22*k, (room - 4*CW*k) // 3)
        left += (room - 4*CW*k - 3*gap) // 2
        top = area.y + round(area.h*.44) - CH*k//2
        return panel, k, [left + i*(CW*k + gap) for i in range(4)], top

    # ================================================================ pictures of a card
    def frame(self, s, c):
        s.fill((8, 8, 10))
        r = pygame.Rect(1, 1, CW-2, CH-2)
        s.fill(c, r)
        light, dark = mix(c, WHITE, .55), mix(c, (0, 0, 0), .45)
        for color, line in ((light, (1, 1, CW-2, 1)), (light, (1, 1, 1, CH-2)), (dark, (1, CH-2, CW-2, 1)), (dark, (CW-2, 1, 1, CH-2))):
            s.fill(color, line)
        s.fill((8, 8, 10), (3, 3, CW-6, CH-6))

    @staticmethod
    def rays(s, box, c, strength, spokes=0):
        x0, y0, x1, y1 = box
        cx, cy = (x0+x1)/2, (y0+y1)/2
        for y in range(y0, y1+1):
            for x in range(x0, x1+1):
                v = round(max(0, 1 - math.hypot(x-cx, y-cy)/((x1-x0)*.62))*5)/5*strength
                if spokes and int((math.atan2(y-cy, x-cx)/math.tau + .5)*spokes*2) % 2:
                    v = min(1, v+.13)
                if v:
                    s.set_at((x, y), mix(s.get_at((x, y))[:3], c, v))

    @staticmethod
    def petals(s, k=None):
        """The lotus. k: how much of it has lit up in gold (None: it is only a picture)."""
        z = 4
        big = pygame.Surface((CW*z, CH*z), pygame.SRCALPHA)
        for degrees, long, wide, color, beat in PETALS:
            on = k is not None and k >= BEATS[beat]
            fill = WHITE if on and k < BEATS[beat]+.05 else (255, min(255, 214 + beat*8), 96 + beat*26) if on else color
            a = math.radians(degrees)
            half = [(i/20*long, math.sin(math.pi*i/20)*wide) for i in range(21)]
            points = [((48 + x*math.cos(a) - y*math.sin(a))*z, (78 + x*math.sin(a) + y*math.cos(a))*z)
                      for x, y in half + [(x, -y) for x, y in reversed(half)]]
            pygame.draw.polygon(big, fill, points)
            pygame.draw.polygon(big, (120, 76, 20) if on else (52, 40, 80), points, 3)
        s.blit(pygame.transform.smoothscale(big, (CW, CH)), (0, 0))

    def back(self, rarity, k, lit=None):
        """The back tells the rarity and nothing else."""
        step = None if lit is None else round(lit*50)
        key = rarity, k, step
        found = self.backs.get(key)
        if found:
            return found
        plain = self.backs.get((rarity, "art"))
        if plain is None:
            c = COLORS[rarity]
            plain = pygame.Surface((CW, CH))
            self.frame(plain, c)
            inside = pygame.Surface((CW-8, CH-8))
            inside.fill((26, 25, 42))
            for i in range(-CH, CW, 8):
                pygame.draw.line(inside, (31, 30, 51), (i-4, 0), (i-4+CH, CH))
            plain.blit(inside, (4, 4))
            pygame.draw.rect(plain, (66, 62, 104), (8, 8, CW-16, CH-16), 1)
            for x, y in ((8, 8), (CW-9, 8), (8, CH-9), (CW-9, CH-9)):
                plain.fill((110, 104, 160), (x-2, y-2, 5, 5))
            self.rays(plain, (12, 30, CW-13, CH-31), (90, 84, 150), .7)
            pygame.draw.line(plain, (110, 104, 160), (30, 86), (66, 86))
            pygame.draw.line(plain, (80, 76, 126), (36, 89), (60, 89))
            self.backs[rarity, "art"] = plain
        s = plain.copy()
        self.petals(s, lit)
        s = pygame.transform.scale(s, (CW*k, CH*k)).convert()
        if len(self.backs) > 90:
            self.backs = {key: v for key, v in self.backs.items() if key[1] == "art" or key[2] in (None, "grey")}
        self.backs[key] = s
        return s

    def grey(self, rarity, k):
        """The back of a card that is lost."""
        key = rarity, k, "grey"
        if key not in self.backs:
            s = pygame.transform.grayscale(self.back(rarity, k))
            self.tint(s, None, (52, 52, 56), .35)
            self.backs[key] = s
        return self.backs[key]

    def pouch(self, s, cx, cy, c, k):
        """What an item without a picture of its own has: a tied pouch in its rarity's color."""
        ink = (18, 15, 14)
        tones = {"#": mix(c, (70, 60, 54), .25), "+": mix(c, (20, 16, 18), .55), "o": (238, 226, 196)}
        spots = {(x, y): ch for y, row in enumerate(POUCH) for x, ch in enumerate(row) if ch != "."}
        at = lambda x, y, color: s.fill(color, (cx + (x-6)*k, cy + (y-6)*k, k, k))
        for x, y in spots:
            for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                at(x+i, y+j, ink)
        for (x, y), ch in spots.items():
            at(x, y, tones[ch])
        for x, y in ((2, 8), (2, 7), (3, 7)):
            at(x, y, mix(c, WHITE, .6))

    def seat(self, k):
        """Where a card is going to lie."""
        s = self.small.get(("seat", k))
        if s is None:
            s = self.small["seat", k] = pygame.Surface((CW*k, CH*k), pygame.SRCALPHA)
            s.fill((8, 10, 12, 70))
            pygame.draw.rect(s, (232, 224, 200, 130), s.get_rect(), k)
            pygame.draw.rect(s, (232, 224, 200, 45), s.get_rect().inflate(-8*k, -8*k), k)
        return s

    def emblem(self, s, name, color, cx, cy, k):
        for y, row in enumerate(ICONS[name]):
            for x, dot in enumerate(row):
                if dot == "#":
                    s.fill(color, (cx + (x-6)*k, cy + (y-6)*k, k, k))

    def write(self, s, words, color, x, y, high, k, fit=CW-14, side="center", outline=False):
        """Text on a card: x, y, high and fit in the card's own pixels."""
        scale = round(high*k/self.grid.ch, 2)
        while scale > .35 and self.grid.font(True, scale).size(words)[0] > fit*k:
            scale = round(scale - .03, 2)
        text = self.grid.font(True, scale).render(words, True, color)
        spot = text.get_rect(**{side: (round(x*k), round(y*k))})
        if outline:
            e = max(1, round(k*1.2))
            dark = self.grid.font(True, scale).render(words, True, (8, 8, 12))
            for i in (-e, 0, e):
                for j in (-e, 0, e):
                    s.blit(dark, spot.move(i, j))
        s.blit(text, spot)

    def face(self, card, k, item):
        key = id(card), k
        found = self.faces.get(key)
        if found and found[0] is card:
            return found[1]
        if len(self.faces) > 12:
            self.faces.clear()
        s = getattr(self, "face_" + card.kind)(card, k, item).convert()
        self.faces[key] = card, s
        return s

    def gems(self, s, c):
        for x, y in ((3, 3), (CW-4, 3), (3, CH-4), (CW-4, CH-4)):
            points = [(x-4, y), (x, y-4), (x+4, y), (x, y+4)]
            pygame.draw.polygon(s, mix(c, WHITE, .4), points)
            pygame.draw.polygon(s, (8, 8, 10), points, 1)

    def plate(self, rarity):
        """An item card with nothing on it yet."""
        if rarity in self.plates:
            return self.plates[rarity]
        c, rank = COLORS[rarity], ORDER.index(rarity)
        s = self.plates[rarity] = pygame.Surface((CW, CH))
        self.frame(s, c)
        s.fill((52, 42, 34), (4, 4, CW-8, CH-8))
        s.fill((74, 60, 46), (4, 4, CW-8, 1))
        s.fill((24, 19, 16), (7, 8, CW-14, 75))
        s.fill(mix((30, 28, 30), c, .1), (9, 10, CW-18, 71))
        self.rays(s, (9, 10, CW-10, 80), c, .34 + .05*rank, 8 if rank >= 3 else 0)
        pygame.draw.rect(s, (98, 80, 58), (9, 10, CW-18, 71), 1)
        s.fill((226, 208, 168), (6, 86, CW-12, CH-93))
        s.fill((244, 232, 200), (6, 86, CW-12, 2))
        s.fill((176, 150, 108), (6, CH-10, CW-12, 3))
        s.fill((184, 160, 118), (14, 102, CW-28, 1))
        if rank >= 3:
            self.gems(s, c)
        return s

    def face_item(self, card, k, item):
        c, s = COLORS[card.rarity], self.plate(card.rarity).copy()
        if card.cells:
            picture = self.painter.picture(card.cells, 4)[0]
            spot = picture.get_rect(center=(48, 45))
            shade = picture.copy()
            shade.fill((0, 0, 0, 120), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(shade, spot.move(2, 2))
            s.blit(picture, spot)
        else:
            self.pouch(s, 48, 46, c, 4)
        s = pygame.transform.scale(s, (CW*k, CH*k))
        self.write(s, card.name, (44, 32, 20), 48, 94.5, 10, k)
        for i, line in enumerate(card.sub.split("|")):
            self.write(s, line, (92, 70, 40), 48, 108.5 + i*8.5, 7.6, k)
        if card.amount > 1:
            self.write(s, f"x{card.amount}", WHITE, CW-13, 79, 17, k, 50, "bottomright", True)
        return s

    def face_info(self, card, k, item):
        s = pygame.Surface((CW, CH))
        self.frame(s, COLORS[card.rarity])
        s.fill((22, 58, 88), (4, 4, CW-8, CH-8))
        for x in range(4, CW-4, 8):
            s.fill((29, 70, 103), (x, 4, 1, CH-8))
        for y in range(4, CH-4, 8):
            s.fill((29, 70, 103), (4, y, CW-8, 1))
        for radius, color in ((36, (126, 200, 236)), (35, (12, 34, 54)), (33, (74, 140, 178)), (32, (236, 222, 186))):
            pygame.draw.circle(s, color, (48, 46), radius)
        self.emblem(s, "hunt" if card.item == "Tracks" else "map", (40, 74, 104), 48, 46, 4)
        s.fill((126, 200, 236), (10, 102, CW-20, 1))
        pygame.draw.polygon(s, (8, 8, 10), [(CW-5, CH-12), (CW-5, CH-5), (CW-12, CH-5)])
        pygame.draw.polygon(s, (126, 200, 236), [(CW-12, CH-5), (CW-12, CH-12), (CW-5, CH-12)])
        s = pygame.transform.scale(s, (CW*k, CH*k))
        self.write(s, card.name, (240, 248, 252), 48, 94, 10, k)
        for i, line in enumerate(card.sub.split("|")):
            self.write(s, line, (168, 214, 236), 48, 109 + i*8.5, 7.6, k)
        return s

    def face_enemy(self, card, k, item):
        """It stands in its own patch, in red light."""
        s = pygame.Surface((CW, CH))
        self.frame(s, COLORS[card.rarity])
        ground = self.ground(item)
        if self.lamp is None:                        # red light from the middle, in steps
            self.lamp = pygame.Surface((88, 100))
            for y in range(100):
                for x in range(88):
                    light = round(max(0, 1.25 - math.hypot((x-44)/50, (y-58)/46))*5)/5
                    self.lamp.set_at((x, y), (int(180*light), int(63*light), int(53*light)))
        lit = pygame.transform.grayscale(ground)
        lit.blit(self.lamp, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        s.fill((34, 6, 10), (4, 4, 88, 100))
        for _ in range(2):                           # (twice: it shines brighter than the picture is)
            s.blit(lit, (4, 4), special_flags=pygame.BLEND_RGB_ADD)
        s.fill((30, 6, 10), (4, 104, CW-8, CH-108))
        pygame.draw.ellipse(s, (26, 4, 8), (32, 69, 33, 7))
        if card.cells:
            picture = self.painter.picture(card.cells, 2)[0]
            s.blit(picture, picture.get_rect(midbottom=(48, 74)))
        mark = (255, 96, 70)
        for x, way in ((CW-8, -1), (7, 1)):
            for y, down in ((7, 1), (100, -1)):
                if way == down == 1:                 # (the level is there)
                    continue
                for t in range(2):
                    pygame.draw.line(s, mark, (x, y+t*down), (x + way*(11-t*2), y+t*down))
                    pygame.draw.line(s, mark, (x+t*way, y), (x+t*way, y + down*(11-t*2)))
        shield = [(7, 7), (25, 7), (25, 20), (16, 29), (7, 20)]
        pygame.draw.polygon(s, mark, shield)
        pygame.draw.polygon(s, (8, 8, 10), shield, 1)
        pygame.draw.polygon(s, (74, 12, 18), [(9, 9), (23, 9), (23, 19), (16, 26), (9, 19)])
        s.fill(mark, (4, 104, CW-8, 2))
        s = pygame.transform.scale(s, (CW*k, CH*k))
        self.write(s, card.name, (255, 240, 226), 48, 117.5, 10, k)
        self.write(s, str(card.level), (255, 240, 226), 16.4, 16.5, 11, k, 13)
        return s

    def ground(self, item):
        """A piece of the patch's scenery, 88x100."""
        lands, scene = self.painter.lands, item["scene"]
        if scene["kind"] != "scene" or lands is None:
            s = pygame.Surface((88, 100))
            s.fill((60, 70, 56))
            return s
        whole = lands.scene(scene["patch"], scene, *lands_room(self.grid, item["size"]), scene["light"])
        s = pygame.Surface((88, 100))
        s.blit(whole, (0, 0), (max(0, whole.get_width()//2 - 44), max(0, whole.get_height() - 120), 88, 100))
        return s

    def glow(self, color, strong, k):
        key = color, strong, k
        if key not in self.glows:
            m = 24                                   # around the card, in its own pixels
            s = pygame.Surface(((CW+2*m)//3, (CH+2*m)//3), pygame.SRCALPHA)
            s.fill((*color, 0))
            pygame.draw.rect(s, (*color, 255 if strong else 170), (6, 6, s.get_width()-12, s.get_height()-12), border_radius=2)
            # A soft edge: smaller, then bigger again.
            soft = pygame.transform.smoothscale(s, (s.get_width()//3, s.get_height()//3))
            self.glows[key] = pygame.transform.smoothscale(soft, ((CW+2*m)*k, (CH+2*m)*k))
        return self.glows[key]

    # ================================================================ effects, in the scenery's pixels
    @staticmethod
    def polygon(s, color, points):
        pygame.draw.polygon(s, color, [(round(x), round(y)) for x, y in points])

    @staticmethod
    def star(s, x, y, r, c):
        s.fill(c, (x-r, y, 2*r+1, 1))
        s.fill(c, (x, y-r, 1, 2*r+1))

    def sparks(self, s, x, y, c, t, count, seed, power=1.0, life=.5):
        if not 0 <= t < life:
            return
        z, q, k = self.z, random.Random(seed), t/life
        for i in range(count):
            a, v = q.random()*math.tau, (26 + q.random()*52)*power*z
            e = 1 - (1-k)**2.6
            px, py = x + math.cos(a)*(10*z + v*e), y + math.sin(a)*(14*z + v*e*.8) + 16*z*k*k
            r = 2 if q.random() < .45 and k < .5 else 1
            if k > .65 + q.random()*.35:
                continue
            color = WHITE if k < .18 else mix(c, WHITE, .35*(1-k))
            if i % 5 == 0 and k < .7:
                self.star(s, round(px), round(py), 2, color)
            else:
                s.fill(color, (round(px), round(py), r, r))

    def fan(self, s, x, y, c, t, life, count=12, size=95):
        """Rays of light behind a card."""
        if not 0 <= t < life:
            return
        k = t/life
        color = (*c, int(150*(1-k)**1.2))
        long = size*self.z*min(1, .55 + t*6)
        for i in range(count):
            g, w = i*math.tau/count + t*.9, .11 if i % 2 else .06
            l = long*(1 if i % 2 else .75)
            self.polygon(s, color, [(x, y), (x + math.cos(g-w)*l, y + math.sin(g-w)*l), (x + math.cos(g+w)*l, y + math.sin(g+w)*l)])

    def ring(self, s, x, y, c, t, life=.28, size=46):
        if not 0 <= t < life:
            return
        k = t/life
        r = (14 + size*(1 - (1-k)**2.5))*self.z
        color = (*mix(WHITE, c, min(1, k*2)), int(255*(1 - k*.7)))
        pygame.draw.ellipse(s, color, (round(x-r), round(y-r*1.1), round(2*r), round(2.2*r)), max(1, round(5*(1-k))))

    def beam(self, s, x, c, t, life, wide):
        if not 0 <= t < life:
            return
        k = t/life
        w = max(1, wide*self.z*(1-k)**1.5*(.5 if t < .04 else 1))
        for m, a in ((1.7, 60), (1, 130), (.45, 235)):
            s.fill((*(c if m > .5 else mix(c, WHITE, .8)), int(a*(1-k))), (round(x-w*m), 0, max(1, round(2*w*m)), s.get_height()))

    def pull(self, s, x, y, c, k, seed, count):
        """What a card draws in while it charges."""
        q = random.Random(seed)
        for i in range(count):
            a, u = q.random()*math.tau, (k*2.2 + q.random()) % 1
            r = (1-u)**1.4*(62 + q.random()*30)*self.z
            b = 2 if i % 3 == 0 else 1
            s.fill(mix(c, WHITE, u), (round(x + math.cos(a+u)*r), round(y + math.sin(a+u)*r), b, b))

    def bolt(self, s, x, y, c, seed, long):
        q = random.Random(seed)
        a, z = q.random()*math.tau, self.z
        points = [(x + math.cos(a)*18*z, y + math.sin(a)*25*z)]
        for _ in range(5):
            g = a + q.uniform(-.9, .9)
            points.append((points[-1][0] + math.cos(g)*long*z/5, points[-1][1] + math.sin(g)*long*z/5))
        pygame.draw.lines(s, c, False, points, 3)
        pygame.draw.lines(s, mix(c, WHITE, .85), False, points, 1)

    def behind(self, s, show, now, spots):
        for i, card in enumerate(show.cards):
            u = now - show.hit(i)
            if u < 0:
                continue
            x, y = spots[i]
            c, r = COLORS[card.rarity], card.rarity
            if card.kind == "enemy":
                self.fan(s, x, y, FOE, u, .5, 12, 80)
            elif card.plain:
                self.fan(s, x, y, c, u, .32, 8, 42 if r == "Common" else 32)
            elif r == "Uncommon":
                self.fan(s, x, y, c, u, .9, 14, 100)
            elif r == "Rare":
                self.beam(s, x, c, u, .6, 24)
                self.fan(s, x, y, c, u, 1.0, 16, 130)
            elif r == "Epic":
                self.beam(s, x, c, u, .7, 30)
                self.fan(s, x, y, c, u, 1.3, 18, 190)
                self.fan(s, x, y, (130, 80, 255), u-.05, 1.0, 11, 150)
            else:
                fade = max(0, .32 - max(0, u-2.4)*.3) if u > 1.1 else 1 - u/1.6
                for count, turn, tone, long in ((16, u*.45, GOLD, 260), (9, -u*.3, (255, 150, 50), 220)):
                    for j in range(count):
                        g, w = j*math.tau/count + turn, .09 if j % 2 else .045
                        l = long*self.z*min(1, .4 + u*7)
                        self.polygon(s, (*tone, int(170*fade)), [(x, y), (x + math.cos(g-w)*l, y + math.sin(g-w)*l),
                                                                 (x + math.cos(g+w)*l, y + math.sin(g+w)*l)])
                self.beam(s, x, GOLD, u, .95, 48)
        if show.slide and 0 < now-show.slide < SLIDE:
            for i, card in enumerate(show.cards):
                if card.kind == "enemy" and show.order[i] != i:
                    x, y = spots[i]
                    for j in range(9):
                        s.fill((*WHITE, 170), (round(x + 19*self.z), round(y + (j*6-24)*self.z), 18 + (j*7) % 23, 2))

    def before(self, s, show, now, spots, quiet):
        z, w, h = self.z, *s.get_size()
        tick = int(now*25)
        for i, card in enumerate(show.cards):
            x, y = spots[i]
            c, r, u = COLORS[card.rarity], card.rarity, now - show.hit(i)
            k = show.charging(i, now)
            if k and k < (.86 if r == "Legendary" else 1):
                self.pull(s, x, y, c, k*show.charge[i]*1.6, i, int({"Rare": 14, "Epic": 34, "Legendary": 60}.get(r, 6)*min(1, k*2)))
            if r == "Epic" and (k > .25 or 0 <= u < .36):
                for j in range(2 if k else 7):
                    self.bolt(s, x, y, c if j % 2 else (150, 100, 255), tick*7+j, 26 + 30*k if k else 90)
            if r == "Legendary" and show.flip[i]:
                for n, beat in enumerate(BEATS):         # gold for every pair of petals
                    v = now - show.flip[i] + show.charge[i]*(1-beat)
                    self.ring(s, x, y+4, GOLD, v, .3, 30 + n*16)
                    self.sparks(s, x, y+4, GOLD, v, 10 + n*8, 30+n, .7 + .2*n, .35)
            if u < 0:
                continue
            if card.kind == "enemy":
                self.sparks(s, x, y, FOE, u, 38, 2+i, 1.1, .5)
                self.ring(s, x, y, FOE, u)
            elif card.plain:
                self.sparks(s, x, y, c, u, 16 if r == "Common" else 8, 1+i, .8, .34)
            elif r == "Uncommon":
                self.sparks(s, x, y, c, u, 50, 4+i, 1.2, .6)
                self.ring(s, x, y, c, u, .32, 56)
            elif r == "Rare":
                self.sparks(s, x, y, c, u, 90, 5+i, 1.6, .75)
                self.ring(s, x, y, c, u, .34, 70)
                self.ring(s, x, y, WHITE, u-.08, .32, 52)
                if u < .7:                               # ice
                    q = random.Random(8)
                    for j in range(12):
                        g = j*math.tau/12 + q.uniform(-.2, .2)
                        far = (20 + (1 - (1-u/.7)**3)*q.uniform(40, 72))*z
                        px, py, l = x + math.cos(g)*far, y + math.sin(g)*far, 8*z*(1-u/.7)
                        pygame.draw.line(s, mix(c, WHITE, .5), (px, py), (px + math.cos(g)*l, py + math.sin(g)*l), 2)
            elif r == "Epic":
                self.sparks(s, x, y, c, u, 130, 6+i, 1.9, .9)
                for tone, late, size in ((c, 0, 86), (WHITE, .07, 64), ((150, 100, 255), .14, 110)):
                    self.ring(s, x, y, tone, u-late, .4, size)
                if u > .1 and not quiet:                 # gems circle it
                    for j in range(6):
                        g, far = j*math.tau/6 + u*2.2, min(1, (u-.1)*5)*z
                        px, py = x + math.cos(g)*27*far, y + math.sin(g)*33*far
                        self.polygon(s, mix(c, WHITE, clamp(.25 + .25*math.sin(u*9+j))), [(px-2, py), (px, py-3), (px+2, py), (px, py+3)])
            else:
                self.sparks(s, x, y, GOLD, u, 240, 7, 2.7, 1.2)
                self.sparks(s, x, y, (255, 150, 60), u-.1, 120, 9, 2.1, 1.0)
                for tone, late, size in ((WHITE, 0, 90), (GOLD, .07, 130), ((255, 160, 60), .15, 170), (WHITE, .24, 200)):
                    self.ring(s, x, y, tone, u-late, .55, size)
                if .15 < u < 5:                          # it rains gold
                    q = random.Random(11)
                    for j in range(70):
                        px, v, start, b = q.random()*w, 34 + q.random()*46, q.random()*(h+20), q.random()
                        if u < .15 + b*.5 or u > 3.4 + b*1.4:
                            continue
                        py, turn = (start + u*v) % (h+20) - 10, (int(u*10)+j) % 4
                        s.fill((255, 244, 190) if turn == 0 else GOLD if turn < 3 else (214, 150, 40),
                               (round(px + math.sin(u*3+j)*3) - turn % 2, round(py), 1 + 2*(turn % 2), 2))
            if card.kind != "enemy" and not card.plain and u > .5 and not (quiet and r != "Legendary"):
                for j in range({"Uncommon": 1, "Legendary": 7}.get(r, 3)):
                    q = random.Random(j + int(now*6)*9 + i*77)
                    self.star(s, round(x + q.randint(-22, 22)*z), round(y + q.randint(-29, 29)*z), q.choice((1, 2)), mix(c, WHITE, .6))
        if show.slide:
            foes = [spots[i][0] for i, card in enumerate(show.cards) if card.kind == "enemy"]
            self.sparks(s, sum(foes)/len(foes), spots[0][1], GOLD, now-show.slide-SLIDE, 34, 4, 1.2, .42)
        if show.slam and now >= show.slam:               # they come down on the ground
            u = now - show.slam
            for i, card in enumerate(show.cards):
                if card.kind != "enemy":
                    continue
                x, y = spots[i]
                self.sparks(s, x, y, FOE, u, 60, 20+i, 2.0, .6)
                self.ring(s, x, y, FOE, u, .34, 120)
                self.ring(s, x, y, WHITE, u-.05, .3, 80)
                if u < .55:                              # dust along the lower edge
                    q, e = random.Random(40+i), 1 - (1-u/.55)**3
                    for j in range(34):
                        side = q.uniform(-1, 1)
                        px, py = x + side*(19 + e*60*q.random())*z, y + (27 - e*q.random()*16)*z
                        b = round(q.choice((2, 3, 4))*(1-u/.55)) + 1
                        s.fill(mix((186, 150, 128), (60, 44, 44), u/.55), (round(px), round(py), b, b))

    # ================================================================ a frame
    def big(self, target, words, color, at, high, age):
        """A word that snaps in: too big for two frames, then it holds."""
        scale = round(high*(1.9 if age < .04 else 1.3 if age < .08 else 1), 2)
        key = words, color if age >= .08 else WHITE, scale
        s = self.small.get(key)
        if s is None:
            font, e = self.grid.font(True, scale), max(2, round(self.grid.cw*.4))
            text, dark = font.render(words, True, key[1]), font.render(words, True, (10, 6, 8))
            s = pygame.Surface((text.get_width()+2*e, text.get_height()+2*e), pygame.SRCALPHA)
            for i, j in ((0, 0), (e, 0), (2*e, 0), (0, e), (2*e, e), (0, 2*e), (e, 2*e), (2*e, 2*e)):
                s.blit(dark, (i, j))
            s.blit(text, (e, e))
            self.small[key] = s
        target.blit(s, s.get_rect(center=at))

    def tint(self, target, area, color, k):
        """The whole picture goes that far towards a color."""
        if k <= .004:
            return
        k = min(1, k)
        if k:
            box = area or target.get_rect()          # (a see-through sheet: six times as fast as blending fills)
            if self.sheet is None or self.sheet.get_width() < box.w or self.sheet.get_height() < box.h:
                self.sheet = pygame.Surface(box.size).convert()
            self.sheet.fill(color, (0, 0, *box.size))
            self.sheet.set_alpha(round(255*k))
            target.blit(self.sheet, box, (0, 0, *box.size))

    def look(self, area, show, now):
        """Everything about this moment that more than one layer needs."""
        if show.slam and now >= show.slam:           # a hit that heavy stops everything for a beat
            now = max(show.slam, now - HOLD)
        cw = self.grid.cw
        panel, k, slots, top = self.places(area)
        self.unit = unit = max(1, cw//2)
        self.z = CW*k/unit/38.4
        legend = next((i for i, c in enumerate(show.cards) if c.rarity == "Legendary"), None)
        quiet = legend is not None and (show.charging(legend, now) > 0 or 0 <= now-show.hit(legend) < 1.1)
        dark = .42 if show.alarm and now >= show.alarm and not show.won else 0
        if show.slam and not show.won:               # and darker while they heave
            dark += .3*clamp((now-show.slam+HEAVE)/(HEAVE*.7))
        jolts = [(t, 3, .12) for t in show.land]
        for i, card in enumerate(show.cards):
            if not show.flip[i]:
                continue
            force, life = (13, .2) if card.kind == "enemy" else SHAKE.get(card.rarity, (0, .1))
            jolts.append((show.hit(i), force, life))
            if card.rarity == "Legendary":
                jolts += [(show.flip[i] - show.charge[i]*(1-beat), 4+3*n, .16) for n, beat in enumerate(BEATS)]
            if card.rarity in HUSH:
                most, rise, stay = HUSH[card.rarity]
                since = now - show.flip[i] + show.charge[i]
                after = now - show.hit(i)
                if since > 0:
                    level = most*min(1, since/rise)
                    if card.rarity == "Legendary" and after > 0:
                        level = .72 if after < 1 else .5
                    dark = max(dark, level*clamp(1 - (after-stay)/.4))
        if show.slide:
            jolts.append((show.slide+SLIDE, 11, .2))
        shake = [0, 0]
        for jolt in jolts:
            x, y = bump(now, *jolt)
            shake = [shake[0] + x*cw/9.4, shake[1] + y*cw/9.4]
        left = []
        for i in range(len(show.cards)):
            x = slots[i]
            if show.slide and show.order[i] != i:
                x += (slots[show.order[i]] - x)*clamp((now-show.slide)/SLIDE)**2
            left.append(x)
        spots = [((x + CW*k/2 - area.x)/unit, (top + CH*k/2 - area.y)/unit) for x in left]
        # The part of the effects that lies over the cards (in the scenery's pixels).
        strip = pygame.Rect(0, (top - area.y)//unit - round(5*self.z), (panel.x-area.x)//unit, CH*k//unit + round(10*self.z))
        return now, panel, k, top, legend, quiet, dark, shake, left, spots, strip

    def under(self, p, area, show, now):
        """The dark, and the light behind the cards. It goes into the small
        scenery before that is blown up: there it costs next to nothing."""
        show = show.now()
        if show.slash and self.cut_at == show.slash:
            return                                   # (the picture is cut in two: draw())
        at = now
        now, *_, legend, quiet, dark, _, _, spots, strip = self.look(area, show, now)
        self.tint(p.s, None, (6, 10, 8), .3)
        if dark:
            self.tint(p.s, None, NIGHT, dark)
        size = p.s.get_size()
        if self.low is None or self.low.get_size() != size:
            self.low, self.light = (pygame.Surface(size, pygame.SRCALPHA) for _ in range(2))
        if show.cards and not show.gone:
            for s, paint in ((self.light, lambda s: self.behind(s, show, now, spots)),
                             (self.low, lambda s: self.before(s, show, now, spots, quiet))):
                s.fill((0, 0, 0, 0))
                paint(s)
            p.s.blit(self.light, (0, 0))
            for part in ((0, 0, p.w, strip.y), (0, strip.bottom, p.w, p.h-strip.bottom), (strip.right, strip.y, p.w-strip.right, strip.h)):
                p.s.blit(self.low, part[:2], part)   # (over the cards it comes in draw())
        self.under_at = at

    def draw(self, target, area, item, now, dt):
        show = item["show"].now()
        if show.slash and self.cut_at == show.slash and now >= show.slash + STRIKE:
            self.halves(target, area, now - show.slash - STRIKE)
            return
        real, below = now, self.under_at == now
        now, panel, k, top, legend, quiet, dark, shake, left, spots, strip = self.look(area, show, now)
        if not below:                                # (a patch without scenery of its own)
            self.tint(target, area, (6, 10, 8), .3)
            self.tint(target, area, NIGHT, dark)
        self.panel(target, panel, item, show, now, dt)
        self.tint(target, panel, NIGHT, dark*.5)     # (it stays readable)
        self.banners(target, area, panel, show, real)
        for i, x in enumerate(self.places(area)[2]):
            if show.gone or i >= len(show.cards) or real < show.land[i]:
                target.blit(self.seat(k), (round(x), round(top)))
        if not show.cards:
            self.warm(show, k, item)
            return
        for i in sorted(range(len(show.cards)), key=lambda i: show.cards[i].kind == "enemy"):
            self.card(target, area, item, show, i, left[i] + shake[0], top + shake[1], k, now, quiet, legend)
        if show.gone:
            return
        self.warm(show, k, item)
        if below:
            box = self.low.subsurface(strip).get_bounding_rect()
            if box.w and box.h:
                u = self.unit
                big = pygame.transform.scale(self.low.subsurface(box.move(strip.topleft)), (box.w*u, box.h*u))
                target.blit(big, (area.x + (strip.x+box.x)*u, area.y + (strip.y+box.y)*u))
        self.words(target, area, show, now, left, top, k, panel, legend)
        for i, card in enumerate(show.cards):
            color, force, frames = FLASH.get(card.rarity, (WHITE, 0, 1))
            if card.kind == "enemy":
                color, force, frames = WHITE, .3, 1
            n = (now - show.hit(i))*25
            if force and 0 <= n < frames:
                self.tint(target, area, color, force*(1 - n/frames))
        if show.won and now - show.won < .09:
            self.tint(target, area, WHITE, .45 if now - show.won < .04 else .2)
        if show.slam and real >= show.slam:
            u = real - show.slam
            self.tint(target, area, WHITE, .8 if u < .04 else .35 if u < HOLD else 0)
            x, y = bump(real, show.slam + HOLD, 30*self.grid.cw/9.4, .4)       # everything shakes, not only the cards
            if x or y:
                target.subsurface(area.clip(target.get_rect())).scroll(round(x*.6), round(y))
        if show.slash and real >= show.slash:
            self.strike(target, area, real - show.slash, show)

    # ---- the cut to the fight
    def edge(self, area, x):
        """How high the blade is at x."""
        return round(area.h*(.86 - .73*x/area.w))

    def strike(self, target, area, t, show):
        """The blade goes through the picture, and then the picture is in two."""
        if t >= STRIKE:
            if self.half is None or self.half.get_size() != area.size:
                self.half = pygame.Surface(area.size).convert()
            self.half.blit(target, (0, 0), area)
            self.cut_at = show.slash
            self.halves(target, area, t - STRIKE)
            return
        reach, thick, u = area.w*min(1, t/(STRIKE*.7)), 5*self.unit, self.unit*2
        for x in range(0, round(reach), u):
            wide = round(thick*min(1, .3 + (reach-x)/area.w*3))
            target.fill(WHITE, (area.x+x, area.y + self.edge(area, x) - wide, u, 2*wide))

    def halves(self, target, area, t):
        """The two halves slide apart, slowly and then all at once."""
        target.fill((5, 4, 6), area)
        t = t/(SLASH-STRIKE)
        if t >= 1:
            return
        far, u, rim = round(area.h*(.02 + .9*t**3)), self.unit*2, max(1, round(3*self.unit*(1-t)))
        for x in range(0, area.w, u):
            y = self.edge(area, x)
            target.blit(self.half, (area.x+x, area.y-far), (x, 0, u, y))
            target.blit(self.half, (area.x+x, area.y+y+far), (x, y, u, area.h-y))
            target.fill(WHITE, (area.x+x, area.y+y-far-rim, u, rim))
            target.fill(WHITE, (area.x+x, area.y+y+far, u, rim))

    def warm(self, show, k, item):
        """Get one more picture ready, so that no card has to be painted in
        the very frame it opens."""
        for card in show.cards:
            if (id(card), k) not in self.faces:
                self.face(card, k, item)
                return
        if not show.cards:
            for rarity in ORDER:
                if (rarity, k, None) not in self.backs:
                    self.back(rarity, k)
                    return
                if rarity not in self.plates:
                    self.plate(rarity)
                    return

    @staticmethod
    def heave(t):
        """How high the enemies have reared up, t seconds after they slam
        down: slowly up, down at once."""
        if not -HEAVE < t < 0:
            return 0
        return 1 - (1 - clamp((t+HEAVE)/(HEAVE-.05)))**2 if t < -.05 else -t/.05

    def card(self, target, area, item, show, i, x, y, k, now, quiet, legend):
        card, land = show.cards[i], show.land[i]
        if now < land - LAND:
            return
        foe = card.kind == "enemy"
        y += (1 - min(1, (now-land+LAND)/LAND))**2 * area.h*.75
        if show.gone:                                # swept away, the left one first
            y += clamp((now - show.gone - i*.02)/(SWEEP-.06))**2 * area.h*.75
        if show.slam:
            t = now - show.slam
            if foe:
                y -= 15*k*self.heave(t)
            if foe and 0 <= t < .12:
                y += 5*k*(1 - t/.12)
            elif not foe and 0 < t < .24:            # the others jump
                y -= 9*k*math.sin(math.pi*t/.24)
        flip, rare = show.flip[i], card.rarity
        u = (now-flip)/FLIP if flip else -1
        up, wide = u >= .5, abs(math.cos(math.pi*u)) if 0 < u < 1 else 1
        age, since, charge = now - show.hit(i), now - land, show.charging(i, now)
        held = rare == "Legendary" and charge > .86      # the last moment before gold: dead still
        if charge and not held:
            x += (1 + charge*{"Rare": 3, "Epic": 5, "Legendary": 7}.get(rare, 2))*(1, -1)[int(now*25) % 2] * self.grid.cw/9.4
        if up:
            s = self.face(card, k, item)
        else:
            s = self.back(rare, k, charge if rare == "Legendary" and charge else None)
        special = not card.plain and not foe and rare != "Uncommon"
        white = .6 if 0 <= since < .05 else 0
        if charge:
            white = 1 if held else .35*charge**3 if rare == "Legendary" else .5*charge**2
        if 0 <= age < (.09 if special else .05):
            white = 1
        elif 0 <= age < .15:
            white = .45
        if foe and show.slide and 0 <= now-show.slide-SLIDE < .06:
            white = .7
        dim = 0
        if quiet and i != legend:
            dim = .62
        elif show.alarm and now >= show.alarm and not show.won and not (foe and up):
            dim = .6
        elif foe and show.won:
            dim = .6
        if i in show.lost:                           # they ran: nobody will ever know
            s, dim, white = self.grey(rare, k), .3, 0
        size = max(2, int(CW*k*wide)), CH*k
        spot = pygame.Rect(round(x + (CW*k-size[0])/2), round(y), *size)
        if wide > .55 and dim < .5 and i not in show.lost and not show.gone:
            color = FOE if foe and up else COLORS[rare]
            strong = bool(charge or 0 <= age < .5 or up and (special or foe) or 0 <= since < .1)
            light = self.glow(color, strong, k)
            if wide < 1:
                light = pygame.transform.scale(light, (max(2, round(light.get_width()*wide)), light.get_height()))
            box = light.get_rect(center=spot.center)
            if wide < 1:
                target.blit(light, box)
            else:                                    # (not what the card hides anyway)
                hole = spot.inflate(-4*k, -4*k)
                for part in (pygame.Rect(box.x, box.y, box.w, hole.y-box.y), pygame.Rect(box.x, hole.bottom, box.w, box.bottom-hole.bottom),
                             pygame.Rect(box.x, hole.y, hole.x-box.x, hole.h), pygame.Rect(hole.right, hole.y, box.right-hole.right, hole.h)):
                    target.blit(light, part, part.move(-box.x, -box.y))
        gleam = None
        if up and special and not dim:
            gleam = (age-.35)/.4 if age < 1.2 else ((age-1.2) % 1.5)/.45
        if wide < 1:
            s = pygame.transform.scale(s, size)
        elif white or dim or gleam and 0 < gleam < 1:
            s = s.copy()
        if gleam and 0 < gleam < 1:
            band = pygame.Surface(size, pygame.SRCALPHA)
            at = (-.6 + gleam*2.2)*size[0]
            self.polygon(band, (*WHITE, 150), [(at, 0), (at + size[0]*.24, 0), (at - size[0]*.28, size[1]), (at - size[0]*.52, size[1])])
            s.blit(band, (0, 0))
        if white:
            self.tint(s, None, (255, 255, 254), white)
        if dim:
            self.tint(s, None, (8, 9, 10), dim)
        target.blit(s, spot)
        if foe and show.won and up and show.beaten:
            self.big(target, "Beaten", (236, 226, 210), spot.center, 1.4, 1)
        if card.new and up and age >= .24 and card.kind == "item":
            grow = 1.35 if age < .29 else 1
            name = self.front.text("NEW", DARK, round(.55*k*grow*10/self.grid.cw, 2) if self.grid.cw > 10 else round(.5*k*grow, 2))
            plate = name.get_rect().inflate(6*k*grow, 2*k)
            plate.topright = spot.right - 4*k, spot.y + 4*k
            pygame.draw.rect(target, WHITE if age < .33 else GOLD, plate, border_radius=2*k)
            target.blit(name, name.get_rect(center=plate.center))

    def words(self, target, area, show, now, left, top, k, panel, legend):
        """The signal of a fight, and what they got."""
        cw, above = self.grid.cw, top - round(4*self.grid.cw)
        if show.slam:
            above -= round(15*k*self.heave(now-show.slam))
        foes = [i for i, c in enumerate(show.cards) if c.kind == "enemy" and show.flip[i] and now >= show.hit(i)]
        if foes and not show.won:
            if show.slide and now >= show.slide + SLIDE:
                middle = sum(left[i] for i in foes)/len(foes) + CW*k/2
                self.big(target, f"{len(foes)} enemies!", FOE, (middle, above), 2.8, now-show.slide-SLIDE)
            elif not show.slide:
                for i in foes:
                    self.big(target, "!", FOE, (left[i] + CW*k/2, above), 4.4, now-show.hit(i))
        if legend is not None and now >= show.hit(legend) + .2:
            self.big(target, "LEGENDARY!", GOLD, (left[0] + (left[-1]+CW*k-left[0])/2, above), 3.6, now-show.hit(legend)-.2)
        said = show.said
        if said:
            middle, y = (area.x + panel.x)//2, top + CH*k + round(3*cw)
            rows, row = [], []
            for words, rarity in said:
                s = self.front.text(words, mix(COLORS.get(rarity, INK), WHITE, .25), 1.1, True, True)
                if row and sum(t.get_width() for t in row) + s.get_width() + len(row)*3*cw > panel.x - area.x - 6*cw:
                    rows.append(row)
                    row = []
                row.append(s)
            for row in (rows + [row])[:3]:
                x = middle - (sum(t.get_width() for t in row) + (len(row)-1)*3*cw)//2
                for s in row:
                    target.blit(s, (x, y))
                    x += s.get_width() + 3*cw
                y += round(2.4*cw)

    # ================================================================ the banners and the panel
    def banners(self, target, area, panel, show, now):
        cw = self.grid.cw
        away = clamp((now-show.since)/DROP)
        away = away if show.busy else 1-away
        if away >= 1:
            return
        left, right, n = area.x + round(3.4*cw), panel.x - round(2.6*cw), len(show.banners)
        gap = round(1.8*cw)
        wide, high = (right-left-gap*(n-1))//n, round(6*cw)
        y = area.bottom - round(12*cw) + round(away*13*cw)
        looking = show.look is not None              # (then the gold is up there)
        items = (("→", "items"),) if show.info["found"] else ()
        keys = ("← →", "choose"), ("Enter", "draw"), ("Esc", "back")
        if show.done:                                # first the table is cleared
            keys = ("Enter", "clear"), *items, ("Esc", "back")
            box = pygame.Rect(0, y, wide, high)
            box.centerx = (left+right)//2
            self.front.button(target, box, EDGE, not looking)
            self.front.put(target, "Clear", INK if looking else DARK, box.center, 1.2, side="center")
        elif show.warn is not None:                  # they can't pay for a full draw
            keys = ("← →", "choose"), ("Enter", "pick"), ("Esc", "back")
            x = (left+right)//2 - wide - gap//2
            for i, words in enumerate(WARNING[1:]):
                box = pygame.Rect(x + i*(wide+gap), y, wide, high)
                self.front.button(target, box, EDGE, show.warn == i)
                self.front.put(target, words, DARK if show.warn == i else INK, box.center, 1.2, side="center", fit=wide-2*cw)
            words = self.front.text(WARNING[0], RED, 1.3, True, True)
            target.blit(words, words.get_rect(midbottom=((left+right)//2, y - round(1.6*cw))))
        for i, (name, on) in enumerate(() if show.done or show.warn is not None else show.banners):
            picked = i == show.at and not looking
            box = pygame.Rect(left + i*(wide+gap), y, wide, high)
            self.front.button(target, box, EDGE if on else (44, 44, 50), picked and on)
            if i == show.at and (looking or not on):
                pygame.draw.rect(target, (120, 96, 34), box, max(2, cw//4), border_radius=round(cw*.8))
            self.front.put(target, name, DARK if picked and on else INK if on else OFF, box.center, 1.2, side="center", fit=wide-2*cw)
        if looking:
            keys = ("← ↑ ↓ →", "look"), ("Esc", "done")
        x, y = left, y + high + round(1.6*cw)
        for key, what in keys:
            name = self.front.text(key, INK, .92)
            plate = pygame.Rect(x, y, name.get_width() + round(1.6*cw), round(2.3*cw))
            pygame.draw.rect(target, (52, 52, 62), plate, border_radius=round(cw*.4))
            target.blit(name, name.get_rect(center=plate.center))
            words = self.painter.words(what, INK, .92, shadow=True)
            target.blit(words, words.get_rect(midleft=(plate.right + round(.8*cw), plate.centery)))
            x = plate.right + words.get_width() + round(3*cw)

    def dot(self, target, x, y, c, v, hot):
        """A pity gem: how bright it is, is how near it is."""
        q = self.grid.cw/9.4
        far = lambda r, h: [(x-r*q, y), (x, y-h*q), (x+r*q, y), (x, y+h*q)]
        if v > .5 or hot:
            self.polygon(target, mix((11, 11, 12), c, .55 if hot else .1 + .5*(v-.5)), far(19, 25))
        self.polygon(target, WHITE if hot else mix((30, 30, 36), c, .12 + .88*v), far(13, 17))
        pygame.draw.polygon(target, c, far(13, 17), max(1, round(q*1.4)))
        if v > .25 and not hot:
            self.polygon(target, mix(c, WHITE, .75*v), [(x-5*q, y-5*q), (x-q, y-10*q), (x+q, y-6*q), (x-3*q, y-q)])

    def square(self, target, box, one, cells):
        """Something that lives or lies here, or a dark ? for what they haven't found."""
        cw = self.grid.cw
        thick = max(1, round(cw*.3))
        c, gone = COLORS[one["rarity"]] if one["rarity"] else FOE, one["left"] == 0
        if gone:
            c = (92, 92, 98)
        ground = (20, 20, 23) if not one["foe"] else (32, 12, 14)
        known = one["have"] or one["shown"]
        pygame.draw.rect(target, ground, box)
        pygame.draw.rect(target, c if one["have"] else mix(ground, c, .75) if known else (58, 58, 66) if not one["foe"] else (96, 40, 40), box, thick)
        if one["have"]:
            if cells:
                n = max(1, (box.w-2*thick) // max(1, len(cells[0])))
                picture = self.painter.picture(cells, n)[0]
                if gone:
                    key = "gone", one["name"], n
                    if key not in self.small:
                        s = self.small[key] = pygame.transform.grayscale(picture)
                        s.fill((255, 255, 255, 110), special_flags=pygame.BLEND_RGBA_MULT)
                    picture = self.small[key]
                target.blit(picture, picture.get_rect(center=box.center))
            else:
                n = max(1, (box.w-3*thick)//13)
                key = "pouch", c, n
                if key not in self.small:
                    s = pygame.Surface((14*n, 14*n), pygame.SRCALPHA)
                    self.pouch(s, 7*n, 7*n, c, n)
                    self.small[key] = s
                target.blit(self.small[key], self.small[key].get_rect(center=box.center))
        else:
            self.front.put(target, "?", mix((70, 70, 80), c, .5) if known else (78, 78, 88), box.center, 1.2, side="center")

    def dots(self, target, box, one, high):
        """Under a square: how much of it is here, 0 to 5."""
        if one["left"] is None:
            return
        c = COLORS[one["rarity"]] if one["rarity"] else FOE
        space = (box.w - 5*high)/4
        for i in range(5):
            target.fill(mix((20, 20, 23), c, .85) if i < one["left"] else (46, 46, 53),
                        (round(box.x + i*(high+space)), box.bottom + round(.75*self.grid.cw), high, high))

    def wrapped(self, words, wide, scale):
        """The lines of a text that has this many pixels."""
        key = words, wide, scale
        if key not in self.lines:
            if len(self.lines) > 60:
                self.lines.clear()
            size, lines = self.grid.font(True, scale).size, []
            for part in words.split("\n"):
                line = ""
                for word in part.split():
                    if line and size(f"{line} {word}")[0] > wide:
                        lines.append(line)
                        line = word
                    else:
                        line = f"{line} {word}".strip()
                lines.append(line)
            self.lines[key] = lines
        return self.lines[key]

    def about(self, target, one, x, y, right, bottom):
        """The square they look at, in words."""
        cw, put = self.grid.cw, self.front.put
        c = COLORS[one["rarity"]] if one["rarity"] else FOE if one["foe"] else MUTED
        for line in self.wrapped(one["name"], right-x, 1.15):
            put(target, line, c, (x, y), 1.15)
            y += round(2.7*cw)
        if one["sub"]:
            put(target, one["sub"], MUTED, (x, y), .92, fit=right-x)
            y += round(2.5*cw)
        y += round(.8*cw)
        if one["bag"] is not None:
            bottom -= round(3.2*cw)
        for line in self.wrapped(one["text"], right-x, .92):
            if y > bottom:
                break
            put(target, line, INK, (x, y), .92)
            y += round(2.3*cw)
        if one["gone"]:
            y += round(.9*cw)
            put(target, "None left here", RED, (x, y), .97)
            y += round(2.1*cw)
        if one["bag"] is not None:
            y += round(.9*cw)
            put(target, "In the bag", MUTED, (x, y), .97)
            put(target, str(one["bag"]), INK, (right, y), .97, side="midright")

    def panel(self, target, box, item, show, now, dt):
        cw, info, put = self.grid.cw, show.info, self.front.put
        pygame.draw.rect(target, (11, 11, 12), box, border_radius=cw)
        pygame.draw.rect(target, (120, 96, 40), box, max(1, round(cw*.3)), border_radius=cw)
        x, right, y = box.x + round(2.3*cw), box.right - round(2.3*cw), box.y + round(3.8*cw)
        put(target, "Explore", GOLD, (x, y), 1.5)
        for i, (rarity, value) in enumerate(reversed(info["dots"])):
            hot = 0 <= now - show.flashes.get(rarity, 0) < .22
            value = self.painter.ease(("pity", rarity), value, dt, 9)
            self.dot(target, right - round((1.4 + i*4.2)*cw), y, COLORS[rarity], value, hot)
        y += round(5.6*cw)
        put(target, "Explored", MUTED, (x, y), .97)
        put(target, info["percent"], INK, (right, y), .97, side="midright")
        y += round(1.7*cw)
        self.front.bar(target, ("cards", info["spot"]), pygame.Rect(x, y, right-x, round(1.8*cw)), info["explored"], FOUND, FOUND_EMPTY, dt)
        y += round(5*cw)
        put(target, "Found here", GOLD, (x, y), 1.08)
        y += round(1.9*cw)
        across, found = 5, info["found"]
        gap = round(.8*cw)
        side = (right-x-gap*(across-1))//across
        rows = -(-len(found)//across)
        room = box.bottom - y - round(26*cw)             # what comes below needs its place
        dot = max(2, round(side/7))
        step = side + dot + round(1.9*cw)               # a square, its dots and the space below
        if rows and rows*step > room:
            across = 7
            side = (right-x-gap*(across-1))//across
            step = side + dot + round(1.9*cw)
        item["show"].across = across                     # (the arrow keys need it)
        for i, (one, cells) in enumerate(found):
            spot = pygame.Rect(x + i % across*(side+gap), y + i//across*step, side, side)
            self.square(target, spot, one, cells)
            self.dots(target, spot, one, dot)
            if i == show.look:
                thick = max(2, round(cw*.35))
                pygame.draw.rect(target, GOLD, spot.inflate(3*thick, 3*thick), thick)
        y = max(y + -(-len(found)//across)*step + round(2*cw), box.y + round(33*cw))
        if info["about"]:
            self.about(target, info["about"], x, y, right, box.bottom - round(9*cw))
        else:
            put(target, info["banner"], GOLD, (x, y), 1.08)
        for name, value, color in () if info["about"] else info["rows"]:
            y += round(3*cw)
            put(target, name, MUTED, (x, y), .97)
            put(target, value, rgb(color) if color else INK, (right, y), .97, side="midright")
        y = box.bottom - round(6.4*cw)
        for name, value, color in (("SP", info["sp"], GOLD), ("Time", info["time"], INK)):
            put(target, name, MUTED, (x, y), 1.05)
            put(target, value, color, (right, y), 1.05, side="midright")
            y += round(3.2*cw)


def lands_room(grid, size):
    """The scenery's own size behind the whole window (Land.view)."""
    px = max(1, grid.cw // 2)
    return -(-size[0]*grid.cw // px), -(-size[1]*grid.ch // px)
