"""
combat.py - turn-based battles.

Clest (Seeker) fights; you pick her actions. Pine (Keeper) acts on his own
(KeeperAI) unless you Hold him or give him an order through Command.
Everyone acts in order of speed each round.

All numbers here are PLACEHOLDERS. Damage, run chance etc. go through the
game's Mods, so skills can change them later:
    combat.damage      (ctx: attacker, defender, kind)
    combat.run_chance
    combat.heal        (ctx: spell/item)
    combat.hit_chance  (ctx: attacker, defender)
    combat.drops       (ctx: enemy) - a dict item -> amount

The battle log shows icons from images/icons/ (see icons.py). Colours:
your side's attacks/defends green, your misses red; the enemy's
attacks/defends red, its misses yellow.
"""

import random
import time

import icons
import tui
import weapons

# ---------------------------------------------------------------- numbers

SEEKER_ATTACK_SP = 10       # SP per attack (refused with less than this)
DEFEND_SP = 20              # Defend gets this much SP back
DEFEND_HIT_SP = 10          # ...but loses this much of it if attacked
ENEMY_ATTACK_SP = 8
ENEMY_REST_SP = 12
SP_REGEN = 3                # everyone with SP gets this back each round
RUN_BASE = 0.5
RUN_PER_SPEED = 0.05        # per point of speed over the enemy
HIT_BASE = 0.9              # PLACEHOLDER chance a physical attack lands
HIT_PER_SPEED = 0.02        # per point of speed over the target
HIT_RANGE = (0.6, 0.98)
DAMAGE_NUMBERS = False      # numbers popping over the portraits (off)
TYPE_SPEED = 45             # battle log characters per second
REGEN_PER_STACK = 1         # HP per Regen stack at the end of a round
HIT_DELAY = 0.25            # beat between choosing an attack and the hit
SEEKER_SPEED_THRESHOLD = 8   # counter needed for Clest's free turn
ENEMY_SPEED_THRESHOLD = 10  # ...and for an enemy's (a flat default)
USE_DEFENSE = False          # DEF isn't designed yet: damage ignores it
REGEN_CAP = 5               # PLACEHOLDER: Pine's AI stops stacking here

# Pine's spells. Only Regenerate for now; the cast code also handles
# "heal": n and "damage": (lo, hi) entries for when more get added.
SPELLS = {
    "Regenerate": {"mp": 3, "regen": 1, "target": "ally",
                   "desc": "Adds a stack of Regen to Clest. Each stack "
                           "heals 1 HP at the end of every round."},
}

# usable in battle: item -> HP restored. No food: meals are for camp.
BATTLE_ITEMS = {"Health Potion": 40}

# enemies (from the old enemies.py, plus PLACEHOLDER speed, evasion and SP).
# evasion is a flat score, not a percentage: weapons subtract it from their
# accuracy. How it scales with level isn't decided.
ENEMIES = {
    "Grass Sprite": {"level": (1, 3), "hp": 60, "atk": 4, "defense": 2,
                     "spd": 7, "evasion": 7, "sp": 30,
                     "drops": {"Grass Essence": (0.2, 3),
                               "Grass Sprite Bulb": (0.5, 2)}},
    "Flower Sprite": {"level": (2, 4), "hp": 35, "atk": 15, "defense": 1,
                      "spd": 12, "evasion": 12, "sp": 30,
                      "drops": {"Flower Essence": (0.5, 3)}},
    "Rock Sprite": {"level": (3, 5), "hp": 90, "atk": 9, "defense": 4,
                    "spd": 5, "evasion": 4, "sp": 40,
                    "drops": {"Rock Essence": (1.0, 2),
                              "Lesser Golem Core": (0.25, 1)}},
    "Muddle Sprite": {"level": (3, 5), "hp": 85, "atk": 10, "defense": 3,
                      "spd": 6, "evasion": 6, "sp": 40,
                      "drops": {"Muddle Residue": (0.5, 2)}},
}


# ---------------------------------------------------------------- fighters

class Fighter:
    """Anyone in a battle. stats: {"HP": [now, max], "SP": [...], ...}"""

    def __init__(self, name, role, atk=5, defense=1, spd=5, level=1,
                 **stats):
        self.name = name
        self.role = role
        self.atk, self.defense, self.spd = atk, defense, spd
        self.level = level
        self.stats = {k: [v, v] for k, v in stats.items()}
        self.drops = {}
        self.evasion = 0             # flat score weapons subtract
        self.speed_threshold = None  # extra-turn threshold: not decided

    def now(self, stat):
        return self.stats[stat][0] if stat in self.stats else 0

    def most(self, stat):
        return self.stats[stat][1] if stat in self.stats else 0

    def change(self, stat, amount):
        if stat in self.stats:
            s = self.stats[stat]
            s[0] = max(0, min(s[1], s[0] + amount))

    @property
    def alive(self):
        return self.now("HP") > 0


class Seeker(Fighter):
    """Clest. Four attributes (BRU, DEX, VIT, TEN) give her HP, SP and base
    speed; her equipped weapon gives ATK, accuracy and a speed modifier
    (weapons.py). Everything goes through the game's Mods.
        mod keys: stat.max_hp  stat.max_sp  stat.spd  (ctx: who)
                  weapon.atk   weapon.accuracy         (ctx: weapon)
    There is no defense yet (DEF isn't designed)."""

    def __init__(self, name, role, game, level=1):
        self.name, self.role, self.level = name, role, level
        self.game = game
        self.attrs = {a: weapons.START_ATTR for a in weapons.ATTRS}
        self.points = 0                       # attribute points to spend
        self.stats = {"HP": [0, 0], "SP": [0, 0]}
        self.drops = {}
        self.evasion = 0
        self.speed_threshold = SEEKER_SPEED_THRESHOLD
        self.refresh(fill=True)

    # ---- derived numbers
    def _mod(self, key, value, **ctx):
        return self.game.mods.apply(key, value, dict(ctx, who=self.name))

    @property
    def weapon(self):
        item = self.game.equipment.get(self.name, {}).get("Weapon")
        return weapons.weapon_for(item)

    def derived(self, attrs=None):
        """HP, SP, SPD and ATK for these attributes (default: hers) with
        the equipped weapon, through the Mods. Used to preview changes."""
        a = attrs or self.attrs
        w = self.weapon
        return {
            "HP": weapons.floor(self._mod("stat.max_hp", weapons.max_hp(a))),
            "SP": weapons.floor(self._mod("stat.max_sp", weapons.max_sp(a))),
            "SPD": self._mod("stat.spd", weapons.base_spd(a)) + w.spd,
            "ATK": self._mod("weapon.atk", w.atk(a), weapon=w.name)}

    @property
    def atk(self):
        return self.derived()["ATK"]

    @property
    def defense(self):
        return 0                              # DEF isn't designed yet

    @property
    def spd(self):
        return self.derived()["SPD"]

    def accuracy(self, evasion):
        """Chance (0..1) the equipped weapon lands against this evasion."""
        w = self.weapon
        pct = self._mod("weapon.accuracy", w.accuracy(self.attrs, evasion),
                        weapon=w.name)
        return min(weapons.ACCURACY_CAP, pct) / 100

    # ---- attributes
    def refresh(self, fill=False):
        """Recompute HP and SP maximums. A bigger maximum gives the same
        amount more now; fill=True starts both full."""
        d = self.derived()
        for stat in ("HP", "SP"):
            most = d[stat]
            now, old = self.stats[stat]
            now = most if fill else max(0, min(most, now + most - old))
            self.stats[stat] = [now, most]

    def add_point(self, attr):
        """Spend one attribute point. Returns False with none to spend."""
        if self.points < 1 or attr not in self.attrs:
            return False
        self.points -= 1
        self.attrs[attr] += 1
        self.refresh()
        return True

    def gain_points(self, n=weapons.POINTS_PER_LEVEL):
        """Pine's level-ups hand Clest her points (the Lotus calls this)."""
        self.points += n


def make_enemy(name, rng, levels=None):
    """levels: (lowest, highest) the area allows; the enemy's own range is
    squeezed into it (an enemy that's normally higher is just at the top
    of the area's range, with its base stats)."""
    e = ENEMIES[name]
    lo, hi = e["level"]
    level = rng.randint(lo, hi)
    if levels:
        level = max(levels[0], min(level, levels[1]))
    bonus = max(0, level - lo)               # a bit tougher per level
    f = Fighter(name, "Enemy", atk=e["atk"] + bonus * 2,
                defense=e["defense"], spd=e["spd"], level=level,
                HP=e["hp"] + bonus * 6, SP=e["sp"])
    f.evasion = e.get("evasion", 0)
    f.speed_threshold = e.get("speed_threshold", ENEMY_SPEED_THRESHOLD)
    f.drops = e["drops"]
    return f


# ---------------------------------------------------------------- battle

# log colours: (icon tint / headline colour)
OURS, OUR_MISS = "green", "red"
THEIRS, THEIR_MISS = "red", "yellow"
QUIET = "gray"


class Battle:
    """The rules, no drawing. Messages go to self.say (set by the screen)."""

    def __init__(self, game, enemy):
        self.game = game
        self.clest = game.clest
        self.pine = game.pine
        self.enemy = enemy
        self.rng = game.rng
        self.say = lambda text, icon=None, color=None: print(text)
        self.hold = False            # Pine waits for orders
        self.order = None            # ("spell", name) / ("item", name)
        self.result = None           # "win" / "lose" / "run"
        self.defending = False       # Clest defended this round
        self.regen = 0               # Regen stacks on Clest (this battle)
        self.speed_counter = 0       # hidden: grows by the speed gap
        self.extra = None            # who has earned a free turn
        self.changed = lambda who, amount: None  # screen hook: HP popups
        self.impact = lambda target: None  # screen hook: beat, then the hit
                                           # lands with the next message

    def ctx(self, **kw):
        c = self.game.context()
        c.update(kw)
        return c

    # ---- helpers
    def damage(self, attacker, defender, base, kind="attack"):
        # no random spread and no defense (not designed yet); damage rounds
        # DOWN, and always does at least 1
        dmg = base - (defender.defense if USE_DEFENSE else 0)
        dmg = self.game.mods.apply("combat.damage", dmg,
                                   self.ctx(attacker=attacker.name,
                                            defender=defender.name,
                                            kind=kind))
        dmg = max(1, weapons.floor(dmg))
        defender.change("HP", -dmg)
        self.changed(defender, -dmg)
        return dmg

    def hit_chance(self, attacker, defender):
        """Chance (0..1) a physical attack lands. Clest: her weapon's
        accuracy against the enemy's flat evasion (capped at 100%, no
        floor decided). Others: the old speed-gap rule (PLACEHOLDER until
        enemy behavior is designed)."""
        if isinstance(attacker, Seeker):
            chance = attacker.accuracy(defender.evasion)
        else:
            chance = HIT_BASE + (attacker.spd - defender.spd) * HIT_PER_SPEED
            chance = min(HIT_RANGE[1], max(HIT_RANGE[0], chance))
        return self.game.mods.apply(
            "combat.hit_chance", chance,
            self.ctx(attacker=attacker.name, defender=defender.name))

    def hits(self, attacker, defender):
        """Does a physical attack land?"""
        return self.rng.random() < self.hit_chance(attacker, defender)

    def heal(self, target, amount, source):
        amount = round(self.game.mods.apply("combat.heal", amount,
                                            self.ctx(source=source)))
        before = target.now("HP")
        target.change("HP", amount)
        got = target.now("HP") - before
        if got:
            self.changed(target, got)
        return got

    def order_of_turns(self):
        fighters = [self.clest, self.pine, self.enemy]
        return sorted((f for f in fighters if f.alive),
                      key=lambda f: f.spd + self.rng.uniform(0, 3),
                      reverse=True)

    def end_round(self):
        self.defending = False
        if self.regen and self.clest.alive and \
                self.clest.now("HP") < self.clest.most("HP"):
            got = self.heal(self.clest, self.regen * REGEN_PER_STACK, "Regen")
            if got:
                self.say(f"Regen\nClest +{got} HP", ["regen", "heal"], OURS)
        for f in (self.clest, self.pine, self.enemy):
            if f.alive:
                f.change("SP", SP_REGEN)
        self.advance_speed()

    def advance_speed(self):
        """The hidden speed counter. The faster of Clest and the enemy owns
        it; it grows by the speed gap each round, and at the owner's
        threshold they earn a free turn (self.extra). Extra over the
        threshold is kept. Equal speed: nothing. The Keeper never takes
        part. Thresholds: Clest 8, enemies 10 (a fighter with None never
        earns one)."""
        gap = self.clest.spd - self.enemy.spd
        if gap == 0:
            return
        owner = self.clest if gap > 0 else self.enemy
        self.speed_counter += abs(gap)
        need = owner.speed_threshold
        if need is not None and self.speed_counter >= need:
            self.speed_counter -= need
            self.extra = owner

    def announce_extra(self, who):
        """Say that a free turn is a speed bonus, and why it's free."""
        if who is self.clest:
            self.say(f"SPEED BONUS!\nClest moves again.\n"
                     f"{self.enemy.name} hasn't recovered.", "run", OURS)
        else:
            self.say(f"SPEED BONUS!\n{self.enemy.name} moves again.\n"
                     f"Clest hasn't recovered.", "alert", THEIRS)

    # ---- Clest
    def can_attack(self):
        return self.clest.now("SP") >= SEEKER_ATTACK_SP

    def seeker_defend(self):
        self.clest.change("SP", DEFEND_SP)
        self.defending = True
        self.say(f"Clest braces\n+{DEFEND_SP} SP", "defend", OURS)

    def seeker_attack(self):
        c = self.clest
        c.change("SP", -SEEKER_ATTACK_SP)
        if not self.hits(c, self.enemy):
            self.say("Clest misses!", "miss", OUR_MISS)
            return 0
        self.impact(self.enemy)
        dmg = self.damage(c, self.enemy, c.atk)
        self.say(f"Clest strikes!\n{self.enemy.name} -{dmg} HP",
                 "attack", OURS)
        return dmg

    def run_away(self):
        chance = RUN_BASE + (self.clest.spd - self.enemy.spd) * RUN_PER_SPEED
        chance = self.game.mods.apply("combat.run_chance", chance, self.ctx())
        if self.rng.random() < chance:
            self.say("Got away!", "run", OURS)
            self.result = "run"
            return True
        self.say("Can't run!\nThe way is blocked.", "run", OUR_MISS)
        return False

    # ---- Pine
    def cast(self, spell, target=None):
        s = SPELLS[spell]
        p = self.pine
        if p.now("MP") < s["mp"]:
            self.say(f"Pine is out\nof mana for {spell}.", "wait", QUIET)
            return
        p.change("MP", -s["mp"])
        if "regen" in s:
            self.regen += s["regen"]
            self.say(f"Pine: {spell}!\nClest Regen x{self.regen}",
                     [spell, "heal"], OURS)
        elif "heal" in s:
            target = target or self.clest
            got = self.heal(target, s["heal"], spell)
            self.say(f"Pine: {spell}!\n{target.name} +{got} HP",
                     [spell, "heal"], OURS)
        else:
            lo, hi = s["damage"]
            self.impact(self.enemy)
            dmg = self.damage(p, self.enemy, self.rng.randint(lo, hi),
                              kind="spell")
            self.say(f"Pine: {spell}!\n{self.enemy.name} -{dmg} HP",
                     [spell, "spell"], OURS)

    def use_item(self, item, target=None):
        target = target or self.clest
        if not self.game.bag.take(item):
            self.say(f"No {item}\nleft.", "wait", QUIET)
            return
        got = self.heal(target, BATTLE_ITEMS[item], item)
        self.say(f"Pine: {item}\n{target.name} +{got} HP",
                 [item.replace(" ", "_"), "item"], OURS)

    def keeper_ai(self):
        """PLACEHOLDER brain. Pine looks after Clest first."""
        c, p = self.clest, self.pine
        regen = SPELLS["Regenerate"]["mp"]
        if c.now("HP") < c.most("HP") * 0.25:
            for item in BATTLE_ITEMS:
                if self.game.bag.count(item):
                    return self.use_item(item, c)
        hurt = c.now("HP") < c.most("HP") * 0.9
        if p.now("MP") >= regen and self.regen < REGEN_CAP and \
                (self.regen == 0 or hurt) and self.rng.random() < 0.6:
            return self.cast("Regenerate")
        self.say(self.rng.choice([
            "Pine watches\nclosely.",
            "Pine cheers\nClest on.",
            "Pine keeps\nhis distance.",
        ]), "wait", QUIET)

    def keeper_turn(self):
        """Pine's turn: a queued order first. On Hold he does nothing else;
        otherwise his own AI decides."""
        if not self.pine.alive:
            return
        order, self.order = self.order, None
        if order is None:
            if self.hold:
                self.say("Pine holds.", "wait", QUIET)
                return
            return self.keeper_ai()
        kind, what = order
        if kind == "spell":
            self.cast(what)
        elif kind == "item":
            self.use_item(what)
        else:
            self.say("Pine waits.", "wait", QUIET)

    # ---- enemy
    def enemy_turn(self):
        e = self.enemy
        if e.now("SP") < ENEMY_ATTACK_SP:
            e.change("SP", ENEMY_REST_SP)
            self.say(f"{e.name} rests\n+{ENEMY_REST_SP} SP", "defend", THEIRS)
            return None
        e.change("SP", -ENEMY_ATTACK_SP)
        target = self.clest
        if self.pine.alive and self.rng.random() < 0.25:
            target = self.pine
        if not self.hits(e, target):
            self.say(f"{e.name}\nmisses {target.name}!", "miss", THEIR_MISS)
            return None
        self.impact(target)
        dmg = self.damage(e, target, e.atk)
        text = f"{e.name} hits!\n{target.name} -{dmg} HP"
        if target is self.clest and self.defending:
            self.clest.change("SP", -DEFEND_HIT_SP)
            text += f"\n-{DEFEND_HIT_SP} SP"
        self.say(text, "attack", THEIRS)
        return target

    # ---- results
    def roll_drops(self):
        got = {}
        for item, (chance, most) in self.enemy.drops.items():
            if self.rng.random() < chance:
                got[item] = self.rng.randint(1, most)
        # quests/skills can change drops (fn mods on a dict)
        return self.game.mods.apply("combat.drops", got,
                                    self.ctx(enemy=self.enemy.name))


# ---------------------------------------------------------------- screen

ATTACK, RUN, DEFEND = -10, -11, -12


class BattleScreen:
    """Draws a Battle inside the game screen's layout:
        Actions | big panel (enemy top right, Clest bottom left, log) | Info
                | Pine panel underneath                               |
    """

    def __init__(self, screen, game_screen, battle):
        self.scr = screen
        self.gs = game_screen
        self.b = battle
        self.log = icons.IconLog()
        battle.say = self.say
        battle.impact = self.impact
        battle.changed = self.changed
        self._next_at = 0.0
        self._talk = 0
        self._hit = None
        self._pending = []           # popups waiting for the next message
        self.popups = []             # [{who, text, fg, t0}]
        cols, rows = screen.size()
        geom = game_screen._cols(cols, rows)
        x, y, w, h = geom["party"]
        px, _, pw, _ = geom["patch"]
        mid_w = pw + px - x
        # portraits: full 16x16 (16 cols x 8 rows) when there's room,
        # otherwise half size (8 x 4)
        self.half = not (h >= 34 and mid_w >= 38)
        self.pr_w, self.pr_h = (8, 4) if self.half else (16, 8)
        pine_h = self.pr_h + 2
        self.big = tui.Panel(screen, x, y, mid_w, h - pine_h, title="Battle",
                             border="round", border_color="red")
        self.pine_box = tui.Panel(screen, x, y + h - pine_h, mid_w, pine_h,
                                  title="Pine", border="round",
                                  border_color="cyan")
        self.portraits = {
            # everyone is drawn facing right; the enemy stands on the right
            id(battle.enemy): icons.portrait([battle.enemy.name, "enemy"],
                                             self.half, flip=True),
            id(battle.clest): icons.portrait(["clest"], self.half),
            id(battle.pine): icons.portrait(["pine"], self.half),
        }
        self._bars()
        self.big.add_ticker(self._type_tick)
        self.big.add_ticker(self._pop_tick)
        self.pine_box.add_ticker(self._pop_tick)
        self.draw()

    LABEL_W = 11        # "HP 100/100 " - bars line up after it

    def _stack(self, panel, fighter, stats, row, x0, width, right, colors,
               step=2):
        """One row per stat, `step` rows apart: label + bar, inside the
        columns x0 .. x0+width. right=True pushes them to its right end."""
        out = {}
        bw = max(4, min(width - self.LABEL_W, 26))
        for stat in stats:
            if stat not in fighter.stats:
                continue
            if right:
                col = x0 + width - bw
                label_col = col - self.LABEL_W
            else:
                label_col, col = x0, x0 + self.LABEL_W
            bar = panel.bar(row, fighter.now(stat), fighter.most(stat),
                            fg=colors[stat], show_value=False, width=bw,
                            col=col)
            out[stat] = (row, max(0, label_col), bar)
            row += step
        return out, row

    @staticmethod
    def _rows_for(n, step):
        """Rows a name line plus n bars take."""
        return 1 + (1 + step * (n - 1) if n else 0)

    def _bars(self):
        b, p, q = self.b, self.big, self.pine_box
        colors = {"HP": "green", "SP": "yellow", "MP": "cyan"}
        enemy_colors = dict(colors, HP="red")
        pw, ph = self.pr_w, self.pr_h
        ne = sum(1 for s in ("HP", "SP", "MP") if s in b.enemy.stats)
        nc = sum(1 for s in ("HP", "SP") if s in b.clest.stats)
        # a blank row between bars if they still fit beside the portrait
        def step_for(n):
            return 2 if self._rows_for(n, 2) <= ph else 1
        es, cs = step_for(ne), step_for(nc)
        eh = max(ph, self._rows_for(ne, es))
        ch = max(ph, self._rows_for(nc, cs))
        # log in between, with a blank row on each side if there's room
        gap = 1 if p.ih - eh - ch - 2 >= 4 else 0
        self.enemy_h, self.clest_top = eh, p.ih - ch
        self.log_top = eh + gap
        self.log_rows = max(1, self.clest_top - gap - self.log_top)
        region = p.iw - pw - 1                      # columns beside a portrait
        # enemy: portrait top right, name and bars to its left
        self.enemy_pos = (p, 0, p.iw - pw)
        self.enemy_bars, _ = self._stack(p, b.enemy, ("HP", "SP", "MP"), 1,
                                         0, region - 2, True, enemy_colors,
                                         es)
        # Clest: portrait bottom left, name and bars to its right
        self.clest_row = self.clest_top
        self.clest_pos = (p, p.ih - ph, 0)
        self.clest_bars, _ = self._stack(p, b.clest, ("HP", "SP"),
                                         self.clest_top + 1, pw + 2,
                                         region - 1,
                                         False, colors, cs)
        # Pine: portrait on the left of his panel
        self.pine_pos = (q, 0, 0)
        self.pine_bars, _ = self._stack(q, b.pine, ("HP", "MP"), 1, pw + 2,
                                        q.iw - pw - 2, False, colors,
                                        step_for(2))

    # ---- portraits and damage numbers
    def _pos(self, who):
        return {id(self.b.enemy): self.enemy_pos,
                id(self.b.clest): self.clest_pos,
                id(self.b.pine): self.pine_pos}[id(who)]

    def _draw_portraits(self, panel=None):
        for who in (self.b.enemy, self.b.clest, self.b.pine):
            p, row, col = self._pos(who)
            if panel is not None and p is not panel:
                continue
            cells = self.portraits[id(who)]
            if cells:
                # wipe the area first: transparent pixels draw nothing, so
                # an old damage number would stay stuck behind them
                for r in range(len(cells)):
                    p.write(row + r, " " * len(cells[r]), col=col)
                p.blit(p.ix + col, p.ix + row, cells,
                       clip=(p.ix, p.ix, p.ix + p.iw, p.ix + p.ih))
            # a line between the picture and the bars
            line_col = col - 1 if col > 0 else col + self.pr_w
            for r in range(self.pr_h):
                p.write(row + r, "│", fg="gray", col=line_col)

    POP_TIME = 0.9      # how long a number stays up

    def changed(self, who, amount):
        """Battle hook: HP went up or down. Shown with the next message."""
        if not DAMAGE_NUMBERS:
            return
        text, fg = (f"+{amount}", "green") if amount > 0 else \
            (str(amount), "white")
        self._pending.append({"who": who, "text": text, "fg": fg})

    def _start_pops(self):
        now = time.monotonic()
        for pop in self._pending:
            pop["t0"] = now
            self.popups = [q for q in self.popups if q["who"] is not pop["who"]]
            self.popups.append(pop)
        self._pending = []
        self._draw_pops(now)

    def _draw_pops(self, now):
        """Numbers over the portraits, rising one row as they fade."""
        live = [q for q in self.popups if now - q["t0"] < self.POP_TIME]
        gone = len(live) != len(self.popups)
        self.popups = live
        for panel in (self.big, self.pine_box):
            self._draw_portraits(panel)
        for q in live:
            p, row, col = self._pos(q["who"])
            k = (now - q["t0"]) / self.POP_TIME
            r = row + self.pr_h // 2 - (1 if k > 0.35 else 0)
            c = col + max(0, (self.pr_w - len(q["text"])) // 2)
            p.write(r, q["text"], fg=q["fg"], bold=True, col=c)
        return bool(live) or gone

    def _pop_tick(self, now):
        if not self.popups:
            return False
        return self._draw_pops(now)

    def impact(self, target):
        """A beat before a hit. The hit itself (sound, shake, bars dropping)
        lands together with the start of the next message."""
        self.scr.render()
        time.sleep(HIT_DELAY)
        self._hit = target

    def _land_hit(self):
        target, self._hit = self._hit, None
        if target is None:
            return
        tui.sfx("hit")
        (self.pine_box if target is self.b.pine else self.big).shake()

    @property
    def typing(self):
        return self.log.shown is not None and \
            self.log.shown < self.log.fresh_total

    def _type_tick(self, now):
        if not self.typing or now < self._next_at:
            return False
        while self.typing and now >= self._next_at:
            self.log.shown += 1
            self._next_at += 1 / TYPE_SPEED
            self._talk += 1
            if self._talk % 2:
                tui.sfx("talk")
        self._draw_log()
        return True

    def _draw_log(self):
        p = self.big
        self.log.draw(p, self.log_top, self.log_rows)
        if not self.typing:
            # finished: a little marker says "press a key"
            p.write(self.log_top + self.log_rows - 1, "›", fg="yellow",
                    col=p.iw - 2, bold=True)

    def say(self, text, icon="wait", color=QUIET):
        """Type a log entry out. A key while typing finishes it; a key
        after that moves on."""
        with self.scr.lock:
            self.log.add(text, icon, color)
            self.log.shown = 0
            self._next_at = time.monotonic()
            self.draw()          # bars drop now...
            self._start_pops()   # ...the numbers pop...
            self._land_hit()     # ...with the sound and shake, as typing starts
        while True:
            self.scr.render()
            key = tui.read_key()
            if key == "resize":
                continue
            with self.scr.lock:
                if self.typing:
                    self.log.shown = None
                    self._draw_log()
                    continue
            break

    def _labels(self, panel, fighter, bars):
        for stat, (row, col, bar) in bars.items():
            panel.write(row, " " * panel.iw)
            text = f"{stat} {fighter.now(stat)}/{fighter.most(stat)}"
            panel.write(row, text[:self.LABEL_W - 1].ljust(self.LABEL_W - 1),
                        fg="gray", col=col)
            bar.set(fighter.now(stat))
            bar.draw()

    def draw(self):
        b, p = self.b, self.big
        with self.scr.lock:
            e = b.enemy
            pw = self.pr_w
            name = f"{e.name}  Lv {e.level}"
            p.write(0, " " * (p.iw - pw))
            p.write(0, name, fg="red", bold=True,
                    col=max(0, p.iw - pw - 2 - len(name)))
            self._labels(p, e, self.enemy_bars)
            # log in the middle
            self._draw_log()
            # Clest
            p.write(self.clest_row, " " * p.iw)
            p.write(self.clest_row, "Clest", fg="yellow", bold=True,
                    col=pw + 2)
            if b.regen:
                p.write(self.clest_row, f"Regen x{b.regen}", fg="green",
                        col=pw + 9)
            self._labels(p, b.clest, self.clest_bars)
            # Pine
            q, pn = self.pine_box, b.pine
            mode = "on hold" if b.hold else "acting on his own"
            if b.order:
                mode = f"will {b.order[0]}: {b.order[1]}"
            if not pn.alive:
                mode = "down"
            q.write(0, " " * q.iw)
            q.write(0, mode, fg="gray", col=pw + 2)
            self._labels(q, pn, self.pine_bars)
            self._draw_pops(time.monotonic())

    def close(self):
        self.big.close()
        self.pine_box.close()
        self.scr.render()

    # ---- menus
    def command_menu(self):
        b = self.b

        def toggle():
            b.hold = not b.hold
            self.say("Pine will wait\nfor orders." if b.hold
                     else "Pine acts on\nhis own again.", "wait", QUIET)
            return -1

        def spell_menu():
            def pick(name):
                def run():
                    b.order = ("spell", name)
                    self.say(f"Pine will cast\n{name}.", "wait", QUIET)
                    return -1
                return run
            tui.Menu(self.scr, 6, 9, 20, len(SPELLS) + 3, title="Spell",
                     layout=self.gs.popup_layout(6, 9, 20, len(SPELLS) + 3),
                     border_color="cyan", desc_panel=self.gs.info,
                     options=[tui.Option(f"{n}  {s['mp']} MP", pick(n),
                                         desc=s["desc"],
                                         enabled=b.pine.now("MP") >= s["mp"])
                              for n, s in SPELLS.items()] +
                     [tui.Option("Back", lambda: -1, desc="Never mind.")]).run()
            return -1 if b.order else None

        def item_menu():
            usable = [i for i in BATTLE_ITEMS if self.game_bag.count(i)]

            def pick(name):
                def run():
                    b.order = ("item", name)
                    self.say(f"Pine will use\n{name}.", "wait", QUIET)
                    return -1
                return run
            opts = [tui.Option(f"{i} x{self.game_bag.count(i)}", pick(i),
                               desc=f"Restores {BATTLE_ITEMS[i]} HP to Clest.")
                    for i in usable] or [tui.Option("(nothing usable)",
                                                    desc="No food or potions.",
                                                    enabled=False)]
            tui.Menu(self.scr, 6, 9, 24, len(opts) + 3, title="Item",
                     layout=self.gs.popup_layout(6, 9, 24, len(opts) + 3),
                     border_color="cyan", desc_panel=self.gs.info,
                     options=opts + [tui.Option("Back", lambda: -1,
                                                desc="Never mind.")]).run()
            return -1 if b.order else None

        tui.Menu(self.scr, 4, 8, 22, 6, title="Command Pine",
                 layout=self.gs.popup_layout(4, 8, 22, 6),
                 border_color="cyan", desc_panel=self.gs.info, options=[
                     tui.Option("Let Pine act" if b.hold else "Hold", toggle,
                                desc="Pine stops acting on his own. He only "
                                     "does what you Command." if not b.hold else
                                     "Pine goes back to deciding for himself."),
                     tui.Option("Spell", spell_menu,
                                desc="Tell Pine which spell to cast next."),
                     tui.Option("Item", item_menu,
                                desc="Tell Pine to use an item next."),
                     tui.Option("Back", lambda: -1, desc="Never mind."),
                 ]).run()
        self.draw()

    @property
    def game_bag(self):
        return self.b.game.bag

    def seeker_menu(self):
        b = self.b
        cost = SEEKER_ATTACK_SP
        def attack():
            if not b.can_attack():
                tui.sfx("error")
                self.say(f"Too winded!\nNeeds {cost} SP.", "wait", QUIET)
                return None
            return ATTACK

        opts = [
            tui.Option("Attack", attack, desc=f"Strike. Uses {cost} SP.",
                       details=f"Not possible under {cost} SP."),
            tui.Option("Defend", lambda: DEFEND,
                       desc=f"Brace and catch your breath. +{DEFEND_SP} SP.",
                       details=f"If the enemy hits her this round, she "
                               f"loses {DEFEND_HIT_SP} of it again."),
            tui.Option("Skill", desc="No skills yet.", enabled=False),
            tui.Option("Run", lambda: RUN, desc="Try to get away.",
                       details="Easier if Clest is faster than the enemy."),
            tui.Separator(),
            tui.Option("Command", lambda: self.command_menu(),
                       desc="Give Pine an order.",
                       details="Doesn't use Clest's turn."),
        ]
        screen = self

        class _TurnMenu(tui.Menu):
            def handle_key(self, k):
                if k == "f6":                     # stats side by side
                    screen.stats_panel()
                    return True
                return False

        menu = _TurnMenu(self.scr, 2, 3, self.gs.ACT_W, len(opts) + 2, opts,
                         title="Clest", border="round", border_color="yellow",
                         layout=self.gs.action_layout(len(opts)),
                         desc_panel=self.gs.info, escape_returns=None)
        return menu.run()

    def stats_panel(self):
        """F6: Clest's stats and the enemy's side by side. (The hidden
        speed counter stays hidden.) Any key closes it."""
        b = self.b
        c, e = b.clest, b.enemy
        pct = lambda ch: f"{round(ch * 100)}%"
        num = lambda v: f"{v:g}" if isinstance(v, float) else str(v)
        rows = [
            ("Level", num(c.level), num(e.level)),
            ("HP", f"{c.now('HP')}/{c.most('HP')}",
             f"{e.now('HP')}/{e.most('HP')}"),
            ("SP", f"{c.now('SP')}/{c.most('SP')}",
             f"{e.now('SP')}/{e.most('SP')}"),
            ("Weapon", c.weapon.name, "-"),
            ("Attack", num(c.atk), num(e.atk)),
            ("Speed", num(round(c.spd, 2)), num(round(e.spd, 2))),
            ("Evasion", num(c.evasion), num(e.evasion)),
            ("Hit chance", pct(b.hit_chance(c, e)), pct(b.hit_chance(e, c))),
        ]
        w, h = 54, len(rows) + 6
        col_a, col_b = 20, 36                      # where each column starts
        panel = tui.Panel(self.scr, 0, 0, w, h, title="Stats",
                          border="round", border_color="yellow",
                          layout=lambda cols, rws: (max(0, (cols - w) // 2),
                                                    max(0, (rws - h) // 2),
                                                    w, h))
        try:
            panel.clear_content()
            panel.write(0, c.name, fg="green", bold=True, col=col_a)
            panel.write(0, e.name[:16], fg="red", bold=True, col=col_b)
            for i, (label, mine, theirs) in enumerate(rows):
                panel.write(2 + i, label, fg="gray", col=1)
                panel.write(2 + i, mine, col=col_a)
                panel.write(2 + i, theirs, col=col_b)
            panel.write(panel.ih - 1, "any key: close", fg="gray", col=1)
            self.scr.render()
            tui.read_key()
        finally:
            panel.close()
            self.scr.invalidate()
            self.draw()

    # ---- the loop
    def run(self):
        b = self.b
        self.say(f"{b.enemy.name}\nblocks the way!", "alert", THEIRS)
        while b.result is None:
            for f in b.order_of_turns():
                if b.result or not f.alive:
                    continue
                if f is b.clest:
                    choice = self.seeker_menu()
                    if choice == RUN:
                        if b.run_away():
                            break
                    elif choice == DEFEND:
                        b.seeker_defend()
                    else:
                        b.seeker_attack()
                elif f is b.pine:
                    b.keeper_turn()
                else:
                    b.enemy_turn()
                self.draw()
                if not b.enemy.alive:
                    tui.sfx("victory")
                    self.say(f"{b.enemy.name}\ndefeated!", "win", OURS)
                    b.result = "win"
                elif not b.clest.alive:
                    self.say("Clest collapses.", "lose", THEIRS)
                    b.result = "lose"
            b.end_round()
            self.draw()
            while b.extra and b.result is None:      # a free turn
                who, b.extra = b.extra, None
                b.announce_extra(who)
                tui.sfx("speed" if who is b.clest else "speed_foe")
                if who is b.clest:
                    choice = self.seeker_menu()
                    if choice == RUN:
                        b.run_away()
                    elif choice == DEFEND:
                        b.seeker_defend()
                    else:
                        b.seeker_attack()
                else:
                    b.enemy_turn()
                self.draw()
                if not b.enemy.alive:
                    tui.sfx("victory")
                    self.say(f"{b.enemy.name}\ndefeated!", "win", OURS)
                    b.result = "win"
                elif not b.clest.alive:
                    self.say("Clest collapses.", "lose", THEIRS)
                    b.result = "lose"
        time.sleep(0.4)
        return b.result
