"""Hammer weapons."""
from .base import Weapon

STARTER = Weapon("Hammer", "Hammer", 38, 89, -50, {'BRU': 0.35, 'VIT': 0.15})

ITEMS = {
    "Hammer": ("Hammer", "Common", "PLACEHOLDER. Heavy, blunt, and honest."),
}

NEW_WEAPONS = [
    (Weapon("Ironbark Maul", "Hammer", 41, 90, -20, {'BRU': 0.16, 'VIT': 0.25}),
     "Common", 380, "Heavy", "A knot of ironbark on a long handle."),
    (Weapon("Golemfist", "Hammer", 43, 88, -50, {'BRU': 0.5, 'VIT': 0.02},
            special="Concussive"),
     "Rare", 1400, "Heavy", "A golem's core set in iron.\nHits can Stun."),
]

WEAPON_RECIPES = {
    "Ironbark Maul": {"Ironbark": 5, "Wood": 3},
    "Golemfist": {"Lesser Golem Core": 2, "Raw Iron Ore": 4},
}
