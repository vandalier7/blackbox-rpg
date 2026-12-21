"""Bow weapons."""
from .base import Weapon

STARTER = Weapon("Bow", "Bow", 29, 82, -10, {'DEX': 0.5},
            special="Opening Advantage")

ITEMS = {
    "Bow": ("Bow", "Common", "PLACEHOLDER. Quiet, and kind to the shoulders."),
}

NEW_WEAPONS = [
    (Weapon("Heartwood Longbow", "Bow", 32, 96, -20, {'DEX': 0.35},
            special="Opening Advantage"),
     "Rare", 1200, "Reach", "Old wood that remembers how to bend."),
]

WEAPON_RECIPES = {
    "Heartwood Longbow": {"Heartwood": 2, "Dewsilk": 2},
}
