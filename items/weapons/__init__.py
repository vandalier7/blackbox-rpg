"""Weapon catalog and derived stats. See WEAPON_BALANCE.md."""

import math

from .base import Weapon, BASE_SPD, SPEED_SCALE, START_ATTR
from . import barehanded, sword, greatsword, axe, dual_blades, spear, bow, hammer
from .legends import LEGENDS

ATTRS = ("BRU", "DEX", "VIT", "TEN")
ATTR_NAMES = dict(zip(ATTRS, ("Brutality", "Dexterity", "Vitality", "Tenacity")))
ATTR_COLORS = dict(zip(ATTRS, ("bright_red", "bright_yellow", "bright_green", "bright_blue")))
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
    return 10.0


def hit_probability(accuracy, evasion):
    """Opposing ratings, not percentages. Zero accuracy cannot hit."""
    accuracy = max(0.0, float(accuracy))
    evasion = max(0.0, float(evasion))
    return accuracy / (accuracy + evasion) if accuracy else 0.0


def base_spd(attrs):
    return BASE_SPD


# Keep the original order of the registry, inventory and crafting menus.
_BASE = (barehanded, sword, greatsword, axe, dual_blades, spear, bow, hammer)
WEAPONS = {m.STARTER.name: m.STARTER for m in _BASE}
WEAPONS[dual_blades.BANDIT_KNIFE.name] = dual_blades.BANDIT_KNIFE

# PLACEHOLDER weapons, one per class (Barehanded is not an item).
_STARTERS = (sword, greatsword, axe, dual_blades, spear, bow, hammer)
ITEMS = {name: data for m in _STARTERS for name, data in m.ITEMS.items()}

# (Weapon, rarity, shop price in copper or None, shop tab, description)
_CRAFTABLE = (sword, dual_blades, hammer, axe, spear, bow, greatsword)
NEW_WEAPONS = [row for m in _CRAFTABLE for row in m.NEW_WEAPONS]
SHOP_WEAPONS = [row for m in _CRAFTABLE for row in getattr(m, "SHOP_WEAPONS", ())]
WEAPONS.update({weapon.name: weapon for weapon, *_ in NEW_WEAPONS + SHOP_WEAPONS + LEGENDS})

# Weapon recipes: weapon -> materials. PLACEHOLDER amounts.
WEAPON_RECIPES = {name: needs for m in _CRAFTABLE for name, needs in m.WEAPON_RECIPES.items()}

# special -> (chance per landed hit, what it does). Specials live in
# install_specials(); Opening Advantage is the Bow's own, still unbuilt.
SPECIALS = {
    "Barbed": {"chance": 0.20, "bleed_turns": 3},
    "Concussive": {"chance": 0.15},
    "Keen": {"crit": 0.08},
    "Searing": {"extra": 3},
    "Attuned": {"heal_mul": 1.25},
    "Lifebloom": {"heal": 2},
}

# Daggers and staves are gone (owner 2026-12-26): old name -> what it is now.
# Old saves are brought over by saving.renamed_weapons().
RENAMED = {
    "Dagger": "Dual Blades",
    "Staff": "Spear",
    "Sprite-Glass Staff": "Sprite-Glass Spear",
    "Lily Rod": "Lily Spear",
}


def weapon_for(item):
    """The Weapon for an equipped item name (nothing equipped = fists)."""
    return WEAPONS.get(item) or WEAPONS["Barehanded"]


def floor(x):
    """Damage and derived numbers always round down."""
    return int(math.floor(x + 1e-9))
