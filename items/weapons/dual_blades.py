"""Dual Blades weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Dual Blades", "Dual Blades",
                 lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.0 + 3, _acc(85, 2.0), 1)   # was BRU x0.2 + DEX x1.5, SPD +3 (2026-12-18: DEX too strong, BRU builds stuck)

ITEMS = {
    "Dual Blades": ("Dual Blades", "Common", "PLACEHOLDER. A matched pair, light and quick."),
}

NEW_WEAPONS = [
    (Weapon("Dewsilk Twins", "Dual Blades",
            lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.1 + 4, _acc(88, 2.0), 1,
            special="Barbed"),
     "Uncommon", 650, "Blades", "Two thin blades bound in dewsilk.\nHits can cause Bleeding."),
]

WEAPON_RECIPES = {
    "Dewsilk Twins": {"Raw Iron Ore": 3, "Dewsilk": 4},
}
