# Clest & Pine: design and code guide

A turn-based RPG that runs in a terminal, written in Python. Two adventurers explore a tile map, forage, hunt, cook, fight and follow a story told through quests.

This file is for anyone, human or AI, about to change the game. Read it before writing code. It explains how the pieces fit together, the rules the code follows, and where the code doesn't follow them yet.

---

## 1. The one rule

> **Quests, skills, gear, buffs and stat changes must be addable without editing the formulas or screens they affect.**

New content goes in two places:

1. **Data tables**, such as `ITEMS`, `RECIPES`, `BUFFS`, `ENEMIES`, `SPELLS` and `QUESTS`. Adding an entry should be enough.
2. **Modifiers** (`mods.py`). Every number the game computes, and every yes/no it decides, passes through `game.mods.apply(key, value, ctx)`. Anything can hook into a key and change the result. When the hook is removed, the change is gone.

If a feature can only be added by putting an `if quest == ...` or `if has_skill(...)` inside a formula, the formula is missing a mod key. Add the key. Don't add the special case.

Section 9 lists the places that don't follow this rule yet.

---

## 2. The world in brief

- **Clest** is the **Seeker**: she fights (HP, SP), and her role is rare for a woman.
- **Pine** is the **Keeper**: he supports (HP, MP), casts spells and cooks, and his role is rare for a man.
- **Areas** (e.g. "Lush Expanse") are grids of **patches** (meadow, pond, grass...). Each patch has resources, enemies with encounter rates, and an explored %.
- **Time** moves only when an action spends it. There are day stages (Morning... Night) on a game clock.
- **Cities** have no patches. A city is a menu of services.
- Actions on a patch: Explore, Forage, Hunt, Travel, Camp (build, then cook), Map, Inventory, Status, Journal.

### Design direction (owner's decisions, not built yet)

- **Everything requires materials.**
- Pine levels up **only by consuming materials**. This happens in a city or on a **lotus** (a nomadic base).
- **Skills are synthesized from materials.**
- **Bestowal**: Pine gives skills to Clest, and it costs materials.
- Quest 3, **A Silver in Debt**: after The Bet, return to the city, borrow 1 silver from the Merchandise Trader (saved as outstanding debt), rent a Lotus, level Pine to 2 through consumption, then spend Clest’s first 3 attribute points, and learn her first skill (Lotus: Skills), which ends the quest. The talk stays in-world (no menu names or keys); the step objectives name the Lotus service to use. The loan is granted once; repayment is not yet implemented. The tutorial rental cannot expire, and the available Lotus services follow the quest step. A full 24-hour rental starts after completion. Dialogue reads the current balance; the loan remains part of the quest even if the party already has enough. Existing completed Bet saves can continue into Quest 3.
- The money is lent by a quest (no bank). Still open: how bestowal works in detail, and whether materials give different things when eaten vs. used as ingredients.

### Combat and weapons (owner's design doc)

The working baseline for Clest's attributes (BRU, DEX, VIT, TEN), the ten weapon classes with their own ATK and accuracy formulas, the hidden speed counter and the Keeper restriction is in `COMBAT_DESIGN.md`. It is the owner's text: don't edit it or fill its "Remaining Undecided Mechanics" list without approval, and propose one answer at a time. What is decided is built (`weapons.py`, `combat.Seeker`): attributes (start 10, 3 points per level), max HP and SP, base SPD, the ten weapon baselines with their own ATK and accuracy, floor rounding, and the hidden speed counter. Speed thresholds are in (Clest 8, enemies 10; the log announces a "SPEED BONUS" turn). Pine's Lotus level-ups give Clest 3 attribute points each (`Seeker.gain_points`); she has no XP of her own. Switched off or missing until decided: DEF (damage ignores it, `USE_DEFENSE`), the Bow's Opening Advantage, wiring the spend-points screen (`attributes.py`, demo entry "Clest attributes") into the game's Status screen, enemy evasion scaling (enemy `evasion` values are PLACEHOLDER) and enemy accuracy (still the old speed-gap rule). Damage has no random spread now.

### The city (owner's decisions, not built yet)

Services (the current list in `CITIES` is a placeholder and will be replaced):

| Place | What it does | Open |
|---|---|---|
| Weaponsmith | Sells weapons | 5 AM - 5 PM |
| Armorsmith | Sells armor | 5 AM - 5 PM |
| Goldsmith | Sells accessories | 5 AM - 5 PM |
| Exotic Goods | Random stock | 5 AM - 5 PM |
| Apothecary | Potions (Health Potion first) | 5 AM - 5 PM |
| Informant | Sells exploration facts | 5 AM - 5 PM |
| Merchandise Trader | Buys and sells common goods | 5 AM - 5 PM |
| Guild Hall | A board: pick up quests and rewards | 5 AM - 5 PM |
| Cookshop | Cooked food, ingredients (cooking tools much later) | 5 AM - 9 PM |
| Inn | Rest and Craft, cheaper than the Lotus | always |
| Lotus | Consume, Cook, Craft, Sleep, Store, Upgrade Seeker | always |

- **Not in the city:** no Bank (lending is a pure quest), no Appraiser, no Skill Hall, no Stables, no rival hangout. Kitchen, Workshop and Storage live inside the Lotus.
- **Pine upgrades the Seeker and appraises only in a Lotus.** Appraising is a passive event for now (no menu).
- **Hours** follow the game clock (not day stages). Arriving when it's closed: "Closed. Opens at 5 AM." Time passing past closing while inside kicks you out with a report, like a Lotus rental running out.
- **Prices and stock are PLACEHOLDER.** Gear has no stats yet (section 9, gap 2), so smiths sell placeholder-stat items until that's fixed. Buy/sell prices should go through mod keys (planned: `shop.buy`, `shop.sell`).
- **Exotic Goods** rolls random stock. **Guild Hall** and the Informant plug into quests and exploration facts.

**City map (design, to experiment with):**
- The city is a map that is always on. The cursor stays on it. You can freely select any patch and see its services as a row of icons above the map (one unique icon per place).
- Choosing an icon travels there: **5 minutes per straight step** (no diagonals) from the patch you stand on, then you're standing in that patch. Selecting a service in the patch you're already in costs **no time**.
- The city layout is **hand-made and the same every run** (not randomized).
- No confirm popup. Each icon shows **"Closes in N min"** (or "Closed · 5 AM"). A patch can hold several places. The map is small and not a full rectangle (holes are `None` in `KINDS`; wilds will get random shapes later) with the exit on the west edge for now (placeholder).
- Patches are 5x5 pixels. A gold dot per place shows on patches you're not standing on (1 centre; 2 left and right of centre; 3 two top corners and bottom middle; 4 corners; always inside the patch, never on its border). Walk wait bar: 0.5s for one step, +0.2s per extra step. The map border follows the shape.
- Built as an experiment in `city.py` (demo: "City map"; `[` and `]` skip 1 and 4 hours). In the game, the city map **is** the city's screen (no menu first). The game's actions (Inventory, Status, Journal, Quit) sit in an Actions panel left of the map: walk off the map's left edge (or esc) to reach it, right/esc comes back, and nothing wraps past the leftmost. The Lotus place opens the real Lotus screen (`city.run(..., places={"lotus": fn})`), the West Gate leaves, every other place opens its PLACEHOLDER shop screen. Layout, icons (`images/city/`), texts and hours are PLACEHOLDER data at the top of `city.py`.
- Entering a place opens a **full screen**: shop details and the small icon on the left, a **tabbed list** of what it offers in the middle (left/right switch tabs, up/down pick), the Info panel on the right. The two smiths list PLACEHOLDER items (`STOCK` in `city.py`); buying isn't built yet.

---

## 3. File map

| File | What's in it |
|---|---|
| `main.py` | Entry point. Runs `game.main()`. |
| `game.py` | Merges the base `ITEMS`, rebuilds `EQUIP` after `testcontent` loads, and exposes the recipe, buff and consumable tables. Also holds world data, `Game` and `GameScreen`. |
| `items/materials.py` | Gathered materials, enemy drops, fuel and material sell prices. |
| `items/quest_items.py` | Quest rewards and deliveries, including Ward Rune. |
| `items/valuables.py` | Valuables for trade. |
| `items/foods.py` | Meals, cooking recipes, immediate restoration and timed buffs. |
| `items/tools.py` | Resin Torch, camp gear, bane charms and their recipes. |
| `items/consumables.py` | Potions, brews, repellents, oils, throwables and battle effects. |
| `items/bags.py` | Bags, capacity bonuses and recipes. |
| `items/runes.py` | Skill, spell and passive runes, synthesis recipes and drops. Battle handlers live in `testcontent/fatten.py`. |
| `items/weapons/` | One module per class, including Barehanded. Each holds the starter, upgrades, stats, descriptions and applicable recipes. For example, `hammer.py` holds Hammer, Ironbark Maul and Golemfist. |
| `items/armor/` | `leather.py`, `chain.py` and `metal.py` hold base gear and crafted variants. |
| `weapons.py`, `armor.py` | Compatibility imports for the shared catalogs in `items/`. |
| `testcontent/items.py` | Registers expanded catalogs with the game, shops and battle system. |
| `story.py` | Compatibility imports and the combined quest list. |
| `quests/` | Main definitions in `main.py`, dialogue and checks in `story.py`, skips in `skips.py`, gates in `gates.py`, side quests in `side.py`, and gameplay rules in `progression.py`. |
| `quests/engine.py` | The quest engine: `Quest`, `Step`, `QuestMod` and `QuestLog`. It holds no content. |
| `mods.py` | The modifier registry. |
| `rules.py` | Exploration, encounters, finds, foraging and regrowth formulas, all built from mod keys. |
| `combat.py` | `Fighter`, `ENEMIES`, `SPELLS`, `BATTLE_ITEMS`, `Battle` (rules) and `BattleScreen` (drawing). |
| `saving.py` | Saves and loads a game: `saves/run.json` (seed, area shapes, every patch as generated) and `saves/progress.json` (everything else). |
| `city.py` | The always-on city map (experiment): fixed 5x4 layout, place table, icon row, 5-min-per-step travel, opening hours, shop screen. |
| `attributes.py` | The screen where Clest spends her attribute points (preview of HP, SP, speed and attack; nothing spent until Confirm). Demo only so far. |
| `skillweb.py` | The active skill web: node states (undiscovered, unlocked, learned), the learn rule, and the pixel view with stat-colored nodes. In the game it is the Lotus "Skills" service: Pine's level-ups give Clest 1 skill point each (`Seeker.skill_points` is derived: Pine's levels above 1 minus skills learned), and learned node keys are saved in `Seeker.active_skills`. Learning does not give combat actions yet. The demo entry has unlimited points. |
| `enchanting.py` | Enchant slots on gear (by rarity), material enchant pools, the Lotus "Enchant" screen, and `pre_enchant(game, item, rng, rarity=None)` for gear that drops already enchanted. Enchanted gear is its own item ("Enchanted Sword"), registered at runtime; its data is `game.enchanted`. |
| `lotus.py` | The Lotus: renting (1 silver = 100 copper for 24 game hours), Pine consuming materials to level up, and the Lotus menu. Takes `(scr, game)`, so the city and the wilds can both call it. State is `game.lotus`. |
| `worldmap.py` | Areas, patches, exits, fog, and the map screen. |
| `icons.py` | 8×8 log icons, portraits, and the icon battle log. |
| `sound.py` | Synthesized sound presets. A wav in `sounds/` with the same name overrides a preset. |
| `pixelart.py` | Half-block pixel-art rendering. |
| `tui/` | The terminal UI toolkit: compositor, panels, menus, popups, conversations and the clock. It holds no game logic. |
| `images/` | Art: `portraits/<name>.png` (16×16, facing right), `icons/*.png` (8×8, drawn black and tinted at runtime), `items/<slug>.png` or `items/generic<Class>.png` (drawn white and multiplied by the rarity colour), full bodies, and the firepit animation sheet. |

---

## 4. Modifiers (`mods.py`)

```python
value = game.mods.apply("explore.coverage", 0.35, ctx)   # in a formula

game.mods.add("explore.coverage", add=0.05, source="skill:keen_eye")
game.mods.add("combat.damage", mul=1.2, source="gear:blades")
game.mods.add("encounter.chance",
              fn=lambda v, ctx: v * 1.5 if ctx.get("night") else v,
              source="world:night")
game.mods.remove_source("skill:keen_eye")                # all of its mods go
```

- **Order for one key:** all `add`s are summed onto the value, then all `mul`s multiply it, then each `fn(value, ctx)` runs in the order it was added.
- **Values don't have to be numbers.** An fn-only key can carry a bool, a dict or a function (`action.allowed` carries a bool; `combat.drops` carries a dict).
- **`source`** is how a group of mods is removed together. Use one source per thing that grants mods. Naming: `quest:<id>:<mod name>` (made automatically), `skill:<name>`, `gear:<item>`, `buff:<name>`, `world:<thing>`.
- **`ctx`** is a dict of facts. `game.context()` gives the area, danger, night, stage and patch, and callers add their own (see below).

### Mod keys in use

| Key | Value | Extra ctx | Used for |
|---|---|---|---|
| `action.allowed` | bool | `action` | Greying out menu actions (quest gating) |
| `travel.allowed` | bool | `to`, `pond` | Which map tile Enter may travel to |
| `explore.coverage` / `.spread` / `.min_gain` / `.gain` / `.time` | number | patch facts | How fast exploring reveals a patch |
| `reveal.need` | number | `stars` | How explored a patch must be before a feature shows |
| `encounter.every` / `encounter.chance` | number | `activity`, `enemies`, `enemy` | Fight rolls during timed actions |
| `focus.encounter` / `focus.find` / `side.explore` | number | | Hunt and forage focus |
| `find.every` / `find.nothing` / `find.chance` | number | `activity`, `target`, `item` | Item finds |
| `forage.allow` | fn(item) → bool | `activity`, `target` | Which items foraging can turn up |
| `regrow.time` | number | `item` | Game hours until one gathered item is back |
| `combat.damage` | number | `attacker`, `defender`, `kind` | Every damage roll |
| `combat.hit_chance` | number | `attacker`, `defender` | Physical hit chance |
| `combat.heal` | number | `source` | Every heal in battle |
| `combat.run_chance` | number | | Running away |
| `combat.drops` | dict item → n | `enemy` | Loot after a win |
| `lotus.rent` | number (copper) | | Price of renting a lotus |
| `lotus.duration` | number (game minutes) | | Length of one rental |
| `lotus.pause_on_rent` | bool | | Pause rental expiry when paid |
| `lotus.service.allowed` | bool | `service` | Gate Lotus services |
| `city.place.allowed` | bool | `place` | Gate entry to city services |
| `shop.buy` | number | `place`, `item` | Price (copper) of something a shop sells. Read when you try to buy; buying itself isn't built yet |
| `stat.max_hp`, `stat.max_sp`, `stat.spd` | number | `who` | Clest's max HP, max SP and base SPD (before the weapon's SPD modifier) |
| `weapon.atk`, `weapon.accuracy` | number | `who`, `weapon` | Clest's weapon ATK and accuracy percent (before the 100% cap). Damage floors after `combat.damage` |
| `keeper.xp` | number | `item`, `rarity`, `times` | XP one material gives Pine when consumed |
| `stat.max_hp_flat`, `stat.max_sp_flat` | number (starts 0) | `who` | Flat max HP/SP added after every other HP/SP mod (enchants) |
| `stat.crit_chance`, `stat.defense`, `stat.resistance`, `stat.evasion`, `attr.BRU/DEX/VIT/TEN` | number | `who` | Clest's stats (enchants add to these) |
| `combat.crit_multiplier` | number (1.5) | `attacker`, `defender`, `kind` | Critical hit damage multiplier |
| `combat.lifesteal` | number (share, starts 0) | `attacker`, `defender`, `kind`, `dmg` | Share of HP damage an attack or skill heals the attacker |

**Adding a key:** wrap the number where it is computed, pass a ctx that says what is going on, and add the key to this table.

### Action names (for `action.allowed`)

`explore`, `forage`, `forage.<class>` (e.g. `forage.material`, `forage.food`), `hunt`, `travel`, `camp`, `lotus` (the city's Lotus), `map`, `inventory`, `status`, `status.clest`, `status.pine` and `journal`. A screen asks with `GameScreen.allowed(action)` and greys out an option with `GameScreen.gate(option, action)`. A greyed option says "Not now." plus the current objective.

---

## 5. Quests

Quests are the most changeable part of the game. The engine is small on purpose: **a quest is data plus small functions**, and nearly every shape comes from combining the same few fields.

### 5.1 The pieces (`quests/engine.py`)

```python
Quest(id, title, convo, desc="", goal="", steps=(), mods=(),
      on_start=None, on_finish=None, next=None)

Step(goal, check, lines=(), mods=(), on_start=None, on_done=None)

QuestMod(name, key, fn=None, add=0.0, mul=1.0, ends=None)
```

**Quest fields**

- `convo`: a `tui.Conversation`, played when the quest starts. It grows as steps finish (see 5.3).
- `desc`: one line shown in the journal and in the **New Quest!** prompt.
- `steps`: done in order. The quest finishes when the last step is done.
- `mods`: QuestMods that stay on for the **whole** quest.
- `on_start(game)` / `on_finish(game)`: hooks for anything the data can't express.
- `next`: the id of the quest that starts when this one finishes (chaining).

**Step fields**

- `goal`: a string, or `fn(game) -> str` for live text such as "(3/8)". It shows in the journal as **Current Objective** and in "Next:" toasts.
- `check(game) -> bool`: the step is done once this returns True. **It can look at any state**: bag counts, `game.cooked`, `game.eaten`, `game.equipment`, position, the clock, flags.
- `lines`: a list, or `fn(game) -> list`. These are added to the quest's conversation when the step is done, so the conversation can differ depending on what the player did.
- `mods`: QuestMods that are on **only while this is the current step**.
- `on_start(game)` / `on_done(game)`: hooks for setting things up or cleaning up (start a timer, move the party, give an item).

**QuestMod fields**

- A mod (section 4) owned by a quest.
- `ends(kind, data) -> bool`: switches it off early when a game event happens.
- Events so far: `("encounter", {"enemy"})` and `("drop", {"enemy", "drops"})`. Fire new ones with `game.event(kind, **data)`.

**QuestLog** (`game.quests`)

- Holds a **deep copy** of `story.QUESTS` per game, so progress is never stored in the module.
- States: `locked`, `active` or `done`.
- `talks` lists conversations in the order they were heard (for the Convos tab).

### 5.2 Lifecycle

1. `GameScreen.start_quest(id)`:
   - The quest becomes active.
   - Quest mods turn on, then the first step's mods, then the hooks run (`step.on_start`, then `quest.on_start`).
   - Every quest except the very first shows a **New Quest!** report.
   - The conversation plays, and a toast shows the objective.
2. **After every action**, `GameScreen.check_quests()` runs `QuestLog.check(game)`. For each active quest, **while** the current step's `check` passes:
   - its `lines` are added to the conversation,
   - its mods turn off and `on_done` runs,
   - the next step's mods turn on and its `on_start` runs.

   Several steps can finish in one action.
3. If the conversation got new lines, it plays from where it left off. A step-done chime plus a "Next:" toast follows, or the quest-done ring.
4. When the last step is done, every one of the quest's mods turns off, `on_finish` runs, and `next` starts.
5. The menu is rebuilt (`_then_check` returns `REBUILD`), so gating changes take effect immediately.

### 5.3 Conversations

These are written in `story.py` as a list:

```python
tui.Conversation([
    "Narration is a plain string, centered.",
    (PINE, "A speaker line."),
    (CLEST, "A pause marker¥ is hidden and makes the typing pause."),
])
```

- **Speakers:** `tui.Speaker(name, side="left"|"right", color=...)`. Clest is right, Pine is left. In scenes with NPCs, Clest and Pine are both on the right (`PINE_R`) and NPCs are on the left.
- **Portraits:** `images/portraits/<name>.png`, drawn facing right and flipped automatically on the right side.
- **Portrait runs:** consecutive lines from the same speaker share one portrait, and narration doesn't break the run.
- **Continuation:** step lines are appended with `convo.add(lines)`. The conversation remembers what's already been shown and plays only the new part. A step with `lines=[]` is silent.

### 5.4 Quest shapes

Every shape below uses only the fields above. The first group already appears in `story.py`.

**Already used**

| Shape | How | Example |
|---|---|---|
| Linear tutorial | Steps in order, each `check` reading state | "Starting Out" |
| Tutorial gating | Step mod `only("camp")` greys out everything else; quest mod `block("travel")` for the whole quest | "Starting Out" |
| Guaranteed outcome | Step or quest mod on `encounter.chance` / `combat.drops` / `find.*`, ending on an event | `SURE_SPRITE` ends at the first Grass Sprite met; `SURE_BULBS` ends at the first bulb drop |
| Restricted movement | `travel.allowed` mod: tiles can be selected, but Enter is refused | `POND_ONLY` |
| Live counter goal | `goal=lambda g: f"... ({n}/{goal})"` | Bet features |
| Timed goal / deadline | `on_done` of the previous step sets up state (`start_bet`); `check` compares against the clock (`bet_over`); a live header shows the tally | "The Bet" |
| Outcome-dependent conversation | `lines=fn(game)` builds different lines from state | `bet_ending`: good vs. poor draw, Pine's report of what was found |
| Scripted relocation | `on_done` moves the party | `to_pond()` |
| Chaining | `next="bet"` | Starting Out → The Bet |

**Supported now, not used yet**

| Shape | How |
|---|---|
| Parallel quests | Start several. `QuestLog.check` advances every active quest (but the toast shows only the first). |
| Side quest started by the world | Call `start_quest(id)` from any action or `on_done`, e.g. on entering a patch or meeting an NPC. |
| "Do any one of these" | `check=lambda g: a(g) or b(g)`, with `lines=fn` reacting to which one happened |
| "Do all of these, any order" | One step whose check is `all(...)`, with a live goal listing what's left |
| Hidden or surprise steps | A step with `goal=""` and a check on something the player does anyway |
| Temporary rule changes | Any mod key, for one step or one quest: cheaper cooking, no night encounters, double drops... |
| Rewards | `on_done` / `on_finish`: `game.bag.add(...)`, `game.copper += n`, `game.mods.add(..., source="reward:...")` for a permanent perk |

**Not supported yet (extend the engine when needed)**

| Shape | What's missing | Suggested approach |
|---|---|---|
| Branching (choice A leads to quest X, B to quest Y) | `next` is a single id | Allow `next` to be `fn(game) -> id or None` |
| Failure / losing a quest | No "failed" state | Add `Step.fails(game) -> bool` and a `failed` state, with `on_fail` and optional `next_on_fail` |
| Choices inside a conversation | Conversations are linear | A `report_choice` call from `on_done`, storing a flag that later checks and `lines` read |
| Repeatable quests (dailies, bounties) | `start` only works from `locked` | Add `QuestLog.reset(id)`, which deep-copies the original again |
| Quest flags / memory | Ad hoc fields on `Game` (`bet`, `cooked`, `eaten`) | Add a generic `game.flags` dict for quest state, so new quests don't add fields to `Game` |
| More event types | Only `encounter` and `drop` | Fire `game.event(...)` for travel, cook, eat, equip, level, synthesize, buy |

When you extend the engine, keep it **content-free**: `quests/engine.py` must not know any quest by name.

### 5.5 Recipe: adding a quest

1. In `quests/story.py`, write the conversation and each step's lines. **The owner writes the dialogue.** Mark anything you draft with `# DRAFT`.
2. Write each step's `check` as a function that reads state. If the state doesn't exist yet, add it to `Game` (prefer a flag, see above).
3. Gate with `only(...)` / `block(...)` mods, and bend rules with mods on existing keys. If no key exists, add one in the formula (section 4).
4. Add the `Quest(...)` to `QUESTS` in `quests/main.py` and link it with `next=` from the quest before it.
5. Test: play to it. Check the journal text, gating and conversation continuation.

---

## 6. Stats, skills, gear and buffs (current state)

- **Fighter** (`combat.py`):
  - `atk`, `defense`, `spd`, `level` are plain attributes.
  - `stats` maps a pool name to `[now, max]` (`HP`, `SP` for Clest, `MP` for Pine).
  - The party is created in `Game.__init__` with **PLACEHOLDER** numbers.
- **Spells** (`SPELLS`): Pine has only **Regenerate** (3 MP; each Regen stack heals Clest 1 HP at the end of every round). The cast code also understands `heal` and `damage` entries. Pine's battle AI is written by hand in `Battle`.
- **Battle items** (`BATTLE_ITEMS`): only Health Potion. Food can't be used in battle.
- **Gear** (`EQUIP`): maps an item to its slot. Slots:
  - left: Accessory 1, Weapon, Accessory 2
  - right: Headgear, Chestplate, Leg Plates, Boots

  An equipped item leaves the bag. **Gear gives no stats yet.**
- **Buffs** (`BUFFS`, `FOODS`): eating gives a buff with `stat`, `amount`, `every`, `lasts` and `max` stacks. These tick as game time passes and show in reports. Buffs restore pools; they don't change stats.

---

## 7. UI building blocks (`tui/`)

- `tui.report(scr, lines, title=...)`: a timed message box.
- `tui.report_choice(...)`: a choice box.
- `tui.toast(scr, text, border_color=...)`: slides in from the right, stays 3 s, blinks 3 s, slides out.
- `tui.wait(...)`: a timed bar.
- `tui.sfx(name)`: plays a sound.
- Menus: `tui.Option(label, fn, desc=..., details=..., enabled=...)`, `ItemOption`, `TabbedMenu`, `HMenu`, `InfoPanel`, `NumberTicker`.
- An action function returns `None`, or `REBUILD` to rebuild the menu.
- `GameScreen.timed(word, minutes, ...)` runs any timed action. It plays the bar, spends the time (buffs tick), and shows the report: "Word for N min", any extra lines, buff restores, the time, and "It is now <Stage>." if the stage changed.
- **Sounds** used by name: `hit`, `heal`, `coin`, `talk`, `encounter`, `victory`, `quest`, `quest_new`, `quest_step`, `error`.
- **Art conventions:** portraits are 16×16 facing right. Icons are 8×8, drawn black (black = full tint). Item art is white, multiplied by the rarity colour. The game looks for `images/items/<slug>.png`, then `generic<Class>.png`.
- **Window:** about 120×40 or larger is needed for the status and equipment screens. Battle adapts down to 80×24.

---

## 8. Conventions

- **PLACEHOLDER** marks numbers and text waiting for real values. **DRAFT** marks dialogue not written by the owner. Never remove either mark without the owner's approval.
- **Creative content (dialogue, names, art, story beats) belongs to the owner.** Propose it, mark it, and don't treat it as final.
- **Pine's voice:** deadpan and often sarcastic. His praise is sometimes sincere and sometimes not, and it should be hard to tell which.
- Keep `tui/` and `quests/engine.py` free of game content. Content lives in `story.py` and the data tables listed in Section 3.
- Keep the code plain and commented. Python standard library only (PNGs are decoded by `pixelart.py` itself). Don't add dependencies.

---

## 9. Gaps against the one rule (fix before adding the systems they block)

1. **Stats don't pass through mods.**
   - Problem: `atk`, `defense`, `spd` and max HP/SP/MP are read directly, so gear, levels, skills and buffs can't change them.
   - Fix: give `Fighter` a `stat(name)` that returns `mods.apply(f"stat.{name}", base, {"who": self.name, ...})`, and read stats only through it (damage, hit chance, turn order, run chance, max pools, the status screen). Level-ups then add to base values or add `stat.*` mods.
2. **Gear has no effect.**
   - Problem: `EQUIP` only says which slot an item goes in.
   - Fix: give each item an optional mods list (e.g. `{"stat.atk": +4}`), applied on equip with `source="gear:<who>:<slot>"` and removed on unequip.
3. **Skills are hard-coded.**
   - Problem: `SPELLS` is a table, but which skills a member knows, and Pine's AI, are hand-written.
   - Fix: store known skills per member in state, let a skill be data (cost, target, effects) plus optional mods or passives, and make the AI pick from known skills. This is what synthesis and bestowal will build on.
4. **Quest state lives in custom fields** (`bet`, `cooked`, `eaten`). Add `game.flags` (section 5.4).
5. **Few events.** Only `encounter` and `drop` fire, so QuestMods and future passives can't react to anything else.

---

## 10. Running and testing

- Run: `python main.py` (or `launch.bat` on Windows) in a large terminal window.
- To test without the opening, set `game.started = True` after creating the `Game` and force what you need. The engine can be driven headless with pexpect plus pyte, rendering screens to images.

**Weapons as items:** the seven weapon classes that are items (Sword, Greatsword, Axe, Dual Blades, Spear, Bow, Hammer) are in `ITEMS` and equip into Clest's Weapon slot (`EQUIP` is built from `weapons.WEAPONS`). Their descriptions are PLACEHOLDER. The Weaponsmith in the city sells them (PLACEHOLDER prices, three tabs: Blades, Heavy, Reach), and buying them is real: copper is taken and the item goes to the bag. The title menu offers three independent autosave slots. Existing saves remain in Slot 1. At New Game the player picks Clest's first weapon, one of the seven (`STARTING_WEAPONS` in game.py; the pick screen shows ATK/ACC/SPD at the starting attributes, what ATK grows with, attack SP, and a short description of the weapon). The opening story names that weapon (`story.personalize`, `story.bet_pond`); `Game.starting_weapon` is saved, and old saves and `Game()` default to the Dual Blades. Daggers became Dual Blades and staves Spears on 2026-12-26: `items.weapons.RENAMED` lists the names, `saving.renamed_weapons` brings old saves over.

**Level-up loop pieces:** Clest's attribute points are spent in the Lotus (the **Attributes** service; nowhere else). The Merchandise Trader's Sell tab buys any item you carry, one at a time, except Trash (`SELL` and `SELL_ITEM` in `city.py`: Common 1, Uncommon 5 copper, cooked food a little more; Rare and up are PLACEHOLDER guesses; mod key `shop.sell`). `AREA_LEVELS` in `game.py` can limit the levels enemies spawn at per area (empty now; `combat.make_enemy(name, rng, levels)` squeezes the enemy's own range into it). Enemy levels in Lush: Grass Sprite 1 to 3, Flower Sprite 2 to 4, Muddle Sprite 3 to 5, Rock Sprite 3 to 5. Rock Sprites inhabit dirt patches, dropping 1–2 Common Rock Essence (guaranteed) and an Uncommon Lesser Golem Core (25% chance). Consuming XP: Trash 1, Common 3, Uncommon 7 (PLACEHOLDER), each repeat of the same item worth 1 less (`CONSUME['step']`); at 0 the item no longer appears in the Consume list.

**Recovery and resting:** every bar of both Clest (HP, SP) and Pine (HP, MP) comes back 2% of its max per game hour whenever time passes (`Game.regen`, called from `Game.spend`; `REGEN_PER_HOUR`). A rest raises that to 5% per hour (`REST_PER_HOUR`) and takes a random 3 to 5 hours (`REST_HOURS`). Rest is at the camp (Camp > Rest) and in the Lotus (Sleep, which uses up rental time). The rest report lists what came back. The Inn's Rest tab is not built.

**Areas are blobs, not rectangles:** each area (`worldmap.Area`) grows a random connected shape inside its `size` box (`blob()`; `AreaRule.fill` is how much of the box it covers, 0.72 by default; 1 gives a full rectangle). Cells outside the shape are `area.holes`: they are never patches, can't be travelled to, and the map's border follows them. Exits sit on the outermost cell facing their side, and the cell inside from an exit always exists. Every area is generated from its own seed (`World.seed` + the area's name), so it comes out the same whenever it is first reached.

**Saving:** the game saves by itself after every action: each menu action, every shop purchase and sale, walking in the city, Lotus services and each batch consumed, cooking, feeding, equipping, and each fight (and on quit). Code that changes the game should call `game.save_now()`; the start screen offers Continue or New game when a save exists. `saves/run.json` holds the run's config: the seed, and every area built so far with its holes, exits and each patch as generated (kind, texture seed, starting resources, enemy rates). `saves/progress.json` holds the rest: where you are, which patches you've seen and how explored they are, what's left on them, bag, gear, money, time, Clest's attributes and points, both fighters' bars, quests (their state and conversations; the steps and mods themselves are loaded back from `story.py`), camps, buffs, the Lotus, the bet, and the random generator. A plain attribute added to `Game` is saved automatically; one that isn't plain data (numbers, text, lists, dicts, sets, tuples) needs hand-written code in `saving.py` (`save()` returns the names it couldn't save). `CP_SEED` still works for a new game. Delete the `saves` folder to start fresh.

**Consuming and selling:** Pine can consume any item that isn't gear and wasn't cooked or crafted (`lotus.consumable`: not in `EQUIP`, not a `RECIPES` result), Valuables like a Pond Pearl included. The Trader pays Valuables 4 times their rarity's price (`SELL_CLASS` in `city.py`, PLACEHOLDER): a Pond Pearl or Old Coin is 20 copper.
