"""testcontent/enemies.py - new enemies and their skills for the TEST BUILD.

Nothing here touches game.py or combat.py. testing.py calls install() once
and from then on, in that process only:

  * the new enemies are in combat.ENEMIES (and their drops in ITEMS),
  * an enemy with a "kit" picks between its skills and an ordinary attack
    on its turn; enemies without a kit (all the old sprites) behave exactly
    as before,
  * the new status effects work through the mod API (mods.py) the same way
    Clest's do: each status adds fn-modifiers under "status:<id>" and
    removes them when it ends (battle_skills.StatusBook).

EVERY NUMBER IN THIS FILE IS A PLACEHOLDER for playtesting: stats, levels,
SP costs, cooldowns, weights, durations, damage multipliers, drop rates.
Enemy crits stay off (COMBAT_DESIGN leaves them undecided).

Where things are
----------------
ENEMIES      name -> stats, the same shape as combat.ENEMIES, plus
                 "kit":    enemy skill keys it can use
                 "traits": passive effects (see TRAITS)
                 "area":   where it's meant to live (documentation only)
SKILLS       enemy skill key -> EnemySkill (cost, cooldown, AI weight,
             condition, handler)
STATUSES     the new status effects and what they do
SPAWNS       patch kind -> {enemy: (lo, hi) encounter rate}, for world.py
MINIBOSSES   starred enemy -> (area, patch kinds); install() places one in
             each of those areas when it's first built (world.py's areas)
DROP_ITEMS   new drop materials -> ITEMS entry

How an enemy with a kit chooses (enemy_turn)
--------------------------------------------
Each skill it can use right now (enough SP, off cooldown, its condition
true) goes in a weighted draw with the ordinary attack (ATTACK_WEIGHT).
Picking the attack runs the game's own enemy turn (attack, or rest when
out of SP). Cooldowns count the enemy's own turns and the cast turn does
not count, like Clest's. A Stunned enemy's lost turn doesn't count either.
"""

import random

import battle_skills
import combat
import weapons

ATTACK_WEIGHT = 3          # PLACEHOLDER: the ordinary attack's AI weight
DOT_KINDS = ("Burning", "Poisoned")
POISON_CAP = 3             # PLACEHOLDER: Poisoned stacks at most this high
RED, MISS_COLOR, GOOD = combat.THEIRS, combat.THEIR_MISS, combat.OURS

# ================================================================ statuses
# All PROPOSED. "turns" in a skill's call; the clock decides what a turn is
# (battle_skills: "own" = the holder's own turns, "round" = end of round).

STATUSES = {
    # on Clest
    "Dazzled":  "Clest's hit chance x0.7.",
    "Rooted":   "Clest's EVA halved and she can't run.",
    "Slowed":   "Clest's SPD -3 (feeds the speed counter too).",
    "Sapped":   "Clest's attacks cost +1 SP and skills +2 SP.",
    "Weakened": "Clest's BRU and DEX x0.8.",
    "Burning":  "Fixed damage at the end of each round (no DEF/RES); "
                "doesn't stack, a new Burn refreshes it.",
    "Poisoned": "Fixed damage per stack at the end of each round; "
                "stacks to 3.",
    # on enemies (they give themselves these)
    "Hardened": "The enemy's DEF + an amount.",
    "Enraged":  "The enemy's damage x an amount.",
    "Evasive":  "The enemy's EVA x an amount.",
    "Hasted":   "The enemy's SPD + an amount.",
    "Thorn Armor": "Clest takes back part of each hit that lands on it.",
    # "Guarded" (damage cut) and "Stunned" are the game's own and are reused.
}
ENEMY_DEBUFFS = ("Dazzled", "Rooted", "Slowed", "Sapped", "Weakened",
                 "Burning", "Poisoned")

_orig = {}


def _modifiers(book, s):
    """Extra (mod key, fn) pairs for the new statuses, then the game's."""
    name, holder, d = s.name, s.holder.name, s.data
    mine = lambda ctx: ctx.get("who") == holder
    out = []
    if name == "Dazzled":
        out.append(("combat.hit_chance",
                    lambda v, ctx: v * 0.7 if ctx.get("attacker") == holder else v))
    elif name == "Rooted":
        out.append(("stat.evasion", lambda v, ctx: v * 0.5 if mine(ctx) else v))
    elif name == "Slowed":
        out.append(("stat.spd", lambda v, ctx: v - d.get("spd", 3) if mine(ctx) else v))
    elif name == "Sapped":
        out.append(("combat.attack_sp", lambda v, ctx: v + 1))   # only Clest attacks with SP
        out.append(("skill.sp_cost", lambda v, ctx: v + 2))
    elif name == "Weakened":
        out.append(("attr.BRU", lambda v, ctx: v * 0.8 if mine(ctx) else v))
        out.append(("attr.DEX", lambda v, ctx: v * 0.8 if mine(ctx) else v))
    elif name == "Hardened":
        out.append(("stat.defense", lambda v, ctx: v + d["def"] if mine(ctx) else v))
    elif name == "Enraged":
        out.append(("combat.damage",
                    lambda v, ctx: v * d["mul"] if ctx.get("attacker") == holder else v))
    elif name == "Evasive":
        out.append(("stat.evasion", lambda v, ctx: v * d["mul"] if mine(ctx) else v))
    elif name == "Hasted":
        out.append(("stat.spd", lambda v, ctx: v + d["spd"] if mine(ctx) else v))
    elif name == "Thorn Armor":
        def thorns(v, ctx):
            if ctx.get("defender") == holder and ctx.get("kind") in ("attack", "skill") and v > 0:
                b = book.b
                _state(b)["reflect"] += max(1, weapons.floor(v * d["frac"]))
            return v
        out.append(("combat.hp_loss", thorns))
    return out + _orig["modifiers"](book, s)


# ================================================================ enemies

class Foe(combat.Fighter):
    """An enemy whose SPD, EVA, DEF and RES go through the Mods (who = its
    name), so statuses can change them. make_enemy's numbers are the base."""

    def _stat(self, key, attr):
        base = self.__dict__.get(attr, 0)
        game = getattr(self, "game", None)
        return game.mods.apply(key, base, {"who": self.name}) if game else base

    spd = property(lambda s: s._stat("stat.spd", "spd"),
                   lambda s, v: s.__dict__.__setitem__("spd", v))
    evasion = property(lambda s: s._stat("stat.evasion", "evasion"),
                       lambda s, v: s.__dict__.__setitem__("evasion", v))
    defense = property(lambda s: s._stat("stat.defense", "defense"),
                       lambda s, v: s.__dict__.__setitem__("defense", v))
    resistance = property(lambda s: s._stat("stat.resistance", "resistance"),
                          lambda s, v: s.__dict__.__setitem__("resistance", v))


def _foe(name, lv, hp, atk, df, spd, acc, eva, sp, drops, kit, traits=(),
         res=0.0, area="", starred=False, signature=None, desc=""):
    e = {"level": lv, "hp": hp, "atk": atk, "defense": df, "spd": spd,
         "accuracy": acc, "evasion": eva, "sp": sp, "resistance": res,
         "drops": drops, "kit": list(kit), "traits": list(traits),
         "area": area, "desc": desc}
    if starred:
        e.update(starred=True, rarity="Uncommon")
        if signature:
            e["skill"] = signature        # shown as the battle's title
    return e


# For scale: Clest starts at 100 HP, DEF 2, RES 5%, SPD 6-8, EVA 10,
# ATK 18-30 depending on weapon; the old sprites are Lv 1-5 with HP 35-120
# and ATK 9-20. make_enemy adds +2 ATK and +6 HP per level above the
# enemy's lowest. All PLACEHOLDER.
ENEMIES = {
    # ---- starting areas (existing patch kinds)
    "Thistle Bee": _foe("Thistle Bee", (2, 4), 45, 11, 1, 10, 95, 10, 35,
        {"Thistle Down": (0.6, 2), "Sprite Dust": (0.3, 1), "Thorn Barb": (0.15, 1)}, ["needle_volley", "pollen_haze"],
        area="meadow", desc="Stings in volleys; its pollen makes everything cost more."),
    "Bark Sprite": _foe("Bark Sprite", (2, 4), 75, 10, 4, 5, 85, 4, 40,
        {"Bark Chip": (0.6, 2), "Sprite Dust": (0.3, 1), "Amber Resin": (0.1, 1)}, ["rooting_vines", "bark_skin"],
        area="trees", desc="Slow and stubborn. Roots you in place, then hardens."),
    "Dust Sprite": _foe("Dust Sprite", (2, 4), 40, 10, 1, 11, 90, 13, 30,
        {"Fine Dust": (0.5, 2), "Sprite Dust": (0.4, 1), "Flint": (0.3, 1)}, ["kick_dust", "burrow"],
        area="dirt", desc="A lumpy earth sprite. Throws dirt in your eyes and ducks underground."),
    "Ember Sprite": _foe("Ember Sprite", (3, 5), 50, 14, 1, 11, 95, 9, 35,
        {"Ember Ash": (0.6, 2), "Sprite Dust": (0.3, 1), "Ember Glass": (0.03, 1)}, ["cinder_spit", "flare"], ["scorching"],
        area="ash; Ember Ridge vent",
        desc="A spark in a lizard's shape. Its touch can set you Burning."),
    # ---- Saltwind Coast (L3-5)
    "Sand Skitter": _foe("Sand Skitter", (3, 5), 55, 13, 3, 12, 95, 12, 35,
        {"Skitter Claw": (0.5, 2), "Sea Salt": (0.4, 3)}, ["sand_toss", "scuttle"],
        area="sand, dunes", desc="A quick sand lizard that kicks grit in your eyes and dodges."),
    "Tidepool Snapper": _foe("Tidepool Snapper", (3, 5), 85, 15, 5, 6, 90, 5, 40,
        {"Snapper Shell": (0.5, 1), "Kelp": (0.4, 2), "Pond Pearl": (0.1, 1)}, ["clamp_shut", "pinch"],
        res=10, area="tidepool", desc="A snapping turtle. Pulls into its shell; its bite ignores armor."),
    "Saltwind Hermit": _foe("Saltwind Hermit", (5, 5), 190, 20, 6, 6, 100, 5, 60,
        {"Hermit Conch": (1.0, 1), "Kelp": (1.0, 3), "Pond Pearl": (0.5, 1)},
        ["shell_bash", "clamp_shut", "brine_spray"], res=15, area="Saltwind Coast tidepool",
        starred=True, signature="Shell Fortress",
        desc="MINIBOSS. A crab the size of a cart, wearing a wreck."),
    # ---- Hollowroot Weald (L4-6)
    "Spore Puff": _foe("Spore Puff", (4, 6), 60, 14, 1, 7, 90, 6, 35,
        {"Puffcap Spores": (0.5, 1), "Spore Dust": (0.6, 2), "Cap Mushroom": (0.3, 1)}, ["spore_cloud", "burst"],
        area="mushroom", desc="Poisons you, then pops when it's nearly dead."),
    "Glade Wisp": _foe("Glade Wisp", (4, 6), 50, 13, 0, 13, 100, 15, 50,
        {"Wisp Light": (0.4, 1), "Glade Dew": (0.3, 1)}, ["drain_vigor", "flicker"],
        area="glade", desc="A lantern with an eye in it. Steals SP and is hard to pin down."),
    "Thicket Lurker": _foe("Thicket Lurker", (4, 6), 80, 17, 3, 9, 95, 8, 40,
        {"Lurker Hide": (0.5, 1), "Bramble Thorn": (0.4, 2)}, ["ambush", "rooting_vines"],
        area="thicket", desc="A thicket cat. Pounces from cover, then pins you down."),
    "Old Bramblehide": _foe("Old Bramblehide", (6, 6), 230, 21, 5, 5, 95, 4, 60,
        {"Bramble Heart": (1.0, 1), "Thorn Barb": (1.0, 3), "Heartwood": (0.3, 1)},
        ["thorn_armor", "root_slam", "rooting_vines"], area="Hollowroot Weald thicket",
        starred=True, signature="Thorn Armor",
        desc="MINIBOSS. An old thorned treant. Hitting it hurts; standing still hurts more."),
    # ---- Sunken Fen (L5-7)
    "Mire Toad": _foe("Mire Toad", (5, 7), 85, 16, 2, 7, 95, 7, 40,
        {"Toad Gland": (0.5, 1), "Muck Gland": (0.2, 1), "Muddle Residue": (0.5, 2)}, ["toxic_spittle", "croak"],
        area="bog; pond", desc="A spotted bog toad. Poison spit; croaks itself into a rage."),
    "Reed Stalker": _foe("Reed Stalker", (5, 7), 70, 15, 2, 12, 105, 12, 40,
        {"Stalker Quill": (0.5, 2), "Reed Fiber": (0.4, 2)}, ["quill_volley", "hide_in_reeds"],
        area="reeds", desc="A reed that walks. Fires quills from cover: many small hits."),
    "Mire Queen": _foe("Mire Queen", (7, 7), 260, 22, 4, 7, 100, 6, 70,
        {"Queen's Bile": (1.0, 1), "Muck Gland": (1.0, 2), "Swamp Lily": (0.5, 1)},
        ["toxic_bloom", "tidal_lash", "swallow"], area="Sunken Fen bog",
        starred=True, signature="Toxic Bloom",
        desc="MINIBOSS. A bloated bog frog. Poisons both of you and swallows to heal."),
    # ---- Windworn Highlands (L5-7)
    "Crag Hawk": _foe("Crag Hawk", (5, 7), 60, 18, 1, 14, 105, 14, 40,
        {"Hawk Feather": (0.6, 2)}, ["dive", "gale"],
        area="crag, heath", desc="Fast. Big dives that can miss, and winds that slow."),
    "Stone Warden": _foe("Stone Warden", (5, 7), 120, 16, 7, 4, 85, 3, 50,
        {"Warden Stone": (0.5, 1), "Raw Iron Ore": (0.3, 1), "Flint": (0.4, 2)}, ["harden", "quake"],
        res=10, area="stones", desc="An ancient armored beetle. Very tough; its stomp can stun."),
    "Windworn Roc": _foe("Windworn Roc", (7, 7), 220, 23, 3, 13, 110, 12, 70,
        {"Roc Plume": (1.0, 1), "Hawk Feather": (1.0, 3)},
        ["tailwind", "dive", "gale"], area="Windworn Highlands crag",
        starred=True, signature="Tailwind",
        desc="MINIBOSS. Gets faster and faster; speed bonuses pile up."),
    # ---- Ember Ridge (L7-9)
    "Obsidian Crawler": _foe("Obsidian Crawler", (7, 9), 110, 19, 6, 6, 95, 5, 45,
        {"Obsidian Shard": (0.5, 2), "Ember Glass": (0.05, 1)}, ["glass_shell", "shard_spray"],
        area="obsidian", desc="A glass-black ant. Shards that ignore armor; a glassy shell."),
    "Cinder Matron": _foe("Cinder Matron", (9, 9), 250, 23, 4, 9, 105, 8, 80,
        {"Matron Cinder": (1.0, 1), "Ember Glass": (0.5, 1), "Ember Shard": (1.0, 2)},
        ["firestorm", "flare", "rekindle"], ["scorching"], area="Ember Ridge vent",
        starred=True, signature="Firestorm",
        desc="MINIBOSS. A fire ant queen. Sets everything on fire; rekindles once when low."),
    # ---- Cinder Caldera (L9-11)
    "Magma Centipede": _foe("Magma Centipede", (9, 11), 150, 21, 6, 4, 90, 3, 50,
        {"Slag Lump": (0.6, 2), "Magma Core": (0.03, 1)}, ["molten_trail", "slag_armor"], ["scorching"], res=10,
        area="magma", desc="Armored segments, slow to turn; leaves you Burning."),
    "Vent Imp": _foe("Vent Imp", (9, 11), 90, 22, 2, 13, 110, 13, 50,
        {"Imp Horn": (0.5, 1), "Sulfur": (0.5, 2)}, ["hex", "sulfur_puff"],
        area="vent (Caldera)", desc="Weakens and saps you; quick."),
    "Caldera Drake": _foe("Caldera Drake", (11, 11), 280, 24, 6, 10, 110, 8, 90,
        {"Drake Scale": (1.0, 2), "Magma Core": (0.5, 1)},
        ["fire_breath", "wing_buffet", "enrage"], ["scorching"], res=20,
        area="Cinder Caldera magma", starred=True, signature="Fire Breath",
        desc="MINIBOSS. Breath that burns; enrages when hurt."),
}

SPAWNS = {   # PLACEHOLDER encounter rates per roll, like PATCH_CONTENT
    "meadow": {"Thistle Bee": (0.08, 0.16)},
    "trees": {"Bark Sprite": (0.10, 0.18)},
    "dirt": {"Dust Sprite": (0.10, 0.18)},
    "ash": {"Ember Sprite": (0.15, 0.25)},
    "pond": {"Mire Toad": (0.06, 0.12)},
    "sand": {"Sand Skitter": (0.20, 0.32)},
    "dunes": {"Sand Skitter": (0.15, 0.25)},
    "tidepool": {"Tidepool Snapper": (0.20, 0.30)},
    "mushroom": {"Spore Puff": (0.22, 0.34)},
    "glade": {"Glade Wisp": (0.18, 0.28)},
    "thicket": {"Thicket Lurker": (0.20, 0.30)},
    "bog": {"Mire Toad": (0.22, 0.34)},
    "reeds": {"Reed Stalker": (0.20, 0.30)},
    "heath": {"Crag Hawk": (0.10, 0.18)},
    "crag": {"Crag Hawk": (0.20, 0.32)},
    "stones": {"Stone Warden": (0.18, 0.28)},
    "obsidian": {"Obsidian Crawler": (0.20, 0.32)},
    "vent": {"Ember Sprite": (0.15, 0.25), "Vent Imp": (0.10, 0.20)},
    "magma": {"Magma Centipede": (0.20, 0.30)},
}

MINIBOSSES = {   # starred enemy -> (area, patch kinds it prefers), one per area
    "Saltwind Hermit": ("Saltwind Coast", {"tidepool"}),
    "Old Bramblehide": ("Hollowroot Weald", {"thicket"}),
    "Mire Queen": ("Sunken Fen", {"bog"}),
    "Windworn Roc": ("Windworn Highlands", {"crag"}),
    "Cinder Matron": ("Ember Ridge", {"vent"}),
    "Caldera Drake": ("Cinder Caldera", {"magma"}),
}

DROP_ITEMS = {   # PLACEHOLDER descriptions; same shape as game.ITEMS
    "Thistle Down": ("Material", "Trash", "Soft fluff with a hidden sting."),
    "Bark Chip": ("Material", "Common", "A curl of living bark. Still twitches."),
    "Fine Dust": ("Material", "Trash", "Dust so fine it gets in everything."),
    "Ember Ash": ("Material", "Common", "Grey ash that stays warm for days."),
    "Skitter Claw": ("Material", "Common", "A small, sharp crab claw."),
    "Snapper Shell": ("Material", "Common", "A thick, ridged shell."),
    "Hermit Conch": ("Material", "Uncommon", "The Saltwind Hermit's home. Hums in the wind."),
    "Puffcap Spores": ("Material", "Common", "Handle with care. Don't breathe in."),
    "Wisp Light": ("Material", "Uncommon", "A little light that won't go out."),
    "Lurker Hide": ("Material", "Common", "Mottled green hide, hard to see in leaves."),
    "Bramble Heart": ("Material", "Uncommon", "A knot of thorns around something warm."),
    "Toad Gland": ("Material", "Common", "Smells awful. Probably useful."),
    "Stalker Quill": ("Material", "Common", "A long hollow quill."),
    "Queen's Bile": ("Material", "Uncommon", "Green and glowing. Keep it corked."),
    "Hawk Feather": ("Material", "Common", "A stiff flight feather."),
    "Warden Stone": ("Material", "Common", "A carved stone still holding a little magic."),
    "Roc Plume": ("Material", "Uncommon", "A feather as long as Clest's arm."),
    "Matron Cinder": ("Material", "Uncommon", "A coal that never goes out."),
    "Slag Lump": ("Material", "Common", "Cooled rock from the slug's trail."),
    "Imp Horn": ("Material", "Common", "A small curled horn that smells of sulfur."),
    "Drake Scale": ("Material", "Uncommon", "A scale still warm from the caldera."),
}

TRAITS = {
    "scorching": "Its ordinary attacks that land have a 25% chance to Burn.",
}
SCORCH_CHANCE = 0.25        # PLACEHOLDER
SCORCH = (2, 3)             # PLACEHOLDER Burning: (damage per round, rounds)


# ================================================================ skills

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
    if defended:
        b.clest.change("SP", -combat.DEFEND_HIT_SP)
    b.report_incoming_hit(target, dmg, f"{skill.name}!", defended)
    b.statuses.after_enemy_attack(target, landed=True)
    return dmg


def inflict(b, name, holder, turns, clock="own", text=None, **data):
    """Start a status on someone with a log line. Poisoned stacks."""
    old = b.statuses.get(holder, name)
    if name == "Poisoned" and old:
        old.data["stacks"] = min(POISON_CAP, old.data["stacks"] + data.get("stacks", 1))
        old.turns = max(old.turns, turns)
        s = old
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


def _self(name, turns, text, **data):
    """A skill that only buffs the enemy."""
    def do(b, skill):
        b.say(f"{skill.name}!\n{b.enemy.name} {text}", "alert", RED)
        b.statuses.add(name, b.enemy, turns, "own", **data)
    return do


def _hit_then(status, turns, clock="own", mult=1.0, chance=1.0, **data):
    """Hit; if it lands (and the chance roll passes), inflict a status."""
    def do(b, skill):
        if strike(b, skill, mult) is not None and b.clest.alive and b.rng.random() < chance:
            inflict(b, status, b.clest, turns, clock, **data)
    return do


def _debuff(status, turns, clock="own", text=None, **data):
    """No damage: a status on Clest, if it gets past her (uses hit chance)."""
    def do(b, skill):
        if b.rng.random() >= b.hit_chance(b.enemy, b.clest):
            b.say(f"{skill.name}!\nClest avoids it.", "miss", MISS_COLOR)
            return
        b.say(f"{skill.name}!", "alert", RED)
        inflict(b, status, b.clest, turns, clock, text=text, **data)
    return do


def _multi(hits, mult, pierce=False):
    def do(b, skill):
        for _ in range(hits):
            if not b.clest.alive:
                break
            strike(b, skill, mult, pierce=pierce)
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
    strike(b, skill, 2.0, sure=True)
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
    strike(b, skill, 1.8)


def _root_slam(b, skill):
    if strike(b, skill, 1.3) is not None and b.clest.alive:
        if b.statuses.add("Stunned", b.clest, 1):
            b.say("Clest\nis Stunned!", "alert", RED)
        else:
            b.say("Clest stands firm!", "defend", GOOD)


def _tidal_lash(b, skill):
    strike(b, skill, 0.9, target=b.clest)
    if b.pine.alive:
        strike(b, skill, 0.6, target=b.pine)


def _toxic_bloom(b, skill):
    b.say(f"{skill.name}!\nToxic spores fill the air.", "alert", RED)
    inflict(b, "Poisoned", b.clest, 3, "round", stacks=2, dmg=3)


def _swallow(b, skill):
    e = b.enemy
    if strike(b, skill, 1.0) is not None:
        got = b.heal(e, weapons.floor(e.most("HP") * 0.12), skill.name)
        if got:
            b.say(f"{e.name}\ngulps, +{got} HP", "heal", RED)


def _dive(b, skill):
    strike(b, skill, 2.0, acc=0.75)       # big, but a worse chance to land


def _quake(b, skill):
    if strike(b, skill, 0.8) is not None and b.clest.alive and b.rng.random() < 0.4:
        if b.statuses.add("Stunned", b.clest, 1):
            b.say("Clest\nis Stunned!", "alert", RED)


def _firestorm(b, skill):
    if strike(b, skill, 1.2) is not None and b.clest.alive:
        inflict(b, "Burning", b.clest, 3, "round", dmg=3)


def _rekindle(b, skill):
    e = b.enemy
    got = b.heal(e, weapons.floor(e.most("HP") * 0.30), skill.name)
    b.say(f"{skill.name}!\n{e.name} flares up, +{got} HP", "heal", RED)


def _fire_breath(b, skill):
    if strike(b, skill, 1.3, pierce=True) is not None and b.clest.alive:
        inflict(b, "Burning", b.clest, 3, "round", dmg=4)


def _enrage(b, skill):
    b.say(f"{skill.name}!\n{b.enemy.name} is Enraged!", "alert", RED)
    b.statuses.add("Enraged", b.enemy, 99, "own", mul=1.3)   # rest of the battle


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
    "rooting_vines": S("Rooting Vines", 8, 4, 2, _debuff("Rooted", 2), _no("Rooted"),
                       desc="Rooted for 2 turns."),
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
    "pinch": S("Pinch", 10, 2, 3, lambda b, s: strike(b, s, 1.1, pierce=True),
               desc="110% ATK, ignores DEF."),
    "shell_bash": S("Shell Bash", 14, 3, 3, _hit_then("Stunned", 1, mult=1.2, chance=0.35),
                    desc="120% ATK; 35% chance to Stun."),
    "brine_spray": S("Brine Spray", 10, 4, 2, _debuff("Slowed", 3, spd=3), _no("Slowed"),
                     desc="Slowed (SPD -3) for 3 turns."),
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
    "gale": S("Gale", 8, 4, 2, _debuff("Slowed", 2, spd=3), _no("Slowed"), desc="Slowed for 2 turns."),
    "tailwind": S("Tailwind", 10, 3, 3, _self("Hasted", 3, "rides the wind. SPD +4!", spd=4),
                  _no_self("Hasted"), desc="SPD +4 for 3 turns."),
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
    "wing_buffet": S("Wing Buffet", 10, 3, 2, _hit_then("Slowed", 2, mult=0.8, spd=3),
                     desc="80% ATK; Slowed."),
    "enrage": S("Enrage", 0, 0, 99, _enrage, _below(0.5), once=True,
                desc="Once, below 50% HP: damage x1.3 for the rest of the battle."),
}
del S


# ================================================================ battle hooks

def _kit(enemy):
    return getattr(enemy, "kit", None) or ENEMIES.get(enemy.name, {}).get("kit") \
        or combat.ENEMIES.get(enemy.name, {}).get("kit")


def usable(b, key):
    """Can the enemy use this skill on this turn?"""
    e, st, skill = b.enemy, _state(b), SKILLS[key]
    if e.now("SP") < skill.sp or st["ready"].get(key, 0) > st["turn"]:
        return False
    if skill.once and key in st["used"]:
        return False
    return skill.when is None or bool(skill.when(b, e))


def choose(b):
    """A skill key, or None for the game's ordinary attack/rest."""
    kit = [k for k in (_kit(b.enemy) or ()) if usable(b, k)]
    if not kit:
        return None
    rng = b.rng if hasattr(b.rng, "choices") else random
    keys = kit + [None]
    weights = [SKILLS[k].weight for k in kit] + [ATTACK_WEIGHT]
    return rng.choices(keys, weights=weights)[0]


def use(b, key):
    e, st, skill = b.enemy, _state(b), SKILLS[key]
    e.change("SP", -skill.sp)
    st["ready"][key] = st["turn"] + skill.cooldown + 1
    if skill.once:
        st["used"].add(key)
    skill.do(b, skill)


def enemy_turn(self):
    if not _kit(self.enemy):
        return _orig["enemy_turn"](self)
    st = _state(self)
    st["turn"] += 1
    key = choose(self)
    if key is None:
        target = _orig["enemy_turn"](self)
        if target is self.clest and self.clest.alive and \
                "scorching" in ENEMIES.get(self.enemy.name, {}).get("traits", ()) and \
                self.rng.random() < SCORCH_CHANCE:
            inflict(self, "Burning", self.clest, SCORCH[1], "round", dmg=SCORCH[0])
        return target
    use(self, key)
    return None


def play_turn(self, fighter, choose=None):
    ran = _orig["play_turn"](self, fighter, choose)
    st = getattr(self, "_foe", None)
    if st and st["reflect"] and self.clest.alive:
        n, st["reflect"] = st["reflect"], 0
        self.clest.change("HP", -n)
        self.changed(self.clest, -n)
        self.say(f"Thorn Armor\nClest -{n} HP", "attack", RED)
    return ran


def end_round(self):
    """Burning and Poisoned hurt before the round's statuses tick (fixed
    damage like Bleeding: no DEF/RES, Ward still absorbs it)."""
    for s in list(self.statuses.active):
        if s.name in DOT_KINDS and s.holder.alive and self.result is None:
            per = s.data.get("dmg", 3) * s.data.get("stacks", 1)
            dmg = self.damage(self.enemy, s.holder, per, kind="bleed")
            self.say(f"{s.name}\n{s.holder.name} -{dmg} HP", "attack", RED)
    return _orig["end_round"](self)


def run_away(self):
    if self.statuses.has(self.clest, "Rooted"):
        self.say("Rooted!\nClest can't get away.", "run", combat.OUR_MISS)
        return False
    return _orig["run_away"](self)


# From the Looming Forest on (every area with a level band) enemies are
# tougher: HP and ATK multiplied by these, and the base game's sprites get
# skills (in the Lush Expanse, the tutorial, they stay as they were).
# band's lowest level -> (HP x, ATK x); levels between are interpolated.
# Tuned with a party "of the area" (Pine one over the band's lowest, shop
# gear for that tier): ~85% wins with Clest's points spent by a build,
# ~60% with them left unspent. Bands 2 and 4 eased after the owner's
# 100-bot run (Looming Forest 52-68% against its new enemies, most bots
# still on the Dagger). Starred bosses keep balance.py's own tuning.
BAND_SCALE = {2: (1.3, 1.2), 4: (1.35, 1.25), 6: (1.2, 1.13), 8: (1.1, 1.07),
              9: (1.15, 1.1), 10: (0.92, 0.95)}


def band_scale(lo):
    keys = sorted(BAND_SCALE)
    if lo <= keys[0]:
        return BAND_SCALE[keys[0]]
    if lo >= keys[-1]:
        return BAND_SCALE[keys[-1]]
    for a, b in zip(keys, keys[1:]):
        if a <= lo <= b:
            k = (lo - a) / (b - a)
            return tuple(x + (y - x) * k for x, y in zip(BAND_SCALE[a], BAND_SCALE[b]))
SPRITE_KITS = {
    "Grass Sprite": ["rooting_vines"],
    "Flower Sprite": ["pollen_haze", "needle_volley"],
    "Muddle Sprite": ["toxic_spittle"],
    "Rock Sprite": ["harden", "quake"],
}

# Each level above an enemy's lowest adds this much on top of the base
# game's +2 ATK and +6 HP (so +4 ATK, +12 HP a level in the test build),
# in every area but the Lush Expanse.
LEVEL_ATK, LEVEL_HP = 2, 6


def make_enemy(name, rng, levels=None):
    lo, hi = combat.ENEMIES[name]["level"]
    band = levels
    if levels and not combat.ENEMIES[name].get("starred"):
        # in a banded area every enemy matches the band: it rolls anywhere
        # in it (not its own range squeezed onto the band's edge)
        level = rng.randint(*levels)
        levels = (level, level)
    f = _orig["make_enemy"](name, rng, levels)
    # only in areas with a level band: the Lush Expanse (the tutorial) has
    # none and keeps the base game's growth
    bonus = max(0, f.level - lo) if levels else 0
    if bonus:
        f.atk += bonus * LEVEL_ATK
        hp = f.stats["HP"]
        hp[0] += bonus * LEVEL_HP
        hp[1] += bonus * LEVEL_HP
    if levels and not combat.ENEMIES[name].get("starred"):
        hp_x, atk_x = band_scale(levels[0] if not band else band[0])
        f.atk = round(f.atk * atk_x)
        hp = f.stats["HP"]
        hp[0] = hp[1] = round(hp[1] * hp_x)
        if name in SPRITE_KITS:
            f.kit = list(SPRITE_KITS[name])
    if name in ENEMIES:
        f.__class__ = Foe
    return f


def _bind_game(battle_init):
    def init(self, game, enemy, can_run=True):
        battle_init(self, game, enemy, can_run)
        if isinstance(enemy, Foe):
            enemy.game = game
    return init


def _place_minibosses(world_get):
    """World.get: when a miniboss's area is built (or a saved one is first
    reached), place its star once, in a patch of the kind it prefers if
    there is one. spawn_star never replaces an existing or defeated one."""
    def get(self, name):
        area = world_get(self, name)
        done = self.__dict__.setdefault("_test_stars", set())
        if name not in done:
            done.add(name)
            for boss, (home, kinds) in MINIBOSSES.items():
                if home == name and boss in combat.ENEMIES:
                    rng = random.Random(f"{self.seed}:{boss}")
                    if not area.spawn_star(boss, rng, kinds):
                        area.spawn_star(boss, rng)
        return area
    return get


_installed = False


def install(game_module=None):
    """Hook everything in (once). game_module: the module whose ITEMS get
    the drop materials (testing.py passes itself)."""
    global _installed
    if game_module is not None:
        items = getattr(game_module, "ITEMS", None)
        if items is not None:
            for k, v in DROP_ITEMS.items():
                items.setdefault(k, v)
    if _installed:
        return
    _installed = True
    for name, e in ENEMIES.items():
        combat.ENEMIES.setdefault(name, e)
    _orig.update(
        enemy_turn=combat.Battle.enemy_turn, end_round=combat.Battle.end_round,
        run_away=combat.Battle.run_away, play_turn=combat.Battle.play_turn,
        make_enemy=combat.make_enemy, modifiers=battle_skills._modifiers)
    combat.Battle.enemy_turn = enemy_turn
    combat.Battle.end_round = end_round
    combat.Battle.run_away = run_away
    combat.Battle.play_turn = play_turn
    combat.Battle.__init__ = _bind_game(combat.Battle.__init__)
    combat.make_enemy = make_enemy
    battle_skills._modifiers = _modifiers
    import worldmap
    worldmap.World.get = _place_minibosses(worldmap.World.get)
    battle_skills.DEBUFFS = tuple(battle_skills.DEBUFFS) + ENEMY_DEBUFFS


def bestiary():
    """Plain-text list of the new enemies and their skills (for reading)."""
    out = []
    for name, e in ENEMIES.items():
        star = " (MINIBOSS)" if e.get("starred") else ""
        out.append(f"{name}{star}  Lv {e['level'][0]}-{e['level'][1]}  {e['area']}")
        out.append(f"  HP {e['hp']}  ATK {e['atk']}  DEF {e['defense']}  RES {e['resistance']:g}%"
                   f"  SPD {e['spd']}  ACC {e['accuracy']}  EVA {e['evasion']}  SP {e['sp']}")
        for k in e["kit"]:
            s = SKILLS[k]
            out.append(f"  - {s.name} ({s.sp} SP, cd {s.cooldown}): {s.desc}")
        for t in e["traits"]:
            out.append(f"  * {t}: {TRAITS[t]}")
    return "\n".join(out)
