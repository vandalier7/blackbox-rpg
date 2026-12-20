"""Armor catalog and equipment bonuses."""
from .base import Armor
from . import leather, chain, metal

ARMOR = {**leather.ARMOR, **chain.ARMOR, **metal.ARMOR}
# Armor recipes: name -> (rarity, kind, slot, DEF, RES, SPD, EVA, desc, needs)
ARMOR_RECIPES = {**leather.ARMOR_RECIPES, **chain.ARMOR_RECIPES, **metal.ARMOR_RECIPES}
ARMOR_MINUTES = 60

def bonuses(gear):
    """Only equipped items in their proper slots contribute."""
    pieces = [ARMOR[name] for slot, name in gear.items()
              if name in ARMOR and ARMOR[name].slot == slot]
    return {key: sum(getattr(piece, attr) for piece in pieces)
            for key, attr in (("DEF", "defense"), ("RES", "resistance"),
                              ("SPD", "speed"), ("EVA", "evasion"))}
