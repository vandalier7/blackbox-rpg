"""Greatsword weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Greatsword", "Greatsword", lambda a: a["BRU"] * 2 + 8,
                 _acc(85, 1.0), -3)

ITEMS = {
    "Greatsword": ("Greatsword", "Common", "PLACEHOLDER. Slow, and it hits like a door."),
}

NEW_WEAPONS = [
    (Weapon("Magma Cleaver", "Greatsword", lambda a: a["BRU"] * 2.1 + 10,
            _acc(82, 1.0), -4, special="Searing"),
     "Epic", None, "Heavy", "Cooled around a Magma Core.\nHits sear for 3 extra damage."),
]

WEAPON_RECIPES = {
    "Magma Cleaver": {"Magma Core": 1, "Raw Iron Ore": 6, "Ember Glass": 2},
}

SHOP_WEAPONS = [
    (Weapon("Bog Iron Greatsword", "Greatsword", lambda a: a["BRU"] * 2.1 + 10,
            _acc(86, 1.0), -3),
     "Uncommon", 650, "Heavy", "Bog iron, folded thick.\nSlow, but nothing shrugs it off."),
]
