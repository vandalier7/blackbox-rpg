"""
enchanting.py - enchant slots on gear, filled by sacrificing materials.

The owner's rules (2026-12-18):
    Slots by the gear's rarity: Trash 0, Common 1, Uncommon 2, Rare 3,
    Epic 5, Legendary 8.
    Only materials can be sacrificed ("fodder"). Each material offers a
    hidden pool of enchants; sacrificing one rolls one from its pool.
    Pool size by the material's rarity: Trash 5, Common 4, Uncommon 3,
    Rare 2, Epic 1. Legendary fodder has 2 enchants and gives BOTH, in
    one slot.
    An enchant's strength comes only from the fodder's rarity, never from
    the gear it goes on. Enchants are permanent.
    You learn a pool by using it: what has rolled shows in the material's
    description, the rest stays ???.
    Lifesteal and crit damage only come from Rare fodder or better.
    Flat Max HP / Max SP are added last, after every other modifier.
    Drops can have open slots. Discarding a roll spends the material and
    time but leaves gear and the Steel quest counter unchanged.

Gear is identified by item name everywhere else in the game, so enchanted
gear becomes its own item: "Sword +1", "Sword +2"...
registered at runtime into the game's ITEMS / EQUIP, weapons.WEAPONS or
armor.ARMOR and icons.ITEM_ART. Its data is in game.enchanted (plain data,
saved automatically) and restore(game) re-registers it after a load.

State on the Game (plain attributes, saved by saving.py):
    enchanted        item -> {"base", "rarity", "slots"}; a slot is None
                     (empty), or a list of enchants
                     {"e": key, "r": fodder rarity, "from": material, "v": rolled value}
    enchant_known    material -> enchant keys seen from it
    enchant_unlocked set by unlock(game) (story); see unlocked()
    enchant_intro    set on older saves that saw the old explanation
    enchant_count    enchants done (the "steel" quest watches it)

Effects go through the mod API (mods.py), added once per game by
attach(game) and reading the equipped gear live, so equipping and
unequipping needs no bookkeeping:
    attr.BRU/DEX/VIT/TEN  stat.crit_chance  stat.defense  stat.resistance
    stat.evasion  weapon.accuracy  combat.crit_multiplier  combat.lifesteal
    stat.max_hp_flat  stat.max_sp_flat

Entry points:
    attach(game)                       Game.__init__ calls this
    restore(game)                      saving.load calls this
    pre_enchant(game, item, rng, rarity=None) -> name or None   (drops)
    enchant(game, gear, material)      -> (new gear name, [enchants]) or None
    screen(scr, game, wild=False)      the Lotus's Enchant service
Every number marked PLACEHOLDER is waiting for real values.
"""

import sys
import zlib

import tui

RARITIES = ("Trash", "Common", "Uncommon", "Rare", "Epic", "Legendary")

# gear rarity -> enchant slots (owner)
SLOTS = {"Trash": 0, "Common": 1, "Uncommon": 2, "Rare": 3, "Epic": 5,
         "Legendary": 8}
# fodder rarity -> how many enchants its pool holds (owner)
POOL_SIZE = {"Trash": 5, "Common": 4, "Uncommon": 3, "Rare": 2, "Epic": 1,
             "Legendary": 2}
# Legendary fodder gives its whole pool at once, in one slot (owner)
GIVES_ALL = {"Legendary"}

ENCHANT_MINUTES = 15          # PLACEHOLDER: game time for one enchant
DROP_OPEN_CHANCE = 0.35      # PLACEHOLDER: chance a drop slot stays open
UNLOCK_QUEST = "steel"        # fallback gate: enchanting opens once it's done

# What an enchant does and how strong it is per fodder rarity.
# Fixed tiers preserve legacy saves. "min" is the lowest fodder rarity that can carry it.
#   kind: attr (attr.<stat>), crit (+chance), cdmg (+multiplier),
#         life (fraction of damage dealt), hp/sp (flat, applied last),
#         def/res/acc/eva (flat onto the stat)
ENCHANTS = {
    "BRU":  {"name": "Brutality", "kind": "attr",
             "tiers": (1, 2, 3, 5, 7, 10)},
    "DEX":  {"name": "Dexterity", "kind": "attr",
             "tiers": (1, 2, 3, 5, 7, 10)},
    "VIT":  {"name": "Vitality", "kind": "attr",
             "tiers": (1, 2, 3, 5, 7, 10)},
    "TEN":  {"name": "Tenacity", "kind": "attr",
             "tiers": (1, 2, 3, 5, 7, 10)},
    "CRIT": {"name": "Keenness", "kind": "crit",
             "tiers": (0.01, 0.02, 0.03, 0.05, 0.07, 0.10)},
    "CDMG": {"name": "Ruin", "kind": "cdmg", "min": "Rare",
             "tiers": (0, 0, 0, 0.15, 0.25, 0.40)},
    "LIFE": {"name": "Thirst", "kind": "life", "min": "Rare",
             "tiers": (0, 0, 0, 0.03, 0.05, 0.08)},
    "HP":   {"name": "Vigor", "kind": "hp",
             "tiers": (5, 10, 15, 25, 40, 60)},
    "SP":   {"name": "Stamina", "kind": "sp",
             "tiers": (5, 10, 15, 25, 40, 60)},
    "DEF":  {"name": "Warding", "kind": "def",
             "tiers": (0.2, 0.4, 0.6, 1.0, 1.5, 2.5)},
    "RES":  {"name": "Calm", "kind": "res",
             "tiers": (0.5, 1, 1.5, 2.5, 4, 6)},
    "ACC":  {"name": "Aim", "kind": "acc",
             "tiers": (2, 4, 6, 10, 14, 20)},
    "EVA":  {"name": "Grace", "kind": "eva",
             "tiers": (1, 2, 3, 5, 7, 10)},
}

# material -> its enchant pool (length = POOL_SIZE of its rarity).
# PLACEHOLDER picks, chosen to fit each material. A material missing here
# gets a fixed pool made from its name (pool_for), so new ones still work.
POOLS = {
    # ---- base game
    "Grass Essence":     ["VIT", "HP", "EVA", "DEX", "SP"],          # Trash
    "Flower Essence":    ["TEN", "SP", "RES", "DEX", "HP"],          # Trash
    "Grass Sprite Bulb": ["VIT", "HP", "BRU", "DEF", "SP"],          # Trash
    "Wood":              ["VIT", "DEF", "BRU", "HP"],                # Common
    "Rock Essence":      ["DEF", "VIT", "BRU", "HP"],                # Common
    "Muddle Residue":    ["SP", "TEN", "RES", "VIT"],                # Common
    "Lesser Golem Core": ["DEF", "VIT", "HP"],                       # Uncommon
    "Glowing Moss":      ["TEN", "SP", "RES"],                       # Uncommon
    "Amber Resin":       ["ACC", "CRIT", "DEX"],                     # Uncommon
    "Charcoal Lump":     ["BRU", "CRIT", "ACC"],                     # Uncommon
    # ---- test build (testcontent/)
    "Fine Dust":         ["EVA", "DEX", "ACC", "SP", "TEN"],         # Trash
    "Sea Salt":          ["RES", "TEN", "VIT", "HP", "SP"],          # Trash
    "Thistle Down":      ["EVA", "DEX", "SP", "HP", "RES"],          # Trash
    "Bark Chip":         ["DEF", "VIT", "HP", "RES"],                # Common
    "Bog Iron":          ["DEF", "BRU", "VIT", "ACC"],
    "Bramble Thorn":     ["BRU", "CRIT", "ACC", "DEX"],
    "Cap Mushroom":      ["HP", "VIT", "SP", "TEN"],
    "Driftwood":         ["EVA", "DEX", "SP", "VIT"],
    "Ember Ash":         ["BRU", "CRIT", "TEN", "SP"],
    "Flint":             ["CRIT", "ACC", "BRU", "DEX"],
    "Hawk Feather":      ["DEX", "ACC", "EVA", "CRIT"],
    "Heather Sprig":     ["TEN", "SP", "RES", "HP"],
    "Imp Horn":          ["BRU", "CRIT", "TEN", "ACC"],
    "Kelp":              ["HP", "SP", "RES", "VIT"],
    "Lurker Hide":       ["DEF", "EVA", "VIT", "HP"],
    "Peat":              ["VIT", "HP", "SP", "RES"],
    "Puffcap Spores":    ["TEN", "SP", "RES", "EVA"],
    "Reed Fiber":        ["DEX", "EVA", "VIT", "DEF"],
    "Skitter Claw":      ["DEX", "CRIT", "ACC", "BRU"],
    "Slag Lump":         ["DEF", "BRU", "VIT", "RES"],
    "Snapper Shell":     ["DEF", "VIT", "RES", "HP"],
    "Spore Dust":        ["TEN", "SP", "EVA", "RES"],
    "Sprite Dust":       ["TEN", "SP", "DEX", "EVA"],
    "Stalker Quill":     ["ACC", "CRIT", "DEX", "EVA"],
    "Sulfur":            ["BRU", "TEN", "RES", "CRIT"],
    "Toad Gland":        ["HP", "VIT", "RES", "SP"],
    "Warden Stone":      ["DEF", "RES", "VIT", "TEN"],
    "Bramble Heart":     ["BRU", "CRIT", "HP"],                      # Uncommon
    "Dewsilk":           ["EVA", "DEX", "SP"],
    "Drake Scale":       ["DEF", "RES", "VIT"],
    "Ember Shard":       ["BRU", "CRIT", "TEN"],
    "Glade Dew":         ["SP", "TEN", "RES"],
    "Hermit Conch":      ["DEF", "RES", "HP"],
    "Ironbark":          ["DEF", "VIT", "HP"],
    "Matron Cinder":     ["BRU", "TEN", "CRIT"],
    "Muck Gland":        ["HP", "VIT", "RES"],
    "Obsidian Shard":    ["CRIT", "ACC", "BRU"],
    "Queen's Bile":      ["TEN", "SP", "CRIT"],
    "Raw Iron Ore":      ["DEF", "BRU", "VIT"],
    "Roc Plume":         ["DEX", "EVA", "ACC"],
    "Swamp Lily":        ["SP", "TEN", "HP"],
    "Thorn Barb":        ["CRIT", "BRU", "DEX"],
    "Wisp Light":        ["SP", "TEN", "EVA"],
    "Ember Glass":       ["CDMG", "CRIT"],                           # Rare
    "Heartwood":         ["LIFE", "HP"],
    "Rune Shard":        ["SP", "CDMG"],
    "Magma Core":        ["CDMG"],                                   # Epic
}

SOURCE = "enchant"            # mods source tag


# ================================================================ helpers

def _gm(game):
    """The module the game's tables live in (game, or testing in the test
    build, even when it runs as __main__)."""
    return sys.modules[type(game).__module__]


def rank(rarity):
    r = str(rarity).capitalize()
    return RARITIES.index(r) if r in RARITIES else 1


def can_carry(key, rarity):
    return rank(rarity) >= rank(ENCHANTS[key].get("min", "Trash"))


# Inclusive integer ticks divided by scale for combat.
_STATS = ((1, 2), (3, 5), (5, 8), (9, 11), (12, 16), (17, 24))


def _scaled_stats(ticks):
    return tuple((lo * ticks, hi * ticks) for lo, hi in _STATS)


_RANGES = {
    "attr": (1, _STATS),
    "crit": (1000, ((5, 10), (10, 20), (20, 30), (40, 55), (55, 70), (70, 90))),
    "cdmg": (1000, (None, None, None, (40, 60), (60, 80), (80, 120))),
    "life": (1000, (None, None, None, (10, 20), (20, 30), (30, 50))),
    "hp": (1, _scaled_stats(12)),
    "def": (10, _scaled_stats(5)),
    "res": (10, _scaled_stats(12)),
    "acc": (1, _scaled_stats(2)),
    "eva": (1, _STATS),
}
_RANGES["sp"] = _RANGES["hp"]


def _bounds(key, rarity):
    scale, ranges = _RANGES[ENCHANTS[key]["kind"]]
    lo, hi = ranges[rank(rarity)]
    return lo, hi, scale


def _effect(key, rarity, material, rng):
    lo, hi, scale = _bounds(key, rarity)
    ticks = rng.randint(lo, hi)
    return {"e": key, "r": rarity, "from": material,
            "v": ticks if scale == 1 else ticks / scale}


def _amount(e):
    if "v" in e:
        return e["v"]
    return ENCHANTS[e["e"]]["tiers"][rank(e["r"])]


def text(key, rarity, amount=None):
    kind = ENCHANTS[key]["kind"]
    label = {"crit": "Crit chance", "cdmg": "Crit damage", "life": "Lifesteal",
             "hp": "Max HP", "sp": "Max SP"}.get(kind, key)
    factor = 100 if kind in ("crit", "cdmg", "life") else 1
    suffix = "%" if factor == 100 or kind == "res" else ""
    if amount is None:
        lo, hi, scale = _bounds(key, rarity)
        number = f"{lo*factor/scale:g}-{hi*factor/scale:g}"
    else:
        number = f"{amount*factor:g}"
    return f"{label} +{number}{suffix}"


def _result(e):
    return text(e["e"], e["r"], _amount(e))


def is_material(game, item):
    items = _gm(game).ITEMS
    return item in items and items[item][0] == "Material"


def pool_for(game, material):
    """The material's enchant pool (owner's sizes by rarity)."""
    rarity = _gm(game).ITEMS[material][1]
    size = POOL_SIZE.get(str(rarity).capitalize(), 4)
    pool = [k for k in POOLS.get(material, []) if can_carry(k, rarity)]
    if len(pool) >= size:
        return pool[:size]
    # fill from the name: the same material always gets the same pool
    allowed = [k for k in ENCHANTS if can_carry(k, rarity) and k not in pool]
    seed = zlib.crc32(material.encode())
    while len(pool) < size and allowed:
        pool.append(allowed.pop(seed % len(allowed)))
        seed //= 7
    return pool


def slots_of(game, item):
    """The item's enchant slots: a list of None / [enchants]."""
    if item in game.enchanted:
        return game.enchanted[item]["slots"]
    gm = _gm(game)
    if item not in gm.EQUIP or item not in gm.ITEMS:
        return []
    return [None] * SLOTS.get(str(gm.ITEMS[item][1]).capitalize(), 0)


def base_of(game, item):
    return game.enchanted[item]["base"] if item in game.enchanted else item


def open_slots(game, item):
    return sum(1 for s in slots_of(game, item) if s is None)


def unlocked(game):
    """Enchanting opens when the story says so (unlock), or once the
    fallback quest is done."""
    # enchant_intro: older saves that had already opened the Enchant screen
    if getattr(game, "enchant_unlocked", False) or getattr(game, "enchant_intro", False):
        return True
    try:
        return game.quests[UNLOCK_QUEST].state == "done"
    except (AttributeError, KeyError):
        return False


def unlock(game):
    """Story hook: open the Enchant service from now on."""
    game.enchant_unlocked = True


# ================================================================ registering

_BASE_DESC = {}       # item -> its description before enchant text
_REGISTERED = set()   # names this module made items of (any game)


def _desc(gm, item):
    if item not in _BASE_DESC and item in gm.ITEMS:
        _BASE_DESC[item] = gm.ITEMS[item][2]
    return _BASE_DESC.get(item, "")


def slot_lines(game, item):
    out = []
    for slot in slots_of(game, item):
        if not slot:
            out.append("- empty")
        else:
            out.append("◆ " + ", ".join(_result(e) for e in slot))
    return out


def _gear_desc(game, gm, name):
    data = game.enchanted[name]
    base = _desc(gm, data["base"])
    lines = slot_lines(game, name)
    head = f"Enchants ({sum(1 for s in data['slots'] if s is not None)}/{len(lines)} used):"
    return base + "\n\n" + head + ("\n" + "\n".join(lines) if lines else "")


def _pool_desc(game, gm, material):
    known = game.enchant_known.get(material, [])
    pool = pool_for(game, material)
    rarity = gm.ITEMS[material][1]
    shown = [text(k, rarity) if k in known else "???" for k in pool]
    return (_desc(gm, material) + f"\n\nEnchant pool ({len(set(known) & set(pool))}/{len(pool)} known):\n"
            + "\n".join(shown))


def _word_color(name, rarity):
    try:
        import tui.panel as panel
        colors = dict(panel._word_colors)
        colors[name] = tui.rarity_color(rarity)
        tui.set_word_colors(colors)
    except Exception:          # colors are cosmetic
        pass


def _register(game, name):
    """Make an enchanted item a real item for the rest of the game."""
    gm = _gm(game)
    data = game.enchanted[name]
    base = data["base"]
    kind = gm.ITEMS[base][0]
    _desc(gm, base)
    _REGISTERED.add(name)
    gm.ITEMS[name] = (kind, data["rarity"], _gear_desc(game, gm, name))
    gm.EQUIP[name] = gm.EQUIP[base]
    import weapons
    import armor
    if base in weapons.WEAPONS:
        w = weapons.WEAPONS[base]
        weapons.WEAPONS[name] = weapons.Weapon(
            name, w.cls, w.starting_atk, w.acc, w.spd, w.bonuses, w.special)
    if base in armor.ARMOR:
        armor.ARMOR[name] = armor.ARMOR[base]
    try:
        import icons
        if base in icons.ITEM_ART:
            icons.ITEM_ART[name] = icons.ITEM_ART[base]
    except Exception:
        pass
    _word_color(name, data["rarity"])


def refresh_descriptions(game):
    """Material descriptions show what this game has learned."""
    gm = _gm(game)
    for item, base in list(_BASE_DESC.items()):
        if item in gm.ITEMS and item not in game.enchanted and is_material(game, item):
            k, r, _ = gm.ITEMS[item]
            gm.ITEMS[item] = (k, r, base)
    for material in game.enchant_known:
        if material in gm.ITEMS:
            k, r, _ = gm.ITEMS[material]
            gm.ITEMS[material] = (k, r, _pool_desc(game, gm, material))
    for name in game.enchanted:
        k, r, _ = gm.ITEMS[name]
        gm.ITEMS[name] = (k, r, _gear_desc(game, gm, name))


def _new_name(game, base, slots):
    """Count filled slots. Distinguish otherwise identical copies in the bag."""
    gm = _gm(game)
    label = f"{base} +{sum(bool(slot) for slot in slots)}"
    name = label
    copy = 1
    while name in game.enchanted or (name in gm.ITEMS and name not in _REGISTERED):
        copy += 1
        name = f"{label} ({copy})"
    return name


def _relabel(game, old):
    data = game.enchanted.pop(old)
    name = _new_name(game, data["base"], data["slots"])
    game.enchanted[name] = data
    _register(game, name)
    if old in game.bag.items:
        game.bag.items[name] = game.bag.items.pop(old)
    if old in game.bag.ever:
        game.bag.ever.discard(old)
        game.bag.ever.add(name)
    for equipment in game.equipment.values():
        for slot, item in equipment.items():
            if item == old:
                equipment[slot] = name
    return name


def make(game, base, rarity=None, slots=None):
    """A new enchanted copy of `base` (not added anywhere). Returns its
    name. slots defaults to all empty."""
    gm = _gm(game)
    base = base_of(game, base)
    rarity = str(rarity or gm.ITEMS[base][1]).capitalize()
    n = SLOTS.get(rarity, 0)
    slots = list(slots) if slots is not None else [None] * n
    name = _new_name(game, base, slots)
    game.enchanted[name] = {"base": base, "rarity": rarity,
                            "slots": slots}
    _register(game, name)
    return name


# ================================================================ game hooks

def _total(game, who, kinds, key=None):
    if who != "Clest":                       # PLACEHOLDER: Pine has no gear yet
        return 0.0
    total = 0.0
    for item in game.equipment.get(who, {}).values():
        data = game.enchanted.get(item)
        if not data:
            continue
        for slot in data["slots"]:
            for e in slot or ():
                if e["e"] not in ENCHANTS:
                    continue
                if ENCHANTS[e["e"]]["kind"] in kinds and (key is None or e["e"] == key):
                    total += _amount(e)
    return total


def totals(game, who="Clest"):
    """{enchant key: total} on what `who` has equipped (for screens)."""
    return {k: _total(game, who, (ENCHANTS[k]["kind"],), k) for k in ENCHANTS
            if _total(game, who, (ENCHANTS[k]["kind"],), k)}


def attach(game):
    """Game.__init__: default state and the mods that read the gear."""
    for attr, default in (("enchanted", {}), ("enchant_known", {}),
                          ("enchant_unlocked", False), ("enchant_intro", False),
                          ("enchant_discards", 0), ("enchant_count", 0), ("steel_enchants", 0)):
        if not hasattr(game, attr):
            setattr(game, attr, default)
    m = game.mods
    m.remove_source(SOURCE)
    for a in ("BRU", "DEX", "VIT", "TEN"):
        m.add("attr." + a, source=SOURCE,
              fn=lambda v, ctx, a=a: v + _total(game, ctx.get("who"), ("attr",), a))
    for key, kind in (("stat.crit_chance", "crit"), ("stat.defense", "def"),
                      ("stat.resistance", "res"), ("stat.evasion", "eva"),
                      ("weapon.accuracy", "acc"), ("stat.max_hp_flat", "hp"),
                      ("stat.max_sp_flat", "sp")):
        m.add(key, source=SOURCE,
              fn=lambda v, ctx, kind=kind: v + _total(game, ctx.get("who"), (kind,)))
    m.add("combat.crit_multiplier", source=SOURCE,
          fn=lambda v, ctx: v + _total(game, ctx.get("attacker"), ("cdmg",)))
    m.add("combat.lifesteal", source=SOURCE,
          fn=lambda v, ctx: v + _total(game, ctx.get("attacker"), ("life",)))
    refresh_descriptions(game)


def restore(game, refresh=False):
    """saving.load: register the saved enchanted gear again."""
    for name, data in list(game.enchanted.items()):
        data["slots"] = [slot or None for slot in data["slots"]]
        if name.startswith("Enchanted "):
            _relabel(game, name)
        else:
            _register(game, name)
    refresh_descriptions(game)
    if refresh:
        game.clest.refresh()


# ================================================================ actions

def roll(game, material, rng=None):
    """What sacrificing one `material` gives: a list of enchants (one, or
    the whole pool for Legendary fodder)."""
    rng = rng or game.rng
    rarity = str(_gm(game).ITEMS[material][1]).capitalize()
    pool = pool_for(game, material)
    picks = list(pool) if rarity in GIVES_ALL else [rng.choice(pool)]
    return [_effect(k, rarity, material, rng) for k in picks]


def where(game, item):
    """('worn', slot) if Clest has it on, ('bag', None) if it's in the
    bag, or None."""
    for slot, name in game.equipment.get("Clest", {}).items():
        if name == item:
            return "worn", slot
    if game.bag.count(item):
        return "bag", None
    return None


def enchant(game, gear, material, rng=None, *, decide=None):
    """Sacrifice one `material` into `gear`'s first empty slot. A plain
    item becomes its own enchanted copy (in the same place). Returns
    (gear name now, [enchants]) or None on failure. If decide rejects
    the roll, return (original gear, []) and keep the discovery."""
    gm = _gm(game)
    place = where(game, gear)
    if (not place or not is_material(game, material) or not game.bag.count(material)
            or not open_slots(game, gear)):
        return None
    if not game.bag.take(material):
        return None
    got = roll(game, material, rng)
    known = game.enchant_known.setdefault(material, [])
    for e in got:
        if e["e"] not in known:
            known.append(e["e"])
    if decide is not None and not decide(got):
        game.enchant_discards += 1
        refresh_descriptions(game)
        return gear, []
    slots = slots_of(game, gear)
    slots[slots.index(None)] = got
    if gear in game.enchanted:
        name = _relabel(game, gear)
    else:
        name = make(game, gear, slots=slots)
        if place[0] == "worn":
            game.equipment["Clest"][place[1]] = name
        else:
            game.bag.take(gear)
            game.bag.add(name, force=True)
    game.enchant_count += 1
    refresh_descriptions(game)
    game.clest.refresh()
    return name, got


def pre_enchant(game, item, rng=None, rarity=None):
    """Generate at least one enchant and leave unused slots open."""
    gm = _gm(game)
    rng = rng or game.rng
    base = base_of(game, item)
    if base not in gm.EQUIP or base not in gm.ITEMS:
        return None
    rarity = str(rarity or gm.ITEMS[base][1]).capitalize()
    n = SLOTS.get(rarity, 0)
    if not n:
        return None
    slots = []
    top = rank(rarity)
    for _ in range(n):
        if rng.random() < DROP_OPEN_CHANCE and (len(slots) < n - 1 or any(slots)):
            slots.append(None)
            continue
        # fodder up to the gear's own rarity, mostly near it (PLACEHOLDER)
        r = RARITIES[max(0, top - rng.choice((0, 0, 1, 1, 2)))]
        keys = [k for k in ENCHANTS if can_carry(k, r)]
        slots.append([_effect(rng.choice(keys), r, None, rng)])
    slots.sort(key=lambda slot: slot is None)
    return make(game, base, rarity, slots)


# ================================================================ screen

def gear_list(game):
    """[(item, where)] Clest's worn gear first, then gear in the bag."""
    gm = _gm(game)
    out = [(item, "Worn") for slot, item in game.equipment.get("Clest", {}).items()
           if item in gm.EQUIP]
    out += [(item, "Bag") for item in sorted(game.bag.items) if item in gm.EQUIP]
    return out


def materials(game):
    return [m for m in sorted(game.bag.items) if is_material(game, m)]


def _gear_details(game, item):
    import station
    gm = _gm(game)
    _, rarity, _ = gm.ITEMS[item]
    color = tui.rarity_color(rarity)
    rows = [tui.DetailLine(item, fg=color, value=rarity, value_fg=color),
            station.Divider()]
    lines = slot_lines(game, item)
    if not lines:
        rows.append(tui.DetailLine("No enchant slots.", fg="gray"))
        rows.append(tui.DetailLine("Trash gear can't hold enchants.", fg="gray"))
        return rows
    if where(game, item) and where(game, item)[0] == "worn":
        rows.append(tui.DetailLine("Clest has it on.", fg="gray"))
    rows.append(tui.DetailLine(f"Slots ({open_slots(game, item)} open)", bold=True))
    for line in lines:
        rows.append(tui.DetailLine(line, fg="gray" if not line.startswith("◆") else "green"))
    return rows


def _material_details(game, material):
    import station
    gm = _gm(game)
    _, rarity, _ = gm.ITEMS[material]
    color = tui.rarity_color(rarity)
    known = game.enchant_known.get(material, [])
    pool = pool_for(game, material)
    rows = [tui.DetailLine(material, fg=color, value=rarity, value_fg=color),
            station.Divider(),
            tui.DetailLine(f"Pool ({len(set(known) & set(pool))}/{len(pool)} known)", bold=True)]
    for k in pool:
        rows.append(tui.DetailLine(text(k, rarity) if k in known else "???",
                                   fg="green" if k in known else "gray"))
    rows.append(station.Divider())
    rows.append(tui.DetailLine("Gives all of these, in one slot." if str(rarity).capitalize() in GIVES_ALL
                               else "Gives one of these at random.", fg="gray"))
    rows.append(tui.DetailLine(f"Takes {ENCHANT_MINUTES} min.", fg="gray"))
    return rows


def _discard_convo(scr, game):
    import story
    index = game.enchant_discards - 1
    if not 0 <= index < len(story.ENCHANT_DISCARDS):
        return
    title, lines = story.ENCHANT_DISCARDS[index]
    convo = tui.Conversation(lines)
    game.quests.heard(title, convo)

    def box(c, r):
        w, h = min(c, 62), min(r, 17)
        return (c - w) // 2, (r - h) // 2, w, h

    panel = tui.ConversationPanel(scr, convo, *box(*scr.size()), title=title,
                                  layout=box, border_color="gray")
    panel.dim_below = True
    panel.run()


def screen(scr, game, wild=False):
    """The Enchant service: pick gear, then a material to sacrifice."""
    import station
    gm = _gm(game)
    geom = station.service_geometry
    frame = tui.Panel(scr, 0, 0, 1, 1, title="Enchant", border="double",
                      border_color="magenta", layout=lambda c, r: geom(c, r)["frame"])
    frame.dim_below = True
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info", center_headings=True,
                         layout=lambda c, r: geom(c, r)["info"])
    state = {"gear": None}

    def draw_bowl(p):
        p.clear_content()
        gear = state["gear"]
        if not gear:
            pick = menu_ref[0].selected if menu_ref else None
            gear = getattr(pick, "name", None) if pick is not None else None
            gear = gear if gear in gm.ITEMS else None
        if not gear:
            p.write(p.ih // 2, "( the clay bowl )", fg="magenta", align="center")
            return
        _, rarity, _ = gm.ITEMS[gear]
        p.write(1, gear, fg=tui.rarity_color(rarity), align="center", bold=True)
        for i, line in enumerate(slot_lines(game, gear)[:max(0, p.ih - 4)]):
            p.write(3 + i, line, fg="green" if line.startswith("◆") else "gray", col=1)
    menu_ref = []
    bowl = tui.Panel(scr, 0, 0, 1, 1, border=None, on_draw=draw_bowl,
                     layout=lambda c, r: geom(c, r)["mid"])
    shown = info.show

    def show(summary="", details=""):
        shown(summary, details)
        draw_bowl(bowl)
    info.show = show          # the bowl follows the highlighted gear

    def center(c, r, w, h):
        x, y, fw, fh = geom(c, r)["frame"]
        return x + (fw - w) // 2, y + (fh - h) // 2

    def pick_material(gear):
        state["gear"] = gear
        draw_bowl(bowl)
        if not open_slots(game, gear):
            tui.sfx("error")
            tui.notify(scr, "No open slots left. Enchants are permanent.",
                       title="Enchant")
            return None
        mats = materials(game)

        def use(m):
            def go():
                if not tui.confirm(scr, f"Sacrifice 1 {m} into {gear}?",
                                   note=f"Costs {ENCHANT_MINUTES} min. The material is spent even if you discard the roll.",
                                   width=44, default_no=True):
                    return None

                def decide(effects):
                    game.spend(ENCHANT_MINUTES)
                    game.save_now()
                    tui.wait(scr, "enchanting", seconds=1.6, slots=3, hold=0,
                             status=lambda k: f"+{round(ENCHANT_MINUTES * k)} min")
                    tui.sfx("quest")
                    return tui.confirm(scr, ", ".join(map(_result, effects)),
                                       yes="Commit", no="Discard", width=46,
                                       title="Enchant Roll",
                                       note="Commit fills one slot permanently. Discard keeps it open. The material is spent.")

                done = enchant(game, gear, m, decide=decide)
                if not done:
                    tui.sfx("error")
                    return None
                name, got = done
                state["gear"] = name
                draw_bowl(bowl)
                game.save_now()
                color = tui.rarity_color(gm.ITEMS[name][1])
                lines = [tui.ReportLine(name, color, heading=True)]
                lines += [tui.ReportLine(_result(e), "green") for e in got]
                if not got:
                    lines.append(tui.ReportLine("Discarded. Slot still open.", "gray"))
                lines.append(tui.ReportLine(f"{m} -1", "gray"))
                tui.report(scr, lines, title="Enchant", place=center)
                if not got:
                    _discard_convo(scr, game)
                    game.save_now()
                return -1
            return go

        opts = [tui.ItemOption(m, "", game.bag.count(m), fn=use(m),
                               rarity=gm.ITEMS[m][1],
                               details=_material_details(game, m))
                for m in mats] or [tui.Option("No materials", enabled=False,
                                              desc="Only materials can be sacrificed.")]
        opts.append(tui.Option("Back", lambda: -1))
        tui.Menu(scr, 0, 0, 1, 1, opts, title="Sacrifice", border_color="cyan",
                 desc_panel=info, layout=lambda c, r: geom(c, r)["list"]).run()
        state["gear"] = None
        draw_bowl(bowl)
        return None

    def gear_options():
        opts = []
        for item, place in gear_list(game):
            n = len(slots_of(game, item))
            opts.append(tui.ItemOption(item, "", None,
                                       fn=lambda i=item: (pick_material(i), _rebuild())[0],
                                       rarity=gm.ITEMS[item][1],
                                       enabled=bool(n),
                                       details=_gear_details(game, item)))
        if not opts:
            opts.append(tui.Option("No gear", enabled=False,
                                   desc="Nothing to enchant."))
        opts.append(tui.Separator())
        opts.append(tui.Option("Back", lambda: -1, desc="Done."))
        return opts

    def _rebuild():
        menu.options = gear_options()
        menu.index = min(menu.index, len(menu.options) - 1)
        if not menu.options[menu.index].selectable:
            menu.index = menu._first_selectable()
        menu.draw()

    menu = tui.Menu(scr, 0, 0, 1, 1, gear_options(), title="Gear",
                    border_color="magenta", desc_panel=info,
                    layout=lambda c, r: geom(c, r)["list"])
    menu_ref.append(menu)
    draw_bowl(bowl)
    try:
        menu.run()
    finally:
        for p in (bowl, info, frame):
            p.close()
        scr.invalidate()
        scr.render()