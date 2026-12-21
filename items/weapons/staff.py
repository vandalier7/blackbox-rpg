"""Staff weapons."""
from .base import Weapon

STARTER = Weapon("Staff", "Staff", 23, 97, 0, {'BRU': 0.05, 'DEX': 0.05, 'TEN': 0.2})

ITEMS = {
    "Staff": ("Staff", "Common", "PLACEHOLDER. A walking stick that means it."),
}

NEW_WEAPONS = [
    (Weapon("Sprite-Glass Staff", "Staff", 24, 100, 0, {'BRU': 0.05, 'DEX': 0.05, 'TEN': 0.15},
            special="Attuned"),
     "Uncommon", 550, "Reach", "Sprite Dust fused into glass.\nPine's healing +25%."),
    (Weapon("Lily Rod", "Staff", 21, 100, 0, {'DEX': 0, 'TEN': 0.25},
            special="Lifebloom"),
     "Uncommon", 500, "Reach", "A swamp lily that never wilts.\nHeals Clest 2 HP each hit."),
]

WEAPON_RECIPES = {
    "Sprite-Glass Staff": {"Sprite Dust": 6, "Wood": 3},
    "Lily Rod": {"Swamp Lily": 4, "Wood": 2},
}
