"""Staff weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Staff", "Staff",
                 lambda a: a["BRU"] * 0.5 + a["DEX"] * 0.5 + a["TEN"] + 3,
                 _acc(90, 1.0), 0)

ITEMS = {
    "Staff": ("Staff", "Common", "PLACEHOLDER. A walking stick that means it."),
}

NEW_WEAPONS = [
    (Weapon("Sprite-Glass Staff", "Staff",
            lambda a: a["BRU"] * 0.5 + a["DEX"] * 0.5 + a["TEN"] + 4,
            _acc(90, 1.0), 0, special="Attuned"),
     "Uncommon", 550, "Reach", "Sprite Dust fused into glass.\nPine's healing +25%."),
    (Weapon("Lily Rod", "Staff", lambda a: a["DEX"] * 0.5 + a["TEN"] * 1.3 + 3,
            _acc(90, 1.0), 0, special="Lifebloom"),
     "Uncommon", 500, "Reach", "A swamp lily that never wilts.\nHeals Clest 2 HP each hit."),
]

WEAPON_RECIPES = {
    "Sprite-Glass Staff": {"Sprite Dust": 6, "Wood": 3},
    "Lily Rod": {"Swamp Lily": 4, "Wood": 2},
}
