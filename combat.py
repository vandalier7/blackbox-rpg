"""
combat.py - turn-based battles.

Clest (Seeker) and Pine (Keeper) are player-controlled. The squad turn
flow collects both declarations before resolving actions in speed order.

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
from spells import SPELLS
import armor
from items.consumables import BATTLE_ITEMS

# ---------------------------------------------------------------- numbers

# Clest's ordinary attacks (COMBAT_DESIGN): base 3 SP, 4 with heavy
# weapons; each attack varies by -1/0/+1. She needs the base cost to attack
# (PROPOSED: insufficient-SP handling isn't decided) and never pays more
# than she has.
LIGHT_ATTACK_SP = 3
HEAVY_ATTACK_SP = 4
HEAVY_ATTACK_CLASSES = ("Greatsword", "Axe", "Spear", "Hammer")
SEEKER_SP_REGEN = 1         # COMBAT_DESIGN: Clest regains 1 SP per round
DEFEND_SP = 20              # Defend gets this much SP back
DEFEND_HIT_SP = 6
DEFEND_SP_CAP = 10          # total loss across all hits during one Defend
ENEMY_ATTACK_SP = 8
ENEMY_REST_SP = 12
SP_REGEN = 3                # enemies' per-round SP (unchanged placeholder)
RUN_BASE = 0.5
SPEED_SCALE = weapons.SPEED_SCALE
RUN_PER_SPEED = 0.05 / SPEED_SCALE        # per point of speed over the enemy
DAMAGE_NUMBERS = False      # numbers popping over the portraits (off)
TYPE_SPEED = 45             # battle log characters per second
REGEN_PER_STACK = 1         # HP per Regen stack at the end of a round
HIT_DELAY = 0.25            # beat between choosing an attack and the hit
SEEKER_SPEED_THRESHOLD = 8 * SPEED_SCALE   # counter needed for Clest's free turn
ENEMY_SPEED_THRESHOLD = 10 * SPEED_SCALE  # ...and for an enemy's (a flat default)
PINE_SLOTS_AT = (7, 14, 21, 28)  # 2 -> 6 equipped spell slots
BASE_CRIT_CHANCE = 0.10     # COMBAT_DESIGN: Clest's base critical chance
CRIT_MULTIPLIER = 1.5       # ...and critical damage multiplier
REGEN_CAP = 5               # bot policy limit; player may choose freely

# enemies (from the old enemies.py, plus PLACEHOLDER speed, evasion and SP).
# ACC and EVA are opposed ratings. Neither scales with level yet.
from enemies.catalog import BASE_ENEMIES

ENEMIES = BASE_ENEMIES.copy()

# ---------------------------------------------------------------- fighters

class Fighter:
    """Anyone in a battle. stats: {"HP": [now, max], "SP": [...], ...}"""

    def __init__(self, name, role, atk=5, defense=1, spd=50, level=1,
                 resistance=0.0, accuracy=90.0, **stats):
        self.name = name
        self.role = role
        self.atk, self.defense, self.spd = atk, defense, spd
        self.resistance = resistance
        self.accuracy_rating = float(accuracy)
        self.level = level
        self.stats = {k: [v, v] for k, v in stats.items()}
        self.drops = {}
        self.spells = ["Regenerate"] if role == "Keeper" else []
        self.spell_capacity = 2 if role == "Keeper" else 0
        self.spell_loadout = list(self.spells)  # equipped, in hotkey order
        self.evasion = 0.0           # flat opposing rating
        self.speed_threshold = None  # extra-turn threshold: not decided
        self.crit_chance = 0.0       # enemy crits are not decided: none

    def spell_slots(self):
        """Equipped spell capacity, unlocked by the Keeper's level."""
        if self.role != "Keeper":
            return 0
        return min(10, max(self.spell_capacity, 2 + sum(
            self.level >= lv for lv in PINE_SLOTS_AT)))

    def equipped_spells(self):
        """Learned, valid spells in their equipped/hotkey order."""
        return list(dict.fromkeys(s for s in self.spell_loadout
                                  if s in self.spells and s in SPELLS))[:self.spell_slots()]

    def equip_spell(self, name):
        """Append a learned spell to a free slot (Lotus loadout service)."""
        self.spell_loadout = self.equipped_spells()
        if (name not in self.spells or name not in SPELLS
                or name in self.spell_loadout or len(self.spell_loadout) >= self.spell_slots()):
            return False
        self.spell_loadout.append(name)
        return True

    def unequip_spell(self, name):
        self.spell_loadout = [s for s in self.equipped_spells() if s != name]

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
    """Clest. Four attributes (BRU, DEX, VIT, TEN) give her HP, SP, DEF and RES; her equipped weapon gives ATK, accuracy and a speed modifier
    (weapons.py). Everything goes through the game's Mods.
        mod keys: stat.max_hp  stat.max_sp  stat.spd  stat.defense  stat.resistance
                  stat.crit_chance  attr.BRU/DEX/VIT/TEN  seeker.skill_slots (ctx: who)
                  stat.max_hp_flat  stat.max_sp_flat  (flat, added after all else)
                  weapon.atk   weapon.accuracy         (ctx: weapon)
    VIT supplies DEF; TEN supplies RES (percentage points)."""

    def __init__(self, name, role, game, level=1):
        self.name, self.role, self.level = name, role, level
        self.game = game
        self.attrs = {a: weapons.START_ATTR for a in weapons.ATTRS}
        self.points = 0                       # attribute points to spend
        self.active_skills = set()            # learned active web node keys
        self.loadout = []                     # equipped skill keys (slots)
        self.stats = {"HP": [0, 0], "SP": [0, 0]}
        self.drops = {}
        self.speed_threshold = SEEKER_SPEED_THRESHOLD
        self.refresh(fill=True)

    # ---- derived numbers
    def _mod(self, key, value, **ctx):
        return self.game.mods.apply(key, value, dict(ctx, who=self.name))

    @property
    def weapon(self):
        item = self.game.equipment.get(self.name, {}).get("Weapon")
        return weapons.weapon_for(item)

    def effective_attrs(self):
        """Her attributes with battle buffs (mod keys attr.BRU etc.)."""
        return {k: self._mod("attr." + k, v) for k, v in self.attrs.items()}

    def derived(self, attrs=None, *, weapon=None):
        """HP, SP, SPD and ATK for these attributes (default: hers, with
        attr.* mods) with the equipped weapon, through the Mods. Pass attrs
        to preview changes."""
        a = attrs or self.effective_attrs()
        w = weapon or self.weapon
        gear = armor.bonuses(self.game.equipment.get(self.name, {}))
        return {
            # flat HP/SP (enchants) go on last, after every other mod
            "HP": weapons.floor(self._mod("stat.max_hp", weapons.max_hp(a)))
                  + weapons.floor(self._mod("stat.max_hp_flat", 0.0)),
            "SP": weapons.floor(self._mod("stat.max_sp", weapons.max_sp(a)))
                  + weapons.floor(self._mod("stat.max_sp_flat", 0.0)),
            "SPD": self._mod("stat.spd", weapons.base_spd(a) + gear["SPD"]) + w.spd,
            "DEF": max(0.0, float(self._mod("stat.defense", weapons.base_def(a) + gear["DEF"]))),
            "RES": max(0.0, min(100.0, float(self._mod("stat.resistance", weapons.base_res(a) + gear["RES"])))),
            "EVA": max(0.0, float(self._mod("stat.evasion", weapons.base_eva(a) + gear["EVA"]))),
            "ACC": max(0.0, float(self._mod("weapon.accuracy", w.accuracy(a), weapon=w.name))),
            "ATK": self._mod("weapon.atk", w.atk(a), weapon=w.name)}

    @property
    def atk(self):
        return self.derived()["ATK"]

    @property
    def defense(self):
        return self.derived()["DEF"]

    @property
    def resistance(self):
        return self.derived()["RES"]

    @property
    def spd(self):
        return self.derived()["SPD"]

    @property
    def evasion(self):
        return self.derived()["EVA"]

    @property
    def accuracy_rating(self):
        return self.derived()["ACC"]

    @property
    def crit_chance(self):
        """Base 10%. More comes from passives, buffs, items and skills
        (through the stat.crit_chance mod), never directly from DEX."""
        return max(0.0, min(1.0, float(self._mod("stat.crit_chance", BASE_CRIT_CHANCE))))

    def accuracy(self, evasion):
        return min(100.0, max(50.0, self.accuracy_rating - evasion)) / 100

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

    # ---- skill loadout
    def skill_slots(self):
        """Active skill slots: 2 to start, at most 7 (mod: seeker.skill_slots)."""
        import battle_skills as bs
        n = round(self._mod("seeker.skill_slots", bs.SKILL_SLOTS))
        return max(0, min(bs.MAX_SKILL_SLOTS, n))

    def equipped(self):
        """The loadout, keeping only learned skills, at most skill_slots()."""
        return [k for k in self.loadout if k in self.active_skills][:self.skill_slots()]

    def equip(self, key):
        """Put a learned skill in a free slot. False if it can't go in."""
        self.loadout = self.equipped()
        if key not in self.active_skills or key in self.loadout or \
                len(self.loadout) >= self.skill_slots():
            return False
        self.loadout.append(key)
        return True

    def unequip(self, key):
        self.loadout = [k for k in self.equipped() if k != key]

    @property
    def skill_points(self):
        """Unspent skill points: 1 per Pine level above 1, minus the skills
        already learned. Derived, so old saves get theirs back."""
        import skillweb
        pine = getattr(self.game, "pine", None)
        earned = ((pine.level if pine else 1) - 1) * weapons.SKILL_POINTS_PER_LEVEL
        earned += getattr(self.game, "draws", {}).get("pages", 0)     # Seeker's Pages (testcontent/draws.py)
        return earned - sum(skillweb.learn_cost(k) for k in self.active_skills)


def enemy_label(name):
    """Display-only markers; the actual monster ID stays unchanged."""
    return f"● {name} ●" if ENEMIES.get(name, {}).get("starred") else name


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
                defense=e["defense"], spd=e["spd"], resistance=e.get("resistance", 0.0), accuracy=e["accuracy"], level=level,
                HP=e["hp"] + bonus * 6, SP=e["sp"], MP=e.get("mp", 0))
    f.evasion = e.get("evasion", 0)
    f.speed_threshold = e.get("speed_threshold", ENEMY_SPEED_THRESHOLD)
    f.effect_colors = e.get("effect_colors", {})
    f.attack_effect = e.get("attack_effect", "Projectile")
    f.drops = e["drops"]
    f.starred = e.get("starred", False)
    f.skill = e.get("skill")
    return f


# ---------------------------------------------------------------- battle

# log colours: (icon tint / headline colour)
OURS, OUR_MISS = "green", "red"
THEIRS, THEIR_MISS = "red", "yellow"
QUIET = "gray"


def starting_values(enemy, values):
    """Override current resources after scaling. A list addresses pack slots."""
    fighters = enemy if isinstance(enemy, list) else [enemy]
    slots = values if isinstance(values, (tuple, list)) else [values]
    if len(slots) > len(fighters):
        raise ValueError("More starting values than enemies")
    for fighter, overrides in zip(fighters, slots):
        for key, amount in (overrides or {}).items():
            stat = key.upper()
            if stat not in ("HP", "SP", "MP"):
                raise ValueError(stat)
            fighter.stats[stat][0] = max(0, min(fighter.most(stat), int(amount)))


class Battle:
    """The rules, no drawing. Messages go to self.say (set by the screen)."""

    def __init__(self, game, enemy, can_run=True):
        self.game = game
        self.can_run = can_run
        self.clest = game.clest
        self.pine = game.pine
        self.enemy = enemy
        self.rng = game.rng
        self.say = lambda text, icon=None, color=None: print(text)
        self.hold = False            # Pine waits for orders
        self.order = None            # ("spell", name) / ("item", name)
        self.result = None           # "win" / "lose" / "run"
        self.defend_sp_lost = 0
        self.defending = False       # Clest defended this round
        self.ward = 0
        self.last_absorbed = 0
        self.last_defense = None
        self.regen = 0               # Regen stacks on Clest (this battle)
        self.speed_counter = 0       # Clest speed progress (also used by Pounce)
        self.enemy_speed_counter = 0 # shared by the enemy side, not per enemy
        self.extra = None            # who has earned a free turn
        self.changed = lambda who, amount: None  # screen hook: HP popups
        self.impact = lambda target: None  # screen hook: beat, then the hit
                                           # lands with the next message
        import battle_skills
        self.statuses = battle_skills.StatusBook(self)
        self.cooldowns = {}          # skill key -> Clest turns until ready
        self.cast_this_turn = None   # its cooldown doesn't tick this turn
        self.used_once = set()       # once-per-battle skills already used
        self.acting = None           # whose turn it is
        self.pending_skill = None    # the skill Clest picked in the menu
        self.opening = None          # "ambush": the enemy acts before round 1
        self.opening_lines = []      # said before the fight starts
        self._opening_resolved = False
        self.persistent_effects = []
        lookup = getattr(game, "persistent_enemy_statuses", None)
        if lookup:
            for foe in getattr(self, "enemies", [self.enemy]):
                saved = lookup(foe)
                for name, amount in saved.items():
                    self.statuses.add(name, foe, 1, clock="battle", amount=amount)
                    self.persistent_effects.append((foe, name, saved))

    def ctx(self, **kw):
        c = self.game.context()
        c.update(kw)
        return c

    # ---- helpers
    def opening_effects(self):
        """Resolve once with the view attached, before ambushes or declarations."""
        if self._opening_resolved:
            return
        self._opening_resolved = True
        for foe in getattr(self, "enemies", [self.enemy]):
            effect = self.statuses.get(foe, "Regrowth")
            if effect and 0 < foe.now("HP") < foe.most("HP"):
                gained = self.heal(foe, effect.data["amount"], "Regrowth")
                if gained:
                    self.say(f"Regrowth\n{foe.name} +{gained} HP", "heal", OURS)
            foe.opening_hp = foe.now("HP")

    def crit_multiplier(self, attacker, defender, kind="attack"):
        return max(1.0, float(self.game.mods.apply(
            "combat.crit_multiplier", CRIT_MULTIPLIER,
            self.ctx(attacker=attacker.name, defender=defender.name, kind=kind))))

    def damage(self, attacker, defender, base, kind="attack", crit=False, pierce=False):
        # kind: attack (ordinary, varies -1/0/+1), skill, thorns or bleed
        # (fixed: no DEF, RES or Defend). pierce: ignore DEF.
        # All mitigation and Ward arithmetic stays in floating point until
        # the final HP loss. A landed attack varies by exactly -1/0/+1.
        # A critical hit multiplies the raw damage, before Ward, DEF, RES
        # and Defend (the general crit/status ordering is still open).
        dmg = max(1.0, float(base) + (self.rng.randint(-1, 1) if kind == "attack" else 0))
        if crit:
            dmg *= self.crit_multiplier(attacker, defender, kind)
        dmg = max(0.0, float(self.game.mods.apply(
            "combat.damage", dmg, self.ctx(attacker=attacker.name,
                                            defender=defender.name, kind=kind))))
        self.last_absorbed = 0.0
        self.last_defense = None
        if defender is self.clest and self.ward:
            self.last_absorbed = min(dmg, self.ward)
            self.ward -= self.last_absorbed
            dmg -= self.last_absorbed
        # Thorny Battlefield is fixed environmental damage, not an attack;
        # Ward still absorbs it, but DEF, RES and Defend do not.
        landed = dmg > 0.0
        if kind not in ("thorns", "bleed"):
            c = self.ctx(attacker=attacker.name, defender=defender.name, kind=kind)
            if not pierce:
                defense = float(self.game.mods.apply("combat.defense", float(defender.defense), c))
                dmg = max(0.0, dmg - max(0.0, defense))
            resistance = float(self.game.mods.apply(
                "combat.resistance", float(defender.resistance), c))
            resistance = min(100.0, max(0.0, resistance))
            dmg *= 1.0 - resistance / 100.0
        perfect = False
        if defender is self.clest and self.defending and kind == "attack":
            roll = self.rng.random()
            if roll < .60:
                dmg *= 0.5
                self.last_defense = "Defended! Half damage."
            elif roll < .90:
                self.last_defense = "Defense failed!"
            else:
                dmg = 0.0
                perfect = True
                self.last_defense = "Perfect defend!"
        # A normal attack that gets past Ward always inflicts at least one
        # HP, except when perfectly defended. Floor only at this boundary.
        dmg = weapons.floor(dmg)
        if kind in ("attack", "skill") and landed and not perfect:
            dmg = max(1, dmg)
        dmg = max(0, int(self.game.mods.apply(
            "combat.hp_loss", dmg, self.ctx(attacker=attacker.name, defender=defender.name,
                                            kind=kind, hp=defender.now("HP")))))
        defender.change("HP", -dmg)
        if dmg:
            self.changed(defender, -dmg)
            self.lifesteal(attacker, defender, dmg, kind)
        return dmg

    def lifesteal(self, attacker, defender, dmg, kind):
        """mod key combat.lifesteal: the share of HP damage dealt (attacks
        and skills) the attacker heals. Enchants add to it."""
        if kind not in ("attack", "skill") or not attacker.alive:
            return 0
        share = float(self.game.mods.apply("combat.lifesteal", 0.0, self.ctx(
            attacker=attacker.name, defender=defender.name, kind=kind, dmg=dmg)))
        if share <= 0:
            return 0
        before = attacker.now("HP")
        attacker.change("HP", max(1, weapons.floor(dmg * share)))
        got = attacker.now("HP") - before
        if got:
            self.changed(attacker, got)
        return got

    def report_incoming_hit(self, target, dmg, source, defended=False):
        """One log entry per impact: absorption and any HP loss resolve together."""
        cost = 0
        if defended:
            cost = min(DEFEND_HIT_SP, DEFEND_SP_CAP - self.defend_sp_lost, target.now("SP"))
            if cost:
                target.change("SP", -cost)
                self.defend_sp_lost += cost
        loss = f"\n-{cost:g} SP" if cost else ""
        if self.last_absorbed:
            if dmg == 0:
                self.say(f"Ward absorbs {self.last_absorbed:g} damage.{loss}", "defend", "cyan")
            else:
                self.say(f"Ward destroyed!\n{target.name} receives {dmg} damage.{loss}",
                         "attack", THEIRS)
            return
        text = f"{self.last_defense or source}\n{target.name} -{dmg} HP{loss}"
        self.say(text, "attack" if dmg else "defend", THEIRS if dmg else OURS)

    def hit_chance(self, attacker, defender):
        """Clest subtracts EVA. Other actors use opposing ratings."""
        chance = (attacker.accuracy(defender.evasion) if attacker is self.clest
                  else weapons.hit_probability(attacker.accuracy_rating, defender.evasion))
        result = self.game.mods.apply(
            "combat.hit_chance", chance,
            self.ctx(attacker=attacker.name, defender=defender.name))
        return max(0.0, min(1.0, float(result)))

    def hits(self, attacker, defender):
        """Does a physical attack land?"""
        return self.rng.random() < self.hit_chance(attacker, defender)

    def crit_chance(self, attacker, defender, bonus=0.0):
        """The attacker's crit chance plus a skill's bonus (0..1)."""
        chance = float(getattr(attacker, "crit_chance", 0.0)) + bonus
        result = self.game.mods.apply(
            "combat.crit_chance", chance,
            self.ctx(attacker=attacker.name, defender=defender.name))
        return max(0.0, min(1.0, float(result)))

    def crits(self, attacker, defender, bonus=0.0):
        """Is a landed hit critical? Rolled only when there is a chance."""
        chance = self.crit_chance(attacker, defender, bonus)
        return chance > 0 and self.rng.random() < chance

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
                      key=lambda f: f.spd,
                      reverse=True)

    def end_round(self):
        self.defending = False
        self.statuses.end_round()
        if self.regen and self.clest.alive and \
                self.clest.now("HP") < self.clest.most("HP"):
            got = self.heal(self.clest, self.regen * REGEN_PER_STACK, "Regen")
            if got:
                self.say(f"Regen\nClest +{got} HP", ["regen", "heal"], OURS)
        for f in (self.clest, self.pine, self.enemy):
            if f.alive:
                f.change("SP", SEEKER_SP_REGEN if f is self.clest else SP_REGEN)
        self.advance_speed()

    def speed_leader(self):
        """The living fastest on either side and its lead over the other side.
        Equal opposing speed means neither side builds; Pine never competes."""
        enemies = [e for e in getattr(self, "enemies", [self.enemy]) if e.alive]
        if not self.clest.alive or not enemies:
            return None, 0
        foe = max(enemies, key=lambda e: e.spd)
        gap = self.clest.spd - foe.spd
        if not gap:
            return None, 0
        return (self.clest if gap > 0 else foe), abs(gap)

    def speed_progress(self):
        """Current builder, progress, threshold and next-round gain for the HUD."""
        owner, gap = self.speed_leader()
        if owner is None:
            return None, 0, SEEKER_SPEED_THRESHOLD, 0
        mine = owner is self.clest
        return owner, self.speed_counter if mine else self.enemy_speed_counter, owner.speed_threshold or (SEEKER_SPEED_THRESHOLD if mine else ENEMY_SPEED_THRESHOLD), gap

    def advance_speed(self):
        """At round end, only the leading side gains the speed gap.
        Clest and enemies each retain their own progress; enemies share one
        counter. Excess carries over, at most one bonus per round."""
        owner, progress, need, gap = self.speed_progress()
        if owner is None:
            return
        counter = "speed_counter" if owner is self.clest else "enemy_speed_counter"
        progress += gap
        if owner.speed_threshold is not None and progress >= need and self.extra is None:
            progress -= need
            self.extra = owner
        setattr(self, counter, progress)

    def announce_extra(self, who):
        """Say that a free turn is a speed bonus, and why it's free."""
        if who is self.clest:
            self.say(f"SPEED BONUS!\nClest moves again.\n"
                     f"{self.enemy.name} hasn't recovered.", "run", OURS)
        else:
            self.say(f"SPEED BONUS!\n{self.enemy.name} moves again.\n"
                     f"Clest hasn't recovered.", "alert", THEIRS)

    # ---- turns
    def play_turn(self, fighter, choose=None):
        """One turn for anyone. choose() gives Clest's menu choice.
        Returns "ran" when Clest got away, else None."""
        self.acting = fighter
        self.cast_this_turn = None
        ran = None
        try:
            lost = self.statuses.skips_turn(fighter)
            if lost:
                self.say(f"{fighter.name} is {lost}\nand loses the turn!", "wait",
                         THEIRS if fighter is self.clest else OURS)
            elif fighter is self.clest:
                ran = self.clest_act(choose() if choose else ATTACK)
            elif fighter is self.pine:
                self.keeper_turn()
            else:
                self.enemy_turn()
        finally:
            self.end_turn(fighter)
        return ran

    def clest_act(self, choice):
        if choice == RUN:
            return "ran" if self.run_away() else None
        if choice == DEFEND:
            self.seeker_defend()
        elif choice == SKILL and self.pending_skill:
            key, self.pending_skill = self.pending_skill, None
            self.seeker_skill(key)
        else:
            self.seeker_attack()
        return None

    def end_turn(self, fighter):
        self.statuses.end_turn(fighter)
        if fighter is self.clest and not getattr(self, "_bonus_action", False):
            for key in list(self.cooldowns):
                if key != self.cast_this_turn and self.cooldowns[key] > 0:
                    self.cooldowns[key] -= 1
        self.acting = None

    def finish(self):
        """The battle is over: every status and its mods go away."""
        for foe, name, saved in self.persistent_effects:
            if not self.statuses.has(foe, name):
                saved.pop(name, None)
        self.persistent_effects.clear()
        self.statuses.clear()

    # ---- Clest
    def attack_cost(self):
        """Base SP of an ordinary attack with the equipped weapon."""
        base = HEAVY_ATTACK_SP if self.clest.weapon.cls in HEAVY_ATTACK_CLASSES else LIGHT_ATTACK_SP
        return max(0, round(self.game.mods.apply("combat.attack_sp", base,
                                                 self.ctx(weapon=self.clest.weapon.name))))

    def can_attack(self):
        return self.clest.now("SP") >= self.attack_cost()

    def can_defend(self):
        return not self.statuses.has(self.clest, "Berserk")

    def skill_problem(self, key):
        import battle_skills
        return battle_skills.why_not(self, key)

    def seeker_skill(self, key):
        import battle_skills
        if not self.thorn_action():
            return
        problem = self.skill_problem(key)
        if problem:
            self.say(problem, "wait", QUIET)
            return
        battle_skills.use(self, key)

    def thorn_action(self):
        if getattr(self.enemy, "skill", None) == "Thorny Battlefield" and self.clest.alive:
            self.impact(self.clest)
            dmg = self.damage(self.enemy, self.clest, 2, kind="thorns")
            self.report_incoming_hit(self.clest, dmg, "Thorny Battlefield")
        return self.clest.alive

    def seeker_defend(self):
        if not self.can_defend():
            self.say("Berserk!\nClest won't defend.", "alert", OUR_MISS)
            return self.seeker_attack()
        if not self.thorn_action():
            return
        self.clest.change("SP", DEFEND_SP)
        self.defend_sp_lost = 0
        self.defending = True
        self.say(f"Clest braces\n+{DEFEND_SP} SP", "defend", OURS)

    def seeker_attack(self):
        c = self.clest
        if not self.thorn_action():
            return 0
        if not getattr(self, "_prepaid_sp", False):
            cost = self.attack_cost() + self.rng.randint(-1, 1)
            c.change("SP", -max(0, min(cost, c.now("SP"))))
        if not self.enemy.alive or not self.hits(c, self.enemy):
            self.say("Clest misses!", "miss", OUR_MISS)
            return 0
        crit = self.crits(c, self.enemy)
        self.impact(self.enemy)
        dmg = self.damage(c, self.enemy, c.atk, crit=crit)
        strike = "CRITICAL HIT!" if crit else "Clest strikes!"
        self.say(f"{strike}\n{self.enemy.name} -{dmg} HP", "attack", OURS)
        return dmg

    def run_away(self):
        if not self.can_run:
            self.say("There is no escape from this ambush!", "run", OUR_MISS)
            return False
        if not self.thorn_action():
            return False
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
        p = self.pine
        if spell not in p.spells:
            return False
        s = SPELLS[spell]
        if p.now("MP") < s["mp"]:
            self.say(f"Pine is out\nof mana for <{spell}>.", "wait", QUIET)
            return
        p.change("MP", -s["mp"])
        if "ward" in s:
            self.ward = s["ward"]
            self.say(f"Pine: <Ward>!\nWard {self.ward}/15", "defend", "cyan")
        elif "regen" in s:
            self.regen += s["regen"]
            self.say(f"Pine: <{spell}>!\nClest Regen x{self.regen}",
                     [spell, "heal"], OURS)
        elif "heal" in s:
            target = target or self.clest
            got = self.heal(target, s["heal"], spell)
            self.say(f"Pine: <{spell}>!\n{target.name} +{got} HP",
                     [spell, "heal"], OURS)
        else:
            lo, hi = s["damage"]
            self.impact(self.enemy)
            dmg = self.damage(p, self.enemy, self.rng.randint(lo, hi),
                              kind="spell")
            self.say(f"Pine: <{spell}>!\n{self.enemy.name} -{dmg} HP",
                     [spell, "spell"], OURS)

    def use_item(self, item, target=None):
        target = target or self.clest
        if not self.game.bag.take(item):
            self.say(f"No {item}\nleft.", "wait", QUIET)
            return
        got = self.heal(target, BATTLE_ITEMS[item], item)
        self.say(f"Pine: {item}\n{target.name} +{got} HP",
                 [item.replace(" ", "_"), "item"], OURS)

    def estimate_attack_damage(self, attacker, defender, ward=0.0):
        """Expected damage conditional on landing, without applying a hit
        or consuming RNG, HP, SP, or Ward. Mirrors ordinary damage math."""
        total = 0.0
        for offset in (-1, 0, 1):
            raw = max(1.0, float(attacker.atk) + offset)
            raw = max(0.0, float(self.game.mods.apply(
                "combat.damage", raw,
                self.ctx(attacker=attacker.name, defender=defender.name, kind="attack"))))
            remaining = max(0.0, raw - ward)
            if remaining:
                reduced = max(0.0, remaining - defender.defense)
                reduced *= 1.0 - min(100.0, max(0.0, defender.resistance)) / 100.0
                total += max(1, weapons.floor(reduced))
        return total / 3.0

    def keeper_assess(self):
        """Estimate how long the enemy can survive and how much danger
        Clest is in. This is a heuristic, not a prediction of RNG."""
        c, e = self.clest, self.enemy
        def actions(fighter, other):
            return (1.0 + max(0.0, fighter.spd - other.spd) / fighter.speed_threshold
                    if fighter.speed_threshold else 1.0)
        clest_actions = actions(c, e)
        enemy_actions = actions(e, c)
        dealt = self.estimate_attack_damage(c, e) * self.hit_chance(c, e)
        rounds = max(1.0, e.now("HP") / max(1.0, dealt * clest_actions))
        incoming = self.estimate_attack_damage(e, c)
        current_hit = self.estimate_attack_damage(e, c, self.ward)
        ward_hit = self.estimate_attack_damage(e, c, SPELLS["Ward"]["ward"])
        # The enemy sends 25% of its attacks at a living Pine instead.
        per_round = incoming * self.hit_chance(e, c) * enemy_actions * (
            0.75 if self.pine.alive else 1.0)
        thorn = 2.0 if getattr(e, "skill", None) == "Thorny Battlefield" else 0.0
        per_round += thorn * clest_actions
        # The next hit matters particularly if it could down Clest.
        # A spent enemy normally rests, though thorns remain active.
        immediate = (current_hit if e.now("SP") >= ENEMY_ATTACK_SP else 0.0) + thorn
        # Regen reduces projected attrition, but never preempts an
        # emergency Ward when another hit could be fatal.
        net_loss = max(0.0, (per_round - self.regen * REGEN_PER_STACK) * rounds)
        ward_value = max(0.0, current_hit - ward_hit) + (thorn if self.ward < thorn else 0.0)
        return {"rounds": rounds, "immediate": immediate, "net_loss": net_loss,
                "ward_value": ward_value}

    def keeper_turn(self):
        """Resolve an explicit queued order, otherwise wait."""
        if not self.pine.alive:
            return
        order, self.order = self.order, None
        if order is None:
            if self.hold:
                self.say("Pine holds.", "wait", QUIET)
                return
            self.say("Pine waits.", "wait", QUIET)
            return
        kind, what = order
        if kind == "spell":
            if what in self.pine.equipped_spells():
                self.cast(what)
            else:
                self.say("That spell is not equipped.", "wait", QUIET)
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
            self.statuses.after_enemy_attack(target, landed=False)
            return None
        self.impact(target)
        dmg = self.damage(e, target, e.atk)
        defended = target is self.clest and self.defending
        self.report_incoming_hit(target, dmg, f"{e.name} hits!", defended)
        self.statuses.after_enemy_attack(target, landed=True)
        return target

    # ---- results
    def roll_drops(self):
        got = {}
        for item, (chance, most) in self.enemy.drops.items():
            if self.rng.random() < chance:
                got[item] = self.rng.randint(1, most)
        # quests/skills can change drops (fn mods on a dict)
        got = self.game.mods.apply("combat.drops", got,
                                    self.ctx(enemy=self.enemy.name))
        if self.enemy.name == "Rock Sprite":
            got["Rock Essence"] = 1
            if self.game.rock_hunt_active():
                if self.game.rock_quest_kills < 3:
                    got.pop("Lesser Golem Core", None)
                elif self.game.rock_quest_kills == 3:
                    got["Lesser Golem Core"] = 1
        return got


# ---------------------------------------------------------------- screen

ATTACK, RUN, DEFEND, SKILL = -10, -11, -12, -13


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
        title = getattr(battle.enemy, "skill", None) or "Battle"
        if getattr(battle.enemy, "starred", False) and len(
                f"{enemy_label(battle.enemy.name)}  Lv {battle.enemy.level}") > mid_w - 2 - self.pr_w - 1:
            title += f"  Lv {battle.enemy.level}"
        self.big = tui.Panel(screen, x, y, mid_w, h - pine_h, title=title,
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
        import skill_panel
        self.skills = skill_panel.SkillPanel(screen, battle, self.skills_layout,
                                             info=game_screen.info)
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

    @property
    def playout_rate(self):
        return 3 if getattr(self, "fast_playout", getattr(self.b.game, "fast_playout", False)) else 1

    def toggle_fast(self):
        self.fast_playout = self.playout_rate == 1
        self.b.game.fast_playout = self.fast_playout
        tui.sfx("select")

    def playout_wait(self, duration):
        """Advance animation time and defer the cheat menu until the action ends."""
        if not getattr(self, "automatic", False):
            time.sleep(duration)
            return
        remaining = duration
        last = time.monotonic()
        while remaining > 0:
            key = tui.poll_key()
            if key == "f1":
                self._cheat_pending = True
            elif key and key.lower() == "f":
                self.toggle_fast()
            time.sleep(min(0.015, remaining / self.playout_rate))
            now = time.monotonic()
            remaining -= (now - last) * self.playout_rate
            last = now

    def impact(self, target):
        """A beat before a hit. The hit itself (sound, shake, bars dropping)
        lands together with the start of the next message."""
        self.scr.render()
        self.playout_wait(HIT_DELAY)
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
            self._next_at += 1 / (TYPE_SPEED * getattr(self, "playout_rate", 1))
            self._talk += 1
            if self._talk % 2:
                tui.sfx("talk")
        self._draw_log()
        return True

    def _draw_log(self):
        p = self.big
        self.log.draw(p, self.log_top, self.log_rows)
        if not self.typing and not getattr(self, "automatic", False):
            # finished: a little marker says "press a key"
            p.write(self.log_top + self.log_rows - 1, "›", fg="yellow",
                    col=p.iw - 2, bold=True)

    def say(self, text, icon="wait", color=QUIET):
        """Type a log entry and automatically advance during playout."""
        with self.scr.lock:
            self.log.add(text, icon, color)
            self.log.shown = 0
            self._next_at = time.monotonic()
            self.draw()          # bars drop now...
            self._start_pops()   # ...the numbers pop...
            self._land_hit()     # ...with the sound and shake, as typing starts
        if getattr(self, "automatic", False):
            while self.typing:
                self.playout_wait(0.025)
                self.scr.tick()
            self.playout_wait(0.30)
            return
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
            label = enemy_label(e.name)
            name = f"{label}  Lv {e.level}"
            room = p.iw - pw - 1
            if getattr(e, "starred", False) and len(name) > room:
                name = label
            p.write(0, " " * (p.iw - pw))
            p.write(0, name, fg="yellow" if getattr(e, "starred", False) else "red", bold=True,
                    col=max(0, room - len(name)))
            self._labels(p, e, self.enemy_bars)
            # log in the middle
            self._draw_log()
            # Clest
            p.write(self.clest_row, " " * p.iw)
            p.write(self.clest_row, "Clest", fg="yellow", bold=True,
                    col=pw + 2)
            import battle_skills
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
            room_left = max(0, room - len(name) - 2)   # left of its name
            foe = battle_skills.status_line(b, e, room_left)
            if foe:
                p.write(0, foe, fg="magenta", col=0)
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
            if getattr(self, "skills", None):
                self.skills.draw()

    SEEKER_MENU_ROWS = 6    # Attack, Defend, Skill, Run, a gap, Command

    def skills_layout(self, cols, rows):
        """The free space under Clest's menu, one row below it."""
        x, y, w, h = self.gs._cols(cols, rows)["actions"]
        top = self.SEEKER_MENU_ROWS + 2 + 1
        return x, y + top, w, max(1, h - top)

    def close(self):
        self.big.close()
        self.pine_box.close()
        self.skills.close()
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
                    self.say(f"Pine will cast\n<{name}>.", "wait", QUIET)
                    return -1
                return run
            tui.Menu(self.scr, 6, 9, 26, len(b.pine.equipped_spells()) + 3, title="Spell",
                     layout=self.gs.popup_layout(6, 9, 26, len(b.pine.equipped_spells()) + 3),
                     border_color="cyan", desc_panel=self.gs.info,
                     options=[tui.ItemOption(f"<{n}>", f"{s['mp']} MP", fn=pick(n),
                                             rarity=s["rarity"], desc=s["desc"],
                                             enabled=b.pine.now("MP") >= s["mp"])
                              for n in b.pine.equipped_spells() for s in (SPELLS[n],)] +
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

    def skill_menu(self):
        """Move the cursor into the skill panel. Returns SKILL or None."""
        key = self.skills.run()
        self.draw()
        if key is None:
            return None
        self.b.pending_skill = key
        return SKILL

    def seeker_menu(self):
        b = self.b
        cost = b.attack_cost()
        def attack():
            if not b.can_attack():
                tui.sfx("error")
                self.say(f"Too winded!\nNeeds {cost} SP.", "wait", QUIET)
                return None
            return ATTACK

        def defend():
            if not b.can_defend():
                tui.sfx("error")
                self.say("Berserk!\nClest won't defend.", "wait", QUIET)
                return None
            return DEFEND

        equipped = b.clest.equipped()
        opts = [
            tui.Option("Attack", attack, desc=f"Strike. Uses {cost - 1}-{cost + 1} SP.",
                       details=f"Not possible under {cost} SP."),
            tui.Option("Skill", self.skill_menu, enabled=bool(equipped),
                       desc="Use an equipped skill." if equipped else "No skills equipped.",
                       details=f"{len(equipped)} of {b.clest.skill_slots()} slots used. "
                               "Change the loadout at the Lotus."),
            tui.Option("Defend", defend,
                       desc=f"Brace and catch your breath. +{DEFEND_SP} SP.",
                       details=f"Each hit costs {DEFEND_HIT_SP} SP, "
                               f"up to {DEFEND_SP_CAP} SP per Defend."),
            tui.Separator(),
            tui.Option("Command", lambda: self.command_menu(),
                       desc="Give Pine an order.",
                       details="Doesn't use Clest's turn."),
            # (owner's order: Attack, Skill, Defend, gap, Command; Run kept last)
            tui.Option("Run", lambda: RUN, enabled=b.can_run,
                       desc="Try to get away." if b.can_run else "Cannot flee an ambush in your sleep.",
                       details="Easier if Clest is faster than the enemy." if b.can_run else ""),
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
        """Stats and both sides' retained speed counters. Any key closes it."""
        import battle_skills
        b = self.b
        c, e = b.clest, b.enemy
        pct = lambda ch: f"{round(ch * 100)}%"
        num = lambda v: f"{v:g}" if isinstance(v, float) else str(v)
        rows = [
            ("Level", "-", num(e.level)),
            ("HP", f"{c.now('HP')}/{c.most('HP')}",
             f"{e.now('HP')}/{e.most('HP')}"),
            ("SP", f"{c.now('SP')}/{c.most('SP')}",
             f"{e.now('SP')}/{e.most('SP')}"),
            ("Weapon", c.weapon.name, "-"),
            ("Attack", num(c.atk), num(e.atk)),
            ("Speed", num(round(c.spd, 2)), num(round(e.spd, 2))),
            ("Speed counter", f"{b.speed_counter:g}/{c.speed_threshold or SEEKER_SPEED_THRESHOLD}",
             f"{b.enemy_speed_counter:g}/{e.speed_threshold or ENEMY_SPEED_THRESHOLD}"),
            ("DEF", num(c.defense), num(e.defense)),
            ("RES", f"{c.resistance:g}%", f"{e.resistance:g}%"),
            ("ACC", num(c.accuracy_rating), num(e.accuracy_rating)),
            ("EVA", num(c.evasion), num(e.evasion)),
            ("Hit chance", pct(b.hit_chance(c, e)), pct(b.hit_chance(e, c))),
            ("Crit chance", pct(b.crit_chance(c, e)), pct(b.crit_chance(e, c))),
            ("Effects", battle_skills.status_line(b, c, 15) or "-",
             battle_skills.status_line(b, e, 16) or "-"),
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
    def check_result(self):
        """Either party member going down ends the encounter immediately."""
        b = self.b
        if b.result is not None:
            return
        fallen = next((f for f in (b.clest, b.pine) if not f.alive), None)
        if fallen:
            b.result = "lose"
        elif not b.enemy.alive:
            b.result = "win"
            tui.sfx("victory")
            self.say(f"{b.enemy.name}\ndefeated!", "win", OURS)

    def run(self):
        b = self.b
        for line in b.opening_lines:         # humans: the warning, etc.
            text, color = line if isinstance(line, tuple) else (line, THEIRS)
            self.say(text, "alert", color)
        if getattr(b.enemy, "skill", None):
            self.say(f"{b.enemy.name}\n{b.enemy.skill}!", "alert", THEIRS)
        elif not b.opening_lines:
            self.say(f"{b.enemy.name}\nblocks the way!", "alert", THEIRS)
        b.opening_effects()
        self.check_result()
        try:
            if b.opening == "ambush" and b.result is None:   # a free hit
                b.play_turn(b.enemy, self.seeker_menu)
                self.draw()
                self.check_result()
            while b.result is None:
                for f in b.order_of_turns():
                    if b.result or not f.alive:
                        continue
                    if b.play_turn(f, self.seeker_menu) == "ran":
                        break
                    self.draw()
                    self.check_result()
                if b.result == "lose":
                    break
                if b.result is None:
                    b.end_round()
                    self.draw()
                    self.check_result()
                while b.extra and b.result is None:      # a free turn
                    who, b.extra = b.extra, None
                    b.announce_extra(who)
                    tui.sfx("speed" if who is b.clest else "speed_foe")
                    b.play_turn(who, self.seeker_menu)
                    self.draw()
                    self.check_result()
        finally:
            b.finish()
        if b.result != "lose":
            time.sleep(0.4)
        return b.result
