"""
humans.py - people who fight: bandits, poachers, deserters, hedge mages.

Humans are not sprites. Sprites wait to be found; humans come for you:
  - every human fight opens with a warning line, then an ambush roll.
    Clest may hear them coming (DEX, and how well she knows the patch);
    if not, the human gets a free turn before the first round.
  - they are rarer than sprites, but they carry coin and gear (weapons
    and armor by name), sometimes pre-enchanted (enchanting.pre_enchant,
    built separately; skipped if it isn't there).
  - they scale with the area (HUMAN_LEVELS, or the area's AREA_LEVELS).
  - they never show up in the Lush Expanse, never in villages, and not at
    all until the story introduces them (story quest "strangers").
  - they can't be hunted: they find you.

Scripted fights (story, side quests) go through GameScreen.fight(name,
ambush=..., opening=...): ambush=None rolls as usual, True forces the
free hit, False gives none (a rescue, where they're busy with someone
else).

All numbers are PLACEHOLDERS.
"""

import importlib

import combat
import rules

COIN = "Copper"            # the drops key for coin (added to Game.copper)

from enemies.catalog import HUMANS

COIN_PER_LEVEL = 2          # copper on top of "coin", per level
PRE_ENCHANT_CHANCE = 0.30   # a gear drop comes pre-enchanted
HEX_EVERY = 3               # Hedge Mage: hex on its 1st, 4th, 7th... turn
HEX_TURNS = 2

from enemies.spawns import HUMAN_LEVELS, HUMAN_SPAWNS

NO_HUMANS = {"Lush Expanse"}     # the tutorial stays sprites only

# The ambush: chance that Clest hears them in time.
AMBUSH = {"base": 0.10, "per_dex": 0.02, "explored": 0.25, "max": 0.70}
WARNINGS = {
    "Bandit": "Footsteps, close behind...",
    "Poacher": "A bowstring creaks in the brush...",
    "Deserter": "Armor clinks somewhere behind you...",
    "Hedge Mage": "Someone is muttering nearby...",
}

# Village patches: a hearth that's always lit (a camp you never build),
# no enemies, nothing to find. Name per area, for the story and the map.
VILLAGE = "village"
VILLAGE_COLORS = ["#c9a26b", "#b48f5c", "#d8b47c"]
VILLAGES = {
    "Looming Forest": "Fernhold",
    "Mucky Swamp": "Stillwater",
    "Charred Hillside": "Cinderwick",
}


def is_human(name):
    return bool(combat.ENEMIES.get(name, {}).get("human"))


def install():
    """Add the humans to combat.ENEMIES and wrap the battle once."""
    for name, data in HUMANS.items():
        combat.ENEMIES[name] = dict(data, human=True)
        rules.HUMANS.add(name)
    _wrap_battle()


# ---------------------------------------------------------------- spawning

def levels_for(area, area_levels=None):
    """The level band a human fights at in this area."""
    return (area_levels or {}).get(area) or HUMAN_LEVELS.get(area) or (2, 4)


def spawn(area, patch, rng):
    """populate hook: humans for a fresh wild patch (rolled from their
    own seed so the sprites' rolls don't change)."""
    if area.name in NO_HUMANS or patch.kind == VILLAGE:
        return
    for name, (lo, hi) in HUMAN_SPAWNS.get(area.name, {}).items():
        if name in combat.ENEMIES:
            patch.enemies[name] = round(rng.uniform(lo, hi), 3)




# ---------------------------------------------------------------- ambush

def dodge_chance(game):
    """How likely Clest hears them in time: DEX and knowing the patch."""
    dex = game.clest.effective_attrs().get("DEX", 0)
    explored = 0.0 if game.city else game.world.here.explored
    chance = AMBUSH["base"] + dex * AMBUSH["per_dex"] + explored * AMBUSH["explored"]
    chance = game.mods.apply("human.dodge", chance, game.context())
    return max(0.0, min(AMBUSH["max"], float(chance)))


def opening(game, name, ambush=None, text=None):
    """(kind, lines) for the start of a fight. kind: "ambush" (they get a
    free turn), "spotted" (Clest heard them) or None (a normal start)."""
    lines = [(text, combat.QUIET)] if text else []
    if ambush is False:
        return None, lines
    lines.insert(0, WARNINGS.get(name, "Someone is coming..."))
    if ambush is None:
        ambush = game.rng.random() >= dodge_chance(game)
    if ambush:
        lines.append(f"AMBUSH!\n{name} strikes first!")
        return "ambush", lines
    lines.append(("Clest hears them coming\nand turns in time!", combat.OURS))
    return "spotted", lines


# ---------------------------------------------------------------- loot

def loot(game, enemy, rng):
    """Coin and at most one piece of gear for a beaten human."""
    data = combat.ENEMIES.get(enemy.name, {})
    got = {}
    lo, hi = data.get("coin", (0, 0))
    coin = rng.randint(lo, hi) + COIN_PER_LEVEL * max(0, enemy.level - 1)
    if coin > 0:
        got[COIN] = coin
    for item, chance in data.get("gear", {}).items():
        if rng.random() < chance:
            got[maybe_enchant(game, item, rng)] = 1
            break
    return got


def maybe_enchant(game, item, rng):
    """A gear drop, pre-enchanted now and then if enchanting exists."""
    if rng.random() >= PRE_ENCHANT_CHANCE:
        return item
    try:
        enchanting = importlib.import_module("enchanting")
    except ImportError:
        return item
    fn = getattr(enchanting, "pre_enchant", None)
    if not fn:
        return item
    return fn(game, item, rng) or item


# ---------------------------------------------------------------- battle

_wrapped = False


def _wrap_battle():
    global _wrapped
    if _wrapped:
        return
    _wrapped = True
    Battle = combat.Battle
    plain_turn, plain_drops = Battle.enemy_turn, Battle.roll_drops

    def enemy_turn(self):
        e = self.enemy
        if e.name == "Hedge Mage" and e.alive:
            self.hedge_turns = getattr(self, "hedge_turns", 0) + 1
            if (self.hedge_turns - 1) % HEX_EVERY == 0 and \
                    not self.statuses.has(self.clest, "Exposed"):
                self.statuses.add("Exposed", self.clest, HEX_TURNS, "own")
                self.say(f"{e.name} casts a hex!\nClest is Exposed.",
                         "alert", combat.THEIRS)
                return None
        return plain_turn(self)

    def roll_drops(self):
        got = plain_drops(self)
        if is_human(self.enemy.name):
            for item, n in loot(self.game, self.enemy, self.rng).items():
                got[item] = got.get(item, 0) + n
        return got

    Battle.enemy_turn, Battle.roll_drops = enemy_turn, roll_drops


install()
