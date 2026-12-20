"""Spear weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Spear", "Spear",
                 lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.5 + 8, _acc(85, 1.5), -4)   # was DEX x2 + 5 (2026-12-18)

ITEMS = {
    "Spear": ("Spear", "Common", "PLACEHOLDER. Reach is its own kind of armor."),
}

NEW_WEAPONS = [
    (Weapon("Reed Pike", "Spear", lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.5 + 9,
            _acc(88, 1.5), -3),
     "Common", 300, "Reach", "A light spear on a bundled reed shaft.\nLess reach, quicker hands."),
]

WEAPON_RECIPES = {
    "Reed Pike": {"Reed Fiber": 5, "Flint": 2},
}
