"""Rune recipes, drops and skill/spell definitions.

The battle system supplies callbacks when it loads the catalogs.
"""
RUNE_RECIPES = {"Ward Rune": {"Rock Essence": 3, "Lesser Golem Core": 1}}
ITEM = ("Rune", "Uncommon", "A rune. Use it from the bag to learn it.")

HEAVY3 = ("Greatsword", "Axe", "Hammer")
BLADES = ("Sword", "Dagger", "Dual Blades")
MELEE = ("Sword", "Dagger", "Dual Blades", "Greatsword", "Axe", "Hammer", "Spear", "Staff")

# key: (name, area, weapons (None = any), attribute, SP, cooldown, power fn
#       or None, crit bonus, handler, effect text, recipe)
def skills(handlers):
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
        "r_leech": ("Leech Strike", "Mucky Swamp", MELEE, "BRU", 8, 3,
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
                      "Deals DEX x 1.5 + WAM; the enemy is Slowed (SPD -4) for 2 turns.",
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
                         lambda a, w, c: a["DEX"] * 0.7 + w, 0, handlers._briar_rush,
                         "3 hits of DEX x 0.7 + WAM; each may cause Bleeding (40%).",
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

def spells(handlers):
    return {
        "Thornburst": ("Charred Hillside", 12, handlers._thornburst,
                       "Thorns burst under every enemy: 6 + 2 per Pine level to each.",
                       {"Ember Ash": 3, "Bramble Thorn": 2, "Charcoal Lump": 1}),
        "Mend": ("Looming Forest", 6, handlers._mend, "Heals Clest 12 + 3 per Pine level.",
                 {"Glowing Moss": 3, "Wisp Light": 1, "Heartwood": 1}),
        "Soothe": ("Mucky Swamp", 5, handlers._soothe, "Clears Clest's debuffs and heals 5.",
                   {"Swamp Lily": 3, "Pond Pearl": 1}),
        "Sap": ("Charred Hillside", 7, handlers._sap, "The enemy deals 20% less damage for 3 turns.",
                {"Ember Ash": 3, "Hawk Feather": 2, "Charcoal Lump": 1}),
        "Snare": ("Hollowroot Weald", 6, handlers._snare, "The enemy is Slowed (SPD -4) for 3 turns.",
                  {"Spore Dust": 4, "Puffcap Spores": 2}),
        "Tidecall": ("Saltwind Coast", 6, handlers._tidecall,
                     "Adds Regen: 1 stack, 2 below half HP, 3 below a quarter.",
                     {"Sea Glass": 2, "Sea Salt": 3, "Glowing Moss": 1}),
        "Drain": ("Sunken Fen", 0, handlers._drain, "Hits the enemy for 8 + 2 per Pine level; Pine +8 MP.",
                  {"Toad Gland": 2, "Peat": 2, "Pond Pearl": 1}),
        "Kindle": ("Ember Ridge", 8, handlers._kindle, "Clest deals 15% more damage for 3 turns.",
                   {"Ember Ash": 4, "Ember Glass": 1}),
        "Haste": ("Briar Pass", 8, handlers._haste, "Clest SPD +4 for 3 turns.",
                  {"Heather Sprig": 3, "Hawk Feather": 2, "Rock Essence": 1}),
        "Renew": ("Cinder Caldera", 12, handlers._renew, "Clest survives the next lethal hit at 1 HP.",
                  {"Imp Horn": 2, "Ember Glass": 1}),
        "Sanctuary": ("Windworn Highlands", 20, handlers._sanctuary,
                      "Neither of them takes damage for one enemy turn.",
                      {"Rune Shard": 1, "Dewsilk": 2, "Rock Essence": 3}),
    }

# Rare drops (owner: runes can drop). enemy -> {rune key: chance}. Each
# miniboss always drops its rune.
RUNE_DROPS = {
    "Flower Sprite": {"r_petal_feint": 0.02}, "Rock Sprite": {"r_stone_skin": 0.02},
    "Bark Sprite": {"r_barkhide": 0.02}, "Glade Wisp": {"Mend": 0.01},
    "Mire Toad": {"r_leech": 0.02, "r_mire_grip": 0.01, "r_second_breath": 0.01},
    "Reed Stalker": {"r_venom_jab": 0.02}, "Muddle Sprite": {"Soothe": 0.01},
    "Stone Warden": {"r_brace": 0.02, "r_skyfall": 0.01}, "Ember Sprite": {"r_spark": 0.02, "r_flame_edge": 0.01},
    "Crag Hawk": {"Sap": 0.01, "r_hawk_eye": 0.02, "Haste": 0.01},
    "Thicket Lurker": {"r_hunters_mark": 0.02, "r_briar_rush": 0.01}, "Spore Puff": {"Snare": 0.01},
    "Sand Skitter": {"r_riptide": 0.02}, "Tidepool Snapper": {"r_shell_crack": 0.02},
    "Obsidian Crawler": {"r_cinder_guard": 0.02}, "Magma Centipede": {"r_magma_breaker": 0.02},
    "Vent Imp": {"Renew": 0.01},
    "Old Bramblehide": {"r_thorn_coat": 1.0}, "Saltwind Hermit": {"Tidecall": 1.0},
    "Mire Queen": {"Drain": 1.0}, "Cinder Matron": {"Kindle": 1.0},
    "Windworn Roc": {"r_gale_step": 1.0}, "Caldera Drake": {"r_scale_ward": 1.0},
}
# the multi-enemy runes (DRAFT rates)
for _enemy, _key, _rate in (("Thicket Lurker", "r_sweep", 0.01), ("Bark Sprite", "r_sweep", 0.01),
                            ("Mire Toad", "r_pierce", 0.01), ("Ember Sprite", "Thornburst", 0.01)):
    RUNE_DROPS.setdefault(_enemy, {})[_key] = _rate
RUNE_STACK = 10

# Passive runes: key: (name, areas, effect, recipe)
PASSIVE_RUNES = {
    "pr_bark_heart": ("Bark Heart", "Lush Expanse and Looming Forest", "DEF +2.",
                      {"Bark Chip": 4, "Ironbark": 2, "Flower Essence": 2}),
    "pr_ember_blood": ("Ember Blood", "Mucky Swamp and Charred Hillside",
                       "Poison and Burning hurt Clest half as much.",
                       {"Toad Gland": 2, "Ember Shard": 2, "Swamp Lily": 1}),
    "pr_light_sleeper": ("Light Sleeper", "Hollowroot Weald and Saltwind Coast",
                         "Rest ambushes 20% less likely; EVA +3.",
                         {"Lurker Hide": 1, "Driftwood": 2, "Cap Mushroom": 2}),
    "pr_mire_patience": ("Mire Patience", "Sunken Fen and Ember Ridge",
                         "Each Regen stack heals 1 more.",
                         {"Peat": 2, "Reed Fiber": 2, "Obsidian Shard": 2}),
    "pr_drakeheart": ("Drakeheart", "Briar Pass and Cinder Caldera",
                      "Below 30% HP: +20% damage and RES +10.",
                      {"Heather Sprig": 2, "Slag Lump": 2, "Ember Glass": 1}),
    "pr_windborne": ("Windborne", "Windworn Highlands",
                     "Speed bonus: Clest's extra turns come sooner (threshold 8 -> 7).",
                     {"Hawk Feather": 4, "Dewsilk": 2, "Raw Iron Ore": 2}),
}
PASSIVE_RUNE_DROPS = {
    "Bark Sprite": "pr_bark_heart", "Mire Toad": "pr_ember_blood",
    "Thicket Lurker": "pr_light_sleeper", "Reed Stalker": "pr_mire_patience",
    "Magma Centipede": "pr_drakeheart", "Crag Hawk": "pr_windborne",
}
PASSIVE_RUNE_DROP = 0.01

def rune_name(key, skills):
    if key in skills:
        return skills[key][0] + " Rune"
    if key in PASSIVE_RUNES:
        return PASSIVE_RUNES[key][0] + " Rune"
    return key + " Rune"


def rune_table(skills, spells):
    """rune item name -> ("skill"/"spell", key)."""
    out = {rune_name(k, skills): ("skill", k) for k in skills}
    out.update({rune_name(k, skills): ("spell", k) for k in spells})
    out.update({rune_name(k, skills): ("passive", k) for k in PASSIVE_RUNES})
    return out
