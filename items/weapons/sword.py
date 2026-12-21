"""Sword weapons."""
from .base import Weapon

STARTER = Weapon("Sword", "Sword", 22, 103, 0, {'BRU': 0.2})

ITEMS = {
    "Sword": ("Sword", "Common", "PLACEHOLDER. A plain, honest blade."),
}

NEW_WEAPONS = [
    (Weapon("Bog Iron Sword", "Sword", 24, 103, -10, {'BRU': 0.25}),
     "Common", 320, "Blades", "Heavier than it looks, sharper than it should be."),
    (Weapon("Thornbrand", "Sword", 24, 107, -10, {'BRU': 0.2, 'DEX': 0},
            special="Barbed"),
     "Uncommon", 700, "Blades", "Thorn Barbs set along the fuller.\nHits can cause Bleeding."),
]

WEAPON_RECIPES = {
    "Bog Iron Sword": {"Bog Iron": 6, "Wood": 2},
    "Thornbrand": {"Raw Iron Ore": 4, "Thorn Barb": 3},
}
