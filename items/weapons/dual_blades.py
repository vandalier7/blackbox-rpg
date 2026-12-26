"""Dual Blades weapons. (Every dagger became one of these, 2026-12-26.)"""
from .base import Weapon

STARTER = Weapon("Dual Blades", "Dual Blades", 20, 95, 30, {'BRU': 0.1, 'DEX': 0.15})

BANDIT_KNIFE = Weapon("Bandit's Knife", "Dual Blades", STARTER.starting_atk,
                      STARTER.acc, STARTER.spd, STARTER.bonuses)

ITEMS = {
    BANDIT_KNIFE.name: ("Dual Blades", "Uncommon", "The knife that caught Clest in the arm, paired with a plain one."),
    "Dual Blades": ("Dual Blades", "Common", "PLACEHOLDER. A matched pair, light and quick."),
}

NEW_WEAPONS = [
    (Weapon("Obsidian Fang", "Dual Blades", 21, 112, 10, {'BRU': 0, 'DEX': 0.1},
            special="Keen"),
     "Uncommon", 520, "Blades", "A pair of volcanic glass edges.\n+8% critical chance."),
    (Weapon("Dewsilk Twins", "Dual Blades", 22, 108, 10, {'BRU': 0.04, 'DEX': 0.1},
            special="Barbed"),
     "Uncommon", 650, "Blades", "Two thin blades bound in dewsilk.\nHits can cause Bleeding."),
]

WEAPON_RECIPES = {
    "Obsidian Fang": {"Obsidian Shard": 3, "Reed Fiber": 2},
    "Dewsilk Twins": {"Raw Iron Ore": 3, "Dewsilk": 4},
}
