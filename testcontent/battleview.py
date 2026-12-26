"""
Test battle view with sprite meters and floating turn menus.
"""

from contextlib import contextmanager
from dataclasses import dataclass
import math
import random
import time

import combat
import effects
from effects import strikes
from effects.body import mix
from effects.particles import particles as render_particles
from hit_effects import Reaction
import icons
import status_icons
from testcontent import battlehud
import sound
import tui

from testcontent import squads as SQ

MIN_W, MIN_H = 80, 24        # the dashboard frame, in cells
TOP_H, HUD_H = 6, 10         # log/info strip, bottom HUD
CMD_W = 16
STAR = "#3a4a66"
FLOOR = "#1e3b5c"
BACKDROP_GLYPHS = frozenset({(".", STAR), ("\u2500", FLOOR), ("\u2504", FLOOR)})

# Named terminal colors or #RRGGBB. Overrides: shot > style > shared > actor.
# A single color also tints the orb wake. A dict can set individual shades.
ATTACK_COLOR = None
ATTACK_COLORS = {
    "Pierce": "#fff33b",
    "Projectile": None,
    "Slash": None,
    "Bludgeon": None,
    "Constriction": {"body": "#fff450", "trail": "#efb938"},
    "Long Blades": None,
    "Parabolic": None,
}
ORB_DEFAULTS = dict(body="#ffda54", trail="#edac39", tail="#ad7028", highlight="#fffad2")


def attack_palette(style, actor_color, override=None):
    choice = override or ATTACK_COLORS.get(style) or ATTACK_COLOR
    if not choice and style == "Parabolic":
        choice = ORB_DEFAULTS
    shades = choice if isinstance(choice, dict) else {}
    body = shades.get("body", actor_color) if shades or not choice else choice
    trail = shades.get("trail", mix(body, "#200818", .35))
    return dict(body=body, trail=trail, tail=shades.get("tail", mix(trail, "#200818", .4)),
                highlight=shades.get("highlight", "white"),
                spark=shades.get("spark", body if choice else "yellow"))


# the hit animation (seconds)
WEAPON_EFFECTS = {
    "Sword": "Slash", "Dual Blades": "Slash",
    "Greatsword": "Long Blades", "Axe": "Long Blades", "Spear": "Long Blades",
    "Bow": "Projectile",
    "Hammer": "Bludgeon", "Barehanded": "Bludgeon",
}
CHAIN_INTERVALS = {"Pierce": math.inf, "Projectile": .10, "Slash": .10, "Long Blades": .20,
                   "Parabolic": .20, "Bludgeon": math.inf, "Constriction": math.inf}
SKILL_EFFECTS = {}
SPELL_EFFECTS = {"Thornburst": "Parabolic"}


@dataclass(eq=False)
class Queued:
    """An effect waiting for its moment. What it shows (a status, the HP that
    came back) stays off the screen until it has played."""
    play: object
    args: tuple
    options: dict
    status: str = ""
    healed: int = 0
    late: bool = False       # it belongs after the next message (lifesteal)
    pose: str = ""           # what Clest does with it: "receive", "cast" or nothing


@dataclass
class Basic:
    attacker: object
    target: object
    miss: bool
    crit: bool
    damage: int = 0
    message: tuple = ()



_HITSTOP = object()
SHOT_FRAMES = 9
SHOT_FRAME = 0.016
BLUDGEON_HITSTOP = 0.200
BLUDGEON_CRIT_HITSTOP = 0.300
SHOT_LEN = 14                # pixels in the streak
BURST_FRAMES = 8             # the mark a hit leaves; a crit gets 3 more
BURST_FRAME = 0.035
HINT = "Enter: choose   Esc: back   F: speed"
NUMBERS = True               # floating combat feedback (test build)
LOW_HP = 0.25                # party HP bars turn red, the heart beats
ATTACK_VOICE_CHANCE = 0.4    # Clest's attack voice line, rolled as the shot launches
HURT_VOICE_CHANCE = 0.2      # Clest's hurt voice line, rolled per hit taken
HURT_VOICE_BELOW = 0.5       # hurt voice only rolls while under this fraction of HP
WEAPON_HIT_SOUNDS = {
    "Sword": "slash", "Dual Blades": "slash",
    "Greatsword": "crash", "Axe": "crash", "Spear": "preciseHit",
    "Hammer": "strongBluntHit", "Bow": "preciseHit",
    "Barehanded": "bluntHit",
}
SKILL_HIT_SOUNDS = {
    "bash": "strongBluntHit", "precise": "preciseHit", "slam": "crash",
    "crush": "strongBluntHit", "flurry": "slash", "lunge": "preciseHit",
    "guard": "slash", "fury": "strongBluntHit", "shatter": "crash",
    "pounce": "slash", "rampage": "bluntHit", "cataclysm": "crashMagicHit",
    "cuts": "slash", "whirlwind": "slash",
    "r_petal_feint": "slash", "r_heartwood": "strongBluntHit",
    "r_venom_jab": "preciseHit", "r_leech": "buzzMagicHit", "r_spark": "buzzMagicHit",
    "r_shell_crack": "crash", "r_riptide": "crashMagicHit", "r_mire_grip": "bluntHit",
    "r_briar_rush": "slash", "r_magma_breaker": "crashMagicHit",
    "r_skyfall": "crash", "r_sweep": "slash", "r_pierce": "preciseHit",
}
SKILL_CAST_SOUNDS = {
    "roar": "powerup", "bulwark": "generateBuff", "defiance": "powerup",
    "resolve": "heal", "riposte": "instantBuff", "stonewall": "generateBuff",
    "unbroken": "powerup", "counter": "instantBuff", "second_wind": "heal",
    "fortress": "generateBuff", "last_stand": "powerup", "deflect": "instantBuff",
    "endure": "buff", "berserk": "powerup",
    "r_stone_skin": "generateBuff", "r_barkhide": "buff", "r_brace": "instantBuff",
    "r_hunters_mark": "buzzMagicHit", "r_thorn_coat": "generateBuff",
    "r_second_breath": "heal", "r_flame_edge": "windupFire", "r_cinder_guard": "windupFire",
    "r_hawk_eye": "instantBuff", "r_scale_ward": "generateBuff", "r_gale_step": "instantBuff",
}

# A cast that only gives back HP or SP still shows something when no HP came back.
SKILL_CAST_EFFECTS = {"resolve": effects.heal.GREEN, "second_wind": effects.heal.GREEN,
                      "r_second_breath": "#f0c04a"}

ATTACK_VOICES = ("clestAttack1", "clestAttack2")   # sounds/clestAttack1.mp3 etc.
HURT_VOICE = "clestHurt"                           # sounds/clestHurt.mp3
BANNER_TIME = 0.5


def _sounds():
    """New synth sounds for the battle (sound.py makes them; no files)."""
    try:
        import sound
    except Exception:
        return
    t, mix, chain, after, bell = sound.tone, sound.mix, sound.chain, sound.after, sound.bell
    new = {
        "whoosh": lambda: mix(t(0, ms=90, wave="noise", volume=0.12),
                              t(300, 1400, ms=90, wave="saw", volume=0.06)),
        "crit": lambda: mix(t(0, ms=200, wave="noise", volume=0.45),
                            t(220, 70, ms=220, volume=0.45),
                            after(15, t(1320, 660, ms=90, volume=0.2))),
        "miss": lambda: mix(t(0, ms=120, wave="noise", volume=0.08),
                            t(900, 380, ms=130, wave="sine", volume=0.18)),
        "ko": lambda: chain(t(440, 220, ms=80, volume=0.3),
                            mix(t(330, 90, ms=260, volume=0.3),
                                t(0, ms=260, wave="noise", volume=0.15))),
        "buff": lambda: chain(*[t(f, ms=45, wave="sine", volume=0.22)
                                for f in (660, 880, 1320)]),
        "debuff": lambda: chain(t(420, 300, ms=70, wave="square", volume=0.18),
                                t(300, 180, ms=110, wave="square", volume=0.18)),
        "ward": lambda: mix(bell(1046, ms=380, volume=0.18),
                            t(523, ms=200, wave="sine", volume=0.15)),
        "heartbeat": lambda: chain(t(75, 55, ms=70, wave="sine", volume=0.7),
                                   [0.0] * int(sound._rate * 0.07),
                                   t(65, 45, ms=90, wave="sine", volume=0.55)),
        "turn": lambda: chain(t(523, ms=40, wave="tri", volume=0.2),
                              t(784, ms=70, wave="tri", volume=0.2)),
        "target": lambda: t(1250, ms=18, wave="square", volume=0.1),
        "pine_down": lambda: chain(t(440, 200, ms=260, wave="sine", volume=0.3),
                                   t(200, 120, ms=200, wave="sine", volume=0.25)),
        "pine_up": lambda: chain(*[t(f, ms=50, wave="sine", volume=0.25)
                                   for f in (330, 440, 660)]),
        "defeat": lambda: chain(t(330, ms=220, volume=0.25), t(262, ms=220, volume=0.25),
                                t(196, ms=500, volume=0.25)),
        "spark": lambda: t(2100, 1500, ms=25, wave="square", volume=0.08),
    }
    for name, fn in new.items():
        sound.PRESETS.setdefault(name, fn)
        sound.UI_SOUNDS.setdefault(name, name)
    sound.UI_SOUNDS.setdefault("ward_up", "powerup")    # gaining Ward ("ward": it absorbs a hit)



class FullScreen(SQ.SquadScreen):
    """The battle on the whole dashboard. Falls back to SquadScreen's
    layout (inside the game screen's panels) on small screens."""

    show_victory_message = False

    def __init__(self, screen, game_screen, battle):
        cols, rows = screen.size()
        fw, fh = game_screen._cols(cols, rows)["frame"][2:]
        self.full = fw >= MIN_W and fh >= MIN_H
        self.hd = False                        # (a window that draws the boxes itself, see below)
        self._hidden = set()                   # ids not drawn (a flash frame)
        self._dissolving = {}                   # individual sprite pixels removed
        self._pop_layers = {}
        self._text_layers = {}
        self._crit = False
        self._chain = None
        self._effect_queue = []
        self._playing = []                     # effects on screen right now
        self._cue = None                       # the cast whose sound waits for its effect
        self._stealing = False                 # lifesteal: the hit's message goes first
        self._before = {}                      # id(who) -> how they looked before a status
        self._unhurt = {}                      # id(who) -> HP lost that isn't shown yet
        self._barriers = {}                    # id(who) -> Ward and Regen on screen
        self._debris = None                    # dust and earth from her hits (window/debris.py)
        self._act = None                       # Clest attacking (attacks.Act, a window only)
        self._hurts = {}                       # id(who) -> attacks.Hurt, what her last hit does
        self._stance = {}                      # id(who) -> her body in a buff pose, for the effect on it
        self._warding = None                   # who a Ward is being cast on
        self._action_depth = 0
        self.queued_basic = self._combo = None
        self._gone = set()
        self._pine_was_up = True
        if not self.full:
            super().__init__(screen, game_screen, battle)
            battle.fx = self
            _last["game"] = battle.game
            _last.pop("shown", None)
            return
        self.scr, self.gs, self.b = screen, game_screen, battle
        self._enemy_cells = {}
        self._announced = set()
        self.log = icons.IconLog()
        battle.say, battle.impact, battle.changed = self.say, self.impact, self.changed
        battle.fx = self
        self._settle()                         # (a Ward from before the fight is old news)
        _last["game"] = battle.game
        _last.pop("shown", None)
        self._crit = False
        self._chain = None
        self._gone = set()                     # fallen enemies already dissolved
        self._pine_was_up = True
        self._next_at, self._talk, self._hit = 0.0, 0, None
        self._pending, self.popups = [], []
        self._bar = {}                         # (panel id, key) -> Bar
        self.frame = tui.Panel(screen, 0, 0, 1, 1, border="double", border_color="red",
                               layout=self.at("frame"))
        self.logp = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="gray",
                              title=HINT, title_color="gray", layout=self.at("log"))
        self.infop = tui.InfoPanel(screen, 0, 0, 1, 1, title="Info", layout=self.at("info"))
        self.speed_bar = tui.Panel(screen, 0, 0, 1, 1, border=None,
                                   layout=self.at("speed"))
        self.speed_bar.on_draw = lambda p: self._draw_speed()
        self.stage = tui.Panel(screen, 0, 0, 1, 1, border=None, layout=self.at("stage"))
        self.party = tui.Panel(screen, 0, 0, 1, 1, title="Party", border="round",
                               border_color="yellow", layout=self.at("party"))
        self.skill_box = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="yellow",
                                   title="Skills", layout=self.at("skills"))
        self.spell_box = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="cyan",
                                   title="Spells", layout=self.at("spells"))
        title = next((e.skill for e in battle.enemies if getattr(e, "skill", None)), None)
        self.foes = tui.Panel(screen, 0, 0, 1, 1, title=title or "Enemies", border="round",
                              border_color="red", layout=self.at("foes"))
        import skill_panel
        self.skills = skill_panel.SkillPanel(screen, battle, self.skills_layout, info=self.infop,
                                              header=False)
        from .turnflow import spell_cost
        self.spells = skill_panel.SpellPanel(screen, battle, self.spells_layout, spell_cost)
        self.speed_bar.glass = 0
        self.hd = battlehud.on(self)        # a window draws the boxes itself
        self.look = battlehud.look(self) if self.hd else None
        self.ground = battlehud.ground(self) if self.hd else None
        self.ground_at = None, 0            # (stage size, the farthest feet)
        self.tip = 0                        # which general text the Info box has
        self.speed_ahead = self.speed_spent = self.speed_carded = False
        self.speed_key = object()           # (see battlehud.speed_state)
        self.speed_held = None              # (see battlehud.last_speed)
        if self.hd:
            self.logp.set_title(None)       # (the hint bar has the keys)
            self.scr.raise_layer(self.speed_bar)     # it overlaps the sky's first row
            show = self.infop.show

            def show_info(summary="", details=""):
                self.info_idle = not (summary or details)
                if self.info_idle:
                    summary, details = battlehud.TIPS[self.tip % len(battlehud.TIPS)]
                show(summary, details)
            self.infop.show = show_info
            show_info()
            self.party.art = lambda: battlehud.party_art(self)
            self.foes.art = lambda: battlehud.foes_art(self)
            for panel in (self.skills, self.spells):
                panel.visible = False       # (battlehud writes in their boxes)
        self._load_sprites()
        self.logp.add_ticker(self._type_tick)
        self.stage.add_ticker(self._pop_tick)
        self.party.add_ticker(self._roll_tick)
        self.draw()

    # ---- geometry
    def geom(self, c, r):
        fx, fy, fw, fh = self.gs._cols(c, r)["frame"]
        if battlehud.on(self):
            return battlehud.geom(fx, fy, fw, fh)
        x, y, w, h = fx + 1, fy + 1, fw - 2, fh - 2
        info_w = max(26, min(40, w // 3))
        top = max(5, min(TOP_H, h - 18))
        hud = min(HUD_H, max(4, h - top - 3 - 8))
        if self._big() and h - top - hud - 3 == 19:
            hud -= 1  # Reserve 16 portrait rows plus the arrow and meters.
        hud_y = y + h - hud
        wide = w >= 110              # room for Pine's spells beside the skills
        party_w = min(40, w * 31 // 100) if wide else max(20, w // 4)
        skills_w = min(26, w * 18 // 100) if wide else max(19, w // 5)
        spells_w = min(22, w * 17 // 100) if wide else 0
        sx = x + party_w
        fx2 = sx + skills_w + spells_w
        return {
            "frame": (fx, fy, fw, fh),
            "log": (x, y, w - info_w, top),
            "info": (x + w - info_w, y, info_w, top),
            "speed": (x, y + top + 1, w, 2),
            "stage": (x, y + top + 3, w, h - top - hud - 3),
            "party": (x, hud_y, party_w, hud),
            "skills": (sx, hud_y, skills_w, hud),
            # Without the room, the skills' box shows the spells on Pine's turn.
            "spells": (sx + skills_w, hud_y, spells_w, hud) if wide else
                      (sx, hud_y, skills_w, hud),
            "foes": (fx2, hud_y, x + w - fx2, hud),
        }

    def at(self, name):
        return lambda c, r: self.geom(c, r)[name]

    def skills_layout(self, cols, rows):
        if not getattr(self, "full", False):
            return super().skills_layout(cols, rows)
        x, y, w, h = self.geom(cols, rows)["skills"]
        return x + 1, y + 1, w - 2, h - 2

    def spells_layout(self, cols, rows):
        x, y, w, h = self.geom(cols, rows)["spells"]
        return x + 1, y + 1, w - 2, h - 2

    def _cmd_layout(self, count):
        if not self.full:
            return super()._cmd_layout(count)
        actor = getattr(self, "_choosing", None) or self.b.acting or self.b.clest

        def layout(c, r):
            x, y, w, h = self.geom(c, r)["stage"]
            spots = self._spots(w, h)
            row, col = spots[id(actor)]
            pw, ph = self._dimensions(w, h)
            height = min(count + 2, h)
            left = col + pw + 1
            if actor is self.b.clest and left + CMD_W > min(spots[id(e)][1] for e in self.b.enemies):
                left = col - CMD_W - 1
            elif actor is self.b.clest and tui.core.backend is not None:
                from window import wield      # not over what she holds, if there is room beside it
                clear = left + wield.reach_of(wield.held())*pw//16
                if clear + CMD_W <= min(spots[id(e)][1] for e in self.b.enemies):
                    left = clear
            return x + left, y + max(0, min(h - height, row + (ph-height)//2)), CMD_W, height
        return layout

    def _info(self):
        return self.infop if self.full else super()._info()

    def _popup(self, x, y, w, h):
        if not self.full:
            return super()._popup(x, y, w, h)

        def layout(c, r):
            cx, cy, cw, ch = self._cmd_layout(5)(c, r)
            fx, fy, fw, fh = self.geom(c, r)["frame"]
            height = min(h, fh - 2)
            left = cx + cw + 1 + (29 if x > 6 else 0)
            if left + w >= fx + fw:
                left = cx - w - 1 if cx - w > fx else fx + fw - w - 1
            return left, max(fy+1, min(cy, fy+fh-height-1)), w, height
        return layout

    @property
    def multi(self):
        return len(self.b.enemies) > 1

    # ---- where everyone stands on the stage
    @staticmethod
    def _dimensions(w, h):
        return (8, 4) if h < 19 or w < 110 else (16, 8)

    def _big(self):
        return len(self.b.enemies) == 1 and SQ.big_boss(SQ.kind(self.b.enemies[0]))

    def _enemy_size(self, w, h):
        if self._big():
            if h >= 20 and w >= 84:
                return 32, 16
            if h >= 12:
                return 16, 8
        return self._dimensions(w, h)

    def _spots(self, w, h):
        pw, ph = self._dimensions(w, h)
        n = len(self.b.enemies)
        # A window has names over the heads and statuses under the bars.
        high = 2 if tui.core.backend is None else 4
        span = max(0, h - ph - (4 if tui.core.backend is None else 8))
        lift = min(span, ph // 2 + 1)
        back = max(1, min(w // 12, (w - (n+2)*pw - 2*CMD_W - 2*n - 4)//2))
        out = {id(self.b.pine): (high + (span-lift)//2, back),
               id(self.b.game.clest): (high + (span+lift)//2, back+pw+CMD_W+2)}
        dy = min(ph + 4, span // max(1, n-1))
        start = high + (span - dy*(n-1))//2
        ew, eh = self._enemy_size(w, h)
        right = w - ew - back
        if self._big():
            # (in a window: its name above, its bars below)
            start = (h - eh)//2 if tui.core.backend is None else max(0, min(2, h - eh - 1))
        for i, e in enumerate(self.b.enemies):
            offset = (i % 2)*(pw//2 + 2) if dy >= ph+4 else (n-1-i)*(pw+1)
            out[id(e)] = (start + i*dy, right-offset)
        return out

    def spots(self):
        return self._spots(self.stage.iw, self.stage.ih)

    def _pos(self, who):
        if not self.full:
            return super()._pos(who)
        row, col = self.spots()[id(who)]
        return self.stage, row, col

    def _size(self, who):
        if not self.full:
            return super()._size(who)
        if any(who is e for e in self.b.enemies):
            return self._enemy_size(self.stage.iw, self.stage.ih)
        return self.pr_w, self.pr_h

    def _cells(self, who):
        is_enemy = any(who is e for e in self.b.enemies)
        if is_enemy and (self.full or self.multi):
            return self._enemy_cells.get(id(who))
        if is_enemy:
            return self.portraits.get(id(self.b.enemies[0]))
        return self.portraits.get(id(who))

    # ---- drawing
    def _backdrop(self):
        st = self.stage
        rng = random.Random(7)
        horizon = max(2, st.ih // 3)
        for r in range(horizon):
            for _ in range(max(1, st.iw // 18)):
                st.write(r, ".", fg=STAR, col=rng.randrange(max(1, st.iw)))
        st.write(horizon, "─" * st.iw, fg=FLOOR)
        for i, r in enumerate(range(horizon + 3, st.ih, 4)):
            st.write(r, ("┄   " * (st.iw // 4 + 1))[i % 2 * 2:][:st.iw], fg=FLOOR)

    def _load_sprites(self):
        battle = self.b
        self.pr_w, self.pr_h = self._dimensions(self.stage.iw, self.stage.ih)
        self.half = self.pr_w == 8
        self.portraits = {
            id(battle.clest): icons.portrait(["clest"], self.half),
            id(battle.pine): icons.portrait(["pine"], self.half),
        }
        self._enemy_dims = self._enemy_size(self.stage.iw, self.stage.ih)
        for e in battle.enemies:
            self._enemy_cells[id(e)] = icons.portrait(
                [SQ.kind(e), "enemy"], half=self._enemy_dims[0] == 8,
                flip=True, size=max(16, self._enemy_dims[0]))

    def _meters(self, who, row, col, enemy):
        """Leave one half-cell pixel clear, then HP and the resource."""
        pw, ph = self._size(who)
        width = min(24 if pw == 32 else 12, pw)
        x = col + (pw - width)//2
        resource = next((key for key in ("MP", "SP")
                         if key in who.stats and who.most(key) > 0), None)
        def filled(key):
            if key is None or key not in who.stats or self.now(who, key) <= 0:
                return 0
            return min(width, max(1, round(width * self.now(who, key) / max(1, who.most(key)))))
        hp, power = filled("HP"), filled(resource)
        trail = hp
        if enemy:
            index = self.b.enemies.index(who)
            bar = self._bar.get((id(self.foes), f"foe{index}", "HP"))
            if bar and bar.ghost > bar.value:
                self._meter_trailing = True
                trail = min(width, max(hp + 1, round(width * bar.ghost / bar.maximum)))
        health = "#ef5454" if enemy else self.hp_color(who, "#6bda73")
        energy = "#55b5f6" if resource == "MP" else "#eaba49"
        if self.stage.art is not None:
            hp = self.now(who, "HP")
            bars = [("HP", hp / max(1, who.most("HP")), health, "#452f37")]
            if resource:
                bars.append((resource, who.now(resource) / who.most(resource), energy, "#27313c"))
            self.stage.art.append({"kind": "meter", "who": id(who), "x": x, "y": row + ph - (.45 if pw == 32 else 0),
                                   "w": width, "bars": bars,
                                   "text": f"{hp}/{who.most('HP')}" if enemy else None})
            if enemy and who.alive:
                battlehud.draw_foe(self, who, row, col)
            marks = [(m.name, m.number) for m in self.marks(who)] if who.alive else []
            if marks:
                # Under the bars; a big boss's bars are at the very bottom.
                beside = pw == 32
                self.stage.art.append({"kind": "statuses", "who": id(who), "marks": marks,
                                       "beside": beside, "y": row + ph + (-.9 if beside else .4 if enemy else 0),
                                       "x": x if beside else x + width/2})
            return
        for i in range(width):
            self.stage.write(row + ph, "\u2584", col=x+i,
                             fg=health if i < hp else "white" if i < trail else "#452f37", bg="black")
            if resource:
                self.stage.write(row + ph + 1, "\u2580", col=x+i,
                                 fg=energy if i < power else "#27313c", bg="black")

    def _draw_portraits(self, panel=None):
        if not self.full:
            return super()._draw_portraits(panel)
        st, b = self.stage, self.b
        if (self._dimensions(st.iw, st.ih) != (self.pr_w, self.pr_h) or
                self._enemy_dims != self._enemy_size(st.iw, st.ih)):
            self._load_sprites()
        st.clear_content()
        art = st.art = None if tui.core.backend is None else []
        if self._debris is not None and art is not None:
            art.append({"kind": "debris", "debris": self._debris, "unit": 2 if self.half else 1})
        if art is None:
            self._backdrop()
        acting = getattr(self, "_choosing", None) or b.acting
        for who in [b.pine, b.game.clest] + list(b.enemies):
            if id(who) in self._hidden:
                continue
            is_enemy = any(who is e for e in b.enemies)
            if is_enemy and not who.alive and id(who) in self._gone:
                continue
            row, col = self.spots()[id(who)]
            cells = self._cells(who)
            down = who is b.pine and "HP" in b.pine.stats and not b.pine.alive
            if cells and not down:
                erased = self._dissolving.get(id(who))
                if erased:
                    cells = self._masked_cells(cells, erased)
                receiver, dx = getattr(self, "_recoil", (None, 0))
                shift = dx if who is receiver else 0
                if art is not None:
                    act = self._act if who is b.game.clest else None
                    art.append({"kind": "acting" if act else "sprite", "who": id(who), "cells": cells,
                                "x": col, "y": row, "dx": shift, "phase": col*.7,
                                "act": act,
                                "hurt": self._hurts.get(id(who)),
                                "light": None if who is not acting else "red" if is_enemy
                                else "cyan" if who is b.pine else "yellow"})
                else:
                    st.blit(st.ix + col + shift, st.ix + row, cells,
                            clip=(st.ix, st.ix, st.ix + st.iw, st.ix + st.ih))
            elif down:
                st.write(row + self.pr_h - 1, "zzz"[:self.pr_w].center(self.pr_w),
                         fg="gray", col=col)
            else:
                name = str(who.name)[:self.pr_w]
                st.write(row + self.pr_h // 2, name.center(self.pr_w),
                         fg="red" if is_enemy else "yellow", col=col)
            # ▼: whose turn (party), or Clest's target (enemies)
            self._meters(who, row, col, is_enemy)
            mark = None
            if is_enemy and who is acting:
                mark = "red"                              # it's acting
            elif not is_enemy and who is acting:
                mark = "cyan" if who is b.pine else "yellow"
            selected = getattr(self, "_selecting", None)
            if selected is not None:
                mark = "yellow" if selected is who else None
            if self._act and who is b.game.clest:
                mark = None                            # (she isn't there)
            if mark and art is not None:
                art.append({"kind": "arrow", "color": mark, "y": max(1, row - (3 if is_enemy else 1)),
                            # (a big boss's name is in the way)
                            "x": col + (2 if self._size(who)[0] == 32 else self._size(who)[0] / 2)})
            elif mark:
                # Half-cell pixels: 11111 / 01110 / 00100, then a clear pixel.
                x = col + (self._size(who)[0] - 5) // 2
                st.write(row - 2, "\u2580\u2588\u2588\u2588\u2580", col=x, fg=mark, bg="black")
                st.write(row - 1, "  \u2580  ", col=x, fg=mark, bg="black")

    def _pop_layer(self, panel):
        layer = self._pop_layers.get(panel)
        if layer is None:
            layer = tui.PixelOverlay(panel.x, panel.y, panel.w, panel.h)
            layer.cover_glyphs = BACKDROP_GLYPHS
            self.scr.add(layer, panel.z)
            panel.children.append(layer)
            self._pop_layers[panel] = layer
        elif (layer.x, layer.y, layer.w, layer.h) != (panel.x, panel.y, panel.w, panel.h):
            layer.resize(panel.x, panel.y, panel.w, panel.h)
        return layer

    def _start_pops(self):
        now = time.monotonic()
        for pop in self._pending:
            pop["t0"] = now
            self.popups = [q for q in self.popups
                           if q["who"] is not pop["who"]]
            self.popups.append(pop)
        self._pending = []
        self._draw_pops(now)

    def _pop_tick(self, now):
        # A bar can still be catching up after the last damage number fades.
        if getattr(self, "_meter_trailing", False):
            self._meter_trailing = False
            self._draw_pops(now)
            return True
        return super()._pop_tick(now)

    def _draw_pops(self, now):
        live = [q for q in self.popups
                if now - q["t0"] < self.POP_TIME]
        gone = len(live) != len(self.popups)
        self.popups = live
        for layer in [*self._pop_layers.values(), *self._text_layers.values()]:
            layer.clear()
        panels = (self.stage,) if self.full else (self.big, self.pine_box)
        for panel in panels:
            self._draw_portraits(panel)
        fighters = [self.b.pine, self.b.game.clest if self.full else self.b.clest, *self.b.enemies]
        if not live:
            return gone
        occupied = {p: [] for p in panels}
        for who in fighters:
            p, row, col = self._pos(who)
            w, h = self._size(who)
            occupied[p].append((col, row-2 if self.full else row, w, h+4 if self.full else h))
        from testcontent import ui
        for p in panels:
            occupied[p].extend((m.x-p.x-p.ix, m.y-p.y-p.ix, m.w, m.h)
                               for m in ui._stack if m.screen is self.scr and m.visible)
        for q in live:
            p, row, col = self._pos(q["who"])
            w, h = self._size(q["who"])
            rise = int(now - q["t0"] > self.POP_TIME*.4)
            y = row + h//2 - rise
            width = len(q["text"])
            # Find the nearest clear side, even in a tightly packed trio.
            best = None
            for r in sorted(range(p.ih), key=lambda r: abs(r-y)):
                if best and 2*abs(r-y) > best[0]:
                    break
                blocks = [(x, x+bw) for x, top, bw, bh in occupied[p] if top <= r < top+bh]
                for side in (-1, 1):
                    c = col-width-1 if side < 0 else col+w+1
                    for left, right in sorted(blocks, reverse=side < 0):
                        if c < right and c+width > left:
                            c = left-width if side < 0 else right
                    if 0 <= c <= p.iw-width:
                        if not self.full and any(
                            cell and cell[0] != " " for cell in
                            p.grid[p.ix+r][p.ix+c:p.ix+c+width]
                        ):
                            continue  # don't cover stats on the compact view
                        dist = min(abs(c+width-col), abs(c-col-w))
                        candidate = (dist + 2*abs(r-y), r, c)
                        if best is None or candidate < best:
                            best = candidate
            if best:
                _, r, c = best
                if getattr(p, "art", None) is not None:
                    p.art.append({"kind": "pop", "over": True, "text": q["text"], "fg": q["fg"], "t0": q["t0"],
                                  "crit": q.get("crit"),
                                  "time": self.POP_TIME, "x": col + w/2, "y": row + h/4})
                    continue
                layer = self._text_layers.get(p)
                if layer is None:
                    layer = tui.Layer(p.x, p.y, p.w, p.h)
                    self.scr.add(layer, p.z)
                    p.children.append(layer)
                    self._text_layers[p] = layer
                elif (layer.x, layer.y, layer.w, layer.h) != (p.x, p.y, p.w, p.h):
                    layer.resize(p.x, p.y, p.w, p.h)
                layer.put(p.ix+c, p.ix+r, q["text"], fg=q["fg"], bg="#10121c", bold=True)
                occupied[p].append((c, r, width, 1))
        return bool(live) or gone

    def speed_popup(self, who):
        from .turnflow import speed_notice
        speed_notice(self, who)

    def _bar_on(self, panel, key, row, col, width, fighter, stat, fg):
        k = (id(panel), key, stat)
        bar = self._bar.get(k)
        if bar is None or bar.row != row:
            bar = panel.bar(row, self.now(fighter, stat), fighter.most(stat), fg=fg,
                            show_value=False, width=max(3, width), col=col)
            bar.style = "slim"
            self._bar[k] = bar
        if bar.maximum != fighter.most(stat):
            bar.set(self.now(fighter, stat), fighter.most(stat), animate=False)
        elif bar.value != self.now(fighter, stat):
            bar.set(self.now(fighter, stat))
        bar.draw()

    def hp_color(self, fighter, base="green"):
        frac = self.now(fighter, "HP") / max(1, fighter.most("HP"))
        return base if frac > 0.5 else "yellow" if frac > LOW_HP else "red"

    def _stat_row(self, panel, key, row, fighter, stat, fg, col=0, width=None):
        width = panel.iw - col if width is None else width
        if stat == "HP" and fg == "green":
            fg = self.hp_color(fighter)
        label = f"{stat} {self.now(fighter, stat)}/{fighter.most(stat)}"
        lw = 12
        panel.write(row, " " * width, col=col)
        panel.write(row, label[:lw - 1], fg="gray", col=col)
        self._bar_on(panel, key, row, col + lw, width - lw, fighter, stat, fg)
        self._bar[(id(panel), key, stat)].fg = fg

    def _draw_abilities(self):
        if self.hd:
            return battlehud.draw_abilities(self)
        b, c, p = self.b, self.b.clest, self.b.pine
        self._title(self.skill_box, f"Skills {len(c.equipped())}/{c.skill_slots()}")
        self._title(self.spell_box, f"Spells {len(p.equipped_spells())}/{p.spell_slots()}")
        if self.spell_box.x == self.skill_box.x:     # one box for both
            pine = (getattr(self, "_choosing", None) or b.acting) is p
            for panel in (self.spell_box, self.spells):
                panel.visible = pine
            for panel in (self.skill_box, self.skills):
                panel.visible = not pine
        else:
            for panel in (self.spell_box, self.spells, self.skill_box, self.skills):
                panel.visible = True
        self.skills.draw()
        self.spells.draw()

    @staticmethod
    def _title(panel, title):
        if panel.title != title:
            panel.set_title(title)

    def _roll_tick(self, now):
        """Icons and lists too long for their box take turns."""
        beat = (int(now / status_icons.PAGE_TIME), int(now / 3))
        if beat == getattr(self, "_beat", None):
            return False
        self._beat = beat
        self._draw_party()
        self._draw_foes()
        self._draw_abilities()
        return True

    # ---- what is on screen, which trails the rules until the effect has played
    def now(self, who, stat):
        """A fighter's HP, SP or MP as shown."""
        value = who.now(stat)
        if stat != "HP":
            return value
        waiting = sum(q.healed for q in (*self._playing, *self._effect_queue) if q.args[0] is who)
        return max(0, min(who.most("HP"), value - waiting + self._unhurt.get(id(who), 0)))

    def stat(self, who, name):
        """defense, spd, atk, evasion or resistance as shown."""
        before = self._before.get(id(who))
        return before[name] if before else getattr(who, name)

    def hold(self, who):
        """Keep showing this fighter as it is until the next effects are over."""
        if id(who) not in self._before:
            self._before[id(who)] = {"marks": self.marks(who), **{
                name: getattr(who, name, 0)
                for name in ("defense", "spd", "atk", "evasion", "resistance")}}

    def _barrier(self, who):
        """(Ward, Regen) a fighter has."""
        b = self.b
        if who is b.clest:
            return b.ward, b.regen
        if who is b.pine:
            return getattr(b, "pine_ward", 0), getattr(b, "pine_regen", 0)
        return 0, 0

    def _notice_barriers(self):
        """Ward and Regen are plain numbers of the battle: see what grew."""
        cast, self._warding = self._warding, None
        for who in (self.b.clest, self.b.pine):
            has = self._barrier(who)
            had = self._barriers.setdefault(id(who), has)
            for name, new, old in zip(("Regen", "Ward"), has[::-1], had[::-1]):
                if new > old or (name == "Ward" and who is cast and new):
                    self.on_status(who, name)

    def _settle(self):
        """The effects are over: show everything as it is."""
        waiting = {id(q.args[0]) for q in self._effect_queue if q.status}
        self._before = {k: v for k, v in self._before.items() if k in waiting}
        self._unhurt.clear()
        for who in (self.b.clest, self.b.pine):
            self._barriers[id(who)] = self._barrier(who)

    def marks(self, who):
        """Everything shown on a fighter, as status_icons.Mark: Ward and Regen
        first, then the bad statuses, then the good ones."""
        b, out = self.b, []
        if id(who) in self._before:
            return self._before[id(who)]["marks"]
        clest, pine = who is b.clest, who is b.pine
        if clest or pine:
            has = self._barrier(who)
            ward, regen = map(min, has, self._barriers.get(id(who), has))
            if ward:
                out.append(status_icons.Mark("Ward", ward))
            if regen:
                out.append(status_icons.Mark("Regen", regen))
        return out + sorted(status_icons.marks(b.statuses.of(who)), key=lambda m: m.good)

    @staticmethod
    def _pixel_bar(panel, row, col, width, now, most, color, empty):
        """A bar one mini pixel high; the clear half below keeps it off the
        icons."""
        filled = min(width, max(1, round(width * now / max(1, most)))) if now > 0 else 0
        for i in range(width):
            panel.write(row, "\u2580", fg=color if i < filled else empty, col=col+i)

    def _draw_party(self):
        """Per member: name and numbers, two mini-pixel bars, status icons."""
        if not self.full:
            return super()._draw_party()
        if self.hd:
            return battlehud.draw_party(self)
        p, b = self.party, self.b
        p.clear_content()
        now = time.monotonic()
        roomy = p.ih >= 7
        for index, who in enumerate((b.clest, b.pine)):
            top = index * (4 if roomy else 2)
            turn = who is (getattr(self, "_selecting", None) or getattr(self, "_choosing", None) or b.acting)
            own = "yellow" if who is b.clest else "cyan"
            p.write(top, ("> " if turn else "  ") + who.name, fg=own, bold=True)
            power = "MP" if who is b.pine else "SP"
            tones = {"HP": (self.hp_color(who, "#6bda73"), "#452f37"),
                     "SP": ("#eaba49", "#3d3524"), "MP": ("#55b5f6", "#27313c")}
            stats = [s for s in ("HP", power) if s in who.stats]
            if not roomy:                # two rows each: tags, then short bars
                for i, stat in enumerate(stats):
                    room = p.iw // 2
                    p.write(top + 1, str(self.now(who, stat)).rjust(4), fg=tones[stat][0], col=i * room)
                    self._pixel_bar(p, top + 1, i * room + 5, room - 5, self.now(who, stat),
                                    who.most(stat), *tones[stat])
                if who.alive:
                    status_icons.draw_chips(p, top, 8, p.iw - 8, self.marks(who), now)
                continue
            low = who.alive and self.now(who, "HP") <= who.most("HP") * LOW_HP
            half = (p.iw - 9) // 2          # numbers over their own bar
            for i, stat in enumerate(stats):
                color = tones[stat][0]
                if stat == "HP" and low:
                    color = tui.glow("#ff5c5c", dim=.6, period=1.2)
                number = f"{self.now(who, stat)}/{who.most(stat)}"
                if len(number) + 3 < half:
                    number = f"{stat} {number}"
                col = 10 + i * half
                p.write(top, number[:half], fg=color, col=col, bold=True)
                self._pixel_bar(p, top + 1, col, half - 1, self.now(who, stat), who.most(stat),
                                *tones[stat])
            facts = [f"DEF {self.stat(who, 'defense'):g}", f"SPD {self.stat(who, 'spd'):g}"]
            short = top + 4 > p.ih       # a big boss takes one row from Pine
            if short:                    # so DEF and SPD take turns
                facts = [facts[int(now / status_icons.PAGE_TIME) % 2]]
            for i, text in enumerate(facts):
                p.write(top + 2 + i, text, fg="gray", col=2)
            if "HP" in who.stats and not who.alive:
                left = max(1, SQ.PINE_GETS_UP - getattr(b, "pine_down", 0))
                p.write(top + 2, f"knocked out, up in {left}", fg="red", col=10)
                continue
            draw = status_icons.draw_chips if short else status_icons.draw_icons
            draw(p, top + 2, 10, p.iw - 10, self.marks(who), now)

    def _draw_foes(self):
        if self.hd:
            return battlehud.draw_foes(self)
        p, b = self.foes, self.b
        p.clear_content()
        n = len(b.enemies)
        step = 4 if n == 2 else 3 if p.ih >= 3 * n else 2
        alive = sum(1 for e in b.enemies if e.alive)
        title = next((e.skill for e in b.enemies if getattr(e, "skill", None)), None)
        want = f"{title or 'Enemies'} {alive}/{n}" if n > 1 else (title or "Enemy")
        if p.title != want:
            p.set_title(want)
            self._bar = {k: v for k, v in self._bar.items() if k[0] != id(p)}
        longest = max(len(combat.enemy_label(str(e.name))) for e in b.enemies) + 2
        alone = n == 1 and p.ih >= 7    # room for a full-width HP row
        name_w = max(8, min(longest, p.iw - (8 if alone else 22)))
        for i, e in enumerate(b.enemies):
            top = i * step
            aimed = e is getattr(self, "_selecting", None) and e.alive and b.result is None
            mark = "> " if aimed and n > 1 else "  "
            nm = mark + self.short_name(e, name_w - len(mark))
            if not e.alive:
                p.write(top, nm, fg="gray")
                p.write(top, "defeated", fg="gray", col=name_w + 1)
                continue
            fg = "yellow" if aimed or SQ._starred(e) else "red"
            p.write(top, nm, fg=fg, bold=True)
            lv = f"Lv {e.level}"
            p.write(top, lv, fg="gray", col=name_w + 1)
            hp_col = name_w + len(lv) + 2
            if alone:
                top += 1
                hp_col = 2
            self._stat_row(p, f"foe{i}", top, e, "HP", "red", col=hp_col,
                           width=p.iw - hp_col)
            if n <= 2 or p.ih >= 3*n:
                summary = "   ".join(f"{word} {self.stat(e, name):g}" for word, name in
                                     (("ATK", "atk"), ("DEF", "defense"), ("SPD", "spd")))
                p.write(top + 2, summary, col=2, fg="gray")
            col = 2
            move = getattr(e, "intent", None)
            if move is not None:
                import testcontent.feel as F
                name = F.intent_name(b, e) or ""
                hits = SQ.strikes(move)
                for text, color, bold in (("Next: ", "gray", False),
                                          (name, "red" if hits else "magenta", True)):
                    p.write(top + 1, text[:max(0, p.iw - col)], fg=color, bold=bold, col=col)
                    col += len(text)
                if getattr(e, "intent_target", None) is b.pine and hits:
                    p.write(top + 1, " -> Pine"[:max(0, p.iw - col)], fg="cyan", bold=True, col=col)
                    col += len(" -> Pine")
                col += 2
            marks, now = self.marks(e), time.monotonic()
            if alone:
                status_icons.draw_icons(p, p.ih - 2, 2, p.iw - 2, marks, now)
            elif step == 4 and p.ih >= 8:
                status_icons.draw_chips(p, top + 3, 2, p.iw - 2, marks, now)
            else:
                status_icons.draw_chips(p, top + 1, col, p.iw - col, marks, now)

    def _draw_log(self):
        if not self.full:
            return super()._draw_log()
        p = self.logp
        self.log.draw(p, 0, p.ih)
        if not self.typing and not getattr(self, "automatic", False):
            p.write(p.ih - 1, ">", fg="yellow", col=p.iw - 2, bold=True)

    def _draw_speed(self):
        if self.hd:
            return battlehud.draw_speed(self)
        p = self.speed_bar
        p.clear_content()
        owner, progress, threshold, gap = battlehud.last_speed(self, self.b.speed_progress)
        color = ("#62ff91" if owner is self.b.clest else "#ff536d") if owner else "gray"
        width = min(p.iw, 20)
        filled = min(width, max(0, int(width * progress / max(1, threshold))))
        col = (p.iw - width) // 2
        for i in range(width):
            p.put(p.ix + col + i, p.ix, "\u2580",
                  fg=color if i < filled else "#39404a", bg=tui.INHERIT)
        label = owner.name if owner else "Speed tied"
        p.write(1, label, fg=color, align="center",
                bold=bool(owner and progress + gap >= threshold))

    def draw(self):
        if not self.full:
            return super().draw()
        with self.scr.lock:
            # In a window the scene lies behind the battle; its boxes are solid.
            self.frame.art = None if tui.core.backend is None else [
                battlehud.backdrop(self)]
            self._draw_log()
            self._draw_speed()
            self._draw_party()
            self._draw_foes()
            self._draw_pops(time.monotonic())
            if getattr(self, "spells", None):
                self._draw_abilities()

    def _land_hit(self):
        target, self._hit = self._hit, None
        if target is None:
            return
        tui.sfx("hit")
        strong = self._crit
        self._crit = False
        self._hitstop(target, strong)

    def close(self):
        if self._chain is not None:
            self._chain.close()
            self._chain = None
        if not self.full:
            return super().close()
        for p in (self.skills, self.spells, self.foes, self.skill_box, self.spell_box, self.party,
                  self.stage, self.speed_bar, self.infop, self.logp, self.frame):
            p.close()
        self.scr.render()

    # ---- effects
    def _layer(self):
        """Particle layer under menus and reports, clipped to the stage (in a
        window also the sky above it, where the speed bar is)."""
        if self.full:
            st = self.stage
            sky = battlehud.SKY if self.hd else 0
            layer = tui.PixelOverlay(st.x+st.ix, st.y+st.ix-sky, st.iw, st.ih+sky)
            layer.cover_glyphs = BACKDROP_GLYPHS
            self.scr.add(layer, st.z)
        else:
            cols, rows = self.scr.size()
            layer = tui.PixelOverlay(0, 0, cols, rows)
            self.scr.add(layer, max(self.big.z, self.pine_box.z))
        return layer

    @staticmethod
    def _stamp(layer, x, y, mask, color):
        # Effects use absolute screen mini-pixels, layers use local ones.
        layer.stamp(x-layer.x, y-2*layer.y, mask, color)

    particles = render_particles

    def banner(self, text, color="yellow", blinks=2):
        """Important words in the log strip, never over the sprites."""
        if not self.full:
            return
        p = self.logp
        line = text[:p.iw]
        x = p.x + p.ix + (p.iw-len(line))//2
        y = p.y + p.ix + p.ih//2
        cols, rows = self.scr.size()
        layer = self.scr.add(tui.Layer(0, 0, cols, rows), p.z)
        try:
            for i in range(blinks*2-1):
                with self.scr.lock:
                    layer.clear()
                    if i % 2 == 0:
                        layer.put(x, y, line, fg=color, bg="#10121c", bold=True)
                    self.scr.render()
                self.playout_wait(BANNER_TIME/(blinks*2-1))
        finally:
            self.scr.remove(layer)

    @staticmethod
    def _sprite_pixels(cells):
        """Yield only occupied mini pixels, not transparent background."""
        for r, row in enumerate(cells or []):
            for c, cell in enumerate(row):
                if cell is None:
                    continue
                ch, style = cell
                fg, bg = style[:2]
                if ch not in ("\u2580", "\u2584", "\u2588"):
                    continue
                top = bg if ch == "\u2584" else fg
                bottom = bg if ch == "\u2580" else fg
                if top not in (None, tui.INHERIT):
                    yield c, 2*r, top
                if bottom not in (None, tui.INHERIT):
                    yield c, 2*r+1, bottom

    @classmethod
    def _masked_cells(cls, cells, erased):
        """Rebuild a dissolving sprite, revealing its real backdrop."""
        out = [[None for _ in row] for row in cells]
        for x, y, color in cls._sprite_pixels(cells):
            if (x, y) in erased:
                continue
            r = y//2
            if y % 2 == 0:
                out[r][x] = ("\u2580", (color, None, False))
            elif out[r][x] is None:
                out[r][x] = ("\u2584", (color, None, False))
            else:
                out[r][x] = ("\u2580", (out[r][x][1][0], color, False))
        return out

    def dissolve(self, who):
        """A fallen enemy breaks into its own colored mini pixels."""
        cells = self._cells(who)
        if not cells:
            self._gone.add(id(who))
            return
        spots = list(self._sprite_pixels(cells))
        random.shuffle(spots)
        layer = self._layer()
        try:
            steps = 5
            for f in range(1, steps+1):
                with self.scr.lock:
                    layer.clear()
                    cut = len(spots)*f//steps
                    self._dissolving[id(who)] = {(c, r) for c, r, _ in spots[:cut]}
                    self._draw_portraits()
                    x0, y0 = self._corner(who)
                    for c, r, color in spots[max(0,cut-8):cut]:
                        self._stamp(layer, x0+c+f, 2*y0+r-f, ("1",), color)
                    self.scr.render()
                self.playout_wait(0.05)
            self._gone.add(id(who))
        finally:
            self._dissolving.pop(id(who), None)
            self.scr.remove(layer)
            self._draw_portraits()

    def on_skill_cast(self, key):
        if key in SKILL_CAST_SOUNDS:
            self._cue = key                    # (heard when the effect starts)

    def _cast_sound(self):
        key, self._cue = self._cue, None
        if key:
            sound.play(SKILL_CAST_SOUNDS[key])

    def on_status(self, who, name):
        # Each hit still applies its stack. Only queue the first visual per target.
        if any(q.status == name and q.args[0] is who for q in self._effect_queue):
            return
        audible = getattr(self.b, "_executing_skill", None) not in SKILL_CAST_SOUNDS
        source = self.b.acting or self.b.enemy
        color = getattr(source, "effect_colors", {}).get(name)
        options = {"color": color} if color else {}
        if name == "Ward" and audible:
            options["sfx"] = "ward_up"
        self._queue_effect(Queued(effects.status, (who, name), dict(
            audible=audible, duration=effects.DURATION, **options), status=name, pose=self._buff_pose(who, name)))

    def _buff_pose(self, who, name):
        """Clest poses for a buff that she casts on herself, or that Pine gives
        her (his spells and items). One that just happens has no pose."""
        if name not in effects.GOOD or who is not self.b.game.clest:
            return ""
        if self.b.acting is self.b.pine:
            return "receive"
        return "cast" if self.b.acting is who and getattr(self.b, "_executing_skill", None) else ""

    def _queue_effect(self, effect):
        self._effect_queue.append(effect)
        if not self._action_depth and not self.queued_basic:
            self._play_effects()

    @contextmanager
    def action_effects(self):
        """Keep mechanics immediate, but defer feedback through nested chains."""
        self._action_depth += 1
        try:
            yield
        except BaseException:
            self._effect_queue.clear()
            self._cue = self._warding = None
            self._settle()
            raise
        finally:
            self._action_depth -= 1
        if not self._action_depth and not self.queued_basic:
            self._play_effects()

    @staticmethod
    def _one_each(pending):
        """A cast that gives someone several good statuses shows the last one:
        the skill's own (Fortress, not the Guarded that comes with it)."""
        last = {id(q.args[0]): q for q in pending if q.status in effects.GOOD}
        return [q for q in pending if q.status not in effects.GOOD or last[id(q.args[0])] is q]

    def _play_effects(self, message=False):
        """Effects and their sounds, and only then what they changed. Before a
        message, the ones that belong after it (late) keep waiting."""
        if self.full:
            self._notice_barriers()
        pending = [q for q in self._effect_queue if not (message and q.late)]
        if not pending and not self._cue:
            if not message:
                self._settle()
            return
        self._finish_chain()
        self._effect_queue = [q for q in self._effect_queue if q not in pending]
        if not pending and self._cue in SKILL_CAST_EFFECTS:
            pending = [Queued(effects.heal.light, (self.b.clest,),
                              {"color": SKILL_CAST_EFFECTS[self._cue]})]
        self._playing = pending
        try:
            for q in self._one_each(pending):
                who, *rest = q.args
                if q.status == "Sanctuary" and self.b.pine.alive:
                    who = (self.b.clest, self.b.pine)       # it shelters both
                with self._posing(q.pose):
                    self._cast_sound()
                    q.play(self, who, *rest, **q.options)
            self._cast_sound()
        finally:
            self._playing = []
            self._settle()
        if not message:
            self.draw()

    def on_status_tick(self, who, name):
        effects.status(self, who, name, audible=False, duration=effects.DURATION, intensity=4)

    # ---- Clest's voice lines
    def _is_clest(self, who):
        return who is self.b.clest or who is self.b.game.clest

    def _hurt_voice(self, who, amount):
        """20% per hit taken while Clest is under 50% HP."""
        if amount >= 0 or not self._is_clest(who):
            return
        if who.now("HP") / max(1, who.most("HP")) >= HURT_VOICE_BELOW:
            return
        if random.random() < HURT_VOICE_CHANCE:
            sound.play(HURT_VOICE)

    def changed(self, who, amount):
        """Damage stays numeric; healing gets a green mini-pixel cross."""
        if amount < 0 and who is getattr(self, "_skill_target", None):
            return  # One damage pop for the complete skill.
        if amount < 0:
            if self.queued_basic and who is self.queued_basic.target:
                self.queued_basic.damage -= amount
            elif self._combo and who is self._hit:
                self._combo.damage -= amount
                if who is self._combo.target:
                    amount = -self._combo.damage
        self._hurt_voice(who, amount)
        if not NUMBERS or not amount:
            if who is self._hit:
                self._finish_chain()
            return
        if amount > 0:
            quiet = (self._stealing or self.b.acting is None
                     or getattr(self.b, "_executing_skill", None) in SKILL_CAST_SOUNDS)
            self._queue_effect(Queued(effects.heal.healed, (who, amount),
                                      {} if quiet else {"sfx": "heal"}, healed=amount, late=self._stealing))
            return
        if who is not self._hit:           # no blow to wait for: it drops with its message
            self._unhurt[id(who)] = self._unhurt.get(id(who), 0) - amount
        if self._crit:
            text, fg = str(-amount), "#ffea45"
        else:
            text, fg = str(-amount), "#ffac45" if any(who is e for e in self.b.enemies) else "#ff536d"
        self._pending.append({"who": who, "text": text, "fg": fg, "crit": self._crit})
        if who is self._hit:
            self._finish_chain()

    def say(self, text, icon="wait", color=combat.QUIET):
        """Messages that deserve a moment get one before they're typed."""
        if self.queued_basic and self.queued_basic.message:
            if icon != "miss" or not getattr(self.b, "_bonus_action", False):
                self.flush_basic()
        self._finish_chain()  # Ward or perfect defense may suppress changed().
        first = str(text).split("\n")[0]
        b = self.b
        if getattr(self, "hd", False) and not self.info_idle:
            self.infop.show()            # nothing is being chosen now
        if "misses" in first or "misses" in str(text):
            self._miss(str(text))
        elif first.startswith("Ward absorbs"):
            tui.sfx("ward")
        if "HP" in b.pine.stats:
            if self._pine_was_up and not b.pine.alive:
                tui.sfx("pine_down")
            elif not self._pine_was_up and b.pine.alive:
                # Getting up has a look of its own, so no second one for the HP.
                up = Queued(effects.buff.play, (b.pine,),
                            {"color": "#ffd76a", "intensity": 6, "sfx": "pine_up"})
                for q in self._effect_queue:
                    if q.healed and q.args[0] is b.pine:
                        up.healed += q.healed
                self._effect_queue = [q for q in self._effect_queue
                                      if not (q.healed and q.args[0] is b.pine)] + [up]
            self._pine_was_up = b.pine.alive
        if self.queued_basic:
            self.queued_basic.message = (text, icon, color)
            self._crit = False
            return
        self._play_effects(message=True)     # the effect, then the status and its words
        self._settle()
        for q in self._effect_queue:
            q.late = False
        if self._combo:
            lead, self._combo = self._combo, None
            misses = int(lead.miss) + int(icon == "miss")
            summary = f"{lead.attacker.name} x2"
            if misses:
                summary += f" ({misses} missed)"
            text = f"{summary}\n{lead.damage} total damage"
            if lead.damage:
                icon, color = "attack", combat.OURS if lead.attacker is b.clest else combat.THEIRS
        return super().say(text, icon, color)

    def flush_basic(self):
        """Play an unpaired opener when the bonus is lost or interrupted."""
        lead, self.queued_basic = self.queued_basic, None
        if lead is None:
            return
        self._crit = lead.crit
        self.shoot(lead.attacker, lead.target, lead.miss)
        self._crit = False
        if lead.message:
            super().say(*lead.message)
        if not self._action_depth:
            self._play_effects()

    def _miss(self, text):
        """A miss: the shot sails past, 'miss' pops, a swish."""
        b = self.b
        if b.acting is b.clest or b.acting is b.pine:
            target = getattr(b, "_resolution_target", None) or b.enemy
        else:
            target = b.pine if "misses Pine" in text else b.clest
        attacker = b.acting
        if getattr(b, "_chain_lead", False) and attacker is not target:
            self.queued_basic = Basic(attacker, target, True, False)
            return
        if attacker is not None and target is not None and attacker is not target:
            try:
                self.shoot(attacker, target, miss=True)
                return
            except (KeyError, IndexError, AttributeError):
                pass
        if NUMBERS and target is not None:
            self._pending.append({"who": target, "text": "miss", "fg": "gray"})

    def check_result(self):
        """Dissolve fallen enemies, then proceed straight to the report."""
        b = self.b
        if self.full:
            for e in b.enemies:
                if not e.alive and id(e) not in self._gone:
                    tui.sfx("ko")
                    self.dissolve(e)
        before = b.result
        super().check_result()
        if before is None and b.result == "win":
            self.victory_card()
        elif before is None and b.result == "lose":
            tui.sfx("defeat")
            self.banner("DEFEATED", "red", blinks=1)

    def victory_card(self):
        """The loot, with its timer, on the battlefield (owner: no second
        Victory card back at the menu). The drops are rolled here, and the
        fight hands the same ones to the game afterwards."""
        b, g = self.b, self.b.game
        drops = b.roll_drops()
        g.register_victory(SQ.kind(b.enemies[0]), drops)
        drops.credited = True
        b.roll_drops = lambda: drops           # GameScreen.fight asks again
        names = [str(e.name) for e in SQ.defeated_enemies(b)]
        who = names[0] if len(names) == 1 else f"{names[0]} and {len(names) - 1} more"
        title, color, lines = self.gs.battle_lines(
            SQ.kind(b.enemies[0]) if len(names) == 1 else who, "win", dict(drops))
        place = None
        if self.full:
            st = self.stage

            def place(cols, rows, w, h):
                return (st.x + max(0, (st.w - w) // 2), st.y + max(0, (st.h - h) // 2))
        tui.report(self.scr, lines, title=title, border_color=color, timer_fg=color,
                   **({"place": place} if place else {}))
        _last["shown"] = True                  # the menu's Victory card is skipped

    # ---- your turn: a chime, and a heartbeat when hurt
    def _turn_cue(self, who):
        tui.sfx("turn")
        if who.alive and who.now("HP") <= who.most("HP") * LOW_HP:
            tui.sfx("heartbeat")
        if self.full:
            # The triangle already indicates focus. Do not spray particles
            # across the portrait just because its actor started a turn.
            self.draw()
            self.scr.render()

    def attack_preview(self):
        """What an attack on the target would do, for the Info box."""
        b = self.b
        c, t = b.clest, b.target
        if t is None or not t.alive:
            return ""
        hit = b.hit_chance(c, t)
        dmg = b.estimate_attack_damage(c, t)
        crit = b.crit_chance(c, t)
        if self.full and self.infop.ih <= 4:
            return f"{round(hit*100)}% hit  ~{round(dmg)} dmg  {round(crit*100)}% crit"
        return (f"On {t.name}: {round(hit * 100)}% to hit, about {round(dmg)} damage"
                f" ({t.now('HP')} HP left), {round(crit * 100)}% crit.")

    def seeker_menu(self):
        self._choosing = self.b.clest
        self._turn_cue(self.b.clest)
        import active_skills
        while True:
            choice = super().seeker_menu()
            skill = self.b.pending_skill if choice == combat.SKILL else None
            needs_target = choice == combat.ATTACK or (skill and (
                active_skills.SKILLS[skill].power is not None or skill == "r_hunters_mark"))
            if not needs_target:
                return choice
            action = active_skills.SKILLS[skill].name if skill else "Attack"
            target = self.pick_sprite(False, action)
            if target is not None:
                return choice
            self.b.pending_skill = None

    def pine_menu(self):
        self._choosing = self.b.pine
        self._turn_cue(self.b.pine)
        return super().pine_menu()

    # ---- hits fly
    def _corner(self, who):
        """Screen cell of the top-left of who's picture."""
        p, row, col = self._pos(who)
        return p.x + p.ix + col, p.y + p.ix + row

    def _centre(self, who):
        x, y = self._corner(who)
        w, h = self._size(who)
        return x + w // 2, y + h // 2

    @staticmethod
    def _path(a, b):
        """Half-block pixels from a to b (screen cells; y counts halves)."""
        x0, y0 = a[0], a[1] * 2 + 1
        x1, y1 = b[0], b[1] * 2
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err, out = dx + dy, []
        while True:
            out.append((x0, y0))
            if (x0, y0) == (x1, y1):
                return out
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    @staticmethod
    def _put_pixels(layer, pixels, color):
        if isinstance(pixels, dict):
            for (x, y), role in pixels.items():
                layer.paint(x-layer.x, y-2*layer.y, color[role])
        else:
            body = color["body"] if isinstance(color, dict) else color
            for x, y in pixels:
                layer.paint(x-layer.x, y-2*layer.y, body)

    def _trajectory_offset(self):
        previous = getattr(self, "_last_offset", None)
        self._last_offset = random.choice([v for v in (-2, -1, 0, 1, 2) if v != previous])
        return self._last_offset

    def _projectile(self, attacker, target, miss):
        end = self._centre(target)
        if miss:
            ax, _ = self._centre(attacker)
            end = (end[0]+(end[0]-ax)//3, end[1]-2)
        path = self._path(self._centre(attacker), end)
        path = path[min(len(path)-1, self._size(attacker)[0]//2):]
        # Bow the middle of the flight by at most two mini pixels.
        bend = self._trajectory_offset()
        span = max(1, len(path)-1)
        path = [(x, y + round(4*bend*i*(span-i)/span**2))
                for i, (x, y) in enumerate(path)]
        n = max(1, SHOT_FRAMES)
        for f in range(1, n+1):
            head = round(len(path)*f/n)
            tail = max(0, head-SHOT_LEN)
            pixels = {}
            for age, (x, y) in enumerate(reversed(path[tail:head])):
                role = "body" if age < 6 else "trail" if age < 10 else "tail"
                if 0 < age < 4:                  # the point is three pixels thick
                    pixels.setdefault((x, y-1), role)
                    pixels.setdefault((x, y+1), role)
                pixels[x, y] = "highlight" if age < 3 else role
            yield pixels, None

    def _swing_geometry(self, attacker, target, miss):
        x, y = self._centre(target)
        w, h = self._size(target)
        direction = 1 if self._centre(attacker)[0] <= x else -1
        radius = max(3, min(10, w//2, h))
        if miss:
            x -= direction * (w//2 + radius + 2)
        return x, 2*y, direction, radius

    def _slash_slope(self, choices):
        previous = getattr(self, "_last_slope", None)
        self._last_slope = random.choice([v for v in choices if v != previous])
        return self._last_slope

    def _slash(self, attacker, target, miss):
        x, y, d, r = self._swing_geometry(attacker, target, miss)
        slope = self._slash_slope((-1, -0.5, 0.5, 1))
        reach = round(r*1.25)
        rows = []
        for i in range(-reach, reach+1):         # a crescent: thick in the middle
            belly = 1-(i/reach)**2
            edge = x+d*round(i*slope+r*.35*belly)
            rows.append([(edge-d*k, y+i) for k in range(2+round(r*.32*belly))])
        for f in range(1, 9):
            head = min(len(rows), round(len(rows)*f/5))
            tail = max(0, round(len(rows)*(f-5)/4))
            yield self._blade(rows[tail:head]), None

    @staticmethod
    def _blade(rows):
        """White along the edge that cuts, darker towards its back."""
        return {spot: "highlight" if k == 0 else "body" if k <= len(row)/2
                else "trail" if k < len(row)-1 or len(row) < 4 else "tail"
                for row in rows for k, spot in enumerate(row)}

    def _bludgeon(self, attacker, target, miss):
        """Sweep a tapered crescent, testing the moving round head for contact."""
        x, y = self._corner(target)
        w, h = self._size(target)
        sprite = {(x+c, 2*y+r) for c, r, _ in self._sprite_pixels(self._cells(target))}
        direction = -1 if any(attacker is e for e in self.b.enemies) else 1
        edge = (min((px for px, _ in sprite), default=x) if direction == 1
                else max((px for px, _ in sprite), default=x+w-1))
        top = min((py for _, py in sprite), default=2*y)
        radius = max(3, min(10, w//2, h))
        thickness = max(1, round(radius*0.42))
        if sprite and not miss:
            # Aim at solid artwork even when the upper corner is transparent.
            edge, top = min(sprite, key=lambda pt: (
                (pt[0]-edge)**2 + (pt[1]-top)**2, direction*pt[0], pt[1]))
        # Fit the windup above the target even on a short stage.
        ceiling = 2*(self.stage.y+self.stage.ix) if self.full else 0
        start = max(ceiling, top-round(1.6*radius))
        bottom = top+radius
        axis = edge - direction * (radius + (thickness+2 if miss else -1))
        steps = 6*radius
        arc = []
        trail = {}                               # pixel -> when the head was there
        last = -1

        def tones(when, now):
            return {pt: "highlight" if now-i < steps*.05 else "body" if now-i < steps*.3
                    else "trail" if now-i < steps*.6 else "tail" for pt, i in when.items()}

        for f in range(1, 12):
            head = round(steps*(f/11)**1.5)
            contact = None
            # Sample between frames so the head cannot skip a thin sprite.
            for i in range(last+1, head+1):
                t = i/steps
                angle = math.pi*t
                px = axis+direction*round(radius*math.sin(angle))
                py = start+round((bottom-start)*(1-math.cos(angle))/2)
                arc.append((px, py))
                width = round(thickness*t**1.35)
                disk = {(px+a, py+b) for a in range(-width, width+1)
                        for b in range(-width, width+1) if a*a+b*b <= width*width}
                trail.update(dict.fromkeys(disk, i))
                if not miss and contact is None and not disk.isdisjoint(sprite):
                    contact = min(disk & sprite, key=lambda pt: (direction*pt[0], pt[1]))
            last = head
            yield tones(trail, head), contact

        # Chase the stationary head along the original arc, down to one pixel.
        for frame in range(1, 14):
            tail = round(steps*frame/13)
            pixels = {}
            for i in range(tail, steps+1):
                px, py = arc[i]
                width = round(thickness*((i-tail)/steps)**1.35)
                pixels.update({(px+a, py+b): i for a in range(-width, width+1)
                               for b in range(-width, width+1) if a*a+b*b <= width*width})
            yield tones(pixels, steps), None

    def _long_blades(self, attacker, target, miss):
        """Draw a tall gold cut, bowed slightly beyond the target's centre."""
        x, y, d, r = self._swing_geometry(attacker, target, miss)
        _, h = self._size(target)
        ceiling = 2*(self.stage.y+self.stage.ix) if self.full else 0
        floor = ceiling+2*self.stage.ih-1 if self.full else 2*self.scr.size()[1]-1
        reach = h+max(2, h//2)
        top, bottom = max(ceiling, y-reach), min(floor, y+reach)
        slope = self._slash_slope((-0.5, -0.25, 0, 0.25, 0.5))
        rows = []
        for py in range(top, bottom+1):
            t = (py-y)/max(1, y-top if py < y else bottom-y)
            px = x+d*round((py-y)*slope+r*(0.12-0.46*t*t))
            width = 1 if abs(t)>0.9 else max(2, round(r*.6*(1-t*t)))
            rows.append([(px-d*k, py) for k in range(width)])
        # Like Slash, finish the entire sweep before the shared impact.
        for frame in range(1, 18):
            head = min(len(rows), round(len(rows)*frame/9))
            tail = max(0, round(len(rows)*(frame-9)/9))
            yield self._blade(rows[tail:head]), None

    def _parabolic(self, attacker, target, miss):
        """Constant horizontal speed with gravity in half-cell coordinates."""
        ax, ay = self._centre(attacker)
        bx, by = self._centre(target)
        d = 1 if bx >= ax else -1
        radius = max(2, min(4, self._size(attacker)[0]//5))
        ax += d*(self._size(attacker)[0]//2+radius)
        ay, by = 2*ay+1, 2*by
        ceiling = 2*(self.stage.y+self.stage.ix) if self.full else 0
        ceiling += radius
        if miss:
            by = max(ceiling, by-self._size(target)[1]-radius-2)
            bx += d*self._size(target)[0]//2
        headroom = max(0, min(ay, by)-ceiling)
        lift = min(abs(bx-ax)*0.32, headroom)
        lift = min(headroom, max(0, lift + self._trajectory_offset()))
        steps = max(1, abs(bx-ax), math.ceil(abs(by-ay)+4*lift))
        path = []
        for i in range(steps+1):
            t = i/steps
            point = (round(ax+(bx-ax)*t), round(ay+(by-ay)*t-4*lift*t*(1-t)))
            if not path or point != path[-1]:
                path.append(point)
        for f in range(1, 16):
            head = max(1, round(len(path)*f/15))
            # A continuous wake follows the same curve as the ball.
            pixels = {}
            length = radius*5
            for idx in range(max(0, head-length), head):
                px, py = path[idx]
                age = head-1-idx
                size = radius if age == 0 else int((radius-0.5)*(1-age/length))
                tint = "tail" if age > length/2 else "trail" if age else "body"
                for dx in range(-size, size+1):
                    for dy in range(-size, size+1):
                        if dx*dx+dy*dy <= size*size:
                            pixels[px+dx, py+dy] = tint
            for dx in range(-radius, radius+1):  # a lit ball: bright up front, dark below
                for dy in range(-radius, radius+1):
                    if dx*dx+dy*dy <= radius*radius:
                        light = (dx-d*radius*.3)**2+(dy+radius*.35)**2
                        pixels[px+dx, py+dy] = ("highlight" if light <= (radius*.5)**2
                                                else "body" if light <= radius*radius else "trail")
            yield pixels, None

    def _constriction(self, attacker, target, miss):
        """Two coils wind around the portrait, behind it too, then pull tight."""
        x, y = self._corner(target)
        w, h = self._size(target)
        sprite = {(x+c, 2*y+r) for c, r, _ in self._sprite_pixels(self._cells(target))}
        cx, y, h = x+w/2-.5, 2*y, 2*h
        if miss:
            sprite, cx = set(), cx+w
        for i in range(41):
            t = i / 40
            alpha = min(1., 4*t, 4*(1-t))
            pull = max(0., min(1., (t-.25)*2))
            pull = pull*pull*(3-2*pull)
            radius, deep = w*(.68-.16*pull), max(1.5, h*(.1-.03*pull))
            steps = round(radius*8)
            pixels = {}
            for band, high in enumerate((.4, .72)):
                lean = (1 if band % 2 else -1)*h*.09
                wound = math.tau*min(1., t*4.5)      # they wind on before they squeeze
                for k in range(steps):
                    turn = math.tau*k/steps
                    if turn > wound:
                        break
                    angle = turn+math.pi*band
                    front = math.sin(angle) > 0
                    px = round(cx+math.cos(angle)*radius)
                    py = round(y+h*high+math.sin(angle)*deep+math.cos(angle)*lean)
                    shine = math.cos(angle-t*9-band) > .93
                    for dy in range(max(2, w//8)):
                        if front:
                            pixels[px, py+dy] = "highlight" if shine and dy == 0 else "body" if dy == 0 else "trail"
                        elif (px, py+dy) not in sprite:
                            pixels.setdefault((px, py+dy), "tail")
            yield pixels, None, alpha

    def _pierce(self, attacker, target, miss):
        """Drive a narrow diagonal point inward, flare at contact, then retract."""
        cx, cy = self._centre(target)
        cy *= 2
        w, h = self._size(target)
        span = max(4, min(w // 2, h))
        side = 1 if attacker is self.b.pine or self._is_clest(attacker) else -1
        for frame in range(25):
            t = min(1., frame / 9)
            depth = round(span * (.34 * (1 - t*t) + max(0, frame-15) / 21))
            length = round(span * (.66 + .09*t) * min(1., (frame+1)/4, (24-frame)/8))
            x, y = cx - side*depth, cy - depth
            pixels = {}
            for i in range(length):
                radius = min(i, length-1-i, max(1, span//10) + int(9 <= frame <= 14 and i < length//2))
                for offset in range(-radius, radius+1):
                    pixels[x-side*i, y-i+offset] = ("highlight" if offset == 0 and i < length*.7
                                                    else "body" if i < length*.6 else "trail")
            yield pixels, (x, y) if frame == 9 else None

    ATTACK_EFFECTS = {
        "Pierce": _pierce,
        "Constriction": _constriction,
        "Projectile": _projectile, "Slash": _slash, "Bludgeon": _bludgeon,
        "Long Blades": _long_blades, "Parabolic": _parabolic,
    }

    def attack_style(self, attacker):
        if attacker is self.b.pine and getattr(self.b, "_piercing", False):
            return "Pierce"
        if attacker is self.b.pine:
            return SPELL_EFFECTS.get(getattr(self.b, "_animation_spell", None), "Projectile")
        if self._is_clest(attacker):
            basic = WEAPON_EFFECTS.get(attacker.weapon.cls, "Slash")
            return SKILL_EFFECTS.get(getattr(self.b, "_animation_skill", None), basic)
        return getattr(attacker, "attack_effect", "Projectile")

    def _shift_receiver(self, target, dx):
        panel, row, col = self._pos(target)
        self._recoil = (target, dx) if dx else (None, 0)
        self._draw_portraits(panel)
        if self.full or not dx:
            return
        cells = self._cells(target)
        if cells:
            for r, line in enumerate(cells):
                panel.write(row+r, " "*len(line), col=col)
            x, y = panel.ix+col, panel.ix+row
            panel.blit(x+dx, y, cells, clip=(x, y, x+len(cells[0]), y+len(cells)))

    def _hitstop(self, target, crit):
        duration = BLUDGEON_CRIT_HITSTOP if crit else BLUDGEON_HITSTOP
        count = 10 if crit else 6
        reaction = Reaction(self, target, crit)
        try:
            for frame in range(count):
                with self.scr.lock:
                    reaction.step(frame if crit else frame * 4 // count)
                    self.scr.render()
                self.playout_wait(duration/count)
        finally:
            with self.scr.lock:
                reaction.close()

    def _strike(self, attacker, target, style, palette, miss, crit, first, resolve, contact_hit=None):
        """One overlay. Yield frame durations, or None at the damage boundary."""
        # Capture at launch: the handler can return before the impact frame.
        cue = None
        if attacker is self.b.clest:
            key = getattr(self.b, "_executing_skill", None) or getattr(self.b, "_animation_skill", None)
            cue = SKILL_HIT_SOUNDS.get(key) or WEAPON_HIT_SOUNDS.get(attacker.weapon.cls)
        if style != "Constriction":
            tui.sfx("whoosh")
        if first and self._is_clest(attacker) and random.random() < ATTACK_VOICE_CHANCE:
            sound.play(random.choice(ATTACK_VOICES))
        skin = self._layer()
        skin.unlit = True                        # (a window gives it no glow)
        layer = self._layer()
        reaction = None
        try:
            frames = self.ATTACK_EFFECTS[style](self, attacker, target, miss)
            contact = None
            mark = strikes.Mark(self, attacker, target, style, palette)
            for frame in frames:
                pixels, contact = frame[:2]
                layer.opacity = frame[2] if len(frame) > 2 else 1.0
                if contact:
                    break
                layer.clear()
                if not miss:
                    mark.approach(skin, pixels, layer.opacity)
                self._put_pixels(layer, pixels, palette)
                yield SHOT_FRAME
            if style == "Constriction":
                layer.clear()
                layer.opacity = 1.0
            if contact_hit:
                if not target.alive:
                    return
                crit = contact_hit(miss)
            if miss:
                tui.sfx("miss")
                if NUMBERS:
                    self._pending.append({"who": target, "text": "miss", "fg": "gray"})
                self._start_pops()
                return
            if resolve:
                # The simulation resumes here. Leave no overlay if it ends early.
                self.scr.remove(layer)
                self.scr.remove(skin)
                layer = skin = None
                yield None
                skin = self._layer()
                skin.unlit = True
                layer = self._layer()
            self._unhurt.clear()
            self.draw()
            self._start_pops()
            if crit:
                tui.sfx("crit")
            if cue:
                sound.play(cue)
            tui.sfx("hit")
            reaction = Reaction(self, target, crit)
            count = BURST_FRAMES+(3 if crit else 0)
            for f in range(count):
                layer.clear()
                layer.opacity = 1.0
                if contact:
                    if f:
                        for _ in range(round(BURST_FRAME/SHOT_FRAME)):
                            pixels, _ = next(frames, ((), None))
                    self._put_pixels(layer, pixels, palette)
                if not contact:
                    reaction.step(f)
                recoil = getattr(self, "_recoil", (None, 0))
                mark.hit(skin, layer, f/(count-1), contact, crit,
                         recoil[1] if recoil[0] is target else 0)
                if contact and f == 0:
                    yield _HITSTOP, crit, target
                else:
                    yield BURST_FRAME
            reaction.close()
            skin.clear()
            if contact:
                for pixels, _ in frames:
                    layer.clear()
                    self._put_pixels(layer, pixels, palette)
                    yield SHOT_FRAME
        finally:
            if reaction is not None:
                reaction.close()
            if layer is not None:
                self.scr.remove(layer)
            if skin is not None:
                self.scr.remove(skin)

    def play_skill_chain(self, skill, target, count, aim, impact):
        with self.action_effects():
            self._skill_chain(skill, target, count, aim, impact)

    def _skill_chain(self, skill, target, count, aim, impact):
        attacker = self.b.clest
        strikes = []

        def contact_hit(miss):
            crit, damage = False, 0
            if not miss:
                self._skill_target = target
                try:
                    crit, damage = impact()
                finally:
                    self._skill_target = None
                    self._crit = False
            strikes.append(Basic(attacker, target, miss, crit, damage))
            if len(strikes) == count or not target.alive:
                total = sum(s.damage for s in strikes)
                if total:
                    self._crit = any(s.crit for s in strikes)
                    self.changed(target, -total)
                    self._crit = False
            return crit

        for _ in self._play_chain(attacker, target, False, None, count, aim, contact_hit):
            pass
        total = sum(s.damage for s in strikes)
        misses = sum(s.miss for s in strikes)
        summary = f"[{skill.name}] x{len(strikes)}"
        if misses:
            summary += f" ({misses} missed)"
        landed = misses < len(strikes)
        super().say(f"{summary}\n{total} total damage", "attack" if landed else "miss",
                    combat.OURS if landed else "red")

    def _strikes(self, attacker, target, miss, count=1):
        """The hits of one action, the one that waited for this one first."""
        strikes = [Basic(attacker, target, miss, self._crit and not miss) for _ in range(count)]
        if self.queued_basic:
            self._combo, self.queued_basic = self.queued_basic, None
            strikes.insert(0, self._combo)
        return strikes

    # ---- Clest's own attacks (window/attacks.py), for her normal hits in a window
    def _acts(self, attacker, aim=None):
        """The weapon she attacks with herself; None: the effect does it alone."""
        if (not self.hd or aim or not self._is_clest(attacker) or not self._cells(attacker)
                or getattr(self.b, "_animation_skill", None) or getattr(self.b, "_executing_skill", None)):
            return None
        from window import attacks                # (it needs pygame, which a terminal may not have)
        name = attacker.weapon.name
        return name if attacks.of(name) else None

    def _beside(self, target, attack):
        """Where she stands to hit them, counted in art pixels from her own place."""
        spots, clest = self.spots(), self.b.game.clest
        (row, col), (row2, col2) = spots[id(clest)], spots[id(target)]
        part = 2 if self.half else 1             # (cells of a small picture hold two of its pixels)
        left = min((x for x, _, _ in self._sprite_pixels(self._cells(target))), default=0)
        ahead = (col2+left-col)*part
        if attack.ranged:                        # (that is where the arrow goes)
            return ahead+3, (row2-row + self._size(target)[1]*.55)*2*part
        return ahead-attack.far, (row2+self._size(target)[1] - row-self._size(clest)[1])*2*part

    def _weapon_chain(self, name, attacker, strikes):
        """She hops to them, already winding up, hits, and hops back. Stops once, like _play_chain,
        when the last hit that isn't a miss lands: then the damage is done."""
        from window import attacks
        resolve_at = max((i for i, s in enumerate(strikes) if not s.miss), default=-1)
        act = self._act = attacks.Act(name)
        cue = WEAPON_HIT_SOUNDS.get(attacker.weapon.cls)
        if random.random() < ATTACK_VOICE_CHANCE:
            sound.play(random.choice(ATTACK_VOICES))
        rate = lambda: self.playout_rate*attacks.SPEED          # (F can change it at any time)
        wait = lambda seconds: self.playout_wait(seconds/attacks.SPEED)
        here = None                              # who she stands beside
        moving = False

        def go(to, long, step=None):
            act.go(to, time.monotonic(), long, rate(), step)
            self._show_act()
            wait(long)

        try:
            for i, (strike, (attack, steps)) in enumerate(zip(strikes, attacks.string(name, len(strikes)))):
                target = strike.target
                if attack.ranged:
                    act.aim = self._beside(target, attack)
                elif target is not here:
                    go(self._beside(target, attack), attacks.DASH, attacks.windup(attack, steps))
                    moving = True
                here = target
                act.impacts = not strike.miss
                last = max(n for n, step in enumerate(steps) if step.land is not None)
                for n, step in enumerate(steps):
                    act.show(step, time.monotonic(), rate())
                    self._show_act()
                    if step.land is None:
                        wait(step.long)
                        continue
                    tui.sfx("whoosh")
                    wait(step.land)
                    rest = step.long-step.land
                    if n < last:                 # the first of two cuts: the numbers wait for the other one
                        if not strike.miss:
                            self._hurt(attack, target, False, rest)
                            if cue:
                                sound.play(cue)
                        wait(rest)
                        continue
                    if strike.miss:
                        tui.sfx("miss")
                        if NUMBERS:
                            self._pending.append({"who": target, "text": "miss", "fg": "gray"})
                        self._start_pops()
                        wait(rest)
                        continue
                    if i == resolve_at:
                        yield                    # combat applies the damage now
                    self._land(attack, target, strike.crit, rest, cue)
            if moving:
                go((0., 0.), attacks.BACK)
        finally:
            self._act = None
            self._hurts.clear()
            self._show_act()

    @contextmanager
    def _posing(self, how):
        """Clest gets a buff ("receive") or gives herself one ("cast"): what
        leads up to the pose, then the effect while she holds it, then back.
        Nothing but the effect without a pose (window/poses.py)."""
        clest, buff = self.b.game.clest, None
        if how and self.hd and self._act is None and clest.alive and self._cells(clest):
            from window import attacks, poses    # (they need pygame, which a terminal may not have)
            buff = poses.of(clest.weapon.name, how == "cast")
        if buff is None:
            yield
            return
        act = self._act = attacks.Act(clest.weapon.name)
        held = next(n for n, step in enumerate(buff.steps) if step.what == "hit")

        def show(n, until):
            """Step n, up to that second of it, and the jolts of the screen on the way."""
            act.show(buff.steps[n], time.monotonic(), self.playout_rate)
            self._show_act()
            now = 0.
            for step, late, size, strong in buff.shakes:
                if step == n:
                    self.playout_wait(late-now)
                    now = late
                    tui.core.backend.painter.shake = attacks.Shake(size, time.monotonic(), strong, self.playout_rate)
            self.playout_wait(until-now)

        try:
            for n in range(held):
                show(n, buff.steps[n].long)
            show(held, poses.START)
            pixels, hidden = poses.figure(buff.steps[held].pose)
            if self.half:                        # (a mini pixel is two of hers)
                pixels = {(x//2, y//2): color for (x, y), color in pixels.items()}
                hidden = {(x//2, y//2) for x, y in hidden}
            self._stance[id(clest)] = pixels, hidden
            act.lit = True
            yield
            act.lit = False
            self._stance.clear()
            self.playout_wait(max(0, buff.steps[held].long-poses.START-effects.DURATION))
            for n in range(held+1, len(buff.steps)):
                show(n, buff.steps[n].long)
        finally:
            self._act = None
            self._stance.clear()
            self._show_act()

    def _show_act(self):
        with self.scr.lock:
            self._draw_portraits(self.stage)
        self.scr.render()

    def _hurt(self, attack, target, crit, hold, freeze=0.):
        from window import attacks
        if self._act:
            from window.debris import Debris
            self._debris = self._debris or Debris()
            row, col = self.spots()[id(self.b.game.clest)]
            part = 2 if self.half else 1
            self._act.kick(self._debris, col*part, row*2*part,
                           time.monotonic() + freeze/(self.playout_rate*attacks.SPEED), crit)
        self._hurts[id(target)] = attacks.Hurt(attack.foe, attack.push, time.monotonic(),
                                               self.playout_rate*attacks.SPEED, crit, hold, freeze)
        self._show_act()

    def _land(self, attack, target, crit, rest, cue):
        """The hit: numbers, sounds, and for a critical one the jolt of the screen."""
        from window import attacks
        self._unhurt.clear()
        with self.scr.lock:
            self.draw()
            self._start_pops()
        if crit:
            tui.sfx("crit")
        if cue:
            sound.play(cue)
        tui.sfx("hit")
        freeze = attack.freeze*(1.5 if crit else 1)
        if freeze:                               # a heavy one: it stands still, and the whole screen shakes
            now, rate = time.monotonic(), self.playout_rate*attacks.SPEED
            self._act.freeze(now, freeze/rate)
            size = [v*(1.5 if crit else 1) for v in attack.shake]
            tui.core.backend.painter.shake = attacks.Shake(size, now, freeze, rate)
        self._hurt(attack, target, crit, rest, freeze)
        beats = 0 if not crit else 1 if freeze else 5         # (a frozen one has its own shake: only the white band)
        if crit:
            reaction = Reaction(self, target, True)
            try:
                for f in range(beats):
                    with self.scr.lock:
                        reaction.step(f)
                    self.scr.render()
                    self.playout_wait(BURST_FRAME)
            finally:
                reaction.close()
            self.scr.render()
        self.playout_wait(max(0, (rest+freeze)/attacks.SPEED - beats*BURST_FRAME))

    def _play_chain(self, attacker, target, miss, color, count=1, aim=None, contact_hit=None):
        """Advance independent overlays on one playout clock. Hitstop freezes it."""
        weapon = self._acts(attacker, aim)
        if weapon:
            yield from self._weapon_chain(weapon, attacker, self._strikes(attacker, target, miss, count))
            return
        clest = self._is_clest(attacker)
        style = self.attack_style(attacker)
        actor = "cyan" if attacker is self.b.pine else "yellow" if clest else "red"
        color = color or getattr(attacker, "effect_colors", {}).get(style)
        palette = attack_palette(style, actor, color)
        strikes = self._strikes(attacker, target, miss, count)
        active = {}
        now = launch = 0.0
        launched = 0
        count = len(strikes)
        resolve_at = max((i for i, s in enumerate(strikes) if not s.miss), default=-1)
        try:
            while active or launched < count:
                if aim and not target.alive:
                    count = launched
                if launched < count and (now >= launch or not active):
                    strike = strikes[launched]
                    if aim:
                        strike.miss = not aim()
                    shot = self._strike(attacker, strike.target, style, palette, strike.miss,
                                        strike.crit, launched == 0, not aim and launched == resolve_at,
                                        contact_hit)
                    active[shot] = now
                    launched += 1
                    launch = now + CHAIN_INTERVALS[style]
                for shot, due in list(active.items()):
                    if due > now:
                        continue
                    with self.scr.lock:
                        delay = next(shot, -1)
                    if delay is None:
                        yield  # combat applies damage before the first burst
                        with self.scr.lock:
                            delay = next(shot, -1)
                    if isinstance(delay, tuple) and delay[0] is _HITSTOP:
                        self.scr.render()
                        self._hitstop(delay[2], delay[1])
                        delay = BURST_FRAME
                    if delay < 0:
                        del active[shot]
                    else:
                        active[shot] = now + delay
                if not active and launched == count:
                    break
                due = min(active.values(), default=now if math.isinf(launch) else launch)
                if launched < count:
                    due = min(due, launch)
                self.scr.render()
                if due > now:
                    self.playout_wait(due-now)
                now = due
        finally:
            for shot in active:
                shot.close()

    def shoot(self, attacker, target, miss=False, *, color=None):
        for _ in self._play_chain(attacker, target, miss, color):
            pass

    def _finish_chain(self):
        if self._chain is None:
            return
        chain, self._chain = self._chain, None
        self._crit = False
        self._hit = None
        for _ in chain:
            pass

    def finish_constriction(self):
        # A fully absorbed tick has no changed() or message to finish the hit.
        self._finish_chain()
        self._start_pops()

    def impact(self, target):
        self._finish_chain()
        attacker = self.b.acting
        if getattr(self.b, "_chain_lead", False) and attacker is not None and attacker is not target:
            self.queued_basic = Basic(attacker, target, False, self._crit)
            return
        if self.queued_basic and attacker is target:
            self.flush_basic()
        self._hit = target
        if attacker is not None and attacker is not target:
            chain = self._play_chain(attacker, target, False, None)
            try:
                next(chain)
                self._chain = chain
            except (KeyError, IndexError, AttributeError, StopIteration):
                chain.close()
        else:
            self.scr.render()
            self.playout_wait(combat.HIT_DELAY)


_installed = False


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    combat.BattleScreen = FullScreen
    _sounds()
    import battle_skills
    B = combat.Battle
    orig_turn = B.play_turn

    def play_turn(b, fighter, choose=None):
        scope = getattr(getattr(b, "fx", None), "action_effects", None)
        if scope is None:
            return orig_turn(b, fighter, choose)
        with scope():
            return orig_turn(b, fighter, choose)

    B.play_turn = play_turn
    orig_crits = B.crits
    orig_add = battle_skills.StatusBook.add

    def crits(self, attacker, defender, bonus=0.0):
        r = orig_crits(self, attacker, defender, bonus)
        fx = getattr(self, "fx", None)
        if r and fx is not None:
            fx._crit = True
        return r

    def full(b):
        fx = getattr(b, "fx", None)
        return fx if getattr(fx, "full", False) else None

    def add(book, name, holder, *a, **kw):
        fx = full(book.b)
        if fx:
            fx.hold(holder)
        s = orig_add(book, name, holder, *a, **kw)
        if s is not None and fx:
            fx.on_status(holder, name)
        return s

    orig_cleanse, orig_cast, orig_steal = battle_skills.StatusBook.cleanse, B.cast, B.lifesteal

    def cleanse(book, holder):
        fx = full(book.b)
        if fx:
            fx.hold(holder)
        return orig_cleanse(book, holder)

    def cast(self, spell, *a, **kw):
        fx = full(self)
        if fx and spell == "Ward" and self.pine.now("MP") >= combat.SPELLS[spell]["mp"]:
            fx._warding = self.clest            # recasting a whole Ward shows too
        return orig_cast(self, spell, *a, **kw)

    def lifesteal(self, *a, **kw):
        fx = getattr(self, "fx", None)
        if fx is None:
            return orig_steal(self, *a, **kw)
        fx._stealing = True
        try:
            return orig_steal(self, *a, **kw)
        finally:
            fx._stealing = False

    B.crits, B.cast, B.lifesteal = crits, cast, lifesteal
    battle_skills.StatusBook.add, battle_skills.StatusBook.cleanse = add, cleanse
    # the Victory card was already shown on the battlefield: don't show it
    # again back at the menu (a "keep going?" question still asks)
    orig_report, orig_choice = tui.report, tui.report_choice

    def _shown(screen):
        return _last.pop("shown", False)

    def report(screen, lines, title="Report", *a, **kw):
        if title == "Victory" and _shown(screen):
            return None
        return orig_report(screen, lines, title, *a, **kw)

    def report_choice(screen, lines, question, *a, **kw):
        if kw.get("title") == "Victory" and _shown(screen):
            return tui.confirm(screen, question, yes=kw.get("yes", "Continue"),
                               no=kw.get("no", "Return"), width=min(54, screen.size()[0]))
        return orig_choice(screen, lines, question, *a, **kw)

    tui.report, tui.report_choice = report, report_choice


_last = {"game": None}       # (not on the Game: that would be saved)
