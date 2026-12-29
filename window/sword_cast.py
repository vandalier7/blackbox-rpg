"""Six-direction Sword self-cast using the original buff poses and timing."""
import math
import os
from dataclasses import replace
from functools import lru_cache

import pygame as pg

from . import attacks as A, poses as P, wield as W


def steps(skill, normal, tilt):
    cast = P.of("Sword", cast=True).steps
    if not tilt:
        return cast
    return tuple(replace(step, fx=effects(tilt > 0, i)) for i, step in enumerate(cast))



@lru_cache(None)
def rear_body(body):
    # Fix the base sprite before the recovery crouch drops rows 6 and 10.
    torso=pg.Surface((28, 16), pg.SRCALPHA)
    torso.blit(pg.image.load(os.path.join(A.HERE, "up.png")).convert_alpha(), (4, 0))
    for row,edge in ((7,14),(8,14),(9,13)):
        torso.fill((0,0,0,0),(4+edge,row,16-edge,1))
        torso.set_at((4+edge,row),torso.get_at((18,6)))
        for col in range(12,edge):
            torso.set_at((4+col,row),torso.get_at((4+col,6)))
    if body != 'dip':
        return torso
    dip=pg.Surface(torso.get_size(),pg.SRCALPHA)
    for y,row in enumerate([i for i in range(16) if i not in (6,10)],2):
        dip.blit(torso,(0,y),(0,row,28,1))
    return dip


@lru_cache(16)
def idle_rear(px, left, soles=True):
    out=pg.Surface((16+2*A.SIDE,16+A.TOP+A.LOW),pg.SRCALPHA)
    out.blit(rear_body(0),(A.SIDE-4,A.TOP),None if soles else (0,0,28,15))
    for layer in W.layers('Sword'):
        out.blit(layer,(A.SIDE-W.SIDE,A.TOP-W.TOP))
    return pg.transform.scale_by(pg.transform.flip(out, left, False), px)


def body(up, idx):
    """Her in one of the poses without the sword."""
    return rear_body("dip" if idx == 2 else 0) if up else A.body((0, "back_hand", "dip")[idx])


@lru_cache(48)
def tilted(up, idx, px, left):
    if up:
        x, y, deg, other, body = ((15, 2, 90, None, 0),
                                  (14, 3, 60, None, 0),
                                  (14, 7, 72, None, "dip"))[idx]
    else:
        x, y, deg, other, body = ((16, 2, 90, (8, 12), 0),
                                  (13, 13, -60, None, "back_hand"),
                                  (14, 13, -36, (2, 11), "dip"))[idx]
    p=W.Pixels()
    W.longblade(p.back,x,y,deg)
    W.grip(p,x-1,y-1)
    if other and not up:W.grip(p,*other)
    out=pg.Surface((16+2*A.SIDE,16+A.TOP+A.LOW),pg.SRCALPHA)
    weapon=W.layer(p.back,W.look("Sword")[1],A.SIDE,A.TOP,A.LOW)
    hands=W.layer(p.over,W.look("Sword")[1],A.SIDE,A.TOP,A.LOW)
    if up or idx==0:out.blit(weapon,(0,0))
    if up:out.blit(hands,(0,0))
    torso=rear_body(body) if up else A.body(body)
    out.blit(torso,(A.SIDE-4,A.TOP))
    if not up and idx:out.blit(weapon,(0,0))
    if not up:out.blit(hands,(0,0))
    return pg.transform.scale_by(pg.transform.flip(out, left, False), px)


def effects(up,idx):
    sky,tip=((15,-13),(22,-10)) if up else ((16,-13),(21,26))
    if idx==0:
        return (A.Effect(A.trail((23,-5) if up else (24,12),sky,-1,3.5,(11,8)),.18),)
    if idx==1:
        def draw(o,x,y,t,aim):
            def spots(q,full):
                a=q*math.pi/2
                i=sky[0]+(tip[0]-sky[0])*math.sin(a)+(3 if up else 6)*math.sin(2*a)
                j=sky[1]+(tip[1]-sky[1])*(1-math.cos(a))-(6 if up else 0)*math.sin(2*a)
                for k in range(round(14*full)+1):
                    m=k/44
                    yield k/14,(x+round(i+(10-i)*m),y+round(j+(8-j)*m))
            for loc,col in A.swath(t,spots,.07,.12,.06).items():o.set_at(loc,col)
        return A.Effect(draw,.18), P.late(P.glint(*tip),.07,.26)
    return ()
