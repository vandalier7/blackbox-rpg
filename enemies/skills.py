"""Enemy skill definitions and handlers."""

import combat
import weapons
from statuses import POISON_CAP

RED, MISS_COLOR, GOOD = combat.THEIRS, combat.THEIR_MISS, combat.OURS

class EnemySkill:
    def __init__(self, name, sp, cooldown, weight, do, when=None, once=False, desc=""):
        self.name, self.sp, self.cooldown, self.weight = name, sp, cooldown, weight
        self.do, self.when, self.once, self.desc = do, when, once, desc


def _state(b):
    st = getattr(b, "_foe", None)
    if st is None:
        st = b._foe = {"turn": 0, "ready": {}, "used": set(), "reflect": 0}
    return st


def hp_frac(f):
    return f.now("HP") / max(1, f.most("HP"))


def strike(b, skill, mult=1.0, pierce=False, sure=False, target=None, acc=1.0):
    """One hit of an enemy skill: an ordinary attack's rules (variation,
    Ward, DEF, RES, Defend, Riposte/Counterguard/Deflect), times mult.
    Returns the damage, or None on a miss."""
    e = b.enemy
    target = target or b.clest
    if not target.alive or not e.alive:
        return None
    if not sure and b.rng.random() >= b.hit_chance(e, target) * acc:
        b.say(f"{skill.name}!\n{e.name} misses {target.name}!", "miss", MISS_COLOR)
        b.statuses.after_enemy_attack(target, landed=False)
        return None
    b.impact(target)
    dmg = b.damage(e, target, e.atk * mult, pierce=pierce)
    defended = target is b.clest and b.defending
    b.report_incoming_hit(target, dmg, f"{skill.name}!", defended)
    b.statuses.after_enemy_attack(target, landed=True)
    return dmg


def inflict(b, name, holder, turns, clock="own", text=None, **data):
    """Start a status on someone with a log line. Poisoned stacks."""
    old = b.statuses.get(holder, name)
    if name == "Poisoned" and old:
        # Stacking bypasses StatusBook.add and its normal feedback hooks.
        fx = getattr(b, "fx", None)
        fx = fx if getattr(fx, "full", False) else None
        if fx:
            fx.hold(holder)
        old.data["stacks"] = min(POISON_CAP, old.data["stacks"] + data.get("stacks", 1))
        old.turns = max(old.turns, turns)
        s = old
        if fx:
            fx.on_status(holder, name)
    else:
        if name == "Poisoned":
            data.setdefault("stacks", 1)
        s = b.statuses.add(name, holder, turns, clock, **data)
    if s is None:
        b.say(f"{holder.name}\nresists {name}!", "defend", GOOD)
        return None
    if name == "Poisoned":
        text = text or f"{holder.name} is Poisoned" + (f" x{s.data['stacks']}" if s.data["stacks"] > 1 else "") + "!"
    b.say(text or f"{holder.name}\nis {name}!", "alert", RED)
    return s



# Squad targeting and status passives wrap these functions at installation.
def _strike(*args, **kwargs):
    from . import ai
    return ai.strike(*args, **kwargs)


def _inflict(*args, **kwargs):
    from . import ai
    return ai.inflict(*args, **kwargs)


def _self(name, turns, text, **data):
    """A skill that only buffs the enemy."""
    def do(b, skill):
        b.statuses.add(name, b.enemy, turns, "own", **data)
        b.say(f"{skill.name}!\n{b.enemy.name} {text}", "alert", RED)
    return do


def _hit_then(status, turns, clock="own", mult=1.0, chance=1.0, **data):
    """Hit; if it lands (and the chance roll passes), inflict a status."""
    def do(b, skill):
        if _strike(b, skill, mult) is not None and b.clest.alive and b.rng.random() < chance:
            _inflict(b, status, b.clest, turns, clock, **data)
    return do


def _debuff(status, turns, clock="own", text=None, **data):
    """No damage: a status on Clest, if it gets past her (uses hit chance)."""
    def do(b, skill):
        if b.rng.random() >= b.hit_chance(b.enemy, b.clest):
            b.say(f"{skill.name}!\nClest avoids it.", "miss", MISS_COLOR)
            return
        b.say(f"{skill.name}!", "alert", RED)
        _inflict(b, status, b.clest, turns, clock, text=text, **data)
    return do


def _multi(hits, mult, pierce=False):
    def do(b, skill):
        for _ in range(hits):
            if not b.clest.alive:
                break
            _strike(b, skill, mult, pierce=pierce)
    return do


def _clamp(b, skill):
    e = b.enemy
    got = b.heal(e, weapons.floor(e.most("HP") * 0.10), skill.name)
    b.statuses.add("Guarded", e, 1, "own", cut=0.60)
    b.say(f"{skill.name}!\n{e.name} shuts tight" + (f", +{got} HP" if got else "") + ".",
          "defend", RED)


def _burst(b, skill):
    e = b.enemy
    b.say(f"{skill.name}!\n{e.name} swells up...", "alert", RED)
    _strike(b, skill, 2.0, sure=True)
    e.change("HP", -e.now("HP"))      # it pops: the battle is won
    b.changed(e, -1)


def _drain(b, skill):
    c, e = b.clest, b.enemy
    if b.rng.random() >= b.hit_chance(e, c):
        b.say(f"{skill.name}!\nClest avoids it.", "miss", MISS_COLOR)
        return
    took = min(c.now("SP"), 12)       # PLACEHOLDER
    c.change("SP", -took)
    e.change("SP", took)
    got = b.heal(e, took, skill.name)
    b.say(f"{skill.name}!\nClest -{took} SP" + (f", {e.name} +{got} HP" if got else ""),
          "spell", RED)


def _ambush(b, skill):
    _strike(b, skill, 1.8)


def _brandish(b, skill):
    b.say(f"{skill.name}!\nIt holds Ori's body up\nbetween them.", "alert", RED)
    _inflict(b, "Hesitant", b.clest, 2, text="Clest hesitates.\nHalf damage for 2 turns.")


def _constriction(b, skill):
    old = b.enemy.attack_effect
    try:
        b.enemy.attack_effect = "Constriction"
        landed = _strike(b, skill, 0.8, target=b.clest)
    finally:
        b.enemy.attack_effect = old
    if landed is not None and b.clest.alive:
        b.enemy.constriction_pending = True
        _inflict(b, "Stunned", b.clest, 1, constriction=True,
                 text="Clest is pinned!\nStunned for 1 turn.")


def tick_constriction(b):
    """The hold consumes the whole turn without another cast or stun."""
    e, st = b.enemy, _state(b)
    e.constriction_pending = False
    st["turn"] += 1
    st["ready"]["constriction"] = st["turn"] + SKILLS["constriction"].cooldown + 1
    old = e.attack_effect
    try:
        e.attack_effect = "Constriction"
        b.impact(b.clest)
        b.damage(e, b.clest, e.atk * 0.8)
        finish = getattr(getattr(b, "fx", None), "finish_constriction", None)
        if finish:
            finish()
    finally:
        e.attack_effect = old


def _root_slam(b, skill):
    if _strike(b, skill, 1.3) is not None and b.clest.alive:
        if b.statuses.add("Stunned", b.clest, 1):
            b.say("Clest\nis Stunned!", "alert", RED)
        else:
            b.say("Clest stands firm!", "defend", GOOD)


def _tidal_lash(b, skill):
    _strike(b, skill, 0.9, target=b.clest)
    if b.pine.alive:
        _strike(b, skill, 0.6, target=b.pine)


def _toxic_bloom(b, skill):
    b.say(f"{skill.name}!\nToxic spores fill the air.", "alert", RED)
    _inflict(b, "Poisoned", b.clest, 3, "round", stacks=2, dmg=3)


def _swallow(b, skill):
    e = b.enemy
    if _strike(b, skill, 1.0) is not None:
        got = b.heal(e, weapons.floor(e.most("HP") * 0.12), skill.name)
        if got:
            b.say(f"{e.name}\ngulps, +{got} HP", "heal", RED)


def _dive(b, skill):
    _strike(b, skill, 2.0, acc=0.75)       # big, but a worse chance to land


def _quake(b, skill):
    if _strike(b, skill, 0.8) is not None and b.clest.alive and b.rng.random() < 0.4:
        if b.statuses.add("Stunned", b.clest, 1):
            b.say("Clest\nis Stunned!", "alert", RED)


def _firestorm(b, skill):
    if _strike(b, skill, 1.2) is not None and b.clest.alive:
        _inflict(b, "Burning", b.clest, 3, "round", dmg=3)


def _rekindle(b, skill):
    e = b.enemy
    got = b.heal(e, weapons.floor(e.most("HP") * 0.30), skill.name)
    b.say(f"{skill.name}!\n{e.name} flares up, +{got} HP", "heal", RED)


def _fire_breath(b, skill):
    if _strike(b, skill, 1.3, pierce=True) is not None and b.clest.alive:
        _inflict(b, "Burning", b.clest, 3, "round", dmg=4)


def _enrage(b, skill):
    b.statuses.add("Enraged", b.enemy, 99, "own", mul=1.3)   # rest of the battle
    b.say(f"{skill.name}!\n{b.enemy.name} is Enraged!", "alert", RED)


def _no(name):
    return lambda b, e: not b.statuses.has(b.clest, name)


def _no_self(name):
    return lambda b, e: not b.statuses.has(e, name)


def _below(frac):
    return lambda b, e: hp_frac(e) < frac


S = EnemySkill
SKILLS = {   # name, SP, cooldown (its own turns), AI weight, handler, condition
    "needle_volley": S("Needle Volley", 10, 2, 3, _multi(3, 0.45),
                       desc="3 hits at 45% ATK."),
    "pollen_haze": S("Pollen Haze", 8, 4, 2, _debuff("Sapped", 2), _no("Sapped"),
                     desc="Sapped for 2 of Clest's turns."),
    "brandish": S("Brandish", 10, 4, 3, _brandish,
                  lambda b, e: not any(b.statuses.has(b.clest, k) for k in ("Hesitant", "Stunned")),
                  desc="Holds Ori up as a shield. Clest deals half damage for 2 turns."),
    "constriction": S("Constriction", 18, 6, 3, _constriction, _no("Stunned"),
                       desc="80% ATK. On hit, stuns for 1 turn and deals 80% ATK again in place of the next turn."),
    "rooting_vines": S("Rooting Vines", 8, 4, 2, _debuff("Rooted", 2), _no("Rooted"),
                       desc="Prevents escape for 2 turns."),
    "bark_skin": S("Bark Skin", 8, 4, 2, _self("Hardened", 2, "hardens. DEF +4.", **{"def": 4}),
                   _no_self("Hardened"), desc="DEF +4 for 2 turns."),
    "kick_dust": S("Kick Dust", 8, 3, 2, _debuff("Dazzled", 2), _no("Dazzled"),
                   desc="Dazzled for 2 turns."),
    "burrow": S("Burrow", 6, 4, 2, _self("Evasive", 1, "burrows. EVA up!", mul=3.0),
                _no_self("Evasive"), desc="EVA x3 for 1 turn."),
    "cinder_spit": S("Cinder Spit", 10, 3, 3, _hit_then("Burning", 3, "round", 0.8, dmg=2),
                     desc="80% ATK hit; Burning 2/round for 3 rounds."),
    "flare": S("Flare", 8, 4, 2, _debuff("Dazzled", 2), _no("Dazzled"),
               desc="Dazzled for 2 turns."),
    "sand_toss": S("Sand Toss", 8, 3, 2, _debuff("Dazzled", 2), _no("Dazzled"),
                   desc="Dazzled for 2 turns."),
    "scuttle": S("Scuttle", 6, 3, 2, _self("Evasive", 1, "scuttles sideways. EVA up!", mul=2.0),
                 _no_self("Evasive"), desc="EVA x2 for 1 turn."),
    "clamp_shut": S("Clamp Shut", 10, 4, 3, _clamp, _below(0.6),
                    desc="Below 60% HP: heals 10%, takes 60% less damage for 1 turn."),
    "pinch": S("Pinch", 10, 2, 3, lambda b, s: _strike(b, s, 1.1, pierce=True),
               desc="110% ATK, ignores DEF."),
    "shell_bash": S("Shell Bash", 14, 3, 3, _hit_then("Stunned", 1, mult=1.2, chance=0.35),
                    desc="120% ATK; 35% chance to Stun."),
    "brine_spray": S("Brine Spray", 10, 4, 2, _debuff("Slowed", 3, spd=30), _no("Slowed"),
                     desc="Slowed (SPD -30) for 3 turns."),
    "spore_cloud": S("Spore Cloud", 10, 3, 3, _debuff("Poisoned", 3, "round", dmg=3),
                     desc="Poisoned (3/round per stack, stacks to 3) for 3 rounds."),
    "burst": S("Burst", 0, 0, 99, _burst, _below(0.3), once=True,
               desc="Below 30% HP: a sure hit at 200% ATK, then it pops (dies)."),
    "drain_vigor": S("Drain Vigor", 6, 3, 3, _drain, lambda b, e: b.clest.now("SP") > 0,
                     desc="Takes up to 12 SP from Clest; heals that much."),
    "flicker": S("Flicker", 6, 3, 2, _self("Evasive", 1, "flickers. EVA up!", mul=2.0),
                 _no_self("Evasive"), desc="EVA x2 for 1 turn."),
    "ambush": S("Ambush", 0, 99, 99, _ambush, lambda b, e: _state(b)["turn"] == 1, once=True,
                desc="Its first turn only: 180% ATK."),
    "thorn_armor": S("Thorn Armor", 12, 4, 4, _self("Thorn Armor", 3, "bristles with thorns.", frac=0.3),
                     _no_self("Thorn Armor"), desc="3 turns: 30% of each hit Clest lands comes back to her."),
    "root_slam": S("Root Slam", 16, 4, 3, _root_slam, desc="130% ATK and Stuns."),
    "toxic_spittle": S("Toxic Spittle", 10, 3, 3, _hit_then("Poisoned", 3, "round", 0.7, dmg=3),
                       desc="70% ATK; Poisoned."),
    "croak": S("Croak", 8, 5, 2, _self("Enraged", 2, "croaks. Enraged!", mul=1.3),
               _no_self("Enraged"), desc="Damage x1.3 for 2 turns."),
    "quill_volley": S("Quill Volley", 12, 2, 3, _multi(4, 0.35), desc="4 hits at 35% ATK."),
    "hide_in_reeds": S("Hide in Reeds", 6, 4, 2, _self("Evasive", 2, "hides in the reeds.", mul=2.0),
                       _no_self("Evasive"), desc="EVA x2 for 2 turns."),
    "toxic_bloom": S("Toxic Bloom", 16, 4, 3, _toxic_bloom, desc="Poisoned x2 (3/round per stack)."),
    "tidal_lash": S("Tidal Lash", 14, 3, 3, _tidal_lash, desc="90% ATK on Clest and 60% on Pine."),
    "swallow": S("Swallow", 12, 4, 3, _swallow, _below(0.5),
                 desc="Below 50% HP: 100% ATK hit; heals 12% max HP if it lands."),
    "dive": S("Dive", 12, 2, 3, _dive, desc="200% ATK at 75% of its usual hit chance."),
    "gale": S("Gale", 8, 4, 2, _debuff("Slowed", 2, spd=30), _no("Slowed"), desc="Slowed for 2 turns."),
    "tailwind": S("Tailwind", 10, 3, 3, _self("Hasted", 3, "rides the wind. SPD +40!", spd=40),
                  _no_self("Hasted"), desc="SPD +40 for 3 turns."),
    "harden": S("Harden", 8, 4, 2, _self("Hardened", 2, "hardens. DEF +6.", **{"def": 6}),
                _no_self("Hardened"), desc="DEF +6 for 2 turns."),
    "quake": S("Quake", 14, 3, 3, _quake, desc="80% ATK; 40% chance to Stun."),
    "glass_shell": S("Glass Shell", 8, 4, 2, _self("Hardened", 2, "glazes over. DEF +6.", **{"def": 6}),
                     _no_self("Hardened"), desc="DEF +6 for 2 turns."),
    "shard_spray": S("Shard Spray", 12, 2, 3, _multi(3, 0.45, pierce=True),
                     desc="3 hits at 45% ATK that ignore DEF."),
    "firestorm": S("Firestorm", 18, 3, 3, _firestorm, desc="120% ATK; Burning 3/round."),
    "rekindle": S("Rekindle", 0, 0, 99, _rekindle, _below(0.4), once=True,
                  desc="Once, below 40% HP: heals 30% max HP."),
    "molten_trail": S("Molten Trail", 10, 3, 3, _hit_then("Burning", 3, "round", 0.9, dmg=4),
                      desc="90% ATK; Burning 4/round."),
    "slag_armor": S("Slag Armor", 8, 4, 2, _self("Hardened", 2, "crusts over. DEF +8.", **{"def": 8}),
                    _no_self("Hardened"), desc="DEF +8 for 2 turns."),
    "hex": S("Hex", 10, 4, 3, _debuff("Weakened", 3), _no("Weakened"), desc="Weakened for 3 turns."),
    "sulfur_puff": S("Sulfur Puff", 8, 4, 2, _debuff("Sapped", 2), _no("Sapped"),
                     desc="Sapped for 2 turns."),
    "fire_breath": S("Fire Breath", 20, 3, 3, _fire_breath,
                     desc="130% ATK ignoring DEF; Burning 4/round."),
    "wing_buffet": S("Wing Buffet", 10, 3, 2, _hit_then("Slowed", 2, mult=0.8, spd=30),
                     desc="80% ATK; Slowed."),
    "enrage": S("Enrage", 0, 0, 99, _enrage, _below(0.5), once=True,
                desc="Once, below 50% HP: damage x1.3 for the rest of the battle."),
}
del S
