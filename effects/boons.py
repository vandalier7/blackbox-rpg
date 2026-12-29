"""What a good status looks like as it takes hold: one look per kind of help.

Each look is a function in LOOKS' style: look(body, t, color, bright), drawn
like any other effect (see body.py). STATUSES picks the look and the color for
each status. Whatever isn't listed gets buff.py's ring of light.
"""

import math
from .body import NIGHT, animate, mix, pulse, rgb, smooth
from .particles import DURATION

HEAD = .58                      # the share of the body the effects go easy on


def halo(body, reach):
    """{pixel beside the character: steps from it}, nothing under its feet."""
    kept = body.__dict__.setdefault("halos", {})
    if reach not in kept:
        found, edge, seen = {}, set(body.pixels), set(body.pixels)
        for step in range(1, reach+1):
            edge = {n for x, y in edge for n in ((x+1, y), (x-1, y), (x, y+1), (x, y-1))
                    if n not in seen and n[1] <= body.bottom}
            seen |= edge
            found.update((spot, step) for spot in edge)
        kept[reach] = found
    return kept[reach]


def calm(body, y):
    """How strong an effect may be on this row: gentle on the face."""
    return .35+.65*smooth((body.down(y)-HEAD+.1)/.2)


def shout(body, t, color, bright):
    """Waves in the character's own shape burst outwards."""
    glow = pulse(t, .12, .3)
    body.shade(lambda x, y: .5*glow*(1-body.down(y)))
    for x, y in body.pixels:
        body.mix((x, y), color, .6*glow*body.down(y))
    if t > .12:
        for x, y in body.outline:
            body.paint(x, y, bright if t < .4 else color)
    body.layer.opacity = 1-smooth((t-.8)/.2)
    for start in (.1, .3, .5):
        front = (t-start)/.42*9
        for spot, step in halo(body, 9).items():
            behind = front-step
            if 0 <= behind < 1.6 and step <= 9:
                body.paint(*spot, mix(bright if behind < .8 else color, NIGHT, step/9*.75))


def around(body, x, y, side=1):
    """Where a spot is on the way round the character: 0 at the feet, .5 over
    the head, on to 1 at the feet again (side -1: the other way round)."""
    centre = (body.top+body.bottom)/2
    return (math.atan2(side*(x-body.middle), y-centre)/math.tau) % 1


def ghost(body, dx, dy, tone):
    """The outline again, moved, wherever the character isn't."""
    for x, y in body.outline:
        spot = x+dx, y+dy
        if spot not in body.pixels and spot[1] <= body.bottom:
            body.paint(*spot, tone)


def surge(body, t, color, bright):
    """Power tears upwards: outlines leap off the body between rising streaks."""
    live = pulse(t, .1, .25)
    body.layer.opacity = 1-smooth((t-.8)/.2)
    for start in (.42, .22, .02, .62):
        age = (t-start)/.36
        if 0 <= age <= 1:
            rise = round(smooth(age)*9)
            for trail, dim in ((2, .75), (1, .5), (0, 0)):
                if rise > trail:
                    ghost(body, 0, trail-rise, mix(color, NIGHT, min(.9, dim*.6+age*.6)))
    for x, y in body.outline:
        body.mix((x, y), bright, live)
    span = body.tall+16
    for i, (side, start, length) in enumerate(((-3, 0, 9), (4, .08, 7), (-5, .24, 6), (2, .3, 10),
                                               (-2, .46, 7), (5, .5, 9), (3, .16, 5), (-4, .56, 6))):
        head = body.bottom-(t-start)/.34*(span+length)+length
        x = round(body.middle+(body.wide/2+abs(side))*(1 if side > 0 else -1))
        for k in range(length):
            y = round(head+k)
            if body.top-7 <= y <= body.bottom:
                body.paint(x, y, bright if k < 2 else color if k < length*.6 else mix(color, NIGHT, .5))


def stamp(body, t, color, bright):
    """Heavy copies of the outline drop onto the character, one after another."""
    body.layer.opacity = 1-smooth((t-.78)/.22)
    layers = 0
    for n, start in enumerate((0, .2, .4)):
        age = (t-start)/.17
        if age < 0:
            continue
        if age < 1:
            high = round((1-age*age)*11)
            for trail, dim in ((3, .7), (0, 0)):
                if high+trail:
                    ghost(body, 0, -high-trail, mix(bright if not trail else color, NIGHT, dim))
            continue
        layers += 1
        hit = max(0, 1-(age-1)/.75)              # it lands: a flash and a jolt along the ground
        if hit:
            for spot in body.outline:
                body.mix(spot, bright, hit)
            far = round(body.wide/2+1+(1-hit)*5)
            for k in range(3):
                for side in (-1, 1):
                    body.paint(round(body.middle+side*(far+k)), body.bottom, bright if k else color)
    dark = mix(color, NIGHT, .55)
    for spot, step in halo(body, 3).items():     # every layer makes the wall thicker
        if step <= layers:
            body.paint(*spot, dark if step == layers else color if step > 1 else bright)


def shell(body, t, color, bright):
    """A wall of light closes around the character's outline and locks."""
    lock = .55
    level = body.bottom+1-smooth(t/lock)*(body.tall+5)
    flash = max(0, 1-abs(t-lock-.06)/.12)
    body.layer.opacity = 1-smooth((t-.75)/.25)
    body.shade(lambda x, y: .4*pulse(t)*(1-flash))
    for spot in body.outline:
        body.mix(spot, bright if flash else color, max(flash, .45*pulse(t)))
    inner = mix(color, NIGHT, .45)
    for (x, y), step in halo(body, 4).items():
        if y < level or step == 1:
            continue
        if step == 4 and flash < .4:
            continue
        lit = y-level < 2 and t < lock or flash > .3
        body.paint(x, y, bright if lit and step < 4 else color if step == 3 else inner)


def sphere(body, t, color, bright):
    """A ball of glass forms around the character from the ground up. It is
    clearest in front and fades away behind their back."""
    body.layer.opacity = 1-smooth((t-.8)/.2)
    cx, cy = body.middle+body.facing, (body.top+body.bottom)/2-1
    size = max(body.wide, body.tall)/2+2.6       # snug: it ends right under the feet
    lock = .36
    level = 1-2.1*smooth(t/lock)                 # 1 its lowest point, -1 its top
    flash = max(0, 1-abs(t-lock-.04)/.1)
    glide = .16+.12*smooth((t-lock)/.4)          # where the shine sits on the curve
    for y in range(math.floor(cy-size), min(math.ceil(cy+size), body.bottom+1)+1):
        v = (y-cy)/size
        for x in range(math.floor(cx-size), math.ceil(cx+size)+1):
            u = (x-cx)/size*body.facing          # 1 in front, -1 behind
            far = math.hypot(u, v)               # 1 on the rim
            if far > 1.02 or v < level:
                continue
            front = smooth((u+.75)/1.35)         # nothing is left of it at the back
            rim = 0 if y > body.bottom else (1-far)*size      # (it stands flat on the ground)
            place = math.atan2(-v, u)/math.pi
            if rim < 1:
                body.paint(x, y, bright if front > (.5 if flash > .3 else .8) else color, front)
            elif 1.4 <= rim < 2.5 and abs(place-glide) < .1 and t > lock-.05:
                body.paint(x, y, "#ffffff", .9)
            elif rim < 2.2 and front > .35:
                body.paint(x, y, color, .6*front)
            else:                                # the glass: thicker towards the edge
                if (x, y) not in body.pixels or far > .8:
                    body.paint(x, y, color, (far**3*.42+.3*flash)*front)
    if t < lock and abs(level) < 1:              # the ring that draws it, round the body
        reach = size*math.sqrt(1-level*level)
        for k in range(round(reach*8)):
            turn = k/round(reach*8)*math.tau
            x, y = round(cx+reach*math.cos(turn)), round(cy+level*size+reach*.22*math.sin(turn))
            if math.sin(turn) > 0 or (x, y) not in body.pixels:
                front = smooth((math.cos(turn)*body.facing+1.1)/1.2)
                body.paint(x, y, bright if math.sin(turn) > 0 else color,
                           front if math.sin(turn) > 0 else .5*front)
    for x, y in body.outline:                    # its light falls on their front
        near = smooth(((x-body.middle)*body.facing/(body.wide/2)+.4)/1.4)
        body.mix((x, y), bright if flash > .3 else color, .6*near*pulse(t, .3))


def wind(body, t, color, bright):
    """Gusts race past and pull ghosts of the outline along."""
    live = pulse(t, .12, .3)
    body.layer.opacity = 1-smooth((t-.8)/.2)
    lean = math.sin(t*math.pi*2)
    for n, far in ((3, 7), (2, 4.5), (1, 2.2)):
        shift = round(far*lean)
        tone = mix(color, NIGHT, .2+.2*n)
        if shift:
            for x, y in body.outline:
                if (x+shift, y) not in body.pixels:
                    body.paint(x+shift, y, tone)
    for x, y in body.outline:
        body.mix((x, y), bright, .8*live)
    span = body.wide+16
    for i, (high, start, length) in enumerate(
            ((.95, 0, 9), (.7, .12, 7), (.5, .3, 8), (.82, .38, 10), (.12, .22, 6), (.6, .52, 7))):
        head = body.left-8+(t-start)/.36*(span+length)
        y = round(body.top+high*(body.tall-1))
        for k in range(length):
            x = round(head-k)
            if not body.left-8 <= x <= body.right+8:
                continue
            if (x, y) in body.pixels and i % 2:  # every other gust goes behind
                continue
            body.paint(x, y, bright if k < 2 else color if k < length*.6 else mix(color, NIGHT, .5))


def parry(body, t, color, bright):
    """A sharp edge whips once around the character and ends in a glint."""
    run = 1.7*(1-(1-t)**2)
    body.layer.opacity = 1-smooth((t-.8)/.2)
    for (x, y), step in halo(body, 5).items():
        behind = run-around(body, x, y, body.facing)          # turns since the edge passed here
        if behind < 0 or step < 2:
            continue
        thick = 3.6*max(0, 1-behind/.55)         # thin at its tail
        if step-2 < thick:
            body.paint(x, y, bright if behind < .13 or step == 2 and behind < .3
                       else color if behind < .32 else mix(color, NIGHT, .5))
    for x, y in body.outline:
        behind = run-around(body, x, y, body.facing)
        if behind > 0:
            body.mix((x, y), bright, max(0, 1-behind/.5))
    shine = 1-abs(t-.55)/.18
    if shine > 0:                                # the glint, before the face
        size = round(5*shine)
        cx, cy = body.right+2 if body.facing > 0 else body.left-2, body.top+1
        for k in range(-size, size+1):
            tone = bright if abs(k) < size*.7 else color
            body.paint(cx+k, cy, tone)
            body.paint(cx, cy+k, tone)
        if size > 2:
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                body.paint(cx+dx, cy+dy, color)


def thorns(body, t, color, bright):
    """A vine grows around the outline, then its thorns snap out."""
    grown, snap = smooth(t/.4), smooth((t-.38)/.1)
    body.layer.opacity = 1-smooth((t-.78)/.22)
    stem = mix(color, NIGHT, .4)
    line = [spot for spot, step in halo(body, 2).items() if step == 2]
    for x, y in line:
        place = around(body, x, y)
        if min(place, 1-place)*2 <= grown:
            tip = grown-min(place, 1-place)*2 < .08 and t < .4
            body.paint(x, y, bright if tip else color)
            if (x+y) % 3 == 0:
                body.paint(x, y, bright if tip else stem)
    if snap > 0:
        centre = (body.top+body.bottom)/2
        flash = t < .56
        length = round(5*snap)
        for i in range(12):
            turn = (i+.5)/12*math.tau
            dx, dy = math.sin(turn), math.cos(turn)
            x, y = max(line, key=lambda spot: ((spot[0]-body.middle)*dx+(spot[1]-centre)*dy)
                       - 2*abs((spot[0]-body.middle)*dy-(spot[1]-centre)*dx))
            for k in range(length):              # three wide at its root, one at its tip
                for side in ((-1, 0, 1) if k < 1 else (0,)):
                    px = round(x+dx*k+(side if abs(dy) >= abs(dx) else 0))
                    py = round(y+dy*k+(side if abs(dy) < abs(dx) else 0))
                    if (px, py) not in body.pixels and py <= body.bottom:
                        body.paint(px, py, bright if k >= length-(3 if flash else 1) else color)
    for spot in body.outline:
        body.mix(spot, stem, .7*pulse(t))


def gather(body, t, color, bright):
    """Rings in the character's shape close in from outside and soak into it."""
    body.layer.opacity = 1-smooth((t-.84)/.16)
    for start in (0, .18, .36):
        age = (t-start)/.36
        front = 10*(1-age)
        if 0 <= age <= 1:
            for spot, step in halo(body, 10).items():
                behind = step-front
                if 0 <= behind < 2.2:            # brighter the closer it gets
                    body.paint(*spot, mix(bright if behind < 1 else color, NIGHT, step/10*.7))
        soak = (t-start-.32)/.28                 # then it runs inwards
        if 0 <= soak <= 1:
            for x, y in body.pixels:
                left, right = body.edges(y)
                deep = min(x-left, right-x)
                near = abs(deep-soak*5)
                if near < 1.5:
                    body.mix((x, y), color, (1-soak)*(1-near/1.5)*calm(body, y))
            for spot in body.outline:
                body.mix(spot, bright, 1-soak)


def focus(body, t, color, bright):
    """Sights close in from all four corners and lock on."""
    lock = .45
    body.layer.opacity = 1-smooth((t-.8)/.2)
    gap = round(9*(1-smooth(t/lock)))+2
    held = t >= lock
    flash = held and (t-lock) % .16 < .08 and t < lock+.32
    body.shade(lambda x, y: .45*pulse(t)*(0 if held else 1))
    left, right = body.left-gap, body.right+gap
    top, low = body.top-gap+1, min(body.bottom, body.bottom+gap-2)
    arm = max(3, body.wide//4)
    for x, dx in ((left, 1), (right, -1)):
        for y, dy in ((top, 1), (low, -1)):
            for k in range(arm+1):
                tone = bright if k == 0 or flash else color
                body.paint(x+dx*k, y, tone)
                body.paint(x, y+dy*k, tone)
    if held:
        shine = 1-smooth((t-lock)/.45)
        for spot in body.outline:
            body.mix(spot, bright, shine)
        sweep = body.top+(t-lock)/.35*body.tall
        for x, y in body.pixels:
            if 0 <= sweep-y < 4:
                body.mix((x, y), color, .75*(1-(sweep-y)/4)*calm(body, y))


def fade(body, t, color, bright):
    """The character blurs: wavering doubles slide out to both sides and back."""
    live = pulse(t, .3, .35)
    body.shade(lambda x, y: .6*live*calm(body, y))
    body.layer.opacity = 1-smooth((t-.85)/.15)
    for far, dim in ((8, .6), (4, .15)):         # the faint, farther ones first
        for side in (-1, 1):
            for y in range(body.top, body.bottom+1):
                sway = 1.6*math.sin(y*.55+t*11+far)
                spot = body.edges(y)[side > 0]+side+round(side*(far*live+sway*min(1, live*2))), y
                if spot not in body.pixels:
                    body.paint(*spot, mix(bright if y % 5 < 2 else color, NIGHT, dim))
    for spot in body.outline:
        body.mix(spot, color, .8*live)


# Names match statuses.py; Ward and Regen are the battle's own.
STATUSES = {
    "Ward": (sphere, "#5cc8ff"), "Sanctuary": (sphere, "#ffd98a"),
    "Guarded": (shell, "#aebfd8"), "Braced": (shell, "#f0c04a"),
    "Steadfast": (shell, "#e8a33c"), "Cinder Guard": (shell, "#ff7a38"),
    "Fortress": (stamp, "#93a4c0"), "Hardened": (stamp, "#a9a49a"),
    "Iron Skin": (stamp, "#9fb6c9"), "Scale Ward": (stamp, "#3fb8a8"),
    "Barkhide": (stamp, "#a9713c"), "Bark Skin": (stamp, "#7fa03c"),
    "Roar": (shout, "#ff8a2e"), "Defiance": (shout, "#ef4a4a"),
    "Berserk": (surge, "#e8283c"), "Enraged": (surge, "#ff5a26"),
    "Last Stand": (surge, "#ff4f86"), "Kindled": (surge, "#ffb52e"),
    "Flame Edge": (surge, "#ff7a1f"),
    "Perfect Guard": (parry, "#ffca34"),
    "Riposte": (parry, "#9adcff"), "Counter": (parry, "#f7c948"),
    "Counterguard": (parry, "#f7c948"), "Deflect": (parry, "#c9b8ff"),
    "Thorn Coat": (thorns, "#6fcf4f"), "Thorn Armor": (thorns, "#c98a4a"),
    "Unbroken": (gather, "#ffc93c"), "Endure": (gather, "#f08a3c"),
    "Regen": (gather, "#5fdc7a"), "Regrowth": (gather, "#5fdc7a"),
    "Hasted": (wind, "#ffe05c"), "Evasive": (wind, "#b8f0e4"),
    "Hawk Eye": (focus, "#ff9b3d"),
    "Smoke": (fade, "#9aa3b5"), "Burrowed": (fade, "#b98a55"),
}


class Boon:
    """One status's effect, played like the modules are."""

    def __init__(self, look, color):
        self.look, self.color = look, color

    def play(self, view, who, *, color=None, duration=DURATION, intensity=5, sfx="buff"):
        if intensity <= 0:
            return
        color = color or self.color
        red, _, blue = rgb(color)                # warm light for warm colors
        bright = mix(color, "#fff0b0" if red-blue > 90 else "#ffffff", .62)
        animate(view, who, lambda body, t: self.look(body, t, color, bright), duration, sfx)


BOONS = {name: Boon(*made) for name, made in STATUSES.items()}
