"""Reusable cheat items. Keep these out of the normal inventory catalog (but
for BAG: those go in the bag, and nothing in the world drops or sells them)."""

LEVEL = "Cheat: Level Up"
LOTUS = "Cheat: Lotus Warp"
WILDS = "Cheat: Wilds Warp"
ITEMS = {
    LEVEL: ("Cheat", "red", "Puts one in the bag. Consumed at the Lotus, it gives exactly the XP missing to its next level."),
    LOTUS: ("Cheat", "red", "Travel to any revealed Lotus, claimed or unclaimed."),
    WILDS: ("Cheat", "red", "Choose any wild area and tile, even beyond the fog."),
}
BAG = {LEVEL: ("Cheat", "Legendary", "Consumed at the Lotus, it gives exactly the XP missing to its next level.")}


def revealed_lotuses(world):
    return {f"{name} ({x}, {y})": (name, x, y)
            for name, area in sorted(world.areas.items())
            for x, y in area.cells()
            if area.patch(x, y).lotus and area.patch(x, y).seen}


def tiles(area):
    choices = {}
    for x, y in sorted(area.cells(), key=lambda cell: (cell[1], cell[0])):
        patch = area.patch(x, y)
        label = f"({x}, {y}) {patch.kind}" + (" - Lotus" if patch.lotus else "")
        choices[label] = (area.name, x, y)
    return choices
