"""The Bloom in high resolution: the Lotus's levels as a plant whose flowers
open one after another, with a framed icon for every reward (art kind "bloom").

testcontent/lotusmenus.BloomPanel holds what there is to show (item["live"]);
its step() is called for every picture, so all of it moves at the window's own
speed. Everything is drawn small, on one canvas, and blown up in whole pixels:
no pixel is smaller than those of the icons. Lengths here are in those pixels.
"""
import math

import pygame

import status_icons

BACK = (16, 18, 22)
PINK, GOLD, CREAM, WHITE = (232, 127, 176), (245, 213, 108), (255, 227, 166), (255, 255, 255)
RING, DEEP, STILL = (72, 76, 82), (28, 31, 37), (98, 102, 109)      # what isn't reached yet
LEAF, STEM = (112, 176, 92), (54, 92, 62)
WIDE = 290                                   # room for a row of rewards
APART = 58                                   # between two levels
BOX = 36                                     # a reward's frame
AT = {1: 35, 2: 85, 3: 125}                  # how far from the stem the rewards are
FLOWER = 14
DIGITS = {"0": "0110 1001 1001 1001 1001 0110", "1": "0100 1100 0100 0100 0100 1110",
          "2": "1110 0001 0001 0110 1000 1111", "3": "1110 0001 0110 0001 0001 1110",
          "4": "1001 1001 1111 0001 0001 0001", "5": "1111 1000 1110 0001 0001 1110",
          "6": "0110 1000 1110 1001 1001 0110", "7": "1111 0001 0010 0010 0100 0100",
          "8": "0110 1001 0110 1001 1001 0110", "9": "0110 1001 1001 0111 0001 0110"}


def mix(a, b, k):
    k = max(0., min(1., k))
    return tuple(round(x + (y-x)*k) for x, y in zip(a, b))


class Bloom:
    def __init__(self, painter):
        self.painter = painter
        self.canvas, self.made = None, {}
        self.camera, self.hops = None, {}

    # ---- pictures that stay the same
    def keep(self, key, make):
        found = self.made.get(key)
        if found is None:
            found = self.made[key] = make()
        return found

    def icon(self, name, reached):
        def make():
            path = status_icons.picture_file("../skills/" + name)
            s = pygame.image.load(path).convert_alpha() if path else pygame.Surface((32, 32), pygame.SRCALPHA)
            if not reached:                  # still asleep: hardly any color
                gray = pygame.transform.grayscale(s)
                gray.set_alpha(190)
                s = s.copy()
                s.blit(gray, (0, 0))
                s.fill((158, 158, 170, 255), special_flags=pygame.BLEND_RGBA_MULT)
            return s
        return self.keep(("icon", name, reached), make)

    def light(self, r, color, k):
        """A small round glow, in this canvas's own pixels."""
        k = round(k*10)/10

        def make():
            s = pygame.Surface((2*r, 2*r))
            for i in range(r, 0, -2):
                pygame.draw.circle(s, tuple(int(v*k*(1 - i/r)**2) for v in color), (r, r), i)
            return s
        return self.keep(("light", r, color, k), make)

    def number(self, n, color):
        def make():
            text = str(n)
            s = pygame.Surface((5*len(text) - 1, 6), pygame.SRCALPHA)
            for i, digit in enumerate(text):
                for y, line in enumerate(DIGITS[digit].split()):
                    for x, on in enumerate(line):
                        if on == "1":
                            s.set_at((i*5 + x, y), color)
            return s
        return self.keep(("number", n, color), make)

    def veil(self, w, h):
        """The page fades out at its top and bottom."""
        def make():
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            for y in range(h):
                k = max(1 - (y-18)/16, 1 - (h-1-y)/22, 0)
                s.fill((*BACK, round(255*min(1, k))), (0, y, w, 1))
            return s
        return self.keep(("veil", w, h), make)

    # ---- the page
    def draw(self, target, area, item, now, dt):
        live = item["live"]
        live.step(dt, now)
        scale = max(1, min(round(self.painter.grid.cw*.27), area.w // WIDE))
        w, h = area.w//scale + 1, area.h//scale + 1
        if self.canvas is None or self.canvas.get_size() != (w, h):
            self.canvas = pygame.Surface((w, h))
        s = self.canvas
        s.fill(BACK)
        mid = area.w//scale//2
        goal = max(1.7, live.looking())*APART - h*.42
        if self.camera is None or abs(goal - self.camera) > 12*APART:
            self.camera = goal
        self.camera += (goal - self.camera)*(1 - math.exp(-dt*7))
        camera = round(self.camera)
        tip = live.shown*APART - camera
        self.add(s, self.light(95, PINK, .3), mid, tip)
        self.petals(s, w, h, now, front=False)
        first = max(1, camera//APART)
        levels = range(first, (camera + h)//APART + 2)
        for lv in levels:
            self.stem(s, mid, lv*APART - camera, lv, live, now)
        picked = None
        for lv in levels:
            y = lv*APART - camera
            for off, gift in live.gifts(lv).items():
                chosen = live.focus and live.selected == (lv, off)
                spot = self.gift(s, mid, y, lv, off, gift, live, chosen, now)
                if chosen:
                    picked = spot, gift
            self.flower(s, mid, y, lv, live, now)
        self.burst(s, mid, live, camera, now)
        self.petals(s, w, h, now, front=True)
        s.blit(self.veil(w, h), (0, 0))
        big = pygame.transform.scale(s, (w*scale, h*scale))
        target.blit(big, area)
        if picked:
            self.label(target, area, picked, live, scale)

    @staticmethod
    def add(s, glow, x, y):
        r = glow.get_width()//2
        s.blit(glow, (round(x)-r, round(y)-r), special_flags=pygame.BLEND_RGB_ADD)

    def stem(self, s, x, y, lv, live, now):
        """The bar from this level to the next: it fills downward."""
        top, long = y + 11, APART - 22
        full = max(0., min(1., live.shown - lv))*long
        fed = max(0., min(1., live.fed - lv))*long
        lit = full > 0 or live.shown >= lv
        edge = mix(PINK, BACK, .55) if lit else RING
        pygame.draw.rect(s, edge, (x-4, top-4, 9, long+8))
        pygame.draw.rect(s, DEEP, (x-3, top-4, 7, long+8))
        if fed > full:
            pygame.draw.rect(s, mix(DEEP, PINK, .4 + .2*math.sin(now*4)), (x-3, top, 7, round(fed)))
        if lit:
            tall = round(full)
            pygame.draw.rect(s, PINK, (x-3, top-4, 7, tall+4 + (4 if full >= long else 0)))
            pygame.draw.rect(s, mix(PINK, WHITE, .45), (x-1, top-4, 2, tall+4))
            pygame.draw.rect(s, mix(PINK, BACK, .3), (x+3, top-4, 1, tall+4))
            for i in range(-4, tall):        # light runs down it
                k = 1 - ((now*46 - (lv*APART + i)) % 190)/16
                if k > 0:
                    s.fill(mix(PINK, WHITE, k*.85), (x-2, top+i, 5, 1))
            if 0 < full < long:              # how far it is
                s.fill(WHITE, (x-3, top+tall-1, 7, 1))
                self.add(s, self.light(15, PINK, .7 + .2*math.sin(now*3)), x, top+tall)
        for side, at in ((-1, .34), (1, .66)):
            open_ = max(0., min(1., (full/long - at)*5 + .5)) if lit else 0
            self.leaf(s, x + side*4, round(top + at*long), side, open_, now + lv + at)

    @staticmethod
    def leaf(s, x, y, side, open_, phase):
        color = mix(RING, LEAF, open_)
        long = 4 + round(4*open_)
        lift = 2 + round(open_*(2 + math.sin(phase*1.6)))
        for i in range(long):
            up = round(lift*i/long)
            thick = 1 if i in (0, long-1) else 3
            s.fill(mix(color, WHITE, .2) if i > 2 else color, (x + side*i - (side < 0), y - up - thick//2, 1, thick))

    def flower(self, s, x, y, lv, live, now):
        """The level itself: a bud, or open once the Lotus got there."""
        if live.shown < lv:
            pygame.draw.circle(s, RING, (x, y), 10)
            pygame.draw.circle(s, DEEP, (x, y), 8)
            for i in range(3):               # its closed petals
                pygame.draw.line(s, RING, (x - 5 + i*5, y + 8), (x + (i-1)*2, y + 13))
            n = self.number(lv, (176, 180, 188))
        else:
            petal = GOLD if lv % 5 == 0 else PINK
            age = live.age(lv, now)
            size = min(1., .25 + age*2.2)
            size *= 1 + .35*max(0., 1 - abs(age - .5)*3) + .03*math.sin(now*1.9 - lv)
            self.add(s, self.light(26, petal, .4 + .1*math.sin(now*1.9 - lv)), x, y)
            for ring, count, far, wide, dark in ((0, 8, .72, .36, .3), (1, 8, .5, .34, 0)):
                for i in range(count):
                    turn = (i + ring/2)*math.tau/count + .06*math.sin(now*.8 + lv)
                    at = round(x + math.cos(turn)*FLOWER*far*size), round(y + math.sin(turn)*FLOWER*far*size)
                    pygame.draw.circle(s, mix(petal, BACK, dark + .22), at, max(1, round(FLOWER*wide*size)))
                    pygame.draw.circle(s, mix(petal, BACK, dark), at, max(1, round(FLOWER*wide*size) - 1))
            pygame.draw.circle(s, mix(petal, BACK, .35), (x, y), 8)
            pygame.draw.circle(s, mix(CREAM, WHITE, max(0, 1 - age)), (x, y), 7)
            n = self.number(lv, (74, 32, 52))
        s.blit(n, (x - n.get_width()//2, y - 3))

    def gift(self, s, mid, y, lv, off, gift, live, chosen, now):
        """One reward in its frame. Returns where its middle is."""
        way, reached = 1 if off > 0 else -1, live.shown >= lv
        x = mid + way*AT[abs(off)]
        tone = gift["tone"]
        # what ties it to the stem
        inner = mid + way*({1: 9, 2: AT[1] + BOX//2, 3: AT[2] + BOX//2}[abs(off)])
        for i, px in enumerate(range(inner, x - way*(BOX//2), way)):
            dip = round(2*math.sin(i/5)) if abs(off) == 2 else 0
            k = max(0., 1 - ((now*30 - i) % 90)/8) if reached else 0
            s.fill(mix(STEM, WHITE, k) if reached else RING, (px, y + dip - 1, 1, 2 if reached else 1 + i % 2))
        age = live.age(lv, now) - .12*abs(off)
        hop = round(6*math.sin(min(1., max(0., age)*2.5)*math.pi)) if reached and age < .5 else 0
        lift = hop + (2 if chosen else 0)
        box = pygame.Rect(x - BOX//2, y - BOX//2 - lift, BOX, BOX)
        if reached or chosen:
            self.add(s, self.light(30, tone if reached else (150, 154, 162), .45 if chosen else .25), x, box.centery)
        edge = tone if reached else STILL if chosen else RING
        pygame.draw.rect(s, mix(edge, BACK, .55), box.move(0, 2), border_radius=5)
        pygame.draw.rect(s, edge, box, border_radius=5)
        pygame.draw.rect(s, mix(DEEP, tone, .1) if reached else DEEP, box.inflate(-4, -4), border_radius=3)
        s.blit(self.icon(gift["icon"], reached), (box.x + 2, box.y + 2))
        if reached and 0 < age < .35:
            flash = pygame.Surface(box.size)
            flash.fill((round(200*(1 - age/.35)),)*3)
            s.blit(flash, box, special_flags=pygame.BLEND_RGB_ADD)
        if chosen:                           # the skill web's corners
            out = box.inflate(*(6 + round(1 + math.sin(now*5)),)*2)
            for cx, dx in ((out.left, 1), (out.right-1, -1)):
                for cy, dy in ((out.top, 1), (out.bottom-1, -1)):
                    s.fill(WHITE, pygame.Rect(min(cx, cx+dx*6), min(cy, cy+dy), 7, 2))
                    s.fill(WHITE, pygame.Rect(min(cx, cx+dx), min(cy, cy+dy*6), 2, 7))
        return x, box.top, box.bottom

    def label(self, target, area, picked, live, scale):
        """Its name beside it, like on the skill web."""
        (x, top, bottom), gift = picked
        cw, ch = self.painter.grid.cw, self.painter.grid.ch
        reached = live.shown >= live.selected[0]
        rows = [(gift["name"], (255, 255, 255)),
                ("Reached" if reached else f"At level {live.selected[0]}", GOLD if reached else (150, 154, 162))]
        words = [self.painter.words(text, color, 1) for text, color in rows]
        w = max(word.get_width() for word in words) + 2*cw
        box = pygame.Rect(0, 0, w, 2*ch + cw)
        box.midbottom = area.x + x*scale, area.y + (top - 6)*scale
        if box.top < area.y + 3*ch:
            box.top = area.y + (bottom + 6)*scale
        box.clamp_ip(area)
        target.fill(BACK, box)
        pygame.draw.rect(target, (150, 154, 162), box, max(1, cw//8), border_radius=cw//3)
        for i, word in enumerate(words):
            target.blit(word, (box.centerx - word.get_width()//2, box.y + cw//2 + i*ch))

    # ---- what flies around
    @staticmethod
    def petals(s, w, h, now, front):
        for i in range(front, 22, 2):
            slow = 5 + i % 4*3 + 5*front
            y = (now*slow + i*53) % (h + 12) - 6
            x = (i*67 + 13 + 9*math.sin(now*.6 + i)) % w
            color = mix(BACK, PINK if i % 3 else CREAM, .5 if front else .26)
            flat = math.sin(now*1.7 + i*2)
            size = (3, 1) if flat > .4 else (2, 2) if flat > -.4 else (1, 3)
            s.fill(color, (round(x), round(y), *size))

    @staticmethod
    def burst(s, mid, live, camera, now):
        """A flower that opens throws petals and light about."""
        if not live.opened or now - live.opened[1] > 1.6:
            return
        lv, t = live.opened[0], now - live.opened[1]
        y = lv*APART - camera
        for i in range(34):
            turn, fast = i*2.4 + lv, 26 + i*7 % 46
            far = fast*(1 - math.exp(-t*2.6))*1.3
            color = (WHITE, PINK, GOLD, (255, 190, 218))[i % 4]
            at = round(mid + math.cos(turn)*far*1.5), round(y + math.sin(turn)*far + 16*t*t)
            size = 3 if t < .5 and i % 3 else 2 if t < 1.1 else 1
            s.fill(mix(color, BACK, max(0., t - .7)/.9), (*at, size, size))
        if t < .5:
            pygame.draw.circle(s, mix(WHITE, BACK, t*2), (mid, y), round(12 + t*70), 1)
