"""
testcontent - expanded content installed by the base game (game.py).

game.py calls install() once, right after its own content tables are defined.
The testing.py launcher uses the same game with saves_test/ instead of saves/.

One file per kind of content, so each can be worked on separately:

    enemies.py   new enemies, their skills, where they spawn
    world.py     new areas, cities, patch types, links from old areas
    items.py     new items, materials, weapons, armor, consumables, recipes

Every file fills in the same-named tables the real game uses (start empty,
add entries). Anything the tables can't express goes in that file's
install(game_module) (gets the testing module) or apply(ns) (gets its
globals()); both run last, after every file's tables are merged.
See README.md in this folder for every table and its shape.
"""

import importlib
import sys

import armor
import city
import combat
import weapons

PARTS = ("world", "items", "draws", "enemies", "sidequests", "humans", "balance", "fatten",
         "chapters", "feel", "squads", "battleview", "ui", "services", "helpdocs", "fieldnotes")   # places, things, foes, quests, the balance pass,
         # the "fatten up" plan, chapters, player-facing fun, fights against up to 3 enemies,
         # the full-screen battle view, the UI pass, city and village services, the help articles


def _merge(dst, src):
    """Add src's entries to dst. Nested dicts merge one level deep."""
    for k, v in (src or {}).items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            dst[k].update(v)
        else:
            dst[k] = v


def _merge_patches(ns, table, key):
    """{patch kind: {name: (lo, hi)}} -> PATCH_CONTENT[kind][key]."""
    for kind, entries in (table or {}).items():
        ns["PATCH_CONTENT"].setdefault(kind, {}).setdefault(key, {}).update(entries)


def install(ns):
    """ns: game.py's globals(). Merge every part's tables into them."""
    loaded = []
    for name in PARTS:
        try:
            mod = importlib.import_module(f"testcontent.{name}")
        except ModuleNotFoundError as e:
            if e.name != f"testcontent.{name}":
                raise
            continue
        loaded.append(mod)
        get = lambda attr: getattr(mod, attr, None)

        # ---- world
        _merge(ns["PATCH_COLORS"], get("PATCH_COLORS"))
        _merge(ns["PATCH_CONTENT"], get("PATCH_CONTENT"))
        ns["RULES"].update(get("RULES") or {})
        for area, exits in (get("EXITS") or {}).items():
            ns["RULES"][area].exits.update(exits)
        _merge(ns["CITIES"], get("CITIES"))
        ns["AREA_MUSIC"].update(get("AREA_MUSIC") or {})
        ns["AREA_LEVELS"].update(get("AREA_LEVELS") or {})

        # ---- items
        ns["ITEMS"].update(get("ITEMS") or {})
        weapons.WEAPONS.update(get("WEAPONS") or {})
        for aname, item in (get("ARMOR") or {}).items():
            armor.ARMOR[aname] = item
            ns["ITEMS"].setdefault(aname, (item.kind, "Common", item.desc))
        ns["RECIPES"].update(get("RECIPES") or {})
        ns["FOODS"].update(get("FOODS") or {})
        ns["BUFFS"].update(get("BUFFS") or {})
        combat.BATTLE_ITEMS.update(get("BATTLE_ITEMS") or {})
        city.SELL_ITEM.update(get("SELL_ITEM") or {})
        city.SELL_CLASS.update(get("SELL_CLASS") or {})
        for shop, tabs in (get("STOCK") or {}).items():
            for tab, rows in tabs.items():
                city.STOCK.setdefault(shop, {}).setdefault(tab, []).extend(rows)
        _merge_patches(ns, get("PATCH_RESOURCES"), "resources")

        # ---- enemies
        combat.ENEMIES.update(get("ENEMIES") or {})
        _merge_patches(ns, get("PATCH_ENEMIES"), "enemies")
        _merge_patches(ns, get("SPAWNS"), "enemies")       # same thing
        ENEMY_SKILLS.update(get("ENEMY_SKILLS") or {})

    _hook_enemy_skills()
    game_module = sys.modules[ns["__name__"]]
    for mod in loaded:                      # free-form extras, last
        if hasattr(mod, "install"):
            mod.install(game_module)        # gets the game module itself
        if hasattr(mod, "apply"):
            mod.apply(ns)                   # gets game.py's globals()
    from items import edits
    edits.apply(ns)                         # what item_editor.py saved goes over it all
    from quests import made
    made.apply(ns)                          # and the quests made in quest_editor.py
    return [m.__name__ for m in loaded]


# ---------------------------------------------------------------- enemy skills
# skill name -> {"turn": fn(battle) -> bool, "round_end": fn(battle)}
#   turn:      runs at the start of the enemy's turn. Return True if the
#              skill used the turn (the normal attack is skipped).
#   round_end: runs at the end of every round while the enemy is alive.
# An enemy uses one with "skill": "<name>" in its ENEMIES entry.
ENEMY_SKILLS = {}
_hooked = False


def _hook_enemy_skills():
    global _hooked
    if _hooked:
        return
    _hooked = True
    Battle = combat.Battle
    plain_turn, plain_end = Battle.enemy_turn, Battle.end_round

    def enemy_turn(self):
        spec = ENEMY_SKILLS.get(getattr(self.enemy, "skill", None))
        if spec and spec.get("turn") and spec["turn"](self):
            return None
        return plain_turn(self)

    def end_round(self):
        spec = ENEMY_SKILLS.get(getattr(self.enemy, "skill", None))
        if spec and spec.get("round_end") and self.enemy.alive:
            spec["round_end"](self)
        return plain_end(self)

    Battle.enemy_turn, Battle.end_round = enemy_turn, end_round
