"""
testcontent/humans.py - humans and villages for the TEST BUILD's new areas.

The humans themselves (Bandit, Poacher, Deserter, Hedge Mage), the ambush,
their loot and the village hearth live in the base game's humans.py, so
both builds have them. This file only adds the test areas: who turns up
in each, and a village in each (a patch where a camp is always lit).
Levels come from the test areas' AREA_LEVELS (world.py). PLACEHOLDER rates.
"""

import humans

# area -> {human: (lo, hi) encounter rate per roll}; sprites run 0.12-0.40
SPAWNS = {
    "Saltwind Coast": {"Bandit": (0.03, 0.05), "Poacher": (0.03, 0.06)},
    "Hollowroot Weald": {"Poacher": (0.03, 0.06), "Hedge Mage": (0.03, 0.05)},
    "Sunken Fen": {"Hedge Mage": (0.03, 0.06), "Deserter": (0.02, 0.04)},
    "Windworn Highlands": {"Deserter": (0.03, 0.06), "Bandit": (0.03, 0.05)},
    "Ember Ridge": {"Deserter": (0.03, 0.05), "Hedge Mage": (0.03, 0.05)},
    "Cinder Caldera": {"Bandit": (0.02, 0.04), "Deserter": (0.02, 0.04),
                       "Hedge Mage": (0.02, 0.04)},
}

VILLAGES = {
    "Saltwind Coast": "Driftmoor",
    "Hollowroot Weald": "Mossbridge",
    "Sunken Fen": "Bogsend",
    "Windworn Highlands": "Windrest",
    "Ember Ridge": "Ashfall",
    "Cinder Caldera": "Last Ember",
    "Reedwater Crossing": "Willowbank",
    "Mossveil Grove": "Fernwick",
}


def apply(ns):
    humans.HUMAN_SPAWNS.update(SPAWNS)
    humans.VILLAGES.update(VILLAGES)
    from testcontent.world import VILLAGE_AREAS
    for area, rule in ns["RULES"].items():
        if area in VILLAGE_AREAS:
            rule.requires[humans.VILLAGE] = 1
        else:
            rule.requires.pop(humans.VILLAGE, None)
