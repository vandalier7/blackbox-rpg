"""Metal equipment."""
from .base import Armor

ARMOR = {
    "Iron Helm": Armor("Metal", "Headgear", .9, .5, -.3, 0, 55, "A sturdy iron helm."),
    "Iron Breastplate": Armor("Metal", "Chestplate", 2, 2, -.8, 0, 100, "Solid plates cover the torso."),
    "Iron Greaves": Armor("Metal", "Leg Plates", 1.3, 1, -.5, 0, 60, "Strapped iron guards for the legs."),
    "Iron Sabatons": Armor("Metal", "Boots", .8, .5, -.4, 0, 45, "Heavy, articulated iron footwear."),
}

ARMOR_RECIPES = {
    "Warden Helm": ("Uncommon", "Metal", "Headgear", 1.4, 2, -0.2, 0,
                    "A Stone Warden's shell, hammered to fit a head.",
                    {"Warden Stone": 2, "Raw Iron Ore": 2}),
    "Shell Greaves": ("Uncommon", "Metal", "Leg Plates", 1.6, 3, -0.2, 0,
                      "Snapper shell plates over driftwood. Salt-proof.",
                      {"Snapper Shell": 3, "Driftwood": 2}),
    "Drake Scale Mail": ("Rare", "Metal", "Chestplate", 3.0, 6, -0.5, 0,
                         "Overlapping drake scales. Fire slides off it.",
                         {"Drake Scale": 3, "Raw Iron Ore": 4}),
}
