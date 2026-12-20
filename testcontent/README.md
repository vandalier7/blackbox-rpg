# testcontent: expanded base-game content

`game.py` installs this package after its own content tables are defined.
The normal launcher (`main.py`, launcher `g`) uses `saves/`. Launcher `t`
runs `testing.py`, the same game with isolated `saves_test/`.

Each agent owns one file. Don't edit `testing.py`, `game.py`, `combat.py` or
another agent's file: if the tables below can't express something, do it in
your own file's `install(game_module)` or `apply(ns)` (monkeypatch there).

| file          | owner                         |
|---------------|-------------------------------|
| `world.py`    | areas, cities, patch types    |
| `items.py`    | installs catalogs from `../items/` and connects effects, drops and shops |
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

Item registration tables (edit definitions in `../items/` by class)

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
game.py rebuilds `PATCH_MUSIC`, `EQUIP` and the item word colors, so new
areas, weapons, armor and items work without further wiring. New cities
appear in `CITIES`, but the city screen layout (`city.py` PLACES/LAYOUT) is
built around The City: a new city needing its own layout must patch that in
world.py's `apply`.

## Testing headless
From `rpg/`: `python -c "import game"` must import cleanly. The bots
(`bots/playtest.py`) do `import game`; run them against the test build with
`python -c "import testing, runpy, sys; sys.argv=['playtest.py', ...]; runpy.run_path('bots/playtest.py', run_name='__main__')"`
(both imports use the same base-game implementation).
Or use `python bots/testplay.py [ladder|journey|tune]`, which does that for you.
