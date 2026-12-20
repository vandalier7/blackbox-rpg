"""
weapons.py - Clest's attributes and weapons (see COMBAT_DESIGN.md).

Only what the owner has decided is here. Anything still undecided is left
out or switched off, and says so where it would go.

Attributes (the only four the player allocates): BRU, DEX, VIT, TEN.
    MaxHP   = 50 + VIT * 5
    MaxSP   = 50 + TEN * 5
    BaseDEF = VIT * 0.2
    BaseRES = TEN * 0.5          (percentage points)
    BaseEVA = DEX
    BaseSPD = DEX / 5 + 5          (FinalSPD adds the weapon's SPD modifier)
All four start at 10 and a level gives 3 points to spend.

Every weapon item owns its own calculations: ATK from the attributes, and
an accuracy rating from the attributes. There is
no shared weapon formula; two weapons of one class may differ. ATK keeps its
fraction (the owner's examples show 22.5); damage rounds DOWN at the end.
ACC and EVA are opposing scores; hit probability = ACC / (ACC + EVA).

To add a weapon: add a Weapon(...) to WEAPONS under the item's name.
"""

import math

ATTRS = ("BRU", "DEX", "VIT", "TEN")
ATTR_NAMES = dict(zip(ATTRS, ("Brutality", "Dexterity", "Vitality", "Tenacity")))
ATTR_COLORS = dict(zip(ATTRS, ("bright_red", "bright_yellow", "bright_green", "bright_blue")))
START_ATTR = 10
POINTS_PER_LEVEL = 3
SKILL_POINTS_PER_LEVEL = 1    # COMBAT_DESIGN: 1 Skill Point per Pine level


# ---------------------------------------------------------------- derived

def max_hp(attrs):
    return 50 + attrs["VIT"] * 5


def max_sp(attrs):
    return 50 + attrs["TEN"] * 5


def base_def(attrs):
    return attrs["VIT"] * 0.2


def base_res(attrs):
    """Resistance in percentage points; retain fractional values."""
    return attrs["TEN"] * 0.5


def base_eva(attrs):
    return float(attrs["DEX"])


def hit_probability(accuracy, evasion):
    """Opposing ratings, not percentages. Zero accuracy cannot hit."""
    accuracy = max(0.0, float(accuracy))
    evasion = max(0.0, float(evasion))
    return accuracy / (accuracy + evasion) if accuracy else 0.0


def base_spd(attrs):
    return attrs["DEX"] / 5 + 5


# ---------------------------------------------------------------- weapons

class Weapon:
    """One weapon item. atk(attrs) and accuracy(attrs) are its own
    functions. spd is its modifier to final SPD. special is the name of an
    effect it has (None for most); effects live in combat.py."""

    def __init__(self, name, cls, atk, accuracy, spd=0, special=None):
        self.name, self.cls = name, cls
        self.atk = atk
        self.accuracy = accuracy
        self.spd = spd
        self.special = special


def _acc(base, mult):
    """The common ACC rating shape: Base + DEX * mult."""
    return lambda a: float(base + a["DEX"] * mult)


# The ten class baselines (the owner's current working values). An item of
# the same name uses them; give a new item its own functions to differ.
WEAPONS = {w.name: w for w in [
    Weapon("Barehanded", "Barehanded", lambda a: a["BRU"],
           _acc(90, 1.5), 0),
    Weapon("Sword", "Sword", lambda a: a["BRU"] * 1.5 + 5,
           _acc(90, 1.5), -1),
    Weapon("Greatsword", "Greatsword", lambda a: a["BRU"] * 2 + 8,
           _acc(85, 1.0), -3),
    Weapon("Axe", "Axe", lambda a: a["BRU"] * 1.75 + 5,
           _acc(85, 1.0), -2),
    Weapon("Dagger", "Dagger", lambda a: a["BRU"] * 0.5 + a["DEX"] + 3,
           _acc(90, 2.0), 1),
    Weapon("Dual Blades", "Dual Blades",
           lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.0 + 3, _acc(85, 2.0), 1),   # was BRU x0.2 + DEX x1.5, SPD +3 (2026-12-18: DEX too strong, BRU builds stuck)
    Weapon("Spear", "Spear",
           lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.5 + 8, _acc(85, 1.5), -4),   # was DEX x2 + 5 (2026-12-18)
    # Opening Advantage: not built, its trigger isn't decided yet
    Weapon("Bow", "Bow", lambda a: a["DEX"] * 2.0 + 8, _acc(70, 2.0), -2,   # was DEX x2.5 + 3 (2026-12-18)
           special="Opening Advantage"),
    Weapon("Staff", "Staff",
           lambda a: a["BRU"] * 0.5 + a["DEX"] * 0.5 + a["TEN"] + 3,
           _acc(90, 1.0), 0),
    Weapon("Hammer", "Hammer", lambda a: a["BRU"] + a["TEN"] + 5,
           _acc(80, 1.0), -2),
]}


def weapon_for(item):
    """The Weapon for an equipped item name (nothing equipped = fists)."""
    return WEAPONS.get(item) or WEAPONS["Barehanded"]


def floor(x):
    """Damage and derived numbers always round down."""
    return int(math.floor(x + 1e-9))


# Inventory descriptions for the starting weapons.
ITEMS = {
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
}
