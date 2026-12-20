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
