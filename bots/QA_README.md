# Completionist QA runner

`bots/launchers/_run_qa.bat` now launches `bots/completionist.py`. It starts a fresh, ordinary game and attempts to play it as a completionist, without debug skips, grants, stat boosts, free healing, or teleporting. The existing balance bots and fixture-based diagnostic runner remain separate.

Run commands from the RPG directory. Reports go to `bots/results/`.

- `bots/launchers/_run_qa.bat` — seed 1, up to 20,000 actions, two coverage passes.
- `bots/launchers/_run_qa.bat --seed 7 --seeds 3 --max-actions 100000 --passes 4` — deeper coverage of three generated worlds.
- `bots/launchers/_run_qa.bat --weapon Bow` — exercise a different starting build.
- `bots/launchers/_run_qa.bat diagnostic` — old fixture-based component sweeper (not the completionist campaign).

The completionist records actual successful directed travel links, fully explored patches, earned catalog items, purchases, item uses, recipe outputs, Lotus materials whose next consumption yields 0 XP, naturally completed quest steps, and actual encounter names. It attempts every fixed shop offer it observes and revisits rotating stocks on later passes. The JSON trace records the seed, action, state before/after, and exception traceback. The text report lists remaining coverage gaps and blocked objectives. Save/load checkpoints use temporary saves only; the normal and test save directories are never selected by the runner.

This is a state-aware headless game controller, not a raw keyboard fuzzer. It uses the actual wilderness travel action, battle turn rules and city shop callbacks, but shortcuts drawing, dialogues, keyboard selection and city cursor navigation (normal walking cost and gates still apply). Some specialized side-quest objectives have no controller yet; those are explicitly reported blocked. Random drops, rotating stock, quest gates, survival and finite action budgets can prevent complete coverage. The actual campaign has not been executed by the assistant; only Python syntax was checked, as requested.
