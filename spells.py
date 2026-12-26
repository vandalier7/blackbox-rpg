"""Pine's base spells and rune spells."""

SPELLS = {
    "Ward": {"rarity": "Uncommon", "mp": 10, "ward": 15, "target": "ally",
             "desc": "Absorbs 15 raw damage; recasting refills the barrier."},
    "Regenerate": {"rarity": "Common", "mp": 6, "regen": 1, "target": "ally",
                   "desc": "Adds a stack of Regen to Clest. Each stack "
                           "heals 1 HP at the end of every round."},
}


def rune_spells(handlers):
    return {
        "Thornburst": ("Charred Hillside", 12, handlers._thornburst,
                       "Thorns burst under every enemy: 6 + 2 per Lotus level to each.",
                       {"Ember Ash": 3, "Bramble Thorn": 2, "Charcoal Lump": 1}),
        "Mend": ("Looming Forest", 6, handlers._mend, "Heals Clest 12 + 3 per Lotus level.",
                 {"Glowing Moss": 3, "Wisp Light": 1, "Heartwood": 1}),
        "Soothe": ("Mucky Swamp", 5, handlers._soothe, "Clears Clest's debuffs and heals 5.",
                   {"Swamp Lily": 3, "Pond Pearl": 1}),
        "Sap": ("Charred Hillside", 7, handlers._sap, "The enemy deals 20% less damage for 3 turns.",
                {"Ember Ash": 3, "Hawk Feather": 2, "Charcoal Lump": 1}),
        "Snare": ("Hollowroot Weald", 6, handlers._snare, "The enemy is Slowed (SPD -40) for 3 turns.",
                  {"Spore Dust": 4, "Puffcap Spores": 2}),
        "Tidecall": ("Saltwind Coast", 6, handlers._tidecall,
                     "Adds Regen: 1 stack, 2 below half HP, 3 below a quarter.",
                     {"Sea Glass": 2, "Sea Salt": 3, "Glowing Moss": 1}),
        "Drain": ("Sunken Fen", 0, handlers._drain, "Hits the enemy for 8 + 2 per Lotus level; Pine +8 MP.",
                  {"Toad Gland": 2, "Peat": 2, "Pond Pearl": 1}),
        "Kindle": ("Ember Ridge", 8, handlers._kindle, "Clest deals 15% more damage for 3 turns.",
                   {"Ember Ash": 4, "Ember Glass": 1}),
        "Haste": ("Briar Pass", 8, handlers._haste, "Clest SPD +40 for 3 turns.",
                  {"Heather Sprig": 3, "Hawk Feather": 2, "Rock Essence": 1}),
        "Renew": ("Cinder Caldera", 12, handlers._renew, "Clest survives the next lethal hit at 1 HP.",
                  {"Imp Horn": 2, "Ember Glass": 1}),
        "Sanctuary": ("Windworn Highlands", 20, handlers._sanctuary,
                      "Neither of them takes damage for one enemy turn.",
                      {"Rune Shard": 1, "Dewsilk": 2, "Rock Essence": 3}),
    }
