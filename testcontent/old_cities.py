"""The cities as they were until 2026-12-24, when their places got a patch
each and room between them. Only for saves made before that: a position in a
city was saved as a spot on the old map (saving.load calls move).
"""
CITY_LAYOUT = 2               # which city maps a save was made with (Game.city_layout)

PLACES = {
    "The City": {(2, 0): "guild", (3, 0): "weaponsmith", (4, 0): "goldsmith", (0, 1): "gate", (4, 1): "exotic",
                 (1, 2): "apothecary", (2, 2): "trader", (3, 2): "cookshop", (5, 2): "inn", (2, 4): "lotus"},
    "Gullhaven": {(1, 0): "harbor", (2, 0): "fishmonger", (0, 1): "saltworks", (3, 1): "trader", (4, 1): "apothecary",
                  (1, 2): "inn", (5, 2): "gate", (2, 3): "lotus", (4, 3): "guild"},
    "Reedhollow": {(0, 1): "gate", (1, 0): "peatcutter", (2, 0): "cookshop", (2, 1): "trader", (3, 1): "inn",
                   (1, 2): "herbalist", (2, 3): "lotus"},
    "Cairnmoor": {(0, 1): "gate", (1, 0): "smeltery", (2, 0): "weaponsmith", (3, 0): "runewright", (3, 1): "cookshop",
                  (4, 1): "guild", (1, 2): "trader", (3, 2): "inn", (4, 2): "apothecary", (2, 3): "lotus"},
}


def move(name, pos, spec):
    """The spot on today's map (spec) for one on the old map: the same place,
    or for a street the street in front of the place that was nearest."""
    old = PLACES.get(name, PLACES["The City"])
    x, y = pos
    cell = min(old, key=lambda c: abs(c[0]-x) + abs(c[1]-y))
    where = {key: at for at, keys in spec["layout"].items() for key in keys}
    to = where.get(old[cell], spec["gate"])
    if cell == (x, y):
        return to
    streets = [(i, j) for j, row in enumerate(spec["kinds"]) for i, kind in enumerate(row)
               if kind in ("road", "boardwalk") and (i, j) not in spec["layout"]]
    return min(streets, key=lambda c: abs(c[0]-to[0]) + abs(c[1]-to[1]))
