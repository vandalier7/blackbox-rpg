"""The Dual Blades' self-cast in real-time fights: the poses and effects of
poses.py, and the same from behind for when she faces away."""
from dataclasses import replace
from functools import lru_cache

import pygame as pg

from . import attacks as A, poses as P, wield as W
from .sword_cast import rear_body

POSES = P.twins_cross, P.twins_open, P.twins_set


def steps(skill, normal, tilt):
    raise_, hit, recover = P.of("Dual Blades", cast=True).steps
    # (in battle the blades spin until the next pose; here for as long as this one)
    spin = tuple(A.Effect(P.whirl(i, 8+(way < 0), way, hit.long), hit.long, under) for i, way, under in ((16, 1, True), (-5, -1, False)))
    return raise_, replace(hit, fx=(*spin, *hit.fx[2:])), recover


def body(up, idx):
    """Her in one of the poses without the blades, as attacks.body."""
    who = POSES[idx](W.Pixels())[0]
    return rear_body("dip" if who == "dip" else 0) if up else A.body(who)


@lru_cache(48)
def tilted(up, idx, px, left):
    p = W.Pixels()
    POSES[idx](p)
    colors, room = W.look("Dual Blades")[1], (A.SIDE, A.TOP, A.LOW)
    out = W.layer({**p.front, **p.over} if up else p.back, colors, *room)
    out.blit(body(up, idx), (A.SIDE-4, A.TOP))
    for spots in (p.back,) if up else (p.front, p.over):
        out.blit(W.layer(spots, colors, *room), (0, 0))
    return pg.transform.scale_by(pg.transform.flip(out, left, False), px)
