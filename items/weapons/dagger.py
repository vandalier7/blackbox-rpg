"""Dagger weapons."""
from .base import Weapon

STARTER = Weapon("Dagger", "Dagger", 16, 108, 40, {'BRU': 0.02, 'DEX': 0.08})

BANDIT_KNIFE = Weapon("Bandit's Knife", "Dagger", STARTER.starting_atk,
                      STARTER.acc, STARTER.spd, STARTER.bonuses)

ITEMS = {
    BANDIT_KNIFE.name: ("Dagger", "Uncommon", "The knife that caught Clest in the arm."),
    "Dagger": ("Dagger", "Common", "PLACEHOLDER. The cheapest one on the stall."),
}

NEW_WEAPONS = [
    (Weapon("Obsidian Fang", "Dagger", 18, 112, 10, {'BRU': 0, 'DEX': 0.1},
            special="Keen"),
     "Uncommon", 520, "Blades", "A volcanic glass edge.\n+8% critical chance."),
]

WEAPON_RECIPES = {
    "Obsidian Fang": {"Obsidian Shard": 3, "Reed Fiber": 2},
}
