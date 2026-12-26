# Keptsought | Weapon scaling and combat stats

**December 21, 2026 · Approved design · Gameplay implementation pending**

This specification supersedes the overlapping stat, accuracy, weapon and speed rules in [COMBAT_DESIGN.md](COMBAT_DESIGN.md). It covers Clest, the nine starter weapons, Barehanded, and the combat calculations they share with enemies. Existing quests, skill effects, combat commands and party composition remain in place.

## Design goal

A player switching from Sword to Dual Blades should feel the change in turn frequency immediately. Investing in DEX should improve Dual Blades damage without widening that speed gap every level. Hammer should let Clest trade damage for durability, and the spears that grow with TEN (Lily Spear, Sprite-Glass Spear) should let her trade damage for resistance and a larger SP pool.

**The starter table is authoritative.** The budget formula guides item design. Never use it to recalculate a locked starter at runtime. In particular, the final Hammer accuracy and Spear attack adjustments leave their coefficients intact.

## 1. Starter data

Clest starts with 10 in each attribute. ATK, SPD and ACC below are final values with the named weapon and no other gear or effects. The SPD column uses the new units. ΔSPD is the weapon modifier relative to Clest’s fixed base of 70. A dash means the attribute does not contribute.

| Weapon | ATK | SPD | ΔSPD | ACC | BRU | DEX | VIT | TEN | Flat ATK |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sword | 22 | 70 | 0 | 103 | 1.20 | — | — | — | 10 |
| Greatsword | 32 | 40 | −30 | 94 | 1.40 | — | — | — | 18 |
| Axe | 31 | 60 | −10 | 88 | 1.40 | — | — | — | 17 |
| Hammer | 38 | 20 | −50 | 89 | 1.35 | — | 0.69 | — | 17.6 |
| Spear | 23 | 80 | +10 | 105 | 1.05 | 1.10 | — | — | 1.5 |
| Dual Blades | 20 | 100 | +30 | 95 | 1.10 | 1.15 | — | — | −2.5 |
| Bow | 29 | 60 | −10 | 82 | — | 1.50 | — | — | 14 |
| Barehanded | 10 | 90 | +20 | 100 | 1.00 | — | — | — | 0 |

The displayed coefficients already include attribute efficiency. Apply it once. Both expressions below produce the same unmodified ATK. Choose one representation.

```python
atk = flat_atk + sum(attrs[k] * coeff[k] for k in coeff)
atk = starting_atk + sum((attrs[k] - 10) * coeff[k] for k in coeff)
```

The second form directly preserves starting ATK. In the first form, negative offsets are intentional. Keep fractional ATK through the damage calculation and floor only at the existing final damage step. Guard against floating-point drift at exact integer boundaries.

## 2. Attribute progression

| Attribute | ATK efficiency | Other natural contributions |
|---|---:|---|
| BRU | 100% | None in this change |
| DEX | 100% | None in this change |
| VIT | 60% | Max HP = 50 + 5 × VIT, DEF = 0.2 × VIT |
| TEN | 60% | Max SP = 50 + 5 × TEN, RES = 0.5 × TEN percentage points |

Keep the existing three attribute points per Pine level. The 60% factor affects only the weapon ATK contribution. It does not reduce the attribute itself, defenses, resource pools or existing skill formulas.

Clest’s unmodified EVA stays at 10, preserving her starting value. SPD, ACC, EVA, critical chance and critical damage gain nothing directly from attributes. Equipment, passives, buffs and debuffs may still modify them. Keep each enemy species’ SPD, ACC and EVA independent of level. Preserve its other progression.

## 3. Weapon authoring budget

Each supported attribute starts at 1.00 before efficiency. Adding a supported roll costs no bonus points. Only the extra coefficient above that base draws from the shared pool. Unsupported attributes contribute zero. This lets hybrid builds split investment without also splitting the entire base coefficient.

| Rarity | Ceiling before efficiency | Maximum shared bonus |
|---|---:|---:|
| Common | 1.50 | 0.50 |
| Uncommon | 1.75 | 0.75 |
| Rare | 2.00 | 1.00 |
| Epic | 2.40 | 1.40 |
| Legendary | 3.00 | 2.00 |

Use the weapon’s neutral-loadout SPD and ACC, excluding external effects. Rarity sets the cap. It does not automatically grant the entire bonus.

```python
bonus_budget = min(rarity_ceiling - 1,
                   0.25 - 0.003 * (spd - 70) - 0.01 * (acc - 100))
coefficient = (1 + allocated_bonus) * efficiency
```

For new items, compare the sum of allocated bonuses **before efficiency** with the budget. The ceiling applies to 1 plus the shared bonus, never the sum of final coefficients. Use the stated exchange rates as starting values. Retain existing placeholder values where unspecified. Flag negative budgets for author review. No new minimum or automatic rounding rule is assumed.

**Hammer example.** At SPD 20 and ACC 89, the raw bonus is 0.51, capped at 0.50. Allocate 0.35 to BRU and 0.15 to VIT. The resulting coefficients are 1.35 and 1.15 × 0.60 = 0.69.

**Dual Blades example.** At SPD 100 and ACC 95 the estimate is 0.21. The approved bonuses total 0.25. Preserve this hand-tuned value. Surface differences like this in authoring checks without silently rewriting item data.

## 4. Accuracy

Use separate base hit calculations by attacker. Apply existing combat modifiers through the current hooks and keep displayed odds consistent with resolution.

| Attacker | Base hit probability |
|---|---|
| Clest | clamp(ACC − target EVA, 50, 100) / 100 |
| Enemy | ACC / (ACC + target EVA), retaining the existing zero-accuracy guard |

ACC may exceed 100. Subtract evasion before clamping. Against EVA 7, Sword hits at 96%, Hammer at 82% and Spear at 98%. An enemy with 80 ACC against Clest’s 10 EVA retains an 88.89% base chance. Leave other actors’ existing hit rules intact.

## 5. Speed precision and turn economy

Set `SPEED_SCALE = 10`. The unit conversion alone must preserve who acts, when bonuses occur and how escape odds behave. The starter adjustments in section 1 are a separate balance change.

| Quantity | Previous units | New units |
|---|---:|---:|
| Neutral Clest SPD | 7 | 70 |
| Clest threshold | 8 | 80 |
| Default enemy threshold | 10 | 100 |
| Example flat speed buff | +2 | +20 |

At round end compare Clest with the fastest living enemy. Pine uses SPD for ordinary turn order and remains outside the bonus contest.

1. A tie adds no progress. Otherwise add the absolute gap to the faster side alone.
2. Preserve both sides’ unspent progress. Enemies share one counter even when the fastest enemy changes.
3. When eligible and no bonus is pending, subtract one threshold and queue the winner’s bonus for the next round. Carry excess forward. Keep the current limit of one bonus per round.

For example, Dual Blades at 100 against a lone enemy at 60 earn 40 progress per round. Starting from zero, Clest earns a bonus at the end of round two and takes it in round three. A counter starting at 65 would retain 25 after one such gain.

Scale all flat SPD values, gaps, counters and thresholds once, including Pine, species overrides, gear, skills and temporary effects. Leave percentages, durations and action counts unchanged. For formulas using speed as a probability input, divide the new gap by 10 or rescale the rate equivalently. Preserve any disabled threshold sentinel.

## 6. Integration and compatibility

| Area | Implementation responsibility |
|---|---|
| `items/weapons/` | Keep item data in its class module. Centralize coefficient conversion and fixed base stats. Retain per-item overrides and existing nonstarter identities. |
| `combat.py` | Update derived stats, attacker-specific accuracy, speed constants, counter logic and escape math. Preserve modifier hooks. |
| `testcontent/squads.py`, `testcontent/turnflow.py` | Verify enemy selection, counter ownership and bonus timing in the active battle loop. |
| `testcontent/battleview.py`, status and shop previews | Display effective stats and counter progress from the same calculations used in combat. |
| `saving.py` | Recompute derived stats from allocated points and equipment. If legacy saves persist absolute speed values, migrate them once using a version marker. Preserve allocations and item ownership. |
| `bots/` | Keep historical reports and checkpoints intact. Identify old-unit fixtures and experimental overrides before comparisons with live gameplay. |

Keep the existing modifier pipeline. New weapon definitions should require data changes only. Do not add weapon-name branches to combat or UI code.

## 7. Acceptance checks

| Check | Expected result |
|---|---|
| Equip each starter at 10/10/10/10 | All eight rows match section 1, including Hammer ACC 89 and Spear ATK 23. |
| Add 20 BRU and 10 VIT to Hammer | 71.90 ATK, 150 HP, 4 DEF. |
| Add 30 TEN to Lily Spear | 43.50 ATK, 250 SP, 20% RES. |
| Add 10 BRU and 20 DEX to Spear | 55.50 ATK, 80 SPD, 105 ACC, 10 EVA. |
| Change attributes with gear and effects held fixed | No natural change to SPD, ACC, EVA or critical stats. |
| Compare the same enemy species at different levels | Identical unmodified SPD, ACC and EVA. |
| Test ties, changing leaders and nonzero carryover | Only the faster side gains progress. The enemy pool survives a leader change. Pine never earns a bonus. |
| Compare equivalent old and new speed units | Identical action order, bonus timing and escape probability before starter retuning. |
| Load an older save and reload after saving | No repeated speed conversion or loss of allocated points. |

### Evidence and limits

The hybrid study raised the +30 split Spear’s Flower Overgrowth win rate from 22% to 48%. The VIT study reduced +30 pure-VIT Hammer sustained damage from 57.14 to 45.76 per round. The TEN study reduced +30 pure-TEN Staff sustained damage from 53.80 to 39.70. Each comparison used 100 paired seeds with Pine waiting.

Those studies used **Hammer ACC 92 and Spear starting ATK 24**. The approved changes to 89 and 23 have not been validated together. Historical results describe the earlier configurations. Future validation should include faster enemies, level-appropriate encounters and skill use, especially for TEN’s extra SP.

**Deferred.** Threshold-reducing equipment, multiple bonus actions, legendary effects, companion slots, generalized party rendering and Keeper combat expansion are outside this change. Rarity ceilings are included now.

## Daggers and staves removed (2026-12-26)

Every dagger is now a pair of Dual Blades and every staff a Spear. Greatsword covers heavy strikes, Sword offers a balanced option, and Dual Blades favor speed. Skills that worked with a dagger work with Dual Blades, and those of the staff with a Spear, except its heavy ones (Bash, Fury, Shatter). The studies above were run while both classes still existed.
