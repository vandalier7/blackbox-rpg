"""
testcontent/balance.py - the balancing pass over the test-build content.

Loaded LAST (after world, items, enemies), so every number here overrides
the content files without editing them. Each table says what it changes
and why; delete an entry to get the content file's original number back.
Measured with bots/testplay.py (ladder + journey). All still PLACEHOLDER.

Only test-build content is touched here. Proposed base-game changes
(game.py, combat.py, city.py, lotus.py) are listed in BALANCE_NOTES.md and
are NOT applied.
"""

import city
import combat
import weapons

# ------------------------------------------------------------------ enemies
# name -> {field: new value}. Fields as in combat.ENEMIES ("hp", "atk",
# "defense", "spd", "evasion", "accuracy", "sp", "resistance", "level").
#
# Made with `python bots/testplay.py tune`: one multiplier on HP and ATK
# per enemy so that, against a party one Pine level under the area's band
# (how the journey bots arrive; Pine lv 1 in old areas), with shop gear
# and no Clest skills or battle items:
#   normal enemies cost Clest about 20% of her HP per fight in the old
#   areas, rising to 35% in Cinder Caldera (old Lush sprites: 10-29%);
#   minibosses (fought at full HP, Pine with Ward) win about 75% of the time.
# Before: every normal enemy cost a same-level party 10-35% HP with 100%
# wins, even 2 levels under; minibosses won 96-100% except the Caldera
# Drake (57-100% depending on build).
ENEMY_STATS = {
    "Thistle Bee": {"hp": 72, "atk": 18},
    "Bark Sprite": {"hp": 131, "atk": 17},
    "Dust Sprite": {"hp": 70, "atk": 17},
    "Ember Sprite": {"hp": 50, "atk": 14},
    "Sand Skitter": {"hp": 82, "atk": 19},
    "Tidepool Snapper": {"hp": 82, "atk": 15},
    "Spore Puff": {"hp": 66, "atk": 16},
    "Glade Wisp": {"hp": 83, "atk": 22},
    "Thicket Lurker": {"hp": 70, "atk": 15},
    "Mire Toad": {"hp": 109, "atk": 21},
    "Reed Stalker": {"hp": 93, "atk": 20},
    "Crag Hawk": {"hp": 62, "atk": 18},
    "Stone Warden": {"hp": 154, "atk": 20},
    "Obsidian Crawler": {"hp": 121, "atk": 21},
    "Magma Centipede": {"hp": 192, "atk": 27},
    "Vent Imp": {"hp": 123, "atk": 30},
    "Saltwind Hermit": {"hp": 224, "atk": 24},
    "Old Bramblehide": {"hp": 318, "atk": 29},
    "Mire Queen": {"hp": 307, "atk": 26},
    "Windworn Roc": {"hp": 234, "atk": 24},
    "Cinder Matron": {"hp": 296, "atk": 27},
    "Caldera Drake": {"hp": 286, "atk": 25},
}

# ------------------------------------------------------------------ spawns
# (patch kind, enemy) -> (lo, hi) encounter rate, or None to remove.
SPAWN_CHANGES = {
    # (none yet: with the Lush Expanse back to its original enemies, the
    # only ponds with a Mire Toad are the Sunken Fen's, which is its home)
}

# ------------------------------------------------------------------ economy
# item -> copper the trader pays (city.SELL_ITEM). Only test-build items.
# Every new Common sold for 1 copper and Uncommon for 5, while the Lotus
# costs 100 a day and new weapons 300-1400: bots in the new areas earned
# ~3 copper a day, never rented the Lotus after the first area and never
# bought a weapon. Prices now rise with the area the item comes from.
_T1, _T2, _T3 = 3, 5, 8          # Common, by area tier
MATERIAL_SELL = {
    # starting-area newcomers and tier 1 (Saltwind Coast, Hollowroot Weald)
    "Bark Chip": 2, "Sprite Dust": 2, "Flint": 2,
    "Skitter Claw": _T1, "Snapper Shell": _T1, "Kelp": _T1, "Driftwood": _T1,
    "Lurker Hide": _T1, "Puffcap Spores": _T1, "Spore Dust": _T1,
    "Cap Mushroom": _T1, "Bramble Thorn": _T1,
    "Glade Dew": 15, "Wisp Light": 15, "Thorn Barb": 15, "Amber Resin": 15,
    # tier 2 (Sunken Fen, Windworn Highlands)
    "Toad Gland": _T2, "Stalker Quill": _T2, "Reed Fiber": _T2, "Peat": _T2,
    "Bog Iron": _T2, "Hawk Feather": _T2, "Warden Stone": _T2,
    "Heather Sprig": _T2,
    "Muck Gland": 25, "Swamp Lily": 25, "Raw Iron Ore": 25,
    # tier 3 (Ember Ridge, Cinder Caldera)
    "Ember Ash": _T3, "Slag Lump": _T3, "Sulfur": _T3, "Imp Horn": _T3,
    "Obsidian Shard": 35, "Ember Shard": 35,
    # miniboss trophies (one per kill)
    "Hermit Conch": 60, "Bramble Heart": 80, "Queen's Bile": 100,
    "Roc Plume": 100, "Matron Cinder": 140, "Drake Scale": 150,
    # rares / epic
    "Heartwood": 60, "Rune Shard": 60, "Ember Glass": 80, "Magma Core": 250,
}


# ------------------------------------------------------------------ weapons
# Dual Blades were trimmed in weapons.py (DEX x1.5 -> x1.1, SPD +3 -> +1);
# Dewsilk Twins are Dual Blades too, so they get the same trim.
WEAPON_CHANGES = {
    # Follow the base trims (weapons.py, 2026-12-18) so upgrades stay upgrades.
    "Dewsilk Twins": {"atk": lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.1 + 4,  # was BRU x0.2 + DEX x1.6 + 2
                      "spd": 1},                                              # was +3
    "Reed Pike": {"atk": lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.5 + 9},     # was BRU x0.4 + DEX x1.8 + 4 (weaker than the Spear)
    "Heartwood Longbow": {"atk": lambda a: a["DEX"] * 2.2 + 9},              # was DEX x2.7 + 4
    # Hammers scale with BRU and VIT (owner 2026-12-19): no weapon used
    # VIT, so a VIT build had nothing that grew with it. TEN keeps the Staff.
    "Hammer": {"atk": lambda a: a["BRU"] + a["VIT"] + 5},                    # was BRU + TEN + 5
    "Ironbark Maul": {"atk": lambda a: a["BRU"] + a["VIT"] * 1.2 + 6},       # was BRU + TEN x1.2 + 6
    "Golemfist": {"atk": lambda a: a["BRU"] * 1.1 + a["VIT"] + 7},           # was BRU x1.1 + TEN + 7
}

# BRU skills buffed (owner 2026-12-19): their DEX matches crit or hit
# several times for about the same SP, so BRU builds fell behind.
# key -> (power, effect text). Bash was an owner-confirmed value.
SKILL_CHANGES = {
    "bash": (lambda a, w, c: a["BRU"] * 2.5 + w + 5,                          # was BRU x2
             "Deals BRU x 2.5 + WAM + 5."),
    "crush": (lambda a, w, c: a["BRU"] * 3 + w + 8,                           # was BRU x2.5
              "Deals BRU x 3 + WAM + 8, ignoring the enemy's DEF."),
    "fury": (lambda a, w, c: a["BRU"] * 2 + a["TEN"] + w,                     # was BRU x1.5
             "Costs 10% of current HP as well as SP. Deals BRU x 2 + TEN + WAM."),
    "shatter": (lambda a, w, c: a["BRU"] * 3.5 + w + 10,                      # was BRU x3
                "Deals BRU x 3.5 + WAM + 10. On a hit the enemy is Exposed "
                "(DEF halved) for 3 turns."),
}

# Shop weapons balance.py adds: (Weapon, rarity, price, smith tab, description).
# Greatsword had nothing to buy after the starting one.
SHOP_WEAPONS = [
    (weapons.Weapon("Bog Iron Greatsword", "Greatsword", lambda a: a["BRU"] * 2.1 + 10,
                    weapons._acc(86, 1.0), -3),
     "Uncommon", 650, "Heavy", "Bog iron, folded thick.\nSlow, but nothing shrugs it off."),
]


# Weapons cost a third of what they did (owner 2026-12-19): bots earned
# 200-550 copper in 60 days and never bought one. Rounded to look like
# prices: to 5 under 100 copper, to 10 above.
WEAPON_PRICE_FACTOR = 1 / 3


def nice_price(copper):
    step = 5 if copper < 100 else 10
    return max(step, int(round(copper / step)) * step)


def install(game_module):
    import sys
    targets = [game_module]
    g = sys.modules.get("game")
    if g is not None and g is not game_module:
        targets.append(g)
    smith = city.STOCK.setdefault("weaponsmith", {})
    for w, rarity, price, tab, desc in SHOP_WEAPONS:
        weapons.WEAPONS[w.name] = w
        for m in targets:
            m.ITEMS[w.name] = (w.cls, rarity, desc)
            m.EQUIP[w.name] = "Weapon"
        rows = smith.setdefault(tab, [])
        if all(r[0] != w.name for r in rows):
            rows.append((w.name, price, desc.split("\n")[0]))
    if not getattr(city, "_weapon_prices_cut", False):
        city._weapon_prices_cut = True
        for tab, rows in smith.items():
            smith[tab] = [(name, nice_price(price * WEAPON_PRICE_FACTOR), *rest)
                          for name, price, *rest in rows]
    try:
        import tui
        tui.set_word_colors({w.name: tui.rarity_color(r) for w, r, *_ in SHOP_WEAPONS})
    except Exception:
        pass
    for name, changes in WEAPON_CHANGES.items():
        for attr, value in changes.items():
            setattr(weapons.WEAPONS[name], attr, value)
    import active_skills
    for key, (power, effect) in SKILL_CHANGES.items():
        active_skills.SKILLS[key].power = power
        active_skills.SKILLS[key].effect = effect
    for name, changes in ENEMY_STATS.items():
        combat.ENEMIES[name].update(changes)
    content = game_module.PATCH_CONTENT
    for (kind, enemy), rate in SPAWN_CHANGES.items():
        table = content.setdefault(kind, {}).setdefault("enemies", {})
        if rate is None:
            table.pop(enemy, None)
        else:
            table[enemy] = rate
    city.SELL_ITEM.update(MATERIAL_SELL)
