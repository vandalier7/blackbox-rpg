"""Meals, timed effects and cooking recipes."""

ROASTED = {
    "Toasted Radish": ("Food", "Trash", "The bulb of a grass sprite toasted "
                       "over an open flame.\nTastes like radishes, so let's "
                       "call it that."),
}

BOILED = {
    "Mud Cake": ("Food", "Common", "Muddle residue boiled down until it's "
                 "thick and dark.\nSurprisingly sweet."),
}

# Food effects over time. Each stack restores `amount` of `stat` every
# `every` game minutes for `lasts` minutes; up to `max` stacks at once,
# each keeping its own timer (eating past the max replaces the oldest, so
# max 1 = not stackable, eating again just restarts it).
BUFFS = {
    "Fulfillment": {"label": "Fulfilled", "stat": "HP", "amount": 1,
                    "every": 30, "lasts": 360, "max": 5},
    "Sweet Tooth": {"label": "Sweet Tooth", "stat": "SP", "amount": 2,   # PLACEHOLDER name
                    "every": 5, "lasts": 60, "max": 1},
}
# Eating (from the bag): food -> the buff it gives
FOODS = {"Toasted Radish": "Fulfillment", "Mud Cake": "Sweet Tooth"}

# Cooking at camp: raw item -> what it becomes (one for one). PLACEHOLDER
#   food -> needs (ingredient -> amount), rarity of the recipe itself
#   minutes: how long one takes (roasting is quick, boiling down is slower)
RECIPES = {
    "Toasted Radish": {"needs": {"Grass Sprite Bulb": 1}, "rarity": "Trash",
                       "minutes": 2},
    "Mud Cake": {"needs": {"Muddle Residue": 1}, "rarity": "Common",
                 "minutes": 4},
}

# Camp food: (rarity, description, recipe needs, minutes, buff)
EXTRA_FOODS = {
    "Moss Broth": ("Common", "Glowing moss simmered in muddle water.\nWarms you right through.",
                   {"Glowing Moss": 1, "Muddle Residue": 1}, 6, "Warmth"),
    "Amber Candy": ("Uncommon", "Resin boiled with flower petals until it\nsets hard. Chewy.",
                    {"Amber Resin": 1, "Flower Essence": 2}, 8, "Sugar Rush"),
    "Grilled Cap": ("Common", "A mushroom cap charred on a stick.",
                    {"Cap Mushroom": 1}, 3, "Fulfillment"),
    "Kelp Crisps": ("Common", "Salted kelp roasted until it snaps.",
                    {"Kelp": 1, "Sea Salt": 1}, 4, "Sweet Tooth"),
    "Lily Tea": ("Uncommon", "Swamp lily petals steeped in dew.\nCalm and clear-headed.",
                 {"Swamp Lily": 1, "Glade Dew": 1}, 5, "Clarity"),
}

# New buffs, same shape as game.BUFFS
EXTRA_BUFFS = {
    "Warmth": {"label": "Warm", "stat": "HP", "amount": 2, "every": 30,
               "lasts": 240, "max": 2},
    "Sugar Rush": {"label": "Sugar Rush", "stat": "SP", "amount": 3, "every": 5,
                   "lasts": 45, "max": 1},
    "Clarity": {"label": "Clear-headed", "stat": "SP", "amount": 1, "every": 10,
                "lasts": 240, "max": 1},
}

FOOD_SELL = {"Moss Broth": 3, "Amber Candy": 9, "Grilled Cap": 2,
             "Kelp Crisps": 2, "Lily Tea": 8}

# Food heals a little the moment it's eaten (still not usable in battle),
# then its buff runs as before. SP is only
# Clest's and MP only Pine's (owner, 2026-12-27).
FOOD_NOW = {"Toasted Radish": ("HP", 6), "Mud Cake": ("SP", 6),
            "Moss Broth": ("HP", 12), "Amber Candy": ("SP", 10),
            "Grilled Cap": ("HP", 10), "Kelp Crisps": ("SP", 8), "Lily Tea": ("SP", 8),
            "Wild Berries": ("SP", 5)}
