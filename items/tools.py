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

# Camp gear: crafted once, works while it's in the bag. "rest" multiplies
# the rest ambush chance; "rest_heal" adds that share of every bar per hour
# of rest (on top of the usual 5%).
CAMP_GEAR = {
    "Bedroll": ("Common", "Grass stuffed into a rolled hide.\nResting heals "
                "2% more of every bar per hour.", {"rest_heal": 0.02},
                {"Grass Essence": 4, "Wood": 2}),
    "Windbreak": ("Common", "Ironbark slats lashed into a wall against the wind.\n"
                  "Rest ambushes 30% less likely.", {"rest": 0.7},
                  {"Ironbark": 3, "Wood": 2}),
    "Ward Stones": ("Uncommon", "Warden stones set in a ring around the fire.\n"
                    "Rest ambushes 50% less likely.", {"rest": 0.5},
                    {"Rock Essence": 3, "Warden Stone": 1}),
}
TORCH_REST = 0.85            # a Resin Torch in the bag: rest ambushes x this
GEAR_MINUTES = 40

# Bane charms: carried in the bag, +15% damage to one family of enemies.
BANE_BONUS = 1.15
BANES = {
    "Bark Bane": ("Common", "A knot of bark chips bound in twine.\n+15% damage to Bark "
                  "Sprites and Old Bramblehide.", {"Bark Sprite", "Old Bramblehide"},
                  {"Bark Chip": 5, "Wood": 1}),
    "Toad Bane": ("Common", "Dried glands on a cord. +15% damage\nto Mire Toads and the "
                  "Mire Queen.", {"Mire Toad", "Mire Queen"}, {"Toad Gland": 4}),
    "Hawk Bane": ("Uncommon", "Hawk feathers, crossed and tied.\n+15% damage to Crag Hawks "
                  "and the Windworn Roc.", {"Crag Hawk", "Windworn Roc"}, {"Hawk Feather": 5}),
    "Skitter Bane": ("Uncommon", "A string of skitter claws.\n+15% damage to Sand "
                     "Skitters.", {"Sand Skitter"}, {"Skitter Claw": 5}),
    "Lurker Bane": ("Uncommon", "A strip of lurker hide, knotted.\n+15% damage to Thicket "
                    "Lurkers.", {"Thicket Lurker"}, {"Lurker Hide": 3}),
    "Quill Bane": ("Uncommon", "A fan of stalker quills.\n+15% damage to Reed Stalkers.",
                   {"Reed Stalker"}, {"Stalker Quill": 5}),
    "Shard Bane": ("Uncommon", "Obsidian shards wrapped in hide.\n+15% damage to Obsidian "
                   "Crawlers and Magma Centipedes.", {"Obsidian Crawler", "Magma Centipede"},
                   {"Obsidian Shard": 5, "Lurker Hide": 1}),
    "Cinder Bane": ("Uncommon", "Ember ash sealed in a glass bead.\n+15% damage to Ember "
                    "Sprites and the Cinder Matron.", {"Ember Sprite", "Cinder Matron"},
                    {"Ember Ash": 5, "Ember Glass": 1}),
}
CHARM_MINUTES = 30
