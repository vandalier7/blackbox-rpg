"""Hammer weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Hammer", "Hammer", lambda a: a["BRU"] + a["VIT"] + 5,
                 _acc(80, 1.0), -2)

ITEMS = {
    "Hammer": ("Hammer", "Common", "PLACEHOLDER. Heavy, blunt, and honest."),
}

NEW_WEAPONS = [
    (Weapon("Ironbark Maul", "Hammer", lambda a: a["BRU"] + a["VIT"] * 1.2 + 6,
            _acc(80, 1.0), -2),
     "Common", 380, "Heavy", "A knot of ironbark on a long handle."),
    (Weapon("Golemfist", "Hammer", lambda a: a["BRU"] * 1.1 + a["VIT"] + 7,
            _acc(78, 1.0), -3, special="Concussive"),
     "Rare", 1400, "Heavy", "A golem's core set in iron.\nHits can Stun."),
]

WEAPON_RECIPES = {
    "Ironbark Maul": {"Ironbark": 5, "Wood": 3},
    "Golemfist": {"Lesser Golem Core": 2, "Raw Iron Ore": 4},
}
