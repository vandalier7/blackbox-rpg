"""Encounter rates, area levels and starred enemy placements."""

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


# Level bands for areas with no AREA_LEVELS entry (the base game has none:
# its sprites keep their own ranges). The test build's areas use theirs.
HUMAN_LEVELS = {
    "Looming Forest": (2, 4),
    "Mucky Swamp": (3, 5),
    "Charred Hillside": (3, 5),
}

# Who turns up where: area -> {human: (lo, hi) encounter rate per roll},
# added to every wild patch of the area except villages. Sprites run
# 0.12-0.40, so these are rare. testcontent/humans.py adds the test areas.
HUMAN_SPAWNS = {
    "Looming Forest": {"Bandit": (0.03, 0.06), "Poacher": (0.03, 0.06)},
    "Mucky Swamp": {"Poacher": (0.03, 0.05), "Hedge Mage": (0.03, 0.05)},
    "Charred Hillside": {"Bandit": (0.03, 0.05), "Deserter": (0.03, 0.06)},
}
# area -> {human: (lo, hi) encounter rate per roll}; sprites run 0.12-0.40
EXTRA_HUMAN_SPAWNS = {
    "Saltwind Coast": {"Bandit": (0.03, 0.05), "Poacher": (0.03, 0.06)},
    "Hollowroot Weald": {"Poacher": (0.03, 0.06), "Hedge Mage": (0.03, 0.05)},
    "Sunken Fen": {"Hedge Mage": (0.03, 0.06), "Deserter": (0.02, 0.04)},
    "Windworn Highlands": {"Deserter": (0.03, 0.06), "Bandit": (0.03, 0.05)},
    "Ember Ridge": {"Deserter": (0.03, 0.05), "Hedge Mage": (0.03, 0.05)},
    "Cinder Caldera": {"Bandit": (0.02, 0.04), "Deserter": (0.02, 0.04),
                       "Hedge Mage": (0.02, 0.04)},
}

