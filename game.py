import sys as _sys
# Other modules (saving, city, lotus) do `import game` to reach the content
# tables; use this module even when game.py is executed directly.
if "game" not in _sys.modules:
    _sys.modules["game"] = _sys.modules[__name__]

"""
game.py - Clest & Pine. The game's content (patch types, areas, items)
and the game screen. The map is the worldmap.py component; all panels
come from tui.py.

Anything marked PLACEHOLDER is a stand-in until its real system exists
(combat, cooking, crafting, facts, time costs...).
"""

import math
import os
import random
import time

import combat
import enchanting
import humans
import lotus
import weapons
import armor
import city
import mods
import quests
import rules
import story
import station
import tui
import worldmap
from worldmap import AreaRule

# ================================================================ content

PATCH_COLORS = {
    "grass":  ["#5cb048", "#4fa03e", "#67bd52"],
    "meadow": ["#8fcf5a", "#7fbf4c", "#a3d96b"],
    "trees":  ["#265c2c", "#1f4d24", "#2f6b35"],
    "pond":   ["#3b7dd8", "#356fc2", "#4a8be0"],
    "dirt":   ["#a07a4a", "#8f6b3f", "#b08a58"],
    "road":   ["#8a8a8a", "#7a7a7a", "#9a9a9a"],
    "house":  ["#c0603a", "#a8502f", "#d0704a"],
    "ash":    ["#4a4440", "#3e3936", "#57504b"],
    humans.VILLAGE: list(humans.VILLAGE_COLORS),   # always has a lit hearth
}

RULES = {
    "Lush Expanse": AreaRule(
        "Lush Expanse",
        patches={"grass": 6, "meadow": 3, "trees": 2, "dirt": 1},
        requires={"pond": 3, "trees": 6},
        exits={"west": "The City", "east": "Looming Forest"}),
    "Looming Forest": AreaRule(
        "Looming Forest",
        patches={"trees": 7, "grass": 2, "dirt": 1},
        requires={"pond": 2, humans.VILLAGE: 1},
        exits={"west": "Lush Expanse", "north": "Charred Hillside",
               "south": "Mucky Swamp"}),
    "Mucky Swamp": AreaRule(
        "Mucky Swamp",
        patches={"pond": 4, "dirt": 3, "trees": 2},
        requires={humans.VILLAGE: 1},
        exits={"north": "Looming Forest"}),
    "Charred Hillside": AreaRule(
        "Charred Hillside",
        patches={"dirt": 4, "ash": 4, "trees": 1},
        requires={humans.VILLAGE: 1},
        exits={"south": "Looming Forest"}),
}

# Cities have no patches: going through an exit to one of these opens
# its menu of services. Leaving puts you back where you came in.
# service -> (description, details) - all PLACEHOLDER for now
CITIES = {
    "The City": {
        "Market": ("Buy and sell.", "Coming later."),
        "Inn": ("Sleep in a real bed.", "Coming later."),
        "Kitchen": ("Cook a proper meal.", "Coming later."),
        "Workshop": ("Craft with good tools.", "Coming later."),
        "Storage": ("Leave things you don't want to carry.", "Coming later."),
        "Lotus": ("Pine levels up by consuming new materials.",
                  "Rent a lotus (1 silver for 24 hours). Keeper upgrades "
                  "happen here."),
    },
}

# Every wilderness patch has day/night music slots. Override individual
# patch kinds per area here without changing generated maps or save files.
AREA_MUSIC = {
    "Lush Expanse": {"dayMusic": "dayPeaceful.mp3", "nightMusic": "nightPeaceful.mp3"},
    "Looming Forest": {"dayMusic": "dayPeaceful.mp3", "nightMusic": "nightPeaceful.mp3"},
    "Mucky Swamp": {"dayMusic": "dayPeaceful.mp3", "nightMusic": "nightPeaceful.mp3"},
    "Charred Hillside": {"dayMusic": "dayPeaceful.mp3", "nightMusic": "nightPeaceful.mp3"},
    "The City": {"dayMusic": "bigCity.mp3", "nightMusic": None},
}
PATCH_MUSIC = {
    (area, kind): dict(AREA_MUSIC[area])
    for area, rule in RULES.items()
    for kind in set(rule.patches) | set(rule.requires)
}


def update_area_audio(audio, game, now):
    area = game.city or game.world.area.name
    night = game.stage() == "Night"
    slots = AREA_MUSIC.get(area, {})
    ambience = []
    if not game.city:
        slots = PATCH_MUSIC.get((area, game.world.here.kind), slots)
        if night:
            ambience.append("nightAmbience.mp3")
        if game.camped:
            ambience.append("campSound.mp3")
    audio.update(now, area, slots.get("nightMusic" if night else "dayMusic"), ambience)

# item name -> (class, rarity, description). Classes are free-form.
ITEMS = {
    "Wood": ("Material", "Common", "A chunky portion of a felled tree."),
    "Grass Essence": ("Material", "Trash", "A blade of grass.\nFaintly glows in the dark."),
    "Flower Essence": ("Material", "Trash", "A flower petal.\nPulsates with pink light."),
    "Ward Rune": ("Quest", "Uncommon", "Use to teach Pine <Ward>."),
    "Ley Vine": ("Quest", "Uncommon", "A vine from the Flower Overgrowth. Deliver it to the Guild."),
    "Rock Essence": ("Material", "Common", "A pebble carrying a trace of magic."),
    "Lesser Golem Core": ("Material", "Uncommon", "A small, dense core of living stone."),
    "Muddle Residue": ("Material", "Common", "A thick brown sludge.\nIt smells kinda sweet?"),
    "Grass Sprite Bulb": ("Material", "Trash", "The bulb of a grass sprite."),
    "Toasted Radish": ("Food", "Trash", "The bulb of a grass sprite toasted "
                       "over an open flame.\nTastes like radishes, so let's "
                       "call it that."),
    "Dagger": ("Dagger", "Common", "PLACEHOLDER. The cheapest one on the stall."),
    # PLACEHOLDER weapons, one per class (the owner's ten; Barehanded is no
    # item). Their numbers live in weapons.py.
    "Sword": ("Sword", "Common", "PLACEHOLDER. A plain, honest blade."),
    "Greatsword": ("Greatsword", "Common", "PLACEHOLDER. Slow, and it hits like a door."),
    "Axe": ("Axe", "Common", "PLACEHOLDER. Meant for trees, works on other things."),
    "Dual Blades": ("Dual Blades", "Common", "PLACEHOLDER. A matched pair, light and quick."),
    "Spear": ("Spear", "Common", "PLACEHOLDER. Reach is its own kind of armor."),
    "Bow": ("Bow", "Common", "PLACEHOLDER. Quiet, and kind to the shoulders."),
    "Staff": ("Staff", "Common", "PLACEHOLDER. A walking stick that means it."),
    "Hammer": ("Hammer", "Common", "PLACEHOLDER. Heavy, blunt, and honest."),
    "Mud Cake": ("Food", "Common", "Muddle residue boiled down until it's "
                 "thick and dark.\nSurprisingly sweet."),
    # PLACEHOLDER uncommon finds, so exploration has something to turn up
    "Glowing Moss": ("Material", "Uncommon", "PLACEHOLDER. Soft and faintly lit."),
    "Amber Resin": ("Material", "Uncommon", "PLACEHOLDER. Sticky, warm-colored sap."),
    "Pond Pearl": ("Valuable", "Uncommon", "PLACEHOLDER. Small and cloudy."),
    "Old Coin": ("Valuable", "Uncommon", "PLACEHOLDER. Nobody's face you know."),
    "Charcoal Lump": ("Material", "Uncommon", "PLACEHOLDER. Leftover from the fire."),
    "Resin Torch": ("Tool", "Common", "A stick of wood with amber resin pressed "
                    "into one end.\nBurns slow and bright."),
    "Trader's Satchel": ("Quest", "Uncommon", "Heavy with ledgers and a little coin. "
                         "Hollis in Fernhold is waiting for it."),
    **{name: (item.kind, "Common", item.desc) for name, item in armor.ARMOR.items()},
}

# Recognize named items and explicitly marked spells wherever panel text is
# rendered. Unknown placeholders never match an actual item name.
ARMOR_WORD_STYLES = {
    "Leather": tui.LetterColors("#c69a6a"),
    "Chain": tui.LetterColors("#bcbcbc", "#858585"),
    "Metal": tui.LetterColors(sheen=True),
}
tui.set_word_colors({
    **{word: weapons.ATTR_COLORS[key] for key in weapons.ATTRS
       for word in (key, weapons.ATTR_NAMES[key])},
    **{name: tui.rarity_color(data[1]) for name, data in ITEMS.items()},
    **{f"<{name}>": tui.rarity_color(data["rarity"])
       for name, data in combat.SPELLS.items()},
    **ARMOR_WORD_STYLES,
    "Iron": ARMOR_WORD_STYLES["Metal"],
})

# What lives in each patch type. Rolled once per patch when its area is
# built: resources get a starting amount, enemies an encounter rate.
#   resources: item -> (min, max) amount
#   enemies:   enemy -> (min, max) encounter rate per roll
PATCH_CONTENT = {   # PLACEHOLDER numbers
    "grass":  {"resources": {"Wood": (0, 4), "Grass Essence": (20, 60),
                             "Glowing Moss": (2, 12)},
               "enemies": {"Grass Sprite": (0.24, 0.36)}},
    "meadow": {"resources": {"Flower Essence": (20, 60), "Grass Essence": (5, 15),
                             "Glowing Moss": (5, 20)},
               "enemies": {"Flower Sprite": (0.12, 0.30)}},
    "trees":  {"resources": {"Wood": (90, 150), "Amber Resin": (3, 18)},
               "enemies": {"Grass Sprite": (0.12, 0.20)}},
    "pond":   {"resources": {"Muddle Residue": (10, 40), "Pond Pearl": (1, 6)},
               "enemies": {"Muddle Sprite": (0.24, 0.40)}},
    "dirt":   {"resources": {"Muddle Residue": (2, 10), "Old Coin": (0, 5)},
               "enemies": {"Muddle Sprite": (0.12, 0.20),
                           "Rock Sprite": (0.18, 0.28)}},
    "ash":    {"resources": {"Charcoal Lump": (10, 50), "Wood": (0, 6)},
               "enemies": {}},
}


def populate(area, patch, rng):
    """worldmap hook: fill a new patch with resources and enemies."""
    if area.civilized:
        return
    if patch.kind == humans.VILLAGE:        # people live here: nothing to
        patch.explored = 1.0                # find, nothing to fight
        patch.day_vulnerability = patch.night_vulnerability = 0.0
        return
    rules.assign_vulnerability(patch, reset=True)
    content = PATCH_CONTENT.get(patch.kind, {})
    for item, (lo, hi) in content.get("resources", {}).items():
        n = rng.randint(lo, hi)
        if n:
            patch.resources[item] = n
            patch.max_resources[item] = n
    for enemy, (lo, hi) in content.get("enemies", {}).items():
        patch.enemies[enemy] = round(rng.uniform(lo, hi), 3)
    humans.spawn(area, patch, random.Random(f"{patch.seed}:humans"))

# PLACEHOLDER game-time costs, in minutes (explore time lives in rules.py)
COST = {"travel": 20, "build_camp": 30, "cook": 15}

# Equipment: item -> the slot it goes in. Its picture is
# images/items/<item>.png, falling back to images/items/generic<Class>.png
# (e.g. genericDagger.png for anything of class Dagger).
EQUIP = {name: "Weapon" for name in weapons.WEAPONS if name in ITEMS}

# New Game: the player picks Clest's first weapon (owner 2026-12-18, so
# every build can start with a weapon that fits it). One of each class.
STARTING_WEAPONS = ("Dagger", "Sword", "Dual Blades", "Greatsword", "Axe",
                    "Hammer", "Spear", "Staff", "Bow")
STARTING_WEAPON = "Dagger"          # the default (old saves, CP_SEED runs)
EQUIP.update({name: item.slot for name, item in armor.ARMOR.items()})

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

# Crafting at camp or a Lotus: item -> needs (ingredient -> amount), the
# rarity of the recipe, minutes for one. Crafted things aren't food, and
# Pine won't eat them. PLACEHOLDER numbers.
# Crafting stays locked until this quest reaches this step (owner
# 2026-12-18): Pine shows Clest how in "Into the Looming Forest".
CRAFT_QUEST, CRAFT_QUEST_STEP = "looming", 2
CRAFT_RECIPES = {
    "Resin Torch": {"needs": {"Wood": 2, "Amber Resin": 1}, "rarity": "Common",
                    "minutes": 10},
}


def recipe_catalog():
    """Output -> (ingredients, station, action), across recipe systems."""
    catalog = {name: (recipe["needs"], "Camp or Lotus", "Cook")
               for name, recipe in RECIPES.items()}
    catalog.update({name: (recipe["needs"], "Camp or Lotus", "Craft")
                    for name, recipe in CRAFT_RECIPES.items()})
    catalog.update({name: (needs, "Rune Crucible", "Synthesize")
                    for name, needs in lotus.RUNE_RECIPES.items()})
    return catalog


CAMP_WOOD = 10
CAMP_LIFE = 12 * 3600
CAMP_FUEL = 2 * 3600
# The levels enemies can spawn at in each area (PLACEHOLDER numbers). An
# area not listed here uses each enemy's own range.
AREA_LEVELS = {}
REBUILD = -5     # an action returns this when the menu has to change


# ================================================================ expanded content
# Everything in testcontent/ is merged into the tables above, then the
# tables built from them are rebuilt.
import testcontent
TEST_PARTS = testcontent.install(globals())
PATCH_MUSIC = {
    (area, kind): dict(AREA_MUSIC.get(area, AREA_MUSIC["Lush Expanse"]))
    for area, rule in RULES.items()
    for kind in set(rule.patches) | set(rule.requires)
}
EQUIP = {name: "Weapon" for name in weapons.WEAPONS if name in ITEMS}
EQUIP.update({name: item.slot for name, item in armor.ARMOR.items()})
tui.set_word_colors({
    **{word: weapons.ATTR_COLORS[key] for key in weapons.ATTRS
       for word in (key, weapons.ATTR_NAMES[key])},
    **{name: tui.rarity_color(data[1]) for name, data in ITEMS.items()},
    **{f"<{name}>": tui.rarity_color(data["rarity"])
       for name, data in combat.SPELLS.items()},
    **ARMOR_WORD_STYLES,
    "Iron": ARMOR_WORD_STYLES["Metal"],
})


# ================================================================ state

class Bag:
    """name -> amount, with item info from ITEMS. Remembers every item
    it has ever held (that's what makes ??? turn into a name)."""

    DEFAULT_CAPACITY = 16   # was 8; raised 2026-12-18 (bots filled it in under a day)

    def __init__(self, on_acquire=None, capacity=DEFAULT_CAPACITY):
        self.items = {}
        self.ever = set()
        self.on_acquire = on_acquire
        self.capacity = capacity

    @staticmethod
    def stack_limit(name):
        if name in ("Wood", "Charcoal Lump"):
            return 10
        kind = ITEMS[name][0]
        return {"Material": 99, "Valuable": 99, "Quest": 99,
                "Food": 20}.get(kind, 1)

    @property
    def used_slots(self):
        return sum((n + self.stack_limit(name) - 1) // self.stack_limit(name)
                   for name, n in self.items.items() if ITEMS[name][0] != "Quest")

    @property
    def free_slots(self):
        return max(0, self.capacity - self.used_slots)

    def room_for(self, name):
        if ITEMS[name][0] == "Quest":
            return float("inf")
        limit = self.stack_limit(name)
        return (-self.count(name)) % limit + self.free_slots * limit

    def add(self, name, amount=1, *, force=False):
        # Force is reserved for slot-neutral swaps of already-owned gear.
        amount = max(0, amount if force else min(amount, self.room_for(name)))
        if not amount:
            return 0
        self.items[name] = self.items.get(name, 0) + amount
        self.ever.add(name)
        if self.on_acquire:
            self.on_acquire()
        return amount

    def take(self, name, amount=1):
        if self.items.get(name, 0) < amount:
            return False
        self.items[name] -= amount
        if not self.items[name]:
            del self.items[name]
        return True

    def count(self, name):
        return self.items.get(name, 0)

    def options(self, kind=None, *, stacked=True):
        out = []
        for name, amount in sorted(self.items.items()):
            k, rarity, desc = ITEMS[name]
            if kind is not None and k != kind:
                continue
            limit = self.stack_limit(name) if stacked else amount
            for start in range(0, amount, limit):
                out.append(tui.ItemOption(name, "" if stacked else k,
                                          min(amount - start, limit),
                                          rarity=rarity, desc=desc,
                                          details=k if stacked else ""))
        return out


class Game:
    CAMP_WOOD = CAMP_WOOD

    def __init__(self, seed=None, world=None, weapon=STARTING_WEAPON):
        """world: a World restored from a save (saving.load); then the
        start-of-game setup is skipped and saving fills in the rest.
        weapon: the first weapon picked at New Game (STARTING_WEAPONS)."""
        self.world = world or worldmap.World(
            RULES, start="Lush Expanse", colors=PATCH_COLORS, seed=seed,
            populate=populate)
        self.known_recipes = set()
        self.pending_recipe_discoveries = []
        self.bag = Bag(self.discover_recipes)
        # what each of them has on (equipped items are out of the bag)
        self.equipment = {"Clest": {}, "Pine": {}}
        self.starting_weapon = weapon       # picked at New Game
        self.bag.add(weapon, 1)             # bought in the opening
        self.copper = 5                     # all that's left after that
        self.trader_material_sales = 0      # cumulative copper earned from material/valuable sales
        self.trader_repayment_version = 1   # identifies saves using debt-first trades
        self.cooked = {}                    # food -> how many ever cooked
        self.crafted = {}                   # item -> how many ever crafted
        self.eaten = {}                     # (who, food) -> how many ever eaten
        self.buffs = {"Clest": {}, "Pine": {}}  # buff -> stack end times
        self.resting = False                # True while a rest passes time
        self.regen_carry = {}               # (who, stat) -> fraction owed
        self.rest_gain = {}                 # (who, stat) -> restored by rest
        self.healed = {}                    # (who, buff) -> restored since
                                            # the last report
        self.bet = None                     # the bet with Kroy & Mia
        self.camps = {}                     # (area name, x, y) -> fire expiry
        self.city = None                    # name of the city you're in
        self.last_city = "The City"         # the opening begins here
        self.last_city_exit = None           # wilderness patch at its gate
        self.city_visits = {}               # place -> number of successful visits
        self.debts = {}                     # lender -> outstanding copper
        self.quests = quests.QuestLog(story.QUESTS)
        story.personalize(self.quests, weapon)  # the opening names her weapon
        self.rock_quest_kills = 0
        self.honest_guild_visit = 0
        self.honest_accepted = False
        self.honest_paid = False
        self.wren_spot = None               # where Clest and Pine met Wren
        self.wren_paid = False              # the torch was handed over
        self.cart_spot = None               # "strangers": the robbed cart
        self.cart_bandit_beaten = False     # ...its bandit, the first human
        self.satchel_returned = False       # ...the stolen goods, handed back
        self.started = False                # first quest played yet?
        self.loadout_visits = 0             # times the Loadout was opened
        if world is None:
            self.start_by_city()
        else:
            # Add Rock Sprites to dirt patches generated before they existed.
            # Keep existing encounter rates, resources and discoveries intact.
            for area in world.areas.values():
                for row in area.grid:
                    for patch in row:
                        if patch.kind != "void" and not area.civilized:
                            rules.assign_vulnerability(patch)
                        if patch.kind == "dirt" and "Rock Sprite" not in patch.enemies:
                            lo, hi = PATCH_CONTENT["dirt"]["enemies"]["Rock Sprite"]
                            rng = random.Random(f"{patch.seed}:Rock Sprite")
                            patch.enemies["Rock Sprite"] = round(rng.uniform(lo, hi), 3)
        self.met = set()                    # enemies ever encountered
        self.noticed = set()                # items ever spotted, not taken

        # PLACEHOLDER stats. Clest fights (HP/SP), Pine keeps (HP/MP).
        self.mods = mods.Mods()      # skills/specs/gear hook in here
        self.mods.add("travel.allowed", source="gate:lotus_approach",
                      fn=lambda ok, ctx: ok and self.lotus_travel_allowed(ctx.get("to")))
        self.clest = combat.Seeker("Clest", "Seeker", self)
        self.pine = combat.Fighter("Pine", "Keeper", atk=4, defense=2,
                                   spd=8, HP=80, MP=50)
        enchanting.attach(self)      # enchant slots on gear (enchanting.py)
        self.rng = random.Random(seed)
        self.clock = tui.game_clock
        self.clock.paused = True            # time only moves through actions
        self.clock.set(6 * 3600)            # day 1, 06:00
        if world is None:
            self.ensure_lush_layout()
        else:
            self.ensure_villages()

    def discover_recipes(self, notify=True):
        """One of every ingredient must have been acquired at least once."""
        new = []
        for name, (needs, station, action) in recipe_catalog().items():
            if name in self.known_recipes or not set(needs) <= self.bag.ever:
                continue
            if name in CRAFT_RECIPES and not self.crafting_unlocked():
                continue                # Pine shows Clest in the story first
            self.known_recipes.add(name)
            new.append(name)
            if notify:
                self.pending_recipe_discoveries.append(name)
        return new

    def recipe_notice(self, name):
        _, station, action = recipe_catalog()[name]
        return f"{name}: Recipe Discovered!\nGo to {station} to {action} this item."

    ROCK_PATTERN = ((1,0),(2,0),(0,1),(1,1),(2,1),(1,2))

    def ensure_lush_layout(self):
        """Migrate the existing world in place, without regenerating the pond,
        exit, exploration or unrelated save data. Lotus presence is the marker."""
        area = self.world.get("Lush Expanse")
        if not any(area.patch(*c).lotus for c in area.cells()):
            protected = {(x,y) for x,y,_ in area.exits}
            protected |= {(x,y) for name,x,y in self.camps if name == area.name}
            pond = getattr(self, "pond", None)
            if pond and pond[0] == area.name:
                protected.add(tuple(pond[1:]))
            if self.world.area is area:
                protected.add((self.world.x,self.world.y))
            candidates = []
            for y in range(area.h-2):
                for x in range(area.w-2):
                    cells = {(x+dx,y+dy) for dx,dy in self.ROCK_PATTERN}
                    if cells & protected:
                        continue
                    # Prefer existing cells and untouched terrain, then preservation of ponds.
                    score = sum(1000 if not area.inside(*c) else
                                30*(area.patch(*c).kind=="pond") +
                                10*area.patch(*c).explored +
                                int(area.patch(*c).kind!="dirt")
                                for c in cells)
                    score += 3*area.patch(x+1,y+1).seen - 25*x
                    candidates.append((score,x,y,cells))
            if not candidates:
                raise ValueError("No room for the rocky cluster in Lush Expanse")
            _,x,y,cells = min(candidates, key=lambda q:q[:3])
            for c in set(area.cells()) | cells:
                patch = area.patch(*c)
                kind = "dirt" if c in cells else "grass" if patch.kind=="dirt" else patch.kind
                if kind != patch.kind:
                    patch.kind = kind
                    patch.resources.clear()
                    patch.max_resources.clear()
                    patch.enemies.clear()
                    patch.known_resources.clear()
                    patch.known_enemies.clear()
                    populate(area, patch, random.Random(patch.seed))
                if c in cells:
                    area.holes.discard(c)
            area.patch(x+1,y+1).lotus = True
        if not any(area.patch(*c).star == "Flower Overgrowth" for c in area.cells()):
            rng = random.Random(f"{self.world.seed}:Flower Overgrowth")
            if not area.spawn_star("Flower Overgrowth", rng, {"meadow"}):
                area.spawn_star("Flower Overgrowth", rng)

    def ensure_villages(self):
        """Old saves: give built areas the village their rule now asks for,
        on a patch nobody's using (no exit, lotus, star, camp or party)."""
        for area in self.world.areas.values():
            if area.civilized or not area.rule.requires.get(humans.VILLAGE):
                continue
            if self.village_spot(area.name):
                continue
            busy = {(x, y) for x, y, _ in area.exits}
            busy |= {(x, y) for name, x, y in self.camps if name == area.name}
            if self.world.area is area:
                busy.add((self.world.x, self.world.y))
            spots = [c for c in area.cells() if c not in busy
                     and not area.patch(*c).lotus and not area.patch(*c).star]
            if not spots:
                continue
            rng = random.Random(f"{self.world.seed}:{area.name}:village")
            spots.sort(key=lambda c: (area.patch(*c).explored > 0, c))
            x, y = rng.choice(spots[:max(1, len(spots) // 2)])   # unexplored first
            patch = area.patch(x, y)
            patch.kind = humans.VILLAGE
            for table in (patch.resources, patch.max_resources, patch.enemies):
                table.clear()
            patch.known_resources.clear()
            patch.known_enemies.clear()
            populate(area, patch, random.Random(patch.seed))

    def village_spot(self, area_name):
        """(area, x, y) of an area's village, or None (not built yet)."""
        area = self.world.areas.get(area_name)
        if area is None:
            return None
        for x, y in area.cells():
            if area.patch(x, y).kind == humans.VILLAGE:
                return area.name, x, y
        return None

    def at_village(self, spot=None):
        """In a village patch: its hearth is a camp that's always lit."""
        if spot is None:
            if self.city:
                return False
            return self.world.here.kind == humans.VILLAGE
        area = self.world.areas.get(spot[0])
        return bool(area and area.inside(*spot[1:])
                    and area.patch(*spot[1:]).kind == humans.VILLAGE)

    def humans_unlocked(self):
        """Random human encounters start once the story's first human
        fight is done (quest "strangers")."""
        log = getattr(self, "quests", None)
        q = log.quests.get(story.HUMANS_QUEST) if log else None
        return q is not None and (q.state == "done" or (
            q.state == "active" and q.step > story.HUMANS_QUEST_STEP))

    def lotus_seen(self):
        area = self.world.get("Lush Expanse")
        return any(area.patch(*c).lotus and area.patch(*c).seen for c in area.cells())

    def lotus_claimed(self):
        area = self.world.get("Lush Expanse")
        return any(area.patch(*c).lotus and area.patch(*c).lotus_claimed for c in area.cells())

    def at_wild_lotus(self):
        return not self.city and self.world.here.lotus and self.world.here.seen

    def lotus_approach_locked(self):
        """The commission unlocks the eastern part of the tutorial area."""
        q = self.quests["honest_living"]
        return q.state != "done" and not (q.state == "active" and q.step >= 2)

    def lotus_approached(self):
        """Seeing a Lotus earlier is not enough to complete the approach."""
        if self.city or self.world.area.name != "Lush Expanse":
            return False
        a, x, y = self.world.area, self.world.x, self.world.y
        return any(a.patch(lx, ly).lotus and a.patch(lx, ly).seen and
                   max(abs(lx-x), abs(ly-y)) <= 1 for lx, ly in a.cells())

    def lotus_travel_allowed(self, to):
        """Block the Lotus's entire city-facing column (x = Lotus x - 1)
        and the land beyond until the commission. The city and pond must
        remain accessible. A legacy save inside may move toward the safe side.
        """
        if (not self.lotus_approach_locked() or self.world.area.name != "Lush Expanse"
                or not isinstance(to, (tuple, list)) or len(to) != 3
                or to[0] != "Lush Expanse"):
            return True
        a = self.world.area
        loti = [x for x, y in a.cells() if a.patch(x, y).lotus]
        if not loti:
            return True
        cutoff = min(loti) - 1
        # Do not seal an older or exceptional map's mandatory tutorial route.
        protected = [(x, y) for (x, y, _), dest in a.exits.items() if dest == "The City"]
        pond = getattr(self, "pond", None)
        if pond and pond[0] == a.name:
            protected.append(tuple(pond[1:]))
        if any(x >= cutoff for x, y in protected):
            return True
        target = (to[1], to[2])
        if target[0] < cutoff:
            return True
        here = (self.world.x, self.world.y)
        if here[0] < cutoff:
            return False
        # A saved position on the locked side can retreat even if terrain
        # holes mean its shortest route briefly moves sideways or east.
        from collections import deque
        dist = {(x, y): 0 for x, y in a.cells() if x < cutoff}
        queue = deque(dist)
        while queue:
            x, y = queue.popleft()
            for dx, dy in worldmap.SIDES.values():
                nxt = (x+dx, y+dy)
                if a.inside(*nxt) and nxt not in dist:
                    dist[nxt] = dist[x, y]+1
                    queue.append(nxt)
        return dist.get(target, float("inf")) < dist.get(here, float("inf"))

    def wild_lotus_allowed(self):
        silver = self.quests["silver_debt"]
        honest = self.quests["honest_living"]
        return silver.state != "active" and not self.lotus_approach_locked() and not (
            honest.state == "active" and honest.step <= 5 and self.world.area.name != "Lush Expanse")

    def claim_lotus(self):
        if not self.at_wild_lotus() or not self.wild_lotus_allowed() or self.world.here.lotus_inhabitant:
            return False
        self.world.here.lotus_claimed = True
        # The dialogue identifies Rock Sprites, allowing deliberate hunts immediately.
        self.met.add("Rock Sprite")
        for c in self.world.area.cells():
            patch = self.world.area.patch(*c)
            if "Rock Sprite" in patch.enemies:
                patch.known_enemies.add("Rock Sprite")
        return True

    def star_discovered(self):
        return any(p.star_known for a in self.world.areas.values() for row in a.grid for p in row if p.star == "Flower Overgrowth")

    def star_defeated(self):
        return any(p.star_dead for a in self.world.areas.values() for row in a.grid for p in row if p.star == "Flower Overgrowth")

    def discover_star(self, patch):
        if patch.star and not patch.star_known and not patch.star_dead:
            if patch.explored >= 1 or self.rng.random() < patch.explored ** 2:
                patch.star_known = True
                return patch.star
        return None

    def rock_hunt_active(self):
        q = self.quests["honest_living"]
        return q.state == "active" and q.step == 4

    def can_hunt_star(self, patch):
        return patch.star and patch.star_known and not patch.star_dead and (
            patch.star != "Flower Overgrowth" or "Ward" in self.pine.spells)

    def acquire(self, name, amount=1, source="dropped"):
        """Take what fits, then let the UI resolve any leftover loot."""
        received = self.bag.add(name, amount)
        overflow = getattr(self, "_bag_overflow", None)
        if received < amount and overflow:
            received += overflow(name, amount - received, source)
        return received

    def register_victory(self, enemy, drops):
        if enemy == "Rock Sprite" and self.rock_hunt_active():
            self.rock_quest_kills += 1
            if self.rock_quest_kills < 4:
                drops.pop("Lesser Golem Core", None)
            elif self.rock_quest_kills == 4:
                drops["Lesser Golem Core"] = 1
        if self.world.here.star == enemy:
            self.world.here.star_dead = True
        coin = drops.pop(humans.COIN, 0)         # humans carry coin
        self.copper += coin
        for item, n in list(drops.items()):
            received = self.acquire(item, n)
            if received:
                drops[item] = received
            else:
                del drops[item]
        if coin:
            drops[humans.COIN] = coin
        self.event("drop", enemy=enemy, drops=drops)

    def accept_commission(self):
        q = self.quests["honest_living"]
        if self.city == "The City" and q.state == "active" and q.step == 1:
            self.honest_accepted = True
            return True
        return False

    def deliver_vine(self):
        q = self.quests["honest_living"]
        if self.city == "The City" and q.state == "active" and q.step == 8 and not self.honest_paid and self.bag.take("Ley Vine"):
            self.copper += story.HONEST_PAY
            self.honest_paid = True
            return True
        return False

    def crafting_unlocked(self):
        """Crafting opens at the Looming Forest quest's crafting step."""
        q = self.quests[CRAFT_QUEST]
        return q.state == "done" or (q.state == "active"
                                     and q.step >= CRAFT_QUEST_STEP)

    def can_craft(self, item):
        """How many of a crafting recipe the bag has ingredients for."""
        if (item not in CRAFT_RECIPES or item not in self.known_recipes
                or not self.crafting_unlocked()):
            return 0
        needs = CRAFT_RECIPES[item]["needs"]
        return min(self.bag.count(i) // n for i, n in needs.items())

    def craft(self, item, n=1):
        """Use up the ingredients for n of item and make them. Returns how
        many made it into the bag (0 if the recipe can't be made)."""
        if n < 1 or self.can_craft(item) < n:
            return 0
        for ingredient, k in CRAFT_RECIPES[item]["needs"].items():
            self.bag.take(ingredient, k * n)
        self.crafted[item] = self.crafted.get(item, 0) + n
        return self.acquire(item, n, source="crafted")

    def at_wren(self):
        """Standing where Clest and Pine met Wren in the Looming Forest."""
        return (not self.city and self.wren_spot is not None
                and tuple(self.spot) == tuple(self.wren_spot))

    def learn_rune(self, item):
        if item != "Ward Rune" or not self.bag.count(item):
            return False
        if "Ward" in self.pine.spells:
            return False
        self.bag.take(item)
        self.pine.spells.append("Ward")
        return True

    def main_quest_info(self):
        """Footer of the info panel: the main quest, then (test build) the
        side quest you most recently got or looked at in the journal."""
        from testcontent import sidequests
        main = self._main_quest_section()
        side = sidequests.footer_section(self)
        return [main, side] if side else main

    def _main_quest_section(self):
        """Live title and objective of the active quest in the main story."""
        qid = story.FIRST_QUEST
        complete = True
        visited = set()
        while qid and qid not in visited:
            visited.add(qid)
            q = self.quests[qid]
            if q.state == "active":
                return "Main Quest", "\n".join(filter(None, (q.title, q.now)))
            complete = complete and q.state == "done"
            qid = q.next
        return "Main Quest", ("All current main quests complete."
                              if complete else "No active main quest.")

    DEFEAT_RECOVERY_MINUTES = (2 * 24 * 60, 4 * 24 * 60)   # no route known

    def enter_city(self, name):
        self.last_city = name
        self.last_city_exit = self.spot
        self.city = name
        self.city_pos = city.GATE

    def _stand_at_city_exit(self, name, spot=None):
        """Put the party on the patch whose exit leads to city `name`."""
        if not spot:
            from testcontent.world import CITY_GATE_AREAS, city_exit
            if name in CITY_GATE_AREAS:
                spot = city_exit(self.world, name)
        if not spot:
            # Legacy saves and fresh games remember the starting city's gate.
            for area in self.world.areas.values():
                for (x, y, side), target in area.exits.items():
                    if target == name:
                        spot = (area.name, x, y)
                        break
                if spot:
                    break
        if spot:
            area, x, y = spot
            self.world.area = self.world.get(area)
            self.world.x, self.world.y = x, y
            self.last_city_exit = spot

    def go_to_city(self, name="The City"):
        """Walk into a city through its gate (skipped quests use this)."""
        if self.city == name:
            return
        self._stand_at_city_exit(name)
        self.last_city = name
        self.city = name
        self.city_pos = city.GATE

    def go_to_patch(self, area, x, y):
        """Stand on a patch out in the world (skipped quests use this)."""
        self.city = None
        self.city_pos = None
        w = self.world
        w.area = w.get(area)
        w.x, w.y = x, y
        w.area.reveal(x, y, w.sight)

    def defeat_minutes(self):
        """Time lost to a defeat: the fastest way back to the last city,
        x1.5 (carried, limping), plus a day to recover."""
        steps = None if self.city else self.world.steps_to(self.last_city)
        if steps is None and not self.city:
            return self.rng.randint(*self.DEFEAT_RECOVERY_MINUTES)
        return round((steps or 0) * COST["travel"] * 1.5) + 24 * 60

    def recover_defeat(self):
        """Return to the last city's Inn; no inventory, equipment or progress loss."""
        name = self.last_city
        minutes = self.defeat_minutes()     # from where you fell
        self._stand_at_city_exit(name, self.last_city_exit)
        self.city = name
        self.city_pos = city.INN
        self.resting = False
        self.spend(minutes)
        for who in (self.clest, self.pine):
            for stat in ("HP", "SP"):
                if stat in who.stats:
                    who.stats[stat][0] = who.most(stat)
        self.rest_gain.clear()
        self.healed.clear()
        return minutes

    def start_by_city(self, city="The City"):
        """Begin on the edge patch whose exit leads to the city."""
        w = self.world
        for (x, y, side), target in w.area.exits.items():
            if target == city:
                for row in w.area.grid:          # forget the random start
                    for patch in row:
                        patch.seen = False
                w.x, w.y = x, y
                self.last_city_exit = (w.area.name, x, y)
                # the story walks them out into a meadow
                patch = w.here
                if patch.kind != "meadow":
                    patch.kind = "meadow"
                    patch.resources.clear()
                    patch.max_resources.clear()
                    patch.enemies.clear()
                    populate(w.area, patch, random.Random(patch.seed))
                # ...where Grass Sprites live (the first quest needs them)
                if "Grass Sprite" not in patch.enemies:
                    lo, hi = PATCH_CONTENT["grass"]["enemies"]["Grass Sprite"]
                    patch.enemies["Grass Sprite"] = round(
                        random.Random(patch.seed).uniform(lo, hi), 3)
                # ...with enough wood around for a first camp
                if patch.resources.get("Wood", 0) < 2 * CAMP_WOOD:
                    patch.resources["Wood"] = 2 * CAMP_WOOD + 10
                    patch.max_resources["Wood"] = 2 * CAMP_WOOD + 10
                # the second quest: a pond right next door
                dx, dy = worldmap.SIDES[side]
                px, py = x - dx, y - dy      # (the area keeps this one)
                pond = w.area.patch(px, py)
                if pond.kind != "pond":
                    pond.kind = "pond"
                    pond.resources.clear()
                    pond.max_resources.clear()
                    pond.enemies.clear()
                    populate(w.area, pond, random.Random(pond.seed))
                self.pond = (w.area.name, px, py)
                # ...and it's the only pond right beside the start
                for sx, sy in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if (sx, sy) == (px, py) or not w.area.inside(sx, sy):
                        continue
                    other = w.area.patch(sx, sy)
                    if other.kind == "pond":
                        other.kind = "grass"
                        other.resources.clear()
                        other.max_resources.clear()
                        other.enemies.clear()
                        populate(w.area, other, random.Random(other.seed))
                w.area.reveal(w.x, w.y, w.sight)
                return

    _autosave = None        # set by the game screen: writes the save

    def save_now(self):
        """Save the run (after anything that changes it)."""
        if self._autosave:
            self._autosave()

    def event(self, kind, **data):
        """Tell the story something happened (quest mods may end)."""
        return self.quests.event(self, kind, data)

    def knows_item(self, item):
        """Named in patch details once acquired or spotted."""
        return item in self.bag.ever or item in self.noticed

    @property
    def trader_debt(self):
        return max(0, self.debts.get("Merchandise Trader", 0))

    def sell_to_trader(self, item, copper):
        """The trader applies proceeds to his outstanding loan first."""
        if item not in ITEMS or ITEMS[item][0] == "Quest" or copper <= 0 or not self.bag.take(item, 1):
            return False
        repayment = min(copper, self.trader_debt)
        if repayment:
            self.debts["Merchandise Trader"] = self.trader_debt - repayment
        self.copper += copper - repayment
        if ITEMS[item][0] in ("Material", "Valuable"):
            self.trader_material_sales += copper
        return True

    # time
    def member(self, name):
        return {"Clest": self.clest, "Pine": self.pine}[name]

    # Everyone slowly recovers every bar (HP/SP, HP/MP) as time passes; a
    # proper rest is faster. Percent of the bar's max per hour.
    REGEN_PER_HOUR = 0.02
    REST_PER_HOUR = 0.05
    REST_HOURS = (3, 5)                 # a rest takes this many hours

    def regen(self, minutes):
        """Natural recovery for `minutes`; while self.resting, the faster
        rate, and what came back is kept in self.rest_gain for the report."""
        rate = self.REST_PER_HOUR if self.resting else self.REGEN_PER_HOUR
        for name in ("Clest", "Pine"):
            who = self.member(name)
            if not who.alive:
                continue
            for stat, (now, top) in who.stats.items():
                key = (name, stat)
                owed = self.regen_carry.get(key, 0.0) + \
                    top * rate * minutes / 60
                n = int(owed)
                self.regen_carry[key] = owed - n
                if n:
                    before = who.now(stat)
                    who.change(stat, n)
                    got = who.now(stat) - before
                    if self.resting and got:
                        self.rest_gain[key] = self.rest_gain.get(key, 0) + got

    def rest_lines(self):
        """Report lines for what the last rest restored."""
        out = [f"{name} +{n} {stat}"
               for (name, stat), n in self.rest_gain.items()]
        self.rest_gain = {}
        return out

    def spend(self, minutes):
        """Let game time pass. Buffs restore on the way (every few minutes,
        per active stack); the totals wait in self.healed for the next
        report."""
        start = self.clock.now()
        end = start + minutes * 60
        self.regen(minutes)
        for name, buffs in self.buffs.items():
            who = self.member(name)
            for buff, stacks in buffs.items():
                b = BUFFS[buff]
                step = b["every"] * 60
                t = (start // step + 1) * step
                while t <= end and stacks:
                    n = sum(1 for e in stacks if e >= t)
                    if n and who.alive and b["stat"] in who.stats:
                        before = who.now(b["stat"])
                        who.change(b["stat"], n * b["amount"])
                        got = who.now(b["stat"]) - before
                        key = (name, buff)
                        self.healed[key] = self.healed.get(key, 0) + got
                    t += step
                stacks[:] = [e for e in stacks if e > end]
        self.clock.set(end)
        self.expire_camps()
        # Play only on entry into dawn/night, not when loading a save,
        # crossing midnight (still Night), or refreshing the screen.
        for day in range(int(start // 86400), int(end // 86400) + 1):
            for hour, stage in self.STAGES:
                if hour and stage in ("Dawn", "Night"):
                    boundary = day * 86400 + hour * 3600
                    if start < boundary <= end:
                        tui.sfx(stage.lower())

    def ate(self, who, food):
        """How many of a food someone has ever eaten."""
        return self.eaten.get((who, food), 0)

    def buff_tags(self, name):
        """Short labels for someone's active buffs, e.g. 'Fulfilled x2'."""
        out = []
        for buff, stacks in self.buffs.get(name, {}).items():
            if stacks:
                b = BUFFS[buff]
                out.append(b["label"] + (f" x{len(stacks)}"
                                         if b["max"] > 1 else ""))
        return out

    def feed(self, name, food):
        """Feed Clest or Pine something from the bag. Returns report lines."""
        if not self.bag.take(food):
            return None
        self.eaten[(name, food)] = self.ate(name, food) + 1
        lines = [f"{name} eats a {food}."]
        buff = FOODS.get(food)
        if buff:
            b = BUFFS[buff]
            stacks = self.buffs[name].setdefault(buff, [])
            if len(stacks) >= b["max"]:
                stacks.remove(min(stacks))          # the oldest stack goes
            stacks.append(self.clock.now() + b["lasts"] * 60)
            lasts = (f"{b['lasts'] / 60:g} hours" if b["lasts"] >= 120
                     else f"{b['lasts']} min")
            lines.append(f"{buff}" + (f" x{len(stacks)}"
                                      if b["max"] > 1 else ""))
            lines.append(f"(+{b['amount']} {b['stat']} every {b['every']} "
                         f"min for {lasts})")
        self.save_now()
        return lines

    def heal_lines(self):
        """Report lines for what buffs restored since the last report."""
        out = [f"{buff}: {name} +{n} {BUFFS[buff]['stat']}"
               for (name, buff), n in self.healed.items() if n]
        self.healed = {}
        return out

    # ---- the bet with Kroy & Mia (second quest)
    def features(self):
        """What the player knows about Lush Expanse: [(patch xy, thing)]
        for every listed AND named resource or creature."""
        area = self.world.get("Lush Expanse")
        out = []
        for y, row in enumerate(area.grid):
            for x, patch in enumerate(row):
                if not patch.seen:
                    continue
                for item, most in patch.max_resources.items():
                    listed = item in patch.known_resources or rules.revealed(
                        rules.resource_stars(most), patch.explored, self.mods)
                    if listed and (patch.explored >= 1.0 or self.knows_item(item)):
                        out.append(((x, y), item))
                for enemy, rate in patch.enemies.items():
                    listed = enemy in patch.known_enemies or rules.revealed(
                        rules.enemy_stars(rate), patch.explored, self.mods)
                    if listed and (patch.explored >= 1.0 or enemy in self.met):
                        out.append(((x, y), enemy))
        return out

    BET_GOAL = 8                   # features for the "did well" ending

    def start_bet(self):
        """The deadline is 4 PM - tomorrow's if today's is too close."""
        now = self.clock.now()
        day = int(now // 86400)
        deadline = day * 86400 + 16 * 3600
        if deadline - now < 3 * 3600:
            deadline += 86400
        self.bet = {"start": now, "end": deadline}

    def to_pond(self):
        """Put the party back on the pond where they met Kroy and Mia."""
        w = self.world
        name, x, y = self.pond
        self.city = None
        w.area = w.get(name)
        w.x, w.y = x, y
        w.area.reveal(x, y, w.sight)

    def finish_bet(self):
        """Both teams share their findings when they return to the pond."""
        self.bet.update(done=True)
        self.to_pond()
        self.reveal_bet_pond()

    def reveal_bet_pond(self):
        """Apply the bet's discovery once, including to pre-change saves."""
        if not self.bet or not self.bet.get("done") or self.bet.get("pond_revealed"):
            return
        name, x, y = self.pond
        pond = self.world.get(name).patch(x, y)
        pond.explored = 1.0
        # Guarantee a pearl remains to find in the story's pond, without
        # replacing or increasing any existing stock beyond that minimum.
        pond.max_resources["Pond Pearl"] = max(1, pond.max_resources.get("Pond Pearl", 0))
        pond.resources["Pond Pearl"] = max(1, pond.resources.get("Pond Pearl", 0))
        self.bet["pond_revealed"] = True

    def bet_over(self):
        return self.bet is not None and self.clock.now() >= self.bet["end"]

    def rivals(self):
        """Kroy & Mia's tally: they climb steadily to the goal by the end."""
        if not self.bet:
            return 0
        b = self.bet
        k = (self.clock.now() - b["start"]) / max(1, b["end"] - b["start"])
        return min(self.BET_GOAL, round(self.BET_GOAL * max(0.0, k)))

    def bet_tally(self):
        end = int(self.bet["end"]) % 86400
        return (f"You {len(self.features())} · Kroy & Mia {self.rivals()}"
                f" · until {end // 3600:02d}:{end % 3600 // 60:02d}")

    # (start hour, name) - PLACEHOLDER hours
    STAGES = [(0, "Night"), (rules.NIGHT_END_HOUR, "Dawn"), (6, "Morning"),
              (12, "Afternoon"), (17, "Dusk"), (rules.NIGHT_START_HOUR, "Night")]

    def stage(self):
        h = int(self.clock.now()) % 86400 // 3600
        name = "Night"
        for start, n in self.STAGES:
            if h >= start:
                name = n
        return name

    def play_load_sound(self):
        """Play the day/night cue once when entering a run."""
        tui.sfx("night" if self.stage() == "Night" else "dawn")

    def clock_text(self):
        t = int(self.clock.now())
        rest = t % 86400
        return f"{rest // 3600:02d}:{rest % 3600 // 60:02d}"

    def time_text(self):
        day = int(self.clock.now()) // 86400
        return f"Day {day + 1}  ·  {self.clock_text()}  ·  {self.stage()}"

    # camps
    def context(self):
        """Facts formulas can look at (and modifiers can check)."""
        area = self.world.area
        return {"area": area.name, "danger": area.rule.danger,
                "night": self.stage() == "Night", "stage": self.stage(),
                "patch": self.world.here.kind,
                "humans": self.humans_unlocked()}   # rules.HUMANS roam yet?

    @property
    def spot(self):
        w = self.world
        return w.area.name, w.x, w.y

    @property
    def camped(self):
        return self.camp_remaining() > 0

    def camp_remaining(self, spot=None):
        if self.at_village(spot):
            return CAMP_LIFE                # the hearth never goes out
        return max(0, self.camps.get(self.spot if spot is None else spot, 0)
                   - self.clock.now())

    def expire_camps(self):
        now = self.clock.now()
        for spot, end in list(self.camps.items()):
            if end <= now:
                del self.camps[spot]

    def build_camp(self):
        if self.camped or not self.bag.take("Wood", CAMP_WOOD):
            return False
        self.camps[self.spot] = self.clock.now() + CAMP_LIFE
        return True

    def extend_camp(self, wood=1):
        if not self.camped or self.at_village() or not isinstance(wood, int) or wood < 1:
            return False
        if not self.bag.take("Wood", wood):
            return False
        self.camps[self.spot] += wood * CAMP_FUEL
        return True

    def camp_time(self, spot=None):
        if self.at_village(spot):
            return "always lit"
        minutes = math.ceil(self.camp_remaining(spot) / 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"


def stars(n, slots=5):
    return "●" * n + "·" * (slots - n)


TRACK_THRESHOLD = 0.20
TRACK_RADIUS = 2
TRACK_ARROWS = {
    "N": ("00000", "00100", "01110", "11111", "00000"),
    "NE": ("111", "011", "001"),
    "E": ("01000", "01100", "01110", "01100", "01000"),
    "SE": ("001", "011", "111"),
    "S": ("00000", "11111", "01110", "00100", "00000"),
    "SW": ("100", "110", "111"),
    "W": ("00010", "00110", "01110", "00110", "00010"),
    "NW": ("111", "110", "100"),
}


class _TrackArrowRow(tui.DetailLine):
    def __init__(self, cells):
        super().__init__("")
        self.cells = cells

    def wrap(self, width):
        return [self]

    def draw(self, panel, row, align="left", col=0, width=None):
        width = panel.iw - col if width is None else width
        if width >= len(self.cells):
            panel.image([self.cells], row=row, col=col + (width - len(self.cells)) // 2)


class TrackArrow(tui.DetailLine):
    """Five-pixel cardinal arrows; compact three-pixel diagonals."""
    def __init__(self, direction):
        super().__init__("")
        self.direction = direction

    def wrap(self, width):
        import pixelart
        color = worldmap._rgb("#f2d33c")
        pixels = [[color if bit == "1" else (0, 0, 0, 0) for bit in row]
                  for row in TRACK_ARROWS[self.direction]]
        side = len(pixels)
        cells = pixelart.to_cells(pixelart.PixelImage(side, side, pixels), mode="color")
        return [_TrackArrowRow(row) for row in cells] if width >= side else []


def star_tracks(area, x, y):
    """Persistent directional clues derived from exploration and living stars.
    No separate save data is needed: old saves immediately gain eligible hints."""
    if not area.inside(x, y):
        return []
    patch = area.patch(x, y)
    if not patch.seen or patch.explored < TRACK_THRESHOLD:
        return []
    hints = []
    for tx, ty in area.cells():
        dx, dy = tx - x, ty - y
        if not 0 < max(abs(dx), abs(dy)) <= TRACK_RADIUS:
            continue
        monster = area.patch(tx, ty)
        if not monster.star or monster.star_dead:
            continue
        ns = "N" if dy < 0 else "S" if dy > 0 else ""
        ew = "W" if dx < 0 else "E" if dx > 0 else ""
        short = ns + ew
        full = {"N": "north", "NE": "northeast", "E": "east",
                "SE": "southeast", "S": "south", "SW": "southwest",
                "W": "west", "NW": "northwest"}[short]
        vines = monster.star == "Flower Overgrowth"
        label = "Vine tracks" if vines else "Tracks"
        message = (f"Large vines trail toward the {full}." if vines
                   else f"Unusual tracks lead toward the {full}.")
        hints.append((label, short, message))
    return hints


class _MinibossCardRow(tui.DetailLine):
    """One row of an inset card, rendered within the parent detail panel."""
    def __init__(self, card_width, edge=None, text="", fg="gray"):
        super().__init__(text, fg)
        self.card_width, self.edge = card_width, edge

    def wrap(self, width):
        return [self]

    def draw(self, panel, row, align="left", col=0, width=None):
        width = panel.iw - col if width is None else width
        w = min(self.card_width, width)
        x = col + (width - w + 1) // 2
        tl, tr, bl, br, hz, vt = tui.BORDERS["round"]
        border = "#75652f"
        if self.edge:
            left, right = (tl, tr) if self.edge == "top" else (bl, br)
            panel.write(row, left + hz * (w - 2) + right, fg=border, col=x)
        else:
            panel.write(row, vt, fg=border, col=x)
            panel.write(row, vt, fg=border, col=x + w - 1)
            panel.write(row, self.text, fg=self.fg,
                        col=x + (w - len(self.text)) // 2)


class MinibossCard(tui.DetailLine):
    """Known miniboss name and Hunt in a centered, bordered inset."""
    def __init__(self, name):
        super().__init__(combat.enemy_label(name), "yellow", value="Hunt")

    def wrap(self, width):
        if width < 6:
            return super().wrap(width)
        w = min(width, max(25, len(self.text) + 4))
        label_rows = tui.wrap(self.text, w - 2)
        return ([_MinibossCardRow(w, edge="top")] +
                [_MinibossCardRow(w, text=line, fg="yellow") for line in label_rows] +
                [_MinibossCardRow(w, text="Hunt"),
                 _MinibossCardRow(w, edge="bottom")])


class ExplorationLine(tui.DetailLine):
    """Exploration heading and percentage above a full-width HUD bar."""
    def __init__(self, explored):
        self.explored = explored
        self.pct = f"{rules.exploration_percent(explored)}%"
        super().__init__(f"Explored: {self.pct}", "gray")

    def wrap(self, width):
        return [self]

    def draw(self, panel, row, align="left", col=0, width=None, track=False):
        width = panel.iw - col if width is None else width
        label = "Exploration"
        panel.write(row, label, fg="gray", col=col)
        # The narrowest HUD has room for the title but not always 100%.
        if track and len(label)+len(self.pct)+1 > width:
            bar_w = width - len(self.pct) - 1
            if bar_w > 0:
                panel.bar(row+1, self.explored * 100, 100, fg="green",
                          show_value=False, col=col, width=bar_w)
            panel.write(row+1, self.pct, fg="gray", col=col+width-len(self.pct))
            return
        panel.write(row, self.pct, fg="gray", col=col+max(0, width-len(self.pct)))
        if track:
            panel.bar(row+1, self.explored * 100, 100, fg="green",
                      show_value=False, col=col, width=width)


class VulnerabilityLine(tui.DetailLine):
    """Day first, night second; blink the current period once per second."""
    def __init__(self, day, night, game):
        self.day, self.night = round(day * 100), round(night * 100)
        self.game = game
        super().__init__("Camp Vulnerability", "gray",
                         value=f"{self.day}% {self.night}%")

    def wrap(self, width):
        return [self]

    def stamp(self, now):
        return self.game.stage() == "Night", int(now * 2) % 2 == 0

    def draw(self, panel, row, align="left", col=0, width=None):
        import time
        self.draw_at(panel, row, col, width, time.monotonic())

    def draw_at(self, panel, row, col, width, now):
        width = panel.iw - col if width is None else width
        day, night = f"{self.day}%", f"{self.night}%"
        gap = 2
        label = self.text
        if len(label) + len(day) + len(night) + gap + 1 > width:
            label, gap = "Camp Vuln.", 1
        if len(label) + len(day) + len(night) + gap + 1 > width:
            label = "Vuln."
        value_width = len(day) + len(night) + gap
        if len(label) + 1 + value_width <= width:
            panel.write(row, label, fg="gray", col=col)
        is_night, lit = self.stamp(now)
        x = col + max(0, width - value_width)
        panel.write(row, day, fg="yellow" if lit and not is_night else "gray", col=x)
        panel.write(row, night, fg="#a8c9ff" if lit and is_night else "gray",
                    col=x+len(day)+gap)


def loot_line(item, n):
    """A report line for loot; coin from humans shows as money."""
    if item == humans.COIN:
        return tui.ReportLine("Coin", "yellow", value=f"+{lotus.money(n)}")
    return tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]), value=f"+{n}")


def describe_patch(game, area, x, y, styled=False, show_explored=True):
    """(summary, details) for a patch. Only known names show rarity.
    Discovery and abundance obey the reveal thresholds until 100%, when
    every resource and enemy is identified without requiring an encounter.
    styled=True returns color-aware lines for the terminal panels."""
    patch = area.patch(x, y)
    if not patch.seen:
        lines = [tui.DetailLine("Not discovered yet.", "gray")]
        return "Unexplored patch", lines if styled else lines[0].text
    if area.civilized:
        lines = [tui.DetailLine("A town. Services come later.", "gray")]
        return area.name, lines if styled else lines[0].text
    if patch.kind == humans.VILLAGE:
        name = humans.VILLAGES.get(area.name, "A village")
        # title, description and subtitle, all centered
        lines = [tui.DetailLine(name, "yellow", True, center=True),
                 tui.DetailLine("A village; its hearth is always lit.", "white", center=True),
                 tui.DetailLine("Camp here any time, no wood needed.", "gray", center=True)]
        return (f"{name} · village",
                lines if styled else f"{name}. A village; its hearth is always lit.")
    rules.regrow(patch, game.clock.now(), game.mods)
    summary = f"{patch.kind.title()} patch"
    spot = (area.name, x, y)
    if game.camp_remaining(spot):
        summary += " · camp"
    explored = patch.explored
    complete = explored >= 1.0

    hidden = "?????"       # found here, but abundance not revealed yet
    lines = []
    if show_explored:
        lines.append(ExplorationLine(explored))
        if game.camp_remaining(spot):
            lines.append(tui.DetailLine("Fire remaining", "yellow", value=game.camp_time(spot)))
    if explored + 1e-9 >= rules.VULNERABILITY_REVEAL:
        ctx = {"area": area.name, "danger": area.rule.danger, "patch": patch.kind,
               "humans": game.humans_unlocked()}
        day = rules.vulnerability(patch, game.mods, dict(ctx, night=False, stage="Day"))
        night = rules.vulnerability(patch, game.mods, dict(ctx, night=True, stage="Night"))
        lines.append(VulnerabilityLine(day, night, game))
    hints = star_tracks(area, x, y)
    if hints:
        lines.append(tui.DetailLine("Tracks:", "yellow", bold=True))
        for _, direction, message in hints:
            lines.append(tui.DetailLine(message, "gray"))
            lines.append(TrackArrow(direction))
    lines.append(tui.DetailLine(""))
    lines.append(tui.DetailLine("Resources", "yellow", bold=True))
    shown = 0
    for item, most in patch.max_resources.items():
        open_ = rules.revealed(rules.resource_stars(most), explored, game.mods)
        if not open_ and item not in patch.known_resources:
            continue
        shown += 1
        known = complete or game.knows_item(item)
        n = rules.resource_stars(patch.resources.get(item, 0))
        value = (stars(n) if n else "depleted") if open_ else hidden
        color = tui.rarity_color(ITEMS[item][1]) if known else "gray"
        lines.append(tui.DetailLine(item if known else "???", color, value=value))
    if not shown:
        lines.append(tui.DetailLine("No resources" if complete else "Nothing found yet", "gray"))

    lines.append(tui.DetailLine(""))
    lines.append(tui.DetailLine("Enemies", "bright_red", bold=True))
    shown = 0
    for enemy, rate in patch.enemies.items():
        n = rules.enemy_stars(rate)
        open_ = rules.revealed(n, explored, game.mods)
        if not open_ and enemy not in patch.known_enemies:
            continue
        shown += 1
        known = complete or enemy in game.met
        rarity = combat.ENEMIES[enemy].get("rarity", "Common")
        color = tui.rarity_color(rarity) if known else "gray"
        lines.append(tui.DetailLine(enemy if known else "???", color,
                                    value=stars(n) if open_ else hidden))
    if patch.star and patch.star_known and not patch.star_dead:
        shown += 1
        lines.append(MinibossCard(patch.star))
    if patch.lotus:
        lines.append(tui.DetailLine("Lotus", "magenta", value="Claimed" if patch.lotus_claimed else "Unclaimed"))
    if not shown:
        lines.append(tui.DetailLine("No enemies" if complete else "Nothing seen yet", "gray"))
    for (ex, ey, side), target in area.exits.items():
        if (ex, ey) == (x, y):
            lines.append(tui.DetailLine(f"Exit {side} to {target}", "cyan"))
    if styled:
        return summary, lines
    return summary, "\n".join(line.text + ("  " + line.value if line.value else "")
                               for line in lines)


def describe_area(game, area):
    """World map Info: everything found in an area so far, without
    amounts: resources, enemies, its village, its Lotus."""
    items, enemies = {}, {}
    unknown_items = unknown_enemies = False
    villages, lotus = [], None
    for x, y in area.cells():
        patch = area.patch(x, y)
        if not patch.seen:
            continue
        explored = patch.explored
        complete = explored >= 1.0
        if patch.kind == humans.VILLAGE:
            name = humans.VILLAGES.get(area.name, "A village")
            if name not in villages:
                villages.append(name)
        if patch.lotus:
            lotus = "Claimed" if patch.lotus_claimed or lotus == "Claimed" else "Unclaimed"
        for item, most in patch.max_resources.items():
            open_ = rules.revealed(rules.resource_stars(most), explored, game.mods)
            if not open_ and item not in patch.known_resources:
                continue
            if complete or game.knows_item(item):
                items[item] = tui.rarity_color(ITEMS[item][1])
            else:
                unknown_items = True
        for enemy, rate in patch.enemies.items():
            open_ = rules.revealed(rules.enemy_stars(rate), explored, game.mods)
            if not open_ and enemy not in patch.known_enemies:
                continue
            if complete or enemy in game.met:
                enemies[enemy] = tui.rarity_color(
                    combat.ENEMIES[enemy].get("rarity", "Common"))
            else:
                unknown_enemies = True
    lines = [tui.DetailLine("Resources", "yellow", bold=True)]
    lines += [tui.DetailLine(n, items[n]) for n in sorted(items)]
    if unknown_items:
        lines.append(tui.DetailLine("???", "gray"))
    if not items and not unknown_items:
        lines.append(tui.DetailLine("Nothing found yet", "gray"))
    lines += [tui.DetailLine(""), tui.DetailLine("Enemies", "bright_red", bold=True)]
    lines += [tui.DetailLine(n, enemies[n]) for n in sorted(enemies)]
    if unknown_enemies:
        lines.append(tui.DetailLine("???", "gray"))
    if not enemies and not unknown_enemies:
        lines.append(tui.DetailLine("None seen yet", "gray"))
    if villages:
        lines += [tui.DetailLine(""), tui.DetailLine("Village", "yellow", bold=True)]
        lines += [tui.DetailLine(v) for v in villages]
    if lotus:
        lines += [tui.DetailLine(""),
                  tui.DetailLine("Lotus", "magenta", value=lotus)]
    return (f"{area.name} · city" if area.civilized else area.name), lines


def new_world(seed=None):
    """Just the world (used by the demo)."""
    return worldmap.World(RULES, start="Lush Expanse", colors=PATCH_COLORS,
                          seed=seed, populate=populate)


# ================================================================ screen

class GameScreen:
    """The main play screen.

        ┌ header ──────────────────┐ ┌ Info ──────┐
        │ Actions │ Party + patch  │ │ summary    │
        │         │                │ │ ────────── │
        │         │                │ │ details    │
    """

    ACT_W = 18          # actions menu width (at the old 132-wide dashboard)
    OLD_MAX_W = 132
    MAX_W = 138         # +5%; the extra width all goes to the actions menu
    MAX_H = 44          # keep the HUD cohesive on very tall terminals

    def __init__(self, scr, game):
        self.scr = scr
        self.game = game
        self._defeat_arrival = None
        game._autosave = self.autosave
        game._bag_overflow = self.bag_overflow
        self.bg = tui.Panel(scr, 0, 0, 1, 1, border="double",
                            border_color="yellow", title="Clest & Pine",
                            layout=lambda c, r: self._cols(c, r)["frame"])
        self.info = tui.InfoPanel(
            scr, 0, 0, 1, 1, title="Info", footer=game.main_quest_info,
            padding=1, center_headings=True,
            layout=lambda c, r: self._cols(c, r)["info"])
        self.header = tui.Panel(
            scr, 0, 0, 1, 1, border=None,
            layout=lambda c, r: self._cols(c, r)["header"],
            on_draw=lambda p: self.draw_header(p))
        # Clest (Seeker) on top, Pine (Keeper) under her, each in a panel
        self.members = []
        for i, (who, color) in enumerate(((game.clest, "yellow"),
                                          (game.pine, "cyan"))):
            self.members.append(tui.Panel(
                scr, 0, 0, 1, 1, title=who.name,
                border="round", border_color=color,
                layout=lambda c, r, i=i: self._member_box(c, r, i),
                on_draw=lambda p, who=who: self.draw_member(p, who)))
        self._camp_frames = None
        self._lotus_frames = {}
        self.patch = tui.Panel(
            scr, 0, 0, 1, 1, border="round",
            border_color="gray",
            layout=lambda c, r: self._cols(c, r)["patch"],
            on_draw=lambda p: self.draw_patch(p))
        self.patch.add_ticker(self.animate_camp)
        self.patch.add_ticker(self.animate_vulnerability)
        self.info.add_ticker(self.animate_info_vulnerability)

    def _member_box(self, c, r, i):
        x, y, w, h = self._cols(c, r)["party"]
        top = (h - 1) // 2
        return (x, y, w, top) if i == 0 else (x, y + top + 1, w, h - top - 1)

    def info_w(self, cols):
        return max(24, min(36, int(min(cols, self.MAX_W) * 0.3)))

    def _cols(self, c, r):
        """A centered, bounded dashboard with consistent one-cell gutters."""
        fw, fh = min(c, self.MAX_W), min(r, self.MAX_H)
        fx, fy = (c - fw) // 2, (r - fh) // 2
        aw = self.ACT_W + fw - min(c, self.OLD_MAX_W)    # the extra width
        iw = self.info_w(min(c, self.OLD_MAX_W))
        info_x = fx + fw - iw - 2
        ax, ay = fx + 2, fy + 3
        mid_x = ax + aw + 1
        mid_w = max(2, info_x - 1 - mid_x)
        party_w = max(1, min(mid_w - 2, max(14, min(28, round(mid_w * 0.42)))))
        return {
            "frame": (fx, fy, fw, fh),
            "info": (info_x, fy + 1, iw, fh - 2),
            "header": (ax, fy + 1, info_x - ax - 1, 2),
            "actions": (ax, ay, aw, fh - 4),
            "map": (mid_x, ay, mid_w, fh - 4),
            "party": (mid_x, ay, party_w, fh - 4),
            "patch": (mid_x + party_w + 1, ay, mid_w - party_w - 1, fh - 4),
            "left": (ax, ay, info_x - ax - 1, fh - 4),
        }

    def action_layout(self, count):
        def layout(c, r):
            x, y, w, h = self._cols(c, r)["actions"]
            return x, y, w, min(h, count + 2)
        return layout

    def popup_layout(self, x, y, w, h):
        """Position a small menu relative to the centered dashboard."""
        def layout(c, r):
            fx, fy, fw, fh = self._cols(c, r)["frame"]
            return fx + min(x, max(1, fw - w - 1)), fy + min(y, max(1, fh - h - 1)), w, h
        return layout

    # ---- drawing
    def draw_header(self, p):
        g, w = self.game, self.game.world
        p.clear_content()
        title = g.city or w.area.name
        p.write(0, title, fg="yellow", bold=True, align="center")
        status = g.time_text()
        if g.bet and not g.bet.get("done"):
            status += "  ·  Bet: " + g.bet_tally()
        p.write(1, status, fg="gray", align="center")

    def draw_member(self, p, who):
        p.clear_content()
        p.bars = []
        width = min(24, p.iw - 2) if p.iw >= 16 else p.iw
        col = max(0, (p.iw - width) // 2)
        if width <= 0:
            return
        tags = self.game.buff_tags(who.name)
        tag_lines = tui.wrap(" · ".join(tags), width) if tags else []
        stats = list(who.stats.items())
        # Keep gauges visible even when a very narrow panel has many buffs.
        tag_budget = max(0, p.ih - 1 - 2 * len(stats))
        if len(tag_lines) > tag_budget:
            tag_lines = tag_lines[:tag_budget]
            if tag_lines:
                tag_lines[-1] = tag_lines[-1][:width - 1] + "…"
        # Keep the role, buffs and gauges together as one block.
        gap = 1 if p.ih >= 1 + len(tag_lines) + 3 * len(stats) else 0
        used = 1 + len(tag_lines) + gap + 2 * len(stats) + gap * max(0, len(stats) - 1)
        row = max(0, (p.ih - used) // 2)
        role = who.role
        if who.role != "Seeker":
            role = f"{who.role} · Lv {who.level}"
            if len(role) > width:
                role = f"{who.role} L{who.level}"
        tui.DetailLine(role, "gray").draw(p, row, "center", col, width)
        row += 1
        for tag in tag_lines:
            tui.DetailLine(tag, "green").draw(p, row, "center", col, width)
            row += 1
        row += gap
        for i, (stat, (now, most)) in enumerate(stats):
            if row + 1 >= p.ih:
                break
            fg = {"HP": "green", "SP": "yellow", "MP": "cyan"}[stat]
            tui.DetailLine(stat, fg, bold=True, value=f"{now}/{most}").draw(
                p, row, col=col, width=width)
            p.bar(row + 1, now, most, fg=fg, show_value=False,
                  col=col, width=width)
            row += 2 + gap

    def camp_frames(self):
        if self._camp_frames is None:
            import pixelart
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "images", "firepit-7.png")
            animation = pixelart.load_animation(path)
            # Half-size sprite: 16 pixels wide, 6 terminal rows.
            frames = []
            for f in animation.frames:
                pixels = [r[::2] for r in f.pixels[::2]]
                frames.append(pixelart.PixelImage(len(pixels[0]), len(pixels), pixels))
            self._camp_frames = tui.load_frames(pixelart.Animation(frames), 1, "color")
        return self._camp_frames

    def camp_height(self, p, available):
        if not self.game.camped or available < 1:
            return 0
        frames = self.camp_frames()
        return 1 + min(len(frames[0]), max(0, available - 1)) if p.iw >= len(frames[0][0]) else 1

    def draw_camp(self, p, now):
        height = self._camp_height
        if not height:
            return False
        green = round(255 * (1 + math.cos(now * math.tau)) / 2)
        color = f"#ff{green:02x}00"
        frames = self.camp_frames()
        index = int(now * 10) % len(frames)
        row = p.ih - height
        for r in range(row, p.ih):
            p.write(r, " " * p.iw)
        p.write(row, f"Camp: {self.game.camp_time()}", fg=color, bold=True, align="center")
        if height > 1:
            p.image(frames[index][-(height - 1):], align="bottom")
        self._camp_stamp = (color, index)
        return True

    def lotus_cells(self, width, available):
        """Use the original Lotus sprite; only compact it if the full
        asset cannot fit in the available terminal cells."""
        import pixelart
        if "native" not in self._lotus_frames:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "images", "city", "lotus.png")
            source = pixelart.load_animation(path).frames[0]
            self._lotus_frames["native"] = tui.load_frames(
                pixelart.Animation([source]), 1, "color")[0]
            pixels = [row[::2] for row in source.pixels[::2]]
            compact = pixelart.PixelImage(len(pixels[0]), len(pixels), pixels)
            self._lotus_frames["compact"] = tui.load_frames(
                pixelart.Animation([compact]), 1, "color")[0]
        for key in ("native", "compact"):
            cells = self._lotus_frames[key]
            if cells and len(cells[0]) <= width and len(cells) <= available:
                return cells
        return []

    def draw_lotus(self, panel, cells):
        if cells:
            panel.image(cells, row=-1, align="bottom")
        text = "Lotus Claimed" if self.game.world.here.lotus_claimed else "Lotus Unclaimed"
        panel.write(panel.ih - 1, text, fg="magenta", bold=True, align="center")

    def animate_camp(self, now):
        if self.game.city or self.game.at_wild_lotus() or not self.game.camped or not getattr(self, "_camp_height", 0):
            return False
        green = round(255 * (1 + math.cos(now * math.tau)) / 2)
        stamp = (f"#ff{green:02x}00", int(now * 10) % len(self.camp_frames()))
        if stamp == getattr(self, "_camp_stamp", None):
            return False
        return self.draw_camp(self.patch, now)

    def animate_vulnerability(self, now):
        placement = getattr(self, "_vulnerability_draw", None)
        if not placement or self.game.city:
            return False
        line, row, col, width = placement
        stamp = line.stamp(now)
        if stamp == getattr(self, "_vulnerability_stamp", None):
            return False
        line.draw_at(self.patch, row, col, width, now)
        self._vulnerability_stamp = stamp
        return True

    def animate_info_vulnerability(self, now):
        details = self.info.details
        if isinstance(details, str):
            return False
        line = next((line for line in details if isinstance(line, VulnerabilityLine)), None)
        if line is None:
            return False
        stamp = (id(line), line.stamp(now))
        if stamp == getattr(self, "_info_vulnerability_stamp", None):
            return False
        self.info.refresh()
        self._info_vulnerability_stamp = stamp
        return True

    def draw_patch(self, p):
        g, w = self.game, self.game.world
        title = g.city or f"{w.here.kind.capitalize()} patch"
        if p.title != title:
            p.set_title(title)
        p.clear_content()
        p.bars = []
        self._vulnerability_draw = None
        self._vulnerability_stamp = None
        if g.city:
            p.text("Streets, stalls and people.", fg="gray", align="center")
            return
        # The label and its dots share a readable, bounded measure rather
        # than being pushed to opposite ends of a very wide card.
        width = min(38, p.iw - 2) if p.iw >= 23 else p.iw
        col = max(0, (p.iw - width) // 2)
        _, details = describe_patch(g, w.area, w.x, w.y,
                                    styled=True, show_explored=False)
        lotus_here = g.at_wild_lotus()
        if lotus_here:
            # The bottom art/label already conveys the exact same status.
            details = [line for line in details if line.text != "Lotus"]
        rows = [part for line in details for part in line.wrap(width)]
        if rows and isinstance(rows[0], VulnerabilityLine):
            rows.insert(0, tui.DetailLine(""))
        # A compact HUD must fit the entire miniboss card. Give up optional
        # whitespace before clipping the Hunt label or its lower border.
        if any(isinstance(part, _MinibossCardRow) for part in rows):
            excess = max(0, len(rows) + (2 if not w.area.civilized else 0) - p.ih)
            compact = []
            for part in rows:
                if excess and type(part) is tui.DetailLine and not part.text and not part.value:
                    excess -= 1
                else:
                    compact.append(part)
            rows = compact
        # Top-align the content so new discoveries do not move the headings.
        # Add breathing room only when it won't hide an enemy or exit.
        available = p.ih - len(rows) - (2 if not w.area.civilized else 0)
        self._camp_height = 0 if lotus_here else self.camp_height(p, available)
        lotus_cells = self.lotus_cells(p.iw, max(0, available - 1)) if lotus_here else []
        lotus_height = len(lotus_cells) + 1 if lotus_here else 0
        limit = p.ih - self._camp_height - lotus_height
        row = 1 if len(rows) + 3 < limit else 0
        if not w.area.civilized:
            ExplorationLine(w.here.explored).draw(p, row, col=col, width=width, track=True)
            row += 2
        for i, part in enumerate(rows):
            if part.text.startswith("Exit ") and row + len(rows) - i < limit:
                row += 1
            if row >= limit:
                break
            if part.bold and width >= len(part.text) + 6:
                # Subtle rules define distinct sections without new boxes.
                gap = (width - len(part.text) - 2) // 2
                p.write(row, "─" * gap, fg="#555555", col=col)
                p.write(row, "─" * (width - gap - len(part.text) - 2),
                        fg="#555555", col=col + gap + len(part.text) + 2)
            if isinstance(part, VulnerabilityLine):
                import time
                now = time.monotonic()
                part.draw_at(p, row, col, width, now)
                self._vulnerability_draw = (part, row, col, width)
                self._vulnerability_stamp = part.stamp(now)
            else:
                part.draw(p, row, "center" if part.bold or part.center else "left", col, width)
            row += 1

        if lotus_here:
            self.draw_lotus(p, lotus_cells)
        elif self._camp_height:
            import time
            self.draw_camp(p, time.monotonic())

    def refresh(self):
        with self.scr.lock:
            self.draw_header(self.header)
            for panel, who in zip(self.members,
                                  (self.game.clest, self.game.pine)):
                self.draw_member(panel, who)
            self.draw_patch(self.patch)
            self.info.refresh()
            self.scr.render()

    @staticmethod
    def center_in_frame(frame, w, h):
        """Center a popup on the outer frame, not its inner columns."""
        x, y, width, height = frame
        return x + (width - w) // 2, y + (height - h) // 2

    def place_center(self, cols, rows, w, h):
        return self.center_in_frame(self._cols(cols, rows)["frame"], w, h)

    # ---- menus
    def allowed(self, action):
        """Quests can switch actions off for a while (action.allowed)."""
        opening = self.game.quests["opening"]
        if (opening.state == "active" and action in ("forage", "forage.material")
                and (opening.step == 4 or (opening.step == 1 and
                     self.game.bag.count("Wood") < CAMP_WOOD))):
            # A timed camp can burn out during the first hunt. Let the
            # player replenish firewood before the mandatory cooking step.
            return True
        return self.game.mods.apply("action.allowed", True,
                                    {"action": action})

    def explored_out(self, opt):
        """Explore greys out once the patch is 100% explored."""
        if opt.enabled and self.game.world.here.explored >= 1.0:
            opt.enabled = False
            opt.details = "Fully explored. Forage or Hunt here instead."
        return opt

    def gate(self, opt, action):
        if not self.allowed(action):
            opt.enabled = False
            now = [q.now for q in self.game.quests.active() if q.now]
            opt.details = "Not now." + (f"\n{now[0]}" if now else "")
        return opt

    def menu_options(self):
        g = self.game
        gate = self.gate
        common = [
            tui.Separator(),
            gate(tui.Option("Map", self.look_map,
                            desc="Look over discovered patches.",
                            details="Move the cursor over any patch you've "
                                    "seen to read what you know about it."),
                 "map"),
            gate(tui.Option("Inventory", self.inventory, desc="Check the bag.",
                            details="Tabs by item class. Names are colored "
                                    "by rarity."), "inventory"),
            gate(tui.Option("Status", self.status, desc="Clest and Pine.",
                            details="Stats and equipment."), "status"),
            tui.Option("Journal", self.journal,
                       desc="Quests and conversations.",
                       details="Quests you've started, and every "
                               "conversation so far to read again."),
            tui.Separator(),
            tui.Option("Help", self.help_screen, desc="Search the features you have discovered."),
            tui.Option("Audio", self.audio_settings,
                       desc="Adjust music, sound effects, and ambience."),
        ]
        if g.city:                      # the city map is the screen (run)
            return common[2:]
        if g.world.area.civilized:
            return [
                tui.Option("Travel", self.travel, desc="Open the full map.",
                           details="Pick a neighboring patch or an exit."),
                tui.Option("City services", enabled=False,
                           desc="Shops, inn, lotus upgrades.",
                           details="Coming later."),
            ] + common
        camp = tui.Option(
            "Camp" if g.camped else "Build Camp", self.camp,
            desc="Cook, craft and rest by the village hearth." if g.at_village()
            else "Cook, craft and rest." if g.camped
            else f"Set up camp here.",
            details=f"Fire remaining: {g.camp_time()}." if g.camped else
            f"Costs {CAMP_WOOD} wood. You have {g.bag.count('Wood')}.\n"
            "The fire lasts 12 hours.")
        return [
            self.explored_out(gate(tui.Option("Explore", self.explore,
                            desc="Search the patch.",
                            details=self.explore_details()), "explore")),
            gate(tui.Option("Forage", self.forage,
                            desc="Look for a kind of thing.",
                            details="Pick a class of items. Only those turn "
                                    "up, but much more often. Takes as long "
                                    "as exploring."), "forage"),
            gate(tui.Option("Hunt", self.hunt, desc="Pick something to hunt.",
                            details="Only creatures you've identified show "
                                    "up. Otherwise: ???"), "hunt"),
            gate(tui.Option("Travel", self.travel, desc="Open the full map.",
                            details=f"Pick a neighboring patch or an exit.\n"
                                    f"Takes {COST['travel']} min per patch."),
                 "travel"),
            (tui.Option("Lotus" if g.world.here.lotus_claimed else "Claim Lotus",
                        self.wild_lotus, enabled=g.wild_lotus_allowed(),
                        desc=("Follow the Lotus location in your current quest." if not g.wild_lotus_allowed()
                              else "Enter the Lotus." if g.world.here.lotus_claimed else "Claim this Lotus for free."))
             if g.at_wild_lotus() else gate(camp, "camp")),
        ] + common

    def help_screen(self):
        import help_screen
        help_screen.run(self.scr, self.game)

    def audio_settings(self):
        import saving
        import sound

        scr = self.scr
        channels = (("music", "Music"), ("sfx", "Sound effects"),
                    ("ambience", "Ambience"))
        initial = sound.volumes()
        selected = 0

        def layout(cols, rows):
            w, h = min(40, cols), min(8, rows)
            return (*self.place_center(cols, rows, w, h), w, h)

        def draw(panel):
            panel.clear_content()
            levels = sound.volumes()
            for row, (channel, label) in enumerate(channels, 1):
                color = "yellow" if row == selected + 1 else None
                percent = round(levels[channel] * 100)
                panel.write(row, f"{'›' if color else ' '} {label}", fg=color)
                panel.write(row, f"{percent:>3}%", align="right", fg=color)
                width = max(0, panel.iw - 22)
                filled = round(width * percent / 100)
                panel.write(row, "━" * filled + "─" * (width - filled),
                            col=17, fg=color or "gray")
            panel.write(5, "↑/↓ Select  ←/→ Adjust  Esc Close",
                        align="center", fg="gray")

        with scr.lock:
            panel = tui.Panel(scr, 0, 0, 40, 8, title="Audio", border="round",
                              border_color="yellow", layout=layout, on_draw=draw)
        try:
            while True:
                with scr.lock:
                    draw(panel)
                    scr.render()
                key = tui.read_key().lower()
                if key in ("enter", "esc", "q"):
                    break
                if key in ("up", "down", "w", "s", "tab"):
                    step = -1 if key in ("up", "w") else 1
                    selected = (selected + step) % len(channels)
                elif key in ("left", "right", "a", "d"):
                    channel = channels[selected][0]
                    step = -5 if key in ("left", "a") else 5
                    percent = round(sound.volumes()[channel] * 100)
                    sound.set_volume(**{channel: (percent + step) / 100})
                    if channel == "sfx":
                        tui.sfx("move")
        finally:
            with scr.lock:
                panel.close()
        levels = sound.volumes()
        if levels != initial:
            try:
                saving.save_audio(levels)
            except OSError:
                tui.toast(scr, "Couldn't save audio settings.", border_color="yellow")

    def explore_details(self):
        p = self.game.world.here
        e = rules.EXPLORE
        base = min(e["max_time"], e["first_time"] + e["time_step"] * p.explores)
        return (f"Finds about {round(e['coverage'] * 100)}% of what's left "
                f"(at least {round(e['min_gain'] * 100)}%).\n"
                f"About {base} min this time. The longer it takes, the more "
                f"chances something finds you.")

    def run(self):
        last = 0
        if not self.game.started:            # a fresh game opens the story
            self.game.started = True
            self.refresh()
            self.start_quest(story.FIRST_QUEST)
        # Existing saves may predate a newly appended quest.
        if not self.game.quests.active():
            for q in self.game.quests.done():
                if q.next and self.game.quests[q.next].state == "locked":
                    self.start_quest(q.next)
                    break
        while True:
            self.refresh()
            if not self._defeat_arrival:
                self.check_quests()
            self.autosave()
            if self.game.city:               # the city map is the screen
                if self.walk_city():
                    return
                continue
            opts = self.menu_options()
            for o in opts:                   # story checks after any action
                if getattr(o, "fn", None):
                    o.fn = self._then_check(o.fn)
            menu = tui.Menu(self.scr, 2, 3, self.ACT_W, len(opts) + 2, opts,
                            title="Actions", border="round", border_color="yellow",
                            fade=True,
                            desc_panel=self.info, escape_returns=-1,
                            layout=self.action_layout(len(opts)))
            self.menu = menu
            menu.handle_key = lambda k, menu=menu: self.hotkey(k, menu)
            # stay on the same option after the menu is rebuilt
            if last < len(opts) and opts[last].selectable:
                menu.index = last
            result = menu.run()
            last = menu.index
            if result == REBUILD:
                continue
            if result == -1:
                if tui.confirm(self.scr, "Quit the game?"):
                    self.autosave()
                    return

    def autosave(self):
        """Save the run (after every action). A failure shows once, and
        never stops the game."""
        try:
            import saving
            saving.save(self.game)
            self._save_failed = False
        except Exception as e:
            if not getattr(self, "_save_failed", False):
                self._save_failed = True
                tui.sfx("error")
                tui.toast(self.scr, f"Couldn't save: {e}",
                          border_color="red")

    def time_lines(self, minutes, stage_before):
        """Compact time summary for any completed or interrupted action."""
        g = self.game
        mins = int(round(minutes))
        duration = f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins} min"
        out = [tui.ReportLine("Time spent", "gray", value=duration),
               tui.ReportLine("Now", "gray", value=f"Day {int(g.clock.now()) // 86400 + 1}, {g.clock_text()}")]
        if g.stage() != stage_before:
            out.append(tui.ReportLine("Time of day", "gray", value=g.stage()))
        return out

    def timed(self, word, minutes, seconds=1.0, start=0, stop=None,
              report=None, then=None, place=None):
        """Wait bar for an action that takes game time: minutes count up
        while it fills. start/stop (minutes) show just one piece of a
        longer action, e.g. up to an encounter.
        report: a list of lines (can be empty) to show a report after it:
        how long it took, those lines, and what time it is now.
        then: optional fn() run after the bar, before the report (e.g. the
        actual move, so the map has already changed under the report)."""
        g = self.game
        stage_before = g.stage()
        stop = minutes if stop is None else stop
        g.spend(stop - start)
        # no "done" moment at the end: whatever comes next (the report,
        # or a battle when something interrupts) shows up right away
        tui.wait(self.scr, word, seconds=seconds, slots=3,
                 start=start / minutes, until=stop / minutes,
                 status=lambda k: f"+{round(minutes * k)} min", hold=0,
                 place=place or self.place_center)
        if then:
            then()
        g.save_now()
        self.refresh()                 # header shows the new time
        if report is not None:
            lines = tui.report_groups(
                ("Result", report),
                ("Recovery", g.heal_lines()),
                ("Time", self.time_lines(stop - start, stage_before)))
            tui.report(self.scr, lines, title=word.title(),
                       place=place or self.place_center)
            self.refresh()

    # ---- wilds actions
    def activity(self, word, kind="explore", target=None):
        """Explore, forage or hunt. All three take explore-length time,
        roll encounters along the way and can be cut short.
            explore: full exploration gain, finds uncommon+ items
            forage:  a third of the gain, finds only `target` class, x3
            hunt:    a third of the gain, only `target` enemy, x3 rate
        """
        g = self.game
        area, px, py = g.world.area, g.world.x, g.world.y
        patch = g.world.here
        rules.regrow(patch, g.clock.now(), g.mods)
        stage_before = g.stage()
        ctx = g.context()
        ctx["activity"] = kind
        ctx["quest"] = bool(g.quests.active())   # quest foraging is calmer (rules.ENCOUNTER)
        ctx["target"] = target
        ctx["enemies"] = list(patch.enemies)
        if kind == "hunt" and target == patch.star:
            if not g.can_hunt_star(patch):
                tui.notify(self.scr, "Learn <Ward> before hunting the Flower Overgrowth.")
                return
            outcome, drops = self.fight(target)
            if outcome == "lose":
                return REBUILD
            title, color, lines = self.battle_lines(target, outcome, drops)
            tui.report(self.scr, lines, title=title, border_color=color, place=self.place_center)
            return REBUILD if outcome == "lose" else None
        total = rules.explore_time(patch, g.mods, g.rng, ctx)
        if kind == "explore":
            gain = rules.explore_gain(patch, g.mods, g.rng, ctx)
            hits = rules.encounter_points(patch, total, g.mods, g.rng, ctx)
        else:
            gain = rules.side_gain(patch, g.mods, g.rng, ctx)
            if kind == "hunt" and target != "???":
                focus = g.mods.apply("focus.encounter",
                                     rules.FOCUS["encounter"], ctx)
                hits = rules.encounter_points(patch, total, g.mods, g.rng,
                                              ctx, only={target}, focus=focus)
            else:
                hits = rules.encounter_points(patch, total, g.mods, g.rng, ctx)
        seconds = 0.8 + total / 120          # longer activities look longer

        found = {}
        left_behind = {}
        spotted = set()
        met, outcomes = [], []
        done_at = 0
        for hit, enemy in hits + [(total, None)]:
            self.timed(word, total, seconds, start=done_at, stop=hit)
            spent = hit - done_at
            if kind == "explore":
                seen = set()
                got = rules.explore_finds(patch, spent,
                                          lambda i: ITEMS[i][1],
                                          g.mods, g.rng, ctx, noticed=seen)
                patch.known_resources |= seen     # commons: listed, not taken
                g.noticed |= seen                 # ...and now you know its name
                spotted |= seen
            elif kind == "forage":
                got = rules.forage_finds(patch, spent, lambda i: ITEMS[i][0],
                                         target, g.mods, g.rng, ctx)
            else:
                got = {}
            for item, n in got.items():
                received = g.acquire(item, n, source="found")
                if received:
                    found[item] = found.get(item, 0) + received
                if received < n:
                    left_behind[item] = left_behind.get(item, 0) + n - received
                patch.known_resources.add(item)
                g.noticed.add(item)
            done_at = hit
            if enemy is None:
                break
            patch.known_enemies.add(enemy)
            g.met.add(enemy)
            if enemy not in g.world.area.known_enemies:
                g.world.area.known_enemies.append(enemy)
            met.append(enemy)
            tui.sfx("encounter")           # something jumps out
            g.event("encounter", enemy=enemy)
            outcome, drops = self.fight(enemy)
            outcomes.append((outcome, drops))
            if outcome == "lose" or kind == "hunt":
                break
            # battle report and the "keep going?" question in one panel
            title, color, lines = self.battle_lines(enemy, outcome, drops)
            keep_going = tui.report_choice(
                self.scr, lines, f"Keep {word}? ({total - hit} min left)",
                yes="Continue", no="Return", title=title,
                border_color=color, timer_fg=color, place=self.place_center)
            if not keep_going:
                break

        share = done_at / total               # partial progress if cut short
        previous_tracks = set(star_tracks(area, px, py))
        patch.explored = min(1.0, patch.explored + gain * share)
        new_tracks = [hint for hint in star_tracks(area, px, py)
                      if hint not in previous_tracks]
        new_star = g.discover_star(patch) if kind in ("explore", "hunt") or patch.explored >= 1 else None
        if kind == "explore":
            patch.explores += 1
        if outcomes and outcomes[-1][0] == "lose":
            g.save_now()
            return REBUILD
        pct = round(gain * share * 100)
        mapped = [tui.ReportLine("Mapped", "green" if pct else "gray",
                                 value=f"+{pct}%")]
        gained = [tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]),
                                 value=f"+{n}") for item, n in found.items()]
        for item, n in left_behind.items():
            gained.append(tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]),
                                         value=f"x{n} left behind"))
        if kind == "forage" and not found and not left_behind:
            gained.append(f"No {target.lower()} found.")
        discoveries = [tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]))
                       for item in sorted(spotted - set(found))]
        track_lines = []
        for _, direction, message in new_tracks:
            track_lines.append(tui.ReportLine(message))
            arrow = tui.ReportLine("")
            arrow.detail = TrackArrow(direction)
            track_lines.append(arrow)
        if new_star:
            discoveries.append(tui.ReportLine(combat.enemy_label(new_star), "yellow"))
        encounters = []
        loot = {}
        for enemy, (outcome, drops) in zip(met, outcomes):
            result, color, _ = self.battle_lines(enemy, outcome, drops)
            encounters.append(tui.ReportLine(combat.enemy_label(enemy), color, value=result))
            for item, n in drops.items():
                loot[item] = loot.get(item, 0) + n
        if kind == "hunt" and not met:
            encounters.append(f"No sign of {'anything' if target == '???' else target}.")
        loot_lines = [loot_line(item, n) for item, n in loot.items()]
        if any(outcome == "win" for outcome, _ in outcomes) and not loot_lines:
            loot_lines.append("No loot collected.")
        lines = tui.report_groups(
            ("Exploration", mapped), ("Gathered", gained),
            ("Spotted", discoveries), ("Tracks:", track_lines), ("Encounters", encounters),
            ("Loot", loot_lines), ("Recovery", g.heal_lines()),
            ("Time", self.time_lines(done_at, stage_before)))
        title, color = word.title(), "green"
        if kind == "hunt" and outcomes:
            # a hunt's report is titled by how the fight went
            title, color, _ = self.battle_lines(met[-1], *outcomes[-1])
        tui.report(self.scr, lines, title=title, border_color=color,
                   timer_fg=color, place=self.place_center)
        self.refresh()
        if g.city:
            return REBUILD

    @staticmethod
    def battle_lines(enemy, outcome, drops, minutes=None):
        """(title, color, lines) describing one fight."""
        enemy = combat.enemy_label(enemy)
        if outcome == "win":
            got = [loot_line(item, n) for item, n in drops.items()]
            return "Victory", "green", tui.report_groups(
                ("Encounter", [tui.ReportLine(enemy, "green", value="Defeated")]),
                ("Loot", got or ["No loot collected."]))
        if outcome == "run":
            return "Escaped", "yellow", [f"Ran from a {enemy}"]
        lines = ["You were defeated.", tui.ReportLine("Defeated by", "gray", value=enemy)]
        if minutes is not None:
            days, remainder = divmod(minutes, 1440)
            hours, mins = divmod(remainder, 60)
            lines.append(tui.ReportLine("Time passed", "gray",
                                        value=f"{days}d {hours}h {mins:02d}m"))
        return "Defeat", "red", lines

    def defeat_narration(self, fallen, survivors, destination):
        """Show only the fixed, unskippable line on a completely black screen."""
        if survivors:
            text = (f"{survivors[0]} drags {fallen[0]}'s unconscious body away "
                    f"and they flee back to {destination}.")
        else:
            text = f"Clest and Pine are carried back to {destination}."
        scr = self.scr
        shown = 0

        def draw(p):
            p.clear_content()
            lines = tui.wrap(text, max(1, min(70, p.iw - 4)))
            remaining = shown
            for row, line in enumerate(lines, max(0, (p.ih - len(lines)) // 2)):
                n = max(0, min(len(line), remaining))
                p.write(row, line[:n], col=(p.iw - len(line)) // 2,
                        fg="white")
                remaining -= len(line) + 1

        blackout = tui.Panel(scr, 0, 0, 1, 1, border=None, bg="black",
                             layout=lambda c, r: (0, 0, c, r), on_draw=draw)
        scr.render()
        time.sleep(0.65)
        for shown in range(1, len(text) + 1):
            with scr.lock:
                draw(blackout)
                scr.render()
            time.sleep(0.045)
        time.sleep(1.0)
        with scr.lock:
            scr.brightness = 0.0
            blackout.close()
            scr.render()
        tui._flush_input()

    def defeat_arrival(self):
        """Build the Inn completely in black, then fade before the report."""
        pending = self._defeat_arrival
        if pending is None:
            return
        enemy, minutes = pending
        def ready():
            self.scr.fade_from_black()
            tui._flush_input()
            title, color, lines = self.battle_lines(enemy, "lose", {}, minutes)
            tui.report(self.scr, lines, title=title, border_color=color,
                       timer_fg=color)
        self._defeat_arrival = None
        city.shop_screen(self.scr, self.game, "inn", on_ready=ready)

    def fight(self, enemy_name, can_run=True, ambush=None, opening=None,
              levels=None):
        """Run a battle in place of the party/patch panels.
        Humans (humans.py) always open with a warning and an ambush roll;
        ambush=True forces their free hit, False gives none. opening: an
        extra first line for the battle log (story and side quests).
        levels: (lo, hi) to fight at instead of the area's band."""
        g = self.game
        area = g.world.area.name
        human = humans.is_human(enemy_name)
        if levels is None:
            levels = humans.levels_for(area, AREA_LEVELS) if human \
                else AREA_LEVELS.get(area)
        enemy = combat.make_enemy(enemy_name, g.rng, levels)
        # hide everything except the frame, header and info panel
        # (that includes any open Hunt/Forage menus underneath)
        keep = {self.bg, self.header, self.info}
        hidden = [l for l in self.scr.layers if l not in keep and l.visible]
        for p in hidden:
            p.visible = False
        self.scr.invalidate()              # clear the old screen entirely
        battle = combat.Battle(g, enemy, can_run=can_run)
        if human:
            battle.opening, battle.opening_lines = humans.opening(
                g, enemy_name, ambush, opening)
        elif opening:
            battle.opening_lines = [opening]
        screen = combat.BattleScreen(self.scr, self, battle)
        result = screen.run()
        if result == "lose":
            fallen = [f.name for f in (g.clest, g.pine) if not f.alive]
            survivors = [f.name for f in (g.clest, g.pine) if f.alive]
            self.defeat_narration(fallen, survivors, g.last_city)
        screen.close()
        for p in hidden:
            p.visible = True
        self.scr.invalidate()
        self.refresh()
        drops = {}
        if result == "win":
            drops = battle.roll_drops()
            g.register_victory(enemy_name, drops)
        elif result == "lose":
            minutes = g.recover_defeat()
            self._defeat_arrival = (enemy_name, minutes)
        g.save_now()
        self.refresh()
        return result, drops            # the activity's report shows these

    def interrupted_fight(self, enemy, can_run=True):
        """Record ordinary monsters encountered during rest or travel."""
        g = self.game
        patch = g.world.here
        patch.known_enemies.add(enemy)
        g.met.add(enemy)
        if enemy not in g.world.area.known_enemies:
            g.world.area.known_enemies.append(enemy)
        tui.sfx("encounter")
        g.event("encounter", enemy=enemy)
        return self.fight(enemy, can_run=can_run)

    def explore(self):
        patch = self.game.world.here
        if patch.explored >= 1.0 and not any(
                n for i, n in patch.resources.items()
                if ITEMS[i][1].lower() in rules.FIND["rarities"]):
            tui.notify(self.scr, "There's nothing left to find here.")
            return
        return self.activity("exploring", "explore")

    def forage(self):
        findable = {i for c in PATCH_CONTENT.values()
                    for i in c.get("resources", {})}
        classes = sorted({ITEMS[i][0] for i in findable})

        def go(kind):
            def run():
                self.activity("foraging", "forage", kind)
                return -1
            return run

        mult = rules.FOCUS["find"]
        opts = [self.gate(tui.Option(
                    k, go(k), desc=f"Look for {k.lower()}.",
                    details=f"Only {k.lower()} items turn up, "
                            f"{mult:g}x as often. Explores a third "
                            f"as much as Explore."),
                    f"forage.{k.lower()}")       # quests can lock a class
                for k in classes]
        tui.Menu(self.scr, 6, 6, 18, len(opts) + 3, title="Forage",
                 layout=self.popup_layout(6, 6, 18, len(opts) + 3),
                 border_color="green", desc_panel=self.info,
                 options=opts + [tui.Option("Back", lambda: -1,
                                            desc="Never mind.")]).run()
        if self.game.city:
            return REBUILD

    def hunt(self):
        g = self.game
        patch = g.world.here
        names = []
        unidentified = False
        for enemy, rate in patch.enemies.items():
            if humans.is_human(enemy):          # they find you, not the
                continue                        # other way round
            listed = enemy in patch.known_enemies or rules.revealed(
                rules.enemy_stars(rate), patch.explored, g.mods)
            if not listed:
                continue
            if patch.explored >= 1.0 or enemy in g.met:
                names.append(enemy)
            else:
                unidentified = True
        if patch.star and patch.star_known and not patch.star_dead:
            names.insert(0, patch.star)
        if not names and patch.explored >= 1.0:
            tui.notify(self.scr, "There are no enemies here.")
            return
        if unidentified or not names:
            names.append("???")
        mult = rules.FOCUS["encounter"]

        def pick(name):
            def run():
                self.activity("hunting", "hunt", name)
                return -1
            return run

        hunt_w = max(20, max(len(combat.enemy_label(n)) for n in names) + 5)
        tui.Menu(self.scr, 6, 7, hunt_w, len(names) + 3, title="Hunt",
                 layout=self.popup_layout(6, 7, hunt_w, len(names) + 3),
                 border_color="red", desc_panel=self.info,
                 options=[tui.Option(
                     combat.enemy_label(n), pick(n),
                     enabled=(n != patch.star or bool(g.can_hunt_star(patch))),
                     fg="yellow" if n == patch.star else None,
                     desc="Something lives here..." if n == "???"
                     else f"Hunt {n}.",
                     details=("Learn <Ward> before hunting the Flower Overgrowth."
                              if n == patch.star and not g.can_hunt_star(patch)
                              else "Hunt this miniboss directly." if n == patch.star
                              else "Look for whatever's around." if n == "???"
                              else f"{mult:g}x as likely to find it; other creatures "
                                   f"are ignored. Explores a third as much."))
                     for n in names] +
                 [tui.Option("Back", lambda: -1, desc="Never mind.")]).run()
        if g.city:
            return REBUILD

    def travel(self):
        g = self.game

        def on_travel(panel, kind, value):
            # quests can rule out destinations (travel.allowed): those can
            # still be picked on the map, enter just refuses
            to = (g.world.area.name, *value) if kind == "patch" else value
            if not g.lotus_travel_allowed(to):
                tui.sfx("error")
                tui.toast(self.scr, "Finish the current quest before traveling farther.",
                          title="Travel", border_color="yellow", seconds=1.5, blink=0)
                return
            if not g.mods.apply("travel.allowed", True,
                                {"to": to, "pond": getattr(g, "pond", None)}):
                tui.sfx("error")
                return
            def arrive():
                if kind == "patch":
                    g.world.move(panel.pick)
                elif value in CITIES:
                    g.enter_city(value)
                    panel.done = True
                else:
                    g.world.change_area(value)
                with self.scr.lock:
                    panel.pick = None
                    panel._fit()
                    panel.draw_map()

            minutes = COST["travel"]
            hit = rules.travel_ambush(g.world.here, minutes, g.mods, g.rng,
                                      g.context())
            start = 0
            if hit:
                start, enemy = hit
                self.timed("traveling", minutes, 0.4, stop=start)
                outcome, drops = self.interrupted_fight(enemy)
                title, color, lines = self.battle_lines(enemy, outcome, drops)
                if outcome == "lose":
                    panel.done = True
                    return
                # no "continue?" prompt: show the result, then keep going
                tui.report(self.scr, lines, title=title, border_color=color,
                           place=self.place_center)
            # Arrival is silent; only an interruption gets a report.
            self.timed("traveling", minutes, 0.4, start=start, then=arrive)
            g.heal_lines()  # don't carry this journey's recovery into another action
            if self.check_quests():          # the story caught up: close the
                panel.done = True            # map so the talk can be seen

        self.run_map(self._marked(worldmap.MapPanel(
            self.scr, g.world, on_travel=on_travel, info=self.info,
            bounds=lambda c, r: self._cols(c, r)["map"],
            describe=lambda area, x, y: describe_patch(g, area, x, y,
                                                       styled=True))))
        return REBUILD

    def _marked(self, panel):
        """Test build: show where side quests are on a map (a dot on the
        patch, a tint on the exit toward an area with one)."""
        from testcontent import sidequests
        g = self.game
        panel.painter.mark_source = lambda area: sidequests.map_marks(g, area)
        return panel

    def walk_city(self):
        """The city map is the city's screen. The Lotus opens the real
        Lotus screen; the gate leaves the city (the walk there already took
        the time). Inventory, Status and Journal are in the Actions panel
        off the map's left edge. Returns True to quit the game."""
        g = self.game
        here = g.city
        left = []
        quit_ = []

        def progress():
            moved = self.check_quests()
            self.autosave()
            return bool(moved)

        def visit(key):
            g.city_visits[key] = g.city_visits.get(key, 0) + 1
            moved = progress()
            q = g.quests["silver_worth"]
            if (key == "trader" and q.state == "active" and q.step == 1
                    and not getattr(g, "pearl_trade_greeted", False)):
                g.pearl_trade_greeted = True
                q.convo.add(story.PEARL_TRADE)
                self.play_convo(q.title, q.convo)
                g.save_now()
            return moved and not (key == "guild" and g.quests["honest_living"].state == "active" and g.quests["honest_living"].step == 1)

        def lotus_place(scr, game, key):
            why = lotus.blocked(game)
            if not lotus.active(game) and why:
                tui.sfx("error")
                tui.report(scr, [why], title="Lotus", border_color="yellow")
                return
            tui.sfx("open")
            lotus.enter(scr, game, cook=self.cook, on_progress=progress,
                        craft=self.craft)

        def guild_place(scr, game, key):
            q = game.quests["honest_living"]
            if q.state == "active" and q.step == 1:
                opts = [tui.Option(f"{combat.enemy_label('Flower Overgrowth')} - 3 silver", lambda: -1,
                                  desc="Retrieve a Ley Vine. Reward: 3 silver.")]
                if tui.Menu(scr, 4, 4, 40, 4, opts+[tui.Option("Back",lambda: -2)],
                            title="Quest Board", border_color="yellow", escape_returns=-2, desc_panel=None).run() == -1:
                    game.accept_commission()
                    progress()
            elif q.state == "active" and q.step == 8 and game.bag.count("Ley Vine"):
                if tui.confirm(scr, "Deliver Ley Vine for 3 silver?"):
                    game.deliver_vine()
                    progress()
            else:
                tui.report(scr, ["No available commissions."], title="Guild Hall")

        def silver(game):
            "F7: +1 silver"
            game.copper += lotus.SILVER
            tui.sfx("coin")

        def skip(game):
            "F8: finish the quest"
            self.skip_quest()

        def gift(game):
            "F9: a random Uncommon item"
            self.give_uncommon()

        def actions():
            opts = self.menu_options()
            return opts + [tui.Option(
                "Quit", lambda: quit_.append(1) if tui.confirm(
                    self.scr, "Quit the game?") else None,
                desc="Leave the game.")]

        city.run(self.scr, g, on_leave=lambda: left.append(1),
                 places={"lotus": lotus_place, "guild": guild_place}, actions=actions,
                 hotkeys={"f7": silver, "f8": skip, "f9": gift},
                 stop=lambda: bool(quit_) or g.city != here, on_visit=visit,
                 on_progress=progress,
                 on_arrival=self.defeat_arrival if self._defeat_arrival else None)
        if left:
            g.city = None
            g.city_pos = None                  # next time: at the gate
            tui.toast(self.scr, f"Back out in {g.world.area.name}.",
                      border_color="green")
        self.refresh()
        return bool(quit_)

    def lotus_option(self):
        """The city's Lotus: greyed out until the rent can be paid (or a
        rental is already running)."""
        g = self.game
        desc, details = CITIES[g.city]["Lotus"]
        why = lotus.blocked(g)
        if lotus.active(g):
            details = (f"Rented. {lotus.left_text(g)}{'' if lotus.expiry_paused(g) else ' left'}.\n"
                       "Step back in any time until it ends.")
        elif why:
            details = why
        return self.gate(tui.Option("Lotus", self.visit_lotus, desc=desc,
                                    details=details, enabled=why is None),
                         "lotus")

    def wild_lotus(self):
        g = self.game
        if not g.wild_lotus_allowed():
            tui.notify(self.scr, "Follow the Lotus location in your current quest.")
            return
        if not g.world.here.lotus_claimed:
            if g.world.here.lotus_inhabitant:
                if not tui.confirm(self.scr, "Hunt the Lotus inhabitant?"):
                    return
                inhabitant = g.world.here.lotus_inhabitant
                outcome,_ = self.fight(inhabitant)
                if outcome == "lose":
                    return REBUILD
                if outcome != "win":
                    title, color, lines = self.battle_lines(inhabitant, outcome, {})
                    tui.report(self.scr, lines, title=title, border_color=color, place=self.place_center)
                    return REBUILD if outcome == "lose" else None
                g.world.here.lotus_inhabitant = None
            if g.claim_lotus():
                self.check_quests()
                self.autosave()
            return REBUILD
        lotus.run(self.scr, g, cook=self.cook, on_progress=self.check_quests, wild=True,
                  craft=self.craft)
        self.refresh()
        return REBUILD

    def visit_lotus(self):
        """Pay if needed, then go inside. Cooking there is the camp's
        cooking screen."""
        lotus.enter(self.scr, self.game, cook=self.cook,
                    on_progress=self.check_quests)
        self.refresh()
        return REBUILD

    def leave_city(self):
        g = self.game
        self.timed("leaving", COST["travel"], 0.8,
                   then=lambda: setattr(g, "city", None))
        g.heal_lines()
        return REBUILD

    # ---- story
    def play_convo(self, title, convo):
        """Show a conversation: plays out the first time, a scrollable log
        after that. Remembered for the journal's convo list.
        Full height, 75% of the width, centered, everything else blacked
        out; the speakers' pictures sit at the bottom corners."""
        import icons
        self.game.quests.heard(title, convo)
        cols, rows = self.scr.size()
        black = tui.Panel(self.scr, 0, 0, cols, rows, border=None,
                          bg="black", layout=lambda c, r: (0, 0, c, r))

        def box(c, r):
            w = max(30, round(c * 0.75))
            return (c - w) // 2, 0, w, r

        x, y, w, h = box(cols, rows)
        half = False                      # always the full 16x16 pictures
        pics = {}
        for name, side in {(s.name, s.side) for s, _ in convo.lines
                           if s.name}:
            flip = side == "right"     # drawn facing right: mirror on the right
            cells = icons.portrait(name.lower(), half, flip=flip)
            if cells:
                pics[(name, side)] = (cells, icons.portrait(
                    name.lower(), half, 0.35, flip=flip))
        tui.ConversationPanel(self.scr, convo, x, y, w, h, title=title,
                              border_color="gray", portraits=pics,
                              layout=box).run()
        black.close()
        self.scr.invalidate()
        self.refresh()

    def skip_quest(self):
        """F8 (testing): finish the current quest as if it were played.
        Each step left does what the player would have done (story.py
        skip=), so money, items, gear, where you are, Pine's level and
        the quest flags end up as after a natural finish. Choices stay
        the player's: attribute and Skill Points are left to spend.
        Returns False if no quest is active."""
        active = self.game.quests.active()
        if not active:
            tui.sfx("error")
            return False
        q = self.game.quests.skip(active[0].id, self.game)
        self.game.quests.heard(q.title, q.convo)
        self.show_recipe_discoveries()
        tui.sfx("quest")
        tui.toast(self.scr, q.completion_message(skipped=True),
                  border_color="green")
        if q.next:
            self.start_quest(q.next)
        self.autosave()
        return True

    def give_uncommon(self):
        """F9 (testing): put one random Uncommon item in the bag (quest
        items excluded, they would confuse the quests). Returns its name,
        or None if the bag has no room."""
        pool = sorted(n for n, v in ITEMS.items()
                      if v[1] == "Uncommon" and v[0] != "Quest")
        name = random.choice(pool)
        if not self.game.bag.add(name):
            tui.sfx("error")
            tui.toast(self.scr, "Bag full (F9)", border_color="red")
            return None
        tui.sfx("coin")
        tui.toast(self.scr, f"+1 {name} (F9)", border_color="yellow")
        return name

    def hotkey(self, k, menu):
        """Keys that work on the main screen (for testing).
        F7: grant 1 silver.  F8: finish the current quest right away.
        F9: a random Uncommon item."""
        if k == "f7":
            self.game.copper += lotus.SILVER
            tui.sfx("coin")
            tui.toast(self.scr, "+1 silver (F7)", border_color="yellow")
        elif k == "f8":
            if not self.skip_quest():
                return True
            if self.game.city:
                return REBUILD          # the skip walked them into a city
        elif k == "f9":
            self.give_uncommon()
        else:
            return False
        # what's allowed or affordable changed: rebuild the action list
        # in place
        opts = self.menu_options()
        for o in opts:
            if getattr(o, "fn", None):
                o.fn = self._then_check(o.fn)
        menu.options = opts
        menu.index = min(menu.index, len(opts) - 1)
        self.refresh()
        menu.draw()
        return True

    def _then_check(self, fn):
        def run():
            result = fn()
            moved = False if self._defeat_arrival else self.check_quests()
            self.autosave()         # after every action
            if self.game.city or (moved and result is None):
                return REBUILD      # quests moved: what's allowed may differ
            return result
        return run

    def check_quests(self):
        """After every action: steps that got done add to their quest's
        conversation, which then plays from where it left off."""
        moved = self.game.quests.check(self.game)
        for q in moved:
            if not q.convo.seen:             # only if the step said something
                self.play_convo(q.title, q.convo)
            if q.state == "done":
                tui.sfx("quest")
                tui.toast(self.scr, q.completion_message(),
                          border_color="green")
                if q.next:
                    self.start_quest(q.next)
            else:
                tui.sfx("quest_step")
                tui.toast(self.scr, f"Next: {q.now}", border_color="yellow")
        self.show_recipe_discoveries()
        if self.story_fight():
            moved += self.check_quests()
        return moved

    def story_fight(self):
        """A fight the story starts on its own (story.story_fight says
        which, and where). Returns True when one was won."""
        g = self.game
        if getattr(self, "_story_fighting", False):
            return False
        due = story.story_fight(g)
        if not due:
            return False
        enemy, kw, won = due
        self._story_fighting = True
        try:
            tui.sfx("encounter")
            g.met.add(enemy)
            result, drops = self.fight(enemy, **kw)
        finally:
            self._story_fighting = False
        if result != "win":
            return False
        won(g)
        title, color, lines = self.battle_lines(enemy, result, drops)
        tui.report(self.scr, lines, title=title, border_color=color,
                   place=self.place_center)
        return True

    def show_recipe_discoveries(self):
        for name in self.game.pending_recipe_discoveries:
            if name in recipe_catalog():
                tui.toast(self.scr, self.game.recipe_notice(name), border_color="yellow",
                          width=36, seconds=5.0)
        self.game.pending_recipe_discoveries.clear()

    def start_quest(self, id):
        first = not any(q.state != "locked"
                        for q in self.game.quests.quests.values())
        q = self.game.quests.start(id, self.game)
        from testcontent import sidequests
        sidequests.note_viewed(self.game, id)
        tui.sfx("quest_new")
        if not first:
            # every quest after the very first one is announced
            lines = [q.title] + ([q.desc] if q.desc else [])
            tui.report(self.scr, lines, title="New Quest!",
                       border_color="yellow", timer_fg="yellow")
        self.play_convo(q.title, q.convo)
        tui.toast(self.scr, f"New quest: {q.title}"
                  + (f"\n{q.now}" if q.now else ""), border_color="yellow")
        return q

    def journal(self):
        g = self.game
        log = g.quests

        def quest_opt(q):
            # finished quests are greyed out
            done = q.state == "done"
            if done:
                details = "Done."
            else:
                details = f"Current Objective\n\n{q.now or '?'}"
            opt = tui.Option(q.title,
                             lambda q=q: self.play_convo(q.title, q.convo),
                             desc=q.title, details=details,
                             fg="gray" if done else None)
            opt.quest_id = q.id
            return opt

        quest_opts = [quest_opt(q) for q in log.active() + log.done()] or \
            [tui.Option("(no quests yet)", enabled=False)]
        talk_opts = [tui.Option(title, lambda t=title, c=c: self.play_convo(t, c),
                                desc="Read it again.")
                     for title, c in log.talks] or \
            [tui.Option("(nothing yet)", enabled=False)]
        cols, rows = self.scr.size()
        x, y, left_w, left_h = self._cols(cols, rows)["left"]
        w = min(40, left_w)
        self.info.align = "center"          # the journal's info is centered
        try:
            menu = tui.TabbedMenu(self.scr, x, y, w, left_h,
                                  [tui.Tab("Quests", quest_opts),
                                   tui.Tab("Convos", talk_opts)],
                                  title="Journal", border_color="yellow",
                                  layout=lambda c, r: (self._cols(c, r)["left"][0],
                                                       self._cols(c, r)["left"][1],
                                                       min(40, self._cols(c, r)["left"][2]),
                                                       self._cols(c, r)["left"][3]),
                                  desc_panel=self.info)
            from testcontent import sidequests
            draw_desc = menu.draw_desc

            def draw_desc_and_note():
                # looking at a side quest makes it the one the Info shows
                sidequests.note_viewed(g, getattr(menu.selected, "quest_id", None))
                draw_desc()
            menu.draw_desc = draw_desc_and_note
            menu.run()
        finally:
            self.info.align = "left"

    def run_map(self, panel):
        """Give the map visual focus without hiding the inactive actions."""
        menu = getattr(self, "menu", None)
        if menu is None or menu not in self.scr.layers:
            return panel.run()
        previous = (menu.fg, menu.border_color, menu.title_color, menu.show_cursor)
        with self.scr.lock:
            menu.fg = menu.border_color = menu.title_color = "gray"
            menu.show_cursor = False
            menu.redraw_frame()
            menu.draw_list()
        try:
            return panel.run()
        finally:
            with self.scr.lock:
                menu.fg, menu.border_color, menu.title_color, menu.show_cursor = previous
                menu.redraw_frame()
                menu.draw_list()
                self.scr.render()

    def look_map(self):
        g = self.game
        # test build: a world map of every area, fitted together
        from testcontent import sidequests, worldview
        self.run_map(worldview.WorldMap(
            self.scr, g, info=self.info,
            bounds=lambda c, r: self._cols(c, r)["map"],
            describe_patch=lambda area, x, y: describe_patch(g, area, x, y,
                                                             styled=True),
            describe_area=lambda area: describe_area(g, area),
            marks=lambda area: sidequests.map_marks(g, area)))

    def camp(self):
        g = self.game
        if not g.camped:
            if g.bag.count("Wood") < CAMP_WOOD:
                tui.sfx("error")
                tui.notify(self.scr, f"Need {CAMP_WOOD} wood to build a camp. "
                           f"You have {g.bag.count('Wood')}.")
                return
            if not tui.confirm(self.scr, f"Build a camp here for "
                               f"{CAMP_WOOD} wood?"):
                return
            self.timed("building", COST["build_camp"], 1.5,
                       then=g.build_camp, report=["Camp is up. The fire lasts 12 hours."])
            return REBUILD

        tui.Menu(self.scr, 6, 8, 18, 7, title="Camp", border_color="cyan",
                 layout=self.popup_layout(6, 8, 18, 7),
                 desc_panel=self.info, options=[
                     tui.Option("Cook", self.cook,
                                desc="Pine cooks with what you have.",
                                details="Raw things in, food out. "
                                        "Each recipe has its own time."),
                     tui.Option("Craft", self.craft,
                                enabled=g.crafting_unlocked(),
                                desc="Make things from materials.",
                                details="Materials in, tools and gear out. "
                                        "Each recipe has its own time."
                                if g.crafting_unlocked() else "Not yet."),
                     tui.Option("Rest", self.rest,
                                desc="Sleep a few hours, recover.",
                                details="Takes 3 to 5 hours. Both of you "
                                        "recover 5% of every bar per hour "
                                        "(2% when just going about)."),
                     tui.Option("Extend Fire", self.extend_fire,
                                enabled=not g.at_village(),
                                desc=f"Fire remaining: {g.camp_time()}",
                                details=f"Each wood adds {CAMP_FUEL // 3600} hours. You have {g.bag.count('Wood')} wood."),
                     tui.Option("Back", lambda: -1, desc="Leave the camp menu."),
                 ]).run()
        return REBUILD

    def extend_fire(self):
        g = self.game
        if not g.camped:
            return REBUILD
        wood = g.bag.count("Wood")
        if not wood:
            tui.notify(self.scr, "You have no wood to feed the fire.")
            return None
        def layout(c, r):
            w, h = min(34, c - 2), 6
            return (*self.place_center(c, r, w, h), w, h)
        n = tui.NumberTicker(self.scr, 0, 0, 1, 1, 1, wood, value=1,
                             label=f"Wood (+{CAMP_FUEL // 3600}h each)", border="round",
                             title="Extend Fire", layout=layout).run()
        if n and g.extend_camp(n):
            g.save_now()
            self.refresh()
            tui.report(self.scr, [f"Added {n} wood. Fire extended by {n * CAMP_FUEL // 3600}h.",
                                  f"Fire remaining: {g.camp_time()}."],
                       title="Extend Fire", place=self.place_center)
            return REBUILD

    def rest(self):
        """Rest 3 to 5 hours: every bar comes back 5% an hour (not the
        usual 2%)."""
        g = self.game
        hours = g.rng.randint(*g.REST_HOURS)
        stage_before = g.stage()
        minutes = hours * 60
        hit = rules.rest_ambush(g.world.here, minutes, g.mods, g.rng,
                                dict(g.context(), start_time=g.clock.now()))
        spent = hit[0] if hit else minutes
        g.resting = True
        try:
            self.timed("resting", minutes, 2.0, stop=spent)
        finally:
            g.resting = False
        recovery = g.rest_lines() + g.heal_lines()
        g.save_now()
        if hit:
            rest_time = self.time_lines(spent, stage_before)
            enemy = hit[1]
            tui.notify(self.scr, f"Ambushed in your sleep by a {enemy}!", title="Ambush")
            outcome, drops = self.interrupted_fight(enemy, can_run=False)
            if outcome == "lose":
                return REBUILD
            title, color, battle_report = self.battle_lines(enemy, outcome, drops)
            lines = tui.report_groups(
                ("Recovery before ambush", recovery or ["No recovery needed."]),
                ("Rest interrupted", rest_time))
            lines += battle_report
            tui.report(self.scr, lines, title=title, border_color=color,
                       place=self.place_center)
            self.refresh()
            return REBUILD
        lines = tui.report_groups(
            ("Recovery", recovery or ["No recovery needed."]),
            ("Time", self.time_lines(minutes, stage_before)))
        tui.report(self.scr, lines, title="Rest", place=self.place_center)
        self.refresh()
        return REBUILD

    def can_make(self, food):
        """How many of a recipe the bag has ingredients for."""
        if food not in self.game.known_recipes:
            return 0
        needs = RECIPES[food]["needs"]
        return min(self.game.bag.count(i) // n for i, n in needs.items())

    def recipe_info(self, food):
        g = self.game
        r = RECIPES[food]
        effects = []
        if food in FOODS:
            buff = FOODS[food]
            b = BUFFS[buff]
            duration = f"{b['lasts'] / 60:g} hr" if b["lasts"] >= 120 else f"{b['lasts']} min"
            effects = [buff, f"+{b['amount']} {b['stat']} / {b['every']} min for {duration}"]
            if b["max"] > 1:
                effects.append(f"Stacks up to {b['max']}")
        effects.append(f"Cook: {r.get('minutes', COST['cook'])} min each")
        return station.recipe_details(food, r["needs"], g.bag, ITEMS, effects)

    def cook(self):
        """The cooking screen: recipes | the fire | recipe info."""
        g = self.game
        scr = self.scr
        # The Lotus is an indoor cooking service, not a wilderness camp.
        at_camp = not g.city and not (g.at_wild_lotus() and g.world.here.lotus_claimed)
        if at_camp and not g.camped:
            tui.notify(scr, "The campfire has gone out.", title="Cook")
            return -1

        geom = station.geometry

        frame = tui.Panel(scr, 0, 0, 1, 1, title="Cook", border="double",
                          border_color="yellow",
                          layout=lambda c, r: geom(c, r)["frame"])
        frame.dim_below = True
        info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Recipe", center_headings=True,
                             layout=lambda c, r: geom(c, r)["info"])
        fire = tui.Panel(scr, 0, 0, 1, 1, border=None,
                         layout=lambda c, r: geom(c, r)["mid"])
        cols, rows = scr.size()
        _, _, mw, mh = geom(cols, rows)["mid"]
        scale = 1  # native pixel dimensions; never upscale or downsample the fire
        fire_h = [0]
        try:
            frames = tui.load_frames(
                os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "images", "firepit-7.png"), scale, "color")
            fire.play(frames, 100, align="bottom")     # room above for
                                                       # the amount picker
            # height of what's actually drawn: skip the empty rows on top
            # that every frame shares
            empty = min(next((i for i, row in enumerate(f)
                              if any(c is not None for c in row)), len(f))
                        for f in frames)
            fire_h[0] = len(frames[0]) - empty
        except Exception:
            fire.write(fire.ih // 2, "( the fire )", fg="red", align="center")

        def option(food):
            r = RECIPES[food]
            n = self.can_make(food)
            return tui.ItemOption(
                food, "", None, fn=lambda f=food: cook_it(f),
                rarity=r["rarity"], desc="",
                details=self.recipe_info(food))

        def recipe_options():
            return [option(f) for f in RECIPES if f in g.known_recipes] or [
                tui.Option("No recipes discovered", enabled=False,
                           desc="Acquire one of each ingredient to discover recipes.")]

        def center_cook_frame(c, r, w, h):
            return self.center_in_frame(geom(c, r)["frame"], w, h)

        def cook_it(food):
            most = self.can_make(food)
            if not most:
                tui.sfx("error")
                tui.notify(scr, "Not enough ingredients.", title="Cook")
                return None
            each = RECIPES[food].get("minutes", COST["cook"])
            if at_camp:
                most = min(most, int(g.camp_remaining() // (each * 60)))
                if not most:
                    tui.notify(scr, "Not enough fire time. Extend the fire first.", title="Cook")
                    return -1
            info.show("", self.recipe_info(food))
            def ticker_box(c, r):
                # centered in the space above the fire
                x, y, w, h = geom(c, r)["mid"]
                band = max(4, h - fire_h[0])
                return x, y + (band - 4) // 2, w, 4

            ticker = tui.NumberTicker(
                scr, 0, 0, 1, 1, 1, most, value=1, label="Amount", style="amount",
                layout=ticker_box)
            n = ticker.run()
            scr.render()
            if not n:
                info.show("", self.recipe_info(food))
                return None
            for item, k in RECIPES[food]["needs"].items():
                g.bag.take(item, k * n)
            received = g.acquire(food, n, source="cooked")
            g.cooked[food] = g.cooked.get(food, 0) + n
            tui.sfx("coin")
            self.timed("cooking", each * n, 1.0 + 0.3 * n,
                       report=[tui.ReportLine(food, tui.rarity_color(ITEMS[food][1]),
                                              value=f"+{received}" if received else "Left behind")], place=center_cook_frame)
            if at_camp and not g.camped:
                return -1
            # amounts changed: rebuild the rows
            menu.options = recipe_options()
            menu.draw()
            info.show("", self.recipe_info(food))
            return None

        menu = tui.Menu(scr, 0, 0, 1, 1, recipe_options(),
                        title="Recipes", border_color="cyan",
                        desc_panel=info,
                        layout=lambda c, r: geom(c, r)["list"])
        menu.run()
        for p in (fire, info, frame):
            p.close()
        scr.invalidate()
        self.refresh()
        return -1      # back out of the camp menu so the story can go on

    def craft_info(self, item):
        r = CRAFT_RECIPES[item]
        effects = [f"Craft: {r.get('minutes', COST['cook'])} min each"]
        return station.recipe_details(item, r["needs"], self.game.bag, ITEMS,
                                      effects)

    def craft(self):
        """The crafting screen (camp or Lotus): recipes | the bench | info."""
        g = self.game
        scr = self.scr
        geom = station.geometry
        frame = tui.Panel(scr, 0, 0, 1, 1, title="Craft", border="double",
                          border_color="yellow",
                          layout=lambda c, r: geom(c, r)["frame"])
        frame.dim_below = True
        info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Recipe", center_headings=True,
                             layout=lambda c, r: geom(c, r)["info"])

        def draw_bench(p):
            p.write(p.ih // 2, "( the workbench )", fg="#a07a4a",
                    align="center")
        bench = tui.Panel(scr, 0, 0, 1, 1, border=None, on_draw=draw_bench,
                          layout=lambda c, r: geom(c, r)["mid"])

        def option(item):
            r = CRAFT_RECIPES[item]
            return tui.ItemOption(item, "", None, fn=lambda i=item: make(i),
                                  rarity=r["rarity"], desc="",
                                  details=self.craft_info(item))

        def recipe_options():
            return [option(i) for i in CRAFT_RECIPES if i in g.known_recipes] or [
                tui.Option("No recipes discovered", enabled=False,
                           desc="Acquire one of each ingredient to discover recipes.")]

        def center(c, r, w, h):
            return self.center_in_frame(geom(c, r)["frame"], w, h)

        def make(item):
            most = g.can_craft(item)
            if not most:
                tui.sfx("error")
                tui.notify(scr, "Not enough materials.", title="Craft")
                return None
            n = tui.NumberTicker(
                scr, 0, 0, 1, 1, 1, most, value=1, label="Amount", style="amount",
                layout=lambda c, r: (lambda x, y, w, h: (x, y + max(0, (h - 4) // 2), w, 4))(
                    *geom(c, r)["mid"])).run()
            scr.render()
            if not n:
                info.show("", self.craft_info(item))
                return None
            received = g.craft(item, n)
            tui.sfx("coin")
            each = CRAFT_RECIPES[item].get("minutes", COST["cook"])
            self.timed("crafting", each * n, 1.0 + 0.3 * n,
                       report=[tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]),
                                              value=f"+{received}" if received else "Left behind")],
                       place=center)
            menu.options = recipe_options()
            menu.draw()
            info.show("", self.craft_info(item))
            return None

        menu = tui.Menu(scr, 0, 0, 1, 1, recipe_options(),
                        title="Recipes", border_color="cyan",
                        desc_panel=info,
                        layout=lambda c, r: geom(c, r)["list"])
        menu.run()
        for p in (bench, info, frame):
            p.close()
        scr.invalidate()
        self.refresh()
        return -1      # back out of the camp menu so the story can go on

    # ---- both
    def bag_overflow(self, name, remaining, source):
        """Resolve overflow before continuing the interrupted activity."""
        original = remaining
        while remaining:
            if not tui.confirm(self.scr,
                               f"{name} x{remaining} {source}, but Bag is full!",
                               yes="Make Space", no="Leave", width=48,
                               border_color="yellow", spacing=1):
                break
            while remaining and self.inventory(drop_only=True, incoming=(name, remaining)):
                remaining -= self.game.bag.add(name, remaining)
        return original - remaining

    def drop_inventory(self, incoming=None):
        bag = self.game.bag
        dropped = []

        def choose(stack):
            def drop():
                if bag.take(stack.name, stack.amount):
                    dropped.append(stack.name)
                    tui.sfx("back")
                return -1

            w, h = 34, 8
            menu = tui.Menu(self.scr, 0, 0, w, h, [
                tui.Separator(),
                tui.Option("Drop Entire Stack", drop),
                tui.Separator(),
                tui.Option("Cancel", lambda: -1),
            ], title=f"Drop {stack.name} x{stack.amount}",
                border_color="yellow",
                layout=lambda c, r: (*self.place_center(c, r, w, h), w, h))
            menu.dim_below = True
            menu.run()
            return -1 if dropped else None

        options = bag.options()
        for stack in options:
            if ITEMS[stack.name][0] == "Quest":
                stack.enabled = False
                stack.details = "Quest item (no bag space; cannot drop)."
            else:
                stack.fn = lambda s=stack: choose(s)
                stack.details = "Drop this entire stack."
        if not options:
            options = [tui.Option("(empty)", enabled=False)]
        # Incoming loot is displayed separately in real stack sizes, not
        # selectable as a bag item. Very large batches abbreviate identical
        # full stacks to keep the existing bag visible.
        incoming_rows = []
        if incoming:
            name, amount = incoming
            limit = bag.stack_limit(name)
            whole, remainder = divmod(amount, limit)
            if whole > 5:
                incoming_rows.append((name, f"x {limit} ({whole} stacks)"))
            else:
                incoming_rows.extend((name, f"x {limit}") for _ in range(whole))
            if remainder:
                incoming_rows.append((name, f"x {remainder}"))

        class FullBagMenu(tui.Menu):
            def draw_list(menu):
                menu.list_row = 1
                super().draw_list()
                menu.write(0, f"Bag {bag.used_slots}/{bag.capacity}",
                           align="center", fg="cyan")

        def boxes(c, r):
            w = min(48, c - 2)
            incoming_h = len(incoming_rows) + 4 if incoming_rows else 0
            gap = 1 if incoming_rows else 0
            bag_h = min(14, self._cols(c, r)["frame"][3] - 2 - incoming_h - gap)
            x, y = self.place_center(c, r, w, incoming_h + gap + bag_h)
            return (x, y, w, incoming_h), (x, y + incoming_h + gap, w, bag_h)

        incoming_panel = None
        if incoming_rows:
            def draw_incoming(panel):
                for row, (name, amount) in enumerate(incoming_rows, 1):
                    panel.write(row, name, col=2,
                                fg=tui.rarity_color(ITEMS[name][1]))
                    panel.write(row, amount, col=panel.iw - len(amount) - 2)

            incoming_panel = tui.Panel(
                self.scr, 0, 0, 1, 1, title="Incoming",
                border_color="yellow", layout=lambda c, r: boxes(c, r)[0],
                on_draw=draw_incoming)
            incoming_panel.dim_below = True

        menu = FullBagMenu(self.scr, 0, 0, 48, 14, options,
                           title="Bag Full!",
                           border_color="cyan", layout=lambda c, r: boxes(c, r)[1])
        menu.dim_below = incoming_panel is None
        try:
            menu.run()
        finally:
            if incoming_panel:
                incoming_panel.close()
        self.scr.invalidate()
        return bool(dropped)

    def inventory(self, drop_only=False, incoming=None):
        if drop_only:
            return self.drop_inventory(incoming)
        g = self.game
        bag = g.bag

        def feed(food):
            """Picking a food: Feed -> Clest or Pine."""
            fed = []

            def give(name):
                def run():
                    lines = g.feed(name, food)
                    tui.sfx("heal")
                    tui.report(self.scr, lines, title="Feed")
                    self.refresh()
                    fed.append(name)
                    return -1
                return run

            def who_menu():
                opts = []
                for name in ("Clest", "Pine"):
                    m = g.member(name)
                    buff = FOODS.get(food)
                    stacks = len(g.buffs[name].get(buff, []))
                    full = buff and stacks >= BUFFS[buff]["max"]
                    stats = "\n".join(f"{s} {m.now(s)}/{m.most(s)}"
                                      for s in m.stats)
                    opts.append(tui.Option(
                        name, give(name),
                        desc=f"Feed {name} a {food}.",
                        details=stats + (f"\n{buff} x{stacks}" if buff
                                         else "") +
                        ("\n(full: the oldest gets replaced)" if full
                         and BUFFS[buff]["max"] > 1 else
                         "\n(already on: eating restarts it)" if full
                         else "")))
                tui.Menu(self.scr, 12, 9, 14, 4, opts, title="Feed", layout=self.popup_layout(12, 9, 14, 4),
                         border_color="green", desc_panel=self.info).run()
                return -1 if fed else None      # fed: close this menu too

            def run():
                tui.Menu(self.scr, 10, 7, 14, 4, [
                    tui.Option("Feed", who_menu, desc=f"Give someone a {food}.",
                               details="Then pick Clest or Pine."),
                    tui.Option("Back", lambda: -1, desc="Never mind."),
                ], title="Use", border_color="cyan",
                    layout=self.popup_layout(10, 7, 14, 4), desc_panel=self.info).run()
                return -1 if fed else None      # the bag changed: close it
            return run

        def with_eat(opts):
            for o in opts:
                if getattr(o, "name", None) in armor.ARMOR:
                    piece = armor.ARMOR[o.name]
                    o.details = f"{piece.kind} / {piece.slot}\n{piece.stats()}"
                if getattr(o, "name", None) == "Ward Rune":
                    def learn():
                        if g.learn_rune("Ward Rune"):
                            tui.notify(self.scr, "Pine learned <Ward>! Equip it at a Lotus.")
                            return -1
                        tui.notify(self.scr, "<Ward> already learned.")
                    o.fn = learn
                    o.details = "Quest item. Learn <Ward>, then equip it at a Lotus."
                if getattr(o, "name", None) in FOODS:
                    o.fn = feed(o.name)
                    o.details = (o.details + "\n\n" if o.details else "") + \
                        "enter: feed"
            return opts

        kinds = sorted({ITEMS[n][0] for n in bag.items})
        tabs = [tui.Tab("All", with_eat(bag.options()) or
                        [tui.Option("(empty)", desc="Nothing yet.")])]
        tabs += [tui.Tab(k, with_eat(bag.options(k))) for k in kinds]
        cols, rows = self.scr.size()
        x, y, w, h = self._cols(cols, rows)["left"]
        tui.TabbedMenu(self.scr, x, y, w, h, tabs, title=f"Bag {bag.used_slots}/{bag.capacity}",
                       layout=lambda c, r: self._cols(c, r)["left"],
                       border_color="cyan", desc_panel=self.info).run()

    # full-body art per member (animated name-N.png sheets work too)
    BODIES = {"Clest": "clestFullBody-12.png"}
    BODY_TINT = "gray"          # the line art is drawn in this colour
    # equipment slots beside the body: (left column, right column)
    SLOTS = (["Accessory 1", "Weapon", "Accessory 2"],
             ["Headgear", "Chestplate", "Leg Plates", "Boots"])
    # a slot: border (name in the top edge) around the 16x16 picture
    # (16 x 8 cells). The picture starts right under the top edge.
    SLOT_W, SLOT_H = 18, 10

    def status(self):
        """Pick whose window to open (each is its own screen, so left and
        right are free for moving between slots)."""
        tui.Menu(self.scr, 6, 10, 14, 5, [
            self.gate(tui.Option("Clest", lambda: self.member_window(
                self.game.clest, "yellow"),
                desc="Clest's stats and equipment."), "status.clest"),
            self.gate(tui.Option("Pine", lambda: self.member_window(
                self.game.pine, "cyan"), desc="Pine's stats."),
                "status.pine"),
            tui.Option("Back", lambda: -1, desc="Never mind."),
        ], title="Status", border_color="yellow", desc_panel=self.info,
            layout=self.popup_layout(6, 10, 14, 5),
            close_on_select=True).run()

    def _body_frames(self, name):
        import icons
        import pixelart
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "images", self.BODIES.get(name, ""))
        if name not in self.BODIES or not os.path.exists(path):
            return None
        anim = pixelart.load_animation(path)
        frames = [pixelart.to_cells(icons.tint(f, self.BODY_TINT), "color",
                                    transparent_bg=tui.INHERIT)
                  for f in anim.frames]
        # trim the empty columns every frame shares, so the slots can sit
        # right beside what's actually drawn
        used = [x for x in range(max(len(r) for r in frames[0]))
                if any(x < len(row) and row[x] is not None
                       for f in frames for row in f)]
        if used:
            a, b = used[0], used[-1] + 1
            frames = [[row[a:b] for row in f] for f in frames]
        return frames

    @staticmethod
    def _item_cells(item, max_rows=None):
        """16x16 picture for an item: images/items/<name>.png, its
        icons.ITEM_ART pick, else the generic one for its class
        (generic<Class>.png, in images/items/ or images/, then
        icons.CLASS_ART). Bigger pictures are shrunk to 16x16."""
        import icons
        import pixelart
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "images")
        kind = ITEMS.get(item, ("",))[0].replace(" ", "")
        candidates = [os.path.join(here, "items", icons.slug(item) + ".png")]
        if item in armor.ARMOR:
            slot = armor.ARMOR[item].slot
            suffix = {"Headgear": "Headgear", "Chestplate": "Chestplate",
                      "Leg Plates": "Legging", "Boots": "Boots"}[slot]
            candidates.append(os.path.join(here, "items", f"generic{kind}{suffix}.png"))
        candidates[1:1] = icons.item_art_paths(item)[:1]   # its own pack pick
        candidates.extend((os.path.join(here, "items", f"generic{kind}.png"),
                           os.path.join(here, f"generic{kind}.png")))
        candidates.extend(icons.item_art_paths("", kind))   # class pack pick
        for path in candidates:
            if os.path.exists(path):
                img = icons.fit(pixelart.load_animation(path).frames[0], 16)
                # only grey art is drawn to take the rarity colour
                if icons.is_grey(img):
                    img = GameScreen.multiply(img, ITEMS.get(item, ("", None))[1])
                if max_rows is not None and img.height > max_rows * 2:
                    height = max_rows * 2
                    width = max(1, round(img.width * height / img.height))
                    img = pixelart.PixelImage(width, height, [
                        [img.pixels[min(img.height - 1, int((y + .5) * img.height / height))]
                         [min(img.width - 1, int((x + .5) * img.width / width))]
                         for x in range(width)] for y in range(height)])
                return pixelart.to_cells(img, "color",
                                         transparent_bg=tui.INHERIT)
        return None

    @staticmethod
    def multiply(img, rarity):
        """Modulate a picture by its rarity colour (multiply): white pixels
        take the colour, greys a darker shade of it, black stays black.
        Common (no colour) leaves it as drawn."""
        import pixelart
        from tui.popups import _rgb_of
        color = tui.rarity_color(rarity)
        if color is None:
            return img
        cr, cg, cb = _rgb_of(color)
        return pixelart.PixelImage(img.width, img.height, [
            [(r * cr // 255, gg * cg // 255, b * cb // 255, a)
             for r, gg, b, a in row] for row in img.pixels])

    def member_window(self, who, color):
        """One member's window: base stats on the left, then the full body
        with the equipment slots beside it. Arrows move between slots,
        enter opens Equip / Unequip."""
        g = self.game
        scr = self.scr
        gear = g.equipment.setdefault(who.name, {})
        frames = self._body_frames(who.name)
        has_slots = who is g.clest          # PLACEHOLDER: Pine has no gear yet
        cols_ = self.SLOTS if has_slots else ([], [])
        pick = [0, 1] if has_slots else [0, 0]     # (column, row): Weapon

        frame = tui.Panel(scr, 0, 0, 1, 1, title=who.name, border="double",
                          border_color=color,
                          layout=lambda c, r: (1, 1, c - 2, r - 2))
        bw = max((len(r) for r in frames[0]), default=0) if frames else 24
        bh = len(frames[0]) if frames else 3

        def geom(c, r):
            iw, ih = c - 4, r - 4
            # slots | body | slots, packed together and centered
            group = self.SLOT_W + 1 + bw + 1 + self.SLOT_W
            # stats on the left, info on the right: about a quarter each,
            # less on narrow windows so the middle still fits
            stats_w = max(20, min(round(iw * 0.24), (iw - group - 2) // 2))
            info_w = stats_w
            ax = stats_w + 1                         # the equipment area
            aw = iw - stats_w - info_w - 2
            avail = ih - 1                           # hint on the last row
            sh = max(4, min(self.SLOT_H, avail // 4))
            lx = ax + max(0, (aw - group) // 2)
            mid_x = lx + self.SLOT_W + 1
            rx = mid_x + bw + 1
            right_h = 4 * sh
            ry = max(0, (avail - right_h) // 2)
            ly = ry + (right_h - 3 * sh) // 2
            by = max(0, (avail - bh) // 2)
            return {"stats_w": stats_w, "info_w": info_w, "sh": sh,
                    "lx": lx, "rx": rx, "ly": ly, "ry": ry,
                    "bx": mid_x, "by": by}

        body = tui.Panel(scr, 0, 0, 1, 1, border=None,
                         layout=lambda c, r: (
                             2 + geom(c, r)["bx"], 2 + geom(c, r)["by"],
                             bw, max(1, min(bh, r - 5 - geom(c, r)["by"]))))
        winfo = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info", footer=g.main_quest_info,
                              layout=lambda c, r: (
                                  2 + (c - 4) - geom(c, r)["info_w"], 2,
                                  geom(c, r)["info_w"], r - 5))
        if frames:
            body.play(frames, 100)
        else:
            body.write(0, "(no full-body", fg="gray")
            body.write(1, " art yet)", fg="gray")

        def slot_box(p, x, y, w, h, title, item, on):
            bc = "yellow" if on else "#555555"
            p.write(y, "╭" + "─" * (w - 2) + "╮", fg=bc, col=x)
            # selected: the item's name instead of the slot's
            label = item if (on and item) else title
            t = f" {label} "[:w - 2]
            p.write(y, t, fg="black" if on else "gray",
                    bg="yellow" if on else None, col=x + (w - len(t)) // 2)
            for r in range(1, h - 1):
                p.write(y + r, "│" + " " * (w - 2) + "│", fg=bc, col=x)
            p.write(y + h - 1, "╰" + "─" * (w - 2) + "╯", fg=bc, col=x)
            if not item:
                return
            ph = h - 2
            cells = self._item_cells(item)
            if cells:
                # if the box is shorter than the picture, trim it evenly
                # top and bottom so it stays centered
                cut = max(0, len(cells) - ph)
                rows_ = cells[cut // 2: cut // 2 + ph]
                i = p.ix
                p.blit(i + x + 1, i + y + 1, rows_,
                       clip=(i + x + 1, i + y + 1, i + x + w - 1,
                             i + y + 1 + ph))
            else:
                fg = tui.letter_style(item) or tui.rarity_color(ITEMS.get(item, ("", None, ""))[1])
                p.write(y + 1 + ph // 2, item[:w - 2].center(w - 2), fg=fg,
                        col=x + 1)

        def draw_stats(p, w):
            p.write(0, who.name, fg=color, bold=True, col=1)
            role = who.role if who.role == "Seeker" else f"{who.role}  ·  Level {who.level}"
            p.write(1, role, fg="gray", col=1)
            compact = p.ih < 25
            row = 2 if compact else 3
            barw = max(6, w - 3)
            for stat, (now, most) in who.stats.items():
                fg = {"HP": "green", "SP": "yellow", "MP": "cyan"}.get(stat)
                p.write(row, f"{stat}", fg="gray", col=1)
                p.write(row, f"{now}/{most}", fg="gray",
                        col=max(1, w - 1 - len(f"{now}/{most}")))
                p.bar(row + 1, now, most, fg=fg, show_value=False,
                      width=barw, col=1)
                row += 2 if compact else 3
            p.write(row, "Base stats", fg=color, col=1)
            row += 1
            if hasattr(who, "attrs"):                # Clest: attributes
                for a, v in who.attrs.items():
                    p.write(row, a, fg=weapons.ATTR_COLORS[a], col=1)
                    p.write(row, str(v), fg=weapons.ATTR_COLORS[a],
                            col=max(1, w - 1 - len(str(v))))
                    row += 1
                if not compact:
                    row += 1
                p.write(row, "Weapon", fg="gray", col=1)
                wn = who.weapon.name
                p.write(row, wn, col=max(1, w - 1 - len(wn)))
                row += 1
                rows_ = (("Attack", who.atk), ("DEF", who.defense),
                         ("RES", f"{who.resistance:g}%"), ("Speed", who.spd),
                         ("ACC", who.accuracy_rating), ("EVA", who.evasion))
            else:
                rows_ = (("Attack", who.atk), ("DEF", who.defense),
                         ("RES", f"{who.resistance:g}%"), ("Speed", who.spd),
                         ("ACC", who.accuracy_rating), ("EVA", who.evasion))
            for label, value in rows_:
                if isinstance(value, float):
                    value = round(value, 1)
                    value = int(value) if value == int(value) else value
                p.write(row, label, fg="gray", col=1)
                p.write(row, str(value), col=max(1, w - 1 - len(str(value))))
                row += 1
            if not compact:
                row += 1
            for tag in g.buff_tags(who.name):
                p.write(row, tag, fg="green", col=1)
                row += 1
            if who is g.clest:
                p.write(row, f"Funds  {lotus.money(g.copper, compact=True)}", fg="yellow", col=1)

        def draw():
            p = frame
            p.clear_content()
            p.bars = []
            gm = geom(*scr.size())
            draw_stats(p, gm["stats_w"])
            for r in range(p.ih - 1):
                p.write(r, "│", fg="#444444", col=gm["stats_w"])
            sh = gm["sh"]
            for ci, names in enumerate(cols_):
                x = gm["lx"] if ci == 0 else gm["rx"]
                y0 = gm["ly"] if ci == 0 else gm["ry"]
                for ri, slot in enumerate(names):
                    slot_box(p, x, y0 + ri * sh, self.SLOT_W, sh, slot,
                             gear.get(slot), pick == [ci, ri])
            if has_slots:
                slot = cols_[pick[0]][pick[1]]
                item = gear.get(slot)
                if item:
                    kind, rarity, desc = ITEMS.get(item, ("", "", ""))
                    stats = armor.ARMOR[item].stats() + "\n\n" if item in armor.ARMOR else ""
                    winfo.show(item, f"Slot: {slot}\nClass: {kind}\n"
                                     f"Rarity: {rarity}\n\n{stats}{desc}")
                else:
                    winfo.show(f"{slot}: empty",
                               "Nothing on here.\nenter: equip something")
            else:
                winfo.show(who.name, "No equipment slots yet.")
            p.write(p.ih - 1, "arrows: pick a slot   enter: equip   esc: back"
                    if has_slots else "esc: back", fg="gray", align="center")

        def move(key):
            ci, ri = pick
            if key in ("up", "w", "down", "s"):
                pick[1] = (ri + (1 if key in ("down", "s") else -1)) \
                    % len(cols_[ci])
            else:
                other = 1 - ci
                here_n, there_n = len(cols_[ci]), len(cols_[other])
                pick[0] = other
                pick[1] = min(there_n - 1,
                              round((ri + 0.5) * there_n / here_n - 0.5))

        def fits(slot):
            """Bag items that go in this slot (equipped ones aren't in the
            bag, so they're never listed)."""
            return [i for i in sorted(g.bag.items) if EQUIP.get(i) == slot]

        def put_on(slot, item):
            old = gear.get(slot)
            if not g.bag.take(item):
                return
            if old:
                g.bag.add(old, force=True)
            gear[slot] = item
            g.clest.refresh()        # enchants can change max HP/SP
            g.save_now()
            tui.sfx("select")

        def take_off(slot):
            item = gear.get(slot)
            if item:
                if not g.bag.room_for(item):
                    tui.notify(scr, "Bag is full. Cannot unequip.")
                    return None
                g.bag.add(item)
                gear.pop(slot)
                g.clest.refresh()
                g.save_now()
                tui.sfx("back")
            return -1

        def slot_menu():
            slot = cols_[pick[0]][pick[1]]
            item = gear.get(slot)
            cols, rows = scr.size()
            mx, my = cols // 2 - 8, rows // 2 - 3

            def equip():
                items = fits(slot)
                opts = [tui.ItemOption(i, ITEMS[i][0], g.bag.count(i),
                                       fn=lambda i=i: (put_on(slot, i), -1)[1],
                                       rarity=ITEMS[i][1], desc=ITEMS[i][2],
                                       details=armor.ARMOR[i].stats() if i in armor.ARMOR else "")
                        for i in items] or \
                    [tui.Option("(nothing that fits)", enabled=False)]
                w = max(32, max((len(i) for i in items), default=0) + 22)
                h = max(5, len(opts)) + 2          # never less than 5 rows
                r = tui.Menu(scr, mx - 8, my + 2, w, h, opts,
                             title=f"Equip: {slot}", border_color="cyan",
                             desc_panel=winfo).run()
                return -1 if r == -1 and gear.get(slot) != item else None

            tui.Menu(scr, mx, my, 16, 4, [
                tui.Option("Equip", equip),
                tui.Option("Unequip", lambda: take_off(slot),
                           enabled=bool(item)),
            ], title=slot, border_color="yellow").run()

        with scr.lock:
            draw()
        while True:
            scr.render()
            key = tui.read_key()
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                with scr.lock:
                    draw()
                continue
            if has_slots and k in ("up", "down", "left", "right",
                                   "w", "s", "a", "d"):
                move(k)
                tui.sfx("move")
                with scr.lock:
                    draw()
                continue
            if has_slots and k in ("enter", " "):
                slot_menu()
                with scr.lock:
                    draw()
                continue
            if k in ("esc", "q"):
                break
        tui.sfx("back")
        winfo.close()
        body.close()
        frame.close()
        scr.invalidate()
        self.refresh()
        return -1


# ================================================================ run

def _weapon_option(name, picked):
    """One row of the New Game weapon pick: stats at the starting
    attributes, what it grows with, and which Rank I skills fit it."""
    import active_skills
    w = weapons.WEAPONS[name]
    start = {a: weapons.START_ATTR for a in weapons.ATTRS}
    grows = []
    for a in weapons.ATTRS:
        bumped = dict(start, **{a: start[a] + 1})
        per = w.atk(bumped) - w.atk(start)
        if per > 1e-9:
            grows.append(f"{a} x{per:g}")
    sp = combat.HEAVY_ATTACK_SP if w.cls in combat.HEAVY_ATTACK_CLASSES \
        else combat.LIGHT_ATTACK_SP
    spd = f"{w.spd:+d}" if w.spd else "0"
    fits = [f"[{sk.name}]" for sk in active_skills.SKILLS.values()
            if sk.ring == 1 and sk.weapons is not None and sk.usable_with(w.cls)]
    lines = [f"ATK {weapons.floor(w.atk(start))}   ACC {weapons.floor(w.accuracy(start))}"
             f"   SPD {spd}",
             f"ATK grows with {', '.join(grows)}.",
             f"Attacks cost {sp} SP."]
    if fits:
        lines.append(f"Suits {', '.join(fits)}.")
    if w.special:
        lines.append(f"Special: {w.special} (not in the game yet).")
    return tui.Option(name, lambda: (picked.append(name), -1)[1],
                      desc=ITEMS[name][2].replace("PLACEHOLDER. ", ""),
                      details="\n".join(lines))


def pick_weapon(scr):
    """New Game: choose Clest's first weapon. Returns its name, or None if
    the player backs out."""
    picked = []
    cols, rows = scr.size()
    opts = [_weapon_option(n, picked) for n in STARTING_WEAPONS]
    mw, iw = 20, 40
    h = len(opts) + 2
    x = max(0, (cols - mw - iw) // 2)
    y = max(0, (rows - h) // 2)
    info = tui.InfoPanel(scr, x + mw, y, iw, h, title="Weapon")
    try:
        tui.Menu(scr, x, y, mw, h, opts, title="First weapon",
                 border_color="yellow", desc_panel=info,
                 escape_returns=-1).run()            # esc: back out
    finally:
        info.close()
        scr.invalidate()
    return picked[0] if picked else None


def new_game(scr):
    """Pick a first weapon, then make the Game (None if backed out)."""
    weapon = pick_weapon(scr)
    if weapon is None:
        return None
    return Game(os.environ.get("CP_SEED"), weapon=weapon)


def start_menu(scr, *, test_mode=False):
    """Continue the saved run, or start a new one. Returns a Game, or None
    to quit."""
    import saving
    if not saving.exists():
        while True:                                 # CP_SEED replays a world
            game = new_game(scr)
            if game is not None:
                return game
            if tui.confirm(scr, "Quit?"):
                return None
    picked = []
    cols, rows = scr.size()
    while True:
        picked.clear()
        opts = [tui.Option("Continue", lambda: (picked.append("go"), -1)[1],
                           desc="Pick up the saved run."),
                tui.Option("New game", lambda: (picked.append("new"), -1)[1],
                           desc="Start over with a new world."),
                tui.Option("Quit", lambda: (picked.append("quit"), -1)[1])]
        w, h = 30, len(opts) + 2
        tui.Menu(scr, (cols - w) // 2, (rows - h) // 2, w, h, opts,
                 title="Clest & Pine: TEST" if test_mode else "Clest & Pine",
                 border_color="yellow",
                 escape_returns=None).run()
        if not picked or picked[0] == "quit":
            return None
        if picked[0] == "go":
            try:
                return saving.load()
            except Exception as e:
                tui.sfx("error")
                tui.notify(scr, f"Couldn't load the save: {e}",
                           title="Continue")
        elif tui.confirm(scr, "Start over? The saved run is replaced."):
            game = new_game(scr)
            if game is not None:            # backing out keeps the save
                saving.erase()
                return game


def configure_saves(*, test_mode=False):
    """Keep test runs separate; packaged games save beside the executable."""
    import saving
    saving.DIR = os.path.join(saving._BASE, "saves_test" if test_mode else "saves")
    saving.RUN = os.path.join(saving.DIR, "run.json")
    saving.PROGRESS = os.path.join(saving.DIR, "progress.json")


def main(*, test_mode=False):
    configure_saves(test_mode=test_mode)
    audio = None
    try:
        import saving
        import sound
        sound.set_volume(**saving.load_audio())
        sound.init()
        sound.attach(tui)
        if sound.available():
            audio = sound.AreaAudio()
    except Exception:
        pass
    with tui.Terminal() as scr:
        game = start_menu(scr, test_mode=test_mode)
        if game is not None:
            game.play_load_sound()
            if audio is not None:
                last = [0.0]

                def audio_tick(now):
                    # 20 times a second is plenty for music fades
                    if now - last[0] >= 0.05:
                        last[0] = now
                        update_area_audio(audio, game, now)
                scr.on_tick = audio_tick
            try:
                GameScreen(scr, game).run()
            finally:
                with scr.lock:
                    scr.on_tick = None
                    if audio is not None:
                        audio.close()


if __name__ == "__main__":
    main()
