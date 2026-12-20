"""Bow weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Bow", "Bow", lambda a: a["DEX"] * 2.0 + 8, _acc(70, 2.0), -2,   # was DEX x2.5 + 3 (2026-12-18)
                 special="Opening Advantage")

ITEMS = {
    "Bow": ("Bow", "Common", "PLACEHOLDER. Quiet, and kind to the shoulders."),
}

NEW_WEAPONS = [
    (Weapon("Heartwood Longbow", "Bow", lambda a: a["DEX"] * 2.2 + 9,
            _acc(76, 2.0), -2, special="Opening Advantage"),
     "Rare", 1200, "Reach", "Old wood that remembers how to bend."),
]

WEAPON_RECIPES = {
    "Heartwood Longbow": {"Heartwood": 2, "Dewsilk": 2},
}
