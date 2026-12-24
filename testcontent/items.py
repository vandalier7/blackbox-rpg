"""Install the catalogs in items/ into game, shops, drops and battle effects.

Every number here is a PLACEHOLDER proposal for the balance pass.
Effects use the mod API or the battle's StatusBook.
"""

import sys

from items import weapons
from items.materials import MATERIALS
from items.weapons import NEW_WEAPONS, SPECIALS, WEAPON_RECIPES
from items.consumables import APOTHECARY, BATTLE_EFFECTS, BREW_RECIPES
from items.foods import EXTRA_FOODS as FOODS, EXTRA_BUFFS as BUFFS, FOOD_SELL

SOURCE = "testitems"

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
        if (special_of(game) == "Attuned" and ctx.get("source") != "Regrowth"
                and ctx.get("source") not in BATTLE_EFFECTS):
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
