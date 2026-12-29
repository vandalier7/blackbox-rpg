"""Blade Barrier's three orbiting swords, catch trail and fragments."""
from functools import lru_cache
from math import cos, sin, pi, tau

import pygame

FRAME = .04  # two reveal cels at the preview's 25 fps


@lru_cache(None)
def sword(reveal=2):
    blade = pygame.Surface((11, 21), pygame.SRCALPHA)
    colors = dict(w="#fcffff", c="#83faff", b="#447ad9", g="#ffd282", v="#894cd1")
    rows = ([".....w", "....cwc", "....cwc", "...bcwcb"] + ["...bcwwb"]*8 +
            [".g.bcwwb.g", "..gggwggg", "....gvg", ".....g", ".....b", ".....g", "....gwg", ".....g"])
    for y, row in enumerate(rows):
        for x, key in enumerate(row):
            if key in colors:
                blade.set_at((x, y), colors[key])
    if reveal < 2:
        blade.fill(((255, 255, 255), (165, 200, 215))[reveal], special_flags=pygame.BLEND_RGB_ADD)
        blade = pygame.transform.scale(blade, ((5, 25), (13, 22))[reveal])
    return blade


@lru_cache(128)
def picture(reveal, angle, px):
    return pygame.transform.scale_by(pygame.transform.rotate(sword(reveal), angle), px)


@lru_cache(48)
def cast_ring(frame, px):
    w = (8, 16, 22, 25, 27, 28, 28)[frame]
    h = round(w*.36)
    ring = pygame.Surface((2*w, 2*h), pygame.SRCALPHA)
    pygame.draw.ellipse(ring, "#80edff", ring.get_rect(), 1)
    return pygame.transform.scale_by(ring, px)


@lru_cache(8)
def glow(px):
    light = pygame.Surface((30*px, 30*px))
    for r in range(14, 1, -1):
        k = 1-r/15
        pygame.draw.circle(light, (3, round(46*k), round(86*k)), (15*px, 15*px), px*r)
    return light


class Barrier:
    def __init__(self):
        self.blades = []
        self.start = 0.
        self.catch = None
        self.incoming = None

    def summon(self, own):
        self.start = own
        self.blades = [0, 1, 2]
        self.catch = self.incoming = None

    def orbit(self, index, own):
        angle = (own-self.start)*2.05+2.62+index*tau/3
        return 24*cos(angle), 16*sin(angle)-14, -13*cos(angle)

    def prepare(self, own, mud, left, tilt, remaining):
        if self.incoming and self.incoming[0] is mud:
            return
        index = min(self.blades, key=lambda i: self.orbit(i, own)[1])
        self.incoming = mud, index, self.orbit(index, own), left, tilt, own+remaining

    def block(self, own, clock, mud, left, tilt, stop):
        self.prepare(own, mud, left, tilt, 0.)
        _, index, origin, *_ = self.incoming
        self.blades.remove(index)
        self.incoming = None
        self.catch = clock, stop, origin, left, tilt

    def draw(self, d, x, y, px, own, clock, front):
        if not self.blades and not self.catch:
            return

        def point(u, v):
            return x+round(u*px), y+round(v*px)

        def star(u, v, length):
            for i, j in ((length, 0), (0, length)):
                pygame.draw.line(d, "#b1ffff", point(u-i, v-j), point(u+i, v+j), px)
            d.fill("white", (*point(u-1, v-1), 2*px, 2*px))

        age = own-self.start
        if not front and age < .52:
            frame = int((age+1e-8)/(2*FRAME))
            ring = cast_ring(frame, px)
            d.blit(ring, ring.get_rect(center=(x, y)))
            for j in range(12):
                a = j*pi/6
                d.fill("#c8ffff", (x+round(22*cos(a))*px, y+round(-1+7*sin(a)-frame*2.5)*px, px, px))
        reveal = min(2, int((age+1e-8)/FRAME))
        for index in self.blades:
            if self.incoming and index == self.incoming[1]:
                continue
            u, v, angle = self.orbit(index, own)
            if (v > -14) != front:
                continue
            center = point(u, v)
            light = glow(px)
            d.blit(light, light.get_rect(center=center), special_flags=pygame.BLEND_RGB_ADD)
            pic = picture(reveal, round(angle), px)
            d.blit(pic, pic.get_rect(center=center))
            if reveal < 2:
                star(u, v+3, 6 if not reveal else 9)
            elif (age*1.5+index/3) % 1 < .13:
                star(u+u/12, v-9, 2)
        if not front:
            return
        if self.incoming:
            _, _, origin, left, tilt, due = self.incoming
            frame = 0 if due-own > FRAME else 1
        elif self.catch:
            when, stop, origin, left, tilt = self.catch
            frame = 2+int((clock-when)/FRAME)
        else:
            return
        side = -1 if left else 1
        end_x, end_y = (5*side, -17 if tilt > 0 else 1) if tilt else (8*side, -12)
        if not self.incoming and clock-when >= stop:
            z = (clock-when-stop)/.4
            if z >= 1:
                return
            if z < .2:
                star(end_x, end_y, 4*(1-z*4))
            for i in range(19):
                a = i*2.4
                q = (1-(1-z)**3)*(6+i%6*3)
                u, v = end_x+q*cos(a), end_y+q*sin(a)+14*z*z
                color = ("#afffff", "#fff9ce", "#759dff")[i%3]
                pygame.draw.line(d, color, point(u, v), point(u+3*cos(a)*(1-z), v+3*sin(a)*(1-z)), px)
            return
        if frame >= 7:
            return
        head = (.53, .91, 1, 1, 1, 1, 1)[frame]
        tail = (0, 0, .22, .51, .72, .89, .98)[frame]
        for extra, color in ((1, "#368ddd"), (0, "#75f8ff"), (-1, "#ffffff")):
            for h in range(51):
                q = tail+(head-tail)*h/50
                u = origin[0]*(1-q)+end_x*q+side*12*sin(pi*q)
                v = origin[1]*(1-q)+end_y*q-12*sin(pi*q)
                radius = round(px*((.5+1.5*sin(h*pi/50))*min(1, (head-tail)*3)+extra))
                if radius > 0:
                    pygame.draw.circle(d, color, point(u, v), radius)
        if frame < 2:
            pic = picture(2, side*(-65 if not frame else -20), px)
            d.blit(pic, pic.get_rect(center=point(u, v)))

