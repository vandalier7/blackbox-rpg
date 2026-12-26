"""Spear weapons. (Every staff became one of these, 2026-12-26.)"""
from .base import Weapon

STARTER = Weapon("Spear", "Spear", 23, 105, 10, {'BRU': 0.05, 'DEX': 0.1})

ITEMS = {
    "Spear": ("Spear", "Common", "PLACEHOLDER. Reach is its own kind of armor."),
}

NEW_WEAPONS = [
    (Weapon("Reed Pike", "Spear", 24, 103, -30, {'BRU': 0.05, 'DEX': 0.26}),
     "Common", 300, "Reach", "A light spear on a bundled reed shaft.\nLess reach, quicker hands."),
    # these two grow with Tenacity
    (Weapon("Sprite-Glass Spear", "Spear", 24, 100, 0, {'BRU': 0.05, 'DEX': 0.05, 'TEN': 0.15},
            special="Attuned"),
     "Uncommon", 550, "Reach", "Sprite Dust fused into glass.\nPine's healing +25%."),
    (Weapon("Lily Spear", "Spear", 21, 100, 0, {'DEX': 0, 'TEN': 0.25},
            special="Lifebloom"),
     "Uncommon", 500, "Reach", "A swamp lily that never wilts.\nHeals Clest 2 HP each hit."),
]

WEAPON_RECIPES = {
    "Reed Pike": {"Reed Fiber": 5, "Flint": 2},
    "Sprite-Glass Spear": {"Sprite Dust": 6, "Wood": 3},
    "Lily Spear": {"Swamp Lily": 4, "Wood": 2},
}
