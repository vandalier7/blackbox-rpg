"""
game.py - Clest & Pine. The game's content (patch types, areas, items)
and the game screen. The map is the worldmap.py component; all panels
come from tui.py.

Anything marked PLACEHOLDER is a stand-in until its real system exists
(combat, cooking, crafting, facts, time costs...).
"""

import os
import random

import combat
import lotus
import weapons
import city
import mods
import quests
import rules
import story
import tui
import worldmap
from worldmap import AreaRule

tui.set_word_colors({word: weapons.ATTR_COLORS[key]
                     for key in weapons.ATTRS
                     for word in (key, weapons.ATTR_NAMES[key])})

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
        requires={"pond": 2},
        exits={"west": "Lush Expanse", "north": "Charred Hillside",
               "south": "Mucky Swamp"}),
    "Mucky Swamp": AreaRule(
        "Mucky Swamp",
        patches={"pond": 4, "dirt": 3, "trees": 2},
        exits={"north": "Looming Forest"}),
    "Charred Hillside": AreaRule(
        "Charred Hillside",
        patches={"dirt": 4, "ash": 4, "trees": 1},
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

# item name -> (class, rarity, description). Classes are free-form.
ITEMS = {
    "Wood": ("Material", "Common", "A chunky portion of a felled tree."),
    "Grass Essence": ("Material", "Trash", "A blade of grass.\nFaintly glows in the dark."),
    "Flower Essence": ("Material", "Trash", "A flower petal.\nPulsates with pink light."),
    "Rock Essence": ("Material", "Common", "A pebble carrying a trace of magic."),
    "Lesser Golem Core": ("Material", "Uncommon", "A small, dense core of living stone."),
    "Muddle Residue": ("Material", "Common", "A thick brown sludge.\nIt smells kinda sweet?"),
    "Grass Sprite Bulb": ("Food", "Trash", "The bulb of a grass sprite."),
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
}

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
    content = PATCH_CONTENT.get(patch.kind, {})
    for item, (lo, hi) in content.get("resources", {}).items():
        n = rng.randint(lo, hi)
        if n:
            patch.resources[item] = n
            patch.max_resources[item] = n
    for enemy, (lo, hi) in content.get("enemies", {}).items():
        patch.enemies[enemy] = round(rng.uniform(lo, hi), 3)

# PLACEHOLDER game-time costs, in minutes (explore time lives in rules.py)
COST = {"travel": 20, "build_camp": 60, "cook": 15}

# Equipment: item -> the slot it goes in. Its picture is
# images/items/<item>.png, falling back to images/items/generic<Class>.png
# (e.g. genericDagger.png for anything of class Dagger).
EQUIP = {name: "Weapon" for name in weapons.WEAPONS if name in ITEMS}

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

CAMP_WOOD = 20
# The levels enemies can spawn at in each area (PLACEHOLDER numbers). An
# area not listed here uses each enemy's own range.
AREA_LEVELS = {}
REBUILD = -5     # an action returns this when the menu has to change


# ================================================================ state

class Bag:
    """name -> amount, with item info from ITEMS. Remembers every item
    it has ever held (that's what makes ??? turn into a name)."""

    def __init__(self):
        self.items = {}
        self.ever = set()

    def add(self, name, amount=1):
        self.items[name] = self.items.get(name, 0) + amount
        self.ever.add(name)

    def take(self, name, amount=1):
        if self.items.get(name, 0) < amount:
            return False
        self.items[name] -= amount
        if not self.items[name]:
            del self.items[name]
        return True

    def count(self, name):
        return self.items.get(name, 0)

    def options(self, kind=None):
        out = []
        for name, amount in sorted(self.items.items()):
            k, rarity, desc = ITEMS[name]
            if kind is None or k == kind:
                out.append(tui.ItemOption(name, k, amount, rarity=rarity,
                                          desc=desc))
        return out


class Game:
    CAMP_WOOD = CAMP_WOOD

    def __init__(self, seed=None, world=None):
        """world: a World restored from a save (saving.load); then the
        start-of-game setup is skipped and saving fills in the rest."""
        self.world = world or worldmap.World(
            RULES, start="Lush Expanse", colors=PATCH_COLORS, seed=seed,
            populate=populate)
        self.bag = Bag()
        # what each of them has on (equipped items are out of the bag)
        self.equipment = {"Clest": {}, "Pine": {}}
        self.bag.add("Dagger", 1)           # bought in the opening
        self.copper = 5                     # all that's left after that
        self.cooked = {}                    # food -> how many ever cooked
        self.eaten = {}                     # (who, food) -> how many ever eaten
        self.buffs = {"Clest": {}, "Pine": {}}  # buff -> stack end times
        self.resting = False                # True while a rest passes time
        self.regen_carry = {}               # (who, stat) -> fraction owed
        self.rest_gain = {}                 # (who, stat) -> restored by rest
        self.healed = {}                    # (who, buff) -> restored since
                                            # the last report
        self.bet = None                     # the bet with Kroy & Mia
        self.camps = set()                  # (area name, x, y)
        self.city = None                    # name of the city you're in
        self.city_visits = {}               # place -> number of successful visits
        self.debts = {}                     # lender -> outstanding copper
        self.quests = quests.QuestLog(story.QUESTS)
        self.started = False                # first quest played yet?
        if world is None:
            self.start_by_city()
        else:
            # Add Rock Sprites to dirt patches generated before they existed.
            # Keep existing encounter rates, resources and discoveries intact.
            for area in world.areas.values():
                for row in area.grid:
                    for patch in row:
                        if patch.kind == "dirt" and "Rock Sprite" not in patch.enemies:
                            lo, hi = PATCH_CONTENT["dirt"]["enemies"]["Rock Sprite"]
                            rng = random.Random(f"{patch.seed}:Rock Sprite")
                            patch.enemies["Rock Sprite"] = round(rng.uniform(lo, hi), 3)
        self.met = set()                    # enemies ever encountered
        self.noticed = set()                # items ever spotted, not taken

        # PLACEHOLDER stats. Clest fights (HP/SP), Pine keeps (HP/MP).
        self.mods = mods.Mods()      # skills/specs/gear hook in here
        self.clest = combat.Seeker("Clest", "Seeker", self)
        self.pine = combat.Fighter("Pine", "Keeper", atk=4, defense=2,
                                   spd=8, HP=80, MP=50)
        self.rng = random.Random(seed)
        self.clock = tui.game_clock
        self.clock.paused = True            # time only moves through actions
        self.clock.set(6 * 3600)            # day 1, 06:00

    def main_quest_info(self):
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

    def start_by_city(self, city="The City"):
        """Begin on the edge patch whose exit leads to the city."""
        w = self.world
        for (x, y, side), target in w.area.exits.items():
            if target == city:
                for row in w.area.grid:          # forget the random start
                    for patch in row:
                        patch.seen = False
                w.x, w.y = x, y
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
                    if listed and self.knows_item(item):
                        out.append(((x, y), item))
                for enemy, rate in patch.enemies.items():
                    listed = enemy in patch.known_enemies or rules.revealed(
                        rules.enemy_stars(rate), patch.explored, self.mods)
                    if listed and enemy in self.met:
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
    STAGES = [(0, "Night"), (4, "Dawn"), (6, "Morning"), (12, "Afternoon"),
              (17, "Dusk"), (19, "Night")]

    def stage(self):
        h = int(self.clock.now()) % 86400 // 3600
        name = "Night"
        for start, n in self.STAGES:
            if h >= start:
                name = n
        return name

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
                "patch": self.world.here.kind}

    @property
    def spot(self):
        w = self.world
        return w.area.name, w.x, w.y

    @property
    def camped(self):
        return self.spot in self.camps


def stars(n, slots=5):
    return "●" * n + "·" * (slots - n)


def describe_patch(game, area, x, y, styled=False, show_explored=True):
    """(summary, details) for a patch. Only known names show rarity.
    Discovery and abundance still obey the existing reveal thresholds.
    styled=True returns color-aware lines for the terminal panels."""
    patch = area.patch(x, y)
    if not patch.seen:
        lines = [tui.DetailLine("Not discovered yet.", "gray")]
        return "Unexplored patch", lines if styled else lines[0].text
    if area.civilized:
        lines = [tui.DetailLine("A town. Services come later.", "gray")]
        return area.name, lines if styled else lines[0].text
    rules.regrow(patch, game.clock.now(), game.mods)
    summary = f"{patch.kind.title()} patch"
    if (area.name, x, y) in game.camps:
        summary += " · camp"
    explored = patch.explored

    hidden = "?????"       # found here, but abundance not revealed yet
    lines = []
    if show_explored:
        lines.append(tui.DetailLine(f"Explored: {round(explored * 100)}%", "gray"))
        lines.append(tui.DetailLine(""))
    lines.append(tui.DetailLine("Resources", "yellow", bold=True))
    shown = 0
    for item, most in patch.max_resources.items():
        open_ = rules.revealed(rules.resource_stars(most), explored, game.mods)
        if not open_ and item not in patch.known_resources:
            continue
        shown += 1
        known = game.knows_item(item)
        n = rules.resource_stars(patch.resources.get(item, 0))
        value = (stars(n) if n else "depleted") if open_ else hidden
        color = tui.rarity_color(ITEMS[item][1]) if known else "gray"
        lines.append(tui.DetailLine(item if known else "???", color, value=value))
    if not shown:
        lines.append(tui.DetailLine("Nothing found yet", "gray"))

    lines.append(tui.DetailLine(""))
    lines.append(tui.DetailLine("Enemies", "bright_red", bold=True))
    shown = 0
    for enemy, rate in patch.enemies.items():
        n = rules.enemy_stars(rate)
        open_ = rules.revealed(n, explored, game.mods)
        if not open_ and enemy not in patch.known_enemies:
            continue
        shown += 1
        known = enemy in game.met
        rarity = combat.ENEMIES[enemy].get("rarity", "Common")
        color = tui.rarity_color(rarity) if known else "gray"
        lines.append(tui.DetailLine(enemy if known else "???", color,
                                    value=stars(n) if open_ else hidden))
    if not shown:
        lines.append(tui.DetailLine("Nothing seen yet", "gray"))
    for (ex, ey, side), target in area.exits.items():
        if (ex, ey) == (x, y):
            lines.append(tui.DetailLine(f"Exit {side} to {target}", "cyan"))
    if styled:
        return summary, lines
    return summary, "\n".join(line.text + ("  " + line.value if line.value else "")
                               for line in lines)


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

    ACT_W = 18          # actions menu width
    MAX_W = 132         # don't stretch small text across ultrawide terminals
    MAX_H = 38          # keep the HUD cohesive on very tall terminals

    def __init__(self, scr, game):
        self.scr = scr
        self.game = game
        game._autosave = self.autosave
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
        self.patch = tui.Panel(
            scr, 0, 0, 1, 1, title="This patch", border="round",
            border_color="gray",
            layout=lambda c, r: self._cols(c, r)["patch"],
            on_draw=lambda p: self.draw_patch(p))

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
        iw = self.info_w(fw)
        info_x = fx + fw - iw - 2
        ax, ay = fx + 2, fy + 3
        mid_x = ax + self.ACT_W + 1
        mid_w = max(2, info_x - 1 - mid_x)
        party_w = max(1, min(mid_w - 2, max(14, min(28, round(mid_w * 0.42)))))
        return {
            "frame": (fx, fy, fw, fh),
            "info": (info_x, fy + 1, iw, fh - 2),
            "header": (ax, fy + 1, info_x - ax - 1, 2),
            "actions": (ax, ay, self.ACT_W, fh - 4),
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
        kind = "city" if g.city else "town" if w.area.civilized else f"{w.here.kind} patch"
        title = f"{g.city or w.area.name}  ·  {kind}"
        if g.camped:
            title += "  ·  camp here"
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

    def draw_patch(self, p):
        g, w = self.game, self.game.world
        title = g.city or "This patch"
        if p.title != title:
            p.set_title(title)
        p.clear_content()
        p.bars = []
        if g.city:
            p.text("Streets, stalls and people.", fg="gray", align="center")
            return
        # The label and its dots share a readable, bounded measure rather
        # than being pushed to opposite ends of a very wide card.
        width = min(38, p.iw - 2) if p.iw >= 23 else p.iw
        col = max(0, (p.iw - width) // 2)
        _, details = describe_patch(g, w.area, w.x, w.y,
                                    styled=True, show_explored=False)
        rows = [part for line in details for part in line.wrap(width)]
        # Top-align the content so new discoveries do not move the headings.
        # Add breathing room only when it won't hide an enemy or exit.
        row = 1 if len(rows) + 3 < p.ih else 0
        if not w.area.civilized:
            pct = f"{round(w.here.explored * 100)}%"
            tui.DetailLine("Explored", "gray", value=pct).draw(p, row, col=col, width=width)
            p.bar(row + 1, w.here.explored * 100, 100, fg="green",
                  show_value=False, col=col, width=width)
            row += 2
            if row + len(rows) < p.ih:
                row += 1
        for i, part in enumerate(rows):
            if part.text.startswith("Exit ") and row + len(rows) - i < p.ih:
                row += 1
            if row >= p.ih:
                break
            if part.bold and width >= len(part.text) + 6:
                # Subtle rules define distinct sections without new boxes.
                gap = (width - len(part.text) - 2) // 2
                p.write(row, "─" * gap, fg="#555555", col=col)
                p.write(row, "─" * (width - gap - len(part.text) - 2),
                        fg="#555555", col=col + gap + len(part.text) + 2)
            part.draw(p, row, "center" if part.bold else "left", col, width)
            row += 1

    def refresh(self):
        with self.scr.lock:
            self.draw_header(self.header)
            for panel, who in zip(self.members,
                                  (self.game.clest, self.game.pine)):
                self.draw_member(panel, who)
            self.draw_patch(self.patch)
            self.info.refresh()
            self.scr.render()

    def place_left(self, cols, rows, w, h):
        """Center popups in the space left of the info panel."""
        x, y, room, height = self._cols(cols, rows)["left"]
        return x + max(0, (room - w) // 2), y + max(0, (height - h) // 2)

    # ---- menus
    def allowed(self, action):
        """Quests can switch actions off for a while (action.allowed)."""
        return self.game.mods.apply("action.allowed", True,
                                    {"action": action})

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
            desc="Cook, craft and rest." if g.camped
            else f"Set up camp here.",
            details="" if g.camped else
            f"Costs {CAMP_WOOD} wood. You have {g.bag.count('Wood')}.\n"
            "Camps might not be there when you come back.")
        return [
            gate(tui.Option("Explore", self.explore,
                            desc="Search the patch.",
                            details=self.explore_details()), "explore"),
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
            gate(camp, "camp"),
        ] + common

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
                 place=place or self.place_left)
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
                       place=place or self.place_left)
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
        patch = g.world.here
        rules.regrow(patch, g.clock.now(), g.mods)
        stage_before = g.stage()
        ctx = g.context()
        ctx["activity"] = kind
        ctx["target"] = target
        ctx["enemies"] = list(patch.enemies)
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
                found[item] = found.get(item, 0) + n
                patch.known_resources.add(item)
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
                border_color=color, timer_fg=color, place=self.place_left)
            if not keep_going:
                break

        share = done_at / total               # partial progress if cut short
        patch.explored = min(1.0, patch.explored + gain * share)
        if kind == "explore":
            patch.explores += 1
        for item, n in found.items():
            g.bag.add(item, n)
        pct = round(gain * share * 100)
        mapped = [tui.ReportLine("Mapped", "green" if pct else "gray",
                                 value=f"+{pct}%")]
        gained = [tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]),
                                 value=f"+{n}") for item, n in found.items()]
        if kind == "forage" and not found:
            gained.append(f"No {target.lower()} found.")
        discoveries = [tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]))
                       for item in sorted(spotted - set(found))]
        encounters = []
        loot = {}
        for enemy, (outcome, drops) in zip(met, outcomes):
            result, color, _ = self.battle_lines(enemy, outcome, drops)
            encounters.append(tui.ReportLine(enemy, color, value=result))
            if outcome == "lose":
                encounters.append("Clest collapsed. Pine hauled her somewhere safe.")
            for item, n in drops.items():
                loot[item] = loot.get(item, 0) + n
        if kind == "hunt" and not met:
            encounters.append(f"No sign of {'anything' if target == '???' else target}.")
        loot_lines = [tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]),
                                    value=f"+{n}") for item, n in loot.items()]
        if any(outcome == "win" for outcome, _ in outcomes) and not loot_lines:
            loot_lines.append("Nothing dropped.")
        lines = tui.report_groups(
            ("Exploration", mapped), ("Gathered", gained),
            ("Spotted", discoveries), ("Encounters", encounters),
            ("Loot", loot_lines), ("Recovery", g.heal_lines()),
            ("Time", self.time_lines(done_at, stage_before)))
        title, color = word.title(), "green"
        if kind == "hunt" and outcomes:
            # a hunt's report is titled by how the fight went
            title, color, _ = self.battle_lines(met[-1], *outcomes[-1])
        tui.report(self.scr, lines, title=title, border_color=color,
                   timer_fg=color, place=self.place_left)
        self.refresh()

    @staticmethod
    def battle_lines(enemy, outcome, drops):
        """(title, color, lines) describing one fight."""
        if outcome == "win":
            got = [tui.ReportLine(item, tui.rarity_color(ITEMS[item][1]),
                                  value=f"+{n}") for item, n in drops.items()]
            return "Victory", "green", tui.report_groups(
                ("Encounter", [tui.ReportLine(enemy, "green", value="Defeated")]),
                ("Loot", got or ["Nothing dropped."]))
        if outcome == "run":
            return "Escaped", "yellow", [f"Ran from a {enemy}"]
        return "Defeat", "red", [f"Lost to a {enemy}",
                                 "Clest collapsed. Pine hauled her "
                                 "somewhere safe."]

    def fight(self, enemy_name):
        """Run a battle in place of the party/patch panels."""
        g = self.game
        enemy = combat.make_enemy(enemy_name, g.rng,
                                    AREA_LEVELS.get(g.world.area.name))
        # hide everything except the frame, header and info panel
        # (that includes any open Hunt/Forage menus underneath)
        keep = {self.bg, self.header, self.info}
        hidden = [l for l in self.scr.layers if l not in keep and l.visible]
        for p in hidden:
            p.visible = False
        self.scr.invalidate()              # clear the old screen entirely
        battle = combat.Battle(g, enemy)
        screen = combat.BattleScreen(self.scr, self, battle)
        result = screen.run()
        screen.close()
        for p in hidden:
            p.visible = True
        self.scr.invalidate()
        self.refresh()
        drops = {}
        if result == "win":
            drops = battle.roll_drops()
            for item, n in drops.items():
                g.bag.add(item, n)
            g.event("drop", enemy=enemy_name, drops=drops)
        elif result == "lose":
            g.clest.stats["HP"][0] = 1          # PLACEHOLDER consequence
        g.save_now()
        self.refresh()
        return result, drops            # the activity's report shows these

    def explore(self):
        patch = self.game.world.here
        if patch.explored >= 1.0 and not any(
                n for i, n in patch.resources.items()
                if ITEMS[i][1].lower() in rules.FIND["rarities"]):
            tui.notify(self.scr, "There's nothing left to find here.")
            return
        self.activity("exploring", "explore")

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

    def hunt(self):
        area = self.game.world.area
        names = area.known_enemies or ["???"]
        mult = rules.FOCUS["encounter"]

        def pick(name):
            def run():
                self.activity("hunting", "hunt", name)
                return -1
            return run

        tui.Menu(self.scr, 6, 7, 20, len(names) + 3, title="Hunt",
                 layout=self.popup_layout(6, 7, 20, len(names) + 3),
                 border_color="red", desc_panel=self.info,
                 options=[tui.Option(
                     n, pick(n),
                     desc="Something lives here..." if n == "???"
                     else f"Hunt {n}.",
                     details="Look for whatever's around." if n == "???"
                     else f"{mult:g}x as likely to find it; other creatures "
                          f"are ignored. Explores a third as much.")
                     for n in names] +
                 [tui.Option("Back", lambda: -1, desc="Never mind.")]).run()

    def travel(self):
        g = self.game

        def on_travel(panel, kind, value):
            # quests can rule out destinations (travel.allowed): those can
            # still be picked on the map, enter just refuses
            to = (g.world.area.name, *value) if kind == "patch" else value
            if not g.mods.apply("travel.allowed", True,
                                {"to": to, "pond": getattr(g, "pond", None)}):
                tui.sfx("error")
                return
            question = (f"Travel {panel.pick}?" if kind == "patch"
                        else f"Travel to {value}?")
            if not tui.confirm(self.scr, question):
                return
            where = (f"Headed {panel.pick}." if kind == "patch"
                     else f"Reached {value}.")
            def arrive():
                if kind == "patch":
                    g.world.move(panel.pick)
                elif value in CITIES:
                    g.city = value           # no patches: just its services
                    panel.done = True
                else:
                    g.world.change_area(value)
                with self.scr.lock:
                    panel.pick = None
                    panel._fit()
                    panel.draw_map()

            self.timed("traveling", COST["travel"], 0.8, report=[where],
                       then=arrive)
            if self.check_quests():          # the story caught up: close the
                panel.done = True            # map so the talk can be seen

        worldmap.MapPanel(
            self.scr, g.world, on_travel=on_travel, info=self.info,
            bounds=lambda c, r: self._cols(c, r)["map"],
            describe=lambda area, x, y: describe_patch(g, area, x, y,
                                                       styled=True)).run()
        return REBUILD

    def walk_city(self):
        """The city map is the city's screen. The Lotus opens the real
        Lotus screen; the gate leaves the city (the walk there already took
        the time). Inventory, Status and Journal are in the Actions panel
        off the map's left edge. Returns True to quit the game."""
        g = self.game
        left = []
        quit_ = []

        def progress():
            moved = self.check_quests()
            self.autosave()
            return bool(moved)

        def visit(key):
            g.city_visits[key] = g.city_visits.get(key, 0) + 1
            return progress()

        def lotus_place(scr, game, key):
            why = lotus.blocked(game)
            if not lotus.active(game) and why:
                tui.sfx("error")
                tui.report(scr, [why], title="Lotus", border_color="yellow")
                return
            tui.sfx("open")
            lotus.enter(scr, game, cook=self.cook, on_progress=progress)

        def silver(game):
            "F7: +1 silver"
            game.copper += lotus.SILVER
            tui.sfx("coin")

        def actions():
            opts = [o for o in self.menu_options() if o.selectable]
            return opts + [tui.Option(
                "Quit", lambda: quit_.append(1) if tui.confirm(
                    self.scr, "Quit the game?") else None,
                desc="Leave the game.")]

        city.run(self.scr, g, on_leave=lambda: left.append(1),
                 places={"lotus": lotus_place}, actions=actions,
                 hotkeys={"f7": silver}, stop=lambda: bool(quit_), on_visit=visit)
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
                   report=[f"Back out in {g.world.area.name}."],
                   then=lambda: setattr(g, "city", None))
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

    def hotkey(self, k, menu):
        """Keys that work on the main screen (for testing).
        F7: grant 1 silver.  F8: finish the current quest right away."""
        if k == "f7":
            self.game.copper += lotus.SILVER
            tui.sfx("coin")
            tui.toast(self.scr, "+1 silver (F7)", border_color="yellow")
        elif k == "f8":
            active = self.game.quests.active()
            if not active:
                tui.sfx("error")
                return True
            q = active[0]
            q.step = len(q.steps)               # skip whatever was left
            q.convo.seen = True
            self.game.quests.finish(q.id, self.game)   # its mods come off
            tui.sfx("quest")
            tui.toast(self.scr, f"Quest done: {q.title} (F8)",
                      border_color="green")
            if q.next:
                self.start_quest(q.next)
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
            moved = self.check_quests()
            self.autosave()         # after every action
            if moved and result is None:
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
                tui.toast(self.scr, f"Quest done: {q.title}",
                          border_color="green")
                if q.next:
                    self.start_quest(q.next)
            else:
                tui.sfx("quest_step")
                tui.toast(self.scr, f"Next: {q.now}", border_color="yellow")
        return moved

    def start_quest(self, id):
        first = not any(q.state != "locked"
                        for q in self.game.quests.quests.values())
        q = self.game.quests.start(id, self.game)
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
            mark = "✓ " if q.state == "done" else ""
            if q.state == "done":
                details = "Done."
            else:
                details = f"Current Objective\n\n{q.now or '?'}"
            return tui.Option(f"{mark}{q.title}",
                              lambda q=q: self.play_convo(q.title, q.convo),
                              desc=q.title, details=details)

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
            tui.TabbedMenu(self.scr, x, y, w, left_h,
                           [tui.Tab("Quests", quest_opts),
                            tui.Tab("Convos", talk_opts)],
                           title="Journal", border_color="yellow",
                           layout=lambda c, r: (self._cols(c, r)["left"][0],
                                                self._cols(c, r)["left"][1],
                                                min(40, self._cols(c, r)["left"][2]),
                                                self._cols(c, r)["left"][3]),
                           desc_panel=self.info).run()
        finally:
            self.info.align = "left"

    def look_map(self):
        g = self.game
        worldmap.MapBrowser(
            self.scr, g.world, info=self.info,
            bounds=lambda c, r: self._cols(c, r)["map"],
            describe=lambda area, x, y: describe_patch(g, area, x, y,
                                                       styled=True)).run()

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
            g.bag.take("Wood", CAMP_WOOD)
            g.camps.add(g.spot)
            self.timed("building", COST["build_camp"], 1.5,
                       report=["Camp is up."])
            return REBUILD

        def soon(what):
            return lambda: tui.notify(self.scr, f"{what} isn't built yet.",
                                      title=what)

        tui.Menu(self.scr, 6, 8, 16, 6, title="Camp", border_color="cyan",
                 desc_panel=self.info, options=[
                     tui.Option("Cook", self.cook,
                                desc="Pine cooks with what you have.",
                                details="Raw things in, food out. "
                                        "Each recipe has its own time."),
                     tui.Option("Craft", soon("Crafting"),
                                desc="Make things from materials."),
                     tui.Option("Rest", self.rest,
                                desc="Sleep a few hours, recover.",
                                details="Takes 3 to 5 hours. Both of you "
                                        "recover 5% of every bar per hour "
                                        "(2% when just going about)."),
                     tui.Option("Back", lambda: -1, desc="Leave the camp menu."),
                 ]).run()

    def rest(self):
        """Rest 3 to 5 hours: every bar comes back 5% an hour (not the
        usual 2%)."""
        g = self.game
        hours = g.rng.randint(*g.REST_HOURS)
        stage_before = g.stage()
        g.resting = True
        try:
            self.timed("resting", hours * 60, 2.0)
        finally:
            g.resting = False
        lines = tui.report_groups(
            ("Recovery", g.rest_lines() + g.heal_lines() or ["No recovery needed."]),
            ("Time", self.time_lines(hours * 60, stage_before)))
        tui.report(self.scr, lines, title="Rest", place=self.place_left)
        self.refresh()
        return REBUILD

    def can_make(self, food):
        """How many of a recipe the bag has ingredients for."""
        needs = RECIPES[food]["needs"]
        return min(self.game.bag.count(i) // n for i, n in needs.items())

    def recipe_info(self, food):
        g = self.game
        r = RECIPES[food]
        _, item_rarity, desc = ITEMS[food]
        lines = [f"Recipe rarity: {r['rarity']}", "", "Needs:"]
        for item, n in r["needs"].items():
            lines.append(f"  {n} {item}  (have {g.bag.count(item)})")
        lines += ["", f"Can make: {self.can_make(food)}",
                  "", f"Makes: {food}", desc, "",
                  f"{RECIPES[food].get('minutes', COST['cook'])} min each."]
        return "\n".join(lines)

    def cook(self):
        """The cooking screen: recipes | the fire | recipe info."""
        g = self.game
        scr = self.scr

        def geom(c, r):
            side = max(23, min(30, (c - 4) // 4))
            x, y, w, h = 1, 1, c - 2, r - 2
            return {"frame": (x, y, w, h),
                    "list": (x + 1, y + 1, side, h - 2),
                    "info": (x + w - 1 - side, y + 1, side, h - 2),
                    "mid": (x + 1 + side, y + 1, w - 2 - 2 * side, h - 2)}

        frame = tui.Panel(scr, 0, 0, 1, 1, title="Cook", border="double",
                          border_color="yellow",
                          layout=lambda c, r: geom(c, r)["frame"])
        info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Recipe", footer=g.main_quest_info,
                             layout=lambda c, r: geom(c, r)["info"])
        fire = tui.Panel(scr, 0, 0, 1, 1, border=None,
                         layout=lambda c, r: geom(c, r)["mid"])
        cols, rows = scr.size()
        _, _, mw, mh = geom(cols, rows)["mid"]
        scale = 2 if mw >= 66 and mh >= 34 else 1     # a bigger fire if it fits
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
                rarity=r["rarity"], desc=food,
                details=self.recipe_info(food))

        def above_fire(c, r, w, h):
            """Popups sit over the middle, ending where the fire starts."""
            x, y, mw, mh = geom(c, r)["mid"]
            fire_top = y + mh - fire_h[0]
            return x + max(0, (mw - w) // 2), max(1, fire_top - h)

        def cook_it(food):
            most = self.can_make(food)
            if not most:
                tui.sfx("error")
                tui.notify(scr, "Not enough ingredients.", title="Cook")
                return None
            info.show(f"Cook how many {food}?",
                      "up/down: amount (wraps around)\nenter: cook\n"
                      "esc: back\n\n" + self.recipe_info(food))
            def ticker_box(c, r):
                # centered in the space above the fire
                x, y, w, h = geom(c, r)["mid"]
                band = max(4, h - fire_h[0])
                return x, y + (band - 4) // 2, w, 4

            ticker = tui.NumberTicker(
                scr, 0, 0, 1, 1, 1, most, value=1, label=food,
                layout=ticker_box)
            n = ticker.run()
            scr.render()
            if not n:
                info.show(food, self.recipe_info(food))
                return None
            for item, k in RECIPES[food]["needs"].items():
                g.bag.take(item, k * n)
            g.bag.add(food, n)
            g.cooked[food] = g.cooked.get(food, 0) + n
            tui.sfx("coin")
            each = RECIPES[food].get("minutes", COST["cook"])
            self.timed("cooking", each * n, 1.0 + 0.3 * n,
                       report=[tui.ReportLine(food, tui.rarity_color(ITEMS[food][1]),
                                              value=f"+{n}")], place=above_fire)
            # amounts changed: rebuild the rows
            menu.options = [option(f) for f in RECIPES]
            menu.draw()
            info.show(food, self.recipe_info(food))
            return None

        menu = tui.Menu(scr, 0, 0, 1, 1, [option(f) for f in RECIPES],
                        title="Recipes", border_color="cyan",
                        desc_panel=info,
                        layout=lambda c, r: geom(c, r)["list"])
        menu.run()
        for p in (fire, info, frame):
            p.close()
        scr.invalidate()
        self.refresh()
        return -1      # back out of the camp menu so the story can go on

    # ---- both
    def inventory(self):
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
        tui.TabbedMenu(self.scr, x, y, w, h, tabs, title="Bag",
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

    def _item_cells(self, item):
        """16x16 picture for an item: images/items/<name>.png, else the
        generic one for its class (generic<Class>.png, in images/items/ or
        images/)."""
        import icons
        import pixelart
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "images")
        kind = ITEMS.get(item, ("",))[0].replace(" ", "")
        for path in (os.path.join(here, "items", icons.slug(item) + ".png"),
                     os.path.join(here, "items", f"generic{kind}.png"),
                     os.path.join(here, f"generic{kind}.png")):
            if os.path.exists(path):
                img = pixelart.load_animation(path).frames[0]
                img = self.multiply(img, ITEMS.get(item, ("", None))[1])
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
                fg = tui.rarity_color(ITEMS.get(item, ("", None, ""))[1])
                p.write(y + 1 + ph // 2, item[:w - 2].center(w - 2), fg=fg,
                        col=x + 1)

        def draw_stats(p, w):
            p.write(0, who.name, fg=color, bold=True, col=1)
            p.write(1, f"{who.role}  ·  Level {who.level}", fg="gray", col=1)
            row = 3
            barw = max(6, w - 3)
            for stat, (now, most) in who.stats.items():
                fg = {"HP": "green", "SP": "yellow", "MP": "cyan"}.get(stat)
                p.write(row, f"{stat}", fg="gray", col=1)
                p.write(row, f"{now}/{most}", fg="gray",
                        col=max(1, w - 1 - len(f"{now}/{most}")))
                p.bar(row + 1, now, most, fg=fg, show_value=False,
                      width=barw, col=1)
                row += 3
            p.write(row, "Base stats", fg=color, col=1)
            row += 1
            if hasattr(who, "attrs"):                # Clest: attributes
                for a, v in who.attrs.items():
                    p.write(row, a, fg=weapons.ATTR_COLORS[a], col=1)
                    p.write(row, str(v), fg=weapons.ATTR_COLORS[a],
                            col=max(1, w - 1 - len(str(v))))
                    row += 1
                row += 1
                p.write(row, "Weapon", fg="gray", col=1)
                wn = who.weapon.name
                p.write(row, wn, col=max(1, w - 1 - len(wn)))
                row += 1
                rows_ = (("Attack", who.atk), ("Speed", who.spd))
            else:
                rows_ = (("Attack", who.atk), ("Defense", who.defense),
                         ("Speed", who.spd))
            for label, value in rows_:
                if isinstance(value, float):
                    value = round(value, 1)
                    value = int(value) if value == int(value) else value
                p.write(row, label, fg="gray", col=1)
                p.write(row, str(value), col=max(1, w - 1 - len(str(value))))
                row += 1
            row += 1
            for tag in g.buff_tags(who.name):
                p.write(row, tag, fg="green", col=1)
                row += 1
            if who is g.clest:
                p.write(row, f"Copper  {g.copper}", fg="yellow", col=1)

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
                    winfo.show(item, f"Slot: {slot}\nClass: {kind}\n"
                                     f"Rarity: {rarity}\n\n{desc}")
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
            if old:
                g.bag.add(old)
            g.bag.take(item)
            gear[slot] = item
            g.save_now()
            tui.sfx("select")

        def take_off(slot):
            item = gear.pop(slot, None)
            if item:
                g.bag.add(item)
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
                                       rarity=ITEMS[i][1], desc=ITEMS[i][2])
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

def start_menu(scr):
    """Continue the saved run, or start a new one. Returns a Game, or None
    to quit."""
    import saving
    if not saving.exists():
        return Game(os.environ.get("CP_SEED"))      # CP_SEED replays a world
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
                 title="Clest & Pine", border_color="yellow",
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
            saving.erase()
            return Game(os.environ.get("CP_SEED"))


def main():
    try:
        import sound
        sound.init()
        sound.attach(tui)
    except Exception:
        pass
    with tui.Terminal() as scr:
        game = start_menu(scr)
        if game is not None:
            GameScreen(scr, game).run()


if __name__ == "__main__":
    main()
