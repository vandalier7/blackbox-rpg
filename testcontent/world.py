"""
testcontent/world.py - new areas, cities and patch types for the TEST
build only (testing.py). game.py is never edited; install() adds this
content to the module it is given (testing.py, or game.py in a test).

    import testcontent.world as world
    world.install(sys.modules[__name__])      # once, at the end of testing.py

Every number here is a PLACEHOLDER until the balance pass.

Expanded world: Mucky Swamp is the junction for three long city roads.
Each city is separated from every other city by 6 or 7 wilderness areas.
The four early areas keep their saved terrain and patch progress; later
areas are regenerated once when an old test save is opened.

The loader (testcontent/__init__.py) merges this file's tables
(PATCH_COLORS, PATCH_CONTENT, ITEMS, RULES, EXITS, AREA_LEVELS, AREA_MUSIC).
Then install() does what the tables can't, in memory only:
    - CITIES entries, city.PLACES/COLORS additions, and a wrapped city.run
      that switches city.py's map to the city you're in (one map each)
    - testing.py's `mods` module, so Mods.apply() adds the patch traits
    - drops enemies/items in our patch kinds that no file defines
The enemies file places one miniboss per new area.
"""
import random


# ================================================================ patch types

NEW_PATCH_COLORS = {
    # coast
    "sand":     ["#e3cf8f", "#d6c07c", "#efdca0"],
    "dunes":    ["#c9a85e", "#b8984f", "#d8b86c"],
    "tidepool": ["#3fa6a0", "#348f8a", "#4cb8b1"],
    # deep wood
    "mushroom": ["#8a5a9e", "#7a4c8c", "#9b6bb0"],
    "glade":    ["#b4e07a", "#a3d36a", "#c4ec8c"],
    "thicket":  ["#3d5a24", "#334d1e", "#48692b"],
    # fen
    "bog":      ["#5a5a32", "#4c4c2a", "#68683b"],
    "reeds":    ["#9aa04a", "#8a903f", "#aab056"],
    # highlands
    "heath":    ["#a0708e", "#8f627e", "#b0809e"],
    "crag":     ["#76716b", "#68635e", "#847f78"],
    "stones":   ["#b8b4c8", "#a6a2b6", "#c8c4d8"],
    # volcanic
    "obsidian": ["#2a2236", "#211b2b", "#342a42"],
    "vent":     ["#c9b437", "#b8a42c", "#d8c445"],
    "magma":    ["#d8461f", "#c23b18", "#ea5628"],
}

# What each new patch kind holds (PLACEHOLDER numbers, same shape as
# game.PATCH_CONTENT). Enemies come from enemies.py's SPAWNS, which the
# loader merges in; AREA_LEVELS sets their level band per area.
NEW_PATCH_CONTENT = {
    "sand":     {"resources": {"Sea Salt": (10, 40), "Driftwood": (5, 25),
                               "Sea Glass": (0, 3)},
                 "enemies": {}},
    "dunes":    {"resources": {"Sea Salt": (5, 15), "Flint": (2, 10),
                               "Old Coin": (0, 4)},
                 "enemies": {}},
    "tidepool": {"resources": {"Kelp": (15, 45), "Pond Pearl": (1, 5),
                               "Sea Glass": (1, 4)},
                 "enemies": {}},
    "mushroom": {"resources": {"Cap Mushroom": (15, 45), "Spore Dust": (10, 30),
                               "Glowing Moss": (5, 15)},
                 "enemies": {}},
    "glade":    {"resources": {"Glade Dew": (10, 30), "Flower Essence": (10, 30),
                               "Heartwood": (0, 3)},
                 "enemies": {}},
    "thicket":  {"resources": {"Bramble Thorn": (15, 40), "Wood": (40, 90),
                               "Amber Resin": (2, 10)},
                 "enemies": {}},
    "bog":      {"resources": {"Peat": (20, 60), "Bog Iron": (2, 10),
                               "Muddle Residue": (10, 30)},
                 "enemies": {}},
    "reeds":    {"resources": {"Reed Fiber": (20, 60), "Muddle Residue": (5, 15)},
                 "enemies": {}},
    "heath":    {"resources": {"Heather Sprig": (15, 45), "Grass Essence": (10, 30),
                               "Flint": (2, 8)},
                 "enemies": {}},
    "crag":     {"resources": {"Raw Iron Ore": (5, 25), "Flint": (5, 20),
                               "Rock Essence": (5, 15)},
                 "enemies": {}},
    "stones":   {"resources": {"Rune Shard": (1, 4), "Rock Essence": (10, 25),
                               "Old Coin": (1, 5)},
                 "enemies": {}},
    "obsidian": {"resources": {"Obsidian Shard": (10, 35), "Charcoal Lump": (5, 20),
                               "Ember Shard": (0, 4)},
                 "enemies": {}},
    "vent":     {"resources": {"Sulfur": (15, 45), "Ember Glass": (1, 6)},
                 "enemies": {}},
    "magma":    {"resources": {"Magma Core": (0, 2), "Ember Glass": (2, 8),
                               "Sulfur": (5, 15)},
                 "enemies": {}},
}

# Each patch kind plays a little differently. (mods key, multiplier,
# night only?) through the game's Mods registry; ctx["patch"] is the
# kind you're standing on. PLACEHOLDER numbers.
PATCH_TRAITS = {
    "sand":     [("explore.time", 0.9, False)],               # open ground
    "dunes":    [("explore.time", 1.25, False)],              # shifting sand
    "tidepool": [("find.chance", 1.25, False)],               # the tide brings things
    "mushroom": [("encounter.chance", 1.4, True)],            # the glow draws them at night
    "glade":    [("encounter.chance", 0.5, False)],           # a quiet place to rest
    "thicket":  [("explore.time", 1.3, False),
                 ("encounter.chance", 0.8, False)],           # slow going, but hidden
    "bog":      [("explore.time", 1.3, False),
                 ("encounter.chance", 1.15, False)],
    "reeds":    [("encounter.chance", 1.3, True)],            # things move in the reeds at night
    "heath":    [("explore.time", 0.8, False)],               # you see a long way
    "crag":     [("explore.time", 1.4, False),
                 ("find.chance", 1.2, False)],
    "stones":   [("explore.coverage", 1.3, False)],           # the old stones show the way
    "obsidian": [("find.chance", 1.15, False)],
    "vent":     [("encounter.chance", 1.2, False)],
    "magma":    [("explore.time", 1.5, False),
                 ("encounter.chance", 1.25, False)],
}

PATCH_BLURBS = {      # one line per kind, for help screens and the README
    "sand": "Open beach. Quick to explore.",
    "dunes": "Shifting sand. Exploring takes longer.",
    "tidepool": "The tide brings things in. Better odds of finds.",
    "mushroom": "Glowing caps. Many more encounters at night.",
    "glade": "A quiet clearing. Half the encounters.",
    "thicket": "Slow to search, but you are harder to find.",
    "bog": "Sucking mud. Slow, and a little more dangerous.",
    "reeds": "Things move in the reeds at night.",
    "heath": "You can see a long way. Quick to explore.",
    "crag": "Hard climbing, but ore and flint turn up more.",
    "stones": "Old standing stones. Each explore uncovers more.",
    "obsidian": "Black glass underfoot. Better odds of finds.",
    "vent": "Sulfur fumes. More encounters.",
    "magma": "Crusted lava. Slow and dangerous.",
}

# ================================================================ materials

# Only added where no other file has defined the name, so the items
# thread's descriptions win. (class, rarity, description)
NEW_ITEMS = {
    "Sea Salt": ("Material", "Common", "PLACEHOLDER. Coarse white crystals from the shore."),
    "Driftwood": ("Material", "Common", "PLACEHOLDER. Bleached, light, and still burns."),
    "Kelp": ("Material", "Common", "PLACEHOLDER. Slippery ribbons from the tidepools."),
    "Sea Glass": ("Valuable", "Uncommon", "PLACEHOLDER. Frosted green, worn smooth by the sea."),
    "Cap Mushroom": ("Material", "Common", "PLACEHOLDER. A fat purple cap. Probably edible."),
    "Spore Dust": ("Material", "Common", "PLACEHOLDER. Makes you sneeze, and glows a little."),
    "Glade Dew": ("Material", "Uncommon", "PLACEHOLDER. Morning dew that never dries."),
    "Bramble Thorn": ("Material", "Common", "PLACEHOLDER. Long, hooked and very sharp."),
    "Peat": ("Material", "Common", "PLACEHOLDER. Cut bog earth. Burns slow and smoky."),
    "Bog Iron": ("Material", "Uncommon", "PLACEHOLDER. Rusty lumps from the fen bottom."),
    "Reed Fiber": ("Material", "Common", "PLACEHOLDER. Strong strands for rope and weaving."),
    "Heather Sprig": ("Material", "Common", "PLACEHOLDER. Purple, tough, smells of honey."),
    "Flint": ("Material", "Common", "PLACEHOLDER. Sparks when struck. Holds an edge."),
    "Raw Iron Ore": ("Material", "Uncommon", "PLACEHOLDER. Heavy red-brown rock."),
    "Rune Shard": ("Material", "Rare", "PLACEHOLDER. A chip off a standing stone. Hums."),
    "Obsidian Shard": ("Material", "Uncommon", "PLACEHOLDER. Volcanic glass, sharper than steel."),
    "Sulfur": ("Material", "Common", "PLACEHOLDER. Yellow crust. Smells awful."),
    "Ember Glass": ("Material", "Rare", "PLACEHOLDER. Glass that stays warm in your hand."),
    "Magma Core": ("Material", "Epic", "PLACEHOLDER. A fist of rock still glowing inside."),
}

# ================================================================ areas

# name -> AreaRule arguments. PLACEHOLDER weights, sizes and danger.
NEW_AREAS = {
    "Saltwind Coast": dict(
        patches={"sand": 6, "dunes": 3, "grass": 1},
        requires={"tidepool": 4, "dunes": 3},
        exits={"west": "Gullhaven", "east": "Mucky Swamp"},
        size=(8, 6), danger=1.0),
    "Hollowroot Weald": dict(
        patches={"trees": 5, "thicket": 3, "mushroom": 2},
        requires={"glade": 2, "mushroom": 4},
        exits={"west": "Looming Forest", "north": "Windworn Highlands"},
        size=(7, 7), danger=1.1),
    "Sunken Fen": dict(
        patches={"bog": 5, "reeds": 3, "pond": 2},
        requires={"reeds": 4, "pond": 2},
        exits={"north": "Mucky Swamp"},
        size=(7, 7), danger=1.15),
    "Windworn Highlands": dict(
        patches={"heath": 5, "crag": 3, "meadow": 1},
        requires={"stones": 2, "crag": 4},
        exits={"west": "Charred Hillside", "south": "Hollowroot Weald",
               "east": "Cairnmoor"},
        size=(8, 7), danger=1.1),
    "Ember Ridge": dict(
        patches={"ash": 4, "obsidian": 3, "dirt": 1},
        requires={"vent": 3, "obsidian": 3},
        exits={"south": "Charred Hillside", "north": "Cinder Caldera"},
        size=(7, 7), danger=1.25),
    "Cinder Caldera": dict(
        patches={"obsidian": 3, "vent": 2, "ash": 2},
        requires={"magma": 5},
        exits={"south": "Ember Ridge"},
        size=(6, 6), fill=0.8, danger=1.5),
}

# New exits on the old areas (Lush Expanse is left alone)
OLD_AREA_EXITS = {
    "Looming Forest": {"east": "Hollowroot Weald"},
    "Mucky Swamp": {"west": "Saltwind Coast", "east": "Reedhollow",
                    "south": "Sunken Fen"},
    "Charred Hillside": {"north": "Ember Ridge", "east": "Windworn Highlands"},
}

# Enemy level band per area (combat.make_enemy clamps into it). PLACEHOLDER.
NEW_AREA_LEVELS = {
    "Saltwind Coast": (3, 5),
    "Hollowroot Weald": (4, 6),
    "Sunken Fen": (5, 7),
    "Windworn Highlands": (5, 7),
    "Ember Ridge": (7, 9),
    "Cinder Caldera": (9, 11),
}

# Minibosses: the enemies file places one per new area (see its install).

# Spare tracks in music/ (04..12 aren't used by the main game yet)
NEW_AREA_MUSIC = {
    "Saltwind Coast": {"dayMusic": "04.mp3", "nightMusic": "nightPeaceful.mp3"},
    "Hollowroot Weald": {"dayMusic": "05.mp3", "nightMusic": "06.mp3"},
    "Sunken Fen": {"dayMusic": "07.mp3", "nightMusic": "06.mp3"},
    "Windworn Highlands": {"dayMusic": "08.mp3", "nightMusic": "nightPeaceful.mp3"},
    "Ember Ridge": {"dayMusic": "09.mp3", "nightMusic": "11.mp3"},
    "Cinder Caldera": {"dayMusic": "12.mp3", "nightMusic": "11.mp3"},
    "Gullhaven": {"dayMusic": "bigCity.mp3", "nightMusic": None},
    "Reedhollow": {"dayMusic": "bigCity.mp3", "nightMusic": None},
    "Cairnmoor": {"dayMusic": "bigCity.mp3", "nightMusic": None},
}

# ================================================================ cities

# New places (same shape as city.PLACES). Their final text and their
# services are in services.py.
NEW_PLACES = {
    "harbor": dict(name="Harbor", hours=(6, 20),
                   desc="Fishing boats and a ferryman who wants too much.",
                   offers=["Ferry (coming later)", "Hire a boat"]),
    "fishmonger": dict(name="Fishmonger", hours=(5, 13),
                       desc="Today's catch, and yesterday's for less.",
                       offers=["Fish", "Kelp", "Salt"]),
    "saltworks": dict(name="Saltworks", hours=(6, 18),
                      desc="Pans of seawater drying in the sun. Buys kelp.",
                      offers=["Sea Salt", "Sell kelp"]),
    "peatcutter": dict(name="Peat Cutter", hours=(5, 17),
                       desc="Stacks of drying peat. Fuel for a long night.",
                       offers=["Peat", "Fen guide"]),
    "herbalist": dict(name="Herbalist", hours=(7, 19),
                      desc="Fen herbs, swamp remedies, and advice nobody asked for.",
                      offers=["Remedies", "Herbs"]),
    "smeltery": dict(name="Smeltery", hours=(5, 17),
                     desc="Turns raw ore and bog iron into bars, for a fee.",
                     offers=["Smelt ore", "Iron bars"]),
    "runewright": dict(name="Runewright", hours=(9, 17),
                       desc="Reads and carves rune shards from the standing stones.",
                       offers=["Identify shards", "Carve runes"]),
}

N = None
# name -> the city map, same shape as city.py's KINDS/LAYOUT/GATE
NEW_CITIES = {
    "Gullhaven": dict(           # a fishing port west of the coast
        gate_side="east", gate_to="Saltwind Coast",
        kinds=[
            [N,      "dock",  "dock",  N,       N,       N],
            ["dock", "road",  "road",  "house", "house", N],
            [N,      "house", "road",  "road",  "road",  "road"],
            [N,      N,       "house", N,       "house", N],
        ],
        layout={
            (1, 0): ["harbor"],
            (2, 0): ["fishmonger"],
            (0, 1): ["saltworks"],
            (3, 1): ["trader", "informant"],
            (4, 1): ["apothecary"],
            (1, 2): ["inn"],
            (5, 2): ["gate"],
            (2, 3): ["lotus"],
            (4, 3): ["guild"],
        },
        gate=(5, 2),
        lotus=("A salt-crusted lotus in a harbor shed.",
               "Rent a lotus (1 silver for 24 hours)."),
        blurb="A fishing port. Boats, salt and gossip."),
    "Reedhollow": dict(          # a stilt village east of the swamp
        gate_side="west", gate_to="Mucky Swamp",
        kinds=[
            [N,           "stilts",    "stilts",    N],
            ["boardwalk", "boardwalk", "stilts",    "stilts"],
            [N,           "stilts",    "boardwalk", N],
            [N,           N,           "stilts",    N],
        ],
        layout={
            (0, 1): ["gate"],
            (1, 0): ["peatcutter"],
            (2, 0): ["cookshop"],
            (2, 1): ["trader"],
            (3, 1): ["inn"],
            (1, 2): ["herbalist"],
            (2, 3): ["lotus"],
        },
        gate=(0, 1),
        lotus=("A lotus floating under the boardwalk.",
               "Rent a lotus (1 silver for 24 hours)."),
        blurb="Houses on stilts over the swamp. Small and damp."),
    "Cairnmoor": dict(           # a highland fort east of the highlands
        gate_side="west", gate_to="Windworn Highlands",
        kinds=[
            [N,      "stone", "stone", "stone", N],
            ["road", "road",  "road",  "stone", "stone"],
            [N,      "stone", "road",  "road",  "stone"],
            [N,      N,       "stone", N,       N],
        ],
        layout={
            (0, 1): ["gate"],
            (1, 0): ["smeltery"],
            (2, 0): ["weaponsmith", "armorsmith"],
            (3, 0): ["runewright"],
            (3, 1): ["cookshop"],           # (was an empty patch)
            (4, 1): ["guild"],
            (1, 2): ["trader", "informant"],
            (3, 2): ["inn"],
            (4, 2): ["apothecary"],
            (2, 3): ["lotus"],
        },
        gate=(0, 1),
        lotus=("A lotus in the fort's old chapel.",
               "Rent a lotus (1 silver for 24 hours)."),
        blurb="A stone fort on the moor. Ore, steel and runes."),
}

CITY_COLORS = {
    "dock":      ["#8a6a42", "#7a5c38", "#9a7a50"],
    "stilts":    ["#6b5032", "#5c4429", "#7a5c3b"],
    "boardwalk": ["#a88a5c", "#98794f", "#b89a6a"],
    "stone":     ["#9a9a92", "#8a8a83", "#aaaaa2"],
}

# ================================================================ tutorial area
# The owner wants the first area kept to the original game's content so the
# tutorial stays focused: only these enemies and materials are rolled into
# Lush Expanse's patches, whatever other files add to the shared patch
# kinds, and enemies there drop only what they dropped in the original game.
TUTORIAL_AREA = "Lush Expanse"
TUTORIAL_ENEMIES = {"Grass Sprite", "Flower Sprite", "Muddle Sprite",
                    "Rock Sprite", "Flower Overgrowth"}
TUTORIAL_RESOURCES = {"Wood", "Grass Essence", "Glowing Moss",
                      "Flower Essence", "Amber Resin", "Muddle Residue",
                      "Pond Pearl", "Old Coin"}

# ================================================================ expansion
# Existing encounters/stats are unchanged: these new regions reuse existing
# patch kinds and their content tables. The city roads are trees, so the
# fitter can join each exit without requiring a distant loop to close.
LAYOUT_VERSION = 2
PROTECTED_AREAS = frozenset(("Lush Expanse", "Looming Forest", "Mucky Swamp", "Charred Hillside"))
VILLAGE_AREAS = frozenset(("Looming Forest", "Mucky Swamp", "Charred Hillside",
    "Saltwind Coast", "Sunken Fen", "Windworn Highlands", "Reedwater Crossing", "Mossveil Grove"))
LOTUS_AREAS = frozenset(("Lush Expanse", "Brine Flats", "Willow Marsh", "Briar Pass"))

# Repoint old exits in place. Never change the early area's terrain for this.
OLD_AREA_EXITS["Mucky Swamp"]["east"] = "Willow Marsh"
OLD_AREA_EXITS["Charred Hillside"]["east"] = "Ashen Foothills"
NEW_AREAS["Saltwind Coast"]["exits"]["west"] = "Brine Flats"
NEW_AREAS["Hollowroot Weald"]["exits"] = {"west": "Looming Forest", "east": "Mossveil Grove"}
NEW_AREAS["Sunken Fen"]["exits"]["south"] = "Briar Pass"
NEW_AREAS["Windworn Highlands"]["exits"] = {"north": "Briar Pass", "east": "Cairnmoor"}
NEW_AREAS["Cinder Caldera"]["exits"]["north"] = "Blackglass Fields"

# name: (terrain weights, guaranteed terrain, exits, level band, music source)
_EXPANSION = {
    "Brine Flats": ({"sand": 5, "tidepool": 3, "dunes": 2}, {"tidepool": 3},
        {"east": "Saltwind Coast", "west": "Gullhaven Bluffs"}, (4, 6), "Saltwind Coast"),
    "Gullhaven Bluffs": ({"dunes": 4, "crag": 3, "sand": 2}, {"crag": 3},
        {"east": "Brine Flats", "west": "Gullhaven"}, (5, 7), "Saltwind Coast"),
    "Willow Marsh": ({"pond": 4, "bog": 3, "trees": 2}, {"reeds": 3},
        {"west": "Mucky Swamp", "south": "Reedwater Crossing"}, (4, 6), "Sunken Fen"),
    "Reedwater Crossing": ({"reeds": 5, "bog": 3, "pond": 2}, {"pond": 3},
        {"north": "Willow Marsh", "east": "Reedhollow Outskirts"}, (5, 7), "Sunken Fen"),
    "Reedhollow Outskirts": ({"reeds": 4, "meadow": 3, "pond": 2}, {"bog": 3},
        {"west": "Reedwater Crossing", "east": "Reedhollow"}, (5, 7), "Sunken Fen"),
    "Briar Pass": ({"thicket": 4, "heath": 3, "crag": 2}, {"stones": 2},
        {"north": "Sunken Fen", "south": "Windworn Highlands"}, (5, 7), "Windworn Highlands"),
    "Ashen Foothills": ({"ash": 4, "dirt": 3, "crag": 2}, {"stones": 2},
        {"west": "Charred Hillside"}, (4, 6), "Ember Ridge"),
    "Mossveil Grove": ({"trees": 4, "mushroom": 3, "glade": 2}, {"thicket": 3},
        {"west": "Hollowroot Weald", "north": "Fernshade Basin"}, (5, 7), "Hollowroot Weald"),
    "Blackglass Fields": ({"obsidian": 5, "vent": 3, "magma": 2}, {"magma": 4},
        {"south": "Cinder Caldera"}, (9, 11), "Cinder Caldera"),
    "Fernshade Basin": ({"glade": 4, "thicket": 3, "mushroom": 2}, {"pond": 3},
        {"south": "Mossveil Grove"}, (5, 7), "Hollowroot Weald"),
}
for _name, (_patches, _requires, _exits, _levels, _music) in _EXPANSION.items():
    NEW_AREAS[_name] = dict(patches=_patches, requires=_requires, exits=_exits, size=(7, 7))
    NEW_AREA_LEVELS[_name] = _levels
    NEW_AREA_MUSIC[_name] = dict(NEW_AREA_MUSIC[_music])
NEW_CITIES["Gullhaven"]["gate_to"] = "Gullhaven Bluffs"
NEW_CITIES["Reedhollow"]["gate_to"] = "Reedhollow Outskirts"
CITY_GATE_AREAS = {"The City": "Lush Expanse", **{n: spec["gate_to"] for n, spec in NEW_CITIES.items()}}


# ================================================================ tables
# The test build's loader (testcontent/__init__.py) merges these into
# testing.py's own tables before any install() runs.

from worldmap import AreaRule

PATCH_COLORS = dict(NEW_PATCH_COLORS)
PATCH_CONTENT = {k: {"resources": dict(v["resources"]),
                     "enemies": dict(v["enemies"])}
                 for k, v in NEW_PATCH_CONTENT.items()}
ITEMS = dict(NEW_ITEMS)              # items.py loads after us and wins
RULES = {name: AreaRule(name, **kw) for name, kw in NEW_AREAS.items()}
EXITS = {name: dict(exits) for name, exits in OLD_AREA_EXITS.items()}
AREA_LEVELS = dict(NEW_AREA_LEVELS)
AREA_MUSIC = dict(NEW_AREA_MUSIC)

# ================================================================ install

_installed = {}


def _known_enemies():
    import combat
    return set(combat.ENEMIES)


def _tidy_patch_content(g):
    """Every table is merged by now (items and enemies too). In our patch
    kinds, drop enemies and resources the game doesn't know, so an
    unfinished file never crashes an encounter or a find."""
    known = _known_enemies()
    for kind in NEW_PATCH_CONTENT:
        data = g.PATCH_CONTENT.setdefault(kind, {})
        data["enemies"] = {e: r for e, r in data.get("enemies", {}).items()
                           if e in known}
        data["resources"] = {i: r for i, r in data.get("resources", {}).items()
                             if i in g.ITEMS}


def install(g):
    """Runs after every file's tables are merged. g: the testing module.
    Does what the tables can't: one map per city, patch traits, and
    tidying our patch tables. Safe to call twice."""
    if _installed.get(id(g)):
        return g
    import city

    # a game module that didn't go through the loader: merge here
    if "Saltwind Coast" not in g.RULES:
        g.PATCH_COLORS.update(PATCH_COLORS)
        for name, data in ITEMS.items():
            g.ITEMS.setdefault(name, data)
        for kind, data in PATCH_CONTENT.items():
            g.PATCH_CONTENT.setdefault(kind, {
                "resources": dict(data["resources"]),
                "enemies": dict(data["enemies"])})
        g.RULES.update(RULES)
        for name, exits in EXITS.items():
            g.RULES[name].exits.update(exits)
        g.AREA_LEVELS.update(AREA_LEVELS)
        g.AREA_MUSIC.update(AREA_MUSIC)
    # difficulty rises with distance from the Looming Forest
    bands = level_bands(g.RULES, g.AREA_LEVELS)
    g.AREA_LEVELS.update(bands)
    AREA_LEVELS.update(bands)
    _tidy_patch_content(g)

    # cities: each new one offers The City's services, with its own Lotus
    for key, place in NEW_PLACES.items():
        city.PLACES.setdefault(key, place)
    for kind, shades in CITY_COLORS.items():
        city.COLORS.setdefault(kind, shades)
    base = g.CITIES["The City"]
    for name, spec in NEW_CITIES.items():
        services = dict(base)
        services["Lotus"] = spec["lotus"]
        g.CITIES.setdefault(name, services)
    _install_city_maps(g, city)

    _install_traits(g)
    _install_tutorial_area(g)

    _installed[id(g)] = True
    return g


# ---------------------------------------------------------------- cities

def _snapshot_main_city(city):
    return dict(kinds=city.KINDS, layout=city.LAYOUT, gate=city.GATE,
                inn=city.INN, gate_place=city.PLACES["gate"],
                gate_side="west", gate_to="Lush Expanse")


def city_spec(name):
    """The map spec for a city name (the original city for unknown names)."""
    return NEW_CITIES.get(name) or _installed.get("main_city")


def use_city(name):
    """Point city.py's map globals at this city's map. city.py reads
    KINDS/LAYOUT/GATE/INN/PLACES at call time, so swapping them is all a
    second city needs."""
    import city
    spec = city_spec(name)
    if spec is None:
        return
    city.KINDS = spec["kinds"]
    city.LAYOUT = spec["layout"]
    city.GATE = spec["gate"]
    city.INN = spec.get("inn") or next(
        p for p, keys in spec["layout"].items() if "inn" in keys)
    if name in NEW_CITIES:
        city.PLACES["gate"] = dict(
            name=f"{spec['gate_side'].title()} Gate", hours=None,
            desc=f"The way out to the {spec['gate_to']}.",
            offers=["Leave the city"])
    else:
        city.PLACES["gate"] = spec["gate_place"]
    _installed["city_name"] = name if name in NEW_CITIES else "The City"


class _TitledPanel:
    """Built lazily: a tui.Panel that shows the current city's name where
    city.run hard-codes "The City"."""
    cls = None

    @classmethod
    def get(cls, tui):
        if cls.cls is None:
            class Panel(tui.Panel):
                def __init__(self, *a, **kw):
                    if kw.get("title") == "The City":
                        kw["title"] = _installed.get("city_name", "The City")
                    super().__init__(*a, **kw)
            cls.cls = Panel
        return cls.cls


class _TuiProxy:
    """city.py's view of tui: the same module, except Panel retitles."""

    def __init__(self, tui):
        self._tui = tui
        self.Panel = _TitledPanel.get(tui)

    def __getattr__(self, name):
        return getattr(self._tui, name)


def _spec_name(name):
    return name if name in NEW_CITIES else "The City"


def _translate_pos(pos, old, new):
    """city_pos was set on the map that was active before (enter_city puts
    you on its GATE, a defeat on its INN). Move it to the same spot on the
    new city's map. A position from a save is kept if it's on the map."""
    if pos is None:
        return new["gate"]
    pos = tuple(pos)
    old_inn = old.get("inn") or next(
        p for p, keys in old["layout"].items() if "inn" in keys)
    new_inn = new.get("inn") or next(
        p for p, keys in new["layout"].items() if "inn" in keys)
    if pos == tuple(old["gate"]):
        return new["gate"]
    if pos == tuple(old_inn):
        return new_inn
    x, y = pos
    kinds = new["kinds"]
    if 0 <= y < len(kinds) and 0 <= x < len(kinds[0]) and kinds[y][x]:
        return pos
    return new["gate"]


def _install_city_maps(g, city):
    """testing.py runs install() before its Game class exists, so instead of
    wrapping Game.enter_city this wraps city.run: whenever the city screen
    opens, city.py's map is switched to the city you're in, and your spot
    is moved across from the map that was active when it was set."""
    if "main_city" not in _installed:
        _installed["main_city"] = _snapshot_main_city(city)
        _installed["city_name"] = "The City"
    if not isinstance(city.tui, _TuiProxy):
        city.tui = _TuiProxy(city.tui)
    if getattr(city.run, "_world_wrapped", False):
        return
    orig_run = city.run

    def run(scr, game, *a, **kw):
        prev = _installed.get("city_name", "The City")
        name = _spec_name(getattr(game, "city", None))
        if name != prev:
            use_city(name)
            game.city_pos = _translate_pos(getattr(game, "city_pos", None),
                                           city_spec(prev), city_spec(name))
        # Display the same facing as the world map, keeping canonical gameplay
        # coordinates (including saves and quest positions) untouched.
        from testcontent import worldfit
        placement = worldfit.cities(game.world).get(name)
        if placement is None:
            return orig_run(scr, game, *a, **kw)
        src, _, side, _ = placement
        view, orient = worldfit.city_view(name, worldfit.OPPOSITE[side])
        view["gate_to"] = src
        gate = city.PLACES["gate"]
        city.PLACES["gate"] = dict(gate, name=f"{view['gate_side'].title()} Gate",
                                    desc=f"The way out to the {src}.")
        try:
            return orig_run(scr, game, *a, view_spec=view, orient=orient, **kw)
        finally:
            city.PLACES["gate"] = gate
    run._world_wrapped = True
    city.run = run


# ---------------------------------------------------------------- traits

_TRAITS_BY_KEY = {}
for _kind, _traits in PATCH_TRAITS.items():
    for _key, _mul, _night in _traits:
        _TRAITS_BY_KEY.setdefault(_key, []).append((_kind, _mul, _night))


def apply_patch_traits(key, value, ctx):
    """value with the patch kind's traits for `key` applied (if any)."""
    ctx = ctx or {}
    for kind, mul, night_only in _TRAITS_BY_KEY.get(key, ()):
        if ctx.get("patch") == kind and (ctx.get("night") or not night_only):
            value = value * mul
    return value


class _ModsProxy:
    """testing.py's view of the mods module: its Mods applies the patch
    traits last in apply(), without adding entries to the registry (so
    listing() and remove_source() behave as before). Only testing.py sees
    this; game.py is untouched."""

    def __init__(self, module):
        self._module = module

        class Mods(module.Mods):
            def apply(self, key, value, ctx=None):
                value = apply_patch_traits(
                    key, super().apply(key, value, ctx), ctx)
                if key == "combat.drops":
                    value = tutorial_drops(value, ctx)
                return value
        self.Mods = Mods

    def __getattr__(self, name):
        return getattr(self._module, name)


def _install_traits(g):
    if not isinstance(g.mods, _ModsProxy):
        g.mods = _ModsProxy(g.mods)


# ---------------------------------------------------------------- tutorial area

def tutorial_drops(drops, ctx):
    """In the tutorial area, keep only drops the enemy had in the original
    game (snapshotted before items.py adds any)."""
    ctx = ctx or {}
    if ctx.get("area") != TUTORIAL_AREA:
        return drops
    allowed = _installed.get("original_drops", {}).get(ctx.get("enemy"))
    if allowed is None:
        return drops
    return {i: n for i, n in drops.items() if i in allowed}


def _install_tutorial_area(g):
    import combat
    # world.py installs before items.py and enemies.py, so these are still
    # the original game's drop tables
    _installed.setdefault("original_drops", {
        name: set(data.get("drops", {})) for name, data in combat.ENEMIES.items()})
    if getattr(g.populate, "_world_wrapped", False):
        return
    plain = g.populate

    def populate(area, patch, rng):
        plain(area, patch, rng)
        area_enemies(area, patch)           # progression areas' own pools
        if area.name != TUTORIAL_AREA:
            return
        for table in (patch.resources, patch.max_resources):
            for item in [i for i in table if i not in TUTORIAL_RESOURCES]:
                del table[item]
        for enemy in [e for e in patch.enemies if e not in TUTORIAL_ENEMIES]:
            del patch.enemies[enemy]
    populate._world_wrapped = True
    g.populate = populate


# ---------------------------------------------------------------- enemy progression
# After the Looming Forest the sprites give way to new enemies. In these
# areas each patch kind rolls only its listed enemies (plus the humans):
# every other enemy is dropped from the pool. PLACEHOLDER rates.
AREA_ENEMIES = {
    "Mucky Swamp": {                               # L4-6
        "pond": {"Mire Toad": (0.16, 0.26), "Muddle Sprite": (0.12, 0.20)},
        "dirt": {"Reed Stalker": (0.14, 0.22), "Muddle Sprite": (0.08, 0.14)},
        "trees": {"Thicket Lurker": (0.14, 0.22), "Spore Puff": (0.12, 0.20)},
    },
    "Charred Hillside": {                          # L4-6
        "ash": {"Ember Sprite": (0.15, 0.25), "Obsidian Crawler": (0.08, 0.14)},
        "dirt": {"Crag Hawk": (0.14, 0.22), "Stone Warden": (0.10, 0.16)},
        "trees": {"Crag Hawk": (0.10, 0.16)},
    },
}
# Difficulty rises with distance from the Looming Forest (exits walked,
# never back through the Lush Expanse): Looming 2-4, next ring 4-6, then
# 6-8, 8-10, 10-12... An area that was already set higher keeps its band
# (Ember Ridge, Cinder Caldera, Blackglass Fields). The Lush Expanse, the
# tutorial, keeps its enemies' own levels.
RISE_FROM = "Looming Forest"


def level_bands(rules, area_levels):
    """area -> (lo, hi) by distance from RISE_FROM (rules: the merged
    AreaRules); a band already set higher is kept."""
    depth, todo = {RISE_FROM: 0}, [RISE_FROM]
    while todo:
        cur = todo.pop(0)
        for target in rules[cur].exits.values():
            if target in rules and target not in depth and target != TUTORIAL_AREA:
                depth[target] = depth[cur] + 1
                todo.append(target)
    bands = {}
    for name, d in depth.items():
        lo, hi = 2 + 2 * d, 4 + 2 * d
        old = area_levels.get(name)
        if old and old[0] > lo:
            lo, hi = old
        bands[name] = (lo, hi)
    return bands


# Added to an area's pool (the rest stays): the Looming Forest gets its
# first non-sprites, reused from later areas. PLACEHOLDER rates.
AREA_EXTRA_ENEMIES = {
    "Looming Forest": {
        "grass": {"Thistle Bee": (0.08, 0.14)},
        "trees": {"Glade Wisp": (0.06, 0.12)},
    },
}


def area_enemies(area, patch):
    """Make a patch's enemy pool its area's (AREA_ENEMIES). Enemies that
    stay keep their rate; new ones roll from the patch's own seed, so a
    saved patch always comes out the same. Layout, resources and
    exploration are untouched. True if anything changed."""
    import humans
    changed = False
    for enemy, (lo, hi) in AREA_EXTRA_ENEMIES.get(area.name, {}).get(patch.kind, {}).items():
        if enemy not in patch.enemies:
            rng = random.Random(f"{patch.seed}:{enemy}")
            patch.enemies[enemy] = round(rng.uniform(lo, hi), 3)
            changed = True
    table = AREA_ENEMIES.get(area.name, {}).get(patch.kind)
    if table is None:
        return changed
    for enemy in list(patch.enemies):
        if enemy not in table and not humans.is_human(enemy):
            del patch.enemies[enemy]
            changed = True
    for enemy, (lo, hi) in table.items():
        if enemy not in patch.enemies:
            rng = random.Random(f"{patch.seed}:{enemy}")
            patch.enemies[enemy] = round(rng.uniform(lo, hi), 3)
            changed = True
    known = getattr(patch, "known_enemies", None)
    if known:
        keep = [e for e in known if e in patch.enemies]
        if len(keep) != len(known):
            known[:] = keep if isinstance(known, list) else known
            changed = True
    return changed


# enemies renamed to fit their portraits (2026-12-19): old save name -> new
RENAMED_ENEMIES = {"Thistle Sprite": "Thistle Bee", "Magma Slug": "Magma Centipede"}


def rename_enemies(game):
    """Saved games: carry renamed enemies over (patch pools, what's been
    identified, what you've met)."""
    def fix_list(seq):
        if seq:
            seq[:] = [RENAMED_ENEMIES.get(e, e) for e in seq]
    for area in game.world.areas.values():
        fix_list(getattr(area, "known_enemies", None))
        for x, y in area.cells():
            patch = area.patch(x, y)
            for old, new in RENAMED_ENEMIES.items():
                if old in patch.enemies:
                    patch.enemies[new] = patch.enemies.pop(old)
            known = getattr(patch, "known_enemies", None)
            if isinstance(known, list):
                fix_list(known)
            elif isinstance(known, set):
                for old, new in RENAMED_ENEMIES.items():
                    if old in known:
                        known.discard(old)
                        known.add(new)
    met = getattr(game, "met", None)
    if isinstance(met, set):
        for old, new in RENAMED_ENEMIES.items():
            if old in met:
                met.discard(old)
                met.add(new)


def retune_world(world):
    """Saved worlds: bring the progression areas' pools up to date."""
    for name in {**AREA_ENEMIES, **AREA_EXTRA_ENEMIES}:
        area = world.areas.get(name)
        if area is None:
            continue
        for x, y in area.cells():
            area_enemies(area, area.patch(x, y))
        if getattr(area, "known_enemies", None):
            pool = {e for x, y in area.cells() for e in area.patch(x, y).enemies}
            area.known_enemies[:] = [e for e in area.known_enemies if e in pool]


# ---------------------------------------------------------------- saved world migration

def prepare_saved_world(config, progress, rules):
    """Discard old expansion geometry once, keeping the four early areas."""
    if config.get("layout_version") == LAYOUT_VERSION:
        return None
    old_spot = (progress["area"], progress["x"], progress["y"])
    config["areas"] = {n: a for n,a in config["areas"].items() if n in PROTECTED_AREAS}
    progress["areas"] = {n: a for n,a in progress["areas"].items() if n in config["areas"]}
    config["origins"] = {n: o for n,o in config.get("origins", {}).items() if n in config["areas"]}
    from worldmap import SIDES
    for name, area in config["areas"].items():
        old = {side: (x,y) for x,y,side,_ in area["exits"]}
        holes = {tuple(h) for h in area["holes"]}
        cells = [(x,y) for y in range(area["h"]) for x in range(area["w"]) if (x,y) not in holes]
        exits = []
        for side, target in rules[name].exits.items():
            if side in old:
                x,y = old[side]
            else:
                dx,dy = SIDES[side]
                x,y = max(cells, key=lambda c: c[0]*dx+c[1]*dy)
            exits.append([x,y,side,target])
        area["exits"] = exits
    if progress["area"] not in config["areas"]:
        name = "Looming Forest" if "Looming Forest" in config["areas"] else "Lush Expanse"
        area = config["areas"][name]
        x,y,_,_ = area["exits"][0]
        progress.update(area=name, x=x, y=y)
    config["layout_version"] = LAYOUT_VERSION
    return old_spot


def city_exit(world, city_name):
    """Resolve a city's gate against the current layout, building its road if needed."""
    area = world.get(CITY_GATE_AREAS[city_name])
    x,y = next((x,y) for (x,y,_), target in area.exits.items() if target == city_name)
    return area.name, x, y


def finish_saved_world(game, old_spot):
    """Remap location-dependent state, never replay or revoke quest rewards."""
    from testcontent import sidequests
    w = game.world
    game.camps = {spot: expiry for spot, expiry in game.camps.items() if spot[0] in PROTECTED_AREAS}
    s = sidequests.st(game)
    s["spots"] = {qid: spot for qid,spot in s["spots"].items() if spot[0] in PROTECTED_AREAS}
    if s.get("seen_at") and s["seen_at"][0] not in PROTECTED_AREAS:
        s.pop("seen_at", None)
    # Active quests retain their progress. Their giver is placed anew the
    # next time the player visits the regenerated area's actual patches.
    if game.last_city in CITY_GATE_AREAS:
        game.last_city_exit = city_exit(w, game.last_city)
    if game.city in CITY_GATE_AREAS:
        name,x,y = city_exit(w, game.city)
        w.area, w.x, w.y = w.get(name), x, y
        w.area.reveal(x,y,w.sight)
    elif old_spot[0] not in PROTECTED_AREAS:
        name,x,y = old_spot
        if name in w.rules:
            a = w.get(name)
            w.area = a
            w.x,w.y = min(a.cells(), key=lambda c: abs(c[0]-x)+abs(c[1]-y))
            a.reveal(w.x,w.y,w.sight)
