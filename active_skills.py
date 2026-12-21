"""active_skills.py - Clest's active skills, one per node of the Active Web.

Every non-root node of skillweb.DEMO_NODES has an entry here under the same
key (saves store learned node keys, so keys never change). skillweb takes
each node's name and description from here through web_nodes().

What is CONFIRMED and what is PROPOSED
--------------------------------------
- The first ring (Bash, Precise Strike, Body Slam, Roar) is the owner's
  confirmed first-ring rebalance.
- Everything in rings 2-4 is a PROPOSAL for the owner to review: names,
  formulas, SP costs, cooldowns, weapon lists and new status effects.
  Each such skill has confirmed=False. Treat its numbers as placeholders.

Conventions (from COMBAT_DESIGN.md)
-----------------------------------
- WAM is basic attack ATK before crit and mitigation for all rings and runes.
- An incompatible equipped weapon makes a skill unusable (weapons=None
  means unrestricted).
- Cooldowns count Clest's turns, extra speed turns included; the cast turn
  does not count.
- Base crit chance 10%, crit damage x1.5; `crit` is the skill's bonus in
  percentage points. Damage rounds down at the end (weapons.floor).
- `power(a, wam, ctx)` gives the raw damage of ONE hit before variation,
  Ward, DEF, RES and Defend, like an ordinary attack's ATK. `a` holds the
  four attributes. ctx keys a skill may read:
      hp_frac  Clest's current HP / max HP (0..1)
      defense  Clest's DEF
"""

import weapons
from statuses import SKILL_STATUSES as STATUSES


# Weapon groups. The first two are the confirmed first-ring lists.
HEAVY = ("Greatsword", "Axe", "Hammer", "Staff")                    # Bash
FINESSE = ("Sword", "Dagger", "Dual Blades", "Bow", "Spear")         # Precise Strike
BLADES = ("Sword", "Dagger", "Dual Blades")
MELEE = tuple(c for c in (w.cls for w in weapons.WEAPONS.values()) if c != "Bow")

RINGS = {1: "Rank I (confirmed)", 2: "proposed", 3: "proposed", 4: "proposed"}


class Skill:
    """One active skill. See the module docstring for the field meanings."""

    def __init__(self, key, name, ring, summary, effect, sp, cooldown,
                 weapons=None, power=None, hits=1, crit=0, status=None,
                 once_per_battle=False, condition=None, confirmed=False):
        self.key, self.name, self.ring = key, name, ring
        self.summary, self.effect = summary, effect
        self.sp, self.cooldown = sp, cooldown
        self.weapons = weapons
        self.power, self.hits, self.crit = power, hits, crit
        self.status = status                    # (name, turns) or None
        self.once_per_battle = once_per_battle
        self.condition = condition              # text; None = always usable
        self.confirmed = confirmed

    def usable_with(self, weapon_class):
        return self.weapons is None or weapon_class in self.weapons

    def damage(self, attrs, weapon_class, *, attack=None, **ctx):
        """Raw damage of one hit, before defenses; None for non-damaging skills."""
        if self.power is None:
            return None
        base = wam(weapon_class, attrs) if attack is None else attack
        return self.power(attrs, base, ctx)

    def details(self, summary=True):
        """The text the skill web shows for this node."""
        lines = ([self.summary, ""] if summary else []) + [self.effect, ""]
        lines.append("Weapons: " + (", ".join(self.weapons) if self.weapons else "any"))
        sp = f"SP: {self.sp}"
        if self.cooldown:
            sp += f"   Cooldown: {self.cooldown} turns"
        lines.append(sp)
        if self.once_per_battle:
            lines.append("Once per battle")
        if self.condition:
            lines.append("Only when " + self.condition)
        if not self.confirmed:
            lines += ["", "(Proposed values)"]
        return "\n".join(lines)


def wam(weapon_class, attrs):
    """Basic attack ATK for previews without a live combatant."""
    return weapons.weapon_for(weapon_class).atk(attrs)


def _missing(ctx):
    return 1 - ctx.get("hp_frac", 1.0)


_SKILLS = [
    # ------------------------------------------------ ring 1 (confirmed)
    Skill("bash", "Bash", 1, "A heavy blow.",
          "Deals 130% ATK + 80% BRU.", sp=6, cooldown=2, weapons=HEAVY,
          power=lambda a, w, c: 1.3 * w + 0.8 * a["BRU"], confirmed=True),
    Skill("precise", "Precise Strike", 1, "A high-critical strike.",
          "Deals 90% ATK + 50% DEX with +70% crit chance.",
          sp=8, cooldown=2, weapons=FINESSE, crit=70,
          power=lambda a, w, c: 0.9 * w + 0.5 * a["DEX"], confirmed=True),
    Skill("slam", "Body Slam", 1, "Throw your whole weight at the enemy.",
          "Deals 50% ATK + VIT. On a hit the enemy is Stunned for 1 turn.",
          sp=10, cooldown=4, status=("Stunned", 1),
          power=lambda a, w, c: 0.5 * w + a["VIT"], confirmed=True),
    Skill("roar", "Roar", 1, "Gain BRU as HP falls.",
          "Gain 50% of TEN as BRU for 2 turns, plus 1% of TEN "
          "per 1% HP missing. Does not stack.", sp=5, cooldown=4, confirmed=True),

    # ------------------------------------------------ ring 2 (proposed)
    Skill("crush", "Crushing Blow", 2, "A blow that goes through armor.",
          "Deals BRU x 2.5 + WAM + 8, ignoring the enemy's DEF.",
          sp=10, cooldown=3, weapons=HEAVY,
          power=lambda a, w, c: a["BRU"] * 2.5 + w + 8),
    Skill("flurry", "Flurry", 2, "Three quick cuts.",
          "3 hits of 45% ATK + 25% DEX. Consecutive hits gain +20% damage "
          "per hit. A miss resets the bonus.", sp=10, cooldown=3, weapons=BLADES,
          hits=3, power=lambda a, w, c: 0.45 * w + 0.25 * a["DEX"]),
    Skill("bulwark", "Bulwark", 2, "Plant your feet and take it.",
          "Clest is Guarded (40% less damage) for the next 2 enemy turns.",
          sp=8, cooldown=4, status=("Guarded", 2)),
    Skill("defiance", "Defiance", 2, "Shrug off what holds you down.",
          "Removes Clest's debuffs and grants +15% RES for 3 turns.",
          sp=6, cooldown=4),
    Skill("lunge", "Lunge", 2, "Close the gap in one stride.",
          "Deals BRU + DEX + WAM + 5 with +25 crit chance.",
          sp=9, cooldown=3, weapons=("Sword", "Spear", "Dagger", "Greatsword"),
          crit=25, power=lambda a, w, c: a["BRU"] + a["DEX"] + w + 5),
    Skill("guard", "Guarded Strike", 2, "Attack without dropping your guard.",
          "Deals DEX x 1.5 + WAM, then Clest is Guarded (30% less damage) "
          "against the next enemy attack.", sp=8, cooldown=3, weapons=MELEE,
          status=("Guarded", 1), power=lambda a, w, c: a["DEX"] * 1.5 + w),
    Skill("resolve", "Iron Resolve", 2, "Grit your teeth and recover.",
          "Heals VIT + TEN, raised by the missing HP fraction "
          "(x1.5 at 50% HP).", sp=12, cooldown=4),
    Skill("fury", "Fury", 2, "Pay in blood for a harder hit.",
          "Costs 10% of current HP as well as SP. Deals BRU x 1.5 + TEN + WAM.",
          sp=7, cooldown=2, weapons=HEAVY + ("Barehanded",),
          power=lambda a, w, c: a["BRU"] * 1.5 + a["TEN"] + w),

    # ------------------------------------------------ ring 3 (proposed)
    Skill("shatter", "Shatter", 3, "Break the enemy's guard.",
          "Deals BRU x 3 + WAM + 10. On a hit the enemy is Exposed "
          "(DEF halved) for 3 turns.", sp=14, cooldown=4, weapons=HEAVY,
          status=("Exposed", 3), power=lambda a, w, c: a["BRU"] * 3 + w + 10),
    Skill("riposte", "Riposte", 3, "Wait for the opening, then punish it.",
          "Until the next enemy turn Clest has +DEX EVA. If that attack "
          "misses, she counters for DEX x 2 + WAM with +30 crit chance.",
          sp=10, cooldown=3, weapons=("Sword", "Dagger", "Dual Blades", "Spear"),
          crit=30, power=lambda a, w, c: a["DEX"] * 2 + w),
    Skill("stonewall", "Stonewall", 3, "Become a wall.",
          "Clest gains Ward equal to VIT x 3 and is Steadfast "
          "(cannot be Stunned) for 3 turns.", sp=14, cooldown=5,
          status=("Steadfast", 3)),
    Skill("unbroken", "Unbroken", 3, "Refuse to fall.",
          "For 3 turns, the first hit that would drop Clest to 0 HP leaves "
          "her at 1 HP instead.", sp=12, cooldown=6, status=("Unbroken", 3)),
    Skill("pounce", "Pounce", 3, "Strike first and keep the tempo.",
          "Deals BRU x 1.5 + DEX x 1.5 + WAM. If Clest is faster, the "
          "speed delta is added to her speed counter again.", sp=12,
          cooldown=3, weapons=("Dagger", "Dual Blades", "Sword", "Spear", "Barehanded"),
          power=lambda a, w, c: a["BRU"] * 1.5 + a["DEX"] * 1.5 + w),
    Skill("counter", "Counterguard", 3, "Answer every blow.",
          "Clest is Guarded (50% less damage) for the next enemy turn and "
          "strikes back for DEX + VIT x 0.5 + WAM after each hit she takes.",
          sp=10, cooldown=3, weapons=MELEE, status=("Guarded", 1),
          power=lambda a, w, c: a["DEX"] + a["VIT"] * 0.5 + w),
    Skill("second_wind", "Second Wind", 3, "Catch your breath mid-fight.",
          "Heals 25% of max HP and restores SP equal to TEN.",
          sp=5, cooldown=0, once_per_battle=True, condition="below 50% HP"),
    Skill("rampage", "Rampage", 3, "The more it hurts, the more you swing.",
          "Strikes 2 times for BRU + TEN x 0.5 + WAM each; 3 times below "
          "60% HP and 4 times below 30% HP.", sp=16, cooldown=4,
          weapons=HEAVY + ("Barehanded",), hits=2,
          power=lambda a, w, c: a["BRU"] + a["TEN"] * 0.5 + w),

    # ------------------------------------------------ ring 4 (proposed)
    Skill("cataclysm", "Cataclysm", 4, "Everything in one blow.",
          "Deals BRU x 4 + WAM x 2 + 15, ignoring DEF. Clest is Exhausted "
          "and skips her next turn.", sp=25, cooldown=6,
          weapons=("Greatsword", "Axe", "Hammer"), status=("Exhausted", 1),
          power=lambda a, w, c: a["BRU"] * 4 + w * 2 + 15),
    Skill("cuts", "Thousand Cuts", 4, "A storm of small wounds.",
          "Strikes 5 times for DEX + WAM x 0.5 each, +20 crit chance. "
          "Each crit adds a stack of Bleeding.", sp=22, cooldown=5,
          weapons=BLADES, hits=5, crit=20, status=("Bleeding", 3),
          power=lambda a, w, c: a["DEX"] + w * 0.5),
    Skill("fortress", "Fortress", 4, "Nothing gets through.",
          "For 3 enemy turns Clest is Guarded (50% less damage) and "
          "Steadfast, and heals VIT x 0.5 at the end of each round.",
          sp=20, cooldown=7, status=("Guarded", 3)),
    Skill("last_stand", "Last Stand", 4, "Fight hardest at the very end.",
          "For 3 turns Clest's skills cost no SP and her BRU and DEX "
          "rise by her TEN.", sp=0, cooldown=0, once_per_battle=True,
          condition="below 25% HP"),
    Skill("whirlwind", "Whirlwind", 4, "Spin through the enemy twice.",
          "Strikes 2 times for BRU + DEX + WAM each. The second strike "
          "cannot miss if the first one hit.", sp=18, cooldown=4,
          weapons=("Sword", "Greatsword", "Axe", "Dual Blades", "Spear"), hits=2,
          power=lambda a, w, c: a["BRU"] + a["DEX"] + w),
    Skill("deflect", "Deflect", 4, "Turn the blow back on its owner.",
          "The next enemy attack deals Clest no damage, and half of what it "
          "would have dealt is returned to the attacker.", sp=14, cooldown=5,
          weapons=MELEE),
    Skill("endure", "Endure", 4, "Spend will instead of blood.",
          "For 3 enemy turns, half of each hit's damage is taken from SP "
          "instead of HP while Clest has SP.", sp=10, cooldown=5),
    Skill("berserk", "Berserk", 4, "Give in to the rage.",
          "Clest goes Berserk for 3 turns: BRU +50%, +20 crit chance, "
          "DEF halved, no Defend or items.", sp=15, cooldown=6,
          status=("Berserk", 3)),
]

SKILLS = {s.key: s for s in _SKILLS}


def web_nodes(nodes):
    """skillweb's node table with each skill's name and details filled in.
    Keys and x/y are kept as they are; roots and unknown keys are untouched."""
    out = {}
    for key, (name, x, y, details) in nodes.items():
        skill = SKILLS.get(key)
        out[key] = (skill.name, x, y, skill.details()) if skill else (name, x, y, details)
    return out


HEAVY3 = ("Greatsword", "Axe", "Hammer")
RUNE_MELEE = ("Sword", "Dagger", "Dual Blades", "Greatsword", "Axe", "Hammer", "Spear", "Staff")


# key: (name, area, weapons (None = any), attribute, SP, cooldown, power fn
#       or None, crit bonus, handler, effect text, recipe)
def rune_skills(handlers):
    return {
        "r_petal_feint": ("Petal Feint", "Lush Expanse", BLADES, "DEX", 6, 2,
                          lambda a, w, c: a["DEX"] * 1.5 + w + 3, 0, handlers._petal_feint,
                          "Deals DEX x 1.5 + WAM + 3, then EVA + DEX for 2 enemy turns.",
                          {"Flower Essence": 4, "Grass Sprite Bulb": 2}),
        "r_stone_skin": ("Stone Skin", "Lush Expanse", None, "VIT", 5, 3, None, 0, handlers._stone_skin,
                         "Takes 30% less damage for 2 enemy turns.",
                         {"Rock Essence": 5, "Wood": 2}),
        "r_heartwood": ("Heartwood Swing", "Looming Forest", HEAVY3, "BRU", 8, 2,
                        lambda a, w, c: a["BRU"] * 2.2 + w + 6, 0, handlers._heartwood,
                        "Deals BRU x 2.2 + WAM + 6. Against a Hardened enemy it ignores DEF "
                        "and breaks the hardening.", {"Heartwood": 2, "Ironbark": 3}),
        "r_barkhide": ("Barkhide", "Looming Forest", None, "VIT", 6, 4, None, 0, handlers._barkhide,
                       "DEF + VIT x 0.3 for 3 turns.", {"Bark Chip": 5, "Amber Resin": 1}),
        "r_venom_jab": ("Venom Jab", "Mucky Swamp", ("Dagger", "Spear", "Bow"), "DEX", 7, 2,
                        lambda a, w, c: a["DEX"] * 1.4 + w, 0, handlers._venom_jab,
                        "Deals DEX x 1.4 + WAM and Poisons (3 + DEX/5 a round, 3 rounds).",
                        {"Muck Gland": 2, "Stalker Quill": 2}),
        "r_leech": ("Leech Strike", "Mucky Swamp", RUNE_MELEE, "BRU", 8, 3,
                    lambda a, w, c: a["BRU"] * 1.8 + w, 0, handlers._leech,
                    "Deals BRU x 1.8 + WAM; Clest heals half the damage dealt.",
                    {"Toad Gland": 3, "Swamp Lily": 1}),
        "r_spark": ("Spark Strike", "Charred Hillside", ("Staff", "Sword"), "TEN", 8, 2,
                    lambda a, w, c: a["TEN"] * 1.8 + w + 4, 0, handlers._spark,
                    "Deals TEN x 1.8 + WAM + 4 and sets the enemy Burning (3 + TEN/5 a round).",
                    {"Ember Shard": 3, "Sulfur": 2}),
        "r_brace": ("Brace", "Charred Hillside", None, "VIT", 6, 4, None, 0, handlers._brace,
                    "The next enemy hit (within 2 enemy turns) takes at most 20% of Clest's HP.",
                    {"Warden Stone": 1, "Flint": 3}),
        "r_hunters_mark": ("Hunter's Mark", "Hollowroot Weald", ("Bow", "Spear"), "DEX", 6, 4,
                           None, 0, handlers._hunters_mark,
                           "The enemy takes 20% more damage from Clest for 3 of its turns.",
                           {"Bramble Thorn": 3, "Lurker Hide": 1}),
        "r_thorn_coat": ("Thorn Coat", "Hollowroot Weald", None, "VIT", 6, 4, None, 0, handlers._thorn_coat,
                         "For 3 enemy turns, 30% of each hit Clest takes goes back to the enemy.",
                         {"Bramble Thorn": 5, "Cap Mushroom": 1}),
        "r_shell_crack": ("Shell Crack", "Saltwind Coast", HEAVY3, "BRU", 9, 3,
                          lambda a, w, c: a["BRU"] * 2.0 + w + 5, 0, handlers._shell_crack,
                          "Deals BRU x 2 + WAM + 5 ignoring DEF; the enemy is Exposed for 3 turns.",
                          {"Skitter Claw": 3, "Sea Salt": 2}),
        "r_riptide": ("Riptide", "Saltwind Coast", ("Spear", "Staff"), "DEX", 7, 3,
                      lambda a, w, c: a["DEX"] * 1.5 + w, 0, handlers._riptide,
                      "Deals DEX x 1.5 + WAM; the enemy is Slowed (SPD -40) for 2 turns.",
                      {"Driftwood": 3, "Sea Glass": 1}),
        "r_mire_grip": ("Mire Grip", "Sunken Fen", HEAVY3 + ("Spear",), "BRU", 8, 4,
                        lambda a, w, c: a["BRU"] * 1.6 + w, 0, handlers._mire_grip,
                        "Deals BRU x 1.6 + WAM; the enemy can't use its skills for 2 turns.",
                        {"Peat": 3, "Reed Fiber": 2}),
        "r_second_breath": ("Second Breath", "Sunken Fen", None, "TEN", 0, 5, None, 0,
                            handlers._second_breath, "Restores TEN x 2 + 10 SP.",
                            {"Reed Fiber": 3, "Swamp Lily": 2}),
        "r_flame_edge": ("Flame Edge", "Ember Ridge", BLADES + ("Axe",), "TEN", 7, 5, None, 0,
                         handlers._flame_edge, "For 3 turns Clest's hits deal + TEN x 0.5 + 3.",
                         {"Ember Shard": 3, "Obsidian Shard": 2}),
        "r_cinder_guard": ("Cinder Guard", "Ember Ridge", None, "VIT", 6, 5, None, 0, handlers._cinder_guard,
                           "Puts out Burning and Poison; can't be set Burning and RES +25 "
                           "for 4 enemy turns.", {"Obsidian Shard": 3, "Charcoal Lump": 2}),
        "r_briar_rush": ("Briar Rush", "Briar Pass", ("Dual Blades", "Dagger"), "DEX", 10, 3,
                         lambda a, w, c: 0.35 * w + 0.25 * a["DEX"], 0, handlers._briar_rush,
                         "3 hits of 35% ATK + 25% DEX. Each has a 40% chance to cause Bleeding.",
                         {"Bramble Thorn": 4, "Hawk Feather": 2}),
        "r_hawk_eye": ("Hawk Eye", "Briar Pass", ("Bow", "Spear", "Dagger"), "DEX", 6, 4, None, 0,
                       handlers._hawk_eye, "Hit chance x1.5 and crit chance +25% for 2 turns.",
                       {"Hawk Feather": 4, "Heather Sprig": 1}),
        "r_magma_breaker": ("Magma Breaker", "Cinder Caldera", HEAVY3, "BRU", 12, 4,
                            lambda a, w, c: a["BRU"] * 3.5 + w + 12, 0, handlers._magma_breaker,
                            "Costs 15% of current HP. Deals BRU x 3.5 + WAM + 12.",
                            {"Slag Lump": 3, "Ember Glass": 1}),
        "r_scale_ward": ("Scale Ward", "Cinder Caldera", None, "VIT", 8, 6, None, 0, handlers._scale_ward,
                         "DEF + VIT x 0.5 and RES +10 for 6 enemy turns.",
                         {"Obsidian Shard": 3, "Slag Lump": 2}),
        "r_skyfall": ("Skyfall", "Windworn Highlands", ("Greatsword", "Spear", "Bow"), "BRU/DEX",
                      14, 5, lambda a, w, c: max(a["BRU"], a["DEX"]) * 3 + w + 10, 20,
                      lambda b, s, l: handlers._bs()._hit(b, s, l),
                      "Deals (the higher of BRU and DEX) x 3 + WAM + 10, +20% crit chance.",
                      {"Raw Iron Ore": 4, "Hawk Feather": 3}),
        "r_gale_step": ("Gale Step", "Windworn Highlands", BLADES + ("Bow",), "DEX", 8, 5, None, 0,
                        handlers._gale_step, "EVA x2 for 2 enemy turns, and Clest acts again at once.",
                        {"Dewsilk": 2, "Hawk Feather": 3}),
        # hits on more than one enemy (DRAFT)
        "r_sweep": ("Sweeping Blow", "Looming Forest", HEAVY3, "BRU", 7, 2,
                    lambda a, w, c: a["BRU"] * 1.6 + w + 4, 0, handlers._sweep,
                    "Hits every enemy: BRU x 1.6 + WAM + 4 on the target, 60% of that on "
                    "each of the others.",
                    {"Wood": 4, "Bark Chip": 3, "Thistle Down": 1}),
        "r_pierce": ("Piercing Thrust", "Mucky Swamp", ("Spear", "Bow"), "DEX", 6, 1,
                     lambda a, w, c: a["DEX"] * 1.8 + w + 4, 10, handlers._pierce,
                     "DEX x 1.8 + WAM + 4 through the target, then half of that into the "
                     "enemy behind it.",
                     {"Reed Fiber": 3, "Muck Gland": 2}),
    }
