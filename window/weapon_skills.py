"""Real-time weapon skills. The battle owns input, targeting and damage."""
import math
from dataclasses import dataclass, replace
from typing import Callable

import pygame

from . import aftermath, arrow_rain, attacks, blindside, blood_price, bloodbath, cross_assault, eviscerate, ground_slam, harpoon, hoist, home_run, hunters_mark, poses, reel_in, reprisal, ricochet, seismic_heart, sword_cast, swordfall, twin_cast


@dataclass(frozen=True)
class Boon:
    """What a self-cast leaves on her for a while."""
    status: str           # Its look, one of effects/boons.py
    long: float           # Seconds, from the end of the cast (the world waits for it)
    guaranteed: bool = False
    parry: float = 0.     # Added to the chance to parry, if her weapon can


# What a skill costs, of the 100 SP she has (Fight.most_sp). The longer its
# cooldown, the more. Normal attacks are free.
SP_COST = {
    "Riposte": 18, "Perfect Guard": 16, "Blade Barrier": 20, "Bloodrush": 8, "Swordfall": 18,
    "Cross Assault": 9, "Eviscerate": 14, "Blindside": 12,
    "Blood Price": 16, "Phantom Edge": 20, "Reprisal": 16, "Ground Slam": 14,
    "Bloodbath": 22, "Reel In": 14, "Stunning Lunge": 8, "Seismic Heart": 22, "Fault Line": 14, "Home Run": 14,
    "Impale": 10, "Aftermath": 16, "Harpoon": 12, "Hoist": 14,
    "Ricochet": 12, "Deadeye": 9, "Hunter's Mark": 12, "Arrow Rain": 16,
    "Venom": 20,
}


@dataclass(frozen=True)
class WeaponSkill:
    name: str
    build: Callable       # (skill, normal steps, tilt) -> steps
    impact: Callable      # (hit number, final hit, tilt) -> Effect
    hits: int = 1
    speed: float = 1.
    single_target: bool = True
    final_stop: float = 0.
    shake: Callable = None
    lunge: float = 0.       # Maximum travel in art pixels; it ends right beside the target
    knock: float = 0.       # The hit throws the target to where the weapon lands, in so many seconds
    stun: float = 0.        # Real seconds after contact
    force: attacks.Impact = None
    damage: float = None
    crit: float = 0.        # Added to the chance of a critical hit, for each hit
    interrupts_recovery: bool = False
    cooldown: float = 4.  # Seconds from the start of the cast
    cast_pose: Callable = None  # Self-cast diagonal frames, in real seconds
    boon: Boon = None
    rush: str = None        # Sound as it starts, instead of the whoosh of its hits
    blow: tuple = ()        # Sounds of a hit, (name, volume)
    out: tuple = ()         # The same for the last hit, if it has others
    own: float = .4         # and how loud the weapon's own hit is under them
    near: tuple = None      # How far from the target she strikes (level, up, down), instead of her weapon's own distance
    pin: float = 0.         # Every hit but the last keeps the target on the weapon, so many real seconds at most
    pierces: int = 1        # (with pin) It goes through so many that stand in line
    more: float = 0.        # and each takes that much more damage than the one before, the last one the most
    pull: float = 0.        # The last hit pulls it so many art pixels toward her
    bleed: tuple = None     # The last hit leaves it Bleeding: (damage each second, seconds)
    stops_time: bool = False    # The world stands still until its first hit pose, as for a self-cast
    power: float = 0.       # An arrow of this strength instead of her weapon's (normal ones have .75 and 1.25)
    level: bool = False     # cast_pose is also for when she looks straight ahead

    @property
    def sp(self):
        return SP_COST[self.name]

    def __post_init__(self):
        if self.cooldown < 0:
            raise ValueError("A weapon skill cooldown cannot be negative")
        if self.hits < (0 if self.cast_pose else 1) or self.speed <= 0:
            raise ValueError("Invalid weapon skill hit count or speed")


def axis(tilt):
    a = math.radians(tilt)
    return math.cos(a), -math.sin(a)


def rush_slash(n, tilt):
    """The long crescents are visual only. Each has its own one-pixel edge."""
    ax, ay = axis(tilt)
    lane = n % 3
    shear = (-3, 3, 0)[lane]

    def draw(o, x, y, t, aim):
        tail = max(0, (t-.15)/.23)
        head = min(1, .16+t/.078)
        if tail >= head:
            return
        points = {}
        for i in range(241):
            part = i/240
            q = tail+(head-tail)*part
            if n % 2:
                q = 1-q
            a = math.radians(-106+207*q)
            u, v = math.cos(a), math.sin(a)
            thickness = 3.1*math.sin(math.pi*part)**.68*(1-.65*tail)
            for k in range(round(thickness*3)+1):
                d = k/3
                along = 1+5*lane+(20-d)*u+shear*v
                across = (20+lane*2-d)*v
                xx = 8+along*ax-across*ay
                yy = 8+along*ay+across*ax
                core = d < thickness*.57
                color = (255, 255, 255) if core else (165, 217, 255)
                if t > .16:
                    color = (168, 220, 255) if core else (98, 161, 214)
                if t > .29:
                    color = (106, 168, 215)
                points[x+round(xx), y+round(yy)] = color
        for a, b in points:
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                if (a+dx, b+dy) not in points:
                    o.set_at((a+dx, b+dy), (33, 59, 88))
        for xy, color in points.items():
            o.set_at(xy, color)

    return attacks.Effect(draw, .38, True)


def rush_steps(skill, normal, tilt):
    """Alternate the two existing cuts. Only the last cut has a recovery."""
    steps = []
    for n in range(skill.hits):
        load, hit, recover = normal[n % len(normal)]
        steps.append(replace(load, long=load.long/skill.speed))
        steps.append(replace(hit, long=hit.long/skill.speed, land=hit.land/skill.speed,
                             fx=(rush_slash(n, tilt),)))
    steps.append(replace(recover, long=recover.long/skill.speed))
    return tuple(steps)


def sword_rush_steps(skill, normal, tilt):
    """The same with the Sword: down and up in turn, without the cut from behind."""
    cuts = {step.pose.__name__: steps for steps in normal for step in steps if step.what == "hit"}
    return rush_steps(skill, (cuts["sword_cut"], cuts["sword_rise"]), tilt)


class RushKick:
    def __init__(self, now, n, last, tilt, left):
        self.now, self.up, self.last = now, n % 2, last
        self.ax, self.ay = axis(tilt)
        self.sign = -1 if left else 1

    def at(self, now):
        t = (now-self.now)/(.165 if self.last else .082)
        if t >= 1:
            return None
        kick = (1-t)**1.55*math.cos(t*math.pi*(5 if self.last else 3))
        dx = kick*(1.55 if self.last else .83)
        dy = kick*(-.9 if self.up else 1.65 if self.last else .76)
        return self.sign*(dx*self.ax-dy*self.ay), dx*self.ay+dy*self.ax


def rush_contact(n, last, tilt):
    angle = math.radians((33 if last else (-48 if n % 2 else 54))-tilt)
    duration = .25 if last else .145

    def draw(o, x, y, t, aim):
        q = t/duration
        if q >= 1:
            return

        def point(a, d, w):
            c, s = math.cos(a), math.sin(a)
            return round(x+8+c*d-s*w), round(y+8+s*d+c*w)

        def shard(a, lo, hi, w, color):
            mid = lo+.44*(hi-lo)
            pygame.draw.polygon(o, color, [point(a, lo, 0), point(a, mid, w),
                                           point(a, hi, 0), point(a, mid, -w)])

        size = 22 if last else 16
        if q < .7:
            length = size*(.84+.4*min(1, q*4))
            wide = (3.1 if last else 2.35)*(1-q/.7)
            shard(angle, -length, length, wide+1, (124, 17, 46))
            shard(angle, -length+1, length-1, wide+.45, (255, 56, 72))
            shard(angle, -length+3, length-3, wide*.72, (255, 249, 195))
            if q < .28:
                shard(angle+1.57, -9, 9, 1.5, (255, 244, 174))
        for j in range(12 if last else 7):
            a = angle+math.pi*(j % 2)+.19+math.sin(43*j+3*n)*1.19
            d = 3+(size+4)*(1-(1-q)**2)*(.56+.42*abs(math.sin(j*7.6)))
            v = point(a, d, 0)
            color = (255, 92, 51) if j % 3 else (255, 221, 112)
            pygame.draw.line(o, color, v, point(a, d+5*(1-q), 0), 1)
            if q < .58:
                o.set_at(v, (255, 250, 205))

    return attacks.Effect(draw, duration)


def lunge_steps(skill, normal, tilt):
    # Skip the sweep itself. Contact goes directly to its first recovery pose.
    load, _, sink, recover = normal[0]
    return (replace(load, long=.15, fx=()),
            replace(sink, what="hit", land=0., long=.45-skill.final_stop, fx=()),
            replace(recover, long=.18))


def swung_lunge(load, contact, land):
    """The same with a weapon that has no such recovery pose: the names of the
    pose she loads in, the one it strikes in and the one she ends in."""
    def build(skill, normal, tilt):
        poses = {step.pose.__name__: step for steps in normal for step in steps}
        return (replace(poses[load], what="prepare", long=.15, fx=()),
                replace(poses[contact], what="hit", land=0., long=.45-skill.final_stop, fx=()),
                replace(poses[land], what="recover", long=.18, fx=()))
    return build


def blunt_contact(n, last, tilt):
    u, v = axis(tilt)

    def draw(o, x, y, t, aim):
        def project(a, b):
            return round(x+8+u*a-v*b), round(y+7+v*a+u*b)

        q = t/.30
        if q >= 1:
            return
        radius = 6+12*(1-(1-q)**2)
        for j in range(240):
            a = math.tau*j/240
            c, s = math.cos(a), math.sin(a)
            thickness = (5.3-1.5*c)*(1-q)**1.3
            edge = radius*(1+.036*math.sin(7*a)+.025*math.sin(11*a))
            if q > .35 and math.sin(6*a+1)+.6*math.cos(11*a) < (q-.65)*5:
                continue
            for k in range(round(thickness*2)+1):
                dist = edge-k*.5
                color = (255, 247, 204) if k < thickness*1.15 else (255, 174, 71)
                if q > .6:
                    color = (247, 170, 89)
                o.set_at(project(-5+4*q+dist*c*.88, dist*s), color)
        if q < .3:
            pygame.draw.circle(o, (255, 255, 234), project(-5, 0), round(7-q*20))
        for j in range(13):
            a = j*2.4
            dist = 8+(9+7*abs(math.sin(j*7)))*(1-(1-q)**3)
            at = project(-4+math.cos(a)*dist+5*q, math.sin(a)*dist*.84+4*q*q)
            size = 2 if j%3 == 0 and q < .6 else 1
            o.fill((255, 231, 151) if j%2 else (217, 134, 67), (*at, size, size))

    return attacks.Effect(draw, .30)


def stun_stars(d, x, y, px, elapsed):
    if elapsed < .12:
        return
    ring = pygame.Surface((32, 14), pygame.SRCALPHA)
    for k in range(3):
        a = elapsed*8.9 + math.tau*k/3
        i, j = round(16+8*math.cos(a)), round(7+2.4*math.sin(a))
        size = 2 if math.sin(a) > -.2 else 1
        for dx in range(-size-1, size+2):
            for dy in range(-size-1, size+2):
                dist = abs(dx)+abs(dy)
                if dist <= size:
                    ring.set_at((i+dx, j+dy), (255, 254, 180) if dist < 2 else (255, 186, 30))
                elif dist == size+1 and not ring.get_at((i+dx, j+dy)).a:
                    ring.set_at((i+dx, j+dy), (86, 50, 33))
    d.blit(pygame.transform.scale_by(ring, px), (x-16*px, y-27*px))


def lunge_shake(now, n, last, tilt, left):
    return attacks.Shake((2.2, 1.3), now, .09, attacks.SPEED)


# For an upgrade, use replace(BLOODRUSH, hits=4) without changing the base skill.
BLOODRUSH = WeaponSkill("Bloodrush", rush_steps, rush_contact, hits=3, speed=2., crit=.25,
                        final_stop=.085, shake=RushKick)
STUNNING_LUNGE = WeaponSkill("Stunning Lunge", lunge_steps, blunt_contact,
                             interrupts_recovery=True,
                             lunge=78.4, knock=.13, rush="lungeRush", blow=(("lungeHit", 1.), ("lungeSteel", .7)), stun=1.12, damage=24, final_stop=.13, shake=lunge_shake,
                             force=attacks.Impact((-55, 28, 2.), earth=10, sparks=4, way=14, at=(8, 8), spread=42))
RIPOSTE = WeaponSkill("Riposte", sword_cast.steps, None, hits=0, cooldown=12., cast_pose=sword_cast.tilted,
                      boon=Boon("Riposte", 8., parry=.3))
PERFECT_GUARD = replace(RIPOSTE, name="Perfect Guard", cooldown=10.,
                        boon=Boon("Perfect Guard", 2., guaranteed=True))
BLADE_BARRIER = replace(RIPOSTE, name="Blade Barrier", cooldown=15., boon=None)
# The same ones in other hands. A skill's cooldown goes by its name, so it is shared.
TWIN_RIPOSTE = replace(RIPOSTE, build=twin_cast.steps, cast_pose=twin_cast.tilted, level=True)
SWORD_BLOODRUSH = replace(BLOODRUSH, build=sword_rush_steps, speed=3.)     # (its cuts take longer)
AXE_LUNGE = replace(STUNNING_LUNGE, build=swung_lunge("axe_heave", "axe_chop", "axe_land"))
HAMMER_LUNGE = replace(STUNNING_LUNGE, build=swung_lunge("hammer_wind", "hammer_side", "hammer_land"),
                       blow=(("lungeHit", 1.),), own=1.)     # (blunt: no steel in it)
# weapon -> its main skill, then the second one
# ---------------------------------------------------------------- Impale
def impale_drive(p):
    """All of the shaft in front of her: the point comes out behind them."""
    attacks.pike(p.back, 19, 10, 0, 24, 13)
    attacks.grip(p, 18, 9)
    attacks.grip(p, 6, 9)
    return 4, 10, 0


def impale_brace(p):
    """She sits back against it, the spear is still in there."""
    attacks.pike(p.back, 20, 10, 0, 20, 16)
    attacks.grip(p, 19, 9)
    attacks.grip(p, 7, 9)
    return "low", 7, 0


def impale_rip(p):
    attacks.pike(p.back, 9, 9, 24, 9, 21)
    attacks.grip(p, 14, 6)
    attacks.grip(p, -6, 15)
    return "low", -8, 0


def impale_rest(p):
    """The point up and away from them."""
    attacks.pike(p.back, 17, 10, 58, 12, 15)
    attacks.grip(p, 16, 9)
    attacks.grip(p, 12, 15)
    return "dip", 0, 0


def impale_steps(skill, normal, tilt):
    load, _, recover = normal[0]
    streak = attacks.Effect(impale_streak(tilt), .15, tilt > 0)
    return (replace(load, pose=attacks.spear_haul, long=.36, fx=()),
            replace(recover, what="hit", pose=impale_drive, land=.03, long=.45, fx=(streak,)),
            replace(recover, what="prepare", pose=impale_brace, long=.26, fx=()),
            replace(recover, what="hit", pose=impale_rip, land=.02, long=.32, fx=()),
            replace(recover, what="recover", pose=impale_rest, long=.2, fx=()))


def impale_streak(tilt):
    u, v = axis(tilt and math.copysign(62, tilt))
    x0, y0, reach = (24, 10, 44) if not tilt else (17, -3, 40) if tilt > 0 else (17, 19, 40)

    def draw(o, x, y, t, aim):
        head, tail = min(1, t/.04), max(0, (t-.035)/.115)
        for k in range(round(tail*2*reach), round(head*2*reach)+1):
            thick = 2.6*math.sin(math.pi*(k/2/reach)**1.4)
            for n in range(-round(2*thick), round(2*thick)+1):
                color = attacks.WHITE if abs(n)/2 < max(1, thick-1) else attacks.BLUE
                o.set_at((round(x+x0+k/2*u-n/2*v), round(y+y0+k/2*v+n/2*u)), color)
    return draw


def impale_contact(n, last, tilt):
    """In: a flash where the point enters. Out: a few drops follow it. (Owner:
    less blood.)"""
    red, dark = (226, 60, 74), (150, 28, 48)
    long = .42 if last else .34
    u, v = axis(tilt)

    def draw(o, x, y, t, aim):
        q = t/long
        if q >= 1:
            return
        cx, cy = x+8, y+10
        if q < .32:
            size = (6 if last else 9)*(1-q/.32)
            for a, b in ((1, .22), (.22, 1)):
                pygame.draw.polygon(o, (255, 250, 225), [(cx-size*a, cy), (cx, cy-size*b), (cx+size*a, cy), (cx, cy+size*b)])
        for j in range(5 if last else 0):
            w = .45+.55*abs(math.sin(j*7.3))
            side = math.sin(j*4.1)
            far = 20*w*(1-(1-q)**2.2)    # an arc up and back, the way the point went
            i, k = cx-(6+far)*u-far*.4*side*v, cy-(6+far)*v+far*.4*side*u-.34*far+17*q*q
            if q > .62+.38*w:
                continue
            o.set_at((round(i), round(k)), red if q < .55 else dark)
    return attacks.Effect(draw, long)


IMPALE = WeaponSkill(
    "Impale", impale_steps, impale_contact, hits=2, damage=12, cooldown=6., near=(33, 33, 32),
    pin=.75, pierces=3, more=.5, pull=10, bleed=(3, 5), final_stop=.07,
    blow=(("impaleIn", 1.),), out=(("impaleOut", .8),), own=.45,
    force=replace(attacks.IMPACTS['spear_stab'], earth=2, dust=1.2, spread=20))


# ---------------------------------------------------------------- Deadeye
def deadeye_steps(skill, normal, tilt):
    """Her self-cast with the Bow, but the arrow flies at the end. All up to the
    release is in real seconds, because the world stands still."""
    cast = {step.pose: step for step in poses.of("Bow", True).steps}
    aim = next(s for s in normal[1] if s.what == "prepare")
    loose = next(s for s in normal[1] if s.what == "hit")
    end = normal[1][-1]

    def held(pose, long):
        return replace(cast[pose], what="settle", long=long)
    # (only a short beat at the quiver, and no arc for the hand on its way there)
    return (replace(held(poses.bow_reach, .1), fx=()), held(poses.bow_flourish, .42), held(poses.bow_nock, .2),
            held(poses.bow_level, .1), held(poses.bow_third, .1), held(poses.bow_most, .1),
            replace(aim, what="settle", pose=attacks.bow_aim, long=.36, fx=()),     # (Fight.enter() puts a star on the arrow's point)
            replace(loose, long=.34), replace(end, what="recover", long=.2))


def mark_steps(skill, normal, tilt):
    return hunters_mark.sequence(deadeye_steps(skill, normal, tilt))


RICOCHET = WeaponSkill("Ricochet", ricochet.steps, None, hits=ricochet.HITS, cooldown=7.)
DEADEYE = WeaponSkill("Deadeye", deadeye_steps, None, damage=24, crit=1., cooldown=4., stops_time=True,
                      power=1.6, final_stop=.12, force=replace(attacks.IMPACTS['bow_loose'], cut=(0, 20, 1.2), sparks=6))


ARROW_RAIN = WeaponSkill("Arrow Rain", arrow_rain.steps, None, hits=len(arrow_rain.ANGLES),
                         cooldown=10., damage=13, power=DEADEYE.power, force=DEADEYE.force,
                         cast_pose=arrow_rain.picture, level=True)

HUNTERS_MARK = WeaponSkill("Hunter's Mark", mark_steps, None, power=DEADEYE.power, damage=13,
                           cooldown=8., force=DEADEYE.force, final_stop=DEADEYE.final_stop)

BLOOD_PRICE = WeaponSkill("Blood Price", blood_price.steps, None, hits=0, cooldown=12.,
                          cast_pose=blood_price.tilted)
PHANTOM_EDGE = replace(BLOOD_PRICE, name="Phantom Edge", cooldown=14.)
GROUND_SLAM = WeaponSkill("Ground Slam", ground_slam.steps, None, single_target=False, damage=29,
                          cooldown=8., stun=2., force=ground_slam.CONTACT)
REPRISAL = WeaponSkill("Reprisal", reprisal.steps, None, single_target=False, damage=35,
                       cooldown=10., force=attacks.IMPACTS["great_round"])

FAULT_LINE = replace(GROUND_SLAM, name="Fault Line", damage=21, stun=0.)
SEISMIC_HEART = WeaponSkill("Seismic Heart", seismic_heart.steps, None, hits=0, cooldown=16.,
                            cast_pose=seismic_heart.tilted)
SLAMS = (GROUND_SLAM, FAULT_LINE)
HOME_RUN = WeaponSkill("Home Run", home_run.steps, None, damage=36, cooldown=8.)

DEFAULT_SKILLS = {"Sword": (RIPOSTE, SWORD_BLOODRUSH, PERFECT_GUARD), "Dual Blades": (BLOODRUSH, TWIN_RIPOSTE), "Greatsword": (STUNNING_LUNGE, REPRISAL, GROUND_SLAM),
                  "Axe": (AXE_LUNGE, REPRISAL, GROUND_SLAM), "Hammer": (HAMMER_LUNGE, GROUND_SLAM, HOME_RUN), "Spear": (IMPALE,), "Bow": (DEADEYE, RICOCHET, HUNTERS_MARK)}


SWORDFALL = WeaponSkill("Swordfall", swordfall.steps, None, hits=len(swordfall.HITS),
                        single_target=False, damage=12, cooldown=12., rush="whoosh")

CROSS_ASSAULT = WeaponSkill("Cross Assault", cross_assault.steps, None, hits=2, damage=12,
                            cooldown=5., lunge=70., final_stop=.10, force=attacks.IMPACTS['twins_down'])

EVISCERATE = WeaponSkill("Eviscerate", eviscerate.steps, None, hits=2, damage=10, cooldown=8.)

BLINDSIDE = WeaponSkill("Blindside", blindside.steps, None, single_target=False, damage=12, cooldown=8.)

BLOODBATH = WeaponSkill("Bloodbath", bloodbath.steps, None, hits=0, cooldown=16., cast_pose=bloodbath.tilted)

AFTERMATH = WeaponSkill("Aftermath", aftermath.steps, None, single_target=False, damage=30, cooldown=10.,
                        stops_time=True, final_stop=.09, force=aftermath.FORCE)

HARPOON = WeaponSkill("Harpoon", harpoon.steps(impale_rip, impale_rest), None, hits=3, cooldown=7.,
                      blow=(("impaleIn", 1.),), out=(("impaleOut", .8),), own=.45)

HOIST = WeaponSkill("Hoist", hoist.steps(impale_streak, impale_rip, impale_rest), None, hits=2, cooldown=8.,
                    single_target=False, near=hoist.NEAR, blow=(("impaleIn", 1.),), out=(("crash", .7),), own=.45)

REEL_IN = WeaponSkill("Reel In", reel_in.steps, None, hits=3, cooldown=8., bleed=(3, 5))

SKILL_POOL = {**DEFAULT_SKILLS, "Bow": (*DEFAULT_SKILLS["Bow"], ARROW_RAIN),
              "Greatsword": (*DEFAULT_SKILLS["Greatsword"], BLOOD_PRICE, PHANTOM_EDGE),
              "Hammer": (*DEFAULT_SKILLS["Hammer"], FAULT_LINE, SEISMIC_HEART),
              "Axe": (*DEFAULT_SKILLS["Axe"], REEL_IN, BLOODBATH),
              "Spear": (*DEFAULT_SKILLS["Spear"], AFTERMATH, HARPOON, HOIST),
              "Sword": (*DEFAULT_SKILLS["Sword"], BLADE_BARRIER, SWORDFALL),
              "Dual Blades": (*DEFAULT_SKILLS["Dual Blades"], CROSS_ASSAULT, EVISCERATE, BLINDSIDE)}


@dataclass(frozen=True)
class UniversalSkill:
    name: str
    cooldown: float
    duration: float

    @property
    def sp(self):
        return SP_COST[self.name]


VENOM = UniversalSkill("Venom", cooldown=16., duration=8.)
UNIVERSAL = "Universal"
SKILL_POOL[UNIVERSAL] = (VENOM,)
DEFAULT_SKILLS[UNIVERSAL] = (VENOM,)
