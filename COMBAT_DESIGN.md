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

Individual weapons define their own ATK calculations. There is no universal weapon damage formula. The flat additive constant in each weapon ATK formula is its weapon attack modifier.

## 2. Weapon System

There are eight weapon classes (Dagger became Dual Blades and Staff became Spear on 2026-12-26; tables below may still list them):

1. Barehanded
2. Sword
3. Greatsword
4. Axe
5. Dual Blades
6. Spear
7. Bow
8. Hammer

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
| Greatsword | (BRU × 2) + 8 | -3 |
| Axe | (BRU × 1.75) + 5 | -2 |
| Dagger | (BRU × 0.5) + DEX + 3 | +1 |
| Dual Blades | (BRU × 0.2) + (DEX × 1.5) + 1 | +3 |
| Spear | (BRU × 0.5) + (DEX × 2) + 5 | -4 |
| Bow | DEX × 2.5 + 3 | -2 |
| Staff | (BRU × 0.5) + (DEX × 0.5) + TEN + 3 | 0 |
| Hammer | BRU + TEN + 5 | -2 |

These values are working balance values, not necessarily final balance.

### 2.3 Standard ATK examples

For reference, using BRU = 10, DEX = 10, and TEN = 10:

| Weapon | Standard ATK |
|---|---:|
| Barehanded | 10 |
| Sword | 20 |
| Greatsword | 28 |
| Axe | 22.5 |
| Dagger | 18 |
| Dual Blades | 18 |
| Spear | 30 |
| Bow | 28 |
| Staff | 23 |
| Hammer | 25 |

### 2.4 Damage rounding

When a damage calculation produces a fractional result, always round down.

Use floor rounding, not conventional rounding.

### 2.5 Weapon progression

Individual weapons do not have a weapon upgrade system in the current design.

Different weapons may still have different formulas and effects.

Some weapons will have special effects; not every weapon needs one.

## 3. Accuracy and Evasion Ratings

ACC and EVA are opposing scores, not percentages. Both sides use
`Hit probability = ACC / (ACC + EVA)`. Zero ACC cannot hit; positive
ACC against zero EVA always hits. Speed does not affect hit chance.
No minimum hit chance or extra cap is imposed.

Clest's base EVA = DEX. Equipped armor adds EVA.
Weapon-specific ACC formulas retain their original base and DEX scaling,
but no longer subtract enemy EVA or cap the rating at 100.

| Weapon | ACC |
|---|---|
| Barehanded | 90 + DEX x 1.5 |
| Sword | 90 + DEX x 1.5 |
| Greatsword | 85 + DEX |
| Axe | 85 + DEX |
| Dagger | 90 + DEX x 2 |
| Dual Blades | 85 + DEX x 2 |
| Spear | 85 + DEX x 1.5 |
| Bow | 70 + DEX x 2 |
| Staff | 90 + DEX |
| Hammer | 80 + DEX |

At DEX 20, Barehanded has ACC 120. Against EVA 15, hit probability
is 120 / 135 = 88.89%.

Starter enemy ratings (provisional ACC; existing EVA retained):

| Enemy | ACC | EVA |
|---|---:|---:|
| Grass Sprite | 80 | 7 |
| Flower Sprite | 100 | 12 |
| Rock Sprite | 85 | 4 |
| Flower Overgrowth | 105 | 8 |
| Muddle Sprite | 90 | 6 |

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

### 5.3 Visible speed counter

Clest has her own counter and all enemies share one. Compare Clest with the
fastest living enemy, excluding Pine. Only the leading side gains progress;
the other side retains its value. The battle bar displays the current leader's
progress.

The leading counter accumulates the speed delta at the end of each round:

`SpeedCounter += SpeedDelta`

When the counter reaches the applicable Speed Threshold, the faster entity receives an additional free turn in the next round.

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
- Speed delta determines the rate of visible counter accumulation.
- The faster entity owns the counter and receives the resulting extra turn.
- The Keeper is explicitly excluded from speed-triggered extra turns.

## 7. Remaining Undecided Mechanics

Do not silently invent answers to these.

### Attributes and derived statistics
- ~~How VIT determines maximum HP.~~ Decided, see section 9.
- DEF from VIT and RES from TEN: decided, see Defense and Resistance below.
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
- DEF and damage mitigation: decided.
- Critical hits: baseline rules decided; see Skill system and progression. Implementation details remain open.
- Status effects: first effects and duration rules decided below; general implementation details remain open.
- SP costs: Clest normal attacks, first-ring skills and per-round SP regeneration decided below.
- Healing and consumables.
- Enemy behavior and targeting.
- Exact conditions for Bow's Opening Advantage.

### Progression
- XP requirements. (Clest has no XP: Pine's level-ups give her points. Pine's own XP curve lives in `lotus.py`.)
- Level cap.
- Attribute/Skill Points per Pine level: decided below (3 AP, 1 Skill Point).
- Passive Web unlock thresholds and individual effects remain open.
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
7. **Where Clest's points come from:** Pine's level-ups (at the Lotus) give Clest 3 attribute points and 1 Skill Point per level. Clest has no XP of her own.


## Defense and Resistance

- Base DEF = VIT x 0.2 (flat damage reduction).
- Base RES = TEN x 0.5 percentage points (percentage damage reduction).
- Starting VIT/TEN of 10 give 2 DEF and 5% RES.
- DEF/RES retain their fractions, with hooks for equipment and modifiers.
- RES is bounded to 0–100%; no lower cap has been established.
- Normal attack variation is +/-1, Ward absorbs the raw damage first,
  then DEF subtracts flat damage, RES multiplies the remainder, and the
  Defend roll applies. Floor only the final HP loss.
- Landed ordinary attacks that get past Ward deal at least 1 HP unless
  perfectly defended. Thorny Battlefield remains fixed damage, bypassing
  DEF and RES while still being absorbed by Ward.


## Starter armor

Common armor, available from the Armorsmith. Each piece occupies its
respective slot and one bag slot when unequipped. Classes may be mixed;
no set bonuses or requirements. Chain has no boots; mix in Leather or Metal boots.

| Item | Slot | DEF | RES % | SPD | EVA | Copper |
|---|---|---:|---:|---:|---:|---:|
| Leather Cap | Headgear | 0.3 | 0.5 | 0 | 2 | 30 |
| Leather Vest | Chestplate | 0.6 | 1 | 0 | 2 | 60 |
| Leather Leggings | Leg Plates | 0.4 | 0.5 | 0 | 1 | 35 |
| Leather Boots | Boots | 0.2 | 0 | 0 | 3 | 25 |
| Chain Coif | Headgear | 0.5 | 1.5 | -0.1 | 0 | 45 |
| Chainmail | Chestplate | 1.2 | 3 | -0.4 | 1 | 85 |
| Chain Leggings | Leg Plates | 0.8 | 2 | -0.3 | 0 | 50 |
| Iron Helm | Headgear | 0.9 | 0.5 | -0.3 | 0 | 55 |
| Iron Breastplate | Chestplate | 2 | 2 | -0.8 | 0 | 100 |
| Iron Greaves | Leg Plates | 1.3 | 1 | -0.5 | 0 | 60 |
| Iron Sabatons | Boots | 0.8 | 0.5 | -0.4 | 0 | 45 |


## Monster attack balance

Enemy base ATK values were increased to make armor meaningful; Rock and Muddle were then adjusted down by 2.
Grass Sprite 9, Flower Sprite 17, Rock Sprite 12, Muddle Sprite 13,
Flower Overgrowth 20. Existing +2 ATK per level above minimum is unchanged.
Clest's weapon formulas and the fixed 2-damage Thorny Battlefield are unchanged.


## Pine's autonomous support policy

Manual orders take priority; Hold disables autonomous support. Emergency
healing items retain the existing 25% HP gate. Ward is considered when
the barrier is 3 HP or less and Pine has enough MP: the AI estimates
remaining combat length, hit damage with DEF/RES, ACC/EVA, speed bonuses,
the 25% chance of attacks targeting Pine, enemy SP, existing Regen, and
Thorny Battlefield. It casts Ward if the next hit threatens at least
25% of Clest's remaining HP or a multi-round fight threatens at least
40%, provided Ward prevents damage. Otherwise eligible Regenerate casts
are guaranteed (no chance roll), with the existing 5-stack cap and HP
conditions. Thresholds are provisional playtest values.

## Skill system and progression (confirmed design; not yet implemented)

### Character progression and skill webs

- Pine is the sole level-bearing character. Each level grants Clest 3 Attribute Points and 1 Skill Point. Clest has no EXP or levels.
- Clest has separate circular Active and Passive Skill Webs, both rooted inward at BRU, DEX, TEN and VIT. Branches expand outward and connect to adjacent branches, allowing hybrid specialization.
- BRU: raw combat power. DEX: weapon proficiency, critical techniques, evasion and accuracy. VIT: defense and health. TEN: determination and increasing power in dire conditions.
- Both webs share the same Skill Point pool. Nodes are manually unlocked using Skill Points, subject to base attribute requirements and connected-node prerequisites.
- Clest starts with 2 active combat skill slots, maximum 7. Passive skills are always active once learned, have no slot limit, have no ranks, and are exclusively acquired through the Passive Web. There are no passive runes.
- Pine has no spell web. New spells are acquired via spell runes, independent of equipped capacity. Pine starts with 2 equipped spell slots; levels 8, 15, 22 and 29 grant one each (maximum 6 under the current milestones). Equip or reorder spells only at a Lotus.
- Basic actions do not occupy active skill slots. Loadouts can be changed outside combat.

### Rune Crucible

- Active skill runes teach Clest new active skills. An active skill learned from the web reveals its corresponding rune recipe for mastery. Web-exclusive skills cannot be synthesized before their web unlock.
- Rune-derived active skills may be learned regardless of attributes, but can only be used while their total (including equipment) attribute requirements are met. They remain learned when requirements fall out of range.
- Additional copies of an active skill rune or spell rune upgrade the corresponding learned ability. Exact upgrade costs, maximum ranks, recipe ingredients and rank scaling remain undecided.
- Skills and spells may define custom effect calculations. Individual skills can define their own damage formulas, accuracy, critical chance, costs, target and conditions.

### First ring of Clest's Active Web (Rank I)

WAM means the weapon attack modifier: the flat additive constant in the equipped weapon's ATK formula (e.g., Greatsword +8), not its full calculated ATK. Weapon eligibility is a requirement by class, not a damage bonus. An incompatible equipped weapon makes the skill unusable.

| Skill | Root | Rank I damage/effect | Eligible weapon classes | SP | Cooldown (Clest turns) |
|---|---|---|---|---:|---:|
| Bash | BRU | BRU x 2 + WAM + 5 | Greatsword, Axe, Hammer | 6 | 2 |
| Precise Strike | DEX | DEX x 2 + WAM + 5; +70 percentage points critical chance | Sword, Dual Blades, Bow, Spear | 8 | 2 |
| Body Slam | VIT | VIT x 1.5 + DEF; inflicts Stunned for 1 enemy turn on hit | Unrestricted | 10 | 4 |
| Roar | TEN | BRU bonus equal to missing HP percentage; lasts 2 turns; non-stackable | Unrestricted | 5 | 4 |

- Stunned denies the enemy its next turn. Roar increases BRU (not a direct ATK multiplier): bonus BRU = BRU x (1 - CurrentHP / MaxHP). At 30% remaining HP, the bonus is +70% BRU.
- Skill cooldowns advance on Clest's turns, including speed-earned extra turns. The cast turn does not consume cooldown: after casting Bash (2-turn cooldown), the next Clest turn has 2 turns remaining, the following turn has 1 remaining, and the third following turn may cast Bash again. Status-duration interaction with extra turns remains to be specified.
- Ordinary attacks have a base cost of 3 SP for Barehanded, Sword, Dual Blades and Bow; 4 SP for Greatsword, Axe, Spear and Hammer. Each attack varies by -1, 0, or +1 SP (actual 2-4 or 3-5 respectively). Passive SP regeneration is 1 SP per round.
- Base critical chance: 10%. Additional critical chance comes from passives, buffs, items and skill-specific bonuses, never directly from DEX. Base critical damage multiplier: 1.5x. Precise Strike has 80% critical chance before other modifiers.
- Required implementation foundations: status effects (buffs/debuffs, stacking, turn duration and expiration), critical hits, skill execution and cooldowns.
- Still to decide: node unlock thresholds and exact point costs, slot unlock milestones, general critical/status event ordering, Roar application/recalculation timing, and rune rank scaling. Actual SP-cost roll and insufficient-SP handling remain to be specified. The 1 SP regeneration and new attack costs will need playtesting.

