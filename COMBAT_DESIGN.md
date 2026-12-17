# Clest — Combat & Weapon System Design Document

**Date:** December 17, 2026  
**Status:** Working Design Baseline

## 1. Character Attributes

The player allocates points into four primary attributes:

| Attribute | Abbreviation |
|---|---|
| Brutality | BRU |
| Dexterity | DEX |
| Vitality | VIT |
| Tenacity | TEN |

These are the only four numerical attributes allocated directly by the player.

Other combat statistics are derived from attributes, equipment, and applicable modifiers.

Individual weapons define their own ATK calculations. There is no universal weapon damage formula.

## 2. Weapon System

There are ten weapon classes:

1. Barehanded
2. Sword
3. Greatsword
4. Axe
5. Dagger
6. Dual Blades
7. Spear
8. Bow
9. Staff
10. Hammer

### 2.1 Weapon-specific calculations

Every individual weapon item owns its own calculation functions.

Two weapons belonging to the same class may have different:
- ATK calculations
- Accuracy calculations
- SPD modifiers
- Special effects

The class identifies the weapon category, but does not enforce a universal formula.

### 2.2 Current weapon baselines

The following are the current working formulas.

| Weapon | ATK calculation | SPD modifier |
|---|---|---:|
| Barehanded | BRU | 0 |
| Sword | (BRU × 1.5) + 5 | -1 |
| Greatsword | (BRU × 2) + 5 | -3 |
| Axe | (BRU × 1.75) + 5 | -2 |
| Dagger | (BRU × 0.5) + DEX + 3 | +1 |
| Dual Blades | (BRU × 0.2) + (DEX × 1.5) | +3 |
| Spear | (BRU × 0.5) + (DEX × 2) + 5 | -4 |
| Bow | DEX × 2.5 | -2 |
| Staff | (BRU × 0.5) + (DEX × 0.5) + TEN | 0 |
| Hammer | BRU + TEN | -2 |

These values are working balance values, not necessarily final balance.

### 2.3 Standard ATK examples

For reference, using BRU = 10, DEX = 10, and TEN = 10:

| Weapon | Standard ATK |
|---|---:|
| Barehanded | 10 |
| Sword | 20 |
| Greatsword | 25 |
| Axe | 22.5 |
| Dagger | 18 |
| Dual Blades | 17 |
| Spear | 30 |
| Bow | 25 |
| Staff | 20 |
| Hammer | 20 |

### 2.4 Damage rounding

When a damage calculation produces a fractional result, always round down.

Use floor rounding, not conventional rounding.

### 2.5 Weapon progression

Individual weapons do not have a weapon upgrade system in the current design.

Different weapons may still have different formulas and effects.

Some weapons will have special effects; not every weapon needs one.

## 3. Accuracy System

Accuracy is expressed as a percentage.

Each weapon item owns its own accuracy calculation function.

The enemy's evasion is a flat numerical score, NOT a percentage.

The enemy's evasion value is passed directly into the weapon's accuracy calculation.

### 3.1 General structure

Accuracy functions use the attacker's attributes and the target's evasion.

The current formulas follow this structure:

`Accuracy = Base + (DEX × Multiplier) - EnemyEvasion`

Final accuracy is capped at 100%.

A minimum accuracy floor has not yet been established.

### 3.2 Current accuracy formulas

| Weapon | Base accuracy | DEX multiplier |
|---|---:|---:|
| Barehanded | 90 | ×1.5 |
| Sword | 90 | ×1.5 |
| Greatsword | 85 | ×1.0 |
| Axe | 85 | ×1.0 |
| Dagger | 90 | ×2.0 |
| Dual Blades | 85 | ×2.0 |
| Spear | 85 | ×1.5 |
| Bow | 70 | ×2.0 |
| Staff | 90 | ×1.0 |
| Hammer | 80 | ×1.0 |

In formula form:

- Barehanded: `90 + (DEX × 1.5) - EnemyEvasion`
- Sword: `90 + (DEX × 1.5) - EnemyEvasion`
- Greatsword: `85 + DEX - EnemyEvasion`
- Axe: `85 + DEX - EnemyEvasion`
- Dagger: `90 + (DEX × 2) - EnemyEvasion`
- Dual Blades: `85 + (DEX × 2) - EnemyEvasion`
- Spear: `85 + (DEX × 1.5) - EnemyEvasion`
- Bow: `70 + (DEX × 2) - EnemyEvasion`
- Staff: `90 + DEX - EnemyEvasion`
- Hammer: `80 + DEX - EnemyEvasion`

### 3.3 Bow identity

Bow deliberately has a low baseline accuracy and high DEX scaling.

It is intended to require substantial DEX investment to use effectively.

### 3.4 Accuracy example

At DEX = 20 and EnemyEvasion = 15:

Barehanded:

`90 + (20 × 1.5) - 15 = 105%`

Final accuracy: 100%, after applying the cap.

## 4. Bow Special Effect

**Opening Advantage**

If the fight begins in the player's favor, Bow grants one free attack.

Restrictions:
- The free action must be an attack.
- It cannot be used for skills.
- It cannot be used for items.
- It cannot be used for other actions.

The exact definition of a fight beginning in the player's favor still needs to be specified.

## 5. Speed System

Speed is not merely a turn-order statistic. It also determines who can earn additional turns through a hidden combat counter.

### 5.1 Final SPD

An entity's weapon SPD modifier is applied to its calculated SPD:

`FinalSPD = CalculatedSPD + WeaponSPDModifier`

The weapon modifier is already included in the weapon definition.

### 5.2 Speed delta

Compare the final SPD of the two combatants:

`SpeedDelta = |EntityASPD - EntityBSPD|`

The faster entity is determined by comparing their final SPD values.

### 5.3 Hidden speed counter

The faster entity owns the speed counter.

The counter accumulates the speed delta each normal combat turn:

`SpeedCounter += SpeedDelta`

When the counter reaches the applicable Speed Threshold, the faster entity receives an additional free turn.

### 5.4 Speed Threshold

Each entity has a Speed Threshold Bonus.

The faster entity's Speed Threshold Bonus is the threshold used for that combat comparison.

In other words, the Speed Threshold Bonus is the Speed Threshold itself. It is not a separate modifier that needs to be added to another base threshold.

### 5.5 Counter overflow

If the counter exceeds the threshold, preserve the excess.

Do not discard accumulated speed.

For example, if the threshold is 10 and the counter reaches 13:
- Grant the extra turn.
- Retain the remaining 3 points.

### 5.6 Equal speed

If both entities have equal final SPD, there is no faster entity.

Combat proceeds through normal turn flow.

### 5.7 Counter reset

The speed counter resets between encounters.

### 5.8 Keeper restriction

The speed-triggered extra turn must never be granted to the Keeper.

This restriction is intentional.

The Keeper's role and mechanics are separate from the player's speed-triggered extra-turn mechanic.

## 6. Important Design Principles

- Weapon items own their individual calculations.
- Do not impose a universal BRU-to-ATK formula.
- DEX is not universally responsible for every weapon's damage.
- Enemy evasion is a flat score, not a percentage.
- Accuracy calculations directly incorporate enemy evasion.
- Accuracy is percentage-based and capped at 100%.
- Damage fractions always round down.
- Weapon SPD modifiers affect calculated SPD.
- Speed delta determines the rate of hidden counter accumulation.
- The faster entity owns the counter and receives the resulting extra turn.
- The Keeper is explicitly excluded from speed-triggered extra turns.

## 7. Remaining Undecided Mechanics

Do not silently invent answers to these.

### Attributes and derived statistics
- ~~How VIT determines maximum HP.~~ Decided, see section 9.
- How TEN determines DEF. (SP decided, see section 9.)
- ~~How base SPD is calculated.~~ Decided, see section 9. (Rounding of fractional SPD is still open.)
- Whether other attributes influence additional derived statistics.
- ~~Starting attribute values~~ Decided, see section 9. Level-up allocation is still open.

### Accuracy
- Minimum accuracy cap.
- Enemy evasion scaling.
- Buffs and debuffs affecting accuracy and evasion.

### Speed
- ~~Actual Speed Threshold Bonus values.~~ Decided, see section 9. How a threshold is assigned beyond these flat values (gear, skills) is still open.
- Detailed handling of negative speed differences and counter timing.

### Combat
- DEF and damage mitigation.
- Critical hits.
- Status effects.
- SP costs and regeneration.
- Healing and consumables.
- Enemy behavior and targeting.
- Exact conditions for Bow's Opening Advantage.

### Progression
- XP requirements. (Clest has no XP: Pine's level-ups give her points. Pine's own XP curve lives in `lotus.py`.)
- Level cap.
- Attribute points per level.
- Passive unlock thresholds and effects.
- Enemy scaling and rewards.

## 8. Instructions for Further Development

Treat everything explicitly defined in this document as the current design baseline.

Do not replace weapon-specific calculations with generalized formulas.

Do not assume proposed values are final balance values.

When developing an undecided mechanic:
1. Identify the exact unresolved decision.
2. Propose one solution at a time.
3. Explain its gameplay implications.
4. Wait for confirmation before treating it as established.

The design should remain modular enough to support unique calculations and special effects for individual weapon items.

## 9. Decisions since the baseline

Confirmed by the owner, in order:

1. **Maximum HP:** `MaxHP = 50 + (VIT × 5)`. Fractions round down like all other results.
2. **Maximum SP:** `MaxSP = 50 + (TEN × 5)`. Fractions round down.
3. **Base SPD:** `BaseSPD = (DEX / 5) + 5`. Final SPD still adds the weapon SPD modifier. Whether fractional SPD is rounded is not decided.
4. **Starting attributes:** BRU, DEX, VIT and TEN all start at 10.
6. **Speed thresholds:** Clest's is 8. Every enemy's is 10. When a free turn is earned the log must make it obvious it is a speed bonus: the owner of the turn "moves again" and the other side "hasn't recovered".
7. **Where Clest's points come from:** Pine's level-ups (at the Lotus) give Clest her 3 attribute points per level. Clest has no XP of her own.
