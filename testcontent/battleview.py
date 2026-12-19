"""
battleview.py - [TEST] the battle screen, full screen (owner, 2026-12-19:
"i want it like this" + a screenshot of a classic side-view RPG battle;
"use the entire screen. make it intuitive").

    +------------------------------------------------------+-------------+
    | log: what just happened                              | Info        |
    +------------------------------------------------------+-------------+
    |                                                                    |
    |  Pine                                          ▼                   |
    |        Clest                              Bark Sprite A            |
    |                                                  Thistle Bee        |
    |                                                                    |
    +--------------+----------+----------+-------------------------------+
    | Clest HP SP  | Commands | Skills   | Enemies: name, HP, next move  |
    | Pine  HP MP  |          |          |                               |
    +--------------+----------+----------+-------------------------------+

The party stands on the left, the enemies on the right, all at full
picture size. ▼ marks whose turn it is (party) and Clest's target
(enemies). Hits fly: a short streak of pixels travels from the attacker
to the target, sparks burst, and the target's picture flashes.

Screens smaller than MIN_W x MIN_H keep the older layout (squads.py).
"""

import math
import random
import time

import combat
import icons
import tui

from testcontent import squads as SQ

MIN_W, MIN_H = 96, 28        # the dashboard frame, in cells
TOP_H, HUD_H = 6, 10         # log/info strip, bottom HUD
CMD_W, SKILLS_W = 18, 20
STAR = "#3a4a66"
FLOOR = "#1e3b5c"

# the hit animation (seconds)
SHOT_FRAMES = 9
SHOT_FRAME = 0.016
SHOT_LEN = 4                 # pixels in the streak
BURST_FRAMES = 3
BURST_FRAME = 0.035
FLASH_FRAME = 0.045
SPARKS = "✦*+·"
HINT = "Enter: choose   Esc: back   ◄ ►: target   F6: stats"
NUMBERS = True               # damage/heal numbers over the pictures (test build)
LOW_HP = 0.25                # party HP bars turn red, the heart beats
BANNER_TIME = 0.5
GOOD_STATUSES = {"Hasted", "Kindled", "Barkhide", "Scale Ward", "Braced", "Thorn Coat",
                 "Flame Edge", "Cinder Guard", "Hawk Eye", "Sanctuary", "Unbroken",
                 "Smoke", "Counter", "Riposte", "Counterguard", "Deflect", "Iron Skin",
                 "Bark Skin", "Hardened", "Burrowed", "Enraged", "Berserk"}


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



class FullScreen(SQ.SquadScreen):
    """The battle on the whole dashboard. Falls back to SquadScreen's
    layout (inside the game screen's panels) on small screens."""

    def __init__(self, screen, game_screen, battle):
        cols, rows = screen.size()
        fw, fh = game_screen._cols(cols, rows)["frame"][2:]
        self.full = fw >= MIN_W and fh >= MIN_H
        self._hidden = set()                   # ids not drawn (a flash frame)
        self._crit = False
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
        battle.pine_choose = self.pine_menu
        battle.fx = self
        _last["game"] = battle.game
        _last.pop("shown", None)
        self._crit = False
        self._gone = set()                     # fallen enemies already dissolved
        self._pine_was_up = True
        self._next_at, self._talk, self._hit = 0.0, 0, None
        self._pending, self.popups = [], []
        self._bar = {}                         # (panel id, key) -> Bar
        g = self.geom(cols, rows)
        self.half = g["stage"][3] < 22 or g["stage"][2] < 110
        self.pr_w, self.pr_h = (8, 4) if self.half else (16, 8)
        self.frame = tui.Panel(screen, 0, 0, 1, 1, border="double", border_color="red",
                               layout=self.at("frame"))
        self.logp = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="gray",
                              title=HINT, title_color="gray", layout=self.at("log"))
        self.infop = tui.InfoPanel(screen, 0, 0, 1, 1, title="Info", layout=self.at("info"))
        self.stage = tui.Panel(screen, 0, 0, 1, 1, border=None, layout=self.at("stage"))
        self.party = tui.Panel(screen, 0, 0, 1, 1, title="Party", border="round",
                               border_color="yellow", layout=self.at("party"))
        self.cmd = tui.Panel(screen, 0, 0, 1, 1, title="Command", border="round",
                             border_color="gray", layout=self.at("cmd"))
        self.skill_box = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="gray",
                                   layout=self.at("skills"))
        title = next((e.skill for e in battle.enemies if getattr(e, "skill", None)), None)
        self.foes = tui.Panel(screen, 0, 0, 1, 1, title=title or "Enemies", border="round",
                              border_color="red", layout=self.at("foes"))
        import skill_panel
        self.skills = skill_panel.SkillPanel(screen, battle, self.skills_layout, info=self.infop)
        self.portraits = {
            id(battle.clest): icons.portrait(["clest"], self.half),
            id(battle.pine): icons.portrait(["pine"], self.half),
        }
        for e in battle.enemies:
            self._enemy_cells[id(e)] = icons.portrait([SQ.kind(e), "enemy"], self.half,
                                                      flip=True)
        self.logp.add_ticker(self._type_tick)
        self.stage.add_ticker(self._pop_tick)
        self.draw()

    # ---- geometry
    def geom(self, c, r):
        fx, fy, fw, fh = self.gs._cols(c, r)["frame"]
        x, y, w, h = fx + 1, fy + 1, fw - 2, fh - 2
        info_w = max(26, min(40, w // 3))
        hud_y = y + h - HUD_H
        party_w = 30 if w >= 118 else 26
        skills_w = SKILLS_W if w >= 104 else 16
        sx = x + party_w + CMD_W
        return {
            "frame": (fx, fy, fw, fh),
            "log": (x, y, w - info_w, TOP_H),
            "info": (x + w - info_w, y, info_w, TOP_H),
            "stage": (x, y + TOP_H, w, h - TOP_H - HUD_H),
            "party": (x, hud_y, party_w, HUD_H),
            "cmd": (x + party_w, hud_y, CMD_W, HUD_H),
            "skills": (sx, hud_y, skills_w, HUD_H),
            "foes": (sx + skills_w, hud_y, w - party_w - CMD_W - skills_w, HUD_H),
        }

    def at(self, name):
        return lambda c, r: self.geom(c, r)[name]

    def skills_layout(self, cols, rows):
        if not getattr(self, "full", False):
            return super().skills_layout(cols, rows)
        x, y, w, h = self.geom(cols, rows)["skills"]
        return x + 1, y + 1, w - 2, h - 2

    # menus go into this screen's own boxes
    def _cmd_layout(self, count):
        if not self.full:
            return super()._cmd_layout(count)
        return self.at("cmd")

    def _info(self):
        return self.infop if self.full else super()._info()

    def _popup(self, x, y, w, h):
        if not self.full:
            return super()._popup(x, y, w, h)

        def layout(c, r):
            cx, cy, _cw, _ch = self.geom(c, r)["cmd"]
            # just above the commands; a second popup (Clest or Pine?) to
            # the right of the first
            return cx + (x - 6) * 14, max(0, cy - h), w, h
        return layout

    @property
    def multi(self):
        return len(self.b.enemies) > 1

    # ---- where everyone stands on the stage
    def spots(self):
        """{id(fighter): (row, col)} of each picture's top-left corner."""
        st, pw, ph = self.stage, self.pr_w, self.pr_h
        out = {}
        mid = st.ih // 2
        # party: Clest in front (nearer the enemies, lower), Pine behind her
        # (further back and higher)
        lift = max(2, ph // 2 + 1)
        top = max(1, min(st.ih - ph - 1, mid - ph // 2 + lift // 2))
        back = max(2, st.iw // 12)
        out[id(self.b.pine)] = (max(1, top - lift), back)
        out[id(self.b.clest)] = (top, back + pw + 2)
        # enemies: a diagonal on the right, front one nearest the party
        n = len(self.b.enemies)
        span = max(0, st.ih - ph - 2)
        dy = min(ph + 1, span // max(1, n - 1)) if n > 1 else 0
        y0 = max(1, (st.ih - ph - dy * (n - 1)) // 2)
        right = st.iw - pw - max(2, st.iw // 10)
        for i, e in enumerate(self.b.enemies):
            if dy > ph:                       # room to stand in a column: zigzag
                col = right - (i % 2) * (pw // 2 + 2)
            else:                             # overlapping rows: step sideways too
                col = right - (n - 1 - i) * (pw + 2)
            out[id(e)] = (y0 + i * dy, col)
        return out

    def _pos(self, who):
        if not self.full:
            return super()._pos(who)
        row, col = self.spots()[id(who)]
        return self.stage, row, col

    def _size(self, who):
        if not self.full:
            return super()._size(who)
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
                st.write(r, "·", fg=STAR, col=rng.randrange(max(1, st.iw)))
        st.write(horizon, "─" * st.iw, fg=FLOOR)
        for i, r in enumerate(range(horizon + 3, st.ih, 4)):
            st.write(r, ("┄   " * (st.iw // 4 + 1))[i % 2 * 2:][:st.iw], fg=FLOOR)

    def _draw_portraits(self, panel=None):
        if not self.full:
            return super()._draw_portraits(panel)
        st, b = self.stage, self.b
        st.clear_content()
        self._backdrop()
        acting = b.acting
        for who in [b.pine, b.clest] + list(b.enemies):
            if id(who) in self._hidden:
                continue
            is_enemy = any(who is e for e in b.enemies)
            if is_enemy and not who.alive and id(who) in self._gone:
                continue
            row, col = self.spots()[id(who)]
            cells = self._cells(who)
            down = who is b.pine and "HP" in b.pine.stats and not b.pine.alive
            if cells and not down:
                st.blit(st.ix + col, st.ix + row, cells, clip=(0, 0, st.w, st.h))
            elif down:
                st.write(row + self.pr_h - 1, "zzz"[:self.pr_w].center(self.pr_w),
                         fg="gray", col=col)
            else:
                name = str(who.name)[:self.pr_w]
                st.write(row + self.pr_h // 2, name.center(self.pr_w),
                         fg="red" if is_enemy else "yellow", col=col)
            # ▼: whose turn (party), or Clest's target (enemies)
            mark = None
            party_turn = acting is b.clest or acting is b.pine
            if is_enemy and who is acting:
                mark = "red"                              # it's acting
            elif is_enemy and who is b.target and b.result is None and party_turn:
                mark = "yellow"                           # Clest's target
            elif not is_enemy and who is acting:
                mark = "cyan" if who is b.pine else "yellow"
            if mark and row > 0:
                st.write(row - 1, "▼".center(self.pr_w), fg=mark, bold=True, col=col)

    def _draw_pops(self, now):
        if not self.full:
            return super()._draw_pops(now)
        live = [q for q in self.popups if now - q["t0"] < self.POP_TIME]
        gone = len(live) != len(self.popups)
        self.popups = live
        self._draw_portraits()
        for q in live:
            _p, row, col = self._pos(q["who"])
            k = (now - q["t0"]) / self.POP_TIME
            r = max(0, row + self.pr_h // 2 - (2 if k > 0.35 else 1))
            c = col + max(0, (self.pr_w - len(q["text"])) // 2)
            self.stage.write(r, q["text"], fg=q["fg"], bold=True, col=c)
        return bool(live) or gone

    def _bar_on(self, panel, key, row, col, width, fighter, stat, fg):
        k = (id(panel), key, stat)
        bar = self._bar.get(k)
        if bar is None or bar.row != row:
            bar = panel.bar(row, fighter.now(stat), fighter.most(stat), fg=fg,
                            show_value=False, width=max(3, width), col=col)
            self._bar[k] = bar
        bar.set(fighter.now(stat))
        bar.draw()

    @staticmethod
    def hp_color(fighter, base="green"):
        frac = fighter.now("HP") / max(1, fighter.most("HP"))
        return base if frac > 0.5 else "yellow" if frac > LOW_HP else "red"

    def _stat_row(self, panel, key, row, fighter, stat, fg, col=0, width=None):
        width = panel.iw - col if width is None else width
        if stat == "HP" and fg == "green":
            fg = self.hp_color(fighter)
        label = f"{stat} {fighter.now(stat)}/{fighter.most(stat)}"
        lw = 12
        panel.write(row, " " * width, col=col)
        panel.write(row, label[:lw - 1], fg="gray", col=col)
        self._bar_on(panel, key, row, col + lw, width - lw, fighter, stat, fg)
        self._bar[(id(panel), key, stat)].fg = fg

    def _draw_party(self):
        if not self.full:
            return super()._draw_party()
        import battle_skills
        p, b = self.party, self.b
        p.clear_content()
        rows = [(b.clest, ("HP", "green"), ("SP", "yellow"), 0),
                (b.pine, ("HP", "green"), ("MP", "cyan"), 4)]
        for who, a, c, top in rows:
            turn = who is b.acting
            name = ("▶ " if turn else "  ") + who.name
            p.write(top, name, fg="yellow" if who is b.clest else "cyan", bold=True)
            tags = []
            if who is b.clest:
                if b.ward:
                    tags.append((f"Ward {b.ward:g}", "cyan"))
                if b.regen:
                    tags.append((f"Regen x{b.regen}", "green"))
            elif "HP" in who.stats and not who.alive:
                left = max(1, SQ.PINE_GETS_UP - getattr(b, "pine_down", 0))
                tags.append((f"knocked out, up in {left}", "red"))
            else:
                if b.pine_ward:
                    tags.append((f"Ward {b.pine_ward:g}", "cyan"))
                if b.pine_regen:
                    tags.append((f"Regen x{b.pine_regen}", "green"))
            if who.alive and who.now("HP") <= who.most("HP") * LOW_HP:
                tags.append(("LOW HP", "red"))
            for part in self.statuses(who):
                tags.append(part)
            col = len(name) + 2
            for text, color in tags:
                text = text[:max(0, p.iw - col)]
                p.write(top, text, fg=color, col=col)
                col += len(text) + 2
            for i, (stat, fg) in enumerate((a, c)):
                if stat in who.stats:
                    self._stat_row(p, "party" + who.name, top + 1 + i, who, stat, fg)

    def _draw_foes(self):
        import battle_skills
        p, b = self.foes, self.b
        p.clear_content()
        n = len(b.enemies)
        step = 3 if p.ih >= 3 * n else 2
        alive = sum(1 for e in b.enemies if e.alive)
        hint = "  ◄ ► target" if alive > 1 else ""
        title = next((e.skill for e in b.enemies if getattr(e, "skill", None)), None)
        want = f"{title or 'Enemies'} {alive}/{n}{hint}" if n > 1 else (title or "Enemy")
        if p.title != want:
            p.set_title(want)
            self._bar = {k: v for k, v in self._bar.items() if k[0] != id(p)}
        longest = max(len(combat.enemy_label(str(e.name))) for e in b.enemies) + 2
        name_w = max(8, min(longest, p.iw // 2 - 8))
        for i, e in enumerate(b.enemies):
            top = i * step
            aimed = e is b.target and e.alive and b.result is None
            mark = "▶ " if aimed and n > 1 else "  "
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
            self._stat_row(p, f"foe{i}", top, e, "HP", "red", col=hp_col,
                           width=p.iw - hp_col)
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
                    p.write(top + 1, " → Pine"[:max(0, p.iw - col)], fg="cyan", bold=True, col=col)
                    col += 7
                col += 2
            for text, color in self.statuses(e):
                if col >= p.iw:
                    break
                p.write(top + 1, text[:p.iw - col], fg=color, col=col)
                col += len(text) + 2

    def _draw_cmd(self):
        b, p = self.b, self.cmd
        who = b.acting
        want = "Clest" if who is b.clest else "Pine" if who is b.pine else \
            "Enemy turn" if who is not None else "Command"
        if p.title != want:
            p.set_title(want)
        p.clear_content()
        if who is not None and who is not b.clest and who is not b.pine:
            p.write(p.ih // 2, f"{who.name}"[:p.iw], fg="red", align="center")
        elif b.result is not None:
            p.write(p.ih // 2, {"win": "Victory!", "lose": "Defeat",
                                "run": "Got away"}.get(b.result, ""), fg="yellow",
                    align="center", bold=True)

    def _draw_log(self):
        if not self.full:
            return super()._draw_log()
        p = self.logp
        self.log.draw(p, 0, p.ih)
        if not self.typing:
            p.write(p.ih - 1, "›", fg="yellow", col=p.iw - 2, bold=True)

    def draw(self):
        if not self.full:
            return super().draw()
        with self.scr.lock:
            self._draw_log()
            self._draw_party()
            self._draw_foes()
            self._draw_cmd()
            self._draw_pops(time.monotonic())
            if getattr(self, "skills", None):
                self.skills.draw()

    def _land_hit(self):
        if not self.full:
            return super()._land_hit()
        target, self._hit = self._hit, None
        if target is None:
            return
        tui.sfx("hit")
        strong = self._crit
        self._crit = False
        self.stage.shake(duration=0.35 if strong else 0.2, max_x=2 if strong else 1,
                         max_y=1 if strong else 0)

    def close(self):
        if not self.full:
            return super().close()
        for p in (self.skills, self.foes, self.skill_box, self.cmd, self.party,
                  self.stage, self.infop, self.logp, self.frame):
            p.close()
        self.scr.render()

    def statuses(self, who):
        """[(text, colour)]: good ones green, bad ones magenta. (The next
        move is shown on its own.)"""
        import battle_skills
        words = battle_skills.status_line(self.b, who)
        out = []
        for part in words.split("  ") if words else ():
            if part.startswith("Next: "):
                continue
            out.append((part, "green" if part.split(" x")[0] in GOOD_STATUSES else "magenta"))
        return out

    # ---- effects (all on a layer above everything; nothing stays drawn)
    def _layer(self):
        cols, rows = self.scr.size()
        layer = tui.core.Layer(0, 0, cols, rows)
        self.scr.add(layer, 10 ** 6)
        return layer

    def particles(self, who, kind="burst", color="yellow", n=8, frames=4, chars=SPARKS):
        """burst: out from the middle. rise: up off the picture (heals,
        buffs). drip: down it (debuffs)."""
        try:
            cx, cy = self._centre(who)
            x0, y0 = self._corner(who)
        except (KeyError, AttributeError):
            return
        w, h = self._size(who)
        rng = random.Random()
        seeds = [(x0 + rng.randrange(max(1, w)), y0 + rng.randrange(max(1, h)),
                  rng.random() * 6.283) for _ in range(n)]
        layer = self._layer()
        try:
            for f in range(1, frames + 1):
                layer.clear()
                for sx, sy, ang in seeds:
                    if kind == "burst":
                        x, y = cx + round(math.cos(ang) * f * 2), cy + round(math.sin(ang) * f)
                    elif kind == "rise":
                        x, y = sx, sy - f
                    else:
                        x, y = sx, sy + f // 2
                    layer.put(x, y, rng.choice(chars), fg=rng.choice((color, "white")))
                self.scr.render()
                time.sleep(BURST_FRAME)
        finally:
            self.scr.remove(layer)

    def banner(self, text, color="yellow", blinks=2):
        """Big centred words on the stage (SPEED BONUS!, VICTORY...)."""
        if not self.full:
            return
        st = self.stage
        line = f"══  {text}  ══"
        x = st.x + st.ix + max(0, (st.iw - len(line)) // 2)
        y = st.y + st.ix + max(0, st.ih // 2 - 1)
        layer = self._layer()
        try:
            for i in range(blinks * 2 - 1):
                layer.clear()
                if i % 2 == 0:
                    layer.put(x, y - 1, " " * len(line))
                    layer.put(x, y, line, fg=color, bold=True)
                    layer.put(x, y + 1, " " * len(line))
                self.scr.render()
                time.sleep(BANNER_TIME / (blinks * 2 - 1))
        finally:
            self.scr.remove(layer)

    def dissolve(self, who):
        """A fallen enemy's picture breaks up and blows away."""
        cells = self._cells(who)
        if not cells:
            self._gone.add(id(who))
            return
        x0, y0 = self._corner(who)
        spots = [(c, r) for r, row in enumerate(cells) for c, cell in enumerate(row)
                 if cell is not None]
        random.shuffle(spots)
        layer = self._layer()
        try:
            steps = 5
            for f in range(1, steps + 1):
                layer.clear()
                for c, r in spots[:len(spots) * f // steps]:
                    layer.put(x0 + c, y0 + r, " ")
                for c, r in spots[len(spots) * f // steps:][:6]:
                    layer.put(x0 + c + f, y0 + r - (f // 2), "·", fg="gray")
                self.scr.render()
                time.sleep(0.05)
            self._gone.add(id(who))
            self._draw_portraits()
        finally:
            self.scr.remove(layer)

    def on_heal(self, who, got):
        if got > 0:
            self.particles(who, "rise", "green", n=6, frames=3, chars="+✚·")

    def on_status(self, who, name):
        good = name in GOOD_STATUSES
        tui.sfx("buff" if good else "debuff")
        self.particles(who, "rise" if good else "drip", "cyan" if good else "magenta",
                       n=5, frames=3, chars="✧·" if good else "·╷")

    def changed(self, who, amount):
        """HP numbers: crits get a '!' and yellow, heals green."""
        if not NUMBERS:
            return super().changed(who, amount)
        if amount > 0:
            text, fg = f"+{amount}", "green"
        elif self._crit:
            text, fg = f"{amount}!", "yellow"
        else:
            text, fg = str(amount), "white" if any(who is e for e in self.b.enemies) else "red"
        self._pending.append({"who": who, "text": text, "fg": fg})

    def say(self, text, icon="wait", color=combat.QUIET):
        """Messages that deserve a moment get one before they're typed."""
        first = str(text).split("\n")[0]
        b = self.b
        if "misses" in first or "misses" in str(text):
            self._miss(str(text))
        elif first.startswith("SPEED BONUS"):
            self.banner("SPEED BONUS!", "yellow" if "Clest" in str(text) else "red")
        elif first.startswith("Ward absorbs"):
            tui.sfx("ward")
        if "HP" in b.pine.stats:
            if self._pine_was_up and not b.pine.alive:
                tui.sfx("pine_down")
            elif not self._pine_was_up and b.pine.alive:
                tui.sfx("pine_up")
                self.particles(b.pine, "rise", "cyan", n=6, frames=3)
            self._pine_was_up = b.pine.alive
        return super().say(text, icon, color)

    def _miss(self, text):
        """A miss: the shot sails past, 'miss' pops, a swish."""
        b = self.b
        if text.startswith("Clest misses"):
            target = b.target
        else:
            target = b.pine if "misses Pine" in text else b.clest
        attacker = b.acting
        tui.sfx("miss")
        if attacker is not None and target is not None and attacker is not target:
            try:
                self.shoot(attacker, target, miss=True)
            except (KeyError, IndexError, AttributeError):
                pass
        if NUMBERS and target is not None:
            self._pending.append({"who": target, "text": "miss", "fg": "gray"})

    def check_result(self):
        """A fallen enemy dissolves first; then the result, with a banner."""
        b = self.b
        if self.full:
            for e in b.enemies:
                if not e.alive and id(e) not in self._gone:
                    tui.sfx("ko")
                    self.dissolve(e)
        before = b.result
        super().check_result()
        if before is None and b.result == "win":
            self.banner("VICTORY", "yellow", blinks=2)
            self.victory_card()
        elif before is None and b.result == "lose":
            tui.sfx("defeat")
            self.banner("DEFEATED", "red", blinks=1)

    def victory_card(self):
        """The loot, with its timer, on the battlefield (owner: no second
        Victory card back at the menu). The drops are rolled here, and the
        fight hands the same ones to the game afterwards."""
        b, g = self.b, self.b.game
        try:
            drops = b.roll_drops()
        except Exception:
            return
        b.roll_drops = lambda: drops           # GameScreen.fight asks again
        names = [str(e.name) for e in b.enemies]
        who = names[0] if len(names) == 1 else f"{names[0]} and {len(names) - 1} more"
        try:
            title, color, lines = self.gs.battle_lines(SQ.kind(b.enemies[0]) if len(names) == 1
                                                       else who, "win", dict(drops))
        except Exception:
            return
        place = None
        if self.full:
            st = self.stage

            def place(cols, rows, w, h):
                return (st.x + max(0, (st.w - w) // 2), st.y + max(0, (st.h - h) // 2))
        try:
            tui.report(self.scr, lines, title=title, border_color=color, timer_fg=color,
                       **({"place": place} if place else {}))
        except TypeError:
            tui.report(self.scr, lines, title=title, border_color=color, timer_fg=color)
        _last["shown"] = True                  # the menu's Victory card is skipped

    # ---- your turn: a chime, and a heartbeat when hurt
    def _turn_cue(self, who):
        tui.sfx("turn")
        if who.alive and who.now("HP") <= who.most("HP") * LOW_HP:
            tui.sfx("heartbeat")
        if self.full:
            self.draw()
            self.particles(who, "rise", "yellow" if who is self.b.clest else "cyan",
                           n=3, frames=2, chars="▴·")

    def attack_preview(self):
        """What an attack on the target would do, for the Info box."""
        b = self.b
        c, t = b.clest, b.target
        if t is None or not t.alive:
            return ""
        hit = b.hit_chance(c, t)
        dmg = b.estimate_attack_damage(c, t)
        crit = b.crit_chance(c, t)
        return (f"On {t.name}: {round(hit * 100)}% to hit, about {round(dmg)} damage"
                f" ({t.now('HP')} HP left), {round(crit * 100)}% crit.")

    def _aim_keys(self, menu):
        super()._aim_keys(menu)
        own = menu.handle_key
        screen = self

        def refresh():
            for o in menu.options:
                if getattr(o, "label", "") == "Attack":
                    base = getattr(o, "_base_details", None)
                    if base is None:
                        base = o._base_details = o.details or ""
                    o.details = screen.attack_preview() + ("\n" + base if base else "")

        def handle_key(k):
            before = self.b.target
            used = own(k)
            if self.b.target is not before:
                tui.sfx("target")
                refresh()
                if self.full:
                    self.particles(self.b.target, "burst", "yellow", n=4, frames=2, chars="·")
            return used
        refresh()
        menu.handle_key = handle_key

    def seeker_menu(self):
        self._turn_cue(self.b.clest)
        return super().seeker_menu()

    def pine_menu(self):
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
        cells = {}
        for x, y in pixels:
            cells.setdefault((x, y // 2), set()).add(y % 2)
        for (x, y), halves in cells.items():
            ch = "█" if len(halves) == 2 else "▀" if 0 in halves else "▄"
            layer.put(x, y, ch, fg=color)

    def _flash_cells(self, who, white=True):
        """The target's picture as a white silhouette."""
        out = []
        for row in self._cells(who) or []:
            out.append([None if cell is None else
                        (cell[0] if cell[0] not in "▀▄█ " else "█",
                         ("#ffffff", "#ffffff") + tuple(cell[1][2:]))
                        for cell in row])
        return out

    def shoot(self, attacker, target, miss=False):
        """The streak, the sparks, the flash. Done on a layer above all.
        miss: the streak sails past and nothing bursts."""
        b = self.b
        crit, self._crit = self._crit, False
        tui.sfx("whoosh")
        color = "red" if any(attacker is e for e in b.enemies) else \
            "cyan" if attacker is b.pine else "yellow"
        cols, rows = self.scr.size()
        layer = tui.core.Layer(0, 0, cols, rows)
        self.scr.add(layer, 10 ** 6)
        try:
            end = self._centre(target)
            if miss:                                  # past it, a little high
                ax, ay = self._centre(attacker)
                end = (end[0] + (end[0] - ax) // 3, end[1] - 2)
            path = self._path(self._centre(attacker), end)
            start = min(len(path) - 1, self._size(attacker)[0] // 2)   # leave its body first
            path = path[start:]
            n = max(1, SHOT_FRAMES)
            for f in range(1, n + 1):
                head = round(len(path) * f / n)
                layer.clear()
                self._put_pixels(layer, path[max(0, head - SHOT_LEN):head], color)
                for x, y in path[max(0, head - SHOT_LEN * 3):max(0, head - SHOT_LEN)][::3]:
                    layer.put(x, y // 2, "·", fg=color)          # a little trail
                self.scr.render()
                time.sleep(SHOT_FRAME)
            if miss:
                return
            cx, cy = self._centre(target)
            rng = random.Random()
            if crit:                                  # a white flash of the stage
                self._crit = True                     # its number gets the "!"
                tui.sfx("crit")
                if self.full:
                    st = self.stage
                    for r in range(st.ih):
                        layer.put(st.x + st.ix, st.y + st.ix + r, " " * st.iw,
                                  bg="#2a2a2a")
                    self.scr.render()
                    time.sleep(0.04)
            for f in range(1, BURST_FRAMES + (2 if crit else 0) + 1):
                layer.clear()
                layer.clear() if f > 1 else None
                for _ in range(12 if crit else 7):
                    r = f + rng.random()
                    ang = rng.random() * 6.283
                    x = cx + round(math.cos(ang) * r * 2)
                    y = cy + round(math.sin(ang) * r)
                    layer.put(x, y, rng.choice(SPARKS),
                              fg=rng.choice((color, "white", "yellow")))
                self.scr.render()
                time.sleep(BURST_FRAME)
            layer.clear()
            # the flash: white, gone, white, back
            x, y = self._corner(target)
            white = self._flash_cells(target, True)
            for frame in ("white", "gone", "white") if white else ():
                layer.clear()
                if frame == "white":
                    layer.blit(x, y, white)
                else:
                    self._hidden.add(id(target))
                self._draw_portraits()
                self._hidden.discard(id(target))
                self.scr.render()
                time.sleep(FLASH_FRAME)
        finally:
            self.scr.remove(layer)
            self._hidden.clear()
            self._draw_portraits()

    def impact(self, target):
        attacker = self.b.acting
        if attacker is not None and attacker is not target:
            try:
                self.shoot(attacker, target)
            except (KeyError, IndexError, AttributeError):
                pass
        else:
            self.scr.render()
            time.sleep(combat.HIT_DELAY)
        self._hit = target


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
    orig_crits, orig_heal = B.crits, B.heal
    orig_add = battle_skills.StatusBook.add

    def crits(self, attacker, defender, bonus=0.0):
        r = orig_crits(self, attacker, defender, bonus)
        fx = getattr(self, "fx", None)
        if r and fx is not None:
            fx._crit = True
        return r

    def heal(self, target, amount, source):
        got = orig_heal(self, target, amount, source)
        fx = getattr(self, "fx", None)
        if fx is not None and got and getattr(fx, "full", False):
            fx.on_heal(target, got)
        return got

    def add(book, name, holder, *a, **kw):
        s = orig_add(book, name, holder, *a, **kw)
        fx = getattr(book.b, "fx", None)
        if s is not None and fx is not None and getattr(fx, "full", False) \
                and name not in ("Counter",):
            fx.on_status(holder, name)
        return s

    B.crits, B.heal = crits, heal
    battle_skills.StatusBook.add = add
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
            kw["title"] = "Won"
            lines = [tui.ReportLine("Loot", "gray", value="in the bag")]
        return orig_choice(screen, lines, question, *a, **kw)

    tui.report, tui.report_choice = report, report_choice


_last = {"game": None}       # (not on the Game: that would be saved)
