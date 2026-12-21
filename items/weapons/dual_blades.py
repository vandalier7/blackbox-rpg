"""Dual Blades weapons."""
from .base import Weapon

STARTER = Weapon("Dual Blades", "Dual Blades", 20, 95, 30, {'BRU': 0.1, 'DEX': 0.15})

ITEMS = {
    "Dual Blades": ("Dual Blades", "Common", "PLACEHOLDER. A matched pair, light and quick."),
}

NEW_WEAPONS = [
    (Weapon("Dewsilk Twins", "Dual Blades", 22, 108, 10, {'BRU': 0.04, 'DEX': 0.1},
            special="Barbed"),
     "Uncommon", 650, "Blades", "Two thin blades bound in dewsilk.\nHits can cause Bleeding."),
]

WEAPON_RECIPES = {
    "Dewsilk Twins": {"Raw Iron Ore": 3, "Dewsilk": 4},
}
