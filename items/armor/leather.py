"""Leather equipment."""
from .base import Armor

ARMOR = {
    "Leather Cap": Armor("Leather", "Headgear", .3, .5, 0, 2, 30, "A soft cap that barely weighs a thing."),
    "Leather Vest": Armor("Leather", "Chestplate", .6, 1, 0, 2, 60, "Flexible leather keeps movement unrestricted."),
    "Leather Leggings": Armor("Leather", "Leg Plates", .4, .5, 0, 1, 35, "Supple protection for the legs."),
    "Leather Boots": Armor("Leather", "Boots", .2, 0, 0, 3, 25, "Light soles for quick footwork."),
}

ARMOR_RECIPES = {
    "Bark Vest": ("Uncommon", "Leather", "Chestplate", 1.0, 1, 0, 2,
                  "Bark chips sewn over ironbark strips. Light and tough.",
                  {"Bark Chip": 6, "Ironbark": 2}),
    "Lurker Hide Coat": ("Uncommon", "Leather", "Chestplate", 1.4, 2, 0, 4,
                         "A thicket cat's hide. Quiet, and hard to pin down.",
                         {"Lurker Hide": 4, "Bramble Thorn": 2}),
    "Hawk Feather Boots": ("Uncommon", "Leather", "Boots", 0.5, 0, 0.3, 6,
                           "Feathered boots. Quick steps.",
                           {"Hawk Feather": 4, "Lurker Hide": 1}),
}
