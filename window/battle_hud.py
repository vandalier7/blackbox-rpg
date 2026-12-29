"""The battle UI of the real-time prototype (realtime.py): skills, SP and HP at
the bottom center, her weapons and buffs left of them, her target at the top.
Pine's part is not here yet. Every size is a multiple of f's text size, so it
fits any window. The layout is described in RTB_DESIGN.md."""
import math

import pygame as pg

from . import blood_price, bloodbath, phantom_edge, seismic_heart, skill_icons, weapon_skills, wield

INK, SLOT, EDGE = (12, 12, 14), (30, 32, 40), (84, 86, 98)
WHITE, GRAY, GOLD, RED = (230, 230, 232), (150, 150, 156), (246, 204, 92), (232, 84, 74)
SP, HP, FOE = (236, 192, 66), (92, 188, 108), (222, 80, 70)
_weapons = {}


def text(f, d, words, size, color, bold=False, **at):
    pic = f.font(max(9, round(size)), bold).render(words, True, color)
    r = pic.get_rect(**at)
    d.blit(pic, r)
    return r


def outlined(f, d, words, size, color, **at):
    """For words on top of a picture."""
    pic = f.font(max(9, round(size)), True).render(words, True, color)
    dark = f.font(max(9, round(size)), True).render(words, True, INK)
    r = pic.get_rect(**at)
    for i, j in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
        d.blit(dark, r.move(i, j))
    d.blit(pic, r)
    return r


def bar(f, d, r, now, most, color, words, size, edge=EDGE):
    pg.draw.rect(d, SLOT, r)
    pg.draw.rect(d, color, (r.x, r.y, round(r.w*max(0, min(1, now/most))), r.h))
    pg.draw.rect(d, edge, r, 2)
    outlined(f, d, words, size, WHITE, center=r.center)


def weapon(name, side):
    """The weapon alone, as she holds it at rest, as big as fits."""
    if (name, side) not in _weapons:
        back, front = wield.layers(name)
        whole = back.copy()
        whole.blit(front, (0, 0))
        # Its parts next to each other instead of around her: two knives, and the bow without its quiver.
        parts = sorted(pg.mask.from_surface(whole).connected_components(6), key=lambda one: -one.count())
        rects = [one.get_bounding_rects()[0] for one in parts[:2 if name == "Dual Blades" else 1]]
        if rects:
            alone = pg.Surface((sum(r.w for r in rects)+2*(len(rects)-1), max(r.h for r in rects)), pg.SRCALPHA)
            x = 0
            for r in sorted(rects, key=lambda one: one.x):
                alone.blit(whole, (x, (alone.get_height()-r.h)//2), r)
                x += r.w+2
            whole = pg.transform.scale_by(alone, max(1, side//max(alone.get_size())))
        else:
            whole = None                     # (bare hands)
        _weapons[name, side] = whole
    return _weapons[name, side]


def skill(f, d, r, one, key, size):
    """A slot: its key, what it costs, and how long until it is ready."""
    left = f.cooldown_left(one) if one else 0.
    short = bool(one) and f.clest.sp < one.sp
    if one:
        d.blit(skill_icons.icon(one.name, r.w), r)
        if short:
            shade = pg.Surface(r.size, pg.SRCALPHA)
            shade.fill((8, 8, 14, 150))
            d.blit(shade, r)
        if left:
            skill_icons.cooldown(d, r, left/one.cooldown)
    else:
        pg.draw.rect(d, SLOT, r)
    pg.draw.rect(d, GOLD if one and not left and not short else EDGE, r, 2)
    pad = max(3, size//4)
    outlined(f, d, key, size*.85, WHITE if one else GRAY, topleft=(r.x+pad, r.y+pad//2))
    if one:
        outlined(f, d, str(one.sp), size*.85, RED if short else GOLD, bottomright=(r.right-pad, r.bottom-pad//2))
    if left:
        outlined(f, d, f"{left:.1f}" if left < 3 else str(math.ceil(left)), size*1.3, WHITE, center=r.center)


def buffs(f):
    """[(skill name, how much of its time is left 0 to 1, how many uses are left or None)]"""
    me, now, found = f.clest, f.now, []
    names = {one.boon: one.name for pool in weapon_skills.SKILL_POOL.values() for one in pool if getattr(one, "boon", None)}
    for boon, (start, _) in me.boons.items():
        found.append((names.get(boon, ""), (start+boon.long-now)/boon.long, None))
    if me.barrier.blades:
        found.append(("Blade Barrier", 1., len(me.barrier.blades)))
    if me.blood_price.charges > 0:
        found.append(("Blood Price", (me.blood_price.until-now)/blood_price.DURATION, me.blood_price.charges))
    found += [("Seismic Heart", (me.heart_until-now)/seismic_heart.DURATION, None),
              ("Bloodbath", (me.bloodbath.until-now)/bloodbath.DURATION, None),
              ("Phantom Edge", (me.phantom_until-now)/phantom_edge.DURATION, None),
              ("Venom", (f.venom_until-now)/weapon_skills.VENOM.duration, None)]
    return [one for one in found if one[1] > 0]


def buff_row(f, d, x, y, side, size):
    for name, part, uses in buffs(f):
        r = pg.Rect(x, y, side, side)
        d.blit(skill_icons.icon(name, side), r)
        pg.draw.rect(d, EDGE, r, 1)
        pg.draw.rect(d, GOLD, (r.x, r.bottom-3, round(side*min(1, part)), 3))
        if uses is not None:
            outlined(f, d, str(uses), size*.8, WHITE, topright=(r.right-2, r.y))
        x += side+size//4


def statuses(mud, now):
    """[(words, color)] of what is on an enemy."""
    found = []
    if now < mud.marked_until:
        found.append((f"Marked {math.ceil(mud.marked_until-now)}", (255, 140, 110)))
    if now < mud.stunned_until:
        found.append(("Stunned", (246, 220, 120)))
    if now < mud.blind_until:
        found.append((f"Blind {math.ceil(mud.blind_until-now)}", (214, 178, 130)))
    if mud.wound and mud.wound[2]:
        found.append((f"Bleed {mud.wound[2]}", (240, 96, 96)))
    if mud.poison:
        found.append((f"Poison {mud.poison}", (150, 220, 90)))
    return found


def target(f, d, w, size):
    mud = f.target
    if mud is None or mud.died is not None:
        return
    name = text(f, d, mud.NAME, size*1.15, WHITE, True, midtop=(w//2, size//2))
    r = pg.Rect(0, name.bottom+size//4, size*18, round(size*1.1))
    r.centerx = w//2
    bar(f, d, r, mud.shown_hp, mud.HP, FOE, f"{mud.hp} / {mud.HP}", size*.8)
    x = r.x
    for words, color in statuses(mud, f.now):
        chip = f.font(max(9, round(size*.8)), True).size(words)[0] + size//2
        box = pg.Rect(x, r.bottom+size//3, chip, round(size*1.15))
        pg.draw.rect(d, INK, box)
        pg.draw.rect(d, color, box, 1)
        text(f, d, words, size*.8, color, True, center=box.center)
        x = box.right + size//3


def draw(f, d, w, h, size):
    me = f.clest
    now = me.wanted or me.weapon
    target(f, d, w, size)
    wide, tall = size*21, round(size*1.1)
    hp = pg.Rect((w-wide)//2, h-size//2-tall, wide, tall)
    sp = hp.move(0, -tall-size//4)
    refused = 0 <= f.own-f.denied < .35
    bar(f, d, sp, me.shown_sp, f.most_sp, RED if refused else SP, f"SP {int(me.sp)} / {f.most_sp}", size*.8, RED if refused else EDGE)
    bar(f, d, hp, me.shown_hp, f.most_hp, HP, f"HP {math.ceil(me.hp)} / {f.most_hp}", size*.8)
    side, gap = round(size*3.6), round(size*.5)
    y = sp.y-size//2-side
    for group, keys in ((now, f.skill_keys), (weapon_skills.UNIVERSAL, f.universal_keys)):
        skills = me.skills.get(group, ())
        x = (w - len(keys)*side - (len(keys)-1)*gap)//2
        for i, key in enumerate(keys):
            skill(f, d, pg.Rect(x+i*(side+gap), y, side, side), skills[i] if i < len(skills) else None,
                  pg.key.name(key[0]).upper(), size)
        y -= side+gap
    # Her weapons: the one in hand is the big one.
    big = pg.Rect(0, 0, size*5, size*5)
    big.bottomright = hp.left-size*2, hp.bottom-round(size*1.3)
    small = pg.Rect(0, 0, size*3, size*3)
    small.bottomright = big.left-gap, big.bottom
    other = me.secondary if now == me.primary else me.primary
    for name, box in ((now, big), (other, small)):
        pg.draw.rect(d, SLOT, box)
        pic = weapon(name, box.w-size)
        if pic:
            if name == other:
                pic = pic.copy()
                pic.fill((150, 150, 160, 255), special_flags=pg.BLEND_RGBA_MULT)
            d.blit(pic, pic.get_rect(center=box.center))
        else:
            text(f, d, "Fists", size*.8, GRAY, center=box.center)
        pg.draw.rect(d, WHITE if name == now else EDGE, box, 2)
    text(f, d, now, size*.9, WHITE, True, midtop=(big.centerx, big.bottom+size//5))
    text(f, d, "Q / E", size*.8, GRAY, midtop=(small.centerx, small.bottom+size//5))
    # What she has on her, above them.
    side = round(size*1.9)
    buff_row(f, d, small.x, big.y-size//2-side, side, size)
