"""Clest's passive web and rune passives."""

# The Passive Web (COMBAT_DESIGN.md): its own circle with the four
# attribute roots, branches outward and hybrids between them. It shares
# the active web's Skill Point pool; passives have no slots and no ranks
# and are always on once learned. Plus PASSIVE RUNES, one every two areas
# (owner, 2026-12-19: overrides the doc's "no passive runes"), learned
# from the bag like the other runes, costing no Skill Points.

# key: (name, x, y, effect). Names and effects DRAFT.
PASSIVE_NODES = {
    "BRU": ("Brutality", 0, -7, "Raises brute force damage."),
    "DEX": ("Dexterity", 7, 0, "Raises damage with finesse weapons."),
    "VIT": ("Vitality", 0, 7, "Raises health and defense."),
    "TEN": ("Tenacity", -7, 0, "Raises stamina and resistance."),
    "p_heavy_hands": ("Heavy Hands", 0, -19, "Clest deals 5% more damage."),
    "p_steady_aim": ("Steady Aim", 19, 0, "ACC +8."),
    "p_thick_skin": ("Thick Skin", 0, 19, "Max HP +10%."),
    "p_deep_breath": ("Deep Breath", -19, 0, "+1 SP every round in battle."),
    "p_bonebreaker": ("Bonebreaker", 0, -31, "Critical hits deal x1.7 instead of x1.5."),
    "p_opportunist": ("Opportunist", 22, -22, "+15% damage to an enemy with a debuff."),
    "p_keen_edge": ("Keen Edge", 31, 0, "Crit chance +5%."),
    "p_light_feet": ("Light Feet", 22, 22, "EVA +3, SPD +10."),
    "p_iron_will": ("Iron Will", 0, 31, "25% chance to shrug off a Stun."),
    "p_second_skin": ("Second Skin", -22, 22, "Start every battle with Ward 8."),
    "p_grit": ("Grit", -31, 0, "+15% damage while below half HP."),
    "p_bloodlust": ("Bloodlust", -22, -22, "Heal 5% of max HP after winning a fight."),
    "p_overpower": ("Overpower", 0, -43, "Clest's hits ignore 3 of the enemy's DEF."),
    "p_flow": ("Flow", 43, 0, "After a critical hit, the next skill costs 3 less SP."),
    "p_warm_blood": ("Warm Blood", 0, 43, "Healing Clest receives is 20% stronger."),
    "p_last_light": ("Last Light", -43, 0, "Once per battle, survive a killing blow at 1 HP."),
}
PASSIVE_EDGES = (
    ("BRU", "DEX"), ("DEX", "VIT"), ("VIT", "TEN"), ("TEN", "BRU"),
    ("BRU", "p_heavy_hands"), ("DEX", "p_steady_aim"), ("VIT", "p_thick_skin"),
    ("TEN", "p_deep_breath"),
    ("p_heavy_hands", "p_bonebreaker"), ("p_steady_aim", "p_keen_edge"),
    ("p_thick_skin", "p_iron_will"), ("p_deep_breath", "p_grit"),
    ("p_heavy_hands", "p_opportunist"), ("p_opportunist", "p_steady_aim"),
    ("p_steady_aim", "p_light_feet"), ("p_light_feet", "p_thick_skin"),
    ("p_thick_skin", "p_second_skin"), ("p_second_skin", "p_deep_breath"),
    ("p_deep_breath", "p_bloodlust"), ("p_bloodlust", "p_heavy_hands"),
    ("p_bonebreaker", "p_overpower"), ("p_keen_edge", "p_flow"),
    ("p_iron_will", "p_warm_blood"), ("p_grit", "p_last_light"),
)
# base attribute needed (PROPOSED): ring 1 10, ring 2 13 (hybrids 12 in
# both), ring 3 16
PASSIVE_REQUIREMENTS = {
    "p_heavy_hands": {"BRU": 10}, "p_steady_aim": {"DEX": 10},
    "p_thick_skin": {"VIT": 10}, "p_deep_breath": {"TEN": 10},
    "p_bonebreaker": {"BRU": 13}, "p_keen_edge": {"DEX": 13},
    "p_iron_will": {"VIT": 13}, "p_grit": {"TEN": 13},
    "p_opportunist": {"BRU": 12, "DEX": 12}, "p_light_feet": {"DEX": 12, "VIT": 12},
    "p_second_skin": {"VIT": 12, "TEN": 12}, "p_bloodlust": {"TEN": 12, "BRU": 12},
    "p_overpower": {"BRU": 16}, "p_flow": {"DEX": 16},
    "p_warm_blood": {"VIT": 16}, "p_last_light": {"TEN": 16},
}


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
                     "Speed bonus: Clest's extra turns come sooner (threshold 80 -> 70).",
                     {"Hawk Feather": 4, "Dewsilk": 2, "Raw Iron Ore": 2}),
}
