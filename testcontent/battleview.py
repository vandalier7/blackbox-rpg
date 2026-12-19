"""
Test battle view with sprite meters and floating turn menus.
"""

import math
import random
import time

import combat
import icons
import sound
import tui

from testcontent import squads as SQ

MIN_W, MIN_H = 80, 24        # the dashboard frame, in cells
TOP_H, HUD_H = 6, 10         # log/info strip, bottom HUD
CMD_W = 16
STAR = "#3a4a66"
FLOOR = "#1e3b5c"

# the hit animation (seconds)
SHOT_FRAMES = 9
SHOT_FRAME = 0.016
SHOT_LEN = 4                 # pixels in the streak
BURST_FRAMES = 3
BURST_FRAME = 0.035
FLASH_FRAME = 0.045
SPARKS = (("1",), ("11",), ("010", "111", "010"))
HEAL_CROSS = ("00100", "00100", "11111", "00100", "00100")
SMALL_CROSS = ("010", "111", "010")
HEAL_LIFETIME = 1.45         # seconds per cross
HEAL_STAGGER = 0.25           # seconds before the second cross
HEAL_RISE_SPEED = 8.0         # mini pixels per second
HINT = "Enter: choose   Esc: back   F6: stats"
NUMBERS = True               # floating combat feedback (test build)
LOW_HP = 0.25                # party HP bars turn red, the heart beats
ATTACK_VOICE_CHANCE = 0.4    # Clest's attack voice line, rolled as the shot launches
HURT_VOICE_CHANCE = 0.2      # Clest's hurt voice line, rolled per hit taken
HURT_VOICE_BELOW = 0.5       # hurt voice only rolls while under this fraction of HP
ATTACK_VOICES = ("clestAttack1", "clestAttack2")   # sounds/clestAttack1.mp3 etc.
HURT_VOICE = "clestHurt"                           # sounds/clestHurt.mp3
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

    show_victory_message = False

    def __init__(self, screen, game_screen, battle):
        cols, rows = screen.size()
        fw, fh = game_screen._cols(cols, rows)["frame"][2:]
        self.full = fw >= MIN_W and fh >= MIN_H
        self._hidden = set()                   # ids not drawn (a flash frame)
        self._dissolving = {}                   # individual sprite pixels removed
        self._pop_layers = {}
        self._text_layers = {}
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
        self.frame = tui.Panel(screen, 0, 0, 1, 1, border="double", border_color="red",
                               layout=self.at("frame"))
        self.logp = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="gray",
                              title=HINT, title_color="gray", layout=self.at("log"))
        self.infop = tui.InfoPanel(screen, 0, 0, 1, 1, title="Info", layout=self.at("info"))
        self.stage = tui.Panel(screen, 0, 0, 1, 1, border=None, layout=self.at("stage"))
        self.party = tui.Panel(screen, 0, 0, 1, 1, title="Party", border="round",
                               border_color="yellow", layout=self.at("party"))
        self.skill_box = tui.Panel(screen, 0, 0, 1, 1, border="round", border_color="gray",
                                   layout=self.at("skills"))
        title = next((e.skill for e in battle.enemies if getattr(e, "skill", None)), None)
        self.foes = tui.Panel(screen, 0, 0, 1, 1, title=title or "Enemies", border="round",
                              border_color="red", layout=self.at("foes"))
        import skill_panel
        self.skills = skill_panel.SkillPanel(screen, battle, self.skills_layout, info=self.infop)
        self._load_sprites()
        self.logp.add_ticker(self._type_tick)
        self.stage.add_ticker(self._pop_tick)
        self.draw()

    # ---- geometry
    def geom(self, c, r):
        fx, fy, fw, fh = self.gs._cols(c, r)["frame"]
        x, y, w, h = fx + 1, fy + 1, fw - 2, fh - 2
        info_w = max(26, min(40, w // 3))
        top = max(5, min(TOP_H, h - 18))
        hud = min(HUD_H, h - top - 8)
        hud_y = y + h - hud
        party_w = min(32, max(20, w // 4))
        skills_w = min(28, max(19, w // 5))
        sx = x + party_w
        return {
            "frame": (fx, fy, fw, fh),
            "log": (x, y, w - info_w, top),
            "info": (x + w - info_w, y, info_w, top),
            "stage": (x, y + top, w, h - top - hud),
            "party": (x, hud_y, party_w, hud),
            "skills": (sx, hud_y, skills_w, hud),
            "foes": (sx + skills_w, hud_y, w - party_w - skills_w, hud),
        }

    def at(self, name):
        return lambda c, r: self.geom(c, r)[name]

    def skills_layout(self, cols, rows):
        if not getattr(self, "full", False):
            return super().skills_layout(cols, rows)
        x, y, w, h = self.geom(cols, rows)["skills"]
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
        return (8, 4) if h < 22 or w < 110 else (16, 8)

    def _spots(self, w, h):
        pw, ph = self._dimensions(w, h)
        n = len(self.b.enemies)
        span = max(0, h - ph - 4)
        lift = min(span, ph // 2 + 1)
        back = max(1, min(w // 12, (w - (n+2)*pw - 2*CMD_W - 2*n - 4)//2))
        out = {id(self.b.pine): (2 + (span-lift)//2, back),
               id(self.b.game.clest): (2 + (span+lift)//2, back+pw+CMD_W+2)}
        dy = min(ph + 4, span // max(1, n-1))
        start = 2 + (span - dy*(n-1))//2
        right = w - pw - back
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
        for e in battle.enemies:
            self._enemy_cells[id(e)] = icons.portrait([SQ.kind(e), "enemy"], self.half,
                                                      flip=True)

    def _meters(self, who, row, col, enemy):
        """Leave one half-cell pixel clear, then HP and the resource."""
        width = min(12, self.pr_w)
        x = col + (self.pr_w - width)//2
        resource = next((key for key in ("MP", "SP")
                         if key in who.stats and who.most(key) > 0), None)
        def filled(key):
            if key is None or key not in who.stats or who.now(key) <= 0:
                return 0
            return min(width, max(1, round(width * who.now(key) / max(1, who.most(key)))))
        hp, power = filled("HP"), filled(resource)
        health = "#ef5454" if enemy else self.hp_color(who, "#6bda73")
        energy = "#55b5f6" if resource == "MP" else "#eaba49"
        for i in range(width):
            self.stage.write(row + self.pr_h, "\u2584", col=x+i,
                             fg=health if i < hp else "#452f37", bg="black")
            if resource:
                self.stage.write(row + self.pr_h + 1, "\u2580", col=x+i,
                                 fg=energy if i < power else "#27313c", bg="black")

    def _draw_portraits(self, panel=None):
        if not self.full:
            return super()._draw_portraits(panel)
        st, b = self.stage, self.b
        if self._dimensions(st.iw, st.ih) != (self.pr_w, self.pr_h):
            self._load_sprites()
        st.clear_content()
        self._backdrop()
        acting = b.acting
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
                st.blit(st.ix + col, st.ix + row, cells, clip=(0, 0, st.w, st.h))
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
            if mark:
                # Half-cell pixels: 11111 / 01110 / 00100, then a clear pixel.
                x = col + (self.pr_w - 5) // 2
                st.write(row - 2, "\u2580\u2588\u2588\u2588\u2580", col=x, fg=mark, bg="black")
                st.write(row - 1, "  \u2580  ", col=x, fg=mark, bg="black")

    def _pop_layer(self, panel):
        layer = self._pop_layers.get(panel)
        if layer is None:
            layer = tui.PixelOverlay(panel.x, panel.y, panel.w, panel.h)
            self.scr.add(layer, panel.z)
            panel.children.append(layer)
            self._pop_layers[panel] = layer
        elif (layer.x, layer.y, layer.w, layer.h) != (panel.x, panel.y, panel.w, panel.h):
            layer.resize(panel.x, panel.y, panel.w, panel.h)
        return layer

    def _start_pops(self):
        # A new damage popup must not cut a still-rising heal short (or
        # vice versa). Refresh only feedback of the same kind per fighter.
        now = time.monotonic()
        for pop in self._pending:
            pop["t0"] = now
            self.popups = [q for q in self.popups
                           if q["who"] is not pop["who"]
                           or bool(q.get("heal")) != bool(pop.get("heal"))]
            self.popups.append(pop)
        self._pending = []
        self._draw_pops(now)

    def _draw_pops(self, now):
        live = [q for q in self.popups
                if now - q["t0"] < (HEAL_LIFETIME + HEAL_STAGGER
                                    if q.get("heal") else self.POP_TIME)]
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
            if q.get("heal"):
                # Two offset crosses rise from the feet, independently
                # timed. Holes in both masks preserve the underlying art.
                shape = SMALL_CROSS if w <= 8 else HEAL_CROSS
                layer = self._pop_layer(p)
                width = len(shape[0])
                x = p.ix + col + max(0, (w - 2*width - 1)//2)
                top = 2*p.ix
                start_y = min(2*(p.ix+row+h) - len(shape),
                              2*(p.ix+p.ih) - len(shape))
                for i in range(2):
                    age = now - q["t0"] - i*HEAL_STAGGER
                    if 0 <= age < HEAL_LIFETIME:
                        py = max(top, start_y - int(age*HEAL_RISE_SPEED))
                        layer.stamp(x+i*(width+1), py, shape, q["fg"])
                continue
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
        with self.scr.lock:
            now = time.monotonic()
            self.popups.append({"who": who, "text": "SPEED +1", "fg": "#60f4ff", "t0": now})
            self._draw_pops(now)
            self.scr.render()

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
        rows = [(b.game.clest, ("HP", "green"), ("SP", "yellow"), 0),
                (b.pine, ("HP", "green"), ("MP", "cyan"), 4)]
        for who, a, c, top in rows:
            turn = who is b.acting
            name = ("> " if turn else "  ") + who.name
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
                    label = f"{stat} {who.now(stat)}/{who.most(stat)}"
                    p.write(top + 1 + i, label, fg=fg, col=2)
            if p.iw >= 24 and who.alive:
                p.write(top + 1, f"DEF {who.defense:g}", fg="gray", align="right")
                p.write(top + 2, f"SPD {who.spd:g}", fg="gray", align="right")

    def _draw_foes(self):
        import battle_skills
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
        name_w = max(8, min(longest, p.iw - 22))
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
            self._stat_row(p, f"foe{i}", top, e, "HP", "red", col=hp_col,
                           width=p.iw - hp_col)
            if n <= 2 or p.ih >= 3*n:
                summary = f"ATK {e.atk:g}   DEF {e.defense:g}   SPD {e.spd:g}"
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
            for text, color in self.statuses(e):
                if col >= p.iw:
                    break
                p.write(top + 1, text[:p.iw - col], fg=color, col=col)
                col += len(text) + 2

    def _draw_log(self):
        if not self.full:
            return super()._draw_log()
        p = self.logp
        self.log.draw(p, 0, p.ih)
        if not self.typing:
            p.write(p.ih - 1, ">", fg="yellow", col=p.iw - 2, bold=True)

    def draw(self):
        if not self.full:
            return super().draw()
        with self.scr.lock:
            self._draw_log()
            self._draw_party()
            self._draw_foes()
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
        for p in (self.skills, self.foes, self.skill_box, self.party,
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

    # ---- effects
    def _layer(self):
        """Particle layer under menus and reports, clipped to the stage."""
        if self.full:
            st = self.stage
            layer = tui.PixelOverlay(st.x+st.ix, st.y+st.ix, st.iw, st.ih)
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

    def particles(self, who, kind="burst", color="yellow", n=8, frames=4, shapes=SPARKS):
        """Mini-pixel bursts, rising buffs and falling debuffs."""
        try:
            cx, cy = self._centre(who)
            x0, y0 = self._corner(who)
        except (KeyError, AttributeError):
            return
        w, h = self._size(who)
        rng = random.Random()
        seeds = [(x0+rng.randrange(max(1,w)), 2*y0+rng.randrange(max(1,2*h)),
                  rng.random()*math.tau, rng.choice(shapes)) for _ in range(n)]
        layer = self._layer()
        try:
            for f in range(1, frames+1):
                with self.scr.lock:
                    layer.clear()
                    for sx, sy, angle, mask in seeds:
                        if kind == "burst":
                            x, y = cx+round(math.cos(angle)*f*2), 2*cy+round(math.sin(angle)*f*2)
                        elif kind == "rise":
                            x, y = sx, sy-f*2
                        else:
                            x, y = sx, sy+f
                        self._stamp(layer, x, y, mask, rng.choice((color, color, "white")))
                    self.scr.render()
                time.sleep(BURST_FRAME)
        finally:
            self.scr.remove(layer)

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
                time.sleep(BANNER_TIME/(blinks*2-1))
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
                if ch in ("\u2580", "\u2588"):
                    yield c, 2*r, fg
                if ch in ("\u2584", "\u2588"):
                    yield c, 2*r+1, fg
                elif ch == "\u2580" and bg is not None:
                    yield c, 2*r+1, bg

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
                time.sleep(0.05)
            self._gone.add(id(who))
        finally:
            self._dissolving.pop(id(who), None)
            self.scr.remove(layer)
            self._draw_portraits()

    def on_status(self, who, name):
        good = name in GOOD_STATUSES
        tui.sfx("buff" if good else "debuff")
        self.particles(who, "rise" if good else "drip", "cyan" if good else "magenta",
                       n=5, frames=3, shapes=SPARKS if good else (("1",), ("1", "1")))

    # ---- Clest's voice lines (mp3s in the sounds folder)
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
        self._hurt_voice(who, amount)
        if not NUMBERS or not amount:
            return
        if amount > 0:
            self._pending.append({"who": who, "heal": True, "fg": "#62ff91"})
            return
        if self._crit:
            text, fg = f"{amount}!", "#ffea45"
        else:
            text, fg = str(amount), "#ffac45" if any(who is e for e in self.b.enemies) else "#ff536d"
        self._pending.append({"who": who, "text": text, "fg": fg})

    def say(self, text, icon="wait", color=combat.QUIET):
        """Messages that deserve a moment get one before they're typed."""
        first = str(text).split("\n")[0]
        b = self.b
        if "misses" in first or "misses" in str(text):
            self._miss(str(text))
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
        names = [str(e.name) for e in b.enemies]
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
            target = self.pick_sprite(False, action, getattr(self, "_last_attack", None))
            if target is not None:
                self._last_attack = target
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
        for x, y in pixels:
            layer.paint(x-layer.x, y-2*layer.y, color)

    def shoot(self, attacker, target, miss=False):
        """Pixel streak, sparks, and silhouette flash. Never clear the stage."""
        b = self.b
        crit, self._crit = self._crit, False
        tui.sfx("whoosh")
        if self._is_clest(attacker) and random.random() < ATTACK_VOICE_CHANCE:
            sound.play(random.choice(ATTACK_VOICES))
        color = "red" if any(attacker is e for e in b.enemies) else \
            "cyan" if attacker is b.pine else "yellow"
        layer = self._layer()
        try:
            end = self._centre(target)
            if miss:
                ax, ay = self._centre(attacker)
                end = (end[0]+(end[0]-ax)//3, end[1]-2)
            path = self._path(self._centre(attacker), end)
            start = min(len(path)-1, self._size(attacker)[0]//2)
            path = path[start:]
            n = max(1, SHOT_FRAMES)
            for f in range(1, n+1):
                head = round(len(path)*f/n)
                with self.scr.lock:
                    layer.clear()
                    self._put_pixels(layer, path[max(0,head-SHOT_LEN*3):max(0,head-SHOT_LEN)][::3], color)
                    self._put_pixels(layer, path[max(0,head-SHOT_LEN):head], color)
                    self.scr.render()
                time.sleep(SHOT_FRAME)
            if miss:
                return
            cx, cy = self._centre(target)
            rng = random.Random()
            if crit:
                self._crit = True
                tui.sfx("crit")
            for f in range(1, BURST_FRAMES+(2 if crit else 0)+1):
                with self.scr.lock:
                    layer.clear()
                    for _ in range(12 if crit else 7):
                        r, angle = f+rng.random(), rng.random()*math.tau
                        x = cx+round(math.cos(angle)*r*2)
                        y = 2*cy+round(math.sin(angle)*r*2)
                        self._stamp(layer, x, y, rng.choice(SPARKS), rng.choice((color, "white", "yellow")))
                    self.scr.render()
                time.sleep(BURST_FRAME)
            # Flash just occupied pixels; even the silhouette's holes
            # and unpainted halves remain the original background.
            x, y = self._corner(target)
            with self.scr.lock:
                layer.clear()
                self._put_pixels(layer, ((x+c, 2*y+r) for c,r,_ in self._sprite_pixels(self._cells(target))), "#ffffff")
                self.scr.render()
            time.sleep(FLASH_FRAME)
        finally:
            self.scr.remove(layer)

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
    orig_crits = B.crits
    orig_add = battle_skills.StatusBook.add

    def crits(self, attacker, defender, bonus=0.0):
        r = orig_crits(self, attacker, defender, bonus)
        fx = getattr(self, "fx", None)
        if r and fx is not None:
            fx._crit = True
        return r

    def add(book, name, holder, *a, **kw):
        s = orig_add(book, name, holder, *a, **kw)
        fx = getattr(book.b, "fx", None)
        if s is not None and fx is not None and getattr(fx, "full", False) \
                and name not in ("Counter",):
            fx.on_status(holder, name)
        return s

    B.crits = crits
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
            return tui.confirm(screen, question, yes=kw.get("yes", "Continue"),
                               no=kw.get("no", "Return"), width=min(54, screen.size()[0]))
        return orig_choice(screen, lines, question, *a, **kw)

    tui.report, tui.report_choice = report, report_choice


_last = {"game": None}       # (not on the Game: that would be saved)