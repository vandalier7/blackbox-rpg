"""The loadout on a phone: both of her weapons with their skills at once. What a
tap on a slot or a weapon offers is in the tray at the bottom. The rules
(what fits where, saving) are those of window/loadout.py.

Drawn in the units of its wireframe, 1600 x 720, to the middle of the screen."""
import pygame as pg

import sound
from . import battle_hud, loadout, skill_icons, weapon_skills

WIDE, HIGH = 1600, 720
BACK, PANEL, CARD, EDGE = (18, 19, 24), (25, 27, 33), (38, 40, 49), (84, 86, 98)
TEXT, MUTED, GOLD, MINT = loadout.TEXT, loadout.MUTED, loadout.GOLD, loadout.MINT
CHOSEN = (58, 47, 29)
TRAY = 490                                   # where it begins
SLIDE = 14                                   # farther than that a finger moves the tray instead of tapping
UNIVERSAL = weapon_skills.UNIVERSAL


class Loadout:
    def __init__(self):
        self.role = None                     # whose weapon the tray offers, 0 or 1. None: skills for f.edit_slot
        self.scroll = 0.
        self.press = None                    # [finger, where it landed, where the tray was then, whether it slides]
        self.scale, self.corner = 1., (0, 0)

    def open(self, f):
        self.role, self.scroll, self.press = None, 0., None
        f.edit_weapon, f.edit_slot = f.clest.primary, 0

    @staticmethod
    def close(f):
        f.edit_weapon = None

    # ---- what is where
    @staticmethod
    def equipped(f, group):
        keys = f.universal_keys if group == UNIVERSAL else f.skill_keys
        skills = f.clest.skills.get(group, ())
        return [skills[i] if i < len(skills) else None for i in range(len(keys))]

    def cards(self, f):
        """What the tray offers: names of weapons, or skills and None to take one off."""
        if self.role is not None:
            return list(f.cycle), 180, 130
        found = list(weapon_skills.SKILL_POOL.get(f.edit_weapon, ()))
        if self.equipped(f, f.edit_weapon)[f.edit_slot]:
            found.append(None)
        return found, 290, 96

    def controls(self, f):
        """[(kind, value, place)]. The tray's cards last."""
        me = f.clest
        yield "done", None, pg.Rect(1410, 14, 150, 54)
        yield "trade", None, pg.Rect(756, 160, 88, 130)
        for role, weapon in enumerate((me.primary, me.secondary)):
            x = 40+820*role
            yield "weapon", role, pg.Rect(x+24, 138, 150, 150)
            for i in range(len(f.skill_keys)):
                yield "slot", (weapon, i), pg.Rect(x+268+i*160-76, 142, 152, 146)
        for i in range(len(f.universal_keys)):
            yield "slot", (UNIVERSAL, i), pg.Rect(740+i*150-70, 344, 140, 132)
        found, wide, high = self.cards(f)
        for i, one in enumerate(found):
            yield "card", one, pg.Rect(round(40+i*(wide+12)-self.scroll), 542, wide, high)

    def most(self, f):
        """How far the tray slides."""
        found, wide, _ = self.cards(f)
        return max(0, 80+len(found)*(wide+12)-12-WIDE)

    # ---- fingers, in pixels of the screen
    def at(self, x, y):
        return (x-self.corner[0])/self.scale, (y-self.corner[1])/self.scale

    def down(self, f, finger, x, y):
        if self.press is None:
            self.press = [finger, self.at(x, y), self.scroll, False]

    def move(self, f, finger, x, y):
        if self.press and self.press[0] == finger and self.press[1][1] >= TRAY:
            by = self.at(x, y)[0]-self.press[1][0]
            if abs(by) > SLIDE:
                self.press[3] = True
            if self.press[3]:
                self.scroll = max(0, min(self.most(f), self.press[2]-by))

    def up(self, f, finger, x, y):
        if not self.press or self.press[0] != finger:
            return
        (_, start, _, slid), self.press = self.press, None
        if slid:
            return
        now = self.at(x, y)
        kind, value = next(((kind, value) for kind, value, r in self.controls(f)
                            if r.collidepoint(start) and r.collidepoint(now)), (None, None))
        if kind == "done":
            self.close(f)
        elif kind == "trade":
            loadout.carry(f, f.clest.secondary, 0)
        elif kind == "weapon":
            self.role, self.scroll = value, 0.
            f.edit_weapon, f.edit_slot = (f.clest.primary, f.clest.secondary)[value], 0
        elif kind == "slot":
            self.role, self.scroll = None, 0.
            f.edit_weapon, f.edit_slot = value
            sound.play("tab")
        elif kind == "card" and self.role is not None:
            loadout.carry(f, value, self.role)
            f.edit_weapon = value
        elif kind == "card":
            loadout.assign(f, value)
            sound.play("inventorySwitch")

    # ---- the picture
    def draw(self, f, d, w, h):
        s = self.scale = min(w/WIDE, h/HIGH)
        self.corner = ox, oy = (w-WIDE*s)/2, (h-HIGH*s)/2
        self.scroll = max(0, min(self.most(f), self.scroll))
        me = f.clest

        def place(r):
            return pg.Rect(round(ox+r.x*s), round(oy+r.y*s), round(r.w*s), round(r.h*s))

        def box(r, fill, edge, thick=2):
            r = place(r)
            pg.draw.rect(d, fill, r, border_radius=round(12*s))
            pg.draw.rect(d, edge, r, max(1, round(thick*s)), border_radius=round(12*s))

        def label(words, x, y, size, color=TEXT, bold=False, anchor="midleft"):
            return battle_hud.text(f, d, words, size*s, color, bold, **{anchor: (round(ox+x*s), round(oy+y*s))})

        def picture(weapon, x, y, side):
            pic = battle_hud.weapon(weapon, round(side*s))
            if pic:
                d.blit(pic, pic.get_rect(center=(round(ox+x*s), round(oy+y*s))))

        def icon(skill, r):
            r = place(r)
            d.blit(skill_icons.icon(skill.name, r.w), r)
            return r

        d.fill(BACK)
        label("Loadout", 40, 41, 28, TEXT, True)
        pg.draw.rect(d, PANEL, (0, round(oy+TRAY*s), w, h))
        pg.draw.line(d, GOLD, (0, round(oy+TRAY*s)), (w, round(oy+TRAY*s)), max(1, round(2*s)))
        for role, name in enumerate(("PRIMARY", "SECONDARY")):
            box(pg.Rect(40+820*role, 86, 700, 240), PANEL, EDGE)
            label(name, 64+820*role, 112, 18, GOLD, True)
        label("in hand when a fight starts", 716, 112, 15, MUTED, anchor="midright")
        label("UNIVERSAL", 630, 398, 18, GOLD, True, "midright")
        label("for both weapons", 630, 422, 15, MUTED, anchor="midright")
        for kind, value, r in self.controls(f):
            x, y = r.center
            if kind == "done":
                box(r, PANEL, GOLD)
                label("Done", x, y, 21, GOLD, True, "center")
            elif kind == "trade":
                pg.draw.circle(d, CARD, (round(ox+800*s), round(oy+206*s)), round(38*s))
                pg.draw.circle(d, TEXT, (round(ox+800*s), round(oy+206*s)), round(38*s), max(1, round(3*s)))
                for at, way in ((198, 1), (214, -1)):
                    end = 800+17*way
                    for one, two in (((800-17*way, at), (end, at)), ((end-8*way, at-7), (end, at)), ((end-8*way, at+7), (end, at))):
                        pg.draw.line(d, TEXT, *((round(ox+i*s), round(oy+j*s)) for i, j in (one, two)), max(1, round(3*s)))
                label("trade", 800, 260, 15, MUTED, anchor="center")
                label("places", 800, 279, 15, MUTED, anchor="center")
            elif kind == "weapon":
                name = (me.primary, me.secondary)[value]
                box(r, CHOSEN if self.role == value else CARD, GOLD if self.role == value else TEXT, 3)
                picture(name, x, y-14, 96)
                label(name, x, r.bottom-22, 17, TEXT, True, "center")
                label("tap to change", x, r.bottom+18, 14, MUTED, anchor="center")
            elif kind == "slot":
                group, i = value
                skill = self.equipped(f, group)[i]
                chosen = self.role is None and (f.edit_weapon, f.edit_slot) == value
                frame = pg.Rect(0, 0, 88, 88)
                frame.midtop = x, r.y+4
                if skill:
                    icon(skill, frame)
                else:
                    box(frame, PANEL, EDGE)
                    label("empty", *frame.center, 15, MUTED, anchor="center")
                pg.draw.rect(d, TEXT if chosen else GOLD if skill else EDGE, place(frame.inflate(8, 8) if chosen else frame),
                             max(1, round((5 if chosen else 2)*s)), border_radius=round(4*s))
                if skill:
                    battle_hud.outlined(f, d, str(skill.sp), 17*s, GOLD, bottomright=(place(frame).right-round(5*s), place(frame).bottom-round(2*s)))
                    label(skill.name, x, frame.bottom+24, 15, TEXT if chosen else MUTED, chosen, "center")
            elif r.right > 0 and r.x < WIDE:
                self.card(f, value, r, box, label, picture, icon)
        self.words(f, label)

    def card(self, f, value, r, box, label, picture, icon):
        me = f.clest
        if self.role is not None:
            carried = me.primary, me.secondary
            chosen = value == carried[self.role]
            box(r, CHOSEN if chosen else CARD, GOLD if chosen else EDGE)
            picture(value, r.centerx, r.y+52, 72)
            label(value, r.centerx, r.bottom-20, 16, TEXT, True, "center")
            if value in carried and not chosen:
                label(("primary", "secondary")[carried.index(value)], r.right-8, r.y+14, 13, MINT, True, "midright")
            return
        equipped = self.equipped(f, f.edit_weapon)
        chosen = value is not None and value == equipped[f.edit_slot]
        box(r, CHOSEN if chosen else CARD, GOLD if chosen else EDGE)
        if value is None:
            label("Take it off", *r.center, 18, MUTED, anchor="center")
            return
        icon(value, pg.Rect(r.x+14, r.y+16, 64, 64))
        label(value.name, r.x+92, r.y+32, 18, TEXT, True)
        label(f"{value.sp} SP   {value.cooldown:g} s", r.x+92, r.y+64, 15, GOLD)
        if value in equipped and not chosen:
            label(f"slot {equipped.index(value)+1}", r.right-12, r.y+64, 14, MINT, True, "midright")

    def words(self, f, label):
        if self.role is not None:
            label(f"Pick her {('primary', 'secondary')[self.role]} weapon", 40, 516, 18, TEXT, True)
            return
        skill = self.equipped(f, f.edit_weapon)[f.edit_slot]
        where = "both weapons" if f.edit_weapon == UNIVERSAL else f"the {f.edit_weapon}"
        label(f"Pick skill {f.edit_slot+1} for {where}", 40, 516, 18, TEXT, True)
        if self.most(f):
            label("swipe for more", 1560, 516, 15, MUTED, anchor="midright")
        if not weapon_skills.SKILL_POOL.get(f.edit_weapon):
            label("There are no skills for it yet.", 40, 590, 17, MUTED)
        elif skill:
            label(loadout.HELP.get(skill.name, skill.name), 40, 676, 17)
