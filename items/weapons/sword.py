"""Sword weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Sword", "Sword", lambda a: a["BRU"] * 1.5 + 5,
                 _acc(90, 1.5), -1)

ITEMS = {
    "Sword": ("Sword", "Common", "PLACEHOLDER. A plain, honest blade."),
}

NEW_WEAPONS = [
    (Weapon("Bog Iron Sword", "Sword", lambda a: a["BRU"] * 1.6 + 6,
            _acc(88, 1.5), -1),
     "Common", 320, "Blades", "Heavier than it looks, sharper than it should be."),
    (Weapon("Thornbrand", "Sword", lambda a: a["BRU"] * 1.4 + a["DEX"] * 0.3 + 5,
            _acc(92, 1.5), -1, special="Barbed"),
     "Uncommon", 700, "Blades", "Thorn Barbs set along the fuller.\nHits can cause Bleeding."),
]

WEAPON_RECIPES = {
    "Bog Iron Sword": {"Bog Iron": 6, "Wood": 2},
    "Thornbrand": {"Raw Iron Ore": 4, "Thorn Barb": 3},
}
