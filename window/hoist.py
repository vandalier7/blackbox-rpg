"""Hoist, a Spear skill: she stabs somebody, and while time stands still she
has them overhead on the spear. As they hit the ground on her other side time
goes on: that hurts them and whoever is there. Who cannot be lifted
(Mud.liftable()) gets the spear ripped out instead and stays."""
import math

import pygame

from . import attacks, harpoon

NEAR = 33, 33, 32               # from her to them as she stabs (level, up, down)
MISS = 50                       # farther than this and there is nobody to stab
DAMAGE = 10, 24                 # stabbed, slammed (or ripped out)
WINDUP, STAB, OVER, SLAM, RIP, RECOVER = .2, .24, .42, .4, .3, .16      # real seconds, the freezes included
STOPS = .05, .1
SHAKES = (1.6, .5), (2., 5.)
CROWD = 22                      # who is that near to where they land gets it too, in art pixels
UP = harpoon.UP

# Her body, how far it leans; the middle of the spear is the middle of them.
# STABBED, LANDED: where they are, from her feet, and the angle of the spear.
STABBED = {0: ((4, 8, 0), (33, 0), 0), 60: ((4, 4, -5), (18, -23), 52), -60: ((4, 4, 5), (18, 23), -52)}
RAISED = ("back", -1, 0), (4, -28), 105, 20
LANDED = {0: (("dip", 5, 0), (28, 1), -28), 60: ((3, 3, -3), (16, -19), 42), -60: (("dip", 3, 2), (15, 20), -58)}

RIPPED = attacks.Impact((150, 22, 1.8), earth=4, sparks=5, way=140, at=(5, 9), dust=.8)


def hoist_stab(p):
    """(draw() has her in all of these.)"""
    return 4, 8, 0


def hoist_over(p):
    return "back", -1, 0


def hoist_slam(p):
    return "dip", 5, 0


attacks.IMPACTS.update(
    hoist_stab=attacks.replace(attacks.IMPACTS["spear_stab"], slam=0, earth=2, dust=.8),
    hoist_slam=attacks.Impact(slam=1.25, earth=11, sparks=6, way=80, at=(8, 9), dust=1.8, spread=70))


def steps(streak, rip, rest):
    """rip, rest: her with the spear as it is out of them, and after that."""
    def build(skill, normal, tilt):
        rate, step = attacks.SPEED, attacks.Step
        load, recover = normal[0][0], normal[0][-1]
        (x, y), up = STABBED[tilt][1], (8+RAISED[1][0], 15+RAISED[1][1])
        lift = attacks.Effect(attacks.trail((8+x, 15-UP+y), up, -1, 10, (8, 9), .08, .16), .26, True)
        x, y = LANDED[-tilt][1]              # (she has turned around by then)
        down = attacks.Effect(attacks.trail(up, (8+x, 15-UP+y), 1, 11, (8, 9), .05, .16), .24, True)
        return (attacks.replace(load, pose=attacks.spear_haul, long=WINDUP*rate, fx=()),
                step("hit", hoist_stab, STAB*rate-STOPS[0]*rate, 0., (attacks.Effect(streak(tilt), .15, tilt > 0),)),
                step("settle", hoist_over, OVER, fx=(lift,)),       # (time stands still: real seconds)
                step("hit", hoist_slam, SLAM*rate-STOPS[1]*rate, 0., (down,)),
                attacks.replace(recover, what="recover", pose=rest, long=RECOVER*rate, fx=()))
    build.refused = lambda made: (*made[:2], attacks.Step("hit", rip, (RIP-STOPS[1])*attacks.SPEED, 0.), made[-1])
    return build


def pose(name, tilt):
    """((body, dx, dy), the middle of the spear from her feet, its angle, how far back it goes)"""
    if name == "hoist_over":
        return ((-2, 0, 0), *RAISED[1:]) if tilt > 0 else RAISED        # (seen from behind)
    who, (x, y), deg = (STABBED if name == "hoist_stab" else LANDED)[tilt]
    return who, (x, y-UP), deg, 17


def draw(d, x, y, px, name, tilt, left, body, at=None, half=False, enchant=None):
    """(x, y): her feet. at: where the middle of the spear really is. half: only
    the part of the spear on our side of whom it is in, once more over them."""
    (_, dx, dy), mid, deg, back = pose(name, tilt)
    i, j = at or mid
    way = -1 if left else 1
    if half and abs(math.sin(math.radians(deg))) < .6:
        return

    def put(s, u, v, corner):
        if enchant:
            s = enchant(s, 1)
        s = pygame.transform.flip(s, left, False)
        side = s.get_width()-1-corner[0] if left else corner[0]
        d.blit(pygame.transform.scale_by(s, px), (x+(round(way*u)-side)*px, y+(round(v)-corner[1])*px))
    if not half:
        put(body, dx, dy, (12, 15))
    put(harpoon.spear(deg, back, half, True), i, j, (32, 32))
