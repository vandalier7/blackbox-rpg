"""Everything somebody can do with a weapon, by name, for every scene: one
place to take it from, whether a battle, a cutscene or the Lotus shows it.

Four kinds, from small to big. `python -m window.moves` prints them all.

    arm(weapon, deg)         the weapon alone at any angle, as a picture for
                             any hand (Pine holds one out, one lies around)
    hold(weapon, how, ...)   how Clest holds it while she does something else:
                             she talks, blinks and leans as always. For a
                             pose's `hold`. The names are in HOLDS.
    rest(weapon)             how she carries it while she doesn't need it, both
                             hands free (rests.py). Also for `hold`.
    move(weapon, name)       a whole motion with its own bodies and effects,
                             an attacks.Attack. perform() makes a pose's `act`
                             out of it. The names are in MOVES.

The drawings stay where they were: weapons in wield.py, attacks in attacks.py,
buff poses in poses.py, carrying and drawing it in rests.py. Change one there and it changes everywhere.
To add a weapon class: a line in ARMS (and its LOOKS, ATTACKS, BUFFS, RESTS and DRAWS).
To add a hold or a move: a function under @named(...) here. Anything that
isn't there for a weapon is None, and whoever asked does without it.
"""
from dataclasses import replace
from functools import lru_cache

import pygame

from . import attacks, poses, rests, wield
from .attacks import Attack
from .wield import axehead, greatblade, grip, longblade, pike, quiver, thinblade, warhammer

ROOM = 34, 28, 6                             # around her picture, for a weapon held at arm's length


def cls(weapon):
    return weapon if weapon in wield.LOOKS else wield.kind(weapon)


# ---------------------------------------------------------------- the weapon alone
def thin(to, x, y, deg):
    """One of her two blades: drawn by hand in four directions, the nearest one is taken."""
    way = "up" if 40 < deg < 100 else "front" if -40 <= deg <= 40 else "back" if deg >= 100 else "down"
    blade = {}
    thinblade(blade, x, y, way)
    to.update({spot: key for spot, key in blade.items() if key != "f"})


def pair(to, x, y, deg):
    """Both of them in one hand."""
    thin(to, x, y, deg)
    thin(to, *((x-4, y+1) if deg > 40 else (x-1, y+4)), deg)


ARMS = {                                     # class -> f(pixels, x, y, deg): held at (x, y), it points to deg
    "Dual Blades": pair,
    "Sword": longblade,
    "Greatsword": greatblade,
    "Axe": axehead,
    "Hammer": warhammer,
    "Spear": lambda to, x, y, deg: pike(to, x, y, deg, 12, 6),
    "Bow": lambda to, x, y, deg: poses.bowat(to, x, y, deg-90),      # (held up, its string is behind it)
}
BLUNT = "Hammer", "Axe", "Barehanded"                        # nothing sticks on their point
TWO = "Greatsword", "Axe", "Hammer", "Spear"                         # it takes both hands to hold one out


@lru_cache(128)
def arm(weapon, deg=90, left=False):
    """(picture with an outline, where in it the hand is). left: mirrored."""
    spots = {}
    ARMS.get(cls(weapon), longblade)(spots, 0, 0, deg)
    side, top = 36, 36
    s = wield.layer(spots, wield.look(weapon)[1], side, top, top)
    s = pygame.transform.flip(s, left, False)
    box = s.get_bounding_rect()
    return s.subsurface(box).copy(), ((s.get_width()-1-side if left else side) - box.x, top - box.y)


# ---------------------------------------------------------------- the names
HOLDS, MOVES = {}, {}                        # name -> (function, about)


def named(table, about):
    def keep(f):
        table[f.__name__] = f, about
        return f
    return keep


# ---- how she holds it: a function shape(p), like those in wield.py
@named(HOLDS, "Straight ahead at arm's length; low 0..1: its point pushed down. The bow is drawn.")
def point(kind, low=0.):
    deg, drop = round(-9*low), round((6 if kind == "Dual Blades" else 2)*low)

    def shape(p):
        if kind == "Barehanded":
            poses.fists_out(p)
        elif kind == "Bow":
            quiver(p, -4, 5)
            poses.lowbow(p, 3.5, deg, 20, 9 + drop//2)
        elif kind == "Dual Blades":
            thinblade(p.back, 18, 8+drop, "front")
            thinblade(p.front, 3, 11, "back")
        else:
            ARMS[kind](p.back, 17, 8+drop, deg)
            grip(p, 16, 7+drop)
            grip(p, *((12, 8 + drop//2) if kind in TWO else (6, 12)))
    return shape


@named(HOLDS, "Upright before her, to look at it. up: how far it is lifted.")
def upright(kind, up=0):
    def shape(p):
        if kind == "Barehanded":
            poses.fists_meet(p)
        elif kind == "Bow":
            quiver(p, -4, 5)
            poses.bowat(p.back, 20, 8-up, 0)
            grip(p, 19, 7-up); grip(p, 6, 12)
        elif kind == "Dual Blades":
            thinblade(p.back, 17, 8-up, "up")
            thinblade(p.front, 3, 11, "back")
        else:
            ARMS[kind](p.back, 18, 8-up, 90)
            grip(p, 17, 7-up)
            grip(p, *((16, 11-up) if kind in TWO else (6, 12)))
    return shape


@lru_cache(256)
def shape_of(kind, how, args):
    return HOLDS[how][0](kind, *args)


def hold(weapon, how, *args):
    """For a pose's `hold`: (weapon, shape)."""
    return weapon, shape_of(cls(weapon), how, args)


def rest(weapon):
    """For a pose's `hold`, or None without a weapon. Her hands stay those of
    her picture (see free())."""
    shape = rests.RESTS.get(cls(weapon))
    return shape and (weapon, shape)


def free(held):
    """Whether both her hands are free while she has it like that."""
    return held[1] in rests.RESTS.values()


@lru_cache(128)
def tip(held):
    """Where its point is: how many pixels ahead of her middle, y from the
    ground; and y of its upper side a little before that."""
    s = wield.layers(held[0], shape=held[1], room=ROOM)[0]
    box = s.get_bounding_rect()
    end, near = ([y - ROOM[1] - 16 for y in range(s.get_height()) if s.get_at((x, y)).a] for x in (box.right-1, box.right-4))
    return box.right - 1 - ROOM[0] - 8, sum(end)//len(end), near[0]


# ---- what she does with it: an Attack, a few Steps with their effects
@named(MOVES, "Her attack.")
def attack(weapon):
    return attacks.of(weapon)


@named(MOVES, "All hits of her combo, the attack last.")
def combo(weapon):
    if not attacks.of(weapon):
        return None
    string = attacks.string(weapon, 1 + len(attacks.COMBOS.get(cls(weapon), ())))
    return replace(string[-1][0], steps=tuple(step for _, steps in string for step in steps))


def buff(weapon, cast):
    made = poses.of(weapon, cast)
    return made and Attack(made.steps)


@named(MOVES, "The way she casts a buff on herself: she shows what she can do, and ends in her best pose.")
def flourish(weapon):
    return buff(weapon, True)


@named(MOVES, "The way she takes a buff: the weapon planted, a crouch, up again.")
def kneel(weapon):
    return buff(weapon, False)


def steps(table, weapon):
    return Attack(table[cls(weapon)]) if cls(weapon) in table else None


@named(MOVES, "From the way she carries it into her hands: ends in her stance of a battle.")
def draw(weapon):
    return steps(rests.DRAWS, weapon)


@named(MOVES, "And back to where she carries it.")
def stow(weapon):
    return steps(rests.STOWS, weapon)


@lru_cache(128)
def move(weapon, name, held=None, speed=1.):
    """A motion by name, or None if that weapon has nothing of the kind.
    held: how many seconds she stays in its main pose (its "hit"); None: as
    long as in a battle. speed: 2 is twice as fast."""
    made = MOVES[name][0](weapon)
    if not made:
        return None
    return replace(made, steps=tuple(
        replace(s, long=(held if held is not None and s.what == "hit" else s.long)/speed,
                fx=tuple(replace(fx, long=fx.long/speed, draw=paced(fx.draw, speed)) for fx in s.fx) if speed != 1 else s.fx)
        for s in made.steps))


def quick(weapon, name, most):
    """The same, sped up if it takes longer than so many seconds."""
    made = move(weapon, name)
    return made and move(weapon, name, None, max(1., attacks.length(made)/most))


def paced(draw, speed):
    return lambda o, x, y, t, aim: draw(o, x, y, t*speed, aim)


def perform(weapon, made, t, aim=None):
    """A pose's `act`, t seconds into a motion; None before and after it."""
    return (weapon, t, aim, made) if 0 <= t < attacks.length(made) else None


def swings(made):
    """When something of it can be heard to cut the air: [seconds]."""
    out, at = [], 0.
    for step in made.steps:
        if step.what in ("raise", "swing", "hit") and step.fx:
            out.append(at)
        at += step.long
    return out


if __name__ == "__main__":
    from window.moves import ARMS, HOLDS, MOVES, move
    for title, table in (("Holds", HOLDS), ("Moves", MOVES)):
        print(title)
        for name, (_, about) in table.items():
            print(f"  {name:10}{about}")
    print("Weapons")
    for kind in ARMS:
        print(f"  {kind:13}{', '.join(name for name in MOVES if move(kind, name))}")
