"""active_skills.py - Clest's active skills, one per node of the Active Web.

Every non-root node of skillweb.DEMO_NODES has an entry here under the same
key (saves store learned node keys, so keys never change). skillweb takes
each node's name and description from here through web_nodes().

What is CONFIRMED and what is PROPOSED
--------------------------------------
- The first ring (Bash, Precise Strike, Body Slam, Roar) is the owner's
  confirmed Rank I design from COMBAT_DESIGN.md and matches it exactly.
- Everything in rings 2-4 is a PROPOSAL for the owner to review: names,
  formulas, SP costs, cooldowns, weapon lists and new status effects.
  Each such skill has confirmed=False. Treat its numbers as placeholders.
- Nothing here is executed by combat.py yet. Combat still lacks skills,
  crits and status effects; the `power` functions and STATUSES are the
  data that implementation will read.

Conventions (from COMBAT_DESIGN.md)
-----------------------------------
- WAM is the weapon attack modifier: the flat constant in the equipped
  weapon's ATK formula (Greatsword +8), not its whole ATK. wam() works it
  out by calling the weapon's own ATK function with every attribute at 0.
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


# Weapon groups. The first two are the confirmed first-ring lists.
HEAVY = ("Greatsword", "Axe", "Hammer", "Staff")                    # Bash
FINESSE = ("Sword", "Dagger", "Dual Blades", "Bow", "Spear")         # Precise Strike
BLADES = ("Sword", "Dagger", "Dual Blades")
MELEE = tuple(c for c in (w.cls for w in weapons.WEAPONS.values()) if c != "Bow")

RINGS = {1: "Rank I (confirmed)", 2: "proposed", 3: "proposed", 4: "proposed"}


# Status effects skills apply. Stunned is confirmed; the rest are PROPOSED.
# turns counts the affected fighter's own turns unless it says otherwise.
STATUSES = {
    "Stunned": "Loses its next turn. (Confirmed.)",
    "Exposed": "PROPOSED. DEF halved while it lasts.",
    "Bleeding": "PROPOSED. Loses 3 HP at the end of each round, "
                "bypassing DEF and RES. Stacks up to 5.",
    "Guarded": "PROPOSED. Takes a percentage less damage from enemy attacks.",
    "Steadfast": "PROPOSED. Cannot be Stunned.",
    "Exhausted": "PROPOSED. Clest skips her next turn (a skill's recoil).",
    "Berserk": "PROPOSED. BRU +50% and +20 crit chance; DEF halved; "
               "cannot Defend or use items.",
    "Unbroken": "PROPOSED. The first hit that would drop Clest to 0 HP "
                "leaves her at 1 HP instead, then this ends.",
}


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

    def damage(self, attrs, weapon_class, **ctx):
        """Raw damage of one hit, before defenses; None for non-damaging skills."""
        if self.power is None:
            return None
        return self.power(attrs, wam(weapon_class), ctx)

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


def wam(weapon_class):
    """Weapon attack modifier: the weapon's ATK with every attribute at 0."""
    return weapons.weapon_for(weapon_class).atk(dict.fromkeys(weapons.ATTRS, 0))


def _missing(ctx):
    return 1 - ctx.get("hp_frac", 1.0)


_SKILLS = [
    # ------------------------------------------------ ring 1 (confirmed)
    Skill("bash", "Bash", 1, "A heavy blow.",
          "Deals BRU x 2 + WAM + 5.", sp=6, cooldown=2, weapons=HEAVY,
          power=lambda a, w, c: a["BRU"] * 2 + w + 5, confirmed=True),
    Skill("precise", "Precise Strike", 1, "A high-critical strike.",
          "Deals DEX x 2 + WAM + 5 with +70 crit chance (80% total).",
          sp=8, cooldown=2, weapons=FINESSE, crit=70,
          power=lambda a, w, c: a["DEX"] * 2 + w + 5, confirmed=True),
    Skill("slam", "Body Slam", 1, "Throw your whole weight at the enemy.",
          "Deals VIT x 1.5 + DEF. On a hit the enemy is Stunned for 1 turn.",
          sp=10, cooldown=4, status=("Stunned", 1),
          power=lambda a, w, c: a["VIT"] * 1.5 + c.get("defense", 0), confirmed=True),
    Skill("roar", "Roar", 1, "Gain BRU as HP falls.",
          "For 2 turns, BRU rises by BRU x missing HP fraction "
          "(+70% at 30% HP). Does not stack.", sp=5, cooldown=4, confirmed=True),

    # ------------------------------------------------ ring 2 (proposed)
    Skill("crush", "Crushing Blow", 2, "A blow that goes through armor.",
          "Deals BRU x 2.5 + WAM + 8, ignoring the enemy's DEF.",
          sp=10, cooldown=3, weapons=HEAVY,
          power=lambda a, w, c: a["BRU"] * 2.5 + w + 8),
    Skill("flurry", "Flurry", 2, "Three quick cuts.",
          "Strikes 3 times for DEX x 0.8 + WAM each. Each strike rolls "
          "to hit and crit on its own.", sp=10, cooldown=3, weapons=BLADES,
          hits=3, power=lambda a, w, c: a["DEX"] * 0.8 + w),
    Skill("bulwark", "Bulwark", 2, "Plant your feet and take it.",
          "Clest is Guarded (40% less damage) for the next 2 enemy turns.",
          sp=8, cooldown=4, status=("Guarded", 2)),
    Skill("defiance", "Defiance", 2, "Shrug off what holds you down.",
          "Removes Clest's debuffs and grants +15% RES for 3 turns.",
          sp=6, cooldown=4),
    Skill("lunge", "Lunge", 2, "Close the gap in one stride.",
          "Deals BRU + DEX + WAM + 5 with +25 crit chance.",
          sp=9, cooldown=2, weapons=("Sword", "Spear", "Dagger", "Greatsword"),
          crit=25, power=lambda a, w, c: a["BRU"] + a["DEX"] + w + 5),
    Skill("guard", "Guarded Strike", 2, "Attack without dropping your guard.",
          "Deals DEX x 1.5 + WAM, then Clest is Guarded (30% less damage) "
          "against the next enemy attack.", sp=8, cooldown=2, weapons=MELEE,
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
