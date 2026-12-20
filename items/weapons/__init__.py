"""
items.weapons - Clest's attributes and weapons (see COMBAT_DESIGN.md).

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

from .base import Weapon, _acc
from . import barehanded, sword, greatsword, axe, dagger, dual_blades, spear, bow, staff, hammer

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


# Keep the original order of the registry, inventory and crafting menus.
_BASE = (barehanded, sword, greatsword, axe, dagger, dual_blades, spear, bow, staff, hammer)
WEAPONS = {m.STARTER.name: m.STARTER for m in _BASE}

# PLACEHOLDER weapons, one per class (Barehanded is not an item).
_STARTERS = (dagger, sword, greatsword, axe, dual_blades, spear, bow, staff, hammer)
ITEMS = {name: data for m in _STARTERS for name, data in m.ITEMS.items()}

# (Weapon, rarity, shop price in copper or None, shop tab, description)
_CRAFTABLE = (sword, dagger, dual_blades, hammer, axe, spear, bow, staff, greatsword)
NEW_WEAPONS = [row for m in _CRAFTABLE for row in m.NEW_WEAPONS]
SHOP_WEAPONS = [row for m in _CRAFTABLE for row in getattr(m, "SHOP_WEAPONS", ())]
WEAPONS.update({weapon.name: weapon for weapon, *_ in NEW_WEAPONS + SHOP_WEAPONS})

# Weapon recipes: weapon -> materials. PLACEHOLDER amounts.
WEAPON_RECIPES = {name: needs for m in _CRAFTABLE for name, needs in m.WEAPON_RECIPES.items()}

# special -> (chance per landed hit, what it does). Specials live in
# install_specials(); Opening Advantage is the Bow's own, still unbuilt.
SPECIALS = {
    "Barbed": {"chance": 0.20, "bleed_turns": 3},
    "Concussive": {"chance": 0.12},
    "Keen": {"crit": 0.08},
    "Searing": {"extra": 3},
    "Attuned": {"heal_mul": 1.25},
    "Lifebloom": {"heal": 2},
}

def weapon_for(item):
    """The Weapon for an equipped item name (nothing equipped = fists)."""
    return WEAPONS.get(item) or WEAPONS["Barehanded"]


def floor(x):
    """Damage and derived numbers always round down."""
    return int(math.floor(x + 1e-9))
