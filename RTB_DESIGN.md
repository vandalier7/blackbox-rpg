# RTB: the real-time battle system

**December 29, 2026 · Working design · what is built says so**

RTB = the real-time battle, today the prototype `realtime.py`. This file says
what it needs to become a whole battle system. The main game stays turn-based
until the owner says otherwise.

- **OWNER** = the owner decided it.
- **BUILT** = in `realtime.py` since December 29, written but first tested by the owner.
- **TODAY** = how `realtime.py` works now (read on December 29).
- **PROPOSED** = Claude's proposal. Not decided, don't build it without a go.

Attack numbers come from [WEAPON_BALANCE.md](WEAPON_BALANCE.md), animation rules
from [AGENTS.md](AGENTS.md) and `readme/23_attack_animations.md`.

## 1. Clest's attacks can miss

**OWNER:** Clest's attacks can miss.

**BUILT** (the numbers and rules below are Claude's; the owner asked for misses
"now too"). `Fight.accurate()` is the one place that rolls, `Fight.hits()` asks it
for a swing, `Mud.EVA` is the evasion.

- The chance is the game's own rule for her: `clamp(ACC - EVA, 50, 100)` percent.
  So she never drops below 50%, and gear that adds ACC matters.
- With starter weapons against a Muddle Sprite (EVA 6) and a Flower Sprite (EVA 12):

| Weapon | ACC | Hits EVA 6 | Hits EVA 12 |
|---|---:|---:|---:|
| Spear | 105 | 99% | 93% |
| Sword | 103 | 97% | 91% |
| Barehanded | 100 | 94% | 88% |
| Dual Blades | 95 | 89% | 83% |
| Greatsword | 94 | 88% | 82% |
| Hammer | 89 | 83% | 77% |
| Axe | 88 | 82% | 76% |
| Bow | 82 | 76% | 70% |

- Rolled at the moment of contact, once per swing for each enemy it touches. One
  sweep can hit one enemy and miss the one beside it.
- A skill of several linked hits on one target (Harpoon, Hoist, Reel In, Impale,
  Eviscerate, Home Run) rolls once, at its first contact. Otherwise the spear
  could be stuck in somebody and the rip would "miss". Bloodrush and other
  separate slashes roll for each slash. Arrow Rain, Ricochet, Swordfall, blood waves,
  eruptions and echoes roll for each hit. Whoever Home Run or Hoist throws an enemy
  onto is always hit.
- A miss: the swing plays to its end and the combo goes on. Gray "MISS", a swish,
  no damage, no freeze, no status, nothing for effects that need a hit. A swing
  that cracks the ground still cracks it.
- Never misses: the counter after a parry (already guaranteed today) and an enemy
  under Hunter's Mark (already so). Bleeding, Poison and other damage over time
  don't roll.

Hunter's Mark (OWNER, December 29): one press, only damage stops the draw. A parry by
Blade Barrier leaves her in her pose (`Fight.shielded()`).

## 2. Two equipped weapons

**OWNER:** two equipped weapons, a primary and a secondary. The only difference:
a fight starts with the primary.

So both have full damage, their own combo and their own skills. No "off-hand"
penalty, no bonus for either.

**BUILT**

- Tab, Q and E swap between the two; the wheel picks one (up: primary). No cost and no cooldown.
- The combo starts again after a swap. Buffs on Clest stay. One that needs a
  certain weapon (Riposte needs one that can parry) waits and keeps ticking.
- The screen shows both, the one in hand bright and the other small beside it.
- `rtb.json` keeps `primary` and `secondary` instead of `weapon`. Swapping in a
  fight never changes them, and every fight starts with the primary in hand.
- Always two different classes for now. (Later, PROPOSED: two different Swords
  share that class's skills and cooldowns.)
- Only the weapon in hand counts for ATK, ACC, SPD and its special effect.
- They are picked in the loadout screen (F1): open a weapon's tab, 1 makes it the
  primary, 2 the secondary. All eight and all slots are open (OWNER, for testing).
- In the main game later: the Status screen has one Weapon slot and needs a
  second. Old saves put their weapon in the primary.

### Skill slots unlock over the game

**OWNER** (December 29). H and J are the universal skills, B, N and M the weapon's:

| Step | New | Universal | Primary | Secondary |
|---|---|---|---|---|
| 1 | the start | H | B N | locked |
| 2 | the second weapon with its B and N | H | B N | B N |
| 3 | J, and M on the primary | H J | B N M | B N |
| 4 | M on the secondary | H J | B N M | B N M |

"switching them on primary and secondary lets you access more of one": during
step 3 the weapon in the primary slot has one skill more, so which weapon is the
primary matters. The slots belong to primary and secondary, not to a class.

**OWNER** (December 29): the steps do NOT come with Lotus levels ("ah no to the
lotus levels"). What unlocks them is open, see section 5.

**PROPOSED:** a slot that is still locked isn't drawn in battle. A skill set on M stays remembered when its weapon
moves to the secondary, it just can't be used there until step 4. Primary and
secondary change places in the loadout, not in a fight.

NOT BUILT. All five keys are open for both weapons (OWNER: "with all slots unlocked").

## 3. The game's numbers in real time

**TODAY:** made up. Each class has its own damage in `WEAPONS`, Clest has 200 HP
and gets 2 back a second, a mud sprite has 90 HP and hits for 6 to 10. Attributes,
gear, SP and enemy stats don't exist there.

**PROPOSED**

| In the turn-based game | In RTB |
|---|---|
| ATK | A hit does ATK x its share. The share is today's damage divided by the starter weapon's ATK (Sword opener 9 / 22), so a starting Clest does exactly what she does now. Same for skills. |
| Crit | Same chance rules (10% base, now 15% in RTB). The multiplier is x1.5 in the game and x1.8 in RTB: pick one. |
| DEF, RES, Ward | Same order as in `combat.py`: Ward, DEF, RES, floor at the end. DEF is flat, so many small hits (Dual Blades) suffer more. Watch it. |
| SPD | Speeds up her swings by the SPD that gear and effects add. The weapon's own SPD is left out, because its animations already are that fast or slow. The bonus turn goes away. |
| SP | **OWNER:** SP stays in battle, because it ties to exploration. Skills cost SP on top of their cooldown, normal attacks are free, landed hits give none back, and what is left goes back to the map with her. She recovers the same percent of it as of HP. BUILT: 100 SP, 1% a second, 20% after a wave, all of it when she gets up again; costs are Claude's, `SP_COST` in `window/weapon_skills.py`. Paid when the skill starts, not given back if it misses or is broken off. |
| EVA | The chance that an enemy's hit misses Clest, by the enemies' formula. |
| Defend | Gone. Walking away and parrying take its place. |
| Status turns | One turn = about 3 seconds, tuned one status at a time. |
| Run | Leave the arena at its edge. |

All of it goes through the mods (`mods.py`), like everything else.

## 4. Enemies, Pine and the fight itself

The design for noticing, grudges, taking turns, Tab control of Pine and his AI was
talked through on December 28. The owner liked it and said not to build it yet.
It is in the project notes under "Real-time aggro and party design". It needs one
change now: it puts switching to Pine on Tab, and Tab is also a weapon key today.
**PROPOSED:** Tab switches between Clest and Pine, Q and E swap her weapons.

**PROPOSED** for a fight from start to end:

1. A patch opens as an arena in that patch's look, with one to three enemies.
2. Clest stands ready with her primary. An ambush means the enemies are close
   and already awake.
3. It is won when every enemy is down: the same drops and loot card as now.
4. It is lost when Clest and Pine are both down.
5. Back to the map, with HP carried over as now.

### Two ways to play it: mobile and PC

**OWNER** (December 29): one shared game, two launch options. **BUILT:**

- `realtime.py` is the fight. It knows nothing of keys, fingers or buttons, it only
  asks its `controls`: `window/pc_controls.py` (keyboard, `window/battle_hud.py`,
  `window/loadout.py`) or `window/touch_controls.py` (touch, `window/touch_loadout.py`).
  A new rule goes into the fight, never into one of these.
- `realtime.py mobile` starts the mobile one in a window on a PC, the mouse is a
  finger. Both bats ask. The phone's app asks at its start: the game or the fight.
- **OWNER:** weapon skills around the attack button, H and J in a row left of B, SP a
  very thin line below them and around the attack button up to the swap, HP only on
  Clest, both weapons at once in the loadout, and skills must work while the other
  thumb holds the stick.
- So a skill she is about to cast keeps its target while she walks (also on a PC). Out
  of its range she goes to the target by herself, whatever the stick says, and casts it.
- Claude's: tapping an enemy picks it, the camera keeps her in the middle so that she
  doesn't walk under the buttons, the pause button.
- **OWNER:** the fight is drawn twice as big on mobile (`ZOOM`), and the stick stays in one place.

## 5. Open questions for the owner

One at a time, in this order. Nobody fills these in silently.

1. (Answered: SP recovers in a fight at the same percent as HP.)
2. What unlocks steps 2, 3 and 4 of the skill slots (section 2)? Not Lotus levels.
3. How much HP Clest has: the prototype's 200, or the game's 50 + 5 x VIT (100 at
   the start) with enemies tuned to it?
4. Does an enemy's hit go by EVA, or can only walking away avoid it?
5. When the main game changes over, if it does.

## 6. Build order

Each step can be played by itself in the prototype.

1. DONE: primary and secondary (section 2).
2. DONE: misses, with the enemies' evasion (section 1), and SP.
3. Real stats from the game's weapons, attributes and enemies (section 3).
4. Enemies that notice and take turns, then a second kind of enemy.
5. Pine: control, spells, AI.
6. Start and end of a fight, then the main game, only with the owner's go.

## 7. Where it goes in the code

| What | Where in `realtime.py` |
|---|---|
| The hit roll | `Fight.accurate()`, `hits()`, `missed()`; `Clest.rolls` keeps a linked skill's one roll |
| Evasion | `EVA` on `Mud` and its subclasses |
| The two weapons | `Clest.primary`, `secondary`; `weapon` is the one in hand. `Fight.hold()`, `switch()`; `carry()` in `window/loadout.py` |
| SP | `Clest.sp`, `Fight.affords()`, `recover()`, spent in `begin()` and `cast_universal()` |
| Damage from ATK | `WEAPONS` and `WeaponSkill.damage` become shares, in `land()` |

`realtime.py` changes often and from several sides. Take it fresh from the PC
before every edit.
