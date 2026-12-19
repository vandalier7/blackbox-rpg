"""
testcontent/items.py - new materials, weapons and consumables for the
TEST build only (testing.py). game.py is never edited: install() adds this
content to the live tables of the modules it is given, and every effect in
battle goes through the mod API (mods.py) or the battle's StatusBook.

Every number here is a PLACEHOLDER proposal for the balance pass.

    import testcontent.items as items
    items.install(testing_module)        # also patches game, combat, city

What it adds
    Materials   gathered in patches (PATCH_MATERIALS) or dropped by enemies
                (ENEMY_DROPS). Pine can eat all of them at the Lotus.
    Weapons     12, one or two per class, each with its own ATK/ACC
                functions (weapons.WEAPONS). Sold by the Weaponsmith;
                WEAPON_RECIPES (and BREW_RECIPES) go on the crafting
                screen. Some have a special (SPECIALS) that hooks
                a mod key.
    Battle      items Pine uses through Command > Item (BATTLE_EFFECTS).
    Camp food   cooked from new materials (RECIPES, FOODS, BUFFS).
    Shops       Apothecary stock (it had an empty tab) and weapon stock.

Materials shared with the areas thread (testcontent/world.py places them in
its new patch kinds): Bog Iron, Raw Iron Ore, Reed Fiber, Spore Dust, Cap
Mushroom, Glade Dew, Kelp, Sea Salt, Ember Glass, Obsidian Shard, Magma
Core, Bramble Thorn, Sulfur, Flint. Their text here wins, whatever loads
first.
"""

import sys

import weapons

SOURCE = "testitems"          # mod source prefix for everything added here

# ================================================================ materials

# name -> (class, rarity, description)
MATERIALS = {
    # new, placed in the existing patch kinds below
    "Ironbark": ("Material", "Uncommon", "Bark gone hard as a shield.\nRings when you knock on it."),
    "Heartwood": ("Material", "Rare", "The dark core of a very old tree.\nStill warm."),
    "Swamp Lily": ("Material", "Uncommon", "A pale flower that only opens\nunder muddy water."),
    "Dewsilk": ("Material", "Uncommon", "Threads of dew a spider left behind.\nCool and strong."),
    "Ember Shard": ("Material", "Uncommon", "A splinter of something that\nnever finished burning."),
    # enemy drops
    "Sprite Dust": ("Material", "Common", "What's left when a sprite gives up.\nSparkles a little."),
    "Thorn Barb": ("Material", "Uncommon", "A hooked thorn from an Overgrowth.\nIt wants to stick."),
    "Muck Gland": ("Material", "Uncommon", "A rubbery sac of muddle sludge.\nDon't squeeze it."),
    # shared with the areas thread's new patches
    "Bog Iron": ("Material", "Common", "Rusty lumps of iron from the bog.\nSoft, but it smelts."),
    "Raw Iron Ore": ("Material", "Uncommon", "Rock streaked with real iron."),
    "Reed Fiber": ("Material", "Common", "Long, tough reed strands.\nGood for binding."),
    "Spore Dust": ("Material", "Common", "Fine dust from a mushroom cap.\nMakes you sneeze."),
    "Cap Mushroom": ("Material", "Common", "A broad, meaty mushroom cap."),
    "Glade Dew": ("Material", "Uncommon", "Dew gathered at dawn in a glade.\nTastes like mint."),
    "Kelp": ("Material", "Common", "Slick, salty seaweed."),
    "Sea Salt": ("Material", "Trash", "A pinch of coarse salt."),
    "Ember Glass": ("Material", "Rare", "Glass made by a volcano.\nHot to look at."),
    "Obsidian Shard": ("Material", "Uncommon", "Black volcanic glass with an\nedge sharper than steel."),
    "Magma Core": ("Material", "Epic", "A fist of rock that is still molten\ninside its crust."),
    "Bramble Thorn": ("Material", "Common", "A long thorn from a bramble."),
    "Sulfur": ("Material", "Common", "Yellow crust. Smells like eggs."),
    "Flint": ("Material", "Common", "Strike it on steel for a spark."),
}

# existing patch kind -> {item: (min, max)} added to game.PATCH_CONTENT
PATCH_MATERIALS = {
    "trees": {"Ironbark": (2, 10), "Heartwood": (0, 2)},
    "pond": {"Swamp Lily": (2, 8), "Bog Iron": (0, 6)},
    "dirt": {"Bog Iron": (2, 10), "Flint": (2, 8)},
    "meadow": {"Dewsilk": (1, 6)},
    "ash": {"Ember Shard": (3, 12), "Sulfur": (4, 15)},
}

# enemy -> {item: (chance, most)} added to combat.ENEMIES[enemy]["drops"]
ENEMY_DROPS = {
    "Grass Sprite": {"Sprite Dust": (0.3, 1)},
    "Flower Sprite": {"Sprite Dust": (0.4, 1)},
    # Rock Sprite left alone: its exact drops are pinned by tests/test_rock_sprite.py
    "Muddle Sprite": {"Sprite Dust": (0.3, 1), "Muck Gland": (0.25, 1)},
    "Flower Overgrowth": {"Thorn Barb": (1.0, 2)},
}

# ================================================================ weapons

def _acc(base, mult):
    return lambda a: float(base + a["DEX"] * mult)


# (Weapon, rarity, shop price in copper or None, shop tab, description)
# Class baselines for comparison (attrs all 10): Sword 20 ATK, Greatsword 28,
# Axe 22.5, Dagger 18, Dual Blades 18, Spear 30, Bow 28, Staff 23, Hammer 25.
NEW_WEAPONS = [
    (weapons.Weapon("Bog Iron Sword", "Sword", lambda a: a["BRU"] * 1.6 + 6,
                    _acc(88, 1.5), -1),
     "Common", 320, "Blades", "Heavier than it looks, sharper than it should be."),
    (weapons.Weapon("Thornbrand", "Sword", lambda a: a["BRU"] * 1.4 + a["DEX"] * 0.3 + 5,
                    _acc(92, 1.5), -1, special="Barbed"),
     "Uncommon", 700, "Blades", "Thorn Barbs set along the fuller.\nHits can cause Bleeding."),
    (weapons.Weapon("Obsidian Fang", "Dagger", lambda a: a["BRU"] * 0.5 + a["DEX"] * 1.1 + 4,
                    _acc(92, 2.0), 1, special="Keen"),
     "Uncommon", 520, "Blades", "A volcanic glass edge.\n+8% critical chance."),
    (weapons.Weapon("Dewsilk Twins", "Dual Blades",
                    lambda a: a["BRU"] * 0.2 + a["DEX"] * 1.6 + 2, _acc(88, 2.0), 3,
                    special="Barbed"),
     "Uncommon", 650, "Blades", "Two thin blades bound in dewsilk.\nHits can cause Bleeding."),
    (weapons.Weapon("Ironbark Maul", "Hammer", lambda a: a["BRU"] + a["TEN"] * 1.2 + 6,
                    _acc(80, 1.0), -2),
     "Common", 380, "Heavy", "A knot of ironbark on a long handle."),
    (weapons.Weapon("Golemfist", "Hammer", lambda a: a["BRU"] * 1.1 + a["TEN"] + 7,
                    _acc(78, 1.0), -3, special="Concussive"),
     "Rare", 1400, "Heavy", "A golem's core set in iron.\nHits can Stun."),
    (weapons.Weapon("Ember Hatchet", "Axe", lambda a: a["BRU"] * 1.75 + 6,
                    _acc(86, 1.0), -2, special="Searing"),
     "Uncommon", 600, "Heavy", "The head never cools.\nHits sear for 3 extra damage."),
    (weapons.Weapon("Reed Pike", "Spear", lambda a: a["BRU"] * 0.4 + a["DEX"] * 1.8 + 4,
                    _acc(88, 1.5), -3),
     "Common", 300, "Reach", "A light spear on a bundled reed shaft.\nLess reach, quicker hands."),
    (weapons.Weapon("Heartwood Longbow", "Bow", lambda a: a["DEX"] * 2.7 + 4,
                    _acc(76, 2.0), -2, special="Opening Advantage"),
     "Rare", 1200, "Reach", "Old wood that remembers how to bend."),
    (weapons.Weapon("Sprite-Glass Staff", "Staff",
                    lambda a: a["BRU"] * 0.5 + a["DEX"] * 0.5 + a["TEN"] + 4,
                    _acc(90, 1.0), 0, special="Attuned"),
     "Uncommon", 550, "Reach", "Sprite Dust fused into glass.\nPine's healing +25%."),
    (weapons.Weapon("Lily Rod", "Staff", lambda a: a["DEX"] * 0.5 + a["TEN"] * 1.3 + 3,
                    _acc(90, 1.0), 0, special="Lifebloom"),
     "Uncommon", 500, "Reach", "A swamp lily that never wilts.\nHeals Clest 2 HP each hit."),
    (weapons.Weapon("Magma Cleaver", "Greatsword", lambda a: a["BRU"] * 2.1 + 10,
                    _acc(82, 1.0), -4, special="Searing"),
     "Epic", None, "Heavy", "Cooled around a Magma Core.\nHits sear for 3 extra damage."),
]

# Weapon recipes: weapon -> materials. Crafted at camp or a Lotus (fed
# into the game's CRAFT_RECIPES by install). PLACEHOLDER amounts.
WEAPON_RECIPES = {
    "Bog Iron Sword": {"Bog Iron": 6, "Wood": 2},
    "Thornbrand": {"Raw Iron Ore": 4, "Thorn Barb": 3},
    "Obsidian Fang": {"Obsidian Shard": 3, "Reed Fiber": 2},
    "Dewsilk Twins": {"Raw Iron Ore": 3, "Dewsilk": 4},
    "Ironbark Maul": {"Ironbark": 5, "Wood": 3},
    "Golemfist": {"Lesser Golem Core": 2, "Raw Iron Ore": 4},
    "Ember Hatchet": {"Ember Shard": 3, "Bog Iron": 3, "Wood": 2},
    "Reed Pike": {"Reed Fiber": 5, "Flint": 2},
    "Heartwood Longbow": {"Heartwood": 2, "Dewsilk": 2},
    "Sprite-Glass Staff": {"Sprite Dust": 6, "Wood": 3},
    "Lily Rod": {"Swamp Lily": 4, "Wood": 2},
    "Magma Cleaver": {"Magma Core": 1, "Raw Iron Ore": 6, "Ember Glass": 2},
}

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

# ================================================================ consumables

# Battle items: name -> (rarity, description, effect). Pine uses them.
#   heal: HP to Clest     sp: SP to Clest      ward: Ward added
#   regen: Regen stacks   cleanse: Clest's debuffs   evade: +EVA, 2 enemy turns
#   bomb: fixed damage to the enemy (ignores DEF/RES, like thorns)
#   bleed / stun: status on the enemy
BATTLE_EFFECTS = {
    "Health Potion": ("Common", "A red potion. Restores 40 HP.", {"heal": 40}),
    "Greater Health Potion": ("Uncommon", "Thick and bitter. Restores 80 HP.", {"heal": 80}),
    "Stamina Tonic": ("Common", "Fizzy and sharp. Restores 25 SP.", {"sp": 25}),
    "Lily Draught": ("Uncommon", "Heals 30 HP and 15 SP.", {"heal": 30, "sp": 15}),
    "Ward Draught": ("Uncommon", "Wraps Clest in 12 points of Ward.", {"ward": 12}),
    "Sap Poultice": ("Common", "Sticky amber dressing. +2 Regen.", {"regen": 2}),
    "Antidote Salts": ("Common", "Clears Clest's debuffs and heals 10 HP.",
                       {"cleanse": True, "heal": 10}),
    "Smoke Pellet": ("Common", "Clest +20 EVA for 2 enemy turns.", {"evade": 20}),
    "Ember Flask": ("Uncommon", "Burns the enemy for 18 and may cause Bleeding.",
                    {"bomb": 18, "bleed": 0.5}),
    "Spore Bomb": ("Uncommon", "Spores in the face: 8 damage, 40% Stun.",
                   {"bomb": 8, "stun": 0.4}),
}

# Apothecary stock: tab -> [(item, price in copper)]
APOTHECARY = {
    "Potions": [("Health Potion", 60), ("Greater Health Potion", 180),
                ("Stamina Tonic", 50), ("Lily Draught", 140)],
    "Tonics": [("Ward Draught", 160), ("Sap Poultice", 70), ("Antidote Salts", 45)],
    "Bombs": [("Smoke Pellet", 80), ("Ember Flask", 150), ("Spore Bomb", 170)],
}

# Brewing recipes, crafted the same way. PLACEHOLDER amounts.
BREW_RECIPES = {
    "Health Potion": {"Grass Essence": 4, "Glowing Moss": 1},
    "Greater Health Potion": {"Health Potion": 1, "Heartwood": 1},
    "Stamina Tonic": {"Glade Dew": 1, "Flower Essence": 3},
    "Lily Draught": {"Swamp Lily": 2, "Glade Dew": 1},
    "Ward Draught": {"Rock Essence": 3, "Dewsilk": 1},
    "Sap Poultice": {"Amber Resin": 2, "Reed Fiber": 1},
    "Antidote Salts": {"Sea Salt": 3, "Kelp": 1},
    "Smoke Pellet": {"Spore Dust": 3, "Charcoal Lump": 1},
    "Ember Flask": {"Ember Shard": 1, "Sulfur": 2},
    "Spore Bomb": {"Spore Dust": 4, "Muck Gland": 1},
}

# Camp food: (rarity, description, recipe needs, minutes, buff)
FOODS = {
    "Moss Broth": ("Common", "Glowing moss simmered in muddle water.\nWarms you right through.",
                   {"Glowing Moss": 1, "Muddle Residue": 1}, 6, "Warmth"),
    "Amber Candy": ("Uncommon", "Resin boiled with flower petals until it\nsets hard. Chewy.",
                    {"Amber Resin": 1, "Flower Essence": 2}, 8, "Sugar Rush"),
    "Grilled Cap": ("Common", "A mushroom cap charred on a stick.",
                    {"Cap Mushroom": 1}, 3, "Fulfillment"),
    "Kelp Crisps": ("Common", "Salted kelp roasted until it snaps.",
                    {"Kelp": 1, "Sea Salt": 1}, 4, "Sweet Tooth"),
    "Lily Tea": ("Uncommon", "Swamp lily petals steeped in dew.\nCalm and clear-headed.",
                 {"Swamp Lily": 1, "Glade Dew": 1}, 5, "Clarity"),
}

# New buffs, same shape as game.BUFFS
BUFFS = {
    "Warmth": {"label": "Warm", "stat": "HP", "amount": 2, "every": 30,
               "lasts": 240, "max": 2},
    "Sugar Rush": {"label": "Sugar Rush", "stat": "SP", "amount": 3, "every": 5,
                   "lasts": 45, "max": 1},
    "Clarity": {"label": "Clear-headed", "stat": "SP", "amount": 1, "every": 10,
                "lasts": 240, "max": 1},
}

FOOD_SELL = {"Moss Broth": 3, "Amber Candy": 9, "Grilled Cap": 2,
             "Kelp Crisps": 2, "Lily Tea": 8}


# ================================================================ install

_installed = set()
_live = {"battle": None}       # the battle in progress (for specials)


def install(*content_modules):
    """Add everything to each content module (testing.py and/or game.py)
    and to combat, city and weapons. Safe to call more than once."""
    import combat
    import city
    targets = list(content_modules)
    g = sys.modules.get("game")
    if g is not None and g not in targets:
        targets.append(g)       # city.py and lotus.py look items up in game
    for m in targets:
        _install_content(m)
    if "core" not in _installed:
        _installed.add("core")
        _install_weapons()
        _install_drops(combat)
        _install_shops(city)
        _install_battle(combat)
        _install_sell(city)


def _install_content(m):
    if id(m) in _installed:
        return
    _installed.add(id(m))
    items = m.ITEMS
    for name, data in MATERIALS.items():
        items[name] = data
    for w, rarity, _price, _tab, desc in NEW_WEAPONS:
        items[w.name] = (w.cls, rarity, desc)
        m.EQUIP[w.name] = "Weapon"
    for name, (rarity, desc, _e) in BATTLE_EFFECTS.items():
        items[name] = ("Consumable", rarity, desc)
    for name, (rarity, desc, needs, minutes, buff) in FOODS.items():
        items[name] = ("Food", rarity, desc)
        m.RECIPES[name] = {"needs": dict(needs), "rarity": rarity, "minutes": minutes}
        m.FOODS[name] = buff
    m.BUFFS.update(BUFFS)
    _install_crafting(m)
    for kind, res in PATCH_MATERIALS.items():
        content = m.PATCH_CONTENT.setdefault(kind, {"resources": {}, "enemies": {}})
        content.setdefault("resources", {}).update(res)
    try:            # name colors in panels
        import tui
        tui.set_word_colors({name: tui.rarity_color(items[name][1])
                             for name in _new_names()})
    except Exception:
        pass


CRAFT_MINUTES = {"weapon": 60, "brew": 20}       # PLACEHOLDER


def _install_crafting(m):
    """Weapon and brew recipes go on the crafting screen, discovered like
    any recipe (one of each ingredient ever held), once crafting is
    unlocked in the story."""
    recipes = getattr(m, "CRAFT_RECIPES", None)
    if recipes is None:
        return
    for kind, table in (("weapon", WEAPON_RECIPES), ("brew", BREW_RECIPES)):
        for name, needs in table.items():
            recipes[name] = {"needs": dict(needs), "rarity": m.ITEMS[name][1],
                             "minutes": CRAFT_MINUTES[kind]}


def _new_names():
    return (list(MATERIALS) + [w.name for w, *_ in NEW_WEAPONS]
            + list(BATTLE_EFFECTS) + list(FOODS))


def _install_weapons():
    for w, *_ in NEW_WEAPONS:
        weapons.WEAPONS[w.name] = w


def _install_drops(combat):
    for enemy, drops in ENEMY_DROPS.items():
        if enemy in combat.ENEMIES:
            combat.ENEMIES[enemy].setdefault("drops", {}).update(drops)


def _install_shops(city):
    city.PLACES["apothecary"]["offers"] = list(APOTHECARY)
    descs = {name: d for name, (_r, d, _e) in BATTLE_EFFECTS.items()}
    city.STOCK["apothecary"] = {tab: [(n, p, descs[n]) for n, p in rows]
                                for tab, rows in APOTHECARY.items()}
    smith = city.STOCK.setdefault("weaponsmith", {})
    for w, _rarity, price, tab, desc in NEW_WEAPONS:
        if price is None:
            continue                    # found or crafted only
        rows = smith.setdefault(tab, [])
        if all(r[0] != w.name for r in rows):
            rows.append((w.name, price, desc.split("\n")[0]))


def _install_sell(city):
    city.SELL_ITEM.update(FOOD_SELL)


# ---------------------------------------------------------------- battle

def wielded(game):
    """Clest's equipped weapon item (None for fists)."""
    return game.equipment.get("Clest", {}).get("Weapon")


def special_of(game):
    w = weapons.WEAPONS.get(wielded(game) or "")
    return w.special if w else None


def _install_battle(combat):
    Battle = combat.Battle

    # remember the battle in progress, so weapon specials can reach it
    init = Battle.__init__

    def __init__(self, *a, **kw):
        init(self, *a, **kw)
        _live["battle"] = self
        install_specials(self.game)         # removed again by finish()
    Battle.__init__ = __init__

    finish = Battle.finish

    def finish_(self):
        finish(self)
        self.game.mods.remove_source(SOURCE + ":special")
        if _live["battle"] is self:
            _live["battle"] = None
    Battle.finish = finish_

    # new battle items: everything in BATTLE_EFFECTS goes in BATTLE_ITEMS
    # (the Item menu lists those); the value is the HP it restores
    for name, (_r, _d, e) in BATTLE_EFFECTS.items():
        combat.BATTLE_ITEMS[name] = e.get("heal", 0)

    use_item = Battle.use_item

    def use_item_(self, item, target=None):
        if item not in BATTLE_EFFECTS:
            return use_item(self, item, target)
        if not self.game.bag.take(item):
            self.say(f"No {item}\nleft.", "wait", combat.QUIET)
            return
        text = apply_effect(self, item, BATTLE_EFFECTS[item][2], target)
        self.say(f"Pine: {item}\n{text}", [item.replace(" ", "_"), "item"], combat.OURS)
    Battle.use_item = use_item_

    # the Item menu says "Restores N HP" for every item: give combat.py a
    # tui whose Option swaps that text for the item's own description
    if not isinstance(combat.tui, _ItemTextTui):
        combat.tui = _ItemTextTui(combat.tui)

    # Pine's emergency heal looks only at healing items, best first
    keeper_ai = Battle.keeper_ai

    def keeper_ai_(self):
        full = combat.BATTLE_ITEMS
        heals = sorted(((n, h) for n, h in full.items() if h), key=lambda x: -x[1])
        combat.BATTLE_ITEMS = dict(heals)
        try:
            return keeper_ai(self)
        finally:
            combat.BATTLE_ITEMS = full
    Battle.keeper_ai = keeper_ai_


class _ItemTextTui:
    """Stands in for the tui module inside combat.py only."""

    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        return getattr(self._real, name)

    def Option(self, label, *a, **kw):
        name = str(label).rsplit(" x", 1)[0]
        if name in BATTLE_EFFECTS and str(kw.get("desc", "")).startswith("Restores "):
            kw["desc"] = BATTLE_EFFECTS[name][1]
        return self._real.Option(label, *a, **kw)


def apply_effect(b, item, e, target=None):
    """Run one battle item's effect. Returns the log line after its name."""
    c = target or b.clest
    out = []
    if e.get("cleanse"):
        gone = b.statuses.cleanse(c)
        out.append("Cleansed " + ", ".join(gone) if gone else "Nothing to cleanse")
    if e.get("heal"):
        out.append(f"{c.name} +{b.heal(c, e['heal'], item)} HP")
    if e.get("sp") and "SP" in c.stats:
        before = c.now("SP")
        c.change("SP", e["sp"])
        out.append(f"{c.name} +{c.now('SP') - before} SP")
    if e.get("ward"):
        b.ward += e["ward"]
        out.append(f"Ward +{e['ward']}")
    if e.get("regen"):
        b.regen += e["regen"]
        out.append(f"Regen +{e['regen']}")
    if e.get("evade"):
        s = b.statuses.add("Smoke", b.clest, 2, "enemy")
        if s:
            n = e["evade"]
            b.game.mods.add("stat.evasion", source=s.source,
                            fn=lambda v, ctx: v + n if ctx.get("who") == b.clest.name else v)
        out.append(f"Clest EVA +{e['evade']}")
    if e.get("bomb") and b.enemy.alive:
        dmg = b.damage(b.clest, b.enemy, e["bomb"], kind="thorns")
        out.append(f"{b.enemy.name} -{dmg} HP")
    if e.get("bleed") and b.enemy.alive and b.rng.random() < e["bleed"]:
        b.statuses.add("Bleeding", b.enemy, 3, "round")
        out.append("Bleeding!")
    if e.get("stun") and b.enemy.alive and b.rng.random() < e["stun"]:
        if b.statuses.add("Stunned", b.enemy, 1):
            out.append("Stunned!")
    return "\n".join(out)


def install_specials(game):
    """Weapon specials, as mods that check what Clest wields. They live
    for one battle: added when it starts, removed by Battle.finish (like
    statuses), so nothing outlives a fight."""
    src = SOURCE + ":special"
    mods = game.mods
    mods.remove_source(src)
    clest = lambda ctx: ctx.get("who") == "Clest"

    def keen(v, ctx):
        if clest(ctx) and special_of(game) == "Keen":
            return v + SPECIALS["Keen"]["crit"]
        return v
    mods.add("stat.crit_chance", fn=keen, source=src)

    def searing(v, ctx):
        if (ctx.get("attacker") == "Clest" and ctx.get("kind") == "attack"
                and special_of(game) == "Searing" and _live["battle"] is not None):
            return v + SPECIALS["Searing"]["extra"]
        return v
    mods.add("combat.damage", fn=searing, source=src)

    def attuned(v, ctx):
        if special_of(game) == "Attuned" and ctx.get("source") not in BATTLE_EFFECTS:
            return v * SPECIALS["Attuned"]["heal_mul"]
        return v
    mods.add("combat.heal", fn=attuned, source=src)

    def on_hit(v, ctx):
        """Landed-hit specials: hp_loss only runs for a hit that landed."""
        b = _live["battle"]
        if (b is None or ctx.get("attacker") != "Clest" or v <= 0
                or ctx.get("kind") not in ("attack", "skill")):
            return v
        sp = special_of(game)
        e = b.enemy
        if sp == "Barbed" and b.rng.random() < SPECIALS["Barbed"]["chance"]:
            b.statuses.add("Bleeding", e, SPECIALS["Barbed"]["bleed_turns"], "round")
        elif sp == "Concussive" and v < ctx.get("hp", 0) and \
                b.rng.random() < SPECIALS["Concussive"]["chance"]:
            b.statuses.add("Stunned", e, 1)
        elif sp == "Lifebloom" and b.clest.alive:
            b.heal(b.clest, SPECIALS["Lifebloom"]["heal"], "Lifebloom")
        return v
    mods.add("combat.hp_loss", fn=on_hit, source=src)
