"""Extra bags equipped by Pine."""

# Bags: Pine carries up to MAX_BAGS extra bags (Status > Pine).
MAX_BAGS = 3
BAGS = {
    "Woven Satchel": ("Common", "Grass woven tight into a shoulder bag.\n"
                      "Pine carries it: +4 bag slots.", 4,
                      {"Grass Essence": 6, "Wood": 2}),
    "Reed Pack": ("Uncommon", "A stiff pack of plaited reed on an ironbark frame.\n"
                  "Pine carries it: +8 bag slots.", 8, {"Reed Fiber": 6, "Ironbark": 2}),
    "Hide Pack": ("Uncommon", "Lurker hide, stitched with reed.\n"
                  "Pine carries it: +12 bag slots.", 12, {"Lurker Hide": 4, "Reed Fiber": 4}),
    "Dewsilk Pack": ("Rare", "Dewsilk over a frame of hawk quills. Light as air.\n"
                     "Pine carries it: +16 bag slots.", 16,
                     {"Dewsilk": 6, "Hawk Feather": 4, "Lurker Hide": 2}),
}
BAG_MINUTES = 45
