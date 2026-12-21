"""Spear weapons."""
from .base import Weapon

STARTER = Weapon("Spear", "Spear", 23, 105, 10, {'BRU': 0.05, 'DEX': 0.1})

ITEMS = {
    "Spear": ("Spear", "Common", "PLACEHOLDER. Reach is its own kind of armor."),
}

NEW_WEAPONS = [
    (Weapon("Reed Pike", "Spear", 24, 103, -30, {'BRU': 0.05, 'DEX': 0.26}),
     "Common", 300, "Reach", "A light spear on a bundled reed shaft.\nLess reach, quicker hands."),
]

WEAPON_RECIPES = {
    "Reed Pike": {"Reed Fiber": 5, "Flint": 2},
}
