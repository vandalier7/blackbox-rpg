"""Axe weapons."""
from .base import Weapon

STARTER = Weapon("Axe", "Axe", 31, 88, -10, {'BRU': 0.4})

ITEMS = {
    "Axe": ("Axe", "Common", "PLACEHOLDER. Meant for trees, works on other things."),
}

NEW_WEAPONS = [
    (Weapon("Ember Hatchet", "Axe", 32, 96, -20, {'BRU': 0.35},
            special="Searing"),
     "Uncommon", 600, "Heavy", "The head never cools.\nHits sear for 3 extra damage."),
]

WEAPON_RECIPES = {
    "Ember Hatchet": {"Ember Shard": 3, "Bog Iron": 3, "Wood": 2},
}
