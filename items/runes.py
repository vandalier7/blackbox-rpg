"""Rune items, recipes and drops. Ability catalogs supply their effects."""
from passive_skills import PASSIVE_RUNES
from spells import rune_spells as spells

from active_skills import HEAVY3, BLADES, RUNE_MELEE as MELEE, rune_skills as skills

RUNE_RECIPES = {"Ward Rune": {"Rock Essence": 3, "Lesser Golem Core": 1}}
ITEM = ("Rune", "Uncommon", "A rune. Use it from the bag to learn it.")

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
