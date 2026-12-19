# testcontent: new content for the TEST BUILD

`testing.py` is a copy of `game.py` that, after its own content tables are
defined, calls `testcontent.install(globals())`. The real game (`game.py`,
`main.py`, launcher `g`) never imports this folder. Launcher `t` starts the
test build, which saves to `saves_test/`, never `saves/`.

Each agent owns one file. Don't edit `testing.py`, `game.py`, `combat.py` or
another agent's file: if the tables below can't express something, do it in
your own file's `install(game_module)` or `apply(ns)` (monkeypatch there).

| file          | owner                         |
|---------------|-------------------------------|
| `world.py`    | areas, cities, patch types    |
| `items.py`    | items, materials, weapons, armor, consumables, recipes |
| `enemies.py`  | enemies, enemy skills, spawns |
| `sidequests.py` | side quests in the areas and new cities (see its docstring) |
| `humans.py`   | human spawns and villages in the new areas (the humans are base-game `humans.py`) |
| `balance.py`  | balancing pass: overrides the others' numbers (see BALANCE_NOTES.md) |

Load order: world, items, enemies, sidequests, humans, balance (tables merged in that order),
then each file's `install(game_module)` and `apply(ns)` run, same order.

## Tables (all optional, all start empty; entries are ADDED to the game's)

world.py
- `PATCH_COLORS`   kind -> [3 hex shades]
- `PATCH_CONTENT`  kind -> {"resources": {item: (lo, hi)}, "enemies": {enemy: (lo, hi)}}
- `RULES`          area -> `worldmap.AreaRule(name, patches={kind: weight}, requires=, exits={side: area}, size=, danger=, civilized=)`
- `EXITS`          existing area -> {side: area} (link old areas to new ones)
- `CITIES`         city -> {service: (description, details)}
- `AREA_MUSIC`     area -> {"dayMusic": file, "nightMusic": file} (new areas fall back to Lush Expanse's)
- `AREA_LEVELS`    area -> (lowest, highest) enemy level

items.py
- `ITEMS`          name -> (class, rarity, description). Every new item needs one.
- `WEAPONS`        name -> `weapons.Weapon(...)` (plus an ITEMS entry)
- `ARMOR`          name -> `armor.Armor(...)` (ITEMS entry made if missing)
- `RECIPES`        food -> {"needs": {ingredient: n}, "rarity": r, "minutes": m}
- `FOODS`          food -> buff ; `BUFFS` buff -> {label, stat, amount, every, lasts, max}
- `BATTLE_ITEMS`   item -> HP restored in battle
- `STOCK`          shop ("weaponsmith", "armorsmith", ...) -> {tab: [(item, copper, text)]}, rows appended
- `SELL_ITEM` item -> copper ; `SELL_CLASS` class -> copper
- `PATCH_RESOURCES` kind -> {item: (lo, hi)}

enemies.py
- `ENEMIES`        name -> same shape as `combat.ENEMIES`
- `PATCH_ENEMIES` (or `SPAWNS`) kind -> {enemy: (lo, hi) encounter rate}
- `ENEMY_SKILLS`   skill -> {"turn": fn(battle) -> True if it used the turn,
                   "round_end": fn(battle)}; an enemy uses one via `"skill": name`

## After install
testing.py rebuilds `PATCH_MUSIC`, `EQUIP` and the item word colors, so new
areas, weapons, armor and items work without further wiring. New cities
appear in `CITIES`, but the city screen layout (`city.py` PLACES/LAYOUT) is
built around The City: a new city needing its own layout must patch that in
world.py's `apply`.

## Testing headless
From `rpg/`: `python -c "import testing"` must import cleanly. The bots
(`bots/playtest.py`) do `import game`; run them against the test build with
`python -c "import testing, runpy, sys; sys.argv=['playtest.py', ...]; runpy.run_path('bots/playtest.py', run_name='__main__')"`
(importing testing first makes `import game` return the test build).
Or use `python bots/testplay.py [ladder|journey|tune]`, which does that for you.
