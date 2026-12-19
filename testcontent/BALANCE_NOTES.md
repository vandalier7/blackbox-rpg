# Balance pass on the test build (2026-12-18)

All changes are in `testcontent/balance.py`, which loads last and overrides
the content files' numbers (delete an entry to get the original back).
`BESTIARY.txt` still shows the content thread's original HP/ATK.
Nothing in game.py, combat.py, city.py or lotus.py was changed.

## How it was measured
`python bots/testplay.py [ladder|journey|tune]` from `rpg/` (runs headless,
under 2 minutes each):
- **ladder**: every enemy in every area it spawns in, at that area's level,
  against a party of that area (3 builds, shop gear, no Clest skills or
  battle items).
- **journey**: bots walk Lush -> Saltwind -> Hollowroot -> Sunken Fen ->
  Windworn -> Ember Ridge -> Cinder Caldera, hunting, selling, renting the
  Lotus, buying gear; they fight each miniboss once when moving on.
- **tune**: finds one HP+ATK multiplier per new enemy to hit a target.

## Bot harness fix (affects every bot run)
`bots/playtest.py` called attack/enemy-turn directly instead of
`Battle.play_turn`, and never called `Battle.finish()`. So statuses never
ticked or expired, stuns didn't skip turns, and status mods carried over
into later fights (a Bark Sprite ended up taking 1 damage per hit). Now it
goes through `play_turn` and `finish()`, like the battle screen. Base-game
numbers barely move (no base enemy uses statuses), so the earlier base
findings stand; the test-build enemies were badly mis-measured before.

## Findings before tuning
- Normal enemies were far too easy: 100% wins in every area, costing 10-35%
  of Clest's HP, even for a party 2 levels under the area.
- Minibosses won 96-100% except Caldera Drake (57-100% by build).
- Money: new Commons sold for 1 copper and Uncommons 5, so bots made ~3
  copper/day, rented the Lotus once, never bought a weapon, and reached
  the Highlands with Pine at lv 1-5 still holding the Dagger.
- XP: the new materials raise the whole-game XP pool from 189 to 1681
  (Pine lv 6 -> 18 max). Magma Core alone (Epic) is worth 465.

## What changed (balance.py)
- **Enemy HP/ATK** (ENEMY_STATS), tuned against a party one Pine level
  under the area's band (how bots actually arrive): normals now cost
  ~20% HP per fight in old areas rising to ~35% in Cinder Caldera;
  minibosses are won ~75% at full HP. Biggest raises: Bark, Dust, Thistle
  Sprites and Glade Wisp (x1.6-1.75), Sand Skitter x1.5, minibosses
  x1.0-1.4. Thicket Lurker and Tidepool Snapper went slightly down.
- **Sell prices** (MATERIAL_SELL) for test-build materials only, rising by
  area: Commons 2-8 copper, area Uncommons 15-35, miniboss trophies
  60-150, rares 60-80, Magma Core 250.
- Test `test_enemies` now starts some fights with the enemy hurt, so the
  Mire Queen's Swallow (below 50% HP) still gets exercised.

## Journey after tuning (10 bots, 90 days)
Bots now feed Pine at the free wild Lotus in the Lush Expanse on every trip
to The City (earlier runs wrongly paid city rent, which starved Pine of XP).
- 9 of 10 bots reach Cinder Caldera by day 90, Pine lv 8-10, about the
  level of each area's band. Minibosses on the first try: roughly 70% wins.
- Normals in their own area: 86-100% wins.

## Owner decisions (2026-12-18)
- Bag 8 -> 16 slots (game.py and testing.py `Bag.DEFAULT_CAPACITY`;
  saving.py gives old saves the bigger bag). Applied.
- Encounters halved while travelling and while foraging with a quest
  active (`rules.ENCOUNTER["travel"]`, `["quest_forage"]`). Applied.
- DEX builds toned down: Dual Blades DEX x1.5 -> x1.1 and SPD +3 -> +1
  (weapons.py); Dewsilk Twins DEX x1.6 -> x1.2, SPD +3 -> +1
  (balance.py). Bots: DEX build now loses ~39% HP per fight vs 36-45% for
  the others (was 25% vs 35-44%). Applied.
- Base weapons pass (owner: "do what u have to do", 2026-12-18), weapons.py:
  Spear BRU x0.5 + DEX x2 + 5 -> BRU x0.5 + DEX x1.5 + 8; Bow DEX x2.5 + 3
  -> DEX x2 + 8; Dual Blades BRU x0.2 + DEX x1.1 + 1 -> BRU x0.5 + DEX x1 + 3.
  All three still start at 28/28/18 ATK (attrs 10) but grow slower with DEX.
  balance.py follows: Reed Pike (was weaker than the plain Spear), Heartwood
  Longbow, Dewsilk Twins; adds a shop Bog Iron Greatsword (650c, BRU x2.1+10)
  so Greatsword has an upgrade. Openings: Dual Blades/BRU now reaches Caldera
  (14/20 bosses, was stuck in the Fen at 2/11); Greatsword buys its upgrade.
  Matched DEX builds still win ~23/24 bosses, but so do matched BRU builds
  (Axe/BRU 23/24, Greatsword/Mixed 23/24); halving DEX->EVA in a test run
  changed nothing, so the bots no longer show DEX as the outlier.
- Per-level enemy scaling: rejected (enemies are tuned per area).

## Still open
- Income (~6 copper/day) is low against weapons at 250-1400 copper; the
  BRU/VIT bots never afford their first weapon in 90 days.

## Bot limits
No Clest skills, battle items, cooking, quests or camps; trips to The City
take a flat 4 hours; bots don't retry a lost miniboss. Players with skills
and items will find all of this easier than the bots do.
