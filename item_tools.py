"""Tools and non-food crafting recipes."""

ITEMS = {
    "Resin Torch": ("Tool", "Common", "A stick of wood with amber resin pressed "
                    "into one end.\nBurns slow and bright."),
}

# Crafting at camp or a Lotus: item -> needs (ingredient -> amount), the
# rarity of the recipe, minutes for one. Crafted things aren't food, and
# Pine won't eat them. PLACEHOLDER numbers.
CRAFT_RECIPES = {
    "Resin Torch": {"needs": {"Wood": 2, "Amber Resin": 1}, "rarity": "Common",
                    "minutes": 10},
}
