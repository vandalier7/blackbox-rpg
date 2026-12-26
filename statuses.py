"""Battle status descriptions, stacking limits and effect groups."""

# Status effects skills apply. Stunned is confirmed; the rest are PROPOSED.
# turns counts the affected fighter's own turns unless it says otherwise.
SKILL_STATUSES = {
    "Stunned": "Loses its turns until the stun expires.",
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

DEBUFFS = ("Stunned", "Exhausted", "Exposed", "Bleeding")
LOSES_TURN = ("Stunned", "Exhausted")
BLEED_DAMAGE = 3       # PROPOSED: HP per stack per round
BLEED_CAP = 5

DOT_KINDS = ("Burning", "Poisoned")
POISON_CAP = 3             # PLACEHOLDER: Poisoned stacks at most this high

# ================================================================ statuses
# All PROPOSED. "turns" in a skill's call; the clock decides what a turn is
# (battle_skills: "own" = the holder's own turns, "round" = end of round).

ENEMY_STATUSES = {
    # on Clest
    "Dazzled":  "Clest's hit chance x0.7.",
    "Hesitant": "Clest deals half damage with attacks and skills.",
    "Rooted":   "Prevents the party from escaping.",
    "Slowed":   "Clest's SPD -30 (feeds the speed counter too).",
    "Sapped":   "Clest's attacks cost +1 SP and skills +2 SP.",
    "Weakened": "Clest's BRU and DEX x0.8.",
    "Burning":  "Fixed damage at the end of each round (no DEF/RES); "
                "doesn't stack, a new Burn refreshes it.",
    "Poisoned": "Fixed damage per stack at the end of each round; "
                "stacks to 3.",
    # on enemies (they give themselves these)
    "Regrowth": "Restores up to 100 HP once at the start of battle. Removed by the Resin Stake.",
    "Hardened": "The enemy's DEF + an amount.",
    "Enraged":  "The enemy's damage x an amount.",
    "Evasive":  "The enemy's EVA x an amount.",
    "Hasted":   "The enemy's SPD + an amount.",
    "Thorn Armor": "Clest takes back part of each hit that lands on it.",
    # "Guarded" (damage cut) and "Stunned" are the game's own and are reused.
}
ENEMY_DEBUFFS = ("Hesitant", "Dazzled", "Rooted", "Slowed", "Sapped", "Weakened",
                 "Burning", "Poisoned")

STATUSES = {**SKILL_STATUSES, **ENEMY_STATUSES}

DOTS = ("Burning", "Poisoned", "Bleeding")
SOOTHE_FOR = ("Hesitant", "Poisoned", "Burning", "Bleeding", "Dazzled", "Rooted", "Slowed", "Sapped",
              "Weakened", "Exposed")
ENEMY_DEBUFFS_ALL = ("Poisoned", "Burning", "Bleeding", "Exposed", "Slowed", "Dazzled",
                     "Blunted", "Marked", "Stunned", "Gripped")

GOOD_STATUSES = {"Regrowth", "Hasted", "Kindled", "Barkhide", "Scale Ward", "Braced", "Thorn Coat",
                 "Flame Edge", "Cinder Guard", "Hawk Eye", "Sanctuary", "Unbroken",
                 "Smoke", "Counter", "Riposte", "Counterguard", "Deflect", "Iron Skin",
                 "Bark Skin", "Hardened", "Burrowed", "Enraged", "Berserk",
                 "Guarded", "Steadfast", "Fortress", "Evasive", "Endure", "Defiance",
                 "Thorn Armor", "Roar", "Last Stand"}
