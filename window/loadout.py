"""Paused RTB loadout. Mouse and keyboard share one slot and one candidate."""
import pygame as pg

import saving
from . import skill_icons, weapon_skills

SIZE = 840, 544
INK = (16, 17, 22)
TEXT = (238, 235, 222)
MUTED = (165, 169, 181)
GOLD = (248, 202, 99)
MINT = (125, 211, 179)
ROW = (31, 33, 41)
EDGE = (66, 66, 74)

HELP = {
    "Blindside": "Dust cone blinds enemies for 3s, giving their attacks a 50% chance to miss.",
    "Eviscerate": "Dash north, plunge and rip. Each hit always crits below 40% target HP.",
    "Cross Assault": "Dash to the target and strike with both knives. Each can CRIT.",
    "Venom": "For 8s, each hit or Bleed tick adds 3 Poison stacks. No stack limit.",
    "Riposte": "Gain 30 percentage points of Parry chance for 8 seconds.",
    "Perfect Guard": "Parry every incoming attack for 2 seconds.",
    "Blade Barrier": "Summon three floating swords. Each parries one attack, then vanishes.",
    "Bloodrush": "Strike three times in quick succession with increased CRIT chance.",
    "Swordfall": "Rain seven slashes on nearby enemies, pinning them in place.",
    "Blood Price": "Pay 15% HP. 3 swings in 8s gain +50% damage and waves. Heal 5% per landed swing.",
    "Phantom Edge": "For 6s, each basic echoes the previous combo swing at 40% damage. Sweep echoes Slam.",
    "Ground Slam": "Slam the ground and stun all enemies in the shockwave for 2s.",
    "Reprisal": "Sweep foes back. Missing HP boosts damage, peaking at half health.",
    "Stunning Lunge": "Rush to the target and stun it with a heavy blow.",
    "Bloodbath": "For 8s, Axe hits restore 2% of damage dealt as HP, up to full health.",
    "Reel In": "Throw the axe into the target, ram it, then rip the axe out. Inflicts Bleed.",
    "Seismic Heart": "For 8s, Hammer basics erupt after 0.45s for 50% damage. The finisher erupts wider.",
    "Fault Line": "Smash the ground. A fissure spreads for 2s, then erupts along its entire length.",
    "Home Run": "Drive an enemy along the ground. Everyone in its path takes damage when time resumes.",
    "Hoist": "Lift the target overhead on the spear and slam it down behind you, onto others.",
    "Harpoon": "Throw the spear through the target, pull it to you and rip the spear out.",
    "Aftermath": "Stop time and carve a circle around you. Everyone in it is hit at once.",
    "Impale": "Skewer up to three enemies in a line. Pull them in and inflict Bleed.",
    "Hunter's Mark": "1s draw, then fires. Only damage stops it. Attacks can't miss that foe for 6s.",
    "Arrow Rain": "Fire skyward. Four arrows strike random foes over 2s, prioritizing Hunter's Mark.",
    "Ricochet": f"Chain up to {weapon_skills.RICOCHET.hits} hits at 75% damage. Bounces speed up and favor new targets.",
    "Deadeye": "Stop time to aim, then fire a guaranteed critical shot.",
}


def bounds(display):
    w, h = display.get_size()
    scale = min(1.5, w/864, h/568, max(1., h/880))
    rect = pg.Rect(0, 0, max(1, round(840*scale)), max(1, round(544*scale)))
    rect.center = display.get_rect().center
    return rect


def restore(f, cycle):
    data = saving.load_rtb()
    me = f.clest
    names = []
    for name in (data.get("primary", data.get("weapon")), data.get("secondary"), *cycle):    # ("weapon": from before there were two)
        if name in cycle and name not in names:
            names.append(name)
    me.primary, me.secondary = names[:2]
    me.weapon = me.primary                   # every fight starts with it
    groups = data.get("skills")
    if not isinstance(groups, dict):
        return
    for group, pool in weapon_skills.SKILL_POOL.items():
        names = groups.get(group)
        if not isinstance(names, list):
            continue
        # Resolve shared names like Bloodrush to this weapon's own animation.
        available = {skill.name: skill for skill in pool}
        limit = len(f.universal_keys if group == weapon_skills.UNIVERSAL else f.skill_keys)
        equipped = [available.pop(name, None) if isinstance(name, str) else None
                    for name in names[:limit]]
        while equipped and equipped[-1] is None:
            equipped.pop()
        f.clest.skills[group] = tuple(equipped)


def save(me):
    groups = {group: [skill.name if skill else None for skill in skills]
              for group, skills in me.skills.items()}
    try:
        saving.save_rtb({"primary": me.primary, "secondary": me.secondary, "skills": groups})
    except OSError as error:
        print(f"Could not save RTB loadout: {error}")


def carry(f, weapon, role):
    """role: 0 for her primary weapon, 1 for the secondary. The one she already
    has in the other place changes places with it."""
    me = f.clest
    names = [me.primary, me.secondary]
    if weapon not in weapon_skills.SKILL_POOL or weapon == weapon_skills.UNIVERSAL or names[role] == weapon:
        return
    held = names.index(me.wanted or me.weapon)
    if weapon in names:
        names.reverse()
    else:
        names[role] = weapon
    me.primary, me.secondary = names
    f.hold(names[held])
    save(me)


def bindings(f):
    return f.universal_keys if f.edit_weapon == weapon_skills.UNIVERSAL else f.skill_keys


def controls(f, cycle):
    yield "done", None, pg.Rect(714, 12, 106, 32)
    x = 20
    for weapon in (*cycle, weapon_skills.UNIVERSAL):
        width = 24 + len(weapon)*9
        yield "weapon", weapon, pg.Rect(x, 56, width, 36)
        x += width + 2
    if f.edit_weapon != weapon_skills.UNIVERSAL:
        yield "carry", 0, pg.Rect(214, 101, 118, 32)
        yield "carry", 1, pg.Rect(338, 101, 136, 32)
    for i in range(len(bindings(f))):
        yield "slot", i, pg.Rect(20, 186+i*58, 334, 52)
    if slots(f)[f.edit_slot]:
        yield "clear", None, pg.Rect(20, 371, 158, 36)
    for i, _ in enumerate(weapon_skills.SKILL_POOL.get(f.edit_weapon, ())):
        yield "skill", i, pg.Rect(380, 186+i*46, 440, 43)


def slots(f):
    current = f.clest.skills.get(f.edit_weapon, ())
    return current + (None,)*(len(bindings(f))-len(current))


def hit(f, cycle, pos):
    area = bounds(f.display)
    x, y = (pos[0]-area.x)*840/area.w, (pos[1]-area.y)*544/area.h
    return next(((kind, value) for kind, value, r in controls(f, cycle)
                 if r.collidepoint(x, y)), (None, None))


def select(f, weapon, index):
    f.edit_weapon = weapon
    f.edit_slot = index = min(index, len(bindings(f))-1)
    pool = weapon_skills.SKILL_POOL.get(weapon, ())
    current = slots(f)[index]
    f.edit_choice = pool.index(current) if current else 0


def assign(f, choice):
    equipped = list(slots(f))
    i = f.edit_slot
    if choice and choice in equipped:
        equipped[equipped.index(choice)] = equipped[i]
    equipped[i] = choice
    while equipped and equipped[-1] is None:
        equipped.pop()
    f.clest.skills[f.edit_weapon] = tuple(equipped)
    save(f.clest)
    if f.edit_weapon == f.clest.weapon:
        if f.seeking and f.seeking[2] and f.seeking[2] not in equipped:
            f.seeking = None
        if f.clest.queued_skill not in equipped:
            f.clest.queued_skill = None


def event(f, cycle, e):
    pool = weapon_skills.SKILL_POOL.get(f.edit_weapon, ())
    if e.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
        kind, value = hit(f, cycle, e.pos)
        if e.type == pg.MOUSEMOTION:
            if kind == "skill":
                f.edit_choice = value
        elif e.button == 1:
            if kind == "done":
                f.edit_weapon = None
            elif kind == "weapon":
                select(f, value, f.edit_slot)
            elif kind == "carry":
                carry(f, f.edit_weapon, value)
            elif kind == "slot":
                select(f, f.edit_weapon, value)
            elif kind == "skill":
                f.edit_choice = value
                assign(f, pool[value])
            elif kind == "clear":
                assign(f, None)
    elif e.type == pg.KEYDOWN:
        k = e.key
        if k in (pg.K_ESCAPE, pg.K_F1):
            f.edit_weapon = None
        elif k in (pg.K_1, pg.K_KP1, pg.K_2, pg.K_KP2):
            carry(f, f.edit_weapon, int(k in (pg.K_2, pg.K_KP2)))
        elif k in (pg.K_q, pg.K_e, pg.K_TAB):
            step = -1 if k == pg.K_q else 1
            cycle = (*cycle, weapon_skills.UNIVERSAL)
            select(f, cycle[(cycle.index(f.edit_weapon)+step) % len(cycle)], f.edit_slot)
        elif k in (pg.K_LEFT, pg.K_RIGHT):
            step = -1 if k == pg.K_LEFT else 1
            select(f, f.edit_weapon, (f.edit_slot+step) % len(bindings(f)))
        elif k in (pg.K_UP, pg.K_DOWN) and pool:
            f.edit_choice = (f.edit_choice + (-1 if k == pg.K_UP else 1)) % len(pool)
        elif k in (pg.K_RETURN, pg.K_SPACE) and pool:
            assign(f, pool[f.edit_choice])
        elif k == pg.K_DELETE:
            assign(f, None)
        else:
            for i, keys in enumerate(f.universal_keys):
                if k in keys:
                    select(f, weapon_skills.UNIVERSAL, i)
            for i, keys in enumerate(f.skill_keys):
                if k in keys:
                    weapon = f.edit_weapon
                    if weapon == weapon_skills.UNIVERSAL:
                        weapon = f.clest.wanted or f.clest.weapon
                    select(f, weapon, i)


def draw(f, cycle):
    d = f.display
    shade = pg.Surface(d.get_size(), pg.SRCALPHA)
    shade.fill((0, 0, 0, 165))
    d.blit(shade, (0, 0))
    p = pg.Surface(SIZE)
    p.fill(INK)
    pg.draw.rect(p, (112, 96, 66), p.get_rect(), 2)

    def label(s, x, y, color=TEXT, size=16, bold=False, anchor="midleft"):
        pic = f.font(size, bold).render(s, True, color)
        p.blit(pic, pic.get_rect(**{anchor: (x, y)}))

    equipped = slots(f)
    keys = [pg.key.name(k[0]).upper() for k in bindings(f)]
    key = keys[f.edit_slot]
    pool = weapon_skills.SKILL_POOL.get(f.edit_weapon, ())
    hover = hit(f, cycle, pg.mouse.get_pos())
    label("Loadout", 20, 28, TEXT, 23, True)
    label("Q / E   Change tab", 690, 28, MUTED, 15, anchor="midright")
    me = f.clest
    carried = me.primary, me.secondary
    if f.edit_weapon == weapon_skills.UNIVERSAL:
        label("These work with both weapons", 20, 117, MUTED)
    else:
        label(f"Carry {f.edit_weapon} as", 20, 117)
    label(f"1 {me.primary}   2 {me.secondary}", 820, 117, MINT, 15, True, "midright")
    label("SELECT SLOT", 20, 164, GOLD, 15, True)
    label("CHOOSE SKILL", 380, 164, GOLD, 15, True)
    label("SP", 735, 164, MUTED, 14, anchor="midright")
    label("Cooldown", 810, 164, MUTED, 14, anchor="midright")
    for kind, value, r in controls(f, cycle):
        x, y = r.left, r.centery
        hot = hover == (kind, value)
        if kind in ("weapon", "done", "clear", "carry"):
            active = kind == "weapon" and value == f.edit_weapon or kind == "carry" and carried[value] == f.edit_weapon
            caption = ("1  Primary", "2  Secondary")[value] if kind == "carry" else {"done": "Done", "clear": "Clear slot"}.get(kind, value)
            pg.draw.rect(p, GOLD if active else EDGE if hot else ROW, r)
            label(caption, r.centerx, y, INK if active else GOLD if kind == "done" else TEXT,
                  15, True, "center")
            if kind == "weapon" and value in carried:
                tag = pg.Rect(r.x, r.y-9, 15, 15)
                pg.draw.rect(p, MINT, tag)
                label(str(carried.index(value)+1), *tag.center, INK, 12, True, "center")
            continue
        slot = kind == "slot"
        chosen = value == (f.edit_slot if slot else f.edit_choice)
        skill = equipped[value] if slot else pool[value]
        pg.draw.rect(p, (58, 47, 29) if chosen else EDGE if hot else ROW, r)
        if chosen:
            pg.draw.rect(p, GOLD, (x, r.top, 4, r.h))
        if slot:
            label(keys[value], x+24, y, GOLD if chosen else MUTED, 20, True, "center")
            x += 32
        if skill:
            side = 40 if slot else 34
            p.blit(skill_icons.icon(skill.name, side), (x+12, y-side//2))
            label(skill.name, x+side+24, y, GOLD if chosen else TEXT, 17, True)
            if not slot:
                if skill in equipped:
                    label("On "+keys[equipped.index(skill)], 655, y, MINT, 15, True)
                label(str(skill.sp), 735, y, GOLD, anchor="midright")
                label(f"{skill.cooldown:g}s", 810, y, MUTED, anchor="midright")
        else:
            label("Empty", x+64, y, MUTED)
    if f.edit_weapon == weapon_skills.UNIVERSAL:
        label("Shared across all weapons", 20, 326, MINT, 16, True)
        label("Poison deals 1 damage per stack each", 394, 266, TEXT)
        label("second, then loses one stack.", 394, 290, TEXT)
    if pool:
        candidate, old = pool[f.edit_choice], equipped[f.edit_slot]
        if candidate == old:
            action = f"{candidate.name} is equipped on {key}"
        elif candidate in equipped:
            other = keys[equipped.index(candidate)]
            action = f"Swap {key} and {other}" if old else f"Move {candidate.name} from {other} to {key}"
        elif old:
            action = f"Replace {old.name} with {candidate.name} on {key}"
        else:
            action = f"Equip {candidate.name} on {key}"
        label(action, 20, 444, MINT if candidate == old else GOLD, 17, True)
        label(HELP.get(candidate.name, candidate.name), 20, 471)
    else:
        label("No skills available for this weapon.", 600, 258, MUTED, anchor="center")
    pg.draw.line(p, EDGE, (20, 496), (820, 496))
    label("1 2  Carry   H J  Universal   B N M  Weapon   Up/Down  Browse   Enter  Equip   Esc  Done",
          420, 519, MUTED, 15, anchor="center")
    area = bounds(d)
    d.blit(pg.transform.smoothscale(p, area.size) if area.size != SIZE else p, area)
