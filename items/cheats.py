"""Reusable cheat items. Keep these out of the normal inventory catalog."""

LEVEL = "Cheat: Level Up"
LOTUS = "Cheat: Lotus Warp"
WILDS = "Cheat: Wilds Warp"
ITEMS = {
    LEVEL: ("Cheat", "red", "Give Pine one level and Clest her normal level rewards."),
    LOTUS: ("Cheat", "red", "Travel to any revealed Lotus, claimed or unclaimed."),
    WILDS: ("Cheat", "red", "Choose any wild area and tile, even beyond the fog."),
}


def level_up(game):
    import lotus
    lotus.grant_xp(game, lotus.xp_to_next(game.pine.level))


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
