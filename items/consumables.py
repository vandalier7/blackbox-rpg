"""Consumables usable during battle."""

# usable in battle: item -> HP restored. No food: meals are for camp.
BATTLE_ITEMS = {"Health Potion": 40}

# Battle items: name -> (rarity, description, effect). Pine uses them.
#   heal: HP to Clest     sp: SP to Clest      ward: Ward added
#   regen: Regen stacks   cleanse: Clest's debuffs   evade: +EVA, 2 enemy turns
#   bomb: fixed damage to the enemy (ignores DEF/RES, like thorns)
#   bleed / stun: status on the enemy
BATTLE_EFFECTS = {
    "Health Potion": ("Common", "A red potion. Restores 40 HP.", {"heal": 40}),
    "Greater Health Potion": ("Uncommon", "Thick and bitter. Restores 80 HP.", {"heal": 80}),
    "Stamina Tonic": ("Common", "Fizzy and sharp. Restores 25 SP.", {"sp": 25}),
    "Lily Draught": ("Uncommon", "Heals 30 HP and 15 SP.", {"heal": 30, "sp": 15}),
    "Ward Draught": ("Uncommon", "Wraps Clest in 12 points of Ward.", {"ward": 12}),
    "Sap Poultice": ("Common", "Sticky amber dressing. +2 Regen.", {"regen": 2}),
    "Antidote Salts": ("Common", "Clears Clest's debuffs and heals 10 HP.",
                       {"cleanse": True, "heal": 10}),
    "Smoke Pellet": ("Common", "Clest +20 EVA for 2 enemy turns.", {"evade": 20}),
    "Ember Flask": ("Uncommon", "Burns the enemy for 18 and may cause Bleeding.",
                    {"bomb": 18, "bleed": 0.5}),
    "Spore Bomb": ("Uncommon", "Spores in the face: 8 damage, 40% Stun.",
                   {"bomb": 8, "stun": 0.4}),
}

# Apothecary stock: tab -> [(item, price in copper)]
APOTHECARY = {
    "Potions": [("Health Potion", 60), ("Greater Health Potion", 180),
                ("Stamina Tonic", 50), ("Lily Draught", 140)],
    "Tonics": [("Ward Draught", 160), ("Sap Poultice", 70), ("Antidote Salts", 45)],
    "Bombs": [("Smoke Pellet", 80), ("Ember Flask", 150), ("Spore Bomb", 170)],
}

# Brewing recipes, crafted the same way. PLACEHOLDER amounts.
BREW_RECIPES = {
    "Health Potion": {"Grass Essence": 4, "Glowing Moss": 1},
    "Greater Health Potion": {"Health Potion": 1, "Heartwood": 1},
    "Stamina Tonic": {"Glade Dew": 1, "Flower Essence": 3},
    "Lily Draught": {"Swamp Lily": 2, "Glade Dew": 1},
    "Ward Draught": {"Rock Essence": 3, "Dewsilk": 1},
    "Sap Poultice": {"Amber Resin": 2, "Reed Fiber": 1},
    "Antidote Salts": {"Sea Salt": 3, "Kelp": 1},
    "Smoke Pellet": {"Spore Dust": 3, "Charcoal Lump": 1},
    "Ember Flask": {"Ember Shard": 1, "Sulfur": 2},
    "Spore Bomb": {"Spore Dust": 4, "Muck Gland": 1},
}

# Alchemy is purely for magical things: potions, elixirs and the like. These
# are brewed at the Lotus's Alchemy; everything physical (salves, wraps, oils,
# bombs, smoke, gear) is made at Craft. A new brew belongs here only if it's magical.
ALCHEMY = {"Health Potion", "Greater Health Potion", "Stamina Tonic", "Lily Draught", "Ward Draught",
           "Moss Drop", "Wisp Light Tonic", "Bog Tonic", "Fen Draught", "Heather Draught", "Imp Horn Elixir"}

# Small heals everywhere: one battle heal per area tier, made from that
# area's own materials, plus MP drinks for Pine. Brewed on the crafting
# screen like the other brews (discovered by holding every ingredient).
# name: (rarity, description, effect, recipe). Effects as in
# items.BATTLE_EFFECTS, plus "mp": MP restored to Pine.
BREWS = {
    "Bandage": ("Common", "Clean cloth, boiled and rolled tight.\nRestores 15 HP.", {"heal": 15}, {"Frayed Cloth": 4}),
    # Lush Expanse / Looming Forest
    "Herb Poultice": ("Common", "Crushed grass in a cloth wrap. Restores 15 HP.",
                      {"heal": 15}, {"Grass Essence": 2}),
    "Moss Drop": ("Common", "Glowing moss pressed into one bright drop.\n"
                  "Restores 10 MP to Pine.", {"mp": 10}, {"Glowing Moss": 2}),
    "Wisp Light Tonic": ("Uncommon", "A wisp's glow, stoppered in a vial.\n"
                         "Restores 25 MP to Pine.", {"mp": 25},
                         {"Wisp Light": 1, "Glowing Moss": 1}),
    # Mucky Swamp: poison
    "Bog Tonic": ("Common", "Lily steeped in swamp water. Restores 20 HP\n"
                  "and clears Clest's debuffs.", {"heal": 20, "cleanse": True},
                  {"Swamp Lily": 1, "Muddle Residue": 2}),
    # Charred Hillside
    "Resin Salve": ("Common", "Amber resin warmed over charcoal.\n"
                    "Restores 25 HP and adds 1 Regen.", {"heal": 25, "regen": 1},
                    {"Amber Resin": 1, "Charcoal Lump": 1}),
    # Hollowroot Weald
    "Cap Salve": ("Uncommon", "Mushroom paste, cool on the skin.\nRestores 30 HP.",
                  {"heal": 30}, {"Cap Mushroom": 2, "Glowing Moss": 1}),
    # Saltwind Coast
    "Brine Salve": ("Uncommon", "Moss packed in sea salt. Restores 35 HP\n"
                    "and adds 1 Regen.", {"heal": 35, "regen": 1},
                    {"Sea Salt": 2, "Grass Essence": 2}),
    # Sunken Fen: long fights, debuffs
    "Peat Wrap": ("Uncommon", "A warm peat bandage. Adds 3 Regen.", {"regen": 3},
                  {"Peat": 2, "Reed Fiber": 1}),
    "Fen Draught": ("Uncommon", "Toad gland cut with lily. Restores 50 HP\n"
                    "and clears Clest's debuffs.", {"heal": 50, "cleanse": True},
                    {"Toad Gland": 2, "Swamp Lily": 1}),
    # Briar Pass
    "Heather Draught": ("Uncommon", "Heather steeped strong. Restores 60 HP\n"
                        "and 10 SP.", {"heal": 60, "sp": 10},
                        {"Heather Sprig": 2, "Grass Essence": 2}),
    # Cinder Caldera
    "Imp Horn Elixir": ("Rare", "Bitter and hot. Restores 100 HP.", {"heal": 100},
                        {"Imp Horn": 1, "Sulfur": 1, "Health Potion": 1}),
    # Windworn Highlands
    "Roc Down Salve": ("Rare", "Feather down soaked in dew. Restores 100 HP\n"
                       "and adds 2 Regen.", {"heal": 100, "regen": 2},
                       {"Hawk Feather": 3, "Dewsilk": 1}),
}
BREW_MINUTES = 20

# Repellents: Light one from Inventory. "rest": the next rest's ambush
# chance x this. "travel": travel ambushes x this for `hours`.
REPELLENTS = {
    "Smudge Stick": ("Common", "Smouldering spore dust on a stick.\nLight from Inventory: "
                     "the next rest's ambush chance is halved.", {"rest": 0.5},
                     {"Spore Dust": 2, "Wood": 1}),
    "Reed Smoke": ("Common", "A bundle of reeds that burns slow and sour.\nLight from "
                   "Inventory: travel ambushes halved for 8 hours.",
                   {"travel": 0.5, "hours": 8}, {"Reed Fiber": 2, "Charcoal Lump": 1}),
    "Heather Smoke": ("Uncommon", "Heather and charcoal. Beasts hate the smell.\n"
                      "Light from Inventory: travel ambushes x0.3 for 12 hours.",
                      {"travel": 0.3, "hours": 12}, {"Heather Sprig": 2, "Charcoal Lump": 1}),
}

# Weapon oils: Pine works one into Clest's weapon; it lasts
# OIL_FIGHTS battles. "bonus": extra damage vs that family; on each hit
# Clest lands, "chance" to inflict the status.
OIL_FIGHTS = 5
OILS = {
    "Muck Oil": ("Common", "Gland slime rubbed into the edge.\nFor 5 fights: Clest's "
                 "hits may Poison (30%).", {"poison": 0.3},
                 {"Muck Gland": 1, "Muddle Residue": 2}),
    "Ember Oil": ("Uncommon", "Resin and ember shard, smoking.\nFor 5 fights: +25% damage "
                  "to plants and sprites;\nhits may set them Burning (20%).",
                  {"family": "plants", "bonus": 1.25, "burn": 0.2},
                  {"Ember Shard": 1, "Amber Resin": 1}),
    "Salt Oil": ("Uncommon", "Brine oil that eats into shell.\nFor 5 fights: +25% damage "
                 "to shelled foes;\nhits may crack them (Exposed, 25%).",
                 {"family": "shelled", "bonus": 1.25, "expose": 0.25},
                 {"Sea Salt": 3, "Driftwood": 1}),
}

# Throwables Pine uses in battle (Pine > Inventory): debuffs on the enemy.
THROWABLES = {
    "Caltrops": ("Common", "Bent nails with a grudge.\nThe enemy is Slowed (SPD -40) for 2 turns.",
                 {"slow": 2}, {"Rusty Bits": 5}),
    "Bitter Dust": ("Common", "Sulfur and grit in the eyes and mouth.\n"
                    "The enemy deals 20% less damage for 3 turns.", {"blunt": 3},
                    {"Sulfur": 1, "Flint": 2}),
    "Glare Flask": ("Common", "Sea glass that throws a blinding flash.\n"
                    "The enemy's hit chance x0.7 for 3 turns.", {"dazzle": 3},
                    {"Sea Glass": 1, "Glowing Moss": 1}),
    "Sap Snare": ("Uncommon", "A sticky resin net full of thorns.\n"
                  "The enemy is Slowed (SPD -40) for 3 turns.", {"slow": 3},
                  {"Amber Resin": 2, "Bramble Thorn": 2}),
    "Ash Balm": ("Uncommon", "Cool ash and charcoal paste. Clears debuffs\n"
                 "(Burning too), heals 25 HP and adds Ward 10.",
                 {"cleanse": True, "heal": 25, "ward": 10},
                 {"Ember Ash": 2, "Charcoal Lump": 1}),
}
