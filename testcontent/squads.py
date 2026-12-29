"""
squads.py - [TEST] fights against up to 3 enemies (owner, 2026-12-19:
"revamp the fights. it must be able to accommodate up to 3 enemies").

How the old one-enemy code keeps working
----------------------------------------
Battle keeps a list, `enemies`, and `b.enemy` becomes "the enemy this
moment is about":
    - on an enemy's turn: that enemy (its skills, intents, burst cap...)
    - on Clest's or Pine's turn: Clest's target (chosen in the menu)
    - between turns: the target, or the first one still standing
So every skill, status, oil and spell that says `b.enemy` hits the right
one without being rewritten.

Two enemies of the same kind get "A"/"B"/"C" names (Name). A Name still
equals its kind for lookups (ENEMIES, families, banes, "Old Bramblehide"
checks) but two Names never equal each other, so a status on Bark Sprite
A doesn't touch Bark Sprite B.

Encounters (DRAFT numbers, balance later): PACK_CHANCE per area band
gives the leader 1-2 companions from the same patch. Starred bosses,
minibosses and humans always fight alone. Pack members are a bit weaker
(PACK_SCALE) so three of them aren't three full fights.
"""

import time

import combat
import tui

_orig = {}
MAX_ENEMIES = 3

# area band (its lowest level) -> (chance of 2, chance of 3)   DRAFT
# Step B (owner, "make the area stops truly harder"): more packs.
PACK_CHANCE = ((2, (0.25, 0.05)), (4, (0.35, 0.10)), (6, (0.40, 0.20)))
# pack size -> (HP x, ATK x) for every member                    DRAFT
PACK_SCALE = {2: (0.8, 0.9), 3: (0.7, 0.85)}          # the Looming Forest band
PACK_SCALE_HIGH = {2: (0.9, 0.95), 3: (0.8, 0.90)}     # bands of level 4 and up
HIGH_BAND = 4

# Bosses that never fight alone: boss -> the ones at its side (same level).
ADDS = {"Bandit Chief": ["Bandit", "Bandit"]}         # "his men" (east road)
ADD_SCALE = (0.35, 0.4)     # HP x, ATK x: his men are weaker than he is   DRAFT

# Every starred boss gets angrier once: at PHASE_AT of its HP it hits
# harder and moves faster for the rest of the fight.                DRAFT
PHASE_AT = 0.5
PHASE_ATK = 1.18
PHASE_SPD = 12
SUFFIX = "ABC"


# ================================================================ names
class Name(str):
    """'Bark Sprite B': equals 'Bark Sprite' (its kind) for lookups, but
    never another Name."""

    def __new__(cls, kind, suffix):
        s = super().__new__(cls, f"{kind} {suffix}")
        s.kind = str(kind)
        return s

    def __eq__(self, other):
        if isinstance(other, Name):
            return str.__eq__(self, other)
        return str.__eq__(self, other) or other == self.kind

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self.kind)


def kind(fighter):
    """The enemy's real name (no A/B/C)."""
    return getattr(fighter.name, "kind", fighter.name)


def _name_duplicates(enemies):
    seen = {}
    for e in enemies:
        seen.setdefault(kind(e), []).append(e)
    for group in seen.values():
        if len(group) > 1:
            for i, e in enumerate(group):
                e.name = Name(kind(e), SUFFIX[i])


# ================================================================ battle
_TARGET = object()      # focus while Clest/Pine act: whatever's targeted


def _get_enemy(self):
    d = self.__dict__
    f = d.get("_focus")
    t = d.get("target")
    if f is _TARGET:
        return t
    if f is not None:
        return f
    if t is not None and t.alive:
        return t
    alive = [e for e in d.get("enemies", ()) if e.alive]
    return alive[0] if alive else t


def _set_enemy(self, value):
    group = list(value) if isinstance(value, (list, tuple)) else [value]
    boss = next((e for e in group if big_boss(kind(e))), None)
    if boss is not None:
        group = [boss]
    self.__dict__["enemies"] = group[:MAX_ENEMIES]
    self.__dict__["target"] = group[0]
    self.__dict__["_focus"] = None
    _name_duplicates(self.enemies)


def _get_foe(self):
    e = self.enemy
    return getattr(e, "_foe_state", None) if e is not None else None


def _set_foe(self, state):
    self.enemy._foe_state = state


class focus:
    """with focus(b, enemy): b.enemy is that enemy inside."""

    def __init__(self, b, who):
        self.b, self.who = b, who

    def __enter__(self):
        self.prev = self.b.__dict__.get("_focus")
        self.b.__dict__["_focus"] = self.who
        return self.who

    def __exit__(self, *exc):
        self.b.__dict__["_focus"] = self.prev


def alive_enemies(b):
    return [e for e in b.enemies if e.alive]


def retarget(b):
    """The target fell: aim at the first one still standing."""
    t = b.__dict__.get("target")
    if t is None or not t.alive:
        alive = alive_enemies(b)
        if alive:
            b.__dict__["target"] = alive[0]


def cycle_target(b, step):
    alive = alive_enemies(b)
    if len(alive) < 2:
        return False
    i = alive.index(b.target) if b.target in alive else 0
    b.__dict__["target"] = alive[(i + step) % len(alive)]
    return True


def play_turn(self, fighter, choose=None):
    if any(fighter is e for e in self.enemies):
        who = fighter
    else:
        retarget(self)
        who = getattr(self, "_resolution_target", None) or _TARGET
    try:
        with focus(self, who):
            if getattr(fighter, "constriction_pending", False):
                from enemies.skills import tick_constriction
                from testcontent.feel import plan
                self.acting, self.cast_this_turn = fighter, None
                try:
                    tick_constriction(self)
                finally:
                    self.end_turn(fighter)
                plan(self)
                return None
            result = _orig["play_turn"](self, fighter, choose)
            # The base loop only propagates Clest's escape return value.
            return "ran" if self.result == "run" else result
    finally:
        retarget(self)
        _pine_fell(self)
        if self.result is None:
            _phase(self)


def order_of_turns(self):
    fighters = [self.clest, self.pine] + list(self.enemies)
    return sorted((f for f in fighters if f.alive),
                  key=lambda f: f.spd, reverse=True)


def _starred(e):
    return bool(combat.ENEMIES.get(kind(e), {}).get("starred"))


def end_round(self):
    alive = alive_enemies(self)
    lead = next((e for e in alive if _starred(e)), None) or self.enemy
    with focus(self, lead):
        r = _orig["end_round"](self)
    for e in alive:                      # the base round only refills one
        if e is not lead and e.alive:
            e.change("SP", combat.SP_REGEN)
    _pine_round(self)
    return r


def advance_speed(self):
    if getattr(self, "fx", None) is not None:
        self.fx.speed_ahead = False      # what the window's bar showed early is real now
    alive = alive_enemies(self)
    if not alive:
        return None
    with focus(self, max(alive, key=lambda e: e.spd)):
        _orig["advance_speed"](self)
        if getattr(self.extra, "constriction_pending", False):
            self.extra = None


def announce_extra(self, who):
    fx = getattr(self, "fx", None)
    if getattr(fx, "speed_popup", None):
        return fx.speed_popup(who)
    if any(who is e for e in self.enemies):
        with focus(self, who):
            return _orig["announce_extra"](self, who)
    return _orig["announce_extra"](self, who)


def thorn_action(self):
    thorny = next((e for e in alive_enemies(self)
                   if getattr(e, "skill", None) == "Thorny Battlefield"), None)
    if thorny is None:
        return self.clest.alive
    with focus(self, thorny):
        return _orig["thorn_action"](self)


def run_away(self):
    alive = alive_enemies(self)
    with focus(self, max(alive, key=lambda e: e.spd) if alive else self.enemy):
        return _orig["run_away"](self)


def pair_keeper(name):
    return combat.ENEMIES.get(name, {}).get("pair_keeper")


def victory_targets(b):
    """A Pair fights until its Seeker falls, regardless of current focus."""
    if len(b.enemies) == 2:
        for seeker, partner in (b.enemies, b.enemies[::-1]):
            if pair_keeper(kind(seeker)) == kind(partner):
                return [seeker]
    return b.enemies


def defeated_enemies(b):
    targets = victory_targets(b)
    return [e for e in b.enemies if e in targets or not e.alive]


def roll_each(self):
    """[(kind, drops)] for every enemy, each rolled on its own."""
    out = []
    for e in defeated_enemies(self):
        real = e.name
        e.name = kind(e)
        try:
            with focus(self, e):
                out.append((e.name, _orig["roll_drops"](self)))
        finally:
            e.name = real
    return out


class BattleLoot(dict):
    """The battlefield and post-fight flow share one receipt."""
    credited = False


def roll_drops(self):
    """All enemies' drops together. Each one's own roll is kept in
    self.rolled so the win can credit every kill (quests, stars)."""
    self.rolled = roll_each(self)
    got = BattleLoot()
    for _name, drops in self.rolled:
        for item, n in drops.items():
            got[item] = got.get(item, 0) + n
    self.merged = got
    return got


# ================================================================ packs
def pack_sizes(levels):
    """(chance of 2, chance of 3) for an area band, or (0, 0)."""
    if not levels:
        return 0.0, 0.0
    out = (0.0, 0.0)
    for lo, chances in PACK_CHANCE:
        if levels[0] >= lo:
            out = chances
    return out


def big_boss(name):
    return bool(combat.ENEMIES.get(name, {}).get("boss_portrait"))


def solo_only(name):
    import humans
    e = combat.ENEMIES.get(name, {})
    return bool(big_boss(name) or e.get("starred") or e.get("skill") or humans.is_human(name))


def pick_pack(game, leader, levels, pool=None):
    """Names to fight: the leader, plus 0-2 companions from `pool`
    (default: this patch's ordinary enemies)."""
    if big_boss(leader):
        return [leader]
    keeper = pair_keeper(leader)
    if keeper:
        return [leader, keeper]
    if leader in ADDS:
        return [leader] + list(ADDS[leader])[:MAX_ENEMIES - 1]
    if solo_only(leader):
        return [leader]
    if pool is None:
        try:
            pool = list(game.world.here.enemies)
        except AttributeError:
            pool = []
    pool = [n for n in pool if n in combat.ENEMIES and not solo_only(n)] or [leader]
    two, three = pack_sizes(levels)
    roll = game.rng.random()
    size = 3 if roll < three else 2 if roll < three + two else 1
    return [leader] + [game.rng.choice(pool) for _ in range(size - 1)]


def _scale(e, hp_x, atk_x):
    hp = e.stats["HP"]
    hp[0] = hp[1] = max(1, round(hp[1] * hp_x))
    e.atk = max(1, round(e.atk * atk_x))


def make_pack(game, names, levels):
    boss = next((name for name in names if big_boss(name)), None)
    if boss:
        return [combat.make_enemy(boss, game.rng, levels)]
    lead = combat.make_enemy(names[0], game.rng, levels)
    if names[0] in ADDS:              # a boss and its men, at its level, unscaled boss
        adds = [combat.make_enemy(n, game.rng, (lead.level, lead.level)) for n in names[1:]]
        for e in adds:
            _scale(e, *ADD_SCALE)
        return [lead] + adds
    group = [lead] + [combat.make_enemy(n, game.rng, levels) for n in names[1:]]
    dealt = _pending.get("dealt")
    if dealt:
        group = [combat.make_enemy(n, game.rng, (level, level)) for n, level in dealt]
    if len(group) > 1:
        table = PACK_SCALE_HIGH if levels and levels[0] >= HIGH_BAND else PACK_SCALE
        hp_x, atk_x = table.get(len(group), (1.0, 1.0))
        for e in group:
            _scale(e, hp_x, atk_x)
    return group


def _phase(b):
    """A starred boss under PHASE_AT of its HP: harder and faster, once."""
    for e in b.enemies:
        if e.alive and _starred(e) and not getattr(e, "phased", False) and \
                e.now("HP") <= e.most("HP") * PHASE_AT:
            e.phased = True
            e.atk = round(e.atk * PHASE_ATK)
            e.spd += PHASE_SPD
            fx = getattr(b, "fx", None)
            if fx is not None:
                tui.sfx("crit")
                fx.banner(f"{str(e.name).upper()} IS FURIOUS", "red", blinks=2)
            b.say(f"{e.name} is furious!\nATK and SPD up.", "alert", combat.THEIRS)


# ================================================================ PINE
# Owner, 2026-12-19: Pine has HP again, the player controls him fully, and
# his buffs can go on himself.
#   - Pine at 0 HP is knocked out, not a defeat (only Clest falling loses).
#     He gets up after PINE_GETS_UP rounds at PINE_UP_HP of his HP, or at
#     once if Clest spends her turn on Help Pine. A fight that ends while
#     he's down leaves him at PINE_UP_HP.
#   - Each enemy picks who it's going for when it picks its next move
#     (shown: "Next: Dive -> Pine"). PINE_SHARE of attacks go at him;
#     PINE_HUNTERS go for him more. Skills that don't strike stay on Clest.
#   - On his turn the player picks: Spell, Inventory, Wait or Run. Healing and buff
#     spells and items ask who: Clest or Pine (his own Ward and Regen).
#     Attacks and debuffs go at Clest's target. (Bots keep his old AI.)
PINE_GETS_UP = 3            # DRAFT: rounds knocked out
PINE_UP_HP = 0.25           # DRAFT
PINE_SHARE = 0.25           # ordinary enemies favor the frontliner
PINE_HUNTER_SHARE = 0.5     # DRAFT
PINE_HUNTERS = {"Crag Hawk", "Thicket Lurker", "Windworn Roc", "Glade Wisp",
                "Thistle Bee", "Dust Sprite"}          # DRAFT: fast, flanking kinds
HELP = -14                   # Clest's menu choice: Help Pine
ALLY_SPELLS = {"Ward", "Regenerate", "Mend", "Soothe", "Tidecall", "Haste", "Renew"}
ALLY_EFFECTS = {"heal", "cleanse", "sp", "ward", "regen", "evade"}
FOE_EFFECTS = {"bomb", "bleed", "blunt", "dazzle", "slow"}


def strikes(key):
    from testcontent import enemies as E
    if key in ("attack", None):
        return key == "attack"
    skill = E.SKILLS.get(key)
    if skill is None:
        return False
    names = set(getattr(skill.do, "__code__", None).co_names) \
        if hasattr(skill.do, "__code__") else set()
    return bool(names & {"strike", "_multi", "_clamp"})


def aim(b, e):
    """Pick who e's next move goes at; kept on e.intent_target."""
    key = getattr(e, "intent", None)
    target = b.clest
    if b.pine.alive and strikes(key):
        share = PINE_HUNTER_SHARE if kind(e) in PINE_HUNTERS else PINE_SHARE
        if b.rng.random() < share:
            target = b.pine
    e.intent_target = target


def _aimed(b):
    t = getattr(b.enemy, "intent_target", None)
    return t if t is not None else b.clest


def base_enemy_turn(self):
    """combat.Battle.enemy_turn's ordinary attack, at the aimed target."""
    e = self.enemy
    if getattr(e, "intent", None) == "rest" or e.now("SP") < combat.ENEMY_ATTACK_SP:
        e.change("SP", combat.ENEMY_REST_SP)
        self.say(f"{e.name} rests\n+{combat.ENEMY_REST_SP} SP", "defend", combat.THEIRS)
        return None
    e.change("SP", -combat.ENEMY_ATTACK_SP)
    target = _aimed(self)
    if not target.alive or not self.hits(e, target):
        self.say(f"{e.name}\nmisses {target.name}!", "miss", combat.THEIR_MISS)
        self.statuses.after_enemy_attack(target, landed=False)
        return None
    self.impact(target)
    dmg = self.damage(e, target, e.atk)
    defended = target is self.clest and self.defending
    self.report_incoming_hit(target, dmg, f"{e.name} hits!", defended)
    self.statuses.after_enemy_attack(target, landed=True)
    return target


def _strike(orig):
    def strike(b, skill, mult=1.0, pierce=False, sure=False, target=None, acc=1.0):
        target = target or _aimed(b)
        if not target.alive:
            b.say(f"{skill.name}!\n{b.enemy.name} misses {target.name}!", "miss", combat.THEIR_MISS)
            return None
        return orig(b, skill, mult, pierce, sure, target, acc)
    return strike


class as_pine:
    """Inside: Clest's slots (b.clest, Ward, Regen) are Pine's, so any
    spell or item made for Clest lands on Pine. Log lines say Pine."""

    def __init__(self, b):
        self.b = b

    def __enter__(self):
        b, d = self.b, self.b.__dict__
        self.saved = self._slots()
        say, changed, impact = b.say, b.changed, b.impact
        d["clest"] = b.pine
        b.ward, b.regen, b.defending = b.pine_ward, b.pine_regen, False
        b.say = self._as_drawn(lambda text, *a, **k: say(
            str(text).replace("Clest", "Pine"), *a, **k))
        b.changed, b.impact = self._as_drawn(changed), self._as_drawn(impact)
        return b

    def _slots(self):
        b = self.b
        return (b.__dict__["clest"], b.ward, b.regen, b.defending, b.say, b.changed, b.impact)

    def _put(self, slots):
        b = self.b
        (b.__dict__["clest"], b.ward, b.regen, b.defending,
         b.say, b.changed, b.impact) = slots

    def _as_drawn(self, hook):
        """A screen hook may draw. Effects use the recipient's slots, but the
        screen needs the real Seeker and both characters' current barriers
        and regeneration: they are back in place while the hook runs."""
        def run(*args, **kwargs):
            b, recipient = self.b, self._slots()
            b.pine_ward, b.pine_regen = b.ward, b.regen
            self._put(self.saved)
            try:
                return hook(*args, **kwargs)
            finally:
                self._put(recipient)
        return run

    def __exit__(self, *exc):
        b = self.b
        b.pine_ward, b.pine_regen = b.ward, b.regen
        self._put(self.saved)


def cast_on(b, spell, who=None):
    if who is b.pine and spell in ALLY_SPELLS:
        with as_pine(b):
            return b.cast(spell)
    return b.cast(spell)


def item_effect(item):
    from testcontent import items as I
    return (I.BATTLE_EFFECTS.get(item) or (None, None, {}))[2]


def item_for_ally(item):
    e = item_effect(item)
    return bool(set(e) & ALLY_EFFECTS) and not set(e) & FOE_EFFECTS


def item_on(b, item, who=None):
    if item == "Resin Stake":
        from quests import mire
        return mire.use_stake(b)
    if who is b.pine and item_for_ally(item):
        with as_pine(b):
            return b.use_item(item, b.pine)
    return b.use_item(item, who if who is not None else b.clest)


def keeper_turn(self):
    act = getattr(self, "_pine_declaration", None)
    self._pine_declaration = None
    if act is None:
        # Legacy headless callers may explicitly queue an order. No AI fallback.
        order, self.order = self.order, None
        act = (*order, None) if order else ("wait",)
    if not self.pine.alive:
        return
    if act[0] == "spell" and act[1] not in self.pine.equipped_spells():
        self.say("That spell is not equipped.", "wait", combat.QUIET)
        return
    if len(act) > 2 and act[2] is not None and not act[2].alive:
        if act[0] == "spell":
            from .turnflow import spell_cost
            self.pine.change("MP", -spell_cost(self, act[1]))
        elif act[0] == "item":
            self.game.bag.take(act[1])
        self.say(f"Pine misses!\n{act[2].name} is down.", "miss", combat.OUR_MISS)
        return
    if act[0] == "run":
        return self.run_away()
    if act[0] == "spell":
        return cast_on(self, act[1], act[2])
    if act[0] == "item":
        return item_on(self, act[1], act[2])
    self.say("Pine waits.", "wait", combat.QUIET)


def damage(self, attacker, defender, base, kind="attack", crit=False, pierce=False):
    if defender is self.pine and getattr(self, "pine_ward", 0):
        with as_pine(self):
            return _orig["damage"](self, attacker, defender, base, kind, crit, pierce)
    return _orig["damage"](self, attacker, defender, base, kind, crit, pierce)


def clest_act(self, choice):
    if choice == HELP:
        if self.pine.alive:
            self.say("Pine is already up.", "wait", combat.QUIET)
            return None
        pine_gets_up(self, "Clest pulls Pine\nback to his feet!")
        return None
    return _orig["clest_act"](self, choice)


def pine_gets_up(b, text="Pine gets\nback up!"):
    hp = b.pine.stats["HP"]
    hp[0] = max(1, round(hp[1] * PINE_UP_HP))
    b.pine_down = 0
    b.changed(b.pine, hp[0])
    b.say(text + f"\nPine {hp[0]}/{hp[1]} HP", "heal", combat.OURS)


def _pine_round(b):
    """End of round: Pine's own Regen, and getting back up."""
    p = b.pine
    if "HP" not in p.stats or b.result is not None:
        return
    if not p.alive:
        b.pine_down = getattr(b, "pine_down", 0) + 1
        if b.pine_down >= PINE_GETS_UP:
            pine_gets_up(b)
        return
    if b.pine_regen and p.now("HP") < p.most("HP"):
        got = b.heal(p, b.pine_regen * combat.REGEN_PER_STACK, "Regen")
        if got:
            b.say(f"Regen\nPine +{got} HP", ["regen", "heal"], combat.OURS)


def _pine_fell(b):
    if "HP" in b.pine.stats and not b.pine.alive and not getattr(b, "_pine_was_down", False):
        b._pine_was_down = True
        b.pine_down = 0
        b.pine_ward = b.pine_regen = 0
        b.say(f"Pine is knocked out!\nHe'll be back up in {PINE_GETS_UP} rounds.",
              "alert", combat.THEIRS)
    elif b.pine.alive:
        b._pine_was_down = False


def finish(self):
    r = _orig["finish"](self)
    p = self.pine
    if "HP" in p.stats and not p.alive and self.result != "lose":
        p.stats["HP"][0] = max(1, round(p.most("HP") * PINE_UP_HP))
    return r



# ================================================================ screen
class SquadScreen(combat.BattleScreen):
    """BattleScreen for 1-3 enemies. One enemy looks exactly as before;
    two or three stand in columns across the top, each with a small
    portrait, its bars, its next move and its statuses. The target has
    a marker; left/right in Clest's menu changes it."""

    @property
    def multi(self):
        return len(self.b.enemies) > 1

    def __init__(self, screen, game_screen, battle):
        self._enemy_cells = {}
        super().__init__(screen, game_screen, battle)
        self._announced = set()
        if self.multi:
            self.draw()

    # ---- layout
    def _bars(self):
        super()._bars()                    # Clest, Pine, and the 1-enemy layout
        b, p = self.b, self.big
        if not self.multi:
            return
        import icons
        n = len(b.enemies)
        cw = p.iw // n
        nstats = max(sum(1 for s in ("HP", "SP", "MP") if s in e.stats) for e in b.enemies)
        # small screens: no pictures, so the log keeps a few rows
        self.compact = cw - 1 < 14 or self.clest_top - (6 + nstats + 1) < 4
        self.top = 1 if self.compact else 6       # first bar row
        self.cols = []
        for i, e in enumerate(b.enemies):
            x0 = i * cw
            self._enemy_cells[id(e)] = None if self.compact else \
                icons.portrait([kind(e), "enemy"], True, flip=True)
            stats = [s for s in ("HP", "SP", "MP") if s in e.stats]
            w = cw - 1
            lw = self.LABEL_W if w >= self.LABEL_W + 8 else 7   # "HP 155 " when narrow
            colors = {"HP": "red", "SP": "yellow", "MP": "cyan"}
            bars = {}
            for r, stat in enumerate(stats):
                bar = p.bar(self.top + r, e.now(stat), e.most(stat), fg=colors[stat],
                            show_value=False, width=max(3, min(w - lw, 26)),
                            col=x0 + lw)
                bars[stat] = (self.top + r, x0, bar, lw)
            self.cols.append((e, x0, w, bars))
        # + its next move (+ its statuses when there's no picture beside them)
        eh = self.top + nstats + (2 if self.compact else 1)
        ch = p.ih - self.clest_top
        gap = 1 if p.ih - eh - ch - 2 >= 4 else 0
        self.enemy_h = eh
        self.log_top = eh + gap
        self.log_rows = max(1, self.clest_top - gap - self.log_top)

    def _enemy_pos(self, e):
        for who, x0, w, _bars in self.cols:
            if who is e:
                return self.big, (0 if self.compact else 1), x0
        return self.enemy_pos

    def _pos(self, who):
        if self.multi and any(who is e for e in self.b.enemies):
            return self._enemy_pos(who)
        if any(who is e for e in self.b.enemies):
            return self.enemy_pos
        return {id(self.b.clest): self.clest_pos,
                id(self.b.pine): self.pine_pos}[id(who)]

    def _size(self, who):
        if self.multi and any(who is e for e in self.b.enemies):
            return (6, 2) if self.compact else (8, 4)
        return self.pr_w, self.pr_h

    def _draw_portraits(self, panel=None):
        b = self.b
        if not self.multi:
            # the one enemy may not be the one __init__ keyed its picture by
            self.portraits[id(b.enemy)] = self.portraits.get(id(b.enemies[0]))
            return super()._draw_portraits(panel)
        for who in list(b.enemies) + [b.clest, b.pine]:
            p, row, col = self._pos(who)
            if panel is not None and p is not panel:
                continue
            is_enemy = any(who is e for e in b.enemies)
            cells = self._enemy_cells.get(id(who)) if is_enemy else self.portraits[id(who)]
            w, h = self._size(who)
            if is_enemy and self.compact:
                continue
            if is_enemy and not who.alive:
                for r in range(h):
                    p.write(row + r, " " * w, col=col)
                p.write(row + h // 2, "  X", fg="gray", col=col)
                continue
            if cells:
                for r in range(len(cells)):
                    p.write(row + r, " " * len(cells[r]), col=col)
                p.blit(p.ix + col, p.ix + row, cells,
                       clip=(p.ix, p.ix, p.ix + p.iw, p.ix + p.ih))
            if not is_enemy:
                line_col = col - 1 if col > 0 else col + w
                for r in range(h):
                    p.write(row + r, "│", fg="gray", col=line_col)

    def _draw_pops(self, now):
        if not self.multi:
            return super()._draw_pops(now)
        live = [q for q in self.popups if now - q["t0"] < self.POP_TIME]
        gone = len(live) != len(self.popups)
        self.popups = live
        for panel in (self.big, self.pine_box):
            self._draw_portraits(panel)
        for q in live:
            p, row, col = self._pos(q["who"])
            w, h = self._size(q["who"])
            k = (now - q["t0"]) / self.POP_TIME
            r = row + h // 2 - (1 if k > 0.35 else 0)
            c = col + max(0, (w - len(q["text"])) // 2)
            p.write(r, q["text"], fg=q["fg"], bold=True, col=c)
        return bool(live) or gone

    def draw(self):
        if not self.multi:
            super().draw()
            with self.scr.lock:
                self._pine_line()
            return
        import battle_skills
        b, p = self.b, self.big
        with self.scr.lock:
            for row in range(self.enemy_h):
                p.write(row, " " * p.iw)
            for e, x0, w, bars in self.cols:
                aimed = e is getattr(self, "_selecting", None) and e.alive and b.result is None
                mark = ("> " if aimed else "  ") if w >= 16 else (">" if aimed else " ")
                name = mark + self.short_name(e, w - len(mark))
                fg = "gray" if not e.alive else \
                    "yellow" if aimed or _starred(e) else "red"
                p.write(0, name, fg=fg, bold=e.alive, col=x0)
                side = x0 if self.compact else x0 + 9   # beside the 8-wide picture
                room = w if self.compact else max(0, w - 9)
                below = self.top + len(bars)            # its next move goes here
                if e.alive:
                    if not self.compact:
                        p.write(1, f"Lv {e.level}"[:room], fg="gray", col=side)
                    words = battle_skills.status_line(b, e)
                    parts = words.split("  ") if words else []
                    nxt = [x for x in parts if x.startswith("Next: ")]
                    parts = [x for x in parts if not x.startswith("Next: ")]
                    if nxt:
                        text = nxt[0] if len(nxt[0]) <= w else "> " + nxt[0][6:]
                        p.write(below, text[:w], fg="magenta", bold=True, col=x0)
                    lines, cur = [], ""
                    for part in parts:
                        if cur and len(cur) + 2 + len(part) > room:
                            lines.append(cur)
                            cur = part
                        else:
                            cur = f"{cur}  {part}" if cur else part
                    if cur:
                        lines.append(cur)
                    shown = lines[:1] if self.compact else lines[:3]
                    for i, text in enumerate(shown):
                        row = below + 1 if self.compact else 2 + i
                        p.write(row, text[:room], fg="yellow", col=side)
                    self._labels_at(p, e, bars, x0, w)
                else:
                    p.write(below if self.compact else 1, "defeated"[:room], fg="gray", col=side)
            self._draw_log()
            # Clest and Pine: the base draw, minus its one-enemy header
            self._draw_party()
            self._draw_pops(time.monotonic())
            if getattr(self, "skills", None):
                self.skills.draw()

    def _labels_at(self, panel, fighter, bars, x0, w):
        for stat, (row, col, bar, lw) in bars.items():
            panel.write(row, " " * w, col=x0)
            text = f"{stat} {fighter.now(stat)}/{fighter.most(stat)}" if lw >= self.LABEL_W \
                else f"{stat} {fighter.now(stat)}"
            panel.write(row, text[:lw - 1].ljust(lw - 1), fg="gray", col=col)
            bar.set(fighter.now(stat))
            bar.draw()

    @staticmethod
    def short_name(e, room):
        """The enemy's name in `room` columns, keeping its A/B/C."""
        full = combat.enemy_label(str(e.name))
        if len(full) <= room:
            return full
        suffix = f" {str(e.name)[-1]}" if isinstance(e.name, Name) else ""
        return kind(e)[:max(1, room - len(suffix) - 1)] + "." + suffix

    def _draw_party(self):
        import battle_skills
        b, p, pw = self.b, self.big, self.pr_w
        p.write(self.clest_row, " " * p.iw)
        p.write(self.clest_row, "Clest", fg="yellow", bold=True, col=pw + 2)
        tags = []
        if b.ward:
            tags.append((f"Ward {b.ward:g}", "cyan"))
        elif b.regen:
            tags.append((f"Regen x{b.regen}", "green"))
        if battle_skills.status_line(b, b.clest):
            tags.append((battle_skills.status_line(b, b.clest), "yellow"))
        col = pw + 9
        for text, color in tags:
            text = text[:max(0, p.iw - col)]
            p.write(self.clest_row, text, fg=color, col=col)
            col += len(text) + 2
        self._labels(p, b.clest, self.clest_bars)
        self._labels(self.pine_box, b.pine, self.pine_bars)
        self._pine_line()

    def _pine_line(self):
        """Pine's top row: knocked out, or his Ward/Regen/statuses."""
        import battle_skills
        b, q, pw = self.b, self.pine_box, self.pr_w
        # Clear just the status strip, not the first row of Pine's portrait.
        q.write(0, " " * max(0, q.iw-pw-2), col=pw+2)
        if "HP" in b.pine.stats and not b.pine.alive:
            left = max(1, PINE_GETS_UP - getattr(b, "pine_down", 0))
            q.write(0, f"knocked out: up in {left} round{'s' if left > 1 else ''}",
                    fg="red", col=pw + 2)
            return
        tags = []
        if b.pine_ward:
            tags.append((f"Ward {b.pine_ward:g}", "cyan"))
        if b.pine_regen:
            tags.append((f"Regen x{b.pine_regen}", "green"))
        line = battle_skills.status_line(b, b.pine)
        if line:
            tags.append((line, "yellow"))
        col = pw + 2
        for text, color in tags or [("", "gray")]:
            text = text[:max(0, q.iw - col)]
            q.write(0, text, fg=color, col=col)
            col += len(text) + 2

    # ---- a line of pixels from the attacker to the one it hits
    ZAP_STEPS = 4
    ZAP_STEP_TIME = 0.025

    def _center(self, who):
        p, row, col = self._pos(who)
        w, h = self._size(who)
        return p.x + p.ix + col + w // 2, p.y + p.ix + row + h // 2, (p, row, col, w, h)

    def _inside(self, x, y):
        for p in (self.big, self.pine_box):
            if p.x + p.ix <= x < p.x + p.ix + p.iw and p.y + p.ix <= y < p.y + p.ix + p.ih:
                return True
        return False

    @staticmethod
    def _in_box(x, y, box):
        p, row, col, w, h = box
        bx, by = p.x + p.ix + col, p.y + p.ix + row
        return bx <= x < bx + w and by <= y < by + h

    def zap_points(self, attacker, target):
        """Cells and half-block pixels of the line, in order from the
        attacker: [(x, y, "▀"/"▄"/"█")], outside both pictures."""
        ax, ay, abox = self._center(attacker)
        tx, ty, tbox = self._center(target)
        x0, y0, x1, y1 = ax, ay * 2 + 1, tx, ty * 2
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err, pixels = dx + dy, []
        while True:
            pixels.append((x0, y0))
            if (x0, y0) == (x1, y1):
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy
        cells, order = {}, []
        for px, py in pixels:
            cx, cy = px, py // 2
            if not self._inside(cx, cy) or self._in_box(cx, cy, abox) or \
                    self._in_box(cx, cy, tbox):
                continue
            if (cx, cy) not in cells:
                cells[(cx, cy)] = set()
                order.append((cx, cy))
            cells[(cx, cy)].add(py % 2)
        glyph = {frozenset({0}): "▀", frozenset({1}): "▄", frozenset({0, 1}): "█"}
        return [(x, y, glyph[frozenset(cells[(x, y)])]) for x, y in order]

    def zap(self, attacker, target):
        """Draw the line on a layer above everything, a few steps at a
        time. Returns the layer (impact takes it away after the beat)."""
        pts = self.zap_points(attacker, target)
        if not pts:
            return None
        color = "red" if any(attacker is e for e in self.b.enemies) else \
            "cyan" if attacker is self.b.pine else "yellow"
        cols, rows = self.scr.size()
        layer = tui.core.Layer(0, 0, cols, rows)
        self.scr.add(layer, 10 ** 6)
        step = max(1, -(-len(pts) // self.ZAP_STEPS))
        for i in range(0, len(pts), step):
            for x, y, ch in pts[i:i + step]:
                layer.put(x, y, ch, fg=color)
            self.scr.render()
            self.playout_wait(self.ZAP_STEP_TIME)
        return layer

    def impact(self, target):
        attacker = self.b.acting
        layer = None
        if attacker is not None and attacker is not target:
            try:
                layer = self.zap(attacker, target)
            except (KeyError, AttributeError):
                layer = None
        try:
            super().impact(target)
        finally:
            if layer is not None:
                self.scr.remove(layer)

    def seeker_menu(self):
        b = self.b
        orig_init = tui.Menu.__init__

        def init(menu, *a, **kw):
            if kw.get("title") == "Clest" and len(a) > 5:
                # Pine is the player's now: "Command" becomes "Help Pine"
                opts = [o for o in a[5]]
                for i, o in enumerate(opts):
                    if o.label == "Attack" and len(alive_enemies(b)) == 1:
                        o.details = self.attack_preview()
                    if getattr(o, "label", "") == "Command":
                        down = "HP" in b.pine.stats and not b.pine.alive
                        opts[i] = tui.Option(
                            "Help Pine", lambda: HELP, enabled=down,
                            desc="Pull Pine back to his feet. Uses Clest's turn."
                            if down else "Pine is still standing.",
                            details=f"He comes back with {round(PINE_UP_HP * 100)}% HP.")
                opts = [o for o in opts if o.label != "Help Pine" or o.enabled]
                a = a[:5] + (opts,) + a[6:]
            if kw.get("title") == "Clest":
                n = len(a[5]) if len(a) > 5 else len(kw.get("options", ()))
                kw["layout"], kw["desc_panel"] = self._cmd_layout(n), self._info()
            orig_init(menu, *a, **kw)

        tui.Menu.__init__ = init
        try:
            return super().seeker_menu()
        finally:
            tui.Menu.__init__ = orig_init

    # ---- where menus go (FullScreen puts them in its own boxes)
    def _cmd_layout(self, count):
        return self.gs.action_layout(count)

    def _info(self):
        return self.gs.info

    def _popup(self, x, y, w, h):
        return self.gs.popup_layout(x, y, w, h)

    def pick_sprite(self, ally, action, preferred=None, *, clear_focus=False):
        """Pick one living sprite; remember confirmations separately by scope.

        True/False retain the ally/enemy API. "all" allows any living fighter.
        Cancelling never changes a remembered choice.
        """
        from testcontent import ui
        scope = "allies" if ally is True else "enemies" if ally is False else ally
        if scope not in ("allies", "enemies", "all"):
            raise ValueError(f"Unknown target scope: {scope}")
        allies = [self.b.game.clest, self.b.pine]
        foes = alive_enemies(self.b)
        choices = allies if scope == "allies" else foes if scope == "enemies" else allies + foes
        choices = [f for f in choices if f.alive]
        if not choices:
            return None
        memory = getattr(self, "_target_memory", None)
        if memory is None:
            memory = self._target_memory = {}
        old = self.b.target

        def remember(who):
            memory[scope] = who
            self.b.target = who if who in foes else old
            if clear_focus:
                self._choosing = None
                ui.hide_declaration_menus(self)

        if len(choices) == 1:
            with self.scr.lock:
                remember(choices[0])
                self._selecting = None
                self.draw()
                self.scr.render()
            return choices[0]
        initial = memory.get(scope, preferred)
        index = choices.index(initial) if initial in choices else 0
        menus = [m for m in ui._stack if m.screen is self.scr and m.visible]
        with self.scr.lock:
            for m in menus:
                m.visible = False
        confirmed = None
        try:
            while True:
                with self.scr.lock:
                    who = self._selecting = choices[index]
                    self.b.target = who if who in foes else old
                    self.draw()
                    details = (self.attack_preview() if action == "Attack" and who in foes else
                               f"HP {who.now('HP')}/{who.most('HP')}")
                    self._info().show(f"{action} > {who.name}", details)
                    ui._show_text(self.scr, "Arrows: target   Enter: confirm   Esc: back   F: speed")
                    self.scr.render()
                key = tui.menus.read_key()
                if key == "f1":
                    from .turnflow import battle_cheats
                    battle_cheats(self)
                    continue
                if key.lower() == "f":
                    self.toggle_fast()
                    continue
                if key in ("esc", "q"):
                    return None
                if key in ("enter", " "):
                    confirmed = who
                    return who
                if key in ("left", "up", "a", "w", "right", "down", "d", "s"):
                    step = -1 if key in ("left", "up", "a", "w") else 1
                    index = (index + step) % len(choices)
                    tui.sfx("move")
        finally:
            # Change target/actor markers atomically so there is no frame
            # where focus jumps back to the declaring actor after confirmation.
            with self.scr.lock:
                if confirmed is None:
                    self.b.target = old
                else:
                    remember(confirmed)
                self._selecting = None
                committing = confirmed is not None and clear_focus
                for m in menus:
                    if not (committing and getattr(m, "view", None) is self):
                        m.visible = True
                if menus and not committing:
                    ui._show_hints(menus[-1])
                else:
                    ui._hide_hints()
                self.draw()
                self.scr.render()

    # ---- Pine's turn: the player picks
    def pine_menu(self):
        """Spell / Inventory / Wait / Run. Returns ("spell", name, who),
        ("item", name, who), ("wait",) or ("run",)."""
        b, gs = self.b, self.gs
        picked = {}

        def done(act):
            picked["act"] = act
            return -1

        def targeted(kind, name, ally=False, enemy=False):
            def run():
                if ally:
                    who = self.pick_sprite(True, name)
                    if who is None:
                        return None
                    return done((kind, name, who))
                if enemy and self.pick_sprite(False, name) is None:
                    return None
                return done((kind, name, None))
            return run

        def spell_menu():
            opts = []
            for n in b.pine.equipped_spells():
                sp = combat.SPELLS[n]
                fn = targeted("spell", n, n in ALLY_SPELLS, n in {"Sap", "Snare", "Drain"})
                opts.append(tui.ItemOption(
                    f"<{n}>", f"{sp['mp']} MP", fn=fn, rarity=sp.get("rarity", "Common"),
                    desc=sp.get("desc", ""), enabled=b.pine.now("MP") >= sp["mp"]))
            opts = opts or [tui.Option("(no spells)", desc="No spells equipped. Visit a Lotus.",
                                       enabled=False)]
            h = len(opts) + 3
            tui.Menu(self.scr, 6, 9, 26, h, title="Spell", border_color="cyan",
                     layout=self._popup(6, 9, 26, h), desc_panel=self._info(),
                     options=opts + [tui.Option("Back", lambda: -1, desc="Never mind.")]).run()
            return -1 if picked else None

        def item_menu():
            from .inventory import battle_inventory
            battle_inventory(self, targeted)
            return -1 if picked else None

        opts = [
            tui.Option("Spell", spell_menu, desc="Cast one of Pine's spells.",
                       details="Healing and buffs: pick Clest or Pine. Attacks and "
                               "debuffs: choose a foe."),
            tui.Option("Inventory", item_menu, desc="Use something from the bag.",
                       details="Healing and buffs: pick Clest or Pine."),
            tui.Option("Wait", lambda: done(("wait",)), desc="Do nothing this turn."),
            tui.Separator(),
            tui.Option("Run", lambda: done(("run",)), enabled=b.can_run,
                       desc="Try to escape together." if b.can_run else "No escape in this fight.",
                       details="Uses Clest's speed against the fastest foe. Failure costs Pine's turn."
                       if b.can_run else ""),
        ]
        while "act" not in picked:
            menu = tui.Menu(self.scr, 2, 3, gs.ACT_W, len(opts) + 2, opts, title="Pine",
                            border="round", border_color="cyan",
                            layout=self._cmd_layout(len(opts)), desc_panel=self._info(),
                            escape_returns=None)
            menu.run()
        self.draw()
        return picked["act"]

    # ---- results and the loop
    show_victory_message = True
    def check_result(self):
        b = self.b
        if b.result is not None:
            return
        won = not any(e.alive for e in victory_targets(b))
        for e in b.enemies:
            if not e.alive and id(e) not in self._announced and \
                    not won:
                self._announced.add(id(e))
                tui.sfx("hit")
                self.say(f"{e.name}\ndefeated!", "win", combat.OURS)
        retarget(b)
        if not b.clest.alive:              # Pine falling only knocks him out
            b.result = "lose"
        elif won:
            b.result = "win"
            tui.sfx("victory")
            if not self.show_victory_message:
                return
            if self.multi:
                last = [e for e in defeated_enemies(b) if id(e) not in self._announced]
                who = last[0].name if len(last) == 1 else "The pack"
                self.say(f"{who}\ndefeated!", "win", combat.OURS)
            else:
                self.say(f"{b.enemy.name}\ndefeated!", "win", combat.OURS)

    def run(self):
        b = self.b
        if self.multi and not b.opening_lines:
            names = [str(e.name) for e in b.enemies]
            if len(names) == 2:
                who = f"{names[0]} and {names[1]}"
            else:
                who = ", ".join(names[:-1]) + f" and {names[-1]}"
            b.opening_lines = [(f"{who}\nblock the way!", combat.THEIRS)]
        from .turnflow import run
        return run(self)


def gs_desc(item):
    """An item's description for menus."""
    try:
        return _gm["module"].ITEMS[item][2]
    except (KeyError, TypeError, AttributeError):
        return ""


# ================================================================ GameScreen.fight
def _fight(orig):
    def fight(self, enemy_name, can_run=True, ambush=None, opening=None,
              levels=None, enemy_start=None):
        import humans
        g = self.game
        area = g.world.area.name
        band = levels or _gm["module"].AREA_LEVELS.get(area)
        names = [enemy_name]
        dealt = _pending.get("dealt")             # Explore's cards say how many, and their levels
        if dealt:
            names = [name for name, _ in dealt]
            if len(names) == 1 and levels is None:
                levels = dealt[0][1], dealt[0][1]
        elif pair_keeper(enemy_name) or enemy_name in ADDS or (
                not humans.is_human(enemy_name) and opening is None):
            names = pick_pack(g, enemy_name, band)
        if len(names) == 1:
            return orig(self, enemy_name, can_run, ambush, opening, levels, enemy_start)
        for n in names[1:]:                       # met them too
            g.met.add(n)
            if n not in g.world.area.known_enemies:
                g.world.area.known_enemies.append(n)
        _pending["names"] = names
        _gm["game"] = g
        try:
            return orig(self, enemy_name, can_run, ambush, opening, levels, enemy_start)
        finally:
            _pending["names"] = None
    return fight


def fight_dealt(gs, dealt):
    """A fight against exactly these: [(enemy, level)], at most MAX_ENEMIES.
    A human brings along whoever always comes with them."""
    import humans
    if len(dealt) == 1 and (humans.is_human(dealt[0][0]) or dealt[0][0] in ADDS):
        return gs.fight(dealt[0][0])
    _pending["dealt"] = list(dealt)
    try:
        return gs.fight(dealt[0][0])
    finally:
        _pending["dealt"] = None


_pending = {"names": None, "battle": None, "dealt": None}
_gm = {"module": None, "game": None}


def _make_enemy(orig):
    """Inside a pack fight, GameScreen.fight's one make_enemy call makes
    the whole pack (it goes straight into Battle(g, enemy))."""
    def make_enemy(name, rng, levels=None):
        names = _pending.get("names")
        if names and names[0] == name:
            _pending["names"] = None
            return _Pack(make_pack(_gm["game"], names, levels))
        return orig(name, rng, levels)
    return make_enemy


class _Pack(list):
    """A list of enemies standing in for the one enemy a caller expects."""


def battle_init(self, game, enemy, *a, **kw):
    self.pine_ward = self.pine_regen = self.pine_down = 0
    _orig["battle_init"](self, game, enemy, *a, **kw)
    _pending["battle"] = self


def register_victory(orig):
    def register(self, enemy, drops):
        if getattr(drops, "credited", False):
            return
        b = _pending.get("battle")
        rolled = getattr(b, "rolled", None) if b is not None else None
        if not rolled or len(rolled) < 2 or drops is not getattr(b, "merged", None):
            return orig(self, enemy, drops)
        # GameScreen.fight hands over the merged drops: credit each enemy
        # with its own (quest kills, stars, the bag), then report the total.
        _pending["battle"] = None
        total = {}
        for name, own in rolled:
            own = dict(own)
            orig(self, name, own)
            for item, n in own.items():
                total[item] = total.get(item, 0) + n
        drops.clear()
        drops.update(total)
    return register


# ================================================================ install
_installed = False


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    B = combat.Battle
    _orig.update(play_turn=B.play_turn, end_round=B.end_round,
                 advance_speed=B.advance_speed, announce_extra=B.announce_extra,
                 thorn_action=B.thorn_action, run_away=B.run_away,
                 roll_drops=B.roll_drops, battle_init=B.__init__,
                 keeper_turn=B.keeper_turn, damage=B.damage, clest_act=B.clest_act,
                 finish=B.finish)
    B.enemy = property(_get_enemy, _set_enemy)
    B._foe = property(_get_foe, _set_foe)
    B.target = property(lambda self: self.__dict__.get("target"),
                        lambda self, v: self.__dict__.__setitem__("target", v))
    B.play_turn = play_turn
    B.order_of_turns = order_of_turns
    B.end_round = end_round
    B.advance_speed = advance_speed
    B.announce_extra = announce_extra
    B.thorn_action = thorn_action
    B.run_away = run_away
    B.roll_drops = roll_drops
    B.roll_each = roll_each
    B.__init__ = battle_init
    B.keeper_turn = keeper_turn
    B.damage = damage
    B.clest_act = clest_act
    B.finish = finish
    from testcontent import enemies as E
    E._orig["enemy_turn"] = base_enemy_turn     # the ordinary attack, aimed
    E.strike = _strike(E.strike)
    combat.BattleScreen = SquadScreen
    _orig["make_enemy"] = combat.make_enemy
    combat.make_enemy = _make_enemy(combat.make_enemy)
    if game_module is None:
        return
    _gm["module"] = game_module
    import quests as questlib
    orig_ql = questlib.QuestLog.__init__

    def __init__(self, *a, **kw):
        S = getattr(game_module, "GameScreen", None)
        if S is not None and not S.__dict__.get("_squads"):
            S._squads = True
            S.fight = _fight(S.fight)
        G = getattr(game_module, "Game", None)
        if G is not None and not G.__dict__.get("_squads"):
            G._squads = True
            G.register_victory = register_victory(G.register_victory)
        orig_ql(self, *a, **kw)
    questlib.QuestLog.__init__ = __init__
