"""PROTOTYPE: Clest fights in real time. Loadouts live in saves/rtb.json,
separate from campaign saves. Run it with _realtime.bat or: python realtime.py

She walks as in the Lotus (window/walk.py) and fights with the attacks of the
battles (window/attacks.py), so whatever changes there changes here too. One
press repeats the combo until the target lock breaks. The numbers to play
with are right below."""
import math
import os
import random
import sys
import time
from dataclasses import dataclass
from types import SimpleNamespace

try:
    import pygame
except ImportError:
    sys.exit(f"This needs pygame. Install it once with:\n\n    \"{sys.executable}\" -m pip install pygame\n")

import sound
from items import weapons
from window import arrow_rain, hunters_mark, pc_controls, phantom_edge, ricochet
from window import aftermath, attacks, blade_barrier, blindside, blood_price, blood_wave, bloodbath, boon_looks, cross_assault, eviscerate, fault_line, ground_slam, harpoon, hit_effects, hoist, home_run, homeware, loadout, poses, reel_in, reprisal, seismic_heart, strides, sword_cast, swordfall, weapon_skills, wield, wounds
from window.art import Painter, rgb
from window.debris import EARTH, Bit, Cloud, Crack, Debris
from window.homeware import H, W
from window.walk import SPEED, Round, Walker

TILES = 17                                    # the meadow (homeware.yard can't draw more than 17)
WALK = 1.4*SPEED                              # tiles a second, faster than in the Lotus
START, STOP = 224, 280                          # how fast she gets to that and to a stand, in tiles a second, each second
AIM_WALK = .6                                 # how much of it is left while she shoots
RATE = attacks.SPEED                          # how fast her attacks are, as in battle
VIEW = 270                                    # art pixels from the top of the window to the bottom
# A circle on the ground projects to an ellipse under spot().
FOOT_WIDTH = 20
FOOT_HEIGHT = round(FOOT_WIDTH*H/W)
FOOT_RADIUS = FOOT_WIDTH/(2*math.sqrt(2)*W)  # tile coordinates
LUNGE, SIDESTEP = 20, 12                      # how far a swing carries her to somebody (across, up or down)
DEPTH = 13                                    # how far up or down of her a swing still hits
SHOT = 120                                    # maximum bow range, in art pixels
MELEE_LOCK_SCALE = 1.4                        # scales acquisition and retention, never attack reach
SEEK = 50 * MELEE_LOCK_SCALE                  # maximum distance to acquire a melee target
HOLD = 12                                     # extra pixels to retain an existing lock only
TURN = .2                                     # how long a direction is held until she turns to another enemy there
RED = (226, 52, 46)                           # the circle under it
SWORD_HOLD = 1.25                             # longer poses, same impact timing within a hit
AXE_HOLD = 1.25                               # basic swings only, including the spin's windup
TWIN_LOAD = .17
TWIN_SPEED = 1.5                            # One queued cut every .20 s before hitstop.
AGAIN = .35                                   # seconds after an opener in which the final hit can still follow
CRIT, SHAKE = .15, 1.5
MUD_HP, MUD_GONE = 90, 1.2                    # and how many seconds a dead one is still kept
MUD_HIT = 6, 10                               # what a mud sprite's leap does to her, from and to
REGEN = .01                                   # how much of her HP, and of her SP, she gets back by herself each second
GROAN = .4, .25, 3.                           # below that share of her HP a hit makes her groan, with that chance,
                                              # and then not again for that many seconds
MUD_EVERY = 1.2                               # seconds from one attack of a mud sprite to its next, while she is in range
MUD_GAP = .25                                 # and how long after one of them the next may start
HER_SP = 100                                  # skills cost it (SP_COST in window/weapon_skills.py), as 50+5*TEN in the game
HER_HP, DOWN = 200, 2.                        # at 0 she kneels that many seconds and gets up with all of it
PARRY = .025                                  # the chance to parry a hit, with every weapon in PARRIES
DIM = 165, 165, 145                           # how much darker everything gets for a parry or the cast of a buff
PARRY_STOP = .22                              # seconds everything stands still
# class -> damage of the opener and the final hit, sound of a hit (as in testcontent/battleview.py)
WEAPONS = {
    "Sword": (9, 14, "slash"), "Dual Blades": (6, 9, "slash"), "Greatsword": (18, 29, "crash"),
    "Axe": (13, 20, "crash"), "Spear": (9, 15, "preciseHit"), "Hammer": (14, 27, "strongBluntHit"),
    "Bow": (7, 13, "preciseHit"), "Barehanded": (5, 9, "bluntHit"),
}
CYCLE = tuple(WEAPONS)
# How often her attacks hit: her weapon's ACC minus the enemy's EVA in percent,
# but never less than this (WEAPON_BALANCE.md).
SUREST = 50
# which hits of a combo strike everybody the second half of their slash touches,
# counted from 1; all others only her target. Whatever cracks the ground also
# strikes everybody around the crack, listed here or not.
SEVERAL = {"Greatsword": (1, 2), "Axe": (2,), "Hammer": (1, 2, 3, 4), "Spear": (1, 2, 3), "Sword": (1, 2)}
# The waves. Each has points to spend on enemies: name -> (its price, the first
# wave it can come in). How each of them moves and fights is in its class below
# (Mud and what follows it).
PRICES = {"Grass Sprite": (1, 1), "Muddle Sprite": (2, 1), "Flower Sprite": (2, 2), "Rock Sprite": (4, 3)}
WAVE_POINTS = 2, 2                            # to spend, and how many more each wave
WAVE_CROWD = 3, 1, 9                          # how many can be there at once, how many more each wave, and the most
WAVE_HP, WAVE_DAMAGE = .08, .05               # how much more of both they have, each wave
WAVE_BREAK, WAVE_HEAL = 2.5, .2               # seconds between two waves, and how much of her HP and SP she gets back then
ARRIVE = .4                                   # seconds between two of them appearing
attacks.LOW = 16                             # more room below her picture than in battle: a hammer low on our side is cut off otherwise

HERE = os.path.dirname(os.path.abspath(__file__))
PAPER, WHITE, GRAY, YELLOW = (12, 12, 14), (230, 230, 232), (150, 150, 156), (246, 204, 92)
ROOM = TILES, TILES


def spot(who):
    """The art pixel under somebody's feet, from the meadow's far corner."""
    return (who.a-who.b)*W, (who.a+who.b)*H


def slid(who, dx, dy, dt, solids=()):
    """Moves somebody by art pixels instead of tiles."""
    who.va, who.vb = (dx/W + dy/H)/2/dt, (dy/H - dx/W)/2/dt
    who.push(dt, ROOM, solids)
    who.va = who.vb = 0.


GROUND_SCALE = H/W


def bound_debris(bit):
    """Reflect ground motion at the meadow edges, independently of height."""
    a, b = (bit.floor/H + bit.x/W)/2, (bit.floor/H - bit.x/W)/2
    va, vb = bit.vz + bit.vx, bit.vz - bit.vx
    if not .2 <= a <= ROOM[0]-.2:
        a = max(.2, min(a, ROOM[0]-.2))
        va *= -.24
    if not .2 <= b <= ROOM[1]-.2:
        b = max(.2, min(b, ROOM[1]-.2))
        vb *= -.24
    bit.x, bit.floor = (a-b)*W, (a+b)*H
    bit.vx, bit.vz = (va-vb)/2, (va+vb)/2
    bit.depth = bit.floor


class Chip(Bit):
    """Keep the square sprite and bounce, adding travel along the ground."""
    def __init__(self, x, floor, vx, vz, up, size, tint, rest):
        super().__init__(x, 1, vx, up, floor, size, tint, rest)
        self.vz = vz

    def move(self, dt):
        airborne = self.y > 0 or self.vy > 0
        self.floor += self.vz*dt*GROUND_SCALE
        super().move(dt)
        if airborne and self.y == 0:
            self.vz *= .62
        elif not airborne:
            self.vz *= math.exp(-5*dt)
        bound_debris(self)
        if abs(self.vz) > 7:
            self.lain = 0.


class Puff(Cloud):
    def __init__(self, x, floor, vx, vz, size, life, seed):
        super().__init__(x, 0, vx, 6, floor, size, life, seed)
        self.vz = vz

    def move(self, dt):
        self.floor += self.vz*dt*GROUND_SCALE
        self.vz *= math.exp(-4.2*dt)
        super().move(dt)
        bound_debris(self)


class Dirt(Debris):
    """Real-time impacts scatter over the isometric floor."""

    def throw(self, when, x, floor, impact, left, feet=None, much=1.):
        self.coming.append((when, (x, floor, impact, left, feet, much)))

    def begin(self, x, floor, impact, left, feet, much):
        self.count += 1
        rng = random.Random(self.count*7919)
        slam = impact.slam
        radius = 12 + 12*slam + .8*impact.earth
        for bit in self.things:
            if not isinstance(bit, (Chip, Puff)):
                continue
            dx, dz = bit.x-x, (bit.floor-floor)/GROUND_SCALE
            distance = math.hypot(dx, dz)
            if distance >= radius:
                continue
            speed = 55*(1-distance/radius)
            angle = math.atan2(dz, dx)
            bit.vx += speed*math.cos(angle)
            bit.vz += speed*math.sin(angle)
            if isinstance(bit, Chip):
                bit.y = max(.1, bit.y)
                bit.vy = max(0, bit.vy) + speed
                bit.lain = 0.
        if slam:
            self.things.append(Crack(x, round(floor), 11*slam, .8+.5*slam))

        angle = math.pi if left else 0
        if feet is not None:
            angle = math.atan2((floor-feet[1])/GROUND_SCALE, x-feet[0])
        bias = 0 if slam else .42
        n = math.ceil(impact.earth*much)
        for i in range(n):
            a = angle + math.tau*(i+rng.uniform(-.36, .36))/n
            speed = rng.uniform(32, 68)*(1+slam*.22)
            vx = speed*(math.cos(a)+bias*math.cos(angle))
            vz = speed*(math.sin(a)+bias*math.sin(angle))
            self.things.append(Chip(x+3*math.cos(a), floor+3*GROUND_SCALE*math.sin(a),
                                    vx, vz, rng.uniform(40, 82)+slam*14, 3 if i%3 == 0 else 2,
                                    EARTH[i%3], rng.uniform(.35, .8)))
        count = round(n*.55 + 2*slam*much)
        for i in range(count):
            a = angle + math.tau*(i+rng.random()*.5)/count
            self.things.append(Puff(x+3*math.cos(a), floor+3*GROUND_SCALE*math.sin(a),
                                    65*math.cos(a), 65*math.sin(a), rng.uniform(2.8, 4.4)*(1+.25*slam),
                                    rng.uniform(.36, .63), rng.randrange(512)))
        if feet is not None:
            for _ in range(math.ceil(1.7*impact.dust*much)):
                a = angle + math.pi + rng.uniform(-.58, .58)
                self.things.append(Puff(*feet, 55*math.cos(a), 55*math.sin(a), 3.3,
                                        rng.uniform(.32, .55), rng.randrange(512)))


# ---------------------------------------------------------------- the one to hit
class Combatant(Walker):
    @property
    def solid(self):
        return Round(self.a, self.b, FOOT_RADIUS)

    def push(self, dt, room, solids=(), others=()):
        """Slide along other footprints. Short steps keep a lunge from crossing one."""
        obstacles = [*solids, *(other.solid for other in others if other is not self)]
        start = self.a, self.b
        da, db = self.va*dt, self.vb*dt
        r = FOOT_RADIUS
        steps = max(1, math.ceil(math.hypot(da, db)/(r*.5)))
        for _ in range(steps):
            a = min(room[0]-r, max(r, self.a+da/steps))
            b = min(room[1]-r, max(r, self.b+db/steps))
            for other in obstacles:
                a, b = other.beside(a, b, r)
            # Sliding around one body can push us into another or out of bounds.
            # Keep the last clear position if there is no room.
            if not (r <= a <= room[0]-r and r <= b <= room[1]-r):
                break
            if any(other.hits(a, b, r) for other in obstacles):
                break
            self.a, self.b = a, b
        return math.dist(start, (self.a, self.b))


class Mud(Combatant):
    """A mud sprite. It hops after her. Close to her it crouches, trembles, and
    leaps at her. Range gates the attack start only."""
    NAME = "Muddle Sprite"
    ACCURACY = 1.0
    EVA = 6                                  # how hard it is to hit, as in enemies/catalog.py
    PICTURE = "poisonMuck"                   # in images/portraits
    HP, DAMAGE, EVERY = MUD_HP, MUD_HIT, MUD_EVERY
    SOUND = "bluntHit"                       # when it hits her
    HEAVY = False                            # it comes down on the ground with its whole weight, and doesn't bounce off
    SHOOTS = False                           # it throws a petal instead of itself
    SHY = 0                                  # tiles: it backs away from anybody closer than that
    PACE = 2.4                               # tiles a second in a hop
    PAUSE = .3, .8                           # seconds between two hops, from and to
    HOP, HIGH = .42, 7                       # seconds, art pixels
    WIND, LEAP, UP = .55, .28, 11            # the crouch and the leap, and how high that is
    BOUNCE, BACK = .24, 14                   # seconds and ground pixels after a damaging leap
    NEAR, FAR = 2.7, 2.6                     # tiles: from how close it attacks, and how far it leaps

    def __init__(self, a, b, now):
        super().__init__("mud", a, b)
        self.hp, self.shown_hp = self.HP, self.HP
        self.born, self.died = now, None
        self.stunned_at = self.stunned_until = 0.
        self.marked_until = 0.
        self.blind_until = 0.
        self.wait, self.hop, self.hurt, self.hit = 1.4, None, None, -9.
        self.strike, self.rest = None, 1.2   # seconds into its attack, and until it may do the next one
        self.rebound = None
        self.contact_at = self.WIND + .4*self.LEAP
        self.fired = -9.                     # when it threw its last petal
        self.fell = -9., 0.                  # when its leap was stopped, and how high up
        self.swordfall_until = 0.           # rooted at the impact spot, independent of spear pins
        self.pinned_until = 0.               # stuck on her weapon
        self.along = 0                       # and how far from her hand
        self.poison, self.next_poison = 0, 0.
        self.wound = None                    # Bleeding: [since when, damage, ticks left, the last tick, which side]
        self.thrown = None                   # a knockback: (when, seconds, from, to), both in tiles

    def update(self, dt, now, rng, others=(), foe=None, turn=False):
        """foe: whom it is after; turn: whether it may start an attack. Returns
        whether its leap hits them right now."""
        self.shown_hp += (self.hp-self.shown_hp)*min(1, dt*9)
        if now < self.swordfall_until:
            return False
        if self.thrown:
            when, long, (a, b), (to_a, to_b) = self.thrown
            k = min(1, (now-when)/long)
            far = 1-(1-k)**2                 # fast at first
            self.a, self.b = a+(to_a-a)*far, b+(to_b-b)*far
            if k >= 1:
                self.thrown = None
        if self.died is not None or now < max(self.stunned_until, self.pinned_until):
            return False
        if self.hurt and (now-self.hurt.now)*RATE < self.hurt.freeze:
            return False                     # (it stands still with a heavy hit)
        self.rest -= dt
        if self.rebound:
            start, da, db = self.rebound
            # Ease out as it lands. Check moving obstacles on every step.
            k = min(1., (now-start)/self.BOUNCE)
            prev = max(0., (now-start-dt)/self.BOUNCE)
            step = (1-prev)**2 - (1-k)**2
            self.va, self.vb = da, db
            self.push(step, ROOM, others=others)
            self.va = self.vb = 0.
            if k >= 1:
                self.rebound = None
            return False
        if self.strike is not None:          # (her hits don't stop it any more)
            return self.striking(dt, now, rng, others, foe)
        if foe and turn and self.hop is None and self.rest <= 0 and self.away(foe) <= self.NEAR:
            self.strike, self.rest = 0., self.EVERY
        elif self.hop is not None:
            self.hop += dt/self.HOP
            self.push(dt, ROOM, others=others)
            if self.hop >= 1:
                self.hop, self.va, self.vb = None, 0., 0.
        elif now-self.hit > .7:              # (it needs a moment after a hit)
            self.wait -= dt
            near = foe and self.away(foe) <= self.NEAR*.85       # (then it stays for its next attack)
            shy = foe and self.away(foe) < self.SHY
            if self.wait <= 0 and (shy or not near):
                a, b, off = ROOM[0]/2, ROOM[1]/2, 2      # (never stuck at the edge)
                if foe:                      # after her
                    a, b, off = foe.a, foe.b, .6
                way = math.atan2(b-self.b, a-self.a) + rng.uniform(-off, off)
                if shy:
                    way += math.pi
                self.va, self.vb = self.PACE*math.cos(way), self.PACE*math.sin(way)
                self.left = self.va < self.vb
                self.hop, self.wait = 0., rng.uniform(*self.PAUSE)
        return False

    def away(self, foe):
        return math.dist((self.a, self.b), (foe.a, foe.b))

    def striking(self, dt, now, rng, others, foe):
        """Lock the contact time at takeoff, even if she moves or the leap is blocked."""
        crouched = self.strike < self.WIND
        self.strike += dt
        if self.strike < self.WIND:
            if foe:
                self.left = foe.a-foe.b < self.a-self.b
            return False
        if crouched:                         # off it goes, and it can't turn any more
            if not foe:
                self.settle()
                return False
            if self.SHOOTS:                  # (its petal does the rest, see Petal)
                self.fired = now
                self.settle()
                return True
            far = max(.01, self.away(foe))
            speed = min(self.FAR, far+.4)/self.LEAP
            self.va, self.vb = (foe.a-self.a)/far*speed, (foe.b-self.b)/far*speed
            # Preserve the usual travel time without testing proximity again.
            travel = (far-2*FOOT_RADIUS-.15)/speed
            self.contact_at = self.WIND + min(self.LEAP, max(.4*self.LEAP, travel))
            if self.HEAVY:                   # (it hits as it lands)
                self.contact_at = self.WIND + .95*self.LEAP
        self.push(dt, ROOM, others=others)
        k = (self.strike-self.WIND)/self.LEAP
        if foe and self.strike >= self.contact_at:
            self.fell = now, self.UP*math.sin(math.pi*min(1, k))
            self.settle()
            return True
        if k >= 1:
            self.settle()
        return False

    def throw(self, now, long, dx, dy, solids):
        """Knocks it away by so many art pixels, as far as there is room.
        Returns where it will land, as spot() does."""
        if now < self.swordfall_until:
            return spot(self)
        start = self.a, self.b
        slid(self, dx, dy, 1., solids)
        self.thrown = now, long, start, (self.a, self.b)
        at = spot(self)
        self.a, self.b = start
        return at

    def bounce_back(self, now, foe):
        # Keep facing Clest and carry the leap's contact height into the rebound.
        distance = self.BACK / (math.sqrt(2)*W*max(.01, self.away(foe)))
        self.rebound = now, (self.a-foe.a)*distance, (self.b-foe.b)*distance

    def settle(self):
        self.strike, self.va, self.vb, self.wait = None, 0., 0., .4

    LIFTS = True                             # (the same for Hoist)
    HOOKS = True                             # (False for somebody too heavy, or a boss)

    def hookable(self):
        """Whether a skill may drag it along (Harpoon)."""
        return self.HOOKS and self.died is None

    def liftable(self):
        """Whether she can have it overhead on her spear (Hoist)."""
        return self.LIFTS and self.died is None

    def pin(self, now, long):
        self.rebound = None
        self.pinned_until = now+long
        self.strike, self.hop, self.va, self.vb = None, None, 0., 0.

    def bleed(self, now, damage, ticks, side):
        self.wound = [now, damage, ticks, now, side]

    def add_poison(self, now):
        if not self.poison:
            self.next_poison = now+1
        self.poison += 3

    def poison_tick(self, now):
        if not self.poison or self.died is not None or now < self.next_poison:
            return 0
        self.next_poison += 1
        damage = self.poison
        self.poison -= 1
        return self.periodic_damage(damage, now)

    def periodic_damage(self, damage, now):
        # Impale reserves the last point of HP for the pull.
        lost = min(damage, self.hp-int(now < self.pinned_until))
        self.hp -= lost
        if not self.hp:
            self.died = now
        return lost

    def bled(self, now):
        """The damage its wound does right now, once a second."""
        if not self.wound or self.died is not None or not self.wound[2] or now < self.wound[3]+1:
            return 0
        self.wound[2] -= 1
        self.wound[3] += 1
        return self.periodic_damage(self.wound[1], now)

    def stun(self, now, long):
        self.stunned_at, self.stunned_until = now, max(self.stunned_until, now+long)
        self.strike, self.wait, self.va, self.vb = None, 0., 0., 0.

    def take(self, damage, attack, now, crit, rest, freeze):
        self.rebound = None
        self.hp, self.hit = max(0, self.hp-damage), now
        self.hop, self.wait = None, max(self.wait, .5)
        if self.strike is None or not self.hp:
            self.strike, self.va, self.vb = None, 0., 0.
        # push 0: no knockback. It trembles and gets flat, but it stays.
        self.hurt = attacks.Hurt("squash" if attack.foe == "squash" else "knock", 0, now, RATE, crit, rest, freeze)
        if not self.hp:
            self.died = now + freeze/RATE

    def look(self, now):
        """(dx, up, how white, wide, high)"""
        if self.died is not None and now > self.died:
            k = min(1, (now-self.died)/.28)
            return 0, 0, 1 if k < .25 else 0, 1 + .9*k, max(.06, 1 - k)
        came = min(1, (now-self.born)/.35)
        if came < 1:
            return 0, 0, 0, .5+.5*came + .25*math.sin(math.pi*came), came
        if now < self.swordfall_until and self.died is None:
            return 0, 0, now-self.hit < .045, 1, 1
        if now < self.pinned_until and (now-self.hit)*RATE > .1:
            return (1 if int(now*24) % 2 else 0), 1, 0, .94, 1.08     # it squirms on the point
        if self.strike is not None:
            dx, _, light, _, _ = self.hurt and self.hurt.at(now) or (0, 0, 0, 1, 1)
            t = self.strike-self.WIND
            if t >= 0:
                k = math.sin(math.pi*min(1, t/self.LEAP))
                return 0, k*self.UP, light, 1-.12*k, 1+.2*k
            k = min(1, self.strike/.14)
            if t > -.3:                      # any moment now
                dx += 1 if int(-t*30) % 2 else -1
            return dx, 0, light, 1+.3*k, 1-.38*k
        past = now-self.fired
        if past < .4:                        # it springs up from the throw
            k = .34*math.cos(past*22)*(1-past/.4)
            return 0, 0, 0, 1-k*.6, 1+k
        when, high = self.fell
        if self.rebound:
            k = min(1., (now-self.rebound[0])/self.BOUNCE)
            lift = high*(1-k) + 4*self.HIGH*k*(1-k)
            stretch = math.sin(math.pi*k)
            return 0, lift, 0, 1-.1*stretch, 1+.14*stretch
        if now-when < .12:
            return 0, high*(1-((now-when)/.12)**2), 0, 1, 1
        if self.hurt:
            found = self.hurt.at(now)
            if found:
                dx, _, light, wide, high = found
                if wide != 1:
                    return dx, 0, light, wide, high
                past = (now-self.hurt.now)*RATE - self.hurt.freeze
                k = .3*math.cos(max(0, past)*26)*max(0, 1-max(0, past)/.5)
                return (dx if past < 0 else 0), 0, light, 1+k*.7, 1-k
            past = (now-self.hurt.now)*RATE - self.hurt.freeze
            if past < .5 and self.hurt.how != "squash":
                k = .3*math.cos(past*26)*(1-past/.5)
                return 0, 0, 0, 1+k*.7, 1-k
        if self.hop is not None:
            z = math.sin(math.pi*self.hop)
            return 0, z*self.HIGH, 0, 1-.14*z, 1+.16*z
        k = .22 if self.wait < .16 else .05*math.sin(now*4)      # it crouches before a hop
        return 0, 0, 0, 1+k*.6, 1-k


class Grass(Mud):
    """Light and quick: short crouch, low leap, small hits, soon back for more."""
    NAME, EVA = "Grass Sprite", 7
    PICTURE = "grassSprite"
    HP, DAMAGE, EVERY = 60, (4, 7), .9
    PACE, PAUSE = 3.4, (.12, .4)
    HOP, HIGH = .3, 5
    WIND, LEAP, UP = .36, .2, 8
    NEAR, FAR = 2.5, 2.4


class Flower(Mud):
    """Stays away from her and throws petals. Little HP, but its hits hurt."""
    NAME, EVA = "Flower Sprite", 12
    PICTURE = "flowerSprite"
    HP, DAMAGE, EVERY = 35, (8, 13), 2.
    SOUND, SHOOTS, SHY = "preciseHit", True, 2.2
    WIND = .6
    NEAR = 5.2


class Rock(Mud):
    """Slow and tough. A long crouch, then it comes down on her."""
    NAME, EVA = "Rock Sprite", 4
    PICTURE = "rockSprite"
    HP, DAMAGE, EVERY = 130, (13, 19), 2.4   # (90 HP in the turn-based game, and the most DEF of the four)
    SOUND, HEAVY = "strongBluntHit", True
    PACE, PAUSE = 1.7, (.5, 1.)
    HOP, HIGH = .5, 4
    WIND, LEAP, UP = .85, .4, 17
    NEAR, FAR = 2.5, 2.4


KINDS = {"Muddle Sprite": Mud, "Grass Sprite": Grass, "Flower Sprite": Flower, "Rock Sprite": Rock}


class Petal:
    """What a Flower Sprite throws. Like a leap it finds her wherever she goes.
    Parried, it flies back to the one who threw it."""
    PACE = 9.                                # tiles a second
    HIGH = 9                                 # art pixels, halfway
    BACK, STUN = 1.5, .9                     # sent back: how much more it hurts, and seconds of stun

    def __init__(self, mud, foe, now):
        self.mud, self.back = mud, False
        self.fly(mud, foe, now)

    def fly(self, start, target, now):
        self.a, self.b = start.a, start.b    # (where it comes from: that is the side she parries to)
        self.target, self.start = target, now
        self.long = min(.7, max(.2, math.dist((self.a, self.b), (target.a, target.b))/self.PACE))

    @property
    def due(self):
        return self.start+self.long

    def at(self, k):
        """(x, how far down on the ground, how high above it)"""
        (x, y), (x1, y1) = spot(self), spot(self.target)
        return x+(x1-x)*k, y+(y1-y)*k, 8 + 4*self.HIGH*k*(1-k)

    def draw(self, d, x0, y0, px, now):
        k = min(1, max(0, (now-self.start)/self.long))
        place = lambda k: (lambda x, y, up: (x, y-up))(*self.at(k))
        x, y, up = self.at(k)
        shade = pygame.Surface((5*px, 2*px), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 80))
        d.blit(shade, (x0+round(x-2)*px, y0+round(y)*px))
        (u, v), (u1, v1) = place(max(0, k-.08)), place(min(1, k+.08))
        far = max(.01, math.hypot(u1-u, v1-v))
        c, s = (u1-u)/far, (v1-v)/far
        spots = {}                           # pixel by pixel, on the art's grid
        for i in range(-22, 9):              # (half pixels from its middle, the tail first)
            i /= 2
            wide = 0 if i < -4 else 1.6*(1-(i/4.5)**2)
            for j in range(-3, 4):
                j /= 2
                if abs(j) > wide:
                    continue
                at = round(x+i*c-j*s), round(y-up+i*s+j*c)
                spots[at] = (255, 236, 150) if i > -4 and abs(j) < .6 else (240, 150, 40) if i >= -4 else (196, 104, 34)
        for (u, v), color in spots.items():
            d.fill(color, (x0+u*px, y0+v*px, px, px))


# ---------------------------------------------------------------- her
@attacks.hats.kept(48)
def behind(weapon, px, left, soles=True):
    """Her from behind, still turned to her side, as big as the pictures of
    attacks.scaled: images/clest/up.png. soles=False: for window/strides.py."""
    if weapon == "Sword":
        return sword_cast.idle_rear(px, left, soles)
    her = pygame.image.load(os.path.join(attacks.HERE, "up.png")).convert_alpha()
    if not soles:
        her.fill((0, 0, 0, 0), (0, strides.SOLES, 16, 1))
    back, front = wield.layers(weapon)
    hand = wield.Pixels()
    if weapon == "Barehanded":
        wield.grip(hand, 14, 11)
    hand = wield.layer(hand.over, wield.COLORS, wield.SIDE, wield.TOP)
    s = pygame.Surface((16+2*attacks.SIDE, 16+attacks.TOP+attacks.LOW), pygame.SRCALPHA)
    for one in hand, her, back, front:       # (what is on her back is in front of it now)
        x, y = (attacks.SIDE, attacks.TOP) if one is her else (attacks.SIDE-wield.SIDE, attacks.TOP-wield.TOP)
        s.blit(one, (x - 3*(one is front and weapon == "Dual Blades"), y))
    return pygame.transform.scale(pygame.transform.flip(s, left, False), (s.get_width()*px, s.get_height()*px))


@attacks.hats.kept(48)
def on_her_way(weapon, px, left):
    """attacks.scaled("rest"), without her soles: for window/strides.py."""
    her = attacks.picture("stand").copy()
    her.fill((0, 0, 0, 0), (0, strides.SOLES, 16, 1))
    s = pygame.Surface((16+2*attacks.SIDE, 16+attacks.TOP+attacks.LOW), pygame.SRCALPHA)
    s.blit(wield.dressed(weapon, her), (attacks.SIDE-wield.SIDE, attacks.TOP-wield.TOP))
    return pygame.transform.scale(pygame.transform.flip(s, left, False), (s.get_width()*px, s.get_height()*px))


# Attacks up and down: a weapon in here has its swings at TILT degrees from
# level too, to the right and (in the mirror) to the left. Up, she is seen from
# behind. Its poses are those of window/attacks.py, turned around MIDDLE:
# pose -> (hand, angle of the blade, her other hand, body, how far ahead)
TILT, MIDDLE, SQUAT = 60, (8, 9), .8          # SQUAT: up and down everything is a bit closer
TILTED = {"Sword": {
    "sword_low": ((-2, 11), 188, (15, 11), "dip", -2),
    "sword_rise": ((18, 6), 62, (-1, 10), 3, 5),
    "sword_haul": ((11, 2), 152, (15, 10), "low", -11),
    "sword_cut": ((18, 9), -14, (-1, 10), 3, 5),
    "sword_land": ((16, 11), -14, (2, 11), "dip", 2),
    "sword_back": ((-1, 10), 177, (15, 10), "low", -7),
    "sword_round": ((13, 12), -21, (-3, 9), 3, 6),
    "parry_throw": ((19, 5), 40, (-1, 10), 3, 4),
}}
SWINGS = {"sword_rise": ("sword_low", -1), "sword_cut": ("sword_haul", 1)}     # where its slash starts, and which way round
BESIDE = {("sword_haul", 60): (-3, 6), ("sword_round", 60): (18, 6)}         # a hand that would be on her head otherwise
LUNGE_END = 14                               # from her to whom she lunged at, before the hit throws them out
# where that is, from her feet: under the head or the blade of the weapon as she
# strikes (the Greatsword: as she ends). Level it is Clest.spacing().
LINE = -8, 66, 26                            # a piercing thrust is generous: from where to where along it, and how far beside it
SHOVE = .11                                  # seconds in which the Spear pushes whoever it hits onto its line
KNOCKED = {("Greatsword", TILT): (23, -16), ("Greatsword", -TILT): (20, 16), ("Axe", TILT): (20, -17), ("Axe", -TILT): (10, 24),
           ("Hammer", TILT): (25, -17), ("Hammer", -TILT): (16, 22)}
BLADE, NEAR, FAR = 15, 31, 26                # how long the sword is; from her to them, level and tilted
SIDE, ABOVE, BELOW = 40, 36, 30              # room around her picture


# The sword's slash between its opener and its final hit: the opener from the
# other side, so the blade comes around behind her. The owner's rules: the final
# hit always stays the last one of a combo, and a swing goes through its enemy.
def sword_back(p):
    pass


def sword_round(p):
    pass


def around(near, tilt=0):
    """A flat crescent all the way around her far side, through them, and on to
    our side, where the blade stops. near: the part on our side, else the far one.
    Up and down it is rounder and turned, like the poses."""
    long, high, turn = (31 if tilt > 0 else 35, 16, math.radians(tilt)) if tilt else (33, 12, 0)
    a, b = math.cos(turn), math.sin(turn)
    squat = SQUAT if tilt else 1

    def draw(o, x, y, t, aim):
        def spots(q, full):
            w = math.radians(188 - (228 if tilt < 0 else 236)*q)
            for i in range(round(36*full)+1):
                n = i/36                     # (0 its edge, 1 the furthest in)
                i, j = (long-9*n)*math.cos(w), (high-7*n)*math.sin(w)
                yield n, (round(x + 8 + i*a - j*b), round(y + 8 - (i*b + j*a)*squat))
        for at, color in attacks.swath(t, spots, .09, .13, .09).items():
            i, j = at[0]-x-8, (y+8-at[1])/squat
            if (j*a - i*b < 0 < i*a + j*b) == near:
                o.set_at(at, color)
    return draw


Step, Effect = attacks.Step, attacks.Effect
MIDDLE_HIT = {"Sword": attacks.Attack((
    Step("prepare", sword_back, .2),
    Step("hit", sword_round, .27, .06, (Effect(around(False), .22, True), Effect(around(True), .22))),
    Step("recover", attacks.sword_land, .14)), far=31)}
attacks.IMPACTS["sword_round"] = attacks.Impact((-16, 30, 1.8), earth=4, sparks=8, way=-5, at=(6, 7))


def hook_guard(p):
    attacks.fist(p, 14, 4)
    attacks.fist(p, -3, 11)
    return "dip", 3, 0


def hook_cross(p):
    attacks.fist(p, 20, 7)
    attacks.grip(p, 9, 11)
    return 4, 10, 0


def hook_follow(p):
    attacks.fist(p, 16, 5)
    attacks.grip(p, 2, 10)
    return 2, 6, 0


def punch_coil(p):
    attacks.fist(p, 7, 13)
    attacks.grip(p, 15, 8)
    return "dip", -10, 0


def punch_lower(p):
    attacks.fist(p, 18, 4)
    attacks.grip(p, 2, 10)
    return 2, 5, 0


def hook_arc(o, x, y, t, aim):
    def spots(q, full):
        angle = math.radians(148-162*q)
        for i in range(round(8*full)+1):
            u = round(18+(14-i*.5)*math.cos(angle))
            v = round(8+(7-i*.4)*math.sin(angle))
            yield i/8, (x+u, y+v)
    for spot, color in attacks.swath(t, spots, .046, .104, .05).items():
        o.set_at(spot, color)

MIDDLE_HIT["Barehanded"] = attacks.Attack((
    Step("prepare", hook_guard, .105),
    Step("hit", hook_cross, .135, .045, (Effect(hook_arc, .15),)),
    Step("settle", hook_follow, .075),
    Step("recover", attacks.punch_land, .14)), far=30, freeze=.03, shake=(1.6, .3))
attacks.IMPACTS["hook_cross"] = attacks.Impact(earth=1, sparks=5, way=10, at=(4, 8), dust=.5)

# Body shift, lean, striking fist and guard.
PUNCH_KEYS = {
    TILT: {
        "punch_under": (-1, 2, "dip", (16, 12), (-1, 9)),
        "punch_rise": (4, -6, 3, (19, -12), (4, 5)),
        "hook_guard": (1, -1, "dip", (18, 1), (1, 10)),
        "hook_cross": (5, -6, 4, (21, -9), (14, 7)),
        "hook_follow": (3, -4, 2, (19, -3), (6, 7)),
        "punch_ready": (-1, 1, "low", (2, 14), (16, 7)),
        "punch_coil": (-5, 8, "dip", (6, 22), (12, 14)),
        "punch_lower": (2, -3, 2, (18, -4), (5, 8)),
        "punch_out": (4, -5, 3, (20, -12), (4, 7)),
        "punch_land": (1, -2, "dip", (17, 5), (4, 9))
    },
    -TILT: {
        "punch_under": (-1, -2, "dip", (14, 12), (0, 9)),
        "punch_rise": (4, 5, 3, (21, 24), (6, 16)),
        "hook_guard": (1, 1, "dip", (17, 14), (2, 13)),
        "hook_cross": (5, 6, 4, (20, 26), (14, 16)),
        "hook_follow": (3, 4, 2, (14, 21), (6, 15)),
        "punch_ready": (-1, -1, "low", (1, 4), (15, 11)),
        "punch_coil": (-5, -7, "dip", (5, 7), (12, 3)),
        "punch_lower": (2, 3, 2, (20, 16), (6, 14)),
        "punch_out": (4, 5, 3, (20, 28), (4, 13)),
        "punch_land": (1, 2, "dip", (17, 16), (5, 14))
    }
}

@attacks.hats.kept(96)
def punch_pose(name, tilt, px, left):
    dx, dy, who, (x, y), (gx, gy) = PUNCH_KEYS[tilt][name]
    gear = wield.Pixels()
    attacks.fist(gear, x-1, y-1)
    if name == "hook_guard": attacks.fist(gear, gx-1, gy-1)
    else: attacks.grip(gear, gx-1, gy-1)
    out = pygame.Surface((16+2*SIDE, 16+ABOVE+BELOW), pygame.SRCALPHA)
    out.blit(leaning(who, tilt>0), (SIDE-4+dx, ABOVE+dy))
    out.blit(wield.layer(gear.over, wield.look("Barehanded")[1], SIDE, ABOVE, BELOW), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def punch_fx(name, tilt):
    up = tilt>0
    if name == "punch_rise":
        start, end, pivot = ((15, 13), (20, -14), (10, 0)) if up else ((12, 16), (22, 23), (14, 21))
        return Effect(attacks.trail(start, end, -1, 5, pivot), .16, up),
    u, v = spear_axis(tilt)
    def arc(o, x, y, t, aim):
        def spots(q, full):
            a = math.radians(148-162*q)
            for i in range(round(8*full)+1):
                along = 10+(13-i*.5)*math.cos(a)
                side = (8-i*.4)*math.sin(a)
                yield i/8, (x+round(8+along*u-side*v), y+round(8+along*v+side*u))
        for spot, color in attacks.swath(t, spots, .046, .104, .05).items():
            o.set_at(spot, color)
    if name == "hook_cross":
        return Effect(arc, .15, up),
    def thrust(o, x, y, t, aim):
        for i in range(round(9*max(0, (t-.03)/.12)), 9):
            for j in range(-round(i/6), round(i/6)+1):
                o.set_at((x+round(8+(14+i)*u-j*v), y+round(8+(14+i)*v+j*u)), attacks.WHITE if j==0 else attacks.BLUE)
    def ring(o, x, y, t, aim):
        if t < .04:
            return
        q = min(1, (t-.04)/.16)
        for i in range(120):
            a = math.radians(-100+200*i/119)
            for j in range(round(3*(1-q)*math.cos(.9*a))+1):
                along = 23+5*q+(3+3*q-j)*math.cos(a)
                side = (4+7*q**.6-j*.3)*math.sin(a)
                o.set_at((x+round(8+along*u-side*v), y+round(8+along*v+side*u)), attacks.WHITE if j<2 else attacks.BLUE)
    return Effect(thrust, .15, True), Effect(ring, .18)


def axe_spin(p):
    return attacks.axe_drag(p)

MIDDLE_HIT["Axe"] = attacks.Attack((
    Step("hit", axe_spin, .54, .27),
    Step("recover", attacks.axe_land, .16)), far=31, freeze=.06, shake=(2.1, .5))
attacks.IMPACTS["axe_spin"] = attacks.Impact((-5, 26, 1.8), earth=4, sparks=9, way=5, at=(5, 9), dust=1.)

# Body position, lean, back facing, hands, shaft angle and cutting edge.
AXE_SPIN_KEYS = {
    0: ((3, 0, -3, True, (-6, 6), (-2, 7), 167, -1),
        (13, 0, 3, False, (23, 7), (19, 8), 5, 1),
        (0, 0, "low", False, (-9, 11), (-5, 11), 183, -1)),
    TILT: ((5, 4, -2, False, (0, 20), (2, 16), 238, -1),
           (11, -4, 3, True, (17, -4), (15, 0), 60, 1),
           (3, 6, "low", True, (-3, 22), (-1, 18), 232, -1)),
    -TILT: ((5, -4, -2, True, (0, -4), (2, 0), 124, 1),
            (11, 4, 3, False, (17, 20), (15, 16), -60, 1),
            (3, -6, "low", False, (-4, -3), (-1, 0), 139, -1)),
}


@attacks.hats.kept(96)
def axe_spin_picture(frame, px, left, tilt):
    # Three held silhouettes. Only the trail advances between them.
    key = 0 if frame < 9 else 1 if frame < 13 else 2
    x, lift, who, away, grip, other, angle, edge = AXE_SPIN_KEYS[tilt][key]
    out = pygame.Surface((16+2*SIDE, 16+ABOVE+BELOW), pygame.SRCALPHA)
    rear, front = out, out.copy()
    # A ribbon following the cutting edge, split by depth at each crossing.
    deg = (180, 180, 180, 180, 187, 202, 227, 261, 305, 360, 414, 461, 497, 525, 540, 540, 540, 540)[frame]
    tail = (180, 180, 180, 180, 180, 180, 180, 180, 181, 190, 208, 234, 265, 302, 351, 413, 481, 540)[frame]
    sweep = deg-tail
    ax, ay = spear_axis(tilt)
    for i in range(sweep*2):
        q = i/(sweep*2)
        b = math.radians(deg-(1-q)*sweep)
        u, v = math.cos(b), math.sin(b)
        width = 6*math.sin(q*math.pi*.85)**.7
        for j in range(round(width*2)+1):
            radius = 25-j*.5
            if tilt:
                xx = round(8+(radius+2)*u*ax-radius*.63*v*ay)
                yy = round(8+(radius+2)*u*ay+radius*.63*v*ax+j*.12)
                behind = yy < 8
            else:
                xx = round(6+(radius+6)*u)
                yy = round(8+radius*.43*v+j*.18)
                behind = v < 0
            layer = rear if behind else front
            if j < width*1.35:
                color = (156, 201, 240) if behind else (251, 253, 255)
            else:
                color = (116, 174, 220) if behind else (173, 218, 255)
            layer.set_at((SIDE+xx, ABOVE+yy), color)
    gear = wield.Pixels()
    wield.axehead(gear.back, *grip, angle, edge)
    for hx, hy in (grip, other):
        wield.grip(gear, hx-1, hy-1)
    colors = wield.look("Axe")[1]
    behind = tilt < 0 if tilt and key == 2 else away
    layer = rear if behind else front
    for points in (gear.back, gear.over):
        layer.blit(wield.layer(points, colors, SIDE, ABOVE, BELOW), (0, 0))
    body = leaning(who, away)
    out.blit(body, (SIDE-4+x-8, ABOVE+lift))
    out.blit(front, (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)

AXE_KEYS = {
    TILT: dict(axe_heave=(1, 5, 153, 1, "low", -5, 6), axe_chop=(17, 1, 42, 1, 3, 3, -4),
               axe_haul=(-3, 22, 232, -1, "low", -5, 6), axe_rip=(14, -6, 77, -1, 3, 3, -5),
               axe_land=(17, 6, 28, 1, "dip", 1, -2)),
    -TILT: dict(axe_heave=(10, -7, 78, 1, "low", -5, -6), axe_chop=(14, 22, -76, 1, 3, 3, 4),
                axe_haul=(-4, -3, 139, -1, "low", -5, -6), axe_rip=(20, 18, -33, -1, 3, 3, 5),
                axe_land=(17, 14, -35, 1, "dip", 1, 2))
}
for tilt, keys in reel_in.KEYS.items():
    AXE_KEYS[tilt].update(keys)


@attacks.hats.kept(96)
def axe_pose(name, tilt, px, left):
    if name in reel_in.BARE[tilt]:           # (the axe is in somebody)
        who, dx, dy, *hands = reel_in.BARE[tilt][name]
        out = pygame.Surface((16+2*SIDE, 16+ABOVE+BELOW), pygame.SRCALPHA)
        out.blit(leaning(who, tilt>0), (SIDE-4+dx, ABOVE+dy))
        gear = wield.Pixels()
        for hand in hands:
            wield.grip(gear, *hand)
        out.blit(wield.layer(gear.over, wield.look("Axe")[1], SIDE, ABOVE, BELOW), (0, 0))
        return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)
    x, y, deg, edge, who, dx, dy = AXE_KEYS[tilt][name]
    gear = wield.Pixels()
    wield.axehead(gear.back, x, y, deg, edge)
    u, v = spear_axis(deg)
    for dist in (0, 4):
        wield.grip(gear, round(x-dist*u)-1, round(y-dist*v)-1)
    colors = wield.look("Axe")[1]
    out = pygame.Surface((16+2*SIDE, 16+ABOVE+BELOW), pygame.SRCALPHA)
    behind = (tilt>0) != (name in ("axe_haul", "reel_rip"))
    blade = wield.layer(gear.back, colors, SIDE, ABOVE, BELOW)
    if behind: out.blit(blade, (0, 0))
    out.blit(leaning(who, tilt>0), (SIDE-4+dx, ABOVE+dy))
    if not behind: out.blit(blade, (0, 0))
    out.blit(wield.layer(gear.over, colors, SIDE, ABOVE, BELOW), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def axe_slash(name, tilt):
    if name == "axe_spin": return ()
    def tip(key):
        x, y, deg, edge, *_ = AXE_KEYS[tilt][key]
        u, v = spear_axis(deg)
        return x+14*u-4*v*edge, y+14*v+4*u*edge
    chop = name=="axe_chop"
    draw = attacks.trail(tip("axe_heave" if chop else "axe_haul"), tip(name), 1 if chop else -1, 7, (8, 8))
    return Effect(draw, .18, tilt>0),


# Rising Cleave starts where the sweep left the blade, low behind her.
def great_drag(p):
    attacks.greatblade(p.front, -1, 12, 187, 21)
    attacks.grip(p, -2, 11)
    attacks.grip(p, 1, 12)
    return "low", -10, 0


def great_lift(p):
    attacks.greatblade(p.back, 17, 2, 69, 24)
    attacks.grip(p, 16, 2)
    attacks.grip(p, 15, 5)
    return 3, 6, 0


def great_settle(p):
    attacks.greatblade(p.back, 16, 6, 56, 22)
    attacks.grip(p, 16, 5)
    attacks.grip(p, 14, 8)
    return 3, 5, 0


# One more blade position per swing, holding the body at its hit offset.
def sweep_sink(p):
    attacks.greatblade(p.front, -2, 12, 174, 23)
    attacks.grip(p, -3, 11)
    attacks.grip(p, 0, 12)
    return 3, 5, 0


def lift_catch(p):
    attacks.greatblade(p.back, 14, 0, 103, 23)
    attacks.grip(p, 13, 0)
    attacks.grip(p, 14, 3)
    return 3, 6, 0


def slam_sink(p):
    attacks.greatblade(p.front, 18, 13, -5, 22)
    attacks.grip(p, 17, 12)
    attacks.grip(p, 14, 13)
    return 3, 6, 0


GREAT_FOLLOW = {
    attacks.great_round: Step("settle", sweep_sink, .21),
    great_lift: Step("settle", lift_catch, .24),
    attacks.great_slam: Step("settle", slam_sink, .27),
}
LIFT_ARC = attacks.trail((-32, 15), (32, -20), -1, 11, (12, 9), slow=.085, fade=.14, quick=.08, flat=.19)
MIDDLE_HIT["Greatsword"] = attacks.Attack((
    Step("prepare", great_drag, .33),
    Step("hit", great_lift, .31, .07, (Effect(LIFT_ARC, .225),)),
    Step("recover", great_settle, .18)), far=36, freeze=.10, shake=(.55, 1.9))
attacks.IMPACTS["great_lift"] = attacks.Impact((68, 32, 2.3), earth=7, sparks=9, way=84, at=(5, 8), spread=31, dust=1.1)


# The real-time spear opens with the level thrust, then hooks up.
# One more press commits to all three strikes of the burst.
def spear_high(p):
    attacks.pike(p.back, 18, 7, 8, 15, 16)
    attacks.grip(p, 17, 6)
    attacks.grip(p, -1, 9)
    return 3, 6, 0


def spear_low(p):
    attacks.pike(p.back, 18, 10, -8, 16, 15)
    attacks.grip(p, 17, 9)
    attacks.grip(p, -1, 6)
    return 2, 6, 0


def spear_pull_low(p):
    attacks.pike(p.back, 14, 10, -8, 5, 25)
    attacks.grip(p, 13, 9)
    attacks.grip(p, -5, 6)
    return "dip", -2, 0


def spear_drive(p):
    attacks.pike(p.back, 19, 9, 0, 17, 15)
    attacks.grip(p, 18, 8)
    attacks.grip(p, 0, 8)
    return 4, 10, 0


# Hand, angle, shaft either side of the grip, body and displacement.
SPEAR_POSES = {
    TILT: {
        "spear_draw": (15, 5, 58, 4, 23, "low", (-2, 2)),
        "spear_stab": (15, 2, 65, 14, 13, 3, (4, -6)),
        "spear_under": (18, 9, 43, 16, 12, "dip", (2, -3)),
        "spear_hook": (13, -1, 87, 15, 13, 3, (3, -4)),
        "spear_haul": (14, 5, 65, 6, 22, "low", (-6, 8)),
        "spear_high": (14, 1, 72, 15, 13, 3, (3, -5)),
        "spear_pull_low": (16, 7, 50, 5, 22, "dip", (-2, 2)),
        "spear_low": (16, 5, 57, 15, 13, 2, (3, -5)),
        "spear_drive": (15, 1, 64, 17, 12, 4, (5, -7)),
        "spear_land": (16, 7, 43, 10, 18, "dip", (2, -2)),
        "impale_drive": (15, 1, 62, 27, 9, 4, (5, -7)),
        "impale_brace": (15, 0, 62, 26, 10, "low", (3, -3)),
        "impale_rip": (15, 7, 40, 8, 20, "low", (-4, 6)),
        "impale_rest": (18, 9, 98, 12, 11, "dip", (0, 0)),
    },
    -TILT: {
        "spear_draw": (14, 12, -55, 4, 23, "low", (-2, -2)),
        "spear_stab": (14, 14, -65, 14, 13, 3, (4, 6)),
        "spear_under": (11, 15, -81, 16, 12, "dip", (2, 3)),
        "spear_hook": (18, 10, -34, 15, 13, 3, (3, 4)),
        "spear_haul": (16, 12, -51, 6, 22, "low", (-6, -8)),
        "spear_high": (15, 12, -55, 15, 13, 3, (3, 5)),
        "spear_pull_low": (12, 14, -72, 5, 22, "dip", (-2, -2)),
        "spear_low": (13, 15, -71, 15, 13, 2, (3, 5)),
        "spear_drive": (14, 14, -65, 17, 12, 4, (5, 7)),
        "spear_land": (16, 12, -44, 10, 18, "dip", (2, 2)),
        "impale_drive": (14, 14, -62, 27, 9, 4, (5, 7)),
        "impale_brace": (14, 15, -62, 26, 10, "low", (3, 3)),
        "impale_rip": (16, 11, -34, 8, 20, "low", (-4, -6)),
        "impale_rest": (17, 10, 66, 12, 15, "dip", (0, 0)),
    },
}


def spear_axis(angle):
    return math.cos(math.radians(angle)), -math.sin(math.radians(angle))


# Impale: where the enemies are on the spear, their middles right on it. x, y (from
# her feet), then how far along the spear the first one is when alone, when there are
# several, and how far apart those are.
SKEWER = {0: (21, 1, 12, 7, 14), TILT: (10.5, -14, 16, 11, 11), -TILT: (10, 13, 15, 11, 12)}
BRACED = 3                                   # she sits back: that much further from her hand


def skewered(tilt, n, count):
    """For the nth of so many: how far along the spear, and where from her feet to theirs."""
    x, y, alone, first, apart = SKEWER[tilt]
    along = round(first+n*apart*(.85 if count > 2 else 1)) if count > 1 else alone      # (three: closer together)
    u, v = spear_axis(tilt and math.copysign(62, tilt))
    return along, (round(x+along*u), round(y+along*v))


@attacks.hats.kept(32)
def skewer(name, tilt, cut, px, left):
    """Up and down: the part of the spear on our side of somebody who is on it, cut
    pixels from her hand. (No hole: owner.)"""
    x, y, angle, front, back, _, _ = SPEAR_POSES[tilt][name]
    (u, v), held = spear_axis(angle), {}
    wield.pike(held, x, y, angle, front, back)
    held = {(i, j): key for (i, j), key in held.items()
            if (2 <= (i-x)*u+(j-y)*v <= cut if tilt > 0 else (i-x)*u+(j-y)*v >= cut)}
    out = wield.layer(held, wield.look("Spear")[1], SIDE, ABOVE, BELOW)
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def spear_pose(name, tilt, px, left):
    x, y, angle, front, back, who, _ = SPEAR_POSES[tilt][name]
    u, v = spear_axis(angle)
    held = wield.Pixels()
    wield.pike(held.back, x, y, angle, front, back)
    for k in (0, min(back-2, 12) if tilt > 0 else -4):
        wield.grip(held, round(x-.5-k*u), round(y-.5-k*v))
    if tilt < 0:
        for at, color in held.back.items():
            if at[1] >= 11:
                held.over.setdefault(at, color)
    colors = wield.look("Spear")[1]
    out = wield.layer(held.back, colors, SIDE, ABOVE, BELOW)
    out.blit(leaning(who, tilt > 0), (SIDE-4, ABOVE))
    out.blit(wield.layer(held.over, colors, SIDE, ABOVE, BELOW), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def spear_tip(name, tilt):
    x, y, angle, front, _, _, (dx, dy) = SPEAR_POSES[tilt][name]
    u, v = spear_axis(angle)
    return x+dx+u*(front+7), y+dy+v*(front+7)


def spear_slash(name, tilt=0):
    if name == "spear_hook":
        start, end = spear_tip("spear_under", tilt), spear_tip(name, tilt)
        center = (15, -5) if tilt > 0 else (15, 22)
        return Effect(attacks.trail(start, end, -1, 8, center), .18, tilt > 0),

    if tilt:
        x0, y0 = spear_tip(name, tilt)
        u, v = spear_axis(SPEAR_POSES[tilt][name][2])
        reach = 35 if name == "spear_drive" else 30
        x0, y0 = x0-.61*reach*u, y0-.61*reach*v
    else:
        x0, y0, angle, reach = {"spear_high": (24, 7, 8, 33), "spear_low": (24, 10, -8, 33),
                                "spear_drive": (27, 9, 0, 37)}[name]
        u, v = 1, -math.tan(math.radians(angle))
    drive = name == "spear_drive"
    sides = (-4, 4) if drive and tilt else (-4,) if name == "spear_high" else (4,)

    def draw(o, x, y, t, aim):
        head, tail = min(1, t/.055), max(0, (t-.038)/.105)
        for k in range(round(tail*96), round(head*96)+1):
            q = k/96
            i, j = x+x0+q*reach*u, y+y0+q*reach*v
            thick = (3 if drive else 2.2)*math.sin(math.pi*q**1.35)
            for n in range(-round(2*thick), round(2*thick)+1):
                color = attacks.WHITE if abs(n) < max(1, 2*thick-1.3) else attacks.BLUE
                o.set_at((round(i-n*v/2), round(j+n*u/2)), color)
            if .15 < q < .76:
                for side in sides:
                    o.set_at((round(i-side*v), round(j+side*u)), attacks.WHITE)
    return Effect(draw, .145),


attacks.IMPACTS.update(
    spear_high=attacks.Impact((8, 22, 1), earth=1, sparks=4, way=8, at=(7, 4), dust=.35, spread=18),
    spear_low=attacks.Impact((-8, 22, 1), earth=1, sparks=4, way=-8, at=(7, 12), dust=.35, spread=18),
    spear_drive=attacks.Impact((0, 39, 1.6), earth=5, sparks=12, way=0, at=(9, 9), dust=1.6, spread=22),
)
SPEAR_BURST = attacks.Attack((
    Step("prepare", attacks.spear_haul, .29),
    Step("hit", spear_high, .115, .035, spear_slash("spear_high")),
    Step("prepare", spear_pull_low, .085),
    Step("hit", spear_low, .115, .035, spear_slash("spear_low")),
    Step("prepare", attacks.spear_draw, .085),
    Step("hit", spear_drive, .26, .035, spear_slash("spear_drive")),
    Step("recover", attacks.spear_land, .17)), far=40)
SPEAR_CHAIN = (attacks.ATTACKS["Spear"], attacks.COMBOS["Spear"][0], SPEAR_BURST)


# Body, offset along aim, string pulled, bow distance from the torso.
BOW_POSES = {
    "bow_crouch": ("dip", 0, True, 9),
    "bow_snap": (2, 2, False, 9),
    "bow_aim": ("low", -2, True, 9),
    "bow_haul": ("low", -11, True, 9),
    "bow_loose": ("low", -2, False, 9),
    "bow_land": ("dip", 0, False, 8),
}


def bow_reload_steps():
    """Use the self-cast draw without the flourish or repeated pulls."""
    cast = poses.of("Bow", True).steps
    return tuple(attacks.replace(next(s for s in cast if s.pose is pose), what="settle")
                 for pose in (poses.bow_reach, poses.bow_nock, poses.bow_test, poses.bow_level))


def bow_draw_scale(reload_steps):
    """Share the 1.5x combo speedup between arrow draws and string pulls."""
    pair = attacks.string("Bow", 2)
    fixed = sum(attack.freeze + sum(s.long for s in steps if s.what != "prepare")
                for attack, steps in pair)
    draws = 2 * sum(s.long for s in reload_steps)
    pulls = sum(s.long for _, steps in pair for s in steps if s.what == "prepare")
    return ((fixed + draws + pulls) / 1.5 - fixed) / (draws + pulls)


BOW_RELOAD_BASE = bow_reload_steps()
BOW_DRAW_SCALE = bow_draw_scale(BOW_RELOAD_BASE)
BOW_RELOAD = tuple(attacks.replace(s, long=s.long * BOW_DRAW_SCALE) for s in BOW_RELOAD_BASE)


PULLS = {poses.bow_level: 0, poses.bow_third: 1.5, poses.bow_most: 3.5}     # aimed, the string pulled this far


def reload_angle(pose, angle):
    if pose in (poses.bow_reach, poses.bow_flourish):
        return round(angle*.7)
    if pose in PULLS:
        return angle
    return round(angle*.8)-15


@attacks.hats.kept(96)
def angled_reload(pose, tilt, px, left, angle, frame):
    up = tilt > 0
    reaching = pose is poses.bow_reach
    deg = reload_angle(pose, angle)
    u, v = spear_axis(deg)
    hand_x, hand_y = round(12+9*u), round(9+9*v)
    bow, case = wield.Pixels(), wield.Pixels()
    wield.quiver(case, 0 if up else -4, 8 if up else 5)
    if frame < 12:
        # The shaft passes over her head, then behind her on the far side.
        def lift(t):
            a = math.pi*t
            q = .5-.5*math.cos(a)
            x = 5.5-6.5*math.cos(a)+3*q
            y = 1+5*q-14*math.sin(a)
            return x, y
        t = frame/12
        x, y = lift(t)
        deg = round(angle*.7 + (reload_angle(poses.bow_nock, angle)-angle*.7)*t)
        u, v = spear_axis(deg)
        hand_x, hand_y = round(12+9*u), round(9+9*v)
        poses.bowat(bow.back, hand_x, hand_y, deg)
        wield.grip(bow, hand_x-1, hand_y-1)
        shaft = case.back if t < .55 else bow.back
        foreshorten = 1-.59*math.sin(math.pi*t)**2
        dx, dy = spear_axis(-72+(72+reload_angle(poses.bow_nock, angle))*t)
        for i in range(-4, 23):
            shaft[round(x+i*.5*foreshorten*dx), round(y+i*.5*foreshorten*dy)] = 'r' if i<0 else 'l' if i>=20 else 'h'
        wield.grip(bow, round(x)-1, round(y)-1)
        who = -2 if t<.4 else 1
    elif reaching:
        x = -1 if up else -3
        poses.dart(case.back, x, 1, -72)
        wield.grip(bow, x-1, -3)
        poses.bowat(bow.back, hand_x, hand_y, deg)
        wield.grip(bow, hand_x-1, hand_y-1)
        who = -2 if up else "back"
    elif pose is poses.bow_flourish:         # (the arrow itself is an effect, poses.whisk)
        poses.bowat(bow.back, hand_x, hand_y, deg)
        wield.grip(bow, hand_x-1, hand_y-1)
        wield.grip(bow, 7, -5)
        who = 0
    else:
        pull = 3.5 if pose is poses.bow_test else PULLS.get(pose, 0)
        poses.lowbow(bow, pull, deg, hand_x, hand_y)
        bow.back = {k: color for k, color in bow.back.items() if k[0] >= 0}
        who = 0 if pull else 1
    room = SIDE, ABOVE, BELOW
    colors = wield.look("Bow")[1]
    out = pygame.Surface((16+2*SIDE, 16+ABOVE+BELOW), pygame.SRCALPHA)
    body = leaning(who, up)
    gear = wield.layer(case.back, colors, *room)
    weapon = wield.layer(bow.back, colors, *room)
    out.blit(weapon if up else gear, (0, 0))
    out.blit(body, (SIDE-4, ABOVE))
    out.blit(gear if up else weapon, (0, 0))
    if 1 <= frame < 12:
        # Sample the trail along the same arc as the arrow.
        for i in range(81):
            progress = i/80
            q = t-(1-progress)*min(.72, t)
            a, b = lift(q)
            nx, ny = math.cos(math.pi*q), math.sin(math.pi*q)
            width = 5*math.sin(progress*math.pi*.85)**.8
            for j in range(round(width*2)+1):
                depth = j/2
                color = (254, 255, 255) if depth < width*.67 else (179, 211, 248)
                # Keep the leading pixel on the first overhead pose.
                edge = .25*progress if frame == 5 else 0
                x = SIDE + round(a + (depth-1)*nx + edge)
                y = ABOVE + round(b + (depth-1)*ny)
                out.set_at((x, y), color)
    out.blit(wield.layer(bow.over, colors, *room), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def angled_nock_fx(angle):
    u, v = spear_axis(reload_angle(poses.bow_nock, angle))
    end = (12+18*u, 9+18*v)
    start = (15, -4)
    return Effect(attacks.trail(start, end, 1, 5, (12, 9)), .18),



def bow_shift(name, tilt):
    u, v = spear_axis(tilt)
    step = BOW_POSES[name][1]
    return round(u*step), round(v*step)


def bow_angle(me, far, down):
    """Keep her stance, turning just the bow toward the target."""
    name = me.step.pose.__name__
    dx, dy = bow_shift(name, me.tilt) if name in BOW_POSES else (0, 0)
    deg = math.degrees(math.atan2(1 + dy - down, max(1, far-4-dx)))
    return me.tilt + max(-30, min(30, deg-me.tilt))


@attacks.hats.kept(96)
def bow_pose(name, tilt, px, left, angle):
    who, _, drawn, reach = BOW_POSES[name]
    u, v = spear_axis(angle)
    up = tilt > 0
    bow, case = wield.Pixels(), wield.Pixels()
    wield.quiver(case, 0 if up else -3, 8 if up else 6)

    def at(along, across=0):
        return round(12 + u*along - v*across), round(9 + v*along + u*across)

    ends = [at(reach-4, 6*side) for side in (-1, 1)]
    nock = at(reach-7 if drawn else reach-4)
    attacks.bowstring(bow.back, ends[0], nock, ends[1])
    for side in (-1, 1):
        for n in range(25):
            across = n/4
            along = reach - 4*(across/6)**2
            bow.back[at(along-1, side*across)] = "k"
            bow.back[at(along, side*across)] = "g" if 2 < across < 3 else "h"
    if drawn:
        for i in range(-7, 5):
            bow.back[at(reach+i)] = "l" if i >= 3 else "h"
    for hand in (at(reach), nock if drawn else ((14, 7) if up else (14, 12))):
        wield.grip(bow, hand[0]-1, hand[1]-1)
    colors = wield.look("Bow")[1]
    room = SIDE, ABOVE, BELOW
    out = wield.layer(case.back, colors, *room)
    if up:
        out.blit(wield.layer(bow.back, colors, *room), (0, 0))
    out.blit(leaning(who, up), (SIDE-4, ABOVE))
    if up:
        out.blit(wield.layer(case.back, colors, *room), (0, 0))
    else:
        out.blit(wield.layer(bow.back, colors, *room), (0, 0))
    out.blit(wield.layer(bow.over, colors, *room), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def bow_arrow(name, tilt, fly, power, hit, angle):
    u, v = spear_axis(angle)
    dx, dy = bow_shift(name, tilt)
    reach = BOW_POSES[name][3]
    launch = 12 + dx + reach*u, 9 + dy + reach*v

    def draw(o, x, y, t, aim):
        ax, ay = aim
        x0, y0 = launch
        angle = math.atan2(ay-y0, ax-x0)
        c, s = math.cos(angle), math.sin(angle)
        length = math.hypot(ax-x0, ay-y0)
        head = round(min(1, t/fly)*length)
        tail = -2 + round(max(0, (t-.05)/(fly+.05))*(length+2))

        def at(i, j=0):
            return round(x + x0 + i*c - j*s), round(y + y0 + i*s + j*c)

        if power > 1.5:                      # a much stronger one leaves a fat trail, pointed at its end
            for i in range(tail, head-3):
                n = 2.4*(i-tail)/max(1, head-3-tail)
                for j in range(-round(n), round(n)+1):
                    o.set_at(at(i, j), attacks.WHITE if abs(j) < max(1, n-.7) else attacks.BLUE)
        for i in range(tail, head):
            if i > head-9 or i % 3:
                o.set_at(at(i), attacks.WHITE if i > head-9 else attacks.BLUE)
        if t < fly:
            pygame.draw.line(o, attacks.WHITE, at(head-2, -1), at(head-2, 1), 2)
            o.set_at(at(head), attacks.WHITE)
        elif hit and t < fly+attacks.STUCK:
            burst = pygame.Surface((81, 81), pygame.SRCALPHA)
            attacks.struck(burst, 40, 40, t-fly, power, 0)
            rotated = pygame.transform.rotate(burst, -math.degrees(angle))
            o.blit(rotated, rotated.get_rect(center=(round(x+ax), round(y+ay))))
    return draw


# The blade's grip, angle, visible length, lean and displacement.
GREAT_POSES = {
    TILT: {
        "great_back": (-1, 12, 207, 24, "low", (-6, 7)),
        "great_round": (18, 11, -38, 22, 3, (3, -4)),
        "sweep_sink": (17, 13, -54, 21, 3, (3, -4)),
        "great_drag": (16, 12, -33, 22, "low", (-6, 7)),
        "great_lift": (-1, 2, 119, 24, 3, (3, -5)),
        "lift_catch": (-1, 3, 138, 24, 3, (3, -5)),
        "great_settle": (17, 6, 56, 21, "dip", (1, -2)),
        "great_haul": (-2, 10, 220, 23, "low", (-6, 7)),
        "great_slam": (16, 3, 61, 15, 3, (3, -5)),
        "slam_sink": (17, 5, 49, 14, 3, (3, -5)),
        "great_land": (16, 8, 40, 18, "dip", (1, -2)),
    },
    -TILT: {
        "great_back": (-1, 5, 144, 25, "low", (-6, -7)),
        "great_round": (-2, 5, 139, 24, 3, (3, 4)),
        "sweep_sink": (-2, 7, 157, 24, 3, (3, 4)),
        "great_drag": (-2, 12, 208, 24, "low", (-6, -7)),
        "great_lift": (17, 2, 69, 24, 3, (3, 5)),
        "lift_catch": (14, 0, 103, 23, 3, (3, 5)),
        "great_settle": (17, 6, 56, 21, "dip", (1, 2)),
        "great_haul": (-1, 4, 150, 23, "low", (-6, -7)),
        "great_slam": (16, 13, -62, 24, 3, (3, 5)),
        "slam_sink": (16, 14, -52, 23, 3, (3, 5)),
        "great_land": (16, 12, -40, 20, "dip", (1, 2)),
    },
}


def great_pose(name, tilt, px, left):
    x, y, angle, length, who, _ = GREAT_POSES[tilt][name]
    held = wield.Pixels()
    wield.greatblade(held.back, x, y, angle, length)
    turn = math.radians(angle)
    for d in (0, 3):
        wield.grip(held, round(x-.5-d*math.cos(turn)), round(y-.5+d*math.sin(turn)))
    colors = wield.look("Greatsword")[1]
    out = wield.layer(held.back, colors, SIDE, ABOVE, BELOW)
    out.blit(leaning(who, tilt > 0), (SIDE-4, ABOVE))
    out.blit(wield.layer(held.over, colors, SIDE, ABOVE, BELOW), (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def great_tip(name, tilt):
    x, y, angle, length, _, (dx, dy) = GREAT_POSES[tilt][name]
    turn = math.radians(angle)
    return x + dx + length*math.cos(turn), y + dy - length*math.sin(turn)


def great_orbit(front, start, end):
    """Split the low sweep where it crosses behind her."""
    def polar(x, y):
        return math.atan2((y-9)/.77, x-8), math.hypot(x-8, (y-9)/.77)

    first, r0 = polar(*start)
    last, r1 = polar(*end)
    turn = (last-first) % (2*math.pi)
    if turn < math.pi:
        turn += 2*math.pi

    def draw(o, x, y, t, aim):
        def spots(q, full):
            angle = first + q*turn
            c, s = math.cos(angle), math.sin(angle)
            if (s > 0) != front:
                return
            radius = r0 + (r1-r0)*q
            for k in range(round(32*full)+1):
                n = k/32
                reach = radius - 14*n
                yield n, (round(x+8+reach*c), round(y+9+reach*s*.77))
        for at, color in attacks.swath(t, spots, .08, .13, .1).items():
            o.set_at(at, color)
    return Effect(draw, .22, not front)


def great_path(points):
    """Catmull-Rom path through the blade tip positions."""
    def curve(q):
        z = min(len(points)-2, int(q*(len(points)-1)))
        u = q*(len(points)-1) - z
        group = [points[max(0, min(len(points)-1, z+i))] for i in (-1, 0, 1, 2)]

        def value(a, b, c, d):
            return b + .5*u*(c-a + u*(2*a-5*b+4*c-d + u*(3*(b-c)+d-a)))
        return tuple(value(*axis) for axis in zip(*group))
    return curve


def great_overhead(name, start, end):
    """Use ground depth for the width and elevation for the height of the trail."""
    x0, y0 = start
    x1, y1 = end
    curve = great_path({
        "great_round": [(x0, y0+4, 4), (-27, 12, 14), (-10, -2, 20), (16, -13, 11),
                        (34, -10, 7), (45, 8, 8), (x1, y1+5, 5)],
        "great_lift": [(x0, y0+4, 4), (39, 24, 11), (40, 7, 13), (29, -9, 12),
                       (12, -11, 19), (x1, y1+27, 27)],
        "great_slam": [(x0, y0+3, 3), (-14, 21, 20), (-10, 15, 34), (1, 6, 39),
                       (15, -3, 30), (23, -10, 19), (x1, y1+3, 3)],
    }[name])

    def draw(o, x, y, t, aim):
        def spots(q, full):
            i, ground, high = curve(q)
            j = ground-high
            x2, y2, h2 = curve(min(q+.002, 1))
            x1, y1, h1 = curve(max(0, q-.002))
            tx, ty = x2-x1, y2-h2-y1+h1
            length = math.hypot(tx, ty)
            nx, ny = -ty/length, tx/length
            if name == "great_lift":
                nx, ny = -nx, -ny
            width = (16 if name == "great_slam" else 12)*(1+(ground-5)*.019)
            if name == "great_slam":
                nx, ny = .63*nx+.37, .63*ny+.10
            for k in range(round(width*full*4)+1):
                v = k/4
                yield v/width, (round(x+i+nx*v), round(y+j+ny*v))

        pixels = attacks.swath(t, spots, .095, .13, .125, .54)
        for (i, j), color in pixels.items():
            if color == attacks.BLUE:
                for h in range(1, 4):
                    if (i, j+h) not in pixels:
                        o.set_at((i, j+h), (122, 178, 227) if h < 3 else (88, 137, 196))
        for at, color in pixels.items():
            o.set_at(at, color)
    return Effect(draw, .23, True),


def great_slash(name, tilt):
    before = {"great_round": "great_back", "great_lift": "great_drag", "great_slam": "great_haul"}
    start, end = great_tip(before[name], tilt), great_tip(name, tilt)
    if tilt > 0:
        return great_overhead(name, start, end)
    if name == "great_round":
        return tuple(great_orbit(front, start, end) for front in (False, True))
    lift = name == "great_lift"
    middle = [(8, 43), (35, 34), (31, 5)] if lift else [(-6, -29), (25, -19), (36, 7)]
    curve = great_path([start, *middle, end])
    width = 13 if lift else 16

    def draw(o, x, y, t, aim):
        def spots(q, full):
            i, j = curve(q)
            angle = math.atan2(j-8, i-8)
            c, s = math.cos(angle), math.sin(angle)
            for k in range(round(width*3*full)+1):
                yield k/(3*width), (round(x+i-k*c/3), round(y+j-k*s/3))
        for at, color in attacks.swath(t, spots, .08, .13, .085).items():
            o.set_at(at, color)
    return Effect(draw, .215),


# The hammer's blow between its upswing and the jump smash: the owner's combo
# goes up, across, down. The weight falls back over her shoulder, comes around
# her far side into them and drags on past them, to our side.
def hammer_wind(p):
    attacks.warhammer(p.back, 7, 8, 171, 8, 20)
    attacks.grip(p, -4, 9)
    attacks.grip(p, 14, 7)
    return "low", -11, 0


def hammer_side(p):
    attacks.warhammer(p.front, 17, 10, -11, 5, 19)
    attacks.grip(p, 17, 9)
    attacks.grip(p, 13, 10)
    return 3, 6, 0


def hammer_through(p):
    attacks.warhammer(p.front, 2, 12, 197, 5, 15)
    attacks.grip(p, 1, 11)
    attacks.grip(p, 5, 13)
    return 3, 6, 0


def broad(start, end, quick, fade):
    """A part of the wide, flat path of the hammer's head around her, in
    degrees: 0 is ahead, below 0 our side. As fat as the head is high."""
    def draw(o, x, y, t, aim):
        def spots(q, full):
            w = math.radians(start + (end-start)*q)
            c, s = math.cos(w), math.sin(w)
            for k in range(round(26*full)+1):
                n = k/26                     # (0 its edge, 1 the furthest in)
                yield n, (round(x + 12 + (31-11*n)*c), round(y + 9 - (11-7*n)*s))
        for at, color in attacks.swath(t, spots, quick, fade, quick).items():
            o.set_at(at, color)
    return draw


MIDDLE_HIT["Hammer"] = attacks.Attack((
    Step("prepare", hammer_wind, .34),
    Step("hit", hammer_side, .20, .06, (Effect(broad(172, -22, .06, .13), .2, True),)),
    Step("settle", hammer_through, .22, None, (Effect(broad(-22, -132, .05, .13), .19),)),
    Step("recover", attacks.hammer_land, .18)), far=31, freeze=.12, shake=(2.6, .5))
attacks.IMPACTS["hammer_side"] = attacks.Impact((-8, 26, 2.), earth=7, sparks=9, way=12, at=(5, 9), spread=32, dust=1.3)



# And its third hit: from where the blow left the hammer, low on our side, it
# goes all the way up. It pulls her off the ground and is overhead for the smash.
def hammer_hang(p):
    attacks.warhammer(p.front, 0, 12, 203, 5, 15)
    attacks.grip(p, -2, 12)
    attacks.grip(p, 2, 12)
    return "low", -9, 0


def hammer_hoist(p):
    attacks.warhammer(p.back, 19, 3, 62, 5, 17)
    attacks.grip(p, 18, 2)
    attacks.grip(p, 15, 5)
    return 3, 6, 4


def hammer_crest(p):
    attacks.warhammer(p.back, 14, -6, 104, 4, 16)
    attacks.grip(p, 13, -7)
    attacks.grip(p, 15, -4)
    return 2, 5, 8


HOIST = attacks.trail((-23, 17), (34, -14), -1, 13, (13, 6), slow=.09, fade=.14, quick=.08, flat=.36)
THIRD_HIT = {"Hammer": attacks.Attack((      # (only a combo of four has one)
    Step("prepare", hammer_hang, .30),
    Step("hit", hammer_hoist, .20, .06, (Effect(HOIST, .23),)),
    Step("settle", hammer_crest, .20),
    Step("recover", attacks.hammer_land, .18)), far=31, foe="hop", freeze=.14, shake=(.6, 2.6))}
attacks.IMPACTS["hammer_hoist"] = attacks.Impact((76, 30, 2.4), slam=.8, earth=9, sparks=9, way=84, at=(5, 7), spread=30, dust=1.3)


# Its recovery: one more position of the hammer on the way back from a swing, not
# after the damage. Her body is already in the next pose (the owner: no new
# poses here) and the weight comes after it. She can't walk or strike out of it.
def hammer_over(p):
    """From the upswing back over her head, before hammer_wind."""
    attacks.warhammer(p.back, 11, 0, 104, 4, 16)
    attacks.grip(p, 10, 0)
    attacks.grip(p, 13, 2)
    return "low", -11, 0


def hammer_trail(p):
    """From the blow it drags along the ground, before hammer_hang."""
    attacks.warhammer(p.front, 1, 12, 228, 5, 13)
    attacks.grip(p, -1, 12)
    attacks.grip(p, 3, 12)
    return "low", -9, 0


def hammer_tilt(p):
    """She is down again and it is still up there, before hammer_haul."""
    attacks.warhammer(p.back, 12, 0, 108, 4, 17)
    attacks.grip(p, 11, 0)
    attacks.grip(p, 14, 2)
    return "low", -12, 0


def hammer_raise(p):
    """Out of hammer_land, before she stands."""
    attacks.warhammer(p.back, 16, 10, 40, 4, 15)
    attacks.grip(p, 15, 9)
    attacks.grip(p, 2, 11)
    return "dip", 2, 0


HAMMER_LOAD = 1.2                            # longer windups; the hits still land as fast
HAMMER_BACK = {                              # the pose of a windup -> what comes before it in a combo
    hammer_wind: Step("return", hammer_over, .26),
    hammer_hang: Step("return", hammer_trail, .26),
    attacks.hammer_haul: Step("return", hammer_tilt, .26),
}
HAMMER_END = Step("return", attacks.hammer_land, .26), Step("recover", hammer_raise, .22)


# The hammer up and down, as with the twins below. Both hands are on the shaft,
# so a pose is: hand, angle of the hammer, body, offset from her feet, how high
# she is. What is overhead when she swings level stays overhead here.
HAMMERS = {
    TILT: {
        "hammer_drag": ((-1, 13), 218, "low", (-5, 8), 0),
        "hammer_lift": ((18, 6), 62, 3, (3, -4), 0),
        "hammer_over": ((4, -1), 142, "low", (-5, 8), 0),
        "hammer_wind": ((-2, 10), 214, "low", (-5, 8), 0),
        "hammer_side": ((17, 6), 34, 3, (3, -4), 0),
        "hammer_through": ((16, 13), 272, 3, (3, -4), 0),
        "hammer_trail": ((14, 14), 288, "low", (-4, 6), 0),
        "hammer_hang": ((6, 15), 254, "low", (-4, 6), 0),
        "hammer_hoist": ((17, 2), 92, 3, (3, -4), 4),
        "hammer_crest": ((13, -4), 104, 2, (2, -3), 8),
        "hammer_tilt": ((11, -1), 112, "low", (-6, 8), 0),
        "hammer_haul": ((2, 0), 168, "low", (-6, 8), 0),
        "hammer_crush": ((17, 5), 56, 3, (2, -3), 6),
        "hammer_land": ((17, 8), 56, "dip", (1, -1), 0),
        "hammer_raise": ((17, 8), 88, "dip", (1, -1), 0),
    },
    -TILT: {
        "hammer_drag": ((-1, 4), 134, "low", (-5, -8), 0),
        "hammer_lift": ((17, 12), -32, 3, (3, 4), 0),
        "hammer_over": ((15, 0), 52, "low", (-5, -8), 0),
        "hammer_wind": ((5, -1), 112, "low", (-5, -8), 0),
        "hammer_side": ((13, 14), -62, 3, (3, 4), 0),
        "hammer_through": ((0, 13), 212, 3, (3, 4), 0),
        "hammer_trail": ((-1, 12), 194, "low", (-4, -6), 0),
        "hammer_hang": ((-1, 10), 166, "low", (-4, -6), 0),
        "hammer_hoist": ((18, 6), 48, 3, (3, 4), 4),
        "hammer_crest": ((14, -4), 78, 2, (2, 3), 8),
        "hammer_tilt": ((12, -1), 86, "low", (-6, -8), 0),
        "hammer_haul": ((6, -1), 124, "low", (-6, -8), 0),
        "hammer_crush": ((14, 14), -60, 3, (2, 5), 3),
        "hammer_land": ((14, 14), -60, "dip", (2, 3), 0),
        "hammer_raise": ((16, 13), -22, "dip", (2, 3), 0),
    },
}
# Her second hand is further up the shaft here, or it would be on her face or hair.
HAMMER_CHOKED = {("hammer_drag", TILT), ("hammer_wind", TILT)} | {
    ("hammer_" + name, -TILT) for name in ("drag", "wind", "side", "crush", "land", "trail", "hang")}
HAMMER_ARCS = {                              # where each slash starts, which way round, how thick, its seconds
    "hammer_lift": ("hammer_drag", -1, 12, .2), "hammer_side": ("hammer_wind", 1, 11, .2),
    "hammer_through": ("hammer_side", 1, 9, .19), "hammer_hoist": ("hammer_hang", -1, 13, .23),
    "hammer_crush": ("hammer_haul", 1, 11, .18),
}


def hammer_head(name, tilt):
    (x, y), deg, _, (dx, dy), up = HAMMERS[tilt][name]
    return x + dx + 17*math.cos(math.radians(deg)), y + dy - up - 17*math.sin(math.radians(deg))


def hammer_slash(name, tilt):
    if name == "hammer_crush":
        (x, y), deg, _, (dx, dy), up = HAMMERS[tilt][name]
        end = x + dx + 14*math.cos(math.radians(deg)), y + dy - up - 14*math.sin(math.radians(deg)) - 6
        return Effect(overhead(hammer_head("hammer_haul", tilt), end, tilt, 24 if tilt > 0 else 11), .2),
    before, way, thick, long = HAMMER_ARCS[name]
    draw = attacks.trail(hammer_head(before, tilt), hammer_head(name, tilt), way, thick, (10, 9), slow=.08, fade=.13, quick=.07, flat=.74)
    return Effect(draw, long, tilt > 0 and name != "hammer_through"),


def hammer_pose(name, tilt, px, left):
    (x, y), deg, who, _, _ = HAMMERS[tilt][name]
    held, hands = wield.Pixels(), wield.Pixels()
    if name == "hammer_crush":
        wield.crushing(held.back, x, y, x + 14*math.cos(math.radians(deg)), y - 14*math.sin(math.radians(deg)), YAW[tilt])
    else:
        attacks.warhammer(held.back, x, y, deg, 5, 17)
    for u in 0, 5 if (name, tilt) in HAMMER_CHOKED else -4:      # (both always in sight)
        attacks.grip(hands, round(x - .5 + u*math.cos(math.radians(deg))), round(y - .5 - u*math.sin(math.radians(deg))))
    colors = wield.look("Hammer")[1]
    held, hands = (wield.layer(p, colors, SIDE, ABOVE, BELOW) for p in (held.back, hands.over))
    out = pygame.Surface(held.get_size(), pygame.SRCALPHA)
    her = pygame.Surface(held.get_size(), pygame.SRCALPHA)
    her.blit(leaning(who, tilt > 0), (SIDE-4, ABOVE))
    # what points away from us is behind her
    for one in (*((held, her) if math.sin(math.radians(deg)) > .1 else (her, held)), hands):
        out.blit(one, (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


# The jump smash up and down in 3D (the owner: only there, level it stays flat):
# the hammer is a solid block in that frame,
# and its slash goes over her head, from behind her down onto them. Both are
# worked out in space, u ahead, v to her right and h up, and then drawn as we
# see it: from above, at an angle.
YAW = {TILT: TILT, -TILT: -52}               # how the block is turned


def hammer_crush(p):
    pass


def overhead(start, end, tilt, high, wide=7):
    """A broad band over her head from start to end (from her picture's corner):
    a half circle that stands upright on the ground, along the way she strikes."""
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    right = abs(s), .5*c*(1 if tilt > 0 else -1)

    def draw(o, x, y, t, aim):
        def spots(q, full):
            up = math.sin(math.pi*q)**.8     # (0 at both ends, 1 over her)
            i = start[0] + (end[0]-start[0])*(1-math.cos(math.pi*q))/2
            j = start[1] + (end[1]-start[1])*q**(1.6 if tilt >= 0 else 2.4) - high*up
            broad = wide*(.75 + .6*up)       # closer to us up there
            for k in range(round(8*broad*full)+1):
                n = k/8/broad                # (0 its edge towards us, 1 the far one)
                v = 2*n*broad - broad*full
                yield n, (round(x + i + v*right[0]), round(y + j + v*right[1] + 2.2*n*up))
        for at, color in attacks.swath(t, spots, .07, .13, .07, .5).items():
            o.set_at(at, color)
    return draw


attacks.IMPACTS["hammer_crush"] = attacks.IMPACTS["hammer_smash"]

def twins_low(p):
    wield.thinblade(p.front, 18, 12, "down")
    wield.thinblade(p.front, 0, 14, "front")
    return "dip", -1, 0


# Both hands, lean and offset. The first blade stays low as the second rises.
TWINS = {
    0: {
        "twins_cross": ((15, 7, "down"), (15, 11, "up"), "low", (0, 0)),
        "twins_coil": ((4, -2, "up"), (16, 5, "up"), "low", (-3, 0)),
        "twins_down": ((18, 12, "down"), (-2, 11, "back"), 2, (3, 0)),
        "twins_low": ((18, 12, "down"), (0, 14, "front"), "dip", (-1, 0)),
        "twins_up": ((14, 14, "down"), (18, 2, "up"), 3, (4, 0)),
        "twins_land": ((16, 11, "down"), (-1, 10, "back"), "dip", (2, 0)),
        "twins_catch": ((15, 9, "up"), (20, 9, "leftup"), "low", (-2, 0)),
    },
    TILT: {
        "twins_cross": ((14, 2, "up"), (11, -1, "front"), "low", (0, 0)),
        "twins_coil": ((-3, 3, "up"), (9, -3, "up"), "low", (-3, 3)),
        "twins_down": ((19, 1, "front"), (14, 14, "down"), 2, (2, -3)),
        "twins_low": ((18, 0, "front"), (15, 14, "down"), "dip", (-1, 2)),
        "twins_up": ((18, 6, "front"), (6, -5, "up"), 3, (3, -4)),
        "twins_land": ((16, 11, "down"), (-1, 10, "back"), "dip", (1, -1)),
        "twins_catch": ((11, -2, "up"), (16, -2, "leftup"), "low", (-1, 2)),
    },
    -TILT: {
        "twins_cross": ((11, 15, "front"), (15, 12, "down"), "dip", (0, 0)),
        "twins_coil": ((17, 3, "up"), (16, 14, "down"), "low", (-3, -3)),
        "twins_down": ((10, 19, "down"), (-3, 8, "back"), 2, (2, 3)),
        "twins_low": ((10, 17, "down"), (-3, 10, "back"), "dip", (-1, -1)),
        "twins_up": ((5, 16, "back"), (19, 12, "front"), 3, (3, 4)),
        "twins_land": ((15, 11, "down"), (1, 11, "back"), "dip", (1, 1)),
        "twins_catch": ((12, 14, "down"), (17, 14, "back"), "low", (-1, -2)),
    },
}


def twin_tip(name, tilt, index):
    """The bright tip (2) of the active blade, including the lean."""
    pose = TWINS[tilt][name]
    x, y, way = pose[index]
    dx, dy, pattern = wield.THINBLADE[way]
    for j, row in enumerate(pattern):
        if "2" in row:
            return x + dx + row.index("2") + pose[3][0], y + dy + j + pose[3][1]


def twin_slash(name, tilt):
    index = int(name == "twins_up")
    start = twin_tip("twins_low" if index else "twins_coil", tilt, index)
    end = twin_tip(name, tilt, index)
    pivot = (9, 8) if tilt else (7, 8)
    draw = attacks.trail(start, end, -1 if index else 1, 4, pivot,
                         slow=.065/TWIN_SPEED, fade=.12/TWIN_SPEED, quick=.055/TWIN_SPEED)
    return Effect(draw, .185/TWIN_SPEED, True),


def twin_pose(name, tilt, px, left):
    first, second, who, _ = TWINS[tilt][name]
    pair = {}
    for x, y, way in (first, second):
        if way == "leftup":
            poses.leftup(pair, x, y)
        else:
            wield.thinblade(pair, x, y, way)
    blades = wield.layer(pair, wield.look("Dual Blades")[1], SIDE, ABOVE, BELOW)
    out = pygame.Surface(blades.get_size(), pygame.SRCALPHA)
    out.blit(leaning(who, tilt > 0), (SIDE-4, ABOVE))
    out.blit(blades, (0, 0))
    return pygame.transform.scale_by(pygame.transform.flip(out, left, False), px)


def tilted(name, tilt):
    """(hand, angle of the blade, her other hand, body, how far she is off her place)"""
    if (name, tilt) in PARRY_POSES:
        return PARRY_POSES[name, tilt]
    (x, y), deg, other, who, ahead = TILTED["Sword"][name]
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    i, j = x-MIDDLE[0], MIDDLE[1]-y
    hand = round(MIDDLE[0] + i*c - j*s), round(MIDDLE[1] - (i*s + j*c)*SQUAT)
    hand = BESIDE.get((name, tilt), hand)
    return hand, deg+tilt, other, who, (round(ahead*c), round(-ahead*s*SQUAT))


def point(name, tilt):
    """Where the point of the blade is in a pose."""
    (x, y), deg, _, _, (dx, dy) = tilted(name, tilt)
    return x+dx+BLADE*math.cos(math.radians(deg)), y+dy-BLADE*math.sin(math.radians(deg))


@attacks.hats.kept(None)
def leaning(who, up):
    """Her body, 28x16 as in attacks.body; up: from behind."""
    if not up:
        return attacks.body(who)
    s = pygame.image.load(os.path.join(attacks.HERE, "up.png")).convert_alpha()
    lean, drop = {"low": (-3, 1), "dip": (0, 2)}.get(who, (who, 0))
    out = pygame.Surface((28, 16), pygame.SRCALPHA)
    rows = [y for y in range(16) if y not in (6, 10)[:drop]]     # (a crouch leaves out some of her hair)
    for y, row in enumerate(rows, drop):
        out.blit(s, (4 + round(lean*(1 - max(0, y-3)/12)), y), (0, row, 16, 1))
    return out


@attacks.hats.kept(64)
def swing(name, weapon, tilt, px, left):
    """The picture of a tilted pose, without how far she is off her place."""
    if weapon == "Spear":
        return spear_pose(name, tilt, px, left)
    if weapon == "Greatsword":
        return great_pose(name, tilt, px, left)
    if weapon == "Dual Blades":
        return twin_pose(name, tilt, px, left)
    if weapon == "Hammer":
        return hammer_pose(name, tilt, px, left)
    hand, deg, other, who, _ = tilted(name, tilt)
    blade, free = wield.Pixels(), wield.Pixels()
    wield.longblade(blade.back, *hand, deg)
    wield.grip(blade, hand[0]-1, hand[1]-1)
    wield.grip(free, *other)
    colors, room = wield.look(weapon)[1], (SIDE, ABOVE, BELOW)
    held = wield.layer(blade.back, colors, *room)
    held.blit(wield.layer(blade.over, colors, *room), (0, 0))
    free = wield.layer(free.over, colors, *room)
    her = pygame.Surface(held.get_size(), pygame.SRCALPHA)
    her.blit(leaning(who, tilt > 0), (SIDE-4, ABOVE))
    out = pygame.Surface(held.get_size(), pygame.SRCALPHA)
    # what points away from us is behind her
    order = [held, her] if math.sin(math.radians(deg)) > .1 else [her, held]
    for one in [free, *order] if tilt > 0 else [*order, free]:
        out.blit(one, (0, 0))
    return pygame.transform.scale(pygame.transform.flip(out, left, False), (out.get_width()*px, out.get_height()*px))


# ---------------------------------------------------------------- whom a swing touches
def ribbon(tilt):
    """The way of the axe's spin (axe_spin_picture), once around her."""
    ax, ay = spear_axis(tilt)

    def draw(o, x, y, t, aim):
        def spots(q, full):
            b = math.radians(180+360*q)
            u, v = math.cos(b), math.sin(b)
            for j in range(round(12*full)+1):
                radius = 25-j*.5
                if tilt:
                    yield j/12, (round(x+8+(radius+2)*u*ax-radius*.63*v*ay), round(y+8+(radius+2)*u*ay+radius*.63*v*ax+j*.12))
                else:
                    yield j/12, (round(x+6+(radius+6)*u), round(y+8+radius*.43*v+j*.18))
        for at, color in attacks.swath(t, spots, .1, .1, .1).items():
            o.set_at(at, color)
    return Effect(draw, .27)


# ---------------------------------------------------------------- the parry
# She catches the blow on the blade, leaning back behind it, and everything
# stands still. A parry on its own does nothing but that: no damage to her, none
# to them, and she throws it off. What comes out of it is its `answer`.
def parry_catch(p):
    wield.longblade(p.front, 18, 11, 100)
    wield.grip(p, 17, 10)
    wield.grip(p, 13, 12)
    return "low", -2, 0


def parry_throw(p):
    wield.longblade(p.back, 19, 5, 40)
    wield.grip(p, 18, 4)
    wield.grip(p, -1, 10)
    return 3, 4, 0


GOLD, AMBER, CREAM = (255, 214, 92), (255, 150, 44), (255, 250, 220)


def ray(o, x, y, angle, long, wide, color):
    """A long thin diamond, pointed at both ends."""
    c, v = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
    pygame.draw.polygon(o, color, [(round(x+c*i-v*j), round(y+v*i+c*j)) for i, j in
                                   ((-long, 0), (0, wide), (long, 0), (0, -wide))])


# up and down: (hand, angle of the blade, her other hand, body, how far she is
# off her place), as tilted() gives it, and the middle of the blade in it
PARRY_POSES = {
    ("parry_catch", TILT): ((21, -1), 160, (15, 2), "low", (-1, 2)),
    ("parry_catch", -TILT): ((20, 13), 215, (6, 12), "low", (-1, -2)),
}
# where the blow is caught, from her picture's corner
CAUGHT = {"Sword": {0: (18, 3), TILT: (13, -2), -TILT: (13, 16)}, "Dual Blades": {0: (16, 7), TILT: (13, -2), -TILT: (14, 15)}}


# the rays of the star there: (angle, length, width); the crossed blades' goes on where they end
STARS = {"Sword": ((53, 6, 1), (143, 6, 1), (98, 15, 1.4), (8, 19, 1.5)),
         "Dual Blades": ((0, 6, 1), (90, 6, 1), (45, 16, 1.3), (135, 16, 1.3))}


def twins_catch(p):
    """Both blades crossed in front of her (drawn from TWINS)."""


@dataclass(frozen=True)
class Answer:
    """What follows a parry by itself: the final hit of her weapon's combo."""
    wind: float = .05                        # its windup, next to none
    stun: float = .9                         # seconds whoever it hits is dizzy


@dataclass(frozen=True)
class Parry:
    attack: attacks.Attack                   # the catch, then what she does if nothing follows
    answer: Answer = Answer()                # None: only the parry


def clash(o, x, y, t, weapon, tilt):
    """The flare of a parry, in real seconds: it goes on while everything else
    stands still. A small star on the blade, and a few sparks that fly once she
    throws the blow off."""
    x, y = x+CAUGHT[weapon][tilt][0], y+CAUGHT[weapon][tilt][1]
    out = PARRY_STOP+.1
    if t < out:                              # the star: open at once, then it closes
        k = min(1, .55+t/.05) * (1 if t < PARRY_STOP*.6 else (out-t)/(out-PARRY_STOP*.6))
        for grow, color in ((.8, GOLD), (0, CREAM)):
            for angle, long, wide in STARS[weapon]:
                ray(o, x, y, angle+(tilt if weapon == "Sword" else 0), (long+2*grow)*k, (wide+grow)*k, color)
        if weapon == "Sword":
            pygame.draw.circle(o, GOLD, (x, y), round(4*k))
            pygame.draw.circle(o, CREAM, (x, y), round(3*k))
    rng = random.Random(11)
    for i in range(11):                      # the sparks, mostly towards whoever it was
        a, v, long = math.radians(rng.uniform(-50, 130)+tilt), rng.uniform(60, 150), rng.uniform(.22, .5)
        u = t-PARRY_STOP*.7
        if 0 < u < long:
            at = lambda s: (x+v*math.cos(a)*s*(1-.5*s/long), y-v*math.sin(a)*s*(1-.5*s/long)+190*s*s)
            end = at(u)
            if end[1] < y+12:
                pygame.draw.line(o, (CREAM, GOLD, AMBER)[i % 3] if u < long*.7 else AMBER, at(max(0, u-.045)), end, 1)


CLASH = {(weapon, tilt): Effect(lambda o, x, y, t, aim, how=(weapon, tilt): clash(o, x, y, t, *how), .75) for weapon in CAUGHT for tilt in CAUGHT[weapon]}
PARRIES = {"Sword": Parry(attacks.Attack((
    Step("hit", parry_catch, .07),
    Step("settle", parry_throw, .2, None, (Effect(attacks.trail((15, -4), (34, -5), 1, 6, (12, 9), slow=.05, fade=.1, quick=.05), .15),)),
    Step("recover", attacks.sword_land, .14)), far=31)),
    "Dual Blades": Parry(attacks.Attack((
    Step("hit", twins_catch, .07),
    Step("settle", attacks.twins_down, .2),
    Step("recover", attacks.twins_land, .14)), far=21))}
KNEEL = {"Sword": attacks.sword_land, "Dual Blades": attacks.twins_land, "Greatsword": attacks.great_land,
         "Axe": attacks.axe_land, "Spear": attacks.spear_land, "Hammer": attacks.hammer_land,
         "Bow": attacks.bow_land, "Barehanded": attacks.punch_land}


CORNER = 80, 70                              # her picture's corner in a mask of trace()


def trace(fx, start=.5):
    """The part of a slash that hits, as a mask: everything it goes over from
    `start` of its way (0 to 1) to the end. That is its fat body at every spot,
    not what is there at one moment."""
    out, swath, used = pygame.mask.Mask((220, 180)), attacks.swath, []

    def whole(t, spots, *_, **__):
        used.append(1)
        return {at: attacks.WHITE for i in range(251)
                for q in (start+(1-start)*i/250,)
                for _, at in spots(q, min(1, 1.3*math.sin(math.pi*max(.04, min(.96, q))**1.2)))}

    def seen(t):
        o = pygame.Surface(out.get_size(), pygame.SRCALPHA)
        fx.draw(o, *CORNER, t, (60, 52))
        return pygame.mask.from_surface(o, 0)
    attacks.swath = whole
    try:
        shape = seen(fx.long*.3)
    finally:
        attacks.swath = swath
    if used:
        return shape
    before, all_of_it, steps = pygame.mask.Mask(out.get_size()), [], 36       # (no slash with a path, a thrust: what comes in its second half)
    for i in range(steps):
        before.draw(seen(fx.long*i/steps), (0, 0))
        all_of_it.append(before.copy())
    first = next(m for m in all_of_it if m.count() >= start*before.count())
    before.erase(first, (0, 0))
    return before


class Clest(Combatant):
    def __init__(self, a, b):
        super().__init__("clest", a, b)
        self.primary, self.secondary = CYCLE[:2]     # (loadout.restore) a fight starts with the primary, nothing else sets them apart
        self.weapon, self.wanted = self.primary, None        # the one in her hands, and the one she is about to take
        self.hp = self.shown_hp = HER_HP
        self.sp = self.shown_sp = HER_SP
        self.rolls = {}                      # whom this attack hit or missed, see Fight.hits()
        self.answers, self.stuns = None, 0.  # whom her answer to a parry goes for, and how long this attack stuns
        self.hit, self.down = -9., None      # when somebody last hurt her, and until when she kneels
        self.groaned = -99.                  # when she last groaned
        self.chain, self.nth, self.steps, self.n = None, 0, (), 0     # (nth: how far the combo is, from 0)
        self.blow = 0                        # which of her attacks it is, see combo()
        self.t = 0.                          # seconds into the step
        self.clock, self.frozen = 0., 0.     # the time of her attacks, which stands still in a freeze
        self.effects = []                    # [(Effect, when, aim)]
        self.landed = False
        self.skill = self.queued_skill = None
        self.asked = None                    # the skill she is about to start
        self.afterimage = None
        self.stuck = []                      # who is on her weapon
        self.barrier = blade_barrier.Barrier()
        self.boons = {}                      # boon -> start on the battle and animation clocks
        self.blood_price = blood_price.Enchantment()
        self.heart_until = 0.
        self.bloodbath = bloodbath.Bloodbath()
        self.phantom_until = 0.
        self.echoes = []
        self.basic_swing = False
        self.blood_swing = False
        self.skills = weapon_skills.DEFAULT_SKILLS.copy()
        self.opened = -9.                    # when her last opener ended
        self.slide, self.aim, self.prey = None, None, None
        self.tilt = self.heading = 0         # which way her attack goes, and the one she would do now: 0, 60 or -60
        self.away = False                    # she walks up: she is seen from behind
        self.touches = {}                    # what touch() found out
        self.bow_angle = self.draw_start = 0         # where the bow points, and where it did when she began to pull

    @property
    def step(self):
        return self.steps[self.n] if self.chain else None

    def move(self, dt, right, down, room, others=(), speed=WALK, solids=()):
        """Walker.move, but she is at full speed and stands still much sooner."""
        a, b = right + down, down - right
        far = math.hypot(a, b)
        if far:
            self.facing = a/far, b/far
            a, b = a/far*speed, b/far*speed
        if right:
            self.left = right < 0
        a, b = a-self.va, b-self.vb
        k = min(1, (START if far else STOP)*dt/max(.001, math.hypot(a, b)))
        self.va, self.vb = self.va + a*k, self.vb + b*k
        gone = self.push(dt, room, solids, others)
        self.walked = self.walked + gone*SPEED/WALK if self.moving else 0.      # (longer steps, not more of them)
        return gone

    def tilts(self):
        return self.weapon in TILTED or self.weapon in ("Dual Blades", "Hammer", "Greatsword", "Spear", "Bow", "Axe", "Barehanded")

    def cast_pose(self):
        """What draws her during a self-cast, if that isn't the pose of its step."""
        return self.skill.cast_pose if self.skill and (self.tilt or self.skill.level) else None

    def spacing(self, tilt):
        """Distance to the target at the end of a lunge, in art pixels."""
        if self.weapon == "Barehanded":
            return 22 if tilt else 30
        if self.weapon == "Axe":
            return 27 if tilt else 33
        if self.weapon == "Spear":
            return 33 if tilt else 40
        if self.weapon == "Dual Blades":
            return 18 if tilt else 21
        if self.weapon == "Greatsword":
            return 30 if tilt else 36
        return FAR if tilt else NEAR

    def reach(self):
        """From how far she goes for somebody, in art pixels."""
        far = self.weapon == "Bow" or weapon_skills.HARPOON in (self.skill, self.queued_skill, self.asked)
        return SHOT if far else SEEK

    def touch(self, step=None, tilt=None):
        """Mask for the current attack or a delayed Greatsword swing."""
        if step is None:
            step, tilt, weapon = self.step, self.tilt, self.weapon
        else:
            weapon = "Greatsword"
        key = weapon, step.pose.__name__, tilt
        if key not in self.touches:
            parts = [(fx, .5) for fx in step.fx]
            if step.pose is axe_spin:
                parts = [(ribbon(self.tilt), .5)]
            elif step.pose is hammer_side:   # (one swing in two steps)
                parts = [(fx, .78) for fx in step.fx] + [(fx, 0) for fx in self.steps[self.n+1].fx]
            self.touches[key] = pygame.mask.Mask((220, 180))
            for fx, start in parts:
                self.touches[key].draw(trace(fx, start), (0, 0))
        return self.touches[key]

    def combo(self):
        """Her combo in order: the opener (0), the heavy hit (1) and what is in
        between (2, and 3 if there are two). The heavy one ends it, but up and
        down the owner wants the last two the other way round."""
        if self.weapon == "Spear":
            return 0, 1, 2
        if self.weapon == "Barehanded":
            return 2, 1, 0  # Hook, straight, uppercut.
        if self.weapon in ("Greatsword", "Axe"):
            return 0, 2, 1
        if self.weapon in THIRD_HIT:
            return 0, 2, 3, 1
        return (0, 1) if self.weapon not in MIDDLE_HIT else (0, 1, 2) if self.tilt else (0, 2, 1)

    def after(self, nth):
        """What comes next in the combo; 0: it starts again."""
        return (nth+1) % len(self.combo())

    def openings(self, move):
        """The steps of one of the attacks in combo()."""
        if self.weapon == "Spear":
            attack = SPEAR_CHAIN[move]
            return attack, attack.steps
        if move == 2:
            return MIDDLE_HIT[self.weapon], MIDDLE_HIT[self.weapon].steps
        if move == 3:
            return THIRD_HIT[self.weapon], THIRD_HIT[self.weapon].steps
        attack, steps = attacks.string(self.weapon, 2)[move]
        if move == 0:
            steps = attack.steps             # (with the recovery, in case nothing follows)
            if steps[0].what != "prepare" and attack.ready:      # (she winds up on her hop in battle)
                steps = (attacks.replace(attack.ready, long=.1),) + steps
        if self.weapon == "Dual Blades":
            # Both normal attacks and weapon skills use the same alternating hands.
            load = twins_low if steps[1].pose is attacks.twins_up else attacks.twins_coil
            steps = (attacks.replace(steps[0], pose=load, long=TWIN_LOAD), *steps[1:])
            steps = tuple(attacks.replace(s, long=s.long/TWIN_SPEED,
                                          land=None if s.land is None else s.land/TWIN_SPEED)
                          for s in steps)
        return attack, steps


class Fight:
    def __init__(self, size=(1280, 760), full=False, controls=None):
        """controls: how it is played and what is on the screen besides the fight,
        window/pc_controls.py (the default) or window/touch_controls.py."""
        self.controls, self.cycle = controls or pc_controls.Keyboard(), CYCLE
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("Clest & Pine: real-time combat prototype")
        self.size, self.full = size, full    # (size: of the window, when it isn't the full screen)
        self.display = self.open()
        sound.init()
        self.sounds()
        self.rng = random.Random()
        self.now, self.held, self.steer = 0., (0, 0), (0, 0)
        self.view = 0, 0, 1                  # where the last picture had the meadow's far corner, and how big its pixels were
        self.clest = Clest(TILES/2-1, TILES/2+1)
        self.most_hp, self.most_sp = HER_HP, HER_SP
        self.denied = -9.                    # when a skill was last refused for want of SP, in her own time
        self.mark_start = 0.
        self.skill_keys, self.universal_keys = self.controls.SKILL_KEYS, self.controls.UNIVERSAL_KEYS
        loadout.restore(self, CYCLE)
        self.venom_until = 0.
        self.edit_weapon, self.edit_slot = None, 0
        self.crit_band = None
        self.crit_shake = None
        self.barrier_catch = False
        self.cross_trails = None
        self.volley = self.rain = None
        self.fissure = None
        self.pulses = []
        self.ricochet = None
        self.pending_slam = None
        self.slam_wave = None
        self.drive = self.skid = None
        self.blood_waves = []
        self.wake = None                     # what her circle left on the ground (aftermath)
        self.skill_ready_at = {}
        self.muds = []
        self.wave, self.best = 0, 0          # which one it is, and the furthest she got
        self.coming = []                     # who of it isn't here yet, by name
        self.break_at = 1.                   # when the next wave starts; None: one is going on
        self.next_at = self.called = 0.      # when the next enemy may appear, and when this wave began
        self.petals = []                     # in the air
        self.melee_unlocked = False
        self.target = None                   # the one she goes for, with the red circle
        self.seeking = None                  # (target, combo index, skill), before any windup or cooldown
        self.auto_target = None              # only a basic attack press can arm this lock
        self.leaning = [(0, 0), 0.]          # which way the arrows are held, and for how long
        self.dirt, self.flashes, self.pops, self.shake = Dirt(), [], [], None
        self.always = False                  # whether she parries everything (for testing, P)
        self.turn = 0.                       # when the next mud sprite may start an attack
        self.hitstop, self.clock = 0., 0.    # how long everything stands still, and a clock that goes on then
        self.own = 0.                        # her time: it goes on while the world stands still for a buff
        self.dim = 0.                        # how dark everything but her is then, 0 to 1
        self.jolt = None                     # the shake of a parry, on that clock
        self.flare = None                    # and its light: (when, x, y, to the left, whom she parried, (weapon, tilt))
        self.bright = None                   # (see draw_hurt)
        ground, _ = homeware.yard(["L"*TILES]*TILES)             # the Lotus's own ground
        self.origin = ground.origin
        self.ground = pygame.Surface(ground.p.s.get_size())
        calm = ground.p.s.copy()
        calm.fill((178, 178, 192), special_flags=pygame.BLEND_RGB_MULT)     # (calmer than what happens on it)
        self.ground.fill(PAPER)
        self.ground.blit(calm, (0, 0))
        self.pictures = {kind: pygame.image.load(os.path.join(HERE, "images", "portraits", kind.PICTURE+".png")).convert_alpha()
                         for kind in KINDS.values() if kind is not Mud}
        self.pictures[Mud] = self.muddy()
        self.fonts, self.scaled, self.camera = {}, None, None
        self.painter = None

    @staticmethod
    def sounds():
        """The battles' own (testcontent/battleview.py), without loading the game."""
        t, mix, after = sound.tone, sound.mix, sound.after
        # Fast impact transient over a low, falling fundamental and its octave.
        sound.PRESETS.setdefault("groundSlamBass", lambda: mix(
            t(185, 58, 62, "tri", .33, 1), t(94, 42, 360, "sine", .65, 2),
            t(188, 84, 245, "sine", .23, 2)))
        sound.preload("groundSlamBass", "crash", "faultRumble", "faultEruption")
        sound.preload(*(("preciseHit", 50*i) for i in range(1, weapon_skills.RICOCHET.hits)))
        sound.PRESETS.setdefault("whoosh", lambda: mix(t(0, ms=90, wave="noise", volume=.12), t(300, 1400, ms=90, wave="saw", volume=.06)))
        sound.PRESETS.setdefault("crit", lambda: mix(t(0, ms=200, wave="noise", volume=.45), t(220, 70, ms=220, volume=.45),
                                                        after(15, t(1320, 660, ms=90, volume=.2))))
        sound.PRESETS.setdefault("parry", lambda: mix(t(0, ms=45, wave="noise", volume=.35), sound.bell(1870, 420, .2),
                                                         sound.bell(2830, 300, .14), sound.bell(4210, 170, .08)))

    @staticmethod
    def muddy():
        """The Muddle Sprite, made of mud."""
        s = pygame.image.load(os.path.join(HERE, "images", "portraits", "poisonMuck.png")).convert_alpha()
        for x in range(16):
            for y in range(16):
                r, g, b, a = s.get_at((x, y))
                if a and g > r and g > b:    # its green, not its antlers
                    k = g/200
                    s.set_at((x, y), (min(255, round(178*k+20*k*k)), min(255, round(122*k+24*k*k)), min(255, round(80*k+20*k*k)), a))
        return s

    # ------------------------------------------------------------ what happens
    def alive(self):
        return [m for m in self.muds if m.died is None and self.now-m.born > .25]

    def ahead(self, mud, left=None):
        """How far in front of her it is, and how far below, in art pixels."""
        (x, y), (x1, y1) = spot(self.clest), spot(mud)
        return (x1-x)*(-1 if (self.clest.left if left is None else left) else 1), y1-y

    def find(self, attack):
        """Whom she goes for: the closest one she can get at, before her if there is one."""
        def reach(mud, left):
            far, down = self.ahead(mud, left)
            if attack.ranged:
                return -4 <= far <= SHOT and abs(down) <= 10 + far*.45
            return -6 <= far <= attack.far+LUNGE and abs(down) <= DEPTH+SIDESTEP
        for left in (self.clest.left, not self.clest.left):
            found = [m for m in self.alive() if reach(m, left)]
            if found:
                return min(found, key=lambda m: math.hypot(*self.ahead(m, left))), left
        return None, self.clest.left

    def has_lock(self):
        buffer = HOLD if self.clest.weapon == "Bow" else HOLD * MELEE_LOCK_SCALE
        return self.target in self.alive() and math.hypot(*self.ahead(self.target)) <= self.clest.reach()+buffer+1e-9

    def in_shot_range(self, mud):
        return mud in self.alive() and math.hypot(*self.ahead(mud)) <= SHOT+1e-9

    def unlock_melee(self):
        me = self.clest
        if me.weapon == "Bow":
            return
        self.melee_unlocked = True
        self.target = self.auto_target = self.seeking = None
        if me.queued_skill and not me.queued_skill.cast_pose:
            me.queued_skill = None

    def pick(self, x, y):
        """A tap on the screen: whoever stands there becomes her target, if she can reach them."""
        x0, y0, px = self.view
        x, y = (x-x0)/px, (y-y0)/px
        far = lambda mud: math.hypot(spot(mud)[0]-x, spot(mud)[1]-8-y)
        mud = min(self.alive(), key=far, default=None)
        if mud is None or far(mud) > 18 or math.hypot(*self.ahead(mud)) > self.clest.reach():
            return
        self.melee_unlocked = False
        if self.auto_target:                 # (she goes on with this one)
            self.auto_target = mud
        self.target, self.seeking = mud, None

    def lock(self, dt=0.):
        """Keep the current lock farther out than a new one can be acquired."""
        if self.melee_unlocked and self.clest.weapon != "Bow":
            return
        reach = self.clest.reach()+1e-9    # tolerate projection rounding at the boundary
        alive = self.alive()
        far = lambda mud: math.hypot(*self.ahead(mud))
        if not self.has_lock():
            self.target = min((m for m in alive if far(m) <= reach), key=far, default=None)
        right, down = self.held
        if self.held != self.leaning[0]:
            self.leaning = [self.held, 0.]
        if not self.target or not (right or down):
            return
        self.leaning[1] += dt
        if self.leaning[1] < TURN:
            return
        way = math.atan2(down, 2*right)      # (as she walks on the tilted ground)

        def off(mud):
            u, v = self.ahead(mud, False)
            return abs((math.degrees(math.atan2(v, u)-way)+180) % 360 - 180)
        there = [m for m in alive if m is not self.target and far(m) <= reach and off(m) <= 45 and off(m) < off(self.target)-20]
        if there:
            self.target = min(there, key=lambda m: far(m)*(1+off(m)/45))
            self.leaning[1] = 0.

    def aim(self):
        """(Whom she goes for, whether to the left, tilt). Without a target it
        is the way the arrows point, or the way she looks."""
        me, (right, down) = self.clest, self.held
        if self.target:
            far, low = self.ahead(self.target, False)
            left = me.left if abs(far) < 3 else far < 0
            steep = math.degrees(math.atan2(-low, abs(far)))
            # (while she shoots, a bit more to turn than to stay, or she would flicker)
            edge = TILT/2 + (0 if not me.chain else -4 if me.tilt else 4)
            return self.target, left, 0 if abs(steep) < edge else math.copysign(TILT, steep)
        if me.chain and (right or down):
            me.heading = -TILT*down
        return None, right < 0 if right else me.left, me.heading

    def shoot(self, dt, right, down):
        """With the bow she walks while she aims, and keeps turning to her target."""
        me = self.clest
        if me.frozen > 0:
            return
        left = me.left
        me.move(dt, *self.steer, ROOM, speed=WALK*AIM_WALK, solids=[m.solid for m in self.alive()])
        me.left = left                       # (she looks where she aims, not where she walks)
        if me.step.what in ("prepare", "settle") and self.target and (me.prey is self.target or self.charging() and me.prey not in self.alive()):
            me.prey, me.left, me.tilt = self.aim()
            me.heading, me.away = me.tilt, me.tilt > 0

    def cast_universal(self, slot):
        skills = self.clest.skills.get(weapon_skills.UNIVERSAL, ())
        skill = skills[slot] if slot < len(skills) else None
        if not skill or self.clest.down is not None or self.cooldown_left(skill) or not self.affords(skill):
            return
        if skill is weapon_skills.VENOM:
            self.venom_until = self.now + skill.duration
            self.skill_ready_at[skill.name] = self.now + skill.cooldown
            self.clest.sp -= skill.sp
            sound.play("instantBuff")

    def apply_venom(self, mud, damage):
        if damage > 0 and mud.died is None and self.now < self.venom_until:
            mud.add_poison(self.now)

    def cast_weapon_skill(self, slot=0):
        """Cast the skill assigned to this weapon slot."""
        skill = next(iter(self.clest.skills.get(self.clest.weapon, ())[slot:]), None)
        if skill and not self.cooldown_left(skill) and self.affords(skill):
            self.attack(skill)

    def affords(self, skill):
        """Whether she has the SP for it. If not, the bar says so."""
        if self.clest.sp >= skill.sp:
            return True
        self.denied = self.own
        sound.play("error")
        return False

    def charging(self):
        """Whether she draws for Hunter's Mark. One press starts it, and nothing but
        damage stops it."""
        me = self.clest
        return me.skill is weapon_skills.HUNTERS_MARK and bool(me.chain) and all(s.land is None for s in me.steps[:me.n+1])

    def cancel_mark(self):
        if self.charging():
            self.clest.effects.clear()
            self.stop()

    def accurate(self, mud, weapon=None):
        """One roll of whether she hits somebody."""
        chance = max(SUREST, min(100, weapons.WEAPONS[weapon or self.clest.weapon].acc-mud.EVA))/100
        return self.now < mud.marked_until or self.rng.random() < chance

    def missed(self, mud, way=0):
        self.damage_number(*spot(mud), way, False, "MISS", False, "#9696a0")
        sound.play("whoosh", .5)

    def hits(self, mud):
        """The same, for a swing of hers that touches somebody. What holds on to them
        after its first hit is rolled just once, for all of its hits."""
        me = self.clest
        if me.stuns or mud in self.sure:     # (her answer to a parry never misses)
            return True
        once = me.skill and (me.skill.pin or me.skill in (weapon_skills.HARPOON, weapon_skills.HOIST, weapon_skills.REEL_IN,
                                                          weapon_skills.EVISCERATE))
        if once and mud in me.rolls:
            return me.rolls[mud]
        me.rolls[mud] = self.accurate(mud)
        if not me.rolls[mud]:
            self.missed(mud, -1 if me.left else 1)
        return me.rolls[mud]

    def cooldown_left(self, skill):
        return max(0., self.skill_ready_at.get(skill.name, 0.) - self.now)

    def attack(self, skill=None):
        me = self.clest
        if me.wanted or me.down is not None:
            return
        if not (skill and skill.cast_pose):
            self.melee_unlocked = False
        me.asked = skill
        self.lock()
        me.asked = None
        if self.target is None and not (skill and skill.cast_pose):
            self.seeking = self.auto_target = None
            return
        if skill is None:
            if self.auto_target is self.target and (me.chain or self.seeking):
                return
            self.auto_target = self.target
            # A basic press never overwrites a pending skill.
            if me.chain or (self.seeking and self.seeking[0] is self.target):
                return
        if me.chain:
            if self.interrupt_recovery(skill):
                return
            me.queued_skill = skill
        else:
            nth = me.after(me.nth) if not skill and self.now-me.opened < AGAIN else 0
            self.begin(nth, skill=skill)

    def boon(self):
        """What a self-cast left on her, as long as it lasts."""
        me = self.clest
        # The stronger guard takes precedence until it ends. Riposte keeps ticking.
        return max((b for b, (start, _) in me.boons.items() if self.now < start+b.long),
                   key=lambda b: (b.guaranteed, b.parry), default=None)

    def parry_chance(self, weapon):
        if weapon not in PARRIES or self.always:
            return float(weapon in PARRIES)
        boon = self.boon()
        if boon and boon.guaranteed:
            return 1.
        return min(1, PARRY + (boon.parry if boon else 0))

    def barrier_ready(self):
        me = self.clest
        return bool(me.barrier.blades) and self.parry_chance(me.weapon) < 1

    def catch_direction(self, mud):
        far, low = self.ahead(mud, False)
        angle = math.degrees(math.atan2(-low, max(.01, abs(far))))
        return far < 0, 0 if abs(angle) < TILT/2 else math.copysign(TILT, angle)

    def struck(self, mud):
        """A sprite's leap or a petal reaches her: she parries it, or it hurts."""
        me = self.clest
        who = mud.mud if isinstance(mud, Petal) else mud
        boon = self.boon()
        accuracy = who.ACCURACY * (1-blindside.MISS if self.now < who.blind_until else 1.)
        if accuracy < 1. and self.rng.random() >= accuracy:
            self.damage_number(*spot(me), 0, False, "MISS", False)
            return
        if self.charging() and (self.barrier_ready() or boon and boon.guaranteed and me.weapon in PARRIES):
            self.shielded(mud)
            return
        if self.barrier_ready():
            self.parry(mud, barrier=True)
            return
        if (not me.skill or (boon and boon.guaranteed) or self.always) and self.rng.random() < self.parry_chance(me.weapon):
            self.parry(mud)
            return
        if who is mud and not mud.HEAVY:
            mud.bounce_back(self.now, me)
        damage = self.rng.randint(*who.DAMAGE)
        me.hp, me.hit = max(0, me.hp-damage), self.now
        if damage > 0:
            self.cancel_mark()
        x, y = spot(me)
        self.damage_number(x, y, 0, False, damage, False, "red")
        sound.play(who.SOUND)
        low, chance, rest = GROAN
        if me.hp < HER_HP*low and self.now >= me.groaned+rest and self.rng.random() < chance:
            me.groaned = self.now
            sound.play("clestHurt")
        if me.hp:
            return
        # She kneels in the last pose of her weapon until she has her breath back.
        me.down, self.auto_target = self.now+DOWN, None
        self.pose_over(attacks.Attack((Step("hit", KNEEL[me.weapon], DOWN*RATE),)))
        me.nth = len(me.combo())-1

    def shielded(self, mud):
        """A parry that leaves her in her pose: only damage stops the draw of Hunter's Mark."""
        me = self.clest
        if self.barrier_ready():
            me.barrier.block(self.own, self.clock, mud, *self.catch_direction(mud), PARRY_STOP)
        if isinstance(mud, Petal):
            mud.back = True
            mud.fly(me, mud.mud, self.now)
            self.petals.append(mud)
        elif not mud.HEAVY:
            mud.bounce_back(self.now, me)
        sound.play("parry")

    def pose_over(self, attack, tilt=0):
        """Drops whatever she is doing for something that hits nobody."""
        me = self.clest
        self.seeking = None
        me.blood_swing = False
        me.skill = me.queued_skill = me.slide = me.aim = me.prey = None
        me.chain, me.steps, me.effects, me.frozen = attack, attack.steps, [], 0.
        me.answers, me.stuns = None, 0.
        me.tilt = me.heading = me.bow_angle = tilt
        me.away, me.va, me.vb = tilt > 0, 0., 0.
        self.enter(0)

    def parry(self, mud, barrier=False):
        """Everything stands still, and that is all a parry does. Then comes
        its answer (Parry.answer). Without one she goes on with the hit of her
        combo that it interrupted."""
        me = self.clest
        weapon = "Sword" if barrier else me.weapon
        parry = PARRIES[weapon]
        left, tilt = self.catch_direction(mud)
        self.barrier_catch = barrier
        if barrier:
            me.barrier.block(self.own, self.clock, mud, left, tilt, PARRY_STOP)
            me.afterimage = None
        last = len(me.combo())-1
        skill = me.queued_skill
        if not me.chain or me.chain is parry.attack:
            goes_on = me.nth if me.chain or self.now-me.opened < AGAIN else last
        elif any(s.land is not None for s in me.steps[:me.n]) or me.landed:
            goes_on = me.nth
        else:                                # (that hit never came, so it is the next one again)
            goes_on, me.blow = (me.nth or last+1)-1, None
        me.left = left
        self.pose_over(parry.attack, tilt)
        if tilt:                             # (the slash of the throw is a level one)
            me.steps = tuple(attacks.replace(step, fx=()) for step in me.steps)
        me.nth, me.queued_skill = goes_on, skill
        petal = isinstance(mud, Petal)       # (whoever threw it is too far away for her answer: the petal is the answer)
        me.answers = mud if parry.answer and not petal else None
        if petal:
            mud.back = True
            mud.fly(me, mud.mud, self.now)
            self.petals.append(mud)
        self.hitstop = PARRY_STOP
        self.jolt = attacks.Shake((2.6, 1), self.clock, PARRY_STOP*RATE, RATE)
        x, y = spot(me)
        self.flashes, self.flare = [], (self.clock, x, y, left, mud, (weapon, tilt))
        way = -1 if left else 1
        x1, y1 = (x+way*14, y) if petal else spot(mud)
        self.dirt.throw(self.now, (x+x1)/2, round((y+y1)/2), attacks.Impact(earth=4, way=40, dust=1.6), left, (x-way*5, round(y)), 1.)
        sound.play("parry")
        sound.play("hit", .7)

    def thud(self, mud):
        """A heavy one has come down."""
        x, y = spot(mud)
        self.dirt.throw(self.now, x, round(y), attacks.Impact(slam=.8, earth=5, way=90, spread=80), mud.left)
        self.shake = attacks.Shake((0, 1.6), self.now, .2, RATE)

    def petal_hits(self):
        """The petals that arrive now, at her or back where they came from."""
        for petal in [p for p in self.petals if self.now >= p.due]:
            self.petals.remove(petal)
            mud = petal.mud
            if not petal.back:
                if self.clest.down is None:
                    self.struck(petal)
                    if self.hitstop > 0:
                        return
            elif mud in self.alive():
                x, y = spot(mud)
                damage = round(self.rng.randint(*mud.DAMAGE)*petal.BACK)
                mud.take(damage, attacks.ATTACKS["Sword"], self.now, False, .12, 0.)
                self.apply_venom(mud, damage)
                self.standard_contact(attacks.Impact(sparks=4), x, y, petal.a-petal.b > mud.a-mud.b, False, False, None, 0.)
                self.damage_number(x, y, 0, False, damage, False)
                sound.play(mud.SOUND)
                if mud.died is None:
                    mud.stun(self.now, petal.STUN)
                else:
                    self.dirt.throw(mud.died, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
                    sound.play("home_squish")

    def answer(self):
        """The final hit of her combo, right out of the parry."""
        me = self.clest
        answer = PARRIES["Sword" if self.barrier_catch else me.weapon].answer
        self.barrier_catch = False
        skill, mud = me.queued_skill, me.answers
        me.answers, self.target = None, mud
        if self.auto_target:                 # (she keeps at whoever this was)
            self.auto_target = mud
        self.begin(len(me.combo())-1, wind=answer.wind)
        me.stuns, me.queued_skill = answer.stun, skill
        if self.melee_unlocked and me.weapon != "Bow":
            self.target = None  # the counter keeps its own prey without renewing the lock

    def interrupt_recovery(self, skill):
        me = self.clest
        if not skill or not skill.interrupts_recovery or me.skill or me.frozen > 0:
            return False
        if me.step.what not in ("settle", "recover") and not me.landed:
            return False
        if not self.has_lock():
            me.queued_skill = None
            return False
        self.begin(0, skill=skill)
        return True

    def attack_range(self, skill):
        me = self.clest
        if me.weapon == "Bow":
            return SHOT
        if skill in (weapon_skills.SWORDFALL, weapon_skills.CROSS_ASSAULT, weapon_skills.EVISCERATE, weapon_skills.BLINDSIDE):
            return SEEK
        if skill is weapon_skills.REEL_IN:
            return reel_in.REACH
        if skill is weapon_skills.HARPOON:
            return SHOT
        if skill is weapon_skills.AFTERMATH:
            return aftermath.REACH-10
        if skill and skill.lunge:
            return skill.lunge+LUNGE_END
        tilt = self.aim()[2]
        return skill.near[(tilt > 0)-(tilt < 0)] if skill and skill.near else me.spacing(tilt)

    def seek(self, dt):
        mud, nth, skill = self.seeking
        me = self.clest
        dx, dy = self.ahead(mud, False)
        if math.hypot(dx, dy) <= self.attack_range(skill):
            self.begin(nth, skill=skill)
            return
        # Convert the projected screen direction back to walking axes.
        me.away, me.heading = dy < 0, -TILT if dy > 0 else TILT if dy < 0 else 0
        me.move(dt, dx/W, dy/H, ROOM, speed=WALK, solids=[m.solid for m in self.alive()])

    def begin(self, nth, right=0, skill=None, wind=None):
        """wind: seconds for the whole windup instead of its own."""
        me = self.clest
        self.seeking = None
        if wind is None and not (skill and skill.cast_pose):
            me.asked = skill
            locked, me.asked = self.has_lock(), None
            if not locked or me.wanted:
                self.auto_target = None
                self.stop()
                return
            if math.hypot(*self.ahead(self.target)) > self.attack_range(skill):
                self.stop()
                self.seeking = self.target, nth, skill
                return
        if skill and not self.affords(skill):        # (spent since she pressed its key)
            self.stop()
            if self.auto_target is None or self.auto_target is not self.target:
                return
            skill, nth = None, 0
        me.answers, me.stuns, me.rolls = None, 0., {}
        me.blood_swing = False
        me.basic_swing = skill is None and wind is None
        me.skill, me.queued_skill = skill, None
        if right:
            me.left = right < 0
        me.nth, me.opened, me.frozen = nth, -9., 0.
        previous, last_tilt = me.prey, me.tilt
        if me.weapon != "Bow" or not nth:
            me.chain, me.tilt = None, 0
        if me.tilts():
            me.prey, me.left, me.tilt = self.aim()
            me.heading = me.tilt
        if me.weapon == "Bow":
            continuing = nth and me.prey is previous and me.tilt == last_tilt
            me.draw_start = me.bow_angle if continuing else me.tilt
            me.bow_angle = me.draw_start
        if skill is weapon_skills.SWORDFALL:
            me.tilt = me.heading = 0  # the blade always points straight down
        move = me.combo()[nth]
        if wind is None and nth == 2 and move in (1, 2) and move == me.blow:     # (she turned in the middle of it: not the same one twice)
            move = 3-move
        me.blow = move
        me.chain, me.steps = me.openings(move)
        if me.weapon == "Barehanded" and move == 1:
            me.steps = (Step("prepare", attacks.punch_ready, .13),
                        attacks.replace(me.steps[1], long=.16), me.steps[-1])
        elif me.weapon == "Barehanded" and move == 0:
            me.steps = (Step("prepare", attacks.punch_under, .09),
                        Step("prepare", punch_coil, .285),
                        attacks.replace(me.steps[1], long=.27),
                        Step("settle", punch_lower, .14),
                        Step("recover", attacks.punch_land, .16))
        if me.weapon == "Bow":
            hit = next(i for i, step in enumerate(me.steps) if step.what == "hit")
            me.steps = tuple(attacks.replace(s, long=s.long * BOW_DRAW_SCALE)
                             if s.what == "prepare" else s for s in me.steps)
            me.steps = (*me.steps[:hit+1], *BOW_RELOAD, *me.steps[hit+1:])
        if me.weapon == "Sword":
            me.steps = tuple(attacks.replace(s, long=s.long*SWORD_HOLD) for s in me.steps)
        elif me.weapon == "Axe" and skill is None and wind is None:
            me.steps = tuple(attacks.replace(s, long=s.long*AXE_HOLD,
                                             land=s.long*AXE_HOLD/2 if s.pose is axe_spin else s.land)
                             for s in me.steps)
        elif me.weapon == "Greatsword":
            hit = next(i for i, step in enumerate(me.steps) if step.what == "hit")
            follow = GREAT_FOLLOW[me.steps[hit].pose]
            me.steps = (*me.steps[:hit+1], follow, *me.steps[hit+1:])
        elif me.weapon == "Hammer":
            going = [attacks.replace(s, long=s.long*HAMMER_LOAD) if s.what == "prepare" else s for s in me.steps if s.what != "recover"]
            back = HAMMER_BACK.get(going[0].pose)
            if me.tilt:
                going = [attacks.replace(s, pose=hammer_crush) if s.pose is attacks.hammer_smash else s for s in going]
            me.steps = (*((back,) if back else ()), *going, *HAMMER_END)
        if wind is not None:
            hit = next(i for i, step in enumerate(me.steps) if step.what == "hit")
            me.steps = (attacks.replace(me.steps[hit-1], long=wind), *me.steps[hit:])
        if skill:
            normal = (me.steps,) + tuple(me.openings(part)[1] for part in me.combo()[1:])
            if skill is weapon_skills.REPRISAL and me.weapon == "Axe":
                me.steps = reprisal.sequence(me.tilt, axe=True)
            elif skill in weapon_skills.SLAMS:
                me.steps = ground_slam.sequence(me.tilt, me.weapon)
            else:
                me.steps = skill.build(skill, normal, me.tilt)
            if skill is weapon_skills.HUNTERS_MARK:
                self.mark_start = self.now
            if skill is weapon_skills.RICOCHET:
                draw, *rest = me.steps
                me.steps = (attacks.replace(draw, long=draw.long*BOW_DRAW_SCALE), *rest)
            if skill in weapon_skills.SLAMS:
                me.chain = attacks.replace(me.chain, freeze=0., shake=(2., 4.))
            if skill is weapon_skills.HOME_RUN:
                shake = (1.5, 2.6) if me.tilt else (2.6, .5)
                me.chain = attacks.replace(MIDDLE_HIT["Hammer"], freeze=0., shake=shake, foe="squash")
                if me.tilt:
                    me.steps = tuple(attacks.replace(s, fx=hammer_slash(s.pose.__name__, me.tilt))
                                     if s.fx else s for s in me.steps)
            if skill is weapon_skills.REPRISAL:
                me.chain = attacks.replace(me.chain, freeze=0., shake=(3., 1.))
                me.sweep_axis = blindside.direction(*self.ahead(me.prey, False), GROUND_SCALE)
            if skill is weapon_skills.AFTERMATH:          # (all around her: one set of poses)
                me.tilt, me.heading = 0, 0
                me.chain = attacks.replace(me.chain, freeze=0., shake=aftermath.SHAKE)
            if skill is weapon_skills.EVISCERATE:
                if not self.dash_north(me.prey):
                    offset = -eviscerate.NORTH/(2*H)
                    self.fit_dagger_dash(me.prey, offset, offset)
                me.left, me.tilt, me.heading = False, 0, 0
                me.chain = attacks.replace(me.chain, freeze=eviscerate.STOP*RATE, shake=(2, 1))
            if skill is weapon_skills.CROSS_ASSAULT:
                origin, old_tiles = spot(me), (me.a, me.b)
                self.lunge(skill.lunge)
                if math.hypot(*self.ahead(me.prey)) > 24:
                    # Keep the approach direction even if a crowd deflected the lunge.
                    da, db = old_tiles[0]-me.prey.a, old_tiles[1]-me.prey.b
                    distance = math.dist(origin, spot(me.prey))
                    scale = max((2*FOOT_RADIUS+.02)/math.hypot(da, db),
                                (15 if me.tilt else 18)/distance)
                    self.fit_dagger_dash(me.prey, da*scale, db*scale)
                self.cross_trails = cross_assault.Trails(self.now, origin, spot(me.prey), me.tilt, me.left)
            self.skill_ready_at[skill.name] = self.now + skill.cooldown
            me.sp -= skill.sp
            if skill.cast_pose or skill.stops_time:     # the world stops: nothing hangs in the air meanwhile
                self.flashes, self.crit_band, self.shake, self.crit_shake, me.hit = [], None, None, None, -9.
            if skill.lunge:
                me.chain = attacks.replace(me.chain, freeze=skill.final_stop)
        elif me.tilts():
            if (me.tilt or me.weapon == "Dual Blades") and not me.chain.ranged:
                me.steps = tuple(attacks.replace(step, fx=self.slash(step.pose.__name__, me.tilt)) if step.what == "hit" or step.fx else step
                                 for step in me.steps)
        else:
            me.prey, me.left = self.find(me.chain)
        me.away = me.tilt > 0
        if not me.chain.ranged:
            me.va = me.vb = 0.
        me.slide, me.aim = None, None
        if me.prey and not me.chain.ranged and skill not in (weapon_skills.SWORDFALL, weapon_skills.EVISCERATE, weapon_skills.BLINDSIDE, weapon_skills.REPRISAL, weapon_skills.REEL_IN, weapon_skills.AFTERMATH, weapon_skills.HARPOON) and not (skill and (skill.lunge or skill.cast_pose)):
            far, down = self.ahead(me.prey)
            until = 0
            for step in me.steps:
                until += step.long if step.land is None else step.land
                if step.land is not None:
                    break
            dx, dy = max(0, min(LUNGE, far-me.chain.far)), max(-SIDESTEP, min(SIDESTEP, down))
            if me.tilts() and (me.weapon != "Greatsword" or me.tilt):
                dist, best = math.hypot(far, down), me.spacing(me.tilt)
                if skill and skill.near:
                    best = skill.near[(me.tilt > 0)-(me.tilt < 0)]
                # (too close: she steps back a little, but the Spear shoves them away instead, see shove())
                go = min(LUNGE, dist-best) if dist > best else 0 if me.weapon == "Spear" else max(-8, min(0, dist-best*.75))
                dx, dy = (go*v/max(1, dist) for v in (far, down))
            me.slide = [dx*(-1 if me.left else 1)/until, dy/until, until]
        self.enter(0)
        if nth == 0 and not (skill and skill.cast_pose) and self.rng.random() < .3:
            sound.play(self.rng.choice(("clestAttack1", "clestAttack2")))

    @staticmethod
    def slash(name, tilt):
        """The slash of a tilted hit, from where the blade was to where it is."""
        if name.startswith("spear_"):
            return spear_slash(name, tilt)
        if name.startswith(("punch_", "hook_")):
            return punch_fx(name, tilt)
        if name.startswith("axe_"):
            return axe_slash(name, tilt)
        if name.startswith("great_"):
            return great_slash(name, tilt)
        if name.startswith("twins_"):
            return twin_slash(name, tilt)
        if name.startswith("hammer_"):
            return hammer_slash(name, tilt)
        if name == "sword_round":
            return tuple(attacks.Effect(around(near, tilt), .22, tilt > 0 or not near) for near in (False, True))
        before, way = SWINGS[name]
        draw = attacks.trail(point(before, tilt), point(name, tilt), way, 8, (MIDDLE[0]+2, MIDDLE[1]))
        return attacks.Effect(draw, .18, tilt > 0),

    def fit_dagger_dash(self, prey, da, db):
        """Reserve the two footprints together, moving only bodies in the way."""
        me, r = self.clest, FOOT_RADIUS
        # At the edge, shift the pair just far enough inside to fit Clest.
        a = min(ROOM[0]-r-max(0, da), max(r-min(0, da), prey.a))
        b = min(ROOM[1]-r-max(0, db), max(r-min(0, db), prey.b))
        if (a, b) != (prey.a, prey.b):
            prey.a, prey.b, prey.thrown = a, b, None
        me.a, me.b = a+da, b+db
        occupied = [me.solid, prey.solid]
        displaced = []
        for mud in self.muds:
            if mud is prey or mud.died is not None:
                continue
            if any(body.hits(mud.a, mud.b, r) for body in occupied[:2]):
                displaced.append(mud)
            else:
                occupied.append(mud.solid)

        for mud in displaced:
            # Search outward from the blocker so a packed flank or wall
            # redirects the push instead of pushing someone out of bounds.
            for ring in range(1, math.ceil(math.hypot(*ROOM)*8)+1):
                for i in range(32):
                    angle = math.tau*i/32
                    a = mud.a + ring/8*math.cos(angle)
                    b = mud.b + ring/8*math.sin(angle)
                    if not (r <= a <= ROOM[0]-r and r <= b <= ROOM[1]-r):
                        continue
                    if not any(body.hits(a, b, r) for body in occupied):
                        mud.a, mud.b, mud.thrown = a, b, None
                        occupied.append(mud.solid)
                        break
                else:
                    continue
                break

    def dash_north(self, prey):
        """Resolve a short swept path in one frame, trying either flank if blocked."""
        me = self.clest
        start = me.a, me.b
        x, y = spot(prey)
        solids = [mud.solid for mud in self.alive()]
        near = -1 if spot(me)[0] < x else 1
        for side in (0, near, -near):
            me.a, me.b = start
            if side:
                dx, dy = self.ahead(prey, False)
                slid(me, dx+side*23, dy-4, 1., solids)
            dx, dy = self.ahead(prey, False)
            slid(me, dx, dy-eviscerate.NORTH, 1., solids)
            if math.dist(spot(me), (x, y-eviscerate.NORTH)) < .5:
                return True
        me.a, me.b = start
        return False

    def lunge(self, limit):
        me = self.clest
        if me.prey not in self.alive():
            return
        dx, dy = self.ahead(me.prey, False)
        distance = math.hypot(dx, dy)
        # right beside them: as close as their footprints allow, which is less far up and down
        tiles = math.dist((me.a, me.b), (me.prey.a, me.prey.b))
        travel = min(limit, distance - max(LUNGE_END*abs(dx)/max(1, distance), (2*FOOT_RADIUS+.02)*distance/max(.01, tiles)))
        cross = me.skill is weapon_skills.CROSS_ASSAULT
        if cross:
            travel = min(travel, distance - (15 if me.tilt else 18))
        if travel <= 0:
            return
        start = spot(me)
        slid(me, dx*travel/distance, dy*travel/distance, 1.,
             [m.solid for m in self.muds if m.died is None])
        if not cross and spot(me) != start:
            me.afterimage = self.now, start, me.weapon, me.steps[0].pose, me.tilt, me.left

    def reel_in(self):
        """By the shaft of her axe to whom it is in."""
        me, mud = self.clest, self.clest.prey
        if mud not in self.alive():
            return
        start, way = spot(me), -1 if me.left else 1
        solids = [m.solid for m in self.alive()]
        dx, dy = self.ahead(mud, False)
        x, y = reel_in.GAP[me.tilt]
        slid(me, dx-way*x, dy-y, 1., solids)
        # Too close, or no room beside them: they give way instead.
        far, low = self.ahead(mud)
        if math.hypot(far-x, low-y) > .5:
            mud.throw(self.now, .05, way*(x-far), y-low, [m.solid for m in self.alive() if m is not mud])
        me.afterimage = self.now, start, me.weapon, me.steps[0].pose, me.tilt, me.left

    def rain_hits(self):
        rain = self.rain
        skill = weapon_skills.ARROW_RAIN
        if rain.index >= skill.hits:
            if self.now >= rain.start+skill.hits*arrow_rain.INTERVAL+attacks.STUCK/RATE:
                self.rain = None
            return
        due = rain.start+(rain.index+1)*arrow_rain.INTERVAL
        if self.now < due-arrow_rain.FLIGHT:
            return
        candidates = [m for m in self.alive() if math.hypot(*self.ahead(m)) <= SHOT+1e-9]
        angle = arrow_rain.ANGLES[rain.index]
        mud = rain.pick(candidates, self.now, self.rng)
        if mud is not None:
            if rain.target is None:
                sound.play("whoosh")
            rain.position = (*spot(mud), angle, due)
        else:
            rain.position = None
        rain.target = mud
        if self.now+1e-8 < due:
            return
        rain.index += 1
        rain.target = None
        if mud is None:
            return
        if not self.accurate(mud, "Bow"):
            self.missed(mud, 1 if angle > 0 else -1)
            return
        x, y = spot(mud)
        crit = self.rng.random() < CRIT
        damage = round(skill.damage*self.rng.uniform(.85, 1.15)*(1.8 if crit else 1))
        attack = attacks.string("Bow", 2)[0][0]
        freeze = attack.freeze*1.5
        mud.take(damage, attack, self.now, crit, .26, freeze)
        self.apply_venom(mud, damage)
        self.crit_band = self.now, y-7
        self.crit_shake = attacks.Shake((3.2, 2.4), self.now, max(.09, freeze), RATE)
        impact = attacks.replace(skill.force, cut=(angle-90, *skill.force.cut[1:]), way=90+angle)
        self.standard_contact(impact, x, y, False, False, True, None, freeze)
        self.damage_number(x, y, 1 if angle > 0 else -1, True, damage, crit)
        for cue in (WEAPONS["Bow"][2], "hit", "crit"):
            sound.play(cue)
        if mud.died is not None:
            self.dirt.throw(mud.died, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
            sound.play("home_squish")

    def swordfall_hits(self):
        volley = self.volley
        if volley is None:
            return
        if volley.frame(self.now) >= swordfall.HITS[-1]+len(swordfall.LENGTHS):
            self.volley = None
            return
        sounded = False
        for index, mud in volley.due(self.now):
            x, y = spot(mud)
            volley.impacts.append((index, (x, y)))
            if not self.accurate(mud, "Sword"):
                self.missed(mud, -1 if index % 2 else 1)
                continue
            crit = self.rng.random() < CRIT
            damage = round(weapon_skills.SWORDFALL.damage*self.rng.uniform(.85, 1.15)*(1.8 if crit else 1))
            mud.settle()
            mud.thrown = None
            mud.swordfall_until = volley.start+swordfall.HITS[index]/swordfall.FPS+swordfall.PIN
            mud.take(damage, attacks.ATTACKS["Sword"], self.now, crit, .1, 0.)
            self.apply_venom(mud, damage)
            angle = -34 if swordfall.SLOPES[index] > 0 else 34
            impact = attacks.replace(attacks.IMPACTS["sword_rise"], cut=(angle, 22, 1.45), way=90)
            self.standard_contact(impact, x, y, False, False, crit, None, 0.)
            self.damage_number(x, y, -1 if index % 2 else 1, True, damage, crit)
            if not sounded:
                sound.play("slash", .75)
                sounded = True
            if crit:
                sound.play("crit", .65)
            if mud.died is not None:
                self.dirt.throw(self.now, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
                sound.play("home_squish")

    def enter(self, n):
        me = self.clest
        if me.skill is weapon_skills.HARPOON and n == 3 and not (me.cast.hooked and me.prey in self.alive()):
            n = 4                            # (nobody on it: nothing to rip it out of)
        me.n, me.t, me.landed = n, 0., False
        step, fx = me.step, me.step.fx
        if me.skill is weapon_skills.SEISMIC_HEART and step.what == "hit":
            me.heart_until = self.now+seismic_heart.DURATION
            sound.play("lungeSteel", .85)
            sound.play("strongBluntHit", .55)
            self.jolt = attacks.Shake((1.1,1.6), self.clock, .065*RATE, RATE)
        elif me.skill is weapon_skills.BLOODBATH and step.what == "hit":
            me.bloodbath.until = self.now+bloodbath.DURATION
            sound.play("buff")
        elif me.skill is weapon_skills.BLOOD_PRICE:
            if step.what == "hit":
                me.blood_price.apply(self.now, me)
                sound.play("buff")
            elif step.pose is poses.great_heft:
                fx = tuple(blood_price.crimson(effect) for effect in fx)
        elif step.land is not None and me.basic_swing and me.blood_price.active(me.weapon, self.now):
            # Commit once per swing. The third swing still carries its bonus at contact.
            me.blood_swing = True
            me.blood_price.charges -= 1
            fx = tuple(blood_price.crimson(effect) for effect in fx)
        if me.skill is weapon_skills.REPRISAL and n == 2:
            sound.play("glint")
        if me.skill is weapon_skills.BLINDSIDE:
            x, y = spot(me)
            tx, ty = blindside.tip((x, y), me.tilt, me.left)
            if n == 0:
                self.dirt.throw(self.now, tx, round(ty), attacks.Impact(earth=5, dust=.6), me.left, (x, y))
                sound.play("bluntHit", .65)
            elif n == 1:
                # Lock the bearing at release, independent of the six sprite facings.
                me.dust_axis = blindside.direction(*self.ahead(me.prey, False), GROUND_SCALE)
                blindside.scatter(self.dirt, tx, ty, me.dust_axis, Chip, Puff, EARTH)
                self.shake = attacks.Shake((1.5, 1.), self.now, .05, RATE)
        if me.skill is weapon_skills.EVISCERATE:
            me.evis_pose_at = self.now
        if me.skill is weapon_skills.AFTERMATH:
            if n in aftermath.WHOOSH:
                sound.play("whoosh")
            if aftermath.angle(n) is not None:
                if n == aftermath.FIRST:
                    self.wake = aftermath.Wake(*spot(me), me.left)
                self.wake.upto = aftermath.angle(n)
        if me.skill is weapon_skills.HOIST and n:
            name = step.pose.__name__
            if name == "hoist_stab":
                if me.prey not in self.alive() or math.hypot(*self.ahead(me.prey)) > hoist.MISS:
                    self.stop()
                    return
                if not me.prey.liftable():
                    me.steps = me.skill.build.refused(me.steps)
            elif name == "hoist_over":       # time stops: nothing hangs in the air meanwhile
                if me.prey not in self.alive():
                    self.stop()
                    return
                self.crit_band = self.shake = self.crit_shake = None
            elif name == "hoist_slam":       # on her other side
                me.left, me.tilt, me.heading = not me.left, -me.tilt, -me.tilt
                me.away = me.tilt > 0
                far, low = self.ahead(me.prey)
                i, j = hoist.LANDED[me.tilt][1]
                me.prey.thrown = None
                slid(me.prey, (i-far)*(-1 if me.left else 1), j-low, 1.)
                far, low = self.ahead(me.prey)       # (the edge is behind her: she makes room)
                slid(me, (far-i)*(-1 if me.left else 1), low-j, 1.)
        if me.skill is weapon_skills.HARPOON and n in (1, 2):
            if n == 1:
                if me.prey not in self.alive():
                    self.stop()
                    return
                far, low = self.ahead(me.prey)
                me.cast = harpoon.Cast(me.prey, far, low, me.tilt, me.prey.hookable())
                me.aim, fx = (far+8, low+8), (harpoon.flight(far, low, me.tilt),)
            else:
                if me.prey not in self.alive():
                    me.cast.hooked = False   # (it comes back alone from where they were)
                if me.cast.hooked:
                    far, low = self.ahead(me.prey)
                    me.aim, fx = (far+8, low+8), (harpoon.drag(far, low, me.tilt),)
        if me.skill is weapon_skills.REEL_IN:
            if n == 0:
                far, low = self.ahead(me.prey)
                me.aim, fx = (far+8, low+8), (reel_in.flight(far, low, me.tilt),)
            elif n == 1:
                self.reel_in()
        if me.chain.ranged and step.land is not None and not self.in_shot_range(me.prey):
            if self.auto_target is me.prey and me.prey is self.target and self.has_lock() and not any(self.held):
                self.seeking = me.prey, me.nth, None
            else:
                self.auto_target = None
            self.stop()
            return
        if me.skill is weapon_skills.RICOCHET and step.what == "hit":
            if not self.in_shot_range(me.prey):
                self.stop()
                return
            u, v = spear_axis(me.bow_angle)
            dx, dy = bow_shift(step.pose.__name__, me.tilt)
            reach = BOW_POSES[step.pose.__name__][3]
            x, y = spot(me)
            origin = round(x+(4+dx+reach*u)*(-1 if me.left else 1)), round(y-6+dy+reach*v)
            self.ricochet = ricochet.Shot(self.now, origin, me.prey, me.chain, me.skill.hits, ricochet.RADIUS)
            sound.play("whoosh")
        if me.weapon == "Bow" and step.pose is poses.bow_nock:
            if me.tilt > 0 and not me.skill:
                fx = ()  # The overhead trail is part of the pose.
            elif me.tilt:
                fx = angled_nock_fx(me.bow_angle)
            else:
                fx = (Effect(attacks.trail((4, -3), (30, 14), 1, 5, (12, 9)), .18),)
        aimed = me.skill and (me.skill.stops_time or me.skill is weapon_skills.HUNTERS_MARK)
        if aimed and step.pose is attacks.bow_aim:
            u, v = spear_axis(me.bow_angle)  # a star on the point of the arrow
            fx = poses.late(poses.glint(round(12+11*u), round(9+11*v), 6), .06, .26),
            sound.play("glint")
        if aimed and step.pose is poses.bow_nock:
            sound.play("whoosh")             # the arrow's way onto the string
        if me.skill is weapon_skills.ARROW_RAIN:
            if step.pose is arrow_rain.aim:
                sound.play("glint")
            elif step.what == "hit":
                flight = bow_arrow("bow_loose", -90, attacks.FAST, me.skill.power, True, -90)
                self.rain = arrow_rain.Rain(self.now, flight)
                sound.play("whoosh")
        if me.skill is weapon_skills.SWORDFALL:
            if step.pose is swordfall.raised:
                sound.play("glint")
            elif step.what == "hit":
                # Spread the first pass across the enemies in range at the slam.
                def distance(mud):
                    return math.hypot(*self.ahead(mud))
                targets = sorted((mud for mud in self.alive() if distance(mud) <= SEEK+1e-9),
                                 key=lambda mud: (mud is not me.prey, distance(mud)))
                self.volley = swordfall.Volley(self.now, targets)
                sound.play("crash")
        if me.skill is weapon_skills.PHANTOM_EDGE and step.what == "hit":
            me.phantom_until = self.now+phantom_edge.DURATION
            sound.play("buff")
        if me.skill is weapon_skills.BLADE_BARRIER and step.what == "hit":
            me.barrier.summon(self.own)
            sound.play("buff")
        if me.skill and me.skill.boon and step.what == "hit":
            me.boons[me.skill.boon] = self.now, self.own
            sound.play("buff")
        if me.skill and me.skill.rush:
            if n == 0:
                sound.play(me.skill.rush)
        elif step.land is not None:
            sound.play("whoosh")
        if step.land is not None:
            if me.skill and me.skill.lunge and me.skill is not weapon_skills.CROSS_ASSAULT:
                self.lunge(me.skill.lunge)
            if me.chain.ranged:
                far, down = self.ahead(me.prey)
                me.aim = far+8, down+8
                me.bow_angle = round(bow_angle(me, far, down)) if me.prey else me.tilt
                power, fly = (.75, attacks.FLY) if me.nth == 0 else (1.25, attacks.FAST)
                if me.skill and me.skill.power:
                    power, fly = me.skill.power, attacks.FAST
                flight = bow_arrow(step.pose.__name__, me.tilt, fly, power, me.prey is not None, me.bow_angle)
                fx = attacks.Effect(flight, fly+attacks.STUCK if me.prey else fly),
        # Allow room below her feet for the full downward thrust.
        aim = (60, 52) if me.weapon == "Spear" and me.tilt < 0 else me.aim
        # (an arrow stays on its way, she walks on)
        place = (*spot(me), me.left) if me.chain.ranged and step.land is not None else None
        me.effects += [(one, me.clock, aim, place) for one in fx]
        if me.skill and (me.skill.lunge or me.skill in (weapon_skills.EVISCERATE, *weapon_skills.SLAMS, weapon_skills.REEL_IN, weapon_skills.AFTERMATH, weapon_skills.HARPOON, weapon_skills.HOIST)) and step.land == 0:
            me.landed = True
            self.land(step)

    def stop(self):
        me = self.clest
        if not me.skill and me.after(me.nth):
            me.opened = self.now
        me.skill = me.queued_skill = None
        me.blood_swing = False
        me.chain = None

    def fight(self, dt, right, down):
        """Her attack goes on."""
        me = self.clest
        casting = self.casting()
        if not casting:
            dt *= RATE
        if me.frozen > 0:
            me.frozen -= dt
            if me.frozen > 0:
                return
            dt, me.frozen = -me.frozen, 0.
        me.clock += dt
        me.effects = [e for e in me.effects if me.clock-e[1] < e[0].long]
        if not me.chain:
            return
        if me.slide and dt:
            now = min(dt, me.slide[2])
            if now > 0:
                slid(me, me.slide[0]*now, me.slide[1]*now, dt, [m.solid for m in self.alive()])
            me.slide[2] -= now
        me.t += dt
        step = me.step
        if me.weapon == "Bow" and step.what == "prepare":
            goal = bow_angle(me, *self.ahead(me.prey)) if me.prey else me.tilt
            t = min(1, me.t / (step.long*.8))
            me.bow_angle = round(me.draw_start + (goal-me.draw_start)*t*t*(3-2*t))
        elif me.weapon == "Bow" and step.what == "settle":
            goal = bow_angle(me, *self.ahead(me.prey)) if me.prey else me.tilt
            me.bow_angle += round((goal-me.bow_angle)*min(1, dt*14))
        if step.land is not None and not me.landed and me.t >= step.land:
            me.landed = True
            self.land(step)
        if self.interrupt_recovery(me.queued_skill):
            return
        if self.auto_target is not None and (self.auto_target is not self.target or self.auto_target.died is not None):
            self.auto_target = None
        again = me.queued_skill is not None or self.auto_target is not None
        next_hit = 0 if me.skill or me.queued_skill else me.after(me.nth)
        if not casting and step.what == "recover" and (again or right or down):
            skill = me.queued_skill
            self.stop()                      # she can walk or strike out of it
            if again:
                self.begin(next_hit, right, skill)
        elif me.t >= step.long and me.answers in self.alive():
            self.answer()
        elif me.t+1e-9 >= step.long:
            left = max(0., me.t-step.long)
            if me.skill in weapon_skills.SLAMS and me.n == len(me.steps)-1:
                me.effects.append((ground_slam.recovery(me.weapon), me.clock, None, (*spot(me), me.left)))
            if me.skill is weapon_skills.SWORDFALL and me.n == len(me.steps)-1:
                me.effects.append((swordfall.arc(True), me.clock, None, (*spot(me), me.left)))
            last = max(i for i, one in enumerate(me.steps) if one.what in ("hit", "settle"))     # (the next one cuts in after it)
            if not casting and me.n == last and again and (next_hit or me.queued_skill or me.weapon == "Dual Blades"):
                self.begin(next_hit, right, me.queued_skill)
            elif me.n+1 < len(me.steps):
                self.enter(me.n+1)
            elif again:
                self.begin(next_hit, right, me.queued_skill)
            else:
                self.stop()
                return
            me.t = left

    def queue_echo(self, step, strong):
        me = self.clest
        # The preceding combo slot wraps to the finisher even on a fresh opener.
        attack, steps = me.openings(me.combo()[me.nth-1])
        ready, strike = steps[:2]
        if me.tilt:
            strike = attacks.replace(strike, fx=great_slash(strike.pose.__name__, me.tilt))
        poses = ready, strike, GREAT_FOLLOW[strike.pose]
        me.echoes.append(phantom_edge.Echo(
            spot(me), me.left, me.tilt, me.prey, attack, poses, strong*phantom_edge.POWER,
            self.now+phantom_edge.DELAYS[me.nth], me.steps[0].long, step.land,
            step.long+me.chain.freeze, me.chain.freeze, me.steps[me.n+1].long))

    def update_ricochet(self):
        shot = self.ricochet
        if shot.expired(self.now):
            self.ricochet = None
            return
        mud = shot.advance(self.now, self.alive())
        if mud is None:
            return
        x, y = spot(mud)
        left = x < shot.origin[0]
        index = len(shot.seen)-1
        if not self.accurate(mud, "Bow"):    # (it flies on to the next one)
            self.missed(mud, -1 if left else 1)
            shot.bounce(self.alive())
            return
        crit = self.rng.random() < CRIT
        damage = round(ricochet.POWER*WEAPONS["Bow"][0]*self.rng.uniform(.85, 1.15)*(1.8 if crit else 1))
        mud.take(damage, shot.attack, self.now, crit, .08, 0.)
        self.apply_venom(mud, damage)
        impact = attacks.IMPACTS["sword_cut" if index%2 else "sword_rise"]
        self.standard_contact(impact, x, y, left, False, crit, None, 0.)
        self.damage_number(x, y, -1 if left else 1, False, damage, crit)
        if crit:
            self.crit_band = self.now, y-7
        sound.play("preciseHit", .7, cents=50*index)
        if mud.died is not None:
            self.dirt.throw(self.now, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
            sound.play("home_squish")
        shot.bounce(self.alive())

    def update_pulses(self):
        for pulse in self.pulses:
            if pulse.done or self.now+1e-8 < pulse.start+seismic_heart.DELAY:
                continue
            pulse.erupt(self.dirt, Chip, Puff, EARTH)
            self.shake = attacks.Shake((1.6,4.6) if pulse.big else (.65,1.65), self.now, 0., RATE)
            sound.play("faultEruption", .88 if pulse.big else .34)
            for mud in self.alive():
                x, y = spot(mud)
                if math.hypot(x-pulse.x, (y-pulse.y)/GROUND_SCALE) > pulse.radius:
                    continue
                if not self.accurate(mud, "Hammer"):
                    self.missed(mud)
                    continue
                mud.take(pulse.damage, pulse.attack, self.now, False, .12, 0.)
                self.apply_venom(mud, pulse.damage)
                self.standard_contact(ground_slam.CONTACT, x, y, False, True, False, None, 0.)
                self.damage_number(x, y, 1, True, pulse.damage, False)
                if mud.died is not None:
                    self.dirt.throw(self.now, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
                    sound.play("home_squish")
        self.pulses = [p for p in self.pulses if self.now-p.start < 1.]

    def update_fissure(self):
        line = self.fissure
        if line.burst:
            if self.now >= line.release+1.02:
                self.fissure = None
            return
        if self.now+1e-8 < line.release:
            return
        line.erupt(self.dirt, Chip, Puff, EARTH)
        self.shake = attacks.Shake((1.6, 4.2), self.now, 0., RATE)
        sound.play("faultEruption")
        for mud in self.alive():
            x, y = spot(mud)
            if not line.contains(x, y):
                continue
            if not self.accurate(mud, "Hammer"):
                self.missed(mud)
                continue
            crit = self.rng.random() < CRIT
            damage = round(fault_line.DAMAGE*self.rng.uniform(.85, 1.15)*(1.8 if crit else 1))
            mud.take(damage, MIDDLE_HIT["Hammer"], self.now, crit, .18, 0.)
            self.apply_venom(mud, damage)
            self.standard_contact(ground_slam.CONTACT, x, y, line.u < 0, True, crit, None, 0.)
            self.damage_number(x, y, -1 if line.u < 0 else 1, False, damage, crit)
            if mud.died is not None:
                self.dirt.throw(self.now, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
                sound.play("home_squish")

    def wave_hits(self):
        for wave in self.blood_waves:
            if not wave.advance(self.now, ROOM, self.dirt, Chip, Puff, EARTH):
                continue
            for mud in self.alive():
                x, y = spot(mud)
                if mud in wave.hit or mud in wave.missed or not wave.crosses(x, y):
                    continue
                if not self.accurate(mud, "Greatsword"):
                    wave.missed.add(mud)
                    self.missed(mud, -1 if wave.ax < 0 else 1)
                    continue
                # This set already includes every enemy struck by the blade.
                if not wave.hit:
                    self.clest.blood_price.recover(self.clest, HER_HP)
                wave.hit.add(mud)
                crit = self.rng.random() < CRIT
                damage = round(wave.power*self.rng.uniform(.85, 1.15)*(1.8 if crit else 1))
                mud.take(damage, wave.attack, self.now, crit, .12, 0.)
                self.apply_venom(mud, damage)
                impact = attacks.replace(attacks.IMPACTS[wave.move], slam=0)
                self.standard_contact(impact, x, y, wave.ax < 0, False, crit, None, 0.)
                self.damage_number(x, y, -1 if wave.ax < 0 else 1, False, damage, crit)
                sound.play("crit" if crit else "slash", .65)
                if mud.died is not None:
                    self.dirt.throw(self.now, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
                    sound.play("home_squish")
        self.blood_waves[:] = [w for w in self.blood_waves if w.ink or w.skid]

    def echo_hits(self):
        me = self.clest
        for echo in me.echoes:
            if echo.landed or self.now < echo.contact:
                continue
            echo.landed = True
            step = echo.steps[1]
            name = step.pose.__name__
            way = -1 if echo.left else 1
            x, y = echo.origin
            # Range and facing belong to the swing, even if Clest has moved on.
            candidates, extra = [], []
            mask = me.touch(step, echo.tilt) if name != "great_slam" else None
            for mud in self.alive():
                mx, my = spot(mud)
                far, low = (mx-x)*way, my-y
                dist = math.hypot(far, low)
                if echo.tilt:
                    angle = math.degrees(math.atan2(-low, far))
                    inside = dist <= 43 and (abs(angle-echo.tilt) <= 50 or dist < 9)
                elif name == "great_round":
                    inside = abs(far) <= echo.attack.far+8 and abs(low) <= DEPTH+2
                else:
                    inside = -8 <= far <= echo.attack.far+16 and abs(low) <= DEPTH
                if inside:
                    candidates.append((mud, dist))
                if mask is not None and self.overlaps(mask, far, low):
                    extra.append(mud)
            main = min(candidates, key=lambda item: (item[0] is not echo.target, item[1]))[0] if candidates else None
            targets = ([main] if main else []) + [mud for mud in extra if mud is not main]
            impact = attacks.IMPACTS[name]
            cut = impact.cut and (impact.cut[0]+echo.tilt, *impact.cut[1:])
            impact = attacks.replace(impact, slam=0, cut=cut, way=impact.way+echo.tilt)
            sound.play("whoosh", .55)
            for mud in targets:
                mx, my = spot(mud)
                if not self.accurate(mud, "Greatsword"):
                    self.missed(mud, way)
                    continue
                crit = self.rng.random() < CRIT
                damage = round(echo.power*self.rng.uniform(.85, 1.15)*(1.8 if crit else 1))
                mud.take(damage, echo.attack, self.now, crit, .1, 0.)
                self.apply_venom(mud, damage)
                self.standard_contact(impact, mx, my, echo.left, False, crit, None, 0.)
                self.damage_number(mx, my, way, True, damage, crit, "#98ffff")
                sound.play("crit" if crit else "slash", .65)
                if mud.died is not None:
                    self.dirt.throw(self.now, mx, round(my), attacks.Impact(earth=12, way=90, spread=80), False)
                    sound.play("home_squish")
        me.echoes[:] = [echo for echo in me.echoes if self.now < echo.end]

    def land(self, step, drive=None):
        """The moment it hits, if anybody is there."""
        me, attack, name = self.clest, self.clest.chain, step.pose.__name__
        self.sure = ()                       # who gets hit without a roll
        if me.skill is weapon_skills.HOME_RUN:
            # Drop pursuit even on a miss, and clear attacks buffered during the slide.
            # The swing keeps its own prey for damage resolution.
            self.unlock_melee()
        marking = me.skill is weapon_skills.HUNTERS_MARK
        if marking and self.in_shot_range(me.prey):
            if not self.hits(me.prey):
                return
            me.prey.marked_until = self.now+hunters_mark.DURATION
        impact = me.skill.force if me.skill and me.skill.force else attacks.IMPACTS[name]
        x, y = spot(me)
        way = -1 if me.left else 1
        evis = me.skill is weapon_skills.EVISCERATE
        fan = me.skill is weapon_skills.BLINDSIDE
        sweeping = me.skill is weapon_skills.REPRISAL
        slam = me.skill in weapon_skills.SLAMS
        reel = me.skill is weapon_skills.REEL_IN
        ring = me.skill is weapon_skills.AFTERMATH
        thrown = me.skill is weapon_skills.HARPOON
        hoists = me.skill is weapon_skills.HOIST
        if drive:
            hit = drive.victims
            impact = attacks.replace(impact, way=impact.way+me.tilt)
        elif hoists:
            cut = impact.cut and (impact.cut[0]+me.tilt, *impact.cut[1:])
            impact = attacks.replace(impact, cut=cut)
            hit = [me.prey] if me.prey in self.alive() else []
            if name == "hoist_slam":         # and whoever they land on
                u, v = spot(me.prey)
                hit += [m for m in self.alive() if m is not me.prey and
                        math.hypot(spot(m)[0]-u, (spot(m)[1]-v)/GROUND_SCALE) <= hoist.CROWD]
        elif me.skill is weapon_skills.FAULT_LINE:
            ahead, down = ground_slam.CENTER[me.weapon][me.tilt]
            sx, sy = x+way*ahead, y+down
            # Project the contact back onto the yard if the hammer overhangs an edge.
            a, b = (sy/H+sx/W)/2, (sy/H-sx/W)/2
            a, b = (min(edge-.1, max(.1, value)) for edge, value in zip(ROOM, (a, b)))
            sx, sy = (a-b)*W, (a+b)*H
            dx, dy = self.ahead(me.prey, False) if me.prey is not None else (way*ahead, down)
            angle = blindside.direction(dx, dy, GROUND_SCALE)
            self.fissure = fault_line.Line(sx, sy, angle, self.now, ROOM)
            hit = [mud for mud in self.alive() if math.hypot(spot(mud)[0]-sx, (spot(mud)[1]-sy)/GROUND_SCALE) < 19]
            self.dirt.throw(self.now, sx, sy, attacks.Impact(earth=7, dust=.75), me.left, (x, y))
            self.shake = attacks.Shake((1.5, 3.1), self.now, 0., RATE)
            sound.play("strongBluntHit")
            sound.play("faultRumble", .55)
        elif slam:
            ahead, down = ground_slam.CENTER[me.weapon][me.tilt]
            sx, sy = x+way*ahead, y+down
            hit = [mud for mud in self.alive() if ground_slam.inside(
                spot(mud)[0]-sx, spot(mud)[1]-sy, GROUND_SCALE)]
            ground_slam.erupt(self.dirt, sx, sy, (x, y), me.left, Chip, Puff, EARTH)
            sound.play("groundSlamBass", 1.5)
            sound.play("crash", .75)
            # Shake on the real-time clock while the impact pose is held.
            self.hitstop = ground_slam.HITSTOP
            self.jolt = attacks.Shake((3., 5.), self.clock, self.hitstop*RATE, RATE)
            self.pending_slam = sx, sy, hit
        elif ring:
            hit = [mud for mud in self.alive() if math.hypot(
                self.ahead(mud)[0], self.ahead(mud)[1]/GROUND_SCALE) <= aftermath.REACH]
            self.wake.burst = self.now
            sound.play("crash", .6)
        elif sweeping:
            hit = [mud for mud in self.alive() if reprisal.inside(
                me.sweep_axis, *self.ahead(mud, False), GROUND_SCALE)]
        elif fan:
            hit = [mud for mud in self.alive() if blindside.inside(
                me.dust_axis, *self.ahead(mud, False), GROUND_SCALE, SEEK)]
        elif evis:
            hit = [me.prey] if me.prey in self.alive() and math.hypot(*self.ahead(me.prey)) <= 24 else []
        elif thrown:
            cut = impact.cut and (impact.cut[0]+me.tilt, *impact.cut[1:])
            impact = attacks.replace(impact, cut=cut, way=impact.way+me.tilt)
            hit = [me.prey] if me.prey in self.alive() else []
        elif reel:                           # (it is in them: nothing to miss)
            cut = impact.cut and (impact.cut[0]+me.tilt, *impact.cut[1:])
            impact = attacks.replace(impact, cut=cut)
            hit = [me.prey] if me.prey in self.alive() else []
        elif me.skill and me.skill.lunge:
            cut = impact.cut and (impact.cut[0]+me.tilt, *impact.cut[1:])
            impact = attacks.replace(impact, cut=cut, way=impact.way+me.tilt)
            hit = [me.prey] if me.prey in self.alive() and math.hypot(*self.ahead(me.prey)) <= 36 else []
        elif attack.ranged:
            hit = [me.prey] if self.in_shot_range(me.prey) else []
        elif name == "great_round" and not me.tilt:  # level sweep hits on both sides
            hit = [m for m in self.alive() if abs(self.ahead(m)[0]) <= attack.far+8 and abs(self.ahead(m)[1]) <= DEPTH+2]
        elif me.tilts() and (me.weapon != "Greatsword" or me.tilt):
            hit, reach = [], me.spacing(me.tilt)+13
            for m in self.alive():
                far, low = self.ahead(m)
                off = abs(math.degrees(math.atan2(-low, far))-me.tilt)
                if math.hypot(far, low) <= reach and (off <= 50 or math.hypot(far, low) < 9):
                    hit.append(m)
            if me.tilt and name not in ("hammer_lift", "hammer_hoist"):        # (those go up either way)
                cut = impact.cut and (impact.cut[0]+me.tilt, *impact.cut[1:])
                impact = attacks.replace(impact, cut=cut, way=impact.way+me.tilt)
        else:
            hit = [m for m in self.alive() if -8 <= self.ahead(m)[0] <= attack.far+16 and abs(self.ahead(m)[1]) <= DEPTH]
        # A locked burst cannot transfer its remaining hits to a nearby enemy.
        locked = me.skill and me.skill.single_target and not drive
        if locked:
            hit = [me.prey] if me.prey in hit else []
        # one of them for sure: the one she went for
        if me.stuns and me.prey in self.alive():  # guaranteed counter against the attacker
            hit = [me.prey]
        main = me.prey if me.prey in hit else min(hit, key=lambda m: math.hypot(*self.ahead(m)), default=None)
        if me.weapon == "Greatsword" and me.tilt:
            u, v = attack.shake
            turn = math.radians(me.tilt)
            c, s = math.cos(turn), math.sin(turn)
            attack = attacks.replace(attack, shake=(abs(u*c+v*s), abs(v*c-u*s)))
            if name == "great_lift":
                impact = attacks.replace(impact, way=84+me.tilt*.3)
        first, last, cue = WEAPONS[me.weapon]
        strong = first + (last-first)*me.nth/(len(me.combo())-1)     # (each hit of a combo does more)
        if me.basic_swing and me.weapon == "Greatsword" and self.now < me.phantom_until:
            self.queue_echo(step, strong)
        if me.blood_swing:
            strong *= blood_price.MULTIPLIER
        if me.skill and me.skill.damage is not None:
            strong = me.skill.damage
        if sweeping:
            strong = reprisal.damage(strong, me.hp, HER_HP)
        if evis and me.n == 2:
            strong = eviscerate.RIP_DAMAGE
        if thrown:
            strong = harpoon.DAMAGE[me.n-1]
            attack = attacks.replace(attack, freeze=harpoon.STOPS[me.n-1]*RATE, shake=harpoon.SHAKES[me.n-1], foe="knock")
        if hoists:
            part = me.n > 1
            strong = hoist.DAMAGE[part]
            attack = attacks.replace(attack, freeze=hoist.STOPS[part]*RATE, shake=hoist.SHAKES[part], foe="knock")
        if reel:
            strong = reel_in.DAMAGE[me.n]
            attack = attacks.replace(attack, freeze=reel_in.STOPS[me.n]*RATE, shake=reel_in.SHAKES[me.n], foe="knock")
        if me.weapon == "Sword":             # Greatsword already has its own heavier slam; the Dual Blades never crack the ground
            impact = attacks.replace(impact, slam=.5 if not me.after(me.nth) else 0)
        feet = None if attack.ranged else (x + way*-5, round(y))
        cracks = impact.slam >= .5 and not attack.ranged
        off, low = attack.far, 0             # where the swing goes
        if main:
            off, low = self.ahead(main)
        elif me.tilt:
            turn = math.radians(me.tilt)
            radius = me.spacing(me.tilt)
            off, low = radius*math.cos(turn), -radius*math.sin(turn)
        if not (fan or sweeping or slam or ring or hoists or drive):
            hit = [main] if main else []
        pins = me.skill and me.skill.pin
        if pins:
            if step is me.steps[-2]:         # the weapon comes out of everybody who is on it
                hit = [m for m in me.stuck if m in self.alive()]
            else:
                hit = me.stuck = [m for m in self.in_line(main, me.skill.pierces) if self.hits(m)]
                main = main if main in hit else next(iter(hit), None)
            if not hit:
                self.let_go()
        if not attack.ranged and not locked and not (fan or sweeping or slam or ring or hoists or drive):
            several = me.nth+1 in SEVERAL.get(me.weapon, ())
            hit += [m for m in self.alive() if m is not main and
                    (several and self.touched(m) or cracks and self.shaken(m, off+impact.at[0]-8, low, impact.slam))]
        if not (pins or drive or marking):   # (whoever Home Run drives along gets hit by the one in front)
            if hoists and me.n > 1:          # (nor does it miss whoever they fall on)
                self.sure = [m for m in hit if m is not me.prey]
            hit[:] = [m for m in hit if self.hits(m)]        # (in place: a slam still has to stun them)
            if main not in hit:
                main = None                  # (its crack goes into the ground)
            if not hit and (reel or hoists):
                self.let_go()
            elif not hit and thrown and me.n == 1:
                me.cast.hooked = False       # the spear comes back alone
        if me.blood_swing:
            # Aim once in ground space, independently of the six character poses.
            dx, dy = self.ahead(me.prey, False) if me.prey is not None else (0, 0)
            if not (dx or dy):
                turn = math.radians(me.tilt)
                dx, dy = way*math.cos(turn), -math.sin(turn)
            angle = blindside.direction(dx, dy, GROUND_SCALE)
            self.blood_waves.append(blood_wave.Wave(self.now, (x, y), angle, name, attack, strong, hit))
            self.blood_waves[-1].missed = set()
            if hit:
                me.blood_price.recover(me, HER_HP)
        if not main:
            if cracks:                       # the ground takes it instead
                self.mark(attacks.Impact(slam=impact.slam*.8, at=impact.at), x + way*off, y+low, me.left, 0)
                self.dirt.throw(self.now, x + way*(off+impact.at[0]-8), round(y+low), impact, me.left, feet, .3)
                self.shake = attacks.Shake([v*.5 for v in attack.shake], self.now, 0, RATE)
                sound.play("hit", .6)
        if not hit:
            return
        if me.skill is weapon_skills.HOME_RUN and not drive:
            self.drive = home_run.Drive(me, main, self.alive(), ROOM, FOOT_RADIUS, self.now)
            self.dim = 1.
            self.jolt = attacks.Shake(attack.shake, self.clock, .11*RATE, RATE)
            self.flashes.clear()
            self.crit_band = None
            self.drive.flash = hit_effects.contact(impact, True)
            sound.play(cue)
            return
        cross = me.skill is weapon_skills.CROSS_ASSAULT
        crit = (evis and main.hp*5 < main.HP*2) or self.rng.random() < CRIT + (me.skill.crit if me.skill else 0)
        if cross:
            # Two independent damage events, one hit reaction and one camera kick.
            knife_crits = (crit, self.rng.random() < CRIT)
            crit = any(knife_crits)
        # Deadeye's contact weight is independent of the mark's damage roll.
        heavy_contact = crit or marking
        freeze = attack.freeze*(1.5 if heavy_contact and not (cross or evis) else 1)
        rest = max(.05, step.long-step.land)
        if freeze:
            me.frozen = freeze
            if not heavy_contact:
                self.shake = attacks.Shake(attack.shake, self.now, freeze, RATE)
        elif sweeping or ring or drive:
            self.shake = attacks.Shake(attack.shake, self.now, 0., RATE)
        elif crit and not slam:
            me.frozen = .05
        if heavy_contact:
            strength = tuple(max(floor, v*2) for floor, v in zip((3.2, 2.4), attack.shake))
            self.crit_shake = attacks.Shake(strength, self.now, max(.09, freeze), RATE)
        drained = 0
        lined = self.shove(hit) if me.weapon == "Spear" and not (pins or ring or thrown or hoists) else {}
        for mud in hit:
            if not pins or mud is hit[0]:    # (one roll for all on the spear, so that it always rises to its end)
                luck = self.rng.uniform(.85, 1.15)
            more = 1+me.skill.more*me.stuck.index(mud) if pins else 1
            base = home_run.LINE_DAMAGE if drive and mud is not main else strong
            damage = round(base*more*luck*(1.8 if crit else 1))
            if evis and me.n == 1:
                # Pin here until the rip. No spear pull or lethal damage floor.
                mud.settle()
                mud.thrown = None
                mud.rest = max(mud.rest, eviscerate.PLUNGE+.05)
            x1, y1 = spot(mud)
            if cross:
                knives = (round(strong*luck*(1.8 if knife_crits[0] else 1)),
                          round(strong*self.rng.uniform(.85, 1.15)*(1.8 if knife_crits[1] else 1)))
                damage = sum(knives)
                for side, amount, critical in zip((-1, 1), knives, knife_crits):
                    self.damage_number(x1, y1, side, True, amount, critical)
                    self.apply_venom(mud, amount)
            if sweeping:
                angle = math.atan2((y1-y)/GROUND_SCALE, x1-x)
                mud.throw(self.now, .24, 21*math.cos(angle), 21*GROUND_SCALE*math.sin(angle),
                          [m.solid for m in self.alive() if m is not mud])
                impact = attacks.replace(impact, cut=(math.degrees(angle)*.45, 26, 1.6))
            elif me.skill and me.skill.knock:  # out to where the weapon comes down
                far, low = KNOCKED.get((me.weapon, me.tilt)) or (me.spacing(0), 0)
                x1, y1 = mud.throw(self.now, me.skill.knock, x+way*far-x1, y+low-y1, [m.solid for m in self.alive() if m is not mud])
            elif pins and hit is me.stuck:   # everybody snaps onto it
                mud.along, (far, low) = skewered(me.tilt, hit.index(mud), len(hit))
                x1, y1 = mud.throw(self.now, .05, x+way*far-x1, y+low-y1, [m.solid for m in self.alive() if m not in hit])
            elif mud in lined:
                x1, y1 = lined[mud]
            if heavy_contact and mud is hit[0]:
                self.crit_band = self.now, y1-7
            # (who is on the spear lives until she pulls it out)
            holds = pins and hit is me.stuck or reel and me.n < 2 or thrown and me.n < (3 if me.cast.hooked else 2) or hoists and me.n == 1
            dealt = min(damage, mud.hp-1) if holds else damage
            if me.bloodbath.active(me.weapon, self.now):
                drained += min(mud.hp, dealt)
            if me.weapon == "Hammer" and me.basic_swing and self.now < me.heart_until and mud is main:
                self.pulses.append(seismic_heart.Pulse(self.now, x1, y1, damage, me.nth, attack))
            mud.take(dealt, attack, self.now, crit, rest, freeze)
            if not cross:
                self.apply_venom(mud, dealt)
            if hoists and mud is me.prey:
                mud.pin(self.now, hoist.STAB+.1 if me.n == 1 else hoist.SLAM if name == "hoist_slam" else 0.)
                if me.n == 1:                # clean onto it
                    far, low = self.ahead(mud)
                    i, j = hoist.STABBED[me.tilt][1]
                    x1, y1 = mud.throw(self.now, .05, way*(i-far), j-low, ())
                elif name != "hoist_slam":
                    self.flashes.append((weapon_skills.impale_contact(2, True, me.tilt), self.now, x1, y1, me.left, 0))
            if thrown:
                mud.pin(self.now, harpoon.HOLD if me.n == 1 and me.cast.hooked else harpoon.THROW if me.n == 1 else harpoon.HAUL+.1 if me.n == 2 and me.cast.hooked else 0.)
                if me.n == 2 and me.cast.hooked:                # to her, onto the line she looks along
                    far, low = self.ahead(mud)
                    i, j = harpoon.GAP[me.tilt]
                    me.cast.lands = self.now+harpoon.FLY
                    pulled = u, v = mud.throw(self.now, harpoon.FLY, way*(i-far), j-low, ())     # (past everybody)
                    self.dirt.throw(self.now+harpoon.FLY, u, round(v), attacks.Impact(earth=5, dust=1., way=90, spread=80), me.left)
                elif me.n > 1:               # out of them (as with Impale)
                    self.flashes.append((weapon_skills.impale_contact(3, True, me.tilt), self.now, x1, y1, me.left, 0))
            if reel:
                mud.pin(self.now, reel_in.HOLD if me.n < 2 else 0.)
                if me.n == 2 and mud.died is None:
                    mud.bleed(self.now, *me.skill.bleed, -way)
            if fan and mud.died is None:
                mud.blind_until = self.now+blindside.DURATION
            if me.skill and me.skill.stun and not slam and mud.died is None:
                mud.stun(self.now, me.skill.stun)
            elif me.stuns and mud.died is None:
                mud.stun(self.now, me.stuns)
            if mud is not main:              # (one crack, where the weapon comes down)
                impact = attacks.replace(impact, slam=0)
            if mud is not hit[0]:
                feet = None
            blunt = me.weapon in ("Hammer", "Barehanded")
            if cross:
                second = attacks.IMPACTS["twins_up"]
                second = attacks.replace(second, cut=(second.cut[0]+me.tilt, *second.cut[1:]),
                                         way=second.way+me.tilt)
                self.standard_contact(second, x1, y1, me.left, False, knife_crits[1], None, freeze)
            self.standard_contact(impact, x1, y1, me.left, blunt, knife_crits[0] if cross else heavy_contact, feet, freeze)
            if me.skill and me.skill.impact is None:
                me.frozen = max(me.frozen, me.skill.final_stop)
            elif me.skill:
                n = sum(s.land is not None for s in me.steps[:me.n])
                final = n == me.skill.hits-1
                fx = me.skill.impact(n, final, me.tilt)
                self.flashes.append((fx, self.now, x1, y1, me.left, 0))
                if me.skill.shake:
                    self.shake = me.skill.shake(self.now, n, final, me.tilt, me.left)
                if me.skill.pin and not final and mud.died is None:
                    mud.pin(self.now, me.skill.pin)
                    me.frozen = max(me.frozen, .1)
                    self.shake = attacks.Shake((1.4, .3), self.now, .1, RATE)
                if final and me.skill.pin:
                    mud.pinned_until = 0.
                if final and me.skill.pull:
                    mud.throw(self.now, .16, -way*me.skill.pull*math.cos(math.radians(me.tilt)),
                              me.skill.pull*math.sin(math.radians(me.tilt)), [m.solid for m in self.alive() if m not in hit])
                if final and me.skill.bleed and mud.died is None:
                    mud.bleed(self.now, *me.skill.bleed, -way)
                if final:
                    me.frozen = max(me.frozen, me.skill.final_stop)
            beside = me.tilt < 0 or ring and y1 > y+4 or (me.weapon in ("Greatsword", "Spear") and me.tilt > 0)
            if evis:
                side = -1 if me.n == 1 else 1
                self.damage_number(x1+side*10, y1, side, True, damage, crit)
            elif hoists and mud is not me.prey:      # (beside the number of who fell on them)
                self.damage_number(x1+way*8, y1+4, way, True, damage, crit)
            elif thrown:                     # (the second one where they come down, the third beside it)
                u, v = pulled if me.n == 2 and me.cast.hooked else (x1, y1)
                self.damage_number(u+way*(0, -5 if me.cast.hooked else 11, 11)[me.n-1], v, way, me.tilt < 0, damage, crit)
            elif reel:                       # (three in a row, next to each other)
                self.damage_number(x1+way*(-20 if me.tilt else -13, 0, 4 if me.tilt else 2)[me.n], y1+12*(me.tilt < 0 and me.n == 0), way, me.n == 1, damage, crit)
            elif not cross:
                self.damage_number(x1, y1, way, beside, damage, crit)
            if mud.died is not None:
                self.dirt.throw(mud.died, x1, round(y1), attacks.Impact(earth=12, way=90, spread=80), False)
                sound.play("home_squish")
        if drained > 0:
            me.hp = min(HER_HP, me.hp+drained*bloodbath.DRAIN)
            # Anchor at the attack pose, independent of subsequent movement.
            if step.pose is axe_spin:
                center, dy = AXE_SPIN_KEYS[me.tilt][1][:2]
                dx = center-8
            elif sweeping:
                dx, dy = reprisal.offset(me.tilt, me.n)
            elif me.tilt and name in reel_in.BARE[me.tilt]:
                dx, dy = reel_in.BARE[me.tilt][name][1:3]
            elif me.tilt:
                dx, dy = AXE_KEYS[me.tilt][name][-2:]
            else:
                dx, dy = attacks.posed(step.pose, "Axe")[1], 0
            me.bloodbath.burst(self.now, x+way*dx, y+dy)
        if me.skill and me.skill.blow:
            last = me.skill.out and me.step is [s for s in me.steps if s.land is not None][-1]
            for name, volume in me.skill.out if last else (() if me.cast.hooked else me.skill.out) if thrown and me.n == 2 else me.skill.blow:
                sound.play(name, volume)
            sound.play(cue, me.skill.own)
        else:
            if not slam:
                sound.play(cue)
            sound.play("hit")
        if heavy_contact:
            sound.play("crit")

    def shove(self, hit):
        """A thrust guides everybody it hits onto its own line, and out to its
        point if they are too close, one behind the other. Returns where each of
        them will be, as spot() does."""
        me = self.clest
        u, v = spear_axis(me.tilt)
        x, y = spot(me)
        solids = [m.solid for m in self.alive() if m not in hit]
        found, along = {}, me.spacing(me.tilt)
        for mud in sorted(hit, key=lambda m: self.ahead(m)[0]*u+self.ahead(m)[1]*v):
            far, low = self.ahead(mud)
            along = max(along, far*u+low*v)
            x1, y1 = spot(mud)
            found[mud] = mud.throw(self.now, SHOVE, x+(-1 if me.left else 1)*along*u-x1, y+along*v-y1, solids)
            along += SKEWER[me.tilt][-1]     # (room for the next one)
        return found

    def in_line(self, main, most):
        """Whom a thrust at somebody goes through, from her outwards: main, and
        at most so many in all that stand along the same line."""
        found, (u, v) = [], spear_axis(self.clest.tilt)
        for mud in self.alive():
            far, low = self.ahead(mud)
            along, beside = far*u+low*v, abs(low*u-far*v)
            if mud is main or LINE[0] < along <= LINE[1] and beside <= LINE[2]:
                found.append((mud is not main, along, mud))
        found = sorted(found, key=lambda one: one[:2])[:most]
        return [mud for _, _, mud in sorted(found, key=lambda one: one[1])]

    def let_go(self):
        """Nobody is on her weapon, so there is nothing to pull out."""
        me = self.clest
        me.steps = (*me.steps[:me.n+1], me.steps[-1])

    def touched(self, mud):
        """Whether the second half of her slash goes over somebody's body."""
        return self.overlaps(self.clest.touch(), *self.ahead(mud))

    @staticmethod
    def overlaps(mask, far, low):
        body = pygame.mask.Mask((16, 14), True)
        at = CORNER[0]+8+round(far)-8, CORNER[1]+15+round(low)-13
        return mask.overlap_area(body, at) >= 5

    def shaken(self, mud, off, low, slam):
        """Whether somebody stands around a crack: a flat circle, bigger for a harder slam."""
        far, down = self.ahead(mud)
        wide = 14 + 14*slam
        return math.hypot((far-off)/wide, (down-low)/(wide*.55)) <= 1

    def damage_number(self, x, y, way, beside, damage, crit, color="white"):
        x += (way*17 if beside else 0) + random.uniform(-5, 5)
        y += (-12 if beside else -19) + random.uniform(-3, 3)
        self.pops.append({"text": str(damage), "fg": "yellow" if crit else color, "crit": crit,
                          "time": 1., "t0": time.monotonic(), "spot": (x, y)})

    def standard_contact(self, impact, x, y, left, blunt, crit, feet, freeze):
        """Contact and debris are independent of a skill's custom animation."""
        if blunt or impact.cut:
            fx = hit_effects.contact(impact, blunt)
            self.flashes.append((fx, self.now, x, y, left, 0))
        else:
            self.mark(impact, x, y, left, freeze)
        offset = (impact.at[0]-8)*(-1 if left else 1)
        self.dirt.throw(self.now + freeze/RATE, x+offset, round(y), impact, left, feet,
                        1. if crit else attacks.CALM)

    def mark(self, impact, x, y, left, freeze):
        """The white of a hit, on whoever stands at (x, y)."""
        fx = attacks.Effect(lambda o, i, j, t, aim: impact.flash(o, i, j, t, 0), attacks.IMPACT)
        self.flashes.append((fx, self.now, x, y, left, freeze))

    def hold(self, weapon):
        """She takes this weapon as soon as her swing is over."""
        me = self.clest
        if weapon != (me.wanted or me.weapon):
            self.auto_target = self.seeking = me.queued_skill = None
            me.wanted = weapon if weapon != me.weapon else None
            sound.play("inventorySwitch")

    def switch(self):
        """To the other of her two weapons."""
        me = self.clest
        self.hold(me.secondary if (me.wanted or me.weapon) == me.primary else me.primary)

    def casting(self):
        """Whether she gives herself a buff, or prepares a skill that stops time:
        then the world waits for her."""
        me = self.clest
        if me.skill is weapon_skills.HOIST:
            return self.lifted() is not None
        if me.skill is weapon_skills.ARROW_RAIN:
            return me.step.what == "prepare"
        if me.skill and me.skill.stops_time:
            return bool(me.chain) and all(s.land is None for s in me.steps[:me.n+1])
        return bool(me.skill and me.skill.cast_pose)

    def lifted(self):
        """Whom she has overhead on her spear right now."""
        me = self.clest
        up = me.skill is weapon_skills.HOIST and me.step and me.step.pose is hoist.hoist_over
        return me.prey if up else None

    def update(self, dt, right=0, down=0, steer=None):
        """right, down: -1, 0 or 1 each. steer: the exact direction, from a stick."""
        self.steer = steer or (right, down)
        if self.drive:
            self.clock += dt
            if self.drive.advance(dt):
                drive, self.drive = self.drive, None
                self.dim = 0.
                self.skid = home_run.Skid(drive, self.now, self.dirt, Chip, Puff, EARTH)
                self.land(self.clest.step, drive)
            return
        self.dim = min(1, self.dim+dt/.1) if self.casting() else max(0, self.dim-dt/.2)
        self.clock += dt
        waiting = self.clest.queued_skill or self.seeking and self.seeking[2]
        if (right or down) and not waiting:          # (a skill she is about to cast keeps its target while she walks)
            self.unlock_melee()
        if self.hitstop > 0:
            self.hitstop -= dt
            if self.pending_slam and self.hitstop <= 1e-9:
                self.hitstop = 0.
                sx, sy, victims = self.pending_slam
                self.pending_slam = None
                self.slam_wave = self.now, sx, sy
                for mud in victims:
                    if mud.died is None:
                        mud.stun(self.now, weapon_skills.GROUND_SLAM.stun)
            if self.hitstop <= 0 and self.barrier_catch:
                if self.clest.answers in self.alive():
                    self.answer()
                else:
                    self.barrier_catch = False
                    self.clest.answers = None
                    self.stop()
            return
        self.own += dt
        waits = self.casting()
        if not waits:
            self.now += dt
        self.held = right, down
        me = self.clest
        if me.down is not None and self.now >= me.down:
            me.hp, me.sp, me.down = HER_HP, HER_SP, None
            self.hold(me.primary)
            self.muds, self.petals, self.coming = [], [], []     # from the first wave again
            self.wave, self.break_at = 0, self.now+WAVE_BREAK
        if me.down is None and not waits:
            self.recover(REGEN*dt)
        me.shown_hp += (me.hp-me.shown_hp)*min(1, dt*9)
        me.shown_sp += (me.sp-me.shown_sp)*min(1, dt*9)
        previous = self.target
        self.lock(dt)
        if previous is not self.target and me.queued_skill and not me.queued_skill.cast_pose:
            me.queued_skill = None
        if self.seeking and (self.seeking[0] is not self.target or (right or down) and not self.seeking[2]):
            self.seeking = self.auto_target = None
        if self.auto_target is not self.target:
            self.auto_target = None
        self.fight(dt, right, down)
        if self.pending_slam or self.drive:
            return
        if self.fissure and not waits:
            self.update_fissure()
        if self.pulses and not waits:
            self.update_pulses()
        if self.ricochet and not waits:
            self.update_ricochet()
        if self.rain and not waits:
            self.rain_hits()
        self.swordfall_hits()
        if self.blood_waves and not waits:
            self.wave_hits()
        if me.echoes and not waits:
            self.echo_hits()
        if self.cross_trails and self.now-self.cross_trails.start >= self.cross_trails.ends[-1]:
            self.cross_trails = None
        if me.wanted and (not me.chain or me.step.what == "recover"):
            if me.chain:
                self.stop()
            me.weapon, me.wanted, me.opened, me.effects = me.wanted, None, -9., []
        if not me.chain and self.seeking:
            self.seek(dt)
        elif not me.chain:
            if right or down:
                me.away, me.heading = down < 0, -TILT*down
            me.move(dt, *self.steer, ROOM, speed=WALK, solids=[m.solid for m in self.alive()])
        elif me.chain.ranged and not waits:
            self.shoot(dt, right, down)
        if waits:
            return
        for mud in self.muds:
            resting = mud.strike is None
            if mud.update(dt, self.now, self.rng, [me, *self.alive()], me if me.down is None else None, self.now >= self.turn):
                if mud.SHOOTS:
                    self.petals.append(Petal(mud, me, self.now))
                    sound.play("whoosh", .6)
                else:
                    self.struck(mud)
                    if mud.HEAVY and self.hitstop <= 0:
                        self.thud(mud)
            if self.hitstop > 0:
                break
            hurts = mud.bled(self.now)
            self.apply_venom(mud, hurts)
            poison = mud.poison_tick(self.now)
            if hurts or poison:
                x, y = spot(mud)
                if hurts:
                    self.damage_number(x, y, 0, False, hurts, False, "red")
                if poison:
                    self.damage_number(x, y, 1, True, poison, False, "green")
                if mud.died is not None:
                    self.dirt.throw(mud.died, x, round(y), attacks.Impact(earth=12, way=90, spread=80), False)
                    sound.play("home_squish")
            if resting and mud.strike is not None:
                self.turn = self.now+MUD_GAP
        if self.hitstop <= 0:
            self.petal_hits()
        # The last two frames of an incoming leap anticipate the catch. A miss costs nothing.
        if me.barrier.catch and self.clock-me.barrier.catch[0] >= PARRY_STOP+.4:
            me.barrier.catch = None
        if not self.barrier_ready() or self.hitstop:
            me.barrier.incoming = None
        else:
            coming = [(mud, mud.contact_at-mud.strike) for mud in self.alive() if mud.strike is not None and mud.strike >= mud.WIND]
            coming += [(petal, petal.due-self.now) for petal in self.petals if not petal.back]
            for mud, remaining in coming:
                if 0 < remaining <= 2*blade_barrier.FRAME:
                    me.barrier.prepare(self.own, mud, *self.catch_direction(mud), remaining)
                    break
            else:
                me.barrier.incoming = None
        self.waves()
        self.flashes = [f for f in self.flashes if (self.now-f[1])*RATE < f[0].long + f[5]]
        self.pops = [p for p in self.pops if time.monotonic()-p["t0"] < p["time"]]

    # ------------------------------------------------------------ the waves
    def next_wave(self, n):
        """Who comes in wave n: whoever is new first, the rest by chance."""
        first, more = WAVE_POINTS
        left = first + more*n
        new = [kind for kind, (_, since) in PRICES.items() if since == n]
        found = []
        while left > 0:
            can = [kind for kind, (price, since) in PRICES.items() if since <= n and price <= left]
            if not can:
                break
            kind = next((k for k in new if k in can and k not in found), None) or self.rng.choice(can)
            found.append(kind)
            left -= PRICES[kind][0]
        self.rng.shuffle(found)
        return found

    def recover(self, part):
        """So much of all her HP and SP comes back."""
        me = self.clest
        me.hp, me.sp = min(HER_HP, me.hp+HER_HP*part), min(HER_SP, me.sp+HER_SP*part)

    def waves(self):
        """Clears away the dead, and brings the next enemy or the next wave."""
        me = self.clest
        self.muds = [m for m in self.muds if m.died is None or self.now-m.died <= MUD_GONE]
        if me.down is not None:
            return
        here = sum(m.died is None for m in self.muds)
        if not here and not self.coming:
            if self.break_at is None:        # that was the last one
                self.break_at = self.now+WAVE_BREAK
                self.recover(WAVE_HEAL)
            elif self.now >= self.break_at:
                self.wave += 1
                self.best = max(self.best, self.wave)
                self.coming, self.break_at = self.next_wave(self.wave), None
                self.next_at = self.called = self.now
            return
        first, more, most = WAVE_CROWD
        if self.coming and self.now >= self.next_at and here < min(most, first + more*(self.wave-1)):
            self.arrive(self.coming[-1])

    def arrive(self, kind):
        """One more enemy, somewhere with room and not right next to her."""
        me = self.clest
        spots = [(self.rng.uniform(1.5, TILES-1.5), self.rng.uniform(1.5, TILES-1.5)) for _ in range(16)]
        occupied = [me.solid, *(m.solid for m in self.muds if m.died is None)]
        spots = [p for p in spots if not any(s.hits(*p, FOOT_RADIUS) for s in occupied)
                 and 4 < math.dist(p, (me.a, me.b)) < 10]
        if not spots:
            return                           # (next frame, then)
        room = lambda p: min((math.dist(p, (m.a, m.b)) for m in self.muds), default=0.)
        mud = KINDS[kind](*max(spots, key=room), self.now)
        mud.HP = mud.hp = mud.shown_hp = round(mud.HP*(1+WAVE_HP*(self.wave-1)))
        mud.DAMAGE = tuple(round(v*(1+WAVE_DAMAGE*(self.wave-1))) for v in mud.DAMAGE)
        self.muds.append(mud)
        self.coming.pop()
        self.next_at = self.now+ARRIVE

    # ------------------------------------------------------------ the picture
    def look(self, w, h, dt):
        """How big an art pixel is, and where the meadow's far corner goes."""
        px = max(2, round(h/VIEW))*self.controls.ZOOM
        if self.scaled is None or self.scaled[0] != px:
            self.scaled = px, pygame.transform.scale(self.ground, [v*px for v in self.ground.get_size()])
            self.painter = Painter(SimpleNamespace(cw=2*px, ch=4*px))        # (it draws the numbers)
            for color in ("white", "yellow", "red"):
                for ch in "0123456789":      # now, not in the middle of a fight
                    self.painter.digit(ch, rgb(color), 1)
            self.camera = None
        x, y = spot(self.clest)
        want = []
        for at, size, room, least in zip((self.origin[0]+x, self.origin[1]+y-8), self.ground.get_size(), (w/px, h/px), self.controls.FOLLOW):
            over = max(least, (size-room)/2 + 16)
            want.append(min(over, max(-over, at-size/2)))
        if self.camera is None:
            self.camera = want
        self.camera = [a + (b-a)*min(1, dt*5) for a, b in zip(self.camera, want)]
        gw, gh = self.scaled[1].get_size()
        left, top = round((w-gw)/2 - self.camera[0]*px), round((h-gh)/2 - self.camera[1]*px)
        return px, left, top

    def shade(self, d, x, y, px, wide):
        if d is self.bright:
            return
        s = pygame.Surface((wide, 7), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 90), s.get_rect())
        d.blit(pygame.transform.scale(s, (wide*px, 7*px)), (x - wide*px//2, y - 4*px))

    def circle(self, d, x, y, px):
        """The red circle around the feet of her target, flat on the ground."""
        s = pygame.Surface((FOOT_WIDTH, FOOT_HEIGHT), pygame.SRCALPHA)
        pygame.draw.ellipse(s, RED, s.get_rect(), 1)
        ring = pygame.transform.scale_by(s, px)
        d.blit(ring, ring.get_rect(center=(x, y)))

    def draw_mud(self, d, mud, x, y, px, bare=False):
        """bare: without its shadow and its health."""
        dx, up, light, wide, high = mud.look(self.now)
        if self.drive and mud is self.drive.target:
            dx, up, light, wide, high = 0, 0, self.drive.age < .055, 1.2, .75
        if mud.died is not None and self.now-mud.died > .28:
            return
        if not bare:
            self.shade(d, x, y, px, round(14*min(1.4, wide)))
        if self.flare and mud is self.flare[4] and self.clock-self.flare[0] < .09:
            light = 1
        s = pygame.transform.flip(self.pictures[type(mud)], mud.left, False)
        bleeds = mud.wound and mud.died is None and (mud.wound[2] or self.now-mud.wound[3] < .4)
        if bleeds:
            wounds.flush(s, self.now-mud.wound[3])
        if light:
            s = s.copy()
            s.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
        bw, bh = max(1, round(16*wide)), max(1, round(16*high))
        s = pygame.transform.scale(pygame.transform.scale(s, (bw, bh)), (bw*px, bh*px))
        d.blit(s, (x + round(dx*px) - bw*px//2, y + round(1.5*px) - bh*px - round(up*px)))
        if bleeds:
            wounds.drip(d, x, y, px, self.now-mud.wound[3], mud.wound[4])
        if mud.died is None and self.now < mud.stunned_until:
            weapon_skills.stun_stars(d, x, y, px, self.now-mud.stunned_at)
        if mud.died is None and not bare:
            self.health(d, x, y, px, mud.shown_hp/mud.HP, (214, 74, 66))
            if self.now < mud.marked_until:
                hunters_mark.reticle(d, x, y-round(22+up)*px, px)
            if self.now < mud.blind_until:
                blindside.blind_icon(d, x, y, px)

    def health(self, d, x, y, px, part, color):
        """The bar below the feet of somebody who lost some."""
        if part < .995:
            bar = pygame.Rect(x-9*px, y+7*px, 18*px, 2*px)       # (below the circle)
            pygame.draw.rect(d, (20, 16, 18), bar.inflate(2*px//2, 2*px//2))
            pygame.draw.rect(d, color, (bar.x, bar.y, round(bar.w*part), bar.h))

    def draw_hurt(self, d, x, y, px):
        """Her, and for a moment after a hit white and trembling, like an enemy."""
        t = self.now-self.clest.hit
        if t < .16:
            x += px if int(t*30) % 2 else -px
        self.draw_clest(d, x, y, px, False)
        if t < .08:
            half = 60*px
            self.bright = s = pygame.Surface((2*half, 2*half), pygame.SRCALPHA)
            self.draw_clest(s, half, half, px, False)
            self.bright = None
            s.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
            d.blit(s, (x-half, y-half))

    def draw_harpoon(self, d, x, y, px, half):
        """The spear she threw. half: what is in front of whom it is in."""
        me = self.clest
        me.cast.draw(d, x, y, px, me.tilt, me.left, me.n, me.t/RATE, half, self.ahead(me.cast.mud), self.now)

    def draw_hoist(self, d, x, y, px, half, enchant=None):
        me, name = self.clest, self.clest.step.pose.__name__
        (who, dx, dy), *_ = hoist.pose(name, me.tilt)
        if not half:
            self.shade(d, x+(-dx if me.left else dx)*px, y+dy*px, px, 15)
        at = None
        if name != "hoist_over" and me.prey.died is None:
            far, low = self.ahead(me.prey)
            at = far, low-hoist.UP
        hoist.draw(d, x, y, px, name, me.tilt, me.left, leaning(who, me.tilt > 0), at, half, enchant)

    def draw_clest(self, d, x, y, px, over):
        """over: only the effects that go over everybody."""
        me = self.clest
        cx, cy = x-8*px, y-15*px             # the corner of her picture
        step = me.step
        charged = me.blood_price.active(me.weapon, self.now) or (me.blood_swing and step and step.what == "hit")
        def enchanted(sprite, scale):
            if me.weapon == "Hammer" and self.now < me.heart_until:
                return seismic_heart.hot(sprite, scale, int(self.own*8)%2)
            if charged or me.bloodbath.active(me.weapon, self.now):
                return blood_price.aura(sprite, scale, int(self.own*5)%2)
            return sprite

        for fx, when, aim, place in me.effects if d is not self.bright else ():
            if fx.under != over:
                i, j, left = cx, cy, me.left
                if place:
                    (u, v), left = spot(me), place[2]
                    i, j = cx + round((place[0]-u)*px), cy + round((place[1]-v)*px)
                attacks.glare(d, fx, me.clock-when+attacks.EARLY, i, j, px, aim, left)
        if me.skill is weapon_skills.BLINDSIDE and me.n < 2 and not over:
            self.shade(d, x, y, px, 15)
            body = leaning("dip" if not me.n else 2 if me.tilt else 3, me.tilt > 0)
            blindside.draw(d, x, y, px, me.tilt, me.left, me.n, me.t/RATE, body)
            return
        if me.skill is weapon_skills.EVISCERATE:
            if not over:
                self.shade(d, x, y, px, 15)
            eviscerate.draw(d, x, y, px, me.n, self.now-me.evis_pose_at, over)
            if not over:
                return
        if over:
            if me.skill is weapon_skills.HUNTERS_MARK and d is self.display:
                hunters_mark.bar(d, x, y, px, self.now-self.mark_start)
            if me.step and me.skill is weapon_skills.REEL_IN and me.n < 2 and me.prey in self.alive():
                (u, v), (i, j), (shake, up, *_) = spot(me), spot(me.prey), me.prey.look(self.now)
                reel_in.draw(d, x+round((i-u+shake)*px), y+round((j-v-up)*px), px, me.n == 1, me.tilt, me.left, enchanted)
            self.draw_boon(d, cx, cy, px)
            if self.now < self.venom_until:
                frame = int((weapon_skills.VENOM.duration+self.now-self.venom_until)*10)
                for i, dx in enumerate((-10, 8, -7, 11)):
                    rise = (frame+3*i) % 12
                    if rise < 9:
                        side = px*(2 if rise < 5 else 1)
                        box = pygame.Rect(x+dx*px, y-(2*rise+1)*px, side, side)
                        pygame.draw.rect(d, (68, 156, 36), box.inflate(2, 2))
                        pygame.draw.rect(d, (190, 255, 108), box)
            return
        if me.afterimage:
            when, start, weapon, pose, tilt, left = me.afterimage
            fade = 1-(self.now-when)/.14
            if fade <= 0:
                me.afterimage = None
            else:
                if tilt:
                    name = pose.__name__
                    ghost = axe_pose(name, tilt, px, left) if weapon == "Axe" else swing(name, weapon, tilt, px, left)
                    dx, dy = {"Greatsword": lambda: GREAT_POSES[tilt][name][5], "Hammer": lambda: HAMMERS[tilt][name][3]}.get(weapon, lambda: (0, 0))()
                    side, top = SIDE, ABOVE
                else:
                    ghost = attacks.scaled("pose", pose, weapon, px, left)
                    dx, dy = attacks.posed(pose, weapon)[1], 0
                    side, top = attacks.SIDE, attacks.TOP
                ghost = ghost.copy()
                ghost.fill((132, 206, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
                ghost.set_alpha(round(135*fade))
                a, b = spot(me)
                d.blit(ghost, (cx+round((start[0]-a+dx*(-1 if left else 1)-side)*px),
                               cy+round((start[1]-b+dy-top)*px)))
        if self.barrier_catch:
            # Only the pose borrows a sword. Equipment and skill bindings never change.
            if me.tilt:
                s = swing("parry_catch", "Sword", me.tilt, px, me.left)
                dx, dy = tilted("parry_catch", me.tilt)[4]
                side, top = SIDE, ABOVE
            else:
                s = attacks.scaled("pose", parry_catch, "Sword", px, me.left)
                dx, dy = attacks.posed(parry_catch, "Sword")[1], 0
                side, top = attacks.SIDE, attacks.TOP
            self.shade(d, x, y, px, 15)
            d.blit(s, (cx+(dx*(-1 if me.left else 1)-side)*px, cy+(dy-top)*px))
            return
        if step and step.pose in (hoist.hoist_stab, hoist.hoist_over, hoist.hoist_slam):
            self.draw_hoist(d, x, y, px, False, enchanted)
            return
        if step and me.skill is weapon_skills.HARPOON and me.n in (1, 2):
            keys = me.cast.keys(me.n, self.now)
            who, dx, dy = keys[me.tilt][:3]
            self.shade(d, x+(-dx if me.left else dx)*px, y+dy*px, px, 15)
            harpoon.her(d, cx, cy, px, me.tilt, me.left, keys, leaning(who, me.tilt > 0), enchanted)
            self.draw_harpoon(d, x, y, px, False)
            return
        if step and me.skill is weapon_skills.AFTERMATH and aftermath.angle(me.n) is not None:
            up, turned = aftermath.body(me.n)
            her = leaning("dip", up)
            self.shade(d, x, y, px, 15)
            aftermath.draw(d, cx, cy, px, me.n, me.left, pygame.transform.flip(her, True, False) if turned else her, enchanted)
            return
        if step and me.skill in weapon_skills.SLAMS and me.tilt:
            dx, dy = ground_slam.offset(me.tilt, me.n)
            self.shade(d, x+(-dx if me.left else dx)*px, y+dy*px, px, 15)
            who = ground_slam.BODY[me.n]
            body = leaning(-2 if me.tilt > 0 and who == "back" else who, me.tilt > 0)
            ground_slam.diagonal(d, cx, cy, px, me.tilt, me.left, me.n, body, me.weapon, enchanted)
            return
        if step and me.skill is weapon_skills.REPRISAL and me.tilt:
            dx, dy = reprisal.offset(me.tilt, me.n)
            self.shade(d, x+(-dx if me.left else dx)*px, y+dy*px, px, 15)
            who = reprisal.BODY[me.n]
            body = leaning(-2 if me.tilt > 0 and who == "back" else who, me.tilt > 0)
            reprisal.diagonal(d, cx, cy, px, me.tilt, me.left, me.n, body, me.weapon, enchanted)
            return
        if step and me.cast_pose():
            s = enchanted(me.cast_pose()(me.tilt > 0, me.n, px, me.left), px)
            self.shade(d, x, y, px, 15)
            d.blit(s, (cx - attacks.SIDE*px, cy - attacks.TOP*px))
            return
        if step and me.weapon == "Barehanded" and me.tilt:
            s = punch_pose(step.pose.__name__, me.tilt, px, me.left)
            self.shade(d, x, y, px, 15)
            d.blit(s, (cx - SIDE*px, cy - ABOVE*px))
            return
        if step and me.weapon == "Axe" and (me.tilt or step.pose is axe_spin):
            if step.pose is axe_spin:
                s = axe_spin_picture(min(17, int(18*me.t/step.long)), px, me.left, me.tilt)
            else:
                s = axe_pose(step.pose.__name__, me.tilt, px, me.left)
            self.shade(d, x, y, px, 15)
            d.blit(enchanted(s, px), (cx - SIDE*px, cy - ABOVE*px))
            return
        if step and me.weapon == "Bow":      # (her steps, while she walks and aims)
            cy -= round(me.lift()*2*px)
        reloading = step and me.weapon == "Bow" and step.pose.__name__ not in BOW_POSES
        if reloading and me.tilt:
            frame = 12
            if me.tilt > 0:
                if step.pose is poses.bow_reach:
                    frame = 0
                elif step.pose is poses.bow_nock and not me.skill:
                    frame = 5 if me.t < .04 else 9 if me.t < .08 else 12
            s = angled_reload(step.pose, me.tilt, px, me.left, me.bow_angle, frame)
            self.shade(d, x, y, px, 15)
            d.blit(s, (cx - SIDE*px, cy - ABOVE*px))
            return
        if step and not reloading and (me.weapon in ("Bow", "Dual Blades") or me.tilt or step.pose.__name__ in ("sword_back", "sword_round")):
            name = step.pose.__name__
            if me.weapon == "Bow":
                s = bow_pose(name, me.tilt, px, me.left, me.bow_angle)
            else:
                s = swing(name, me.weapon, me.tilt, px, me.left)
            up = 0
            if me.weapon == "Hammer":
                (dx, dy), up = HAMMERS[me.tilt][name][3:]
            elif me.weapon == "Greatsword":
                dx, dy = GREAT_POSES[me.tilt][name][5]
            elif me.weapon == "Spear":
                dx, dy = SPEAR_POSES[me.tilt][name][-1]
            elif me.weapon == "Bow":
                dx, dy = bow_shift(name, me.tilt)
            else:
                dx, dy = TWINS[me.tilt][name][3] if me.weapon == "Dual Blades" else tilted(name, me.tilt)[4]
            x, y, cx, cy = (v + off*px for v, off in ((x, dx*(-1 if me.left else 1)), (y, dy), (cx, dx*(-1 if me.left else 1)), (cy, dy)))
            self.shade(d, x, y, px, 15)
            d.blit(enchanted(s, px), (cx - SIDE*px, cy - (ABOVE+up)*px))
            return
        if step:
            s = attacks.scaled("pose", step.pose, me.weapon, px, me.left)
            dx = attacks.posed(step.pose, me.weapon)[1]*(-1 if me.left else 1)
            self.shade(d, x+dx*px, y, px, 15)
            d.blit(enchanted(s, px), (cx - attacks.SIDE*px + dx*px, cy - attacks.TOP*px))
            return
        self.shade(d, x, y, px, 15)
        if me.moving:
            s = behind(me.weapon, px, me.left, False) if me.away else on_her_way(me.weapon, px, me.left)
            strides.draw(d, enchanted(s, px), me, cx + 8*px, cy + 16*px, px, attacks.SIDE, attacks.TOP)
            return
        s = behind(me.weapon, px, me.left) if me.away else attacks.scaled("rest", None, me.weapon, px, me.left)
        s = enchanted(s, px)
        cx, cy = cx - attacks.SIDE*px, cy - attacks.TOP*px
        nod = px if not me.moving and math.sin(self.now*2.4) > .3 else 0        # breathing
        feet = (attacks.TOP+13)*px
        if nod:
            d.blit(s, (cx, cy+feet-nod), (0, feet-nod, s.get_width(), nod))
        d.blit(s, (cx, cy-nod), (0, 0, s.get_width(), feet))
        d.blit(s, (cx, cy+feet), (0, feet, s.get_width(), s.get_height()-feet))

    def draw_boon(self, d, cx, cy, px):
        """The look of her boon once, then a light around her until it is over."""
        me, boon = self.clest, self.boon()
        if not boon or me.weapon not in PARRIES:         # (it does nothing for the others)
            return
        start, look = me.boons[boon]
        t = self.own-look
        if t < boon_looks.LONG:
            cast = me.cast_pose()
            pose = me.step.pose if me.step and not me.tilt else None
            s = boon_looks.glow(boon.status, int(t*boon_looks.RATE), 1, None if cast else pose, cast,
                                me.n if cast else 0, me.away, px, me.left)
            if me.step or not me.moving:
                d.blit(s, (cx - attacks.SIDE*px, cy - attacks.TOP*px))
            else:                            # (it goes along with her walk)
                strides.place(d, s, me, cx + 8*px, cy + 16*px, px, (attacks.SIDE+8)*px, (attacks.TOP+16+strides.up(me))*px)
        if boon.guaranteed or t > boon_looks.LONG*.8:
            half = 64                        # her picture alone, in art pixels
            self.bright = big = pygame.Surface((2*half*px, 2*half*px), pygame.SRCALPHA)
            self.draw_clest(big, half*px, half*px, px, False)
            self.bright = None
            s = boon_looks.around(pygame.transform.scale(big, (2*half, 2*half)), me.weapon, t,
                                  boon.long-(self.now-start), boon_looks.boons.STATUSES[boon.status][1],
                                  steady=boon.guaranteed)
            d.blit(pygame.transform.scale(s, big.get_size()), (cx+(8-half)*px, cy+(15-half)*px))

    def draw_petals(self, d, x0, y0, px):
        for petal in self.petals:
            petal.draw(d, x0, y0, px, self.now)

    def draw_flashes(self, d, x0, y0, px):
        for fx, when, x, y, turned, _ in self.flashes:
            attacks.glare(d, fx, (self.now-when)*RATE, x0 + round((x-8)*px), y0 + round((y-15)*px), px, None, turned)

    def draw(self, dt=1/60):
        d = self.display
        w, h = d.get_size()
        d.fill(PAPER)
        px, left, top = self.look(w, h, dt)
        d.blit(self.scaled[1], (left, top))
        if self.flare:                       # the ground goes dark behind a parry
            t = self.clock-self.flare[0]
            dark = max(0, min(1, 1-(t-PARRY_STOP)/.25))
            if dark:
                d.fill([round(255-v*dark) for v in DIM], special_flags=pygame.BLEND_RGB_MULT)
            if t >= CLASH[self.flare[5]].long:
                self.flare = None
        x0, y0 = left + self.origin[0]*px, top + self.origin[1]*px
        self.view = x0, y0, px
        at = lambda who: (x0 + round(spot(who)[0]*px), y0 + round(spot(who)[1]*px))
        # (her weapon is never behind an enemy: while she attacks she is drawn after them)
        for wave in self.blood_waves:
            wave.draw_ground(d, x0, y0, px)
        if self.fissure:
            self.fissure.draw(d, x0, y0, px, self.now)
        for pulse in self.pulses:
            pulse.scar.draw(d, x0, y0, px, self.now)
        if self.skid and not self.skid.draw(d, x0, y0, px, self.now):
            self.skid = None
        if not self.drive and self.target in self.muds and self.target.died is None and self.target is not self.lifted():
            self.circle(d, *at(self.target), px)
        if self.wake:
            self.wake.run(self.now, self.dirt, Chip, Puff, EARTH)
            if not self.wake.draw(d, x0, y0, px, self.now):
                self.wake = None
        if self.slam_wave:
            when, sx, sy = self.slam_wave
            elapsed = self.now-when
            if elapsed < 2*ground_slam.FRAME:
                wave = ground_slam.wave(elapsed >= ground_slam.FRAME, GROUND_SCALE, px)
                d.blit(wave, wave.get_rect(center=(x0+round(sx*px), y0+round(sy*px))))
            else:
                self.slam_wave = None
        # Eviscerate draws the body behind the victim and both knives over it.
        front = self.clest.skill is not weapon_skills.EVISCERATE
        # Keep the solid angled hammer head visible through its own impact.
        hammer_over_flash = (self.clest.skill is weapon_skills.FAULT_LINE and
                             self.clest.tilt and self.clest.n in (2, 3))
        crowd = sorted([self.clest, *self.muds], key=lambda who: math.inf if who is self.clest and (who.step and front or self.dim) else spot(who)[1])
        behind = -math.inf
        for who in crowd:                    # from back to front, the dirt between them
            floor = math.inf if who is self.clest and self.dim else max(behind, spot(who)[1])
            self.dirt.draw(d, x0, y0, px, self.now, lambda t, a=behind, b=floor: (a <= t.depth < b))
            behind = floor
            if who is self.clest:
                if self.dim:                 # all of it but her
                    self.draw_petals(d, x0, y0, px)
                    d.fill([round(255-v*self.dim) for v in DIM], special_flags=pygame.BLEND_RGB_MULT)
                if self.drive:
                    tx, ty = at(self.drive.target)
                    self.draw_mud(d, self.drive.target, tx, ty, px)
                    if self.drive.age < .11:
                        attacks.glare(d, self.drive.flash, self.drive.age*RATE, tx-8*px, ty-15*px, px, None, who.left)
                if self.flare:               # behind her, so that her face and the blade stay clear
                    when, x, y, turned, _, how = self.flare
                    attacks.glare(d, CLASH[how], self.clock-when, x0 + round((x-8)*px), y0 + round((y-15)*px), px, None, turned)
                who.barrier.draw(d, *at(who), px, self.own, self.clock, False)
                for echo in who.echoes:
                    echo.draw(d, x0, y0, px, self.now, False, GREAT_POSES)
                who.bloodbath.draw(d, x0, y0, px, self.now, False)
                if hammer_over_flash:
                    self.draw_flashes(d, x0, y0, px)
                self.draw_hurt(d, *at(who), px)
                for echo in who.echoes:
                    echo.draw(d, x0, y0, px, self.now, True, GREAT_POSES)
            elif who is not self.lifted() and not (self.drive and who is self.drive.target):
                self.draw_mud(d, who, *at(who), px)
        for mud in sorted(self.alive(), key=lambda m: spot(m)[1]):
            if self.now < mud.pinned_until and mud is not self.lifted():  # once more over the spear, that goes in and comes out behind it
                self.draw_mud(d, mud, *at(mud), px, True)
                me, name = self.clest, self.clest.step and self.clest.step.pose.__name__
                if me.tilt and name in ("impale_drive", "impale_brace"):
                    dx, dy = SPEAR_POSES[me.tilt][name][-1]
                    x, y = at(me)
                    cut = mud.along + (BRACED if name == "impale_brace" else 0)
                    d.blit(skewer(name, me.tilt, cut, px, me.left), (x+((-dx if me.left else dx)-8-SIDE)*px, y+(dy-15-ABOVE)*px))
        me = self.clest
        if self.lifted():
            i, j = hoist.RAISED[1]
            x, y = at(me)
            self.draw_mud(d, self.lifted(), x+(-i if me.left else i)*px, y+(j+hoist.UP)*px, px, True)
        elif me.step and me.step.pose in (hoist.hoist_stab, hoist.hoist_slam) and self.now < me.prey.pinned_until and me.prey.died is None:
            self.draw_hoist(d, *at(me), px, True)
        if me.step and me.skill is weapon_skills.HARPOON and me.n in (1, 2) and self.now < me.cast.mud.pinned_until and me.cast.mud.died is None:
            if me.n == 1 or me.cast.hooked:
                self.draw_harpoon(d, *at(me), px, True)
        self.dirt.draw(d, x0, y0, px, self.now, lambda t: t.depth >= behind)
        self.draw_clest(d, *at(self.clest), px, True)
        if not self.dim:
            self.draw_petals(d, x0, y0, px)
        self.clest.bloodbath.draw(d, x0, y0, px, self.now, True)
        self.clest.barrier.draw(d, *at(self.clest), px, self.own, self.clock, True)
        for wave in self.blood_waves:
            wave.draw(d, x0, y0, px)
        if self.ricochet:
            self.ricochet.draw(d, x0, y0, px, self.now)
        if self.controls.HP_ON_HER:
            self.health(d, *at(self.clest), px, self.clest.shown_hp/HER_HP, (112, 196, 92))
        if self.crit_band:
            when, level = self.crit_band
            hit_effects.crit_band(d, y0+round(level*px), px, self.now-when)
        if not hammer_over_flash:
            self.draw_flashes(d, x0, y0, px)
        if self.cross_trails:
            self.cross_trails.draw(d, self.now, x0, y0, px)
        if self.rain:
            self.rain.draw(d, x0, y0, px, self.now)
        if self.volley:
            self.volley.draw(d, self.now, x0, y0, px)
        area = d.get_rect()
        for pop in self.pops:
            x, y = pop["spot"]
            self.painter.pop(d, area, {**pop, "x": (x0+x*px)/(2*px), "y": (y0+y*px)/(4*px)}, self.now, dt)
        off = self.jolt and self.jolt.at(self.clock)
        if off is None:
            self.jolt = None
            off = self.crit_shake and self.crit_shake.at(self.now)
        if off is None:
            self.crit_shake = None
            off = self.shake and self.shake.at(self.now)
        if self.volley and self.volley.frame(self.now) < len(swordfall.SHAKE):
            off = swordfall.SHAKE[self.volley.frame(self.now)]
        if self.fissure and not self.casting() and self.hitstop <= 0:
            rumble = self.fissure.shake(self.now)
            if rumble:
                off = tuple(a+b for a, b in zip(off or (0, 0), rumble))
        if off:
            old = d.copy()
            d.fill(PAPER)
            d.blit(old, [round(v*px*SHAKE) for v in off])
        self.words(d, w, h)

    def font(self, size, bold=False):
        if (size, bold) not in self.fonts:
            own = os.path.join(HERE, "fonts", f"CascadiaMono-{'Bold' if bold else 'Regular'}.ttf")
            if os.path.exists(own):          # (only in the phone's app)
                self.fonts[size, bold] = pygame.font.Font(own, round(size*.86))
                return self.fonts[size, bold]
            self.fonts[size, bold] = pygame.font.SysFont("cascadiamono,consolas,dejavusansmono,monospace", size, bold)
        return self.fonts[size, bold]

    def wave_words(self, d, w, h, size):
        """The wave in the corner, and in big letters when one begins or ends."""
        left = len(self.coming) + sum(m.died is None for m in self.muds)
        x = size
        for text, bold, color in ((f"Wave {self.wave}" if self.wave else "Get ready", True, YELLOW),
                                  (f"{left} left" if left else "", False, WHITE),
                                  (f"best {self.best}" if self.best > 1 else "", False, GRAY)):
            if text:
                pic = self.font(size, bold).render(text, True, color)
                d.blit(pic, (x, size))
                x += pic.get_width() + size
        big = None
        if self.clest.down is not None:
            big = f"She fell in wave {self.wave}"
        elif self.break_at is not None:
            big = f"Wave {self.wave} cleared" if self.wave else None
        elif self.now-self.called < 1.4:
            big = f"Wave {self.wave}"
        if big:
            for off, color in ((max(2, size//7), PAPER), (0, WHITE)):
                pic = self.font(size*3, True).render(big, True, color)
                d.blit(pic, ((w-pic.get_width())//2 + off, h//5 + off))

    def parry_words(self):
        """(her chance to parry now, whether something raises it), or None if her weapon can't."""
        now = self.clest.wanted or self.clest.weapon
        chance = self.parry_chance(now)
        return (f"parry {chance:.1%}".replace(".0%", "%"), chance > PARRY) if now in PARRIES else None

    def words(self, d, w, h):
        size = self.controls.text_size(h)
        self.wave_words(d, w, h, size)
        self.controls.draw(self, d, w, h, size)

    # ------------------------------------------------------------ the window
    def open(self):
        own = self.controls.open(self)
        if own:
            return own
        if self.full:                        # at the screen's own size, so nothing gets scaled
            return pygame.display.set_mode(pygame.display.get_desktop_sizes()[0], pygame.FULLSCREEN)
        return pygame.display.set_mode(self.size, pygame.RESIZABLE)

    def screen(self):
        """From full screen to a window and back."""
        if not self.full:
            self.size = self.display.get_size()
        self.full = not self.full
        self.display = self.open()

    def event(self, event):
        """Returns False once it is over."""
        if event.type == pygame.QUIT:
            return False
        return self.controls.event(self, event)

    def run(self):
        clock = pygame.time.Clock()
        while True:
            dt = min(.05, clock.tick(60)/1000)
            if not all([self.event(e) for e in pygame.event.get()]):
                pygame.quit()
                return
            if self.controls.paused(self):
                self.controls.draw_paused(self)
                pygame.display.flip()
                continue
            self.update(dt, *self.controls.way(self))
            self.draw(dt)
            pygame.display.flip()


if __name__ == "__main__":
    if os.name == "nt":                               # else Windows scales it up, blurred
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    if "mobile" in sys.argv[1:]:                      # as on a phone, in a window of that shape; the mouse is a finger
        from window import touch_controls
        pygame.display.init()
        wide, high = pygame.display.get_desktop_sizes()[0]
        wide = min(1600, round(wide*.94), round(high*.86*20/9))
        Fight((wide, round(wide*9/20)), controls=touch_controls.Touch()).run()
    else:
        Fight(full=True).run()
