"""How the real-time fight (realtime.py) is played on a PC: the keyboard and
mouse, what is on the screen besides the fight, and the loadout.

Fight only knows the methods below, so that the same fight can also be played
with window/touch_controls.py on a phone. Nothing about the fight's rules
belongs in either of them."""
import pygame as pg

import sound
from . import battle_hud, loadout

WAYS = {pg.K_LEFT: (-1, 0), pg.K_a: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_d: (1, 0),
        pg.K_UP: (0, -1), pg.K_w: (0, -1), pg.K_DOWN: (0, 1), pg.K_s: (0, 1)}
ATTACK = pg.K_SPACE, pg.K_z
SWAP = pg.K_TAB, pg.K_q, pg.K_e              # to her other weapon and back
ALWAYS = pg.K_p                              # for testing: every hit is parried, until it is pressed again
HINTS = (("Arrows", "walk"), ("Space", "attack"), ("Q E", "swap weapon"), ("F1", "loadout"), ("Esc", "close"))
WHITE, GRAY, YELLOW = (230, 230, 232), (150, 150, 156), (246, 204, 92)


class Keyboard:
    SKILL_KEYS = (pg.K_b,), (pg.K_n,), (pg.K_m,)
    UNIVERSAL_KEYS = (pg.K_h,), (pg.K_j,)
    ZOOM = 1                                 # how many times bigger the fight is drawn than on a PC
    FOLLOW = 0, 0                            # art pixels the camera goes along (sideways, up and down) even past the meadow's edge
    HP_ON_HER = False                        # whether her HP bar is the one below her feet

    def open(self, f):
        """The screen in full, or None for the usual one."""
        return None

    def text_size(self, h):
        return max(14, h//42)

    def paused(self, f):
        return f.edit_weapon is not None

    def way(self, f):
        """(right, down, steer): the direction as -1, 0 or 1 each, and the exact one or None."""
        held = pg.key.get_pressed()
        ways = {way for key, way in WAYS.items() if held[key]}
        return sum(x for x, _ in ways), sum(y for _, y in ways), None

    def event(self, f, e):
        """Returns False to close the game."""
        if f.edit_weapon is not None:
            loadout.event(f, f.cycle, e)
            return True
        if e.type == pg.KEYDOWN:
            return self.key(f, e)
        if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            f.attack()
        elif e.type == pg.MOUSEWHEEL and e.y:
            f.hold(f.clest.primary if e.y > 0 else f.clest.secondary)
        return True

    def open_loadout(self, f):
        loadout.select(f, f.clest.wanted or f.clest.weapon, 0)

    def key(self, f, e):
        if e.key == pg.K_ESCAPE:
            return False
        if e.key == pg.K_F1:
            self.open_loadout(f)
        elif e.key in WAYS:
            f.unlock_melee()
        elif e.key == pg.K_RETURN and e.mod & pg.KMOD_ALT:
            f.screen()
        elif e.key == ALWAYS:
            f.always = not f.always
            sound.play("inventorySwitch")
        elif e.key in ATTACK:
            f.attack()
        elif e.key in SWAP:
            if not e.mod & pg.KMOD_ALT:      # (Alt+Tab leaves the window)
                f.switch()
        for slot, keys in enumerate(self.UNIVERSAL_KEYS):
            if e.key in keys:
                f.cast_universal(slot)
        for slot, keys in enumerate(self.SKILL_KEYS):
            if e.key in keys:
                f.cast_weapon_skill(slot)
        return True

    def draw(self, f, d, w, h, size):
        battle_hud.draw(f, d, w, h, size)
        parry = f.parry_words()
        y, small = size, round(size*.8)
        for key, what in (*HINTS, *([("P", parry[0])] if parry else [])):       # (small, down the right edge)
            x = w-size-small*7
            for words, bold, color, left in ((key, True, WHITE, False), (what, False, YELLOW if key == "P" and parry[1] else GRAY, True)):
                pic = f.font(small, bold).render(words, True, color)
                d.blit(pic, (x if left else x-small//2-pic.get_width(), y))
            y += round(small*1.4)

    def draw_paused(self, f):
        f.draw(0)
        loadout.draw(f, f.cycle)
