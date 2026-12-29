"""Swordfall. Native-pixel keyframes and the seven staggered impacts."""
from math import cos, sin, pi

import pygame as pg

from . import attacks, poses, wield

FPS = 15
FRAME = attacks.SPEED / FPS  # Attack step lengths run on Clest's animation clock.
HITS = (0, 1, 2, 2, 3, 4, 5)
SLOPES = (.45, -.31, .56, -.46, .36, -.55, -.25)
LENGTHS = (100, 31, 24, 24, 24, 24, 24, 24, 20, 13, 6)
PIN = len(LENGTHS) / FPS
SHAKE = ((1, 4), (-2, -3), (3, 3), (-2, -2), (1, 3), (-2, -2), (1, 1), (0, -1), (-1, 0))
GOLD, LIGHT, WHITE = "#ffc04b", "#fff298", "#ffffef"


def down(p):
    wield.longblade(p.back, 18, -1, -90)
    wield.grip(p, 17, -2)
    wield.grip(p, 15, 0)
    return "dip", 0, 0


def raised(p):
    wield.longblade(p.back, 18, -8, -90)
    wield.grip(p, 17, -9)
    wield.grip(p, 15, -7)
    return 0, 0, 0


def arc(recovery):
    def draw(d, x, y, t, aim):
        for color, width in ((GOLD, 5), (WHITE, 3)):
            points = []
            for side in (0, 1):
                for k in range(33):
                    q = (32-k if side else k)/32
                    if recovery:
                        u, v = 18+38*q-31*q*q, 12-2*q-9*q*q
                    else:
                        u, v = 25+27*q-34*q*q, 1+13*q
                    points.append((x+round(u-side*width*sin(pi*q)), y+round(v)))
            pg.draw.polygon(d, color, points)
    return attacks.Effect(draw, FRAME)


def pulse(d, x, y, t, aim):
    k = min(2, int(max(0, t-attacks.EARLY)/FRAME))
    pg.draw.line(d, WHITE, (x+18, y-6), (x+18, y+6), 2)
    glint(d, x+18, y-8, (4, 8, 3)[k])


def glint(d, x, y, w):
    for a, b in ((w, 0), (0, w)):
        pg.draw.line(d, LIGHT, (x-a, y-b), (x+a, y+b))
    pg.draw.circle(d, WHITE, (x, y), max(1, w//3))


def slam(d, x, y, t, aim):
    k = int(max(0, t-attacks.EARLY)/FRAME)
    x, y = x+18, y+15
    if not k:
        pg.draw.line(d, WHITE, (x, y-15), (x, y), 2)
        glint(d, x, y, 8)
    if k < 3:
        r = (8, 18, 27)[k]
        h = round(r*.43)
        pg.draw.ellipse(d, (WHITE, LIGHT, GOLD)[k], (x-r, y-h, 2*r+1, 2*h+1), 1)
    for j in range(17):
        a = j*2.4
        q = (1-(1-k/6)**3)*(9+j%5*4)
        u = x+round(cos(a)*q)
        v = y+round(sin(a)*q*.38-sin(pi*k/6)*(4+j%4*3))
        if j%3:
            pg.draw.line(d, LIGHT if j%2 else GOLD, (u, v), (u+round(cos(a)*(4-k*.55)), v-3+k//2))
        else:
            d.fill("#3f251e", (u, v, 3, 2))
            d.fill("#ba8055", (u, v, 2, 1))


def steps(skill, normal, tilt):
    # The last held pose pulls the sword out. Its trail appears as she returns to ready.
    _, plant, pull = poses.of("Sword", cast=False).steps
    return (attacks.Step("prepare", down, 2*FRAME, fx=(arc(False),)),
            attacks.Step("prepare", raised, 3*FRAME, fx=(attacks.Effect(pulse, 3*FRAME),)),
            attacks.Step("hit", plant.pose, 7*FRAME, fx=(attacks.Effect(slam, 6*FRAME),)),
            attacks.Step("settle", pull.pose, 3*FRAME))


def strike(d, x, y, k, index):
    slope = SLOPES[index]

    def point(h):
        return x+round((h-7)*slope), y-h

    length = y+1 if k == 0 else LENGTHS[k]
    a, b = point(length), point(1)
    if k < 9:
        for offset in (-1, 1):
            pg.draw.line(d, GOLD, (a[0]+offset, a[1]), (b[0]+offset, b[1]))
        if k < 2:
            pg.draw.line(d, LIGHT, (a[0]+2, a[1]), (b[0]+2, b[1]))
    pg.draw.line(d, WHITE if k < 8 else LIGHT, a, point(0))
    if 2 <= k <= 7:
        u, v = point(22)
        pg.draw.line(d, LIGHT, (u-2, v), (u+2, v))
    if 1 <= k <= 3:
        for j in range(6):
            angle = j*2.4+index
            u = round(cos(angle)*(6+2*k+j%3))
            v = round(-abs(sin(angle))*(5+j%7)+k-3)
            pg.draw.line(d, (WHITE, GOLD, LIGHT)[j%3], (x+u, y+v), (x+round(u*.8), y+round(v*.8)))


class Volley:
    def __init__(self, now, targets):
        self.start = now
        self.targets = list(targets)
        self.next_hit = 0
        self.impacts = []

    def frame(self, now):
        return int((now-self.start)*FPS+1e-8)

    def due(self, now):
        frame = self.frame(now)
        while self.next_hit < len(HITS) and frame >= HITS[self.next_hit]:
            index = self.next_hit
            self.next_hit += 1
            while self.targets:
                enemy = self.targets.pop(0)
                if enemy.died is None:
                    self.targets.append(enemy)
                    yield index, enemy
                    break

    def draw(self, d, now, x0, y0, px):
        frame = self.frame(now)
        layer = pg.Surface((d.get_width()//px+2, d.get_height()//px+2), pg.SRCALPHA)
        for index, (x, y) in self.impacts:
            k = frame-HITS[index]
            if 0 <= k < len(LENGTHS):
                strike(layer, round(x+x0/px), round(y+y0/px), k, index)
        box = layer.get_bounding_rect()
        if box:
            d.blit(pg.transform.scale_by(layer.subsurface(box), px), (box.x*px, box.y*px))

