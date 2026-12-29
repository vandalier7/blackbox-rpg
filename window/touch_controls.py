"""How the real-time fight (realtime.py) is played on a phone, held sideways.
Fight calls the same methods as those of window/pc_controls.py.

The left thumb walks with the stick, which stays where it is. The right thumb has the
attack button with the skills around it. Sizes are those of the wireframe,
1600 x 720, counted from the right edge, so any wider or narrower screen fits.
On a PC the mouse is a finger, and the keyboard still works beside it."""
import math

import pygame as pg

from . import battle_hud, skill_icons, touch_loadout, weapon_skills
from .homeware import H, W
from .pc_controls import Keyboard

HIGH = 720                                   # rows of the wireframe, and the most a phone draws (scaled up from there)
ATTACK, SWAP = (150, 575, 80), (50, 425, 38)             # from the right edge, from the top, radius
WEAPON = (338, 582, 51), (287, 447, 51), (157, 387, 51)  # B N M
UNIVERSAL = (582, 579, 51), (460, 580, 51)               # H J
LOADOUT, PAUSE = (250, 18, 130, 50), (100, 18, 64, 50)   # the same, then width and height
REST = 210, 530                              # where the middle of the stick is, from the left and from the top
STICK, KNOB = 112, 48
DEAD = .2                                    # of the stick's radius: closer to its middle is standing still
GRAB = 1.5                                   # from how many of its radii away a thumb still takes hold of it
RING, LINE = 98, 7                           # the SP line: how far around the attack button, how thick
STEPS = 200                                  # in how many steps it fills
INK, SLOT, EDGE = battle_hud.INK, battle_hud.SLOT, battle_hud.EDGE
WHITE, GRAY, GOLD, RED = battle_hud.WHITE, battle_hud.GRAY, battle_hud.GOLD, battle_hud.RED
_made = {}


def disc(r, fill, edge, thick):
    """A smooth circle, drawn big and shrunk once. fill: with its alpha."""
    key = r, fill, edge, thick
    if key not in _made:
        k = 4
        s = pg.Surface((2*r*k, 2*r*k), pg.SRCALPHA)
        pg.draw.circle(s, edge, (r*k, r*k), r*k)
        pg.draw.circle(s, fill, (r*k, r*k), (r-thick)*k)
        _made[key] = pg.transform.smoothscale(s, (2*r, 2*r))
    return _made[key]


def round_icon(name, r, dim):
    key = name, r, dim
    if key not in _made:
        # Only what is inside the square's frame (4 of its 38 pixels), so that no edge of it shows.
        s = pg.transform.scale(skill_icons.tile(name).subsurface((4, 4, 30, 30)), (2*r, 2*r)).convert_alpha()
        s.blit(disc(r, (255, 255, 255, 255), (255, 255, 255, 255), 0), (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        if dim:
            s.fill((95, 95, 110, 255), special_flags=pg.BLEND_RGBA_MULT)
        _made[key] = s
    return _made[key]


def wedge(d, x, y, r, part):
    """What is left of a cooldown, clockwise from twelve as in skill_icons.cooldown."""
    s = pg.Surface((2*r, 2*r), pg.SRCALPHA)
    start = math.tau*(1-min(1, part))
    n = max(2, math.ceil((math.tau-start)/.15))
    turns = [start+(math.tau-start)*i/n for i in range(n+1)]
    pg.draw.polygon(s, (5, 4, 15, 200), [(r, r), *((r+r*math.sin(a), r-r*math.cos(a)) for a in turns)])
    d.blit(s, (x-r, y-r))


class Touch(Keyboard):
    ZOOM = 2
    FOLLOW = 999, 999                        # she stays in the middle, never under the buttons
    HP_ON_HER = True

    def __init__(self, phone=False):
        self.phone = phone                   # on a real one, not in a window on a PC
        self.stop = False                    # the pause button
        self.fingers = {}                    # finger -> the button it is on, for its look
        self.stick = None                    # [finger, where the thumb is] while a thumb is on it
        self.laid = None
        self.line = None                     # the drawn SP line: (what it shows, picture)
        self.loadout = touch_loadout.Loadout()

    # ---- the screen and its parts
    def open(self, f):
        if not self.phone or not f.full:
            return None
        w, h = pg.display.get_desktop_sizes()[0]
        w, h = max(w, h), min(w, h)          # (it may not have turned yet)
        if h > HIGH:
            w, h = round(w*HIGH/h), HIGH
        try:
            return pg.display.set_mode((w, h), pg.FULLSCREEN | pg.SCALED)
        except pg.error:
            return pg.display.set_mode((0, 0), pg.FULLSCREEN)

    def text_size(self, h):
        return max(13, h//34)

    def lay_out(self, w, h):
        if self.laid == (w, h):
            return
        self.laid, self.line, self.stick = (w, h), None, None
        u = self.u = h/HIGH
        place = lambda one: (round(w-one[0]*u), round(one[1]*u), round(one[2]*u))
        self.circles = {"attack": place(ATTACK), "swap": place(SWAP)}
        self.circles.update({("weapon", i): place(one) for i, one in enumerate(WEAPON)})
        self.circles.update({("universal", i): place(one) for i, one in enumerate(UNIVERSAL)})
        self.boxes = {name: pg.Rect(round(w-one[0]*u), *(round(v*u) for v in one[1:]))
                      for name, one in (("loadout", LOADOUT), ("pause", PAUSE))}
        wide, high = round(240*u), round(64*u)
        self.choices = {"go on": pg.Rect(w//2-wide-round(12*u), h//2, wide, high),
                        "close": pg.Rect(w//2+round(12*u), h//2, wide, high)}
        # The SP line runs below the circles, then around the attack button up to the swap.
        x, y, r = w-ATTACK[0]*u, ATTACK[1]*u, RING*u
        start = w-(UNIVERSAL[0][0]+UNIVERSAL[0][2])*u
        flat, n = x-start, 60
        path = [(start+flat*i/n, y+r) for i in range(n)]
        path += [(x+r*math.cos(math.radians(a)), y+r*math.sin(math.radians(a))) for a in range(90, -49, -2)]
        self.path, long = path, [0.]
        for one, two in zip(path, path[1:]):
            long.append(long[-1]+math.dist(one, two))
        self.along = [v/long[-1] for v in long]

    # ---- fingers
    def way(self, f):
        if self.stick:
            i, j = self.stick[1]
            far = STICK*self.u
            dx, dy = (i-REST[0]*self.u)/far, (j-REST[1]*self.u)/far
            if math.hypot(dx, dy) >= DEAD:
                part = round(math.atan2(dy, dx)/(math.pi/4)) % 8        # (for whatever only knows eight directions)
                right, down = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))[part]
                if abs(dx) < .15*math.hypot(dx, dy):
                    dx = 0.                  # (straight up or down doesn't turn her around)
                return right, down, (dx/W, dy/H)
        return super().way(f)

    def button(self, x, y):
        """The button under a finger. A bit beside a circle still counts."""
        for name, box in self.boxes.items():
            if box.inflate(box.h//3, box.h//3).collidepoint(x, y):
                return name
        found = [(math.dist((x, y), (i, j))/r, name) for name, (i, j, r) in self.circles.items()]
        near, name = min(found, key=lambda one: one[0])
        return name if near <= 1.15 else None

    def down(self, f, finger, x, y):
        if f.edit_weapon is not None:
            self.loadout.down(f, finger, x, y)
            return True
        if self.stop:
            name = next((name for name, box in self.choices.items() if box.collidepoint(x, y)), None)
            if name == "go on":
                self.stop = False
            return name != "close"
        name = self.button(x, y)
        if name is None:
            if not self.stick and math.dist((x, y), (REST[0]*self.u, REST[1]*self.u)) <= GRAB*STICK*self.u:
                self.stick = [finger, (x, y)]
            else:
                f.pick(x, y)
            return True
        self.fingers[finger] = name
        if name == "attack":
            f.attack()
        elif name == "swap":
            f.switch()
        elif name == "loadout":
            self.let_go()
            self.loadout.open(f)
        elif name == "pause":
            self.let_go()
            self.stop = True
        elif name[0] == "weapon":
            f.cast_weapon_skill(name[1])
        else:
            f.cast_universal(name[1])
        return True

    def move(self, f, finger, x, y):
        if f.edit_weapon is not None:
            self.loadout.move(f, finger, x, y)
        elif self.stick and self.stick[0] == finger:
            self.stick[1] = x, y

    def up(self, f, finger, x, y):
        self.fingers.pop(finger, None)
        if f.edit_weapon is not None:
            self.loadout.up(f, finger, x, y)
        elif self.stick and self.stick[0] == finger:
            self.stick = None

    def let_go(self):
        self.stick = None
        self.fingers.clear()

    def paused(self, f):
        return self.stop or f.edit_weapon is not None

    def event(self, f, e):
        w, h = f.display.get_size()
        self.lay_out(w, h)
        if e.type == pg.FINGERDOWN:
            return self.down(f, e.finger_id, e.x*w, e.y*h)
        if e.type == pg.FINGERMOTION:
            self.move(f, e.finger_id, e.x*w, e.y*h)
        elif e.type == pg.FINGERUP:
            self.up(f, e.finger_id, e.x*w, e.y*h)
        elif e.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION, pg.MOUSEBUTTONUP):
            if getattr(e, "touch", False):
                return True                  # (the same touch again, as a mouse)
            if e.type == pg.MOUSEMOTION:
                self.move(f, "mouse", *e.pos)
            elif e.button == 1:
                if e.type == pg.MOUSEBUTTONDOWN:
                    return self.down(f, "mouse", *e.pos)
                self.up(f, "mouse", *e.pos)
        elif e.type == pg.WINDOWFOCUSLOST:
            self.let_go()
            self.loadout.press = None
            if self.phone and f.edit_weapon is None:
                self.stop = True
        elif e.type == pg.MOUSEWHEEL and f.edit_weapon is not None:
            self.loadout.scroll -= 120*e.y
        elif e.type == pg.KEYDOWN and (e.key == pg.K_AC_BACK or self.paused(f)):
            if f.edit_weapon is not None:
                if e.key in (pg.K_AC_BACK, pg.K_ESCAPE, pg.K_F1):
                    self.loadout.close(f)
            elif e.key == pg.K_ESCAPE:
                return False
            else:
                self.stop = not self.stop
        else:
            return super().event(f, e)
        return True

    def open_loadout(self, f):               # (F1, on a PC)
        self.let_go()
        self.loadout.open(f)

    # ---- pictures
    def skill(self, f, d, name, one, size):
        x, y, r = self.circles[name]
        left = f.cooldown_left(one) if one else 0.
        short = bool(one) and f.clest.sp < one.sp
        thick = max(2, round(3*self.u))
        if one:
            d.blit(round_icon(one.name, r, short), (x-r, y-r))
            if left:
                wedge(d, x, y, r, left/one.cooldown)
        ready = one and not left and not short
        pressed = name in self.fingers.values()
        d.blit(disc(r, (255, 255, 255, 60) if pressed else (0, 0, 0, 0) if one else (*SLOT, 170), WHITE if pressed else GOLD if ready else EDGE, thick), (x-r, y-r))
        if left:
            battle_hud.outlined(f, d, f"{left:.1f}" if left < 3 else str(math.ceil(left)), size*1.35, WHITE, center=(x, y))
        if one:
            tab = pg.Rect(0, 0, round(size*1.9), round(size*1.15))
            tab.center = x, y+r-round(size*.1)
            pg.draw.rect(d, INK, tab, border_radius=round(size*.3))
            pg.draw.rect(d, EDGE, tab, 1, border_radius=round(size*.3))
            battle_hud.text(f, d, str(one.sp), size*.85, RED if short else GOLD, True, center=tab.center)

    def weapon(self, f, d, name, weapon, edge, size):
        x, y, r = self.circles[name]
        fill = (92, 96, 112, 235) if name in self.fingers.values() else (58, 61, 72, 215)
        d.blit(disc(r, fill, edge, max(2, round(4*self.u))), (x-r, y-r))
        pic = battle_hud.weapon(weapon, round(r*1.3))
        if pic:
            d.blit(pic, pic.get_rect(center=(x, y)))
        else:
            battle_hud.text(f, d, "Fists", size*.8, WHITE, True, center=(x, y))

    def sp(self, f, d, size):
        me, refused = f.clest, 0 <= f.own-f.denied < .35
        full = max(0, min(STEPS, round(STEPS*me.shown_sp/f.most_sp)))
        if self.line is None or self.line[0] != (full, refused):
            k, wide = 2, LINE*self.u
            x0, y0 = (int(min(p[i] for p in self.path)-wide) for i in (0, 1))
            x1, y1 = (int(max(p[i] for p in self.path)+wide)+1 for i in (0, 1))
            s = pg.Surface(((x1-x0)*k, (y1-y0)*k), pg.SRCALPHA)

            def stroke(points, color, thick):
                """Round dots close to each other: no gaps where it bends."""
                r = max(1, round(thick*k/2))
                points = [((x-x0)*k, (y-y0)*k) for x, y in points]
                for (a, b), (i, j) in zip(points, points[1:]):
                    n = max(1, round(math.dist((a, b), (i, j))/max(1, r/2)))
                    for m in range(n+1):
                        pg.draw.circle(s, color, (round(a+(i-a)*m/n), round(b+(j-b)*m/n)), r)
            stroke(self.path, INK, wide+2)
            stroke(self.path, RED if refused else (62, 65, 78), wide)
            part, reached = full/STEPS, []
            for i, (p, v) in enumerate(zip(self.path, self.along)):
                if v > part:
                    (a, b), before = self.path[i-1], self.along[i-1]
                    t = (part-before)/(v-before)
                    reached.append((a+(p[0]-a)*t, b+(p[1]-b)*t))
                    break
                reached.append(p)
            if part and len(reached) > 1:
                stroke(reached, battle_hud.SP, wide)
            self.line = (full, refused), pg.transform.smoothscale(s, (x1-x0, y1-y0)), (x0, y0)
        d.blit(self.line[1], self.line[2])
        x, y = self.path[0]
        battle_hud.outlined(f, d, f"SP {int(me.sp)}", size*.8, RED if refused else battle_hud.SP, midright=(round(x-10*self.u), round(y)))

    def draw(self, f, d, w, h, size):
        self.lay_out(w, h)
        me, u = f.clest, self.u
        battle_hud.target(f, d, w, size)
        battle_hud.buff_row(f, d, size, round(size*2.6), round(size*1.7), size)
        # the stick
        x, y = REST[0]*u, REST[1]*u
        r = round(STICK*u)
        d.blit(disc(r, (24, 26, 32, 120 if self.stick else 60), (*EDGE, 230 if self.stick else 110), max(2, round(3*u))), (round(x)-r, round(y)-r))
        if self.stick:                       # (the knob stays on it, even if the thumb slides off)
            i, j = self.stick[1]
            part = min(1, r/max(1, math.dist((x, y), (i, j))))
            x, y = x+(i-x)*part, y+(j-y)*part
        r = round(KNOB*u)
        d.blit(disc(r, (110, 114, 130, 200 if self.stick else 90), (*WHITE, 230 if self.stick else 110), max(2, round(3*u))), (round(x)-r, round(y)-r))
        # the other thumb's side
        now = me.wanted or me.weapon
        self.sp(f, d, size)
        for kind, group, places in (("weapon", now, WEAPON), ("universal", weapon_skills.UNIVERSAL, UNIVERSAL)):
            skills = me.skills.get(group, ())
            for i in range(len(places)):
                self.skill(f, d, (kind, i), skills[i] if i < len(skills) else None, size)
        self.weapon(f, d, "attack", now, GOLD if f.auto_target else WHITE, size)       # (gold: she keeps at it)
        self.weapon(f, d, "swap", me.secondary if now == me.primary else me.primary, EDGE, size)
        for name, words in (("loadout", "Loadout"), ("pause", "II")):
            box = self.boxes[name]
            pg.draw.rect(d, SLOT, box, border_radius=round(8*u))
            pg.draw.rect(d, EDGE, box, 2, border_radius=round(8*u))
            battle_hud.text(f, d, words, size*.85, WHITE, True, center=box.center)

    def draw_paused(self, f):
        d = f.display
        w, h = d.get_size()
        self.lay_out(w, h)
        if f.edit_weapon is not None:
            self.loadout.draw(f, d, w, h)
            return
        f.draw(0)
        d.fill((95, 95, 105), special_flags=pg.BLEND_RGB_MULT)
        size = self.text_size(h)
        battle_hud.outlined(f, d, "Paused", size*2.4, WHITE, center=(w//2, h//2-round(70*self.u)))
        for name, box in self.choices.items():
            pg.draw.rect(d, SLOT, box, border_radius=round(10*self.u))
            pg.draw.rect(d, GOLD if name == "go on" else EDGE, box, 2, border_radius=round(10*self.u))
            battle_hud.text(f, d, {"go on": "Go on", "close": "Close"}[name], size*1.2, GOLD if name == "go on" else WHITE, True, center=box.center)
