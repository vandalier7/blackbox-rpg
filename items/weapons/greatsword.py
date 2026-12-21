"""Greatsword weapons."""
from .base import Weapon

STARTER = Weapon("Greatsword", "Greatsword", 32, 94, -30, {'BRU': 0.4})

ITEMS = {
    "Greatsword": ("Greatsword", "Common", "PLACEHOLDER. Slow, and it hits like a door."),
}

NEW_WEAPONS = [
    (Weapon("Magma Cleaver", "Greatsword", 35, 92, -40, {'BRU': 0.45},
            special="Searing"),
     "Epic", None, "Heavy", "Cooled around a Magma Core.\nHits sear for 3 extra damage."),
]

WEAPON_RECIPES = {
    "Magma Cleaver": {"Magma Core": 1, "Raw Iron Ore": 6, "Ember Glass": 2},
}

SHOP_WEAPONS = [
    (Weapon("Bog Iron Greatsword", "Greatsword", 35, 96, -30, {'BRU': 0.38}),
     "Uncommon", 650, "Heavy", "Bog iron, folded thick.\nSlow, but nothing shrugs it off."),
]
