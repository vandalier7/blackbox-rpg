"""Dagger weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Dagger", "Dagger", lambda a: a["BRU"] * 0.5 + a["DEX"] + 3,
                 _acc(90, 2.0), 1)

ITEMS = {
    "Dagger": ("Dagger", "Common", "PLACEHOLDER. The cheapest one on the stall."),
}

NEW_WEAPONS = [
    (Weapon("Obsidian Fang", "Dagger", lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.1 + 4,
            _acc(92, 2.0), 1, special="Keen"),
     "Uncommon", 520, "Blades", "A volcanic glass edge.\n+8% critical chance."),
]

WEAPON_RECIPES = {
    "Obsidian Fang": {"Obsidian Shard": 3, "Reed Fiber": 2},
}
