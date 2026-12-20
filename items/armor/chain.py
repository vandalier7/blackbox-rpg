"""Chain equipment."""
from .base import Armor

ARMOR = {
    "Chain Coif": Armor("Chain", "Headgear", .5, 1.5, -.1, 0, 45, "Interlocking rings protect the head."),
    "Chainmail": Armor("Chain", "Chestplate", 1.2, 3, -.4, 1, 85, "Woven metal rings disperse the force of a blow."),
    "Chain Leggings": Armor("Chain", "Leg Plates", .8, 2, -.3, 0, 50, "Flexible mail guards the legs."),
}

ARMOR_RECIPES = {
}
