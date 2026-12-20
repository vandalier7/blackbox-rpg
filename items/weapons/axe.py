"""Axe weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Axe", "Axe", lambda a: a["BRU"] * 1.75 + 5,
                 _acc(85, 1.0), -2)

ITEMS = {
    "Axe": ("Axe", "Common", "PLACEHOLDER. Meant for trees, works on other things."),
}

NEW_WEAPONS = [
    (Weapon("Ember Hatchet", "Axe", lambda a: a["BRU"] * 1.75 + 6,
            _acc(86, 1.0), -2, special="Searing"),
     "Uncommon", 600, "Heavy", "The head never cools.\nHits sear for 3 extra damage."),
]

WEAPON_RECIPES = {
    "Ember Hatchet": {"Ember Shard": 3, "Bog Iron": 3, "Wood": 2},
}
