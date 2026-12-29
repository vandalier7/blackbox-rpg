import math
import random

import pygame
from window import attacks

WHITE = (255,255,241)
EDGE = (147,210,255)
CONTACT_FPS = 15
LEVEL, TILTED, SPLIT = range(3)
WAVES = (LEVEL, TILTED, SPLIT)
_fx_rng = random.Random()  # Visual choices never affect combat rolls.

def blade(s, x, y, angle, length, width, color, bend=0):
    c, v = math.cos(angle), -math.sin(angle)
    points = []
    for side in (-1, 1):
        for n in range(-10,11):
            u = side*n/10
            a = length*u*.5
            b = (1-u*u)*(bend+side*width)
            points.append((round(x+c*a-v*b), round(y+v*a+c*b)))
    pygame.draw.polygon(s, color, points)

def wave(s, x, y, frame, variant, way, weak=False):
    if frame >= 3:
        return
    radius = (9, 20, 26)[frame]
    width = (4, 3, 1)[frame]
    color = (*WHITE, (255, 236, 154)[frame])
    if weak:
        radius = (6, 13, 17)[frame]
        width = (2, 1, 1)[frame]
        color = (*WHITE, (178, 161, 86)[frame])
    if variant == SPLIT:
        # Two broken fronts fly away from the impact.
        for side in (-1, 1):
            for sign in (-1, 1):
                points = []
                for k in range(17):
                    a = .05 + k/16 * (1.27-.12*frame)
                    points.append((round(x+side*radius*(.34+.66*math.cos(a))),
                                   round(y+sign*radius*.7*math.sin(a))))
                pygame.draw.lines(s, color, False, points, width)
            for sign in (-1,1):
                blade(s,x+side*(radius-3),y+sign*frame*3, -side*sign*.35,
                      (7 if weak else 11)-frame*2, width*.35, color)
        return
    angle = math.radians(-52 if way >= 0 else 52) if variant == TILTED else 0
    c, v = math.cos(angle), math.sin(angle)
    for k in range(6):
        pts = []
        for n in range(17):
            theta = math.tau*(k+n/16*(1-frame*.16))/6
            u = radius*math.cos(theta)
            b = radius*(.34 if variant else .46)*math.sin(theta)
            pts.append((round(x+c*u-v*b),round(y+v*u+c*b+frame*(0 if variant else 2))))
        pygame.draw.lines(s,color,False,pts,width)


def slash(s, x, y, frame, cut):
    angle, length, thick = cut
    angle = math.radians(angle)
    span = length * (1.04, 1.47, 1.57)[frame]
    width = thick * (1.22, .72, .24)[frame]
    if frame < 2:
        blade(s,x,y,angle,span,width+1,(*EDGE,(185,108)[frame]))
    blade(s,x,y,angle,span,width,(*WHITE,(255,248,154)[frame]))


def contact(impact, blunt):
    variant = _fx_rng.choice(WAVES if blunt else (None, *WAVES))
    way = -1 if variant == TILTED and _fx_rng.random() < .5 else 1
    base = attacks.replace(impact, cut=None)
    def draw(s,x,y,t,aim):
        base.flash(s,x,y,t,0)
        frame = int(t * CONTACT_FPS / attacks.SPEED + 1e-6)
        if frame >= 3:
            return
        i,j = x+8,y+8
        if frame == 0:
            pygame.draw.circle(s, WHITE, (i,j),7 if blunt else 4)
        if blunt or variant is not None:
            wave(s,i,j,frame,variant,way,weak=not blunt)
        if not blunt:
            slash(s,i,j,frame,impact.cut)
    return attacks.Effect(draw,.30 if blunt else .27)


def crit_band(d,y,px,elapsed):
    if not 0 <= elapsed < .115:
        return
    q = elapsed/.115
    height = max(1, round(2.5*(6*px+1)*(1-q)**2))
    strip = pygame.Surface((d.get_width(),height),pygame.SRCALPHA)
    strip.fill((255,255,255,round(220*(1-q))))
    d.blit(strip,(0,y-height//2))
