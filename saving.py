"""
saving.py - saves and loads a game. Two files per slot in saves/ next to the game:

    run.json        the run's config: the seed, and every area built so far:
                    its shape (the blob's holes), exits, and each patch as
                    generated (kind, seed, starting resources, enemies)
    progress.json   everything else: where you are, which patches you've seen,
                    how explored each is, what's left on it, the bag and gear,
                    money, time, both fighters, quests and their talks, the
                    Lotus, camps, buffs, the random generator...

    saving.save(game)       write both (atomically: a crash can't leave half a
                            file); the game calls it after every action
    saving.exists()         is there a save to continue?
    saving.load()           -> a Game, ready to play
    saving.erase()          delete the save (new game)

How a Game is saved: its plain attributes (numbers, text, lists, dicts, sets,
tuples) go in automatically, so a new attribute is saved without touching
this file. What can't be plain data is handled by hand: the world, the bag,
the two fighters, the quests (their steps and mods are code, so only their
state is saved and the game's own definitions are loaded back), the mods,
the random generator and the clock.
"""

import json
import os
import sys
import tempfile

import tui

VERSION = 1
HERE = os.path.dirname(os.path.abspath(__file__))
# Built as an .exe (PyInstaller), saves live next to the exe, not in the
# temporary folder the program unpacks to.
_BASE = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else HERE
DIR = os.path.join(_BASE, "saves")
SLOTS = (1, 2, 3)


def slot_paths(slot):
    """Keep the original filenames for existing runs and external tools."""
    if slot not in SLOTS:
        raise ValueError("Invalid save slot")
    suffix = "" if slot == 1 else f"_{slot}"
    return (os.path.join(DIR, f"run{suffix}.json"),
            os.path.join(DIR, f"progress{suffix}.json"))


def select_slot(slot):
    global RUN, PROGRESS
    RUN, PROGRESS = slot_paths(slot)


select_slot(1)

# Game attributes that need hand-written saving (see save / load)
SPECIAL = {"world", "bag", "quests", "mods", "clest", "pine", "rng", "clock"}


# ---------------------------------------------------------------- plain data

def enc(v):
    """Python -> JSON-safe. Tuples, sets and dicts with non-text keys are
    tagged so they come back as what they were."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, tuple):
        return {"__t": [enc(i) for i in v]}
    if isinstance(v, (set, frozenset)):
        return {"__s": [enc(i) for i in sorted(v, key=repr)]}
    if isinstance(v, list):
        return [enc(i) for i in v]
    if isinstance(v, dict):
        if all(isinstance(k, str) and not k.startswith("__") for k in v):
            return {k: enc(i) for k, i in v.items()}
        return {"__d": [[enc(k), enc(i)] for k, i in v.items()]}
    raise TypeError(f"can't save a {type(v).__name__}")


def dec(v):
    if isinstance(v, list):
        return [dec(i) for i in v]
    if isinstance(v, dict):
        if "__t" in v:
            return tuple(dec(i) for i in v["__t"])
        if "__s" in v:
            return {dec(i) for i in v["__s"]}
        if "__d" in v:
            return {dec(k): dec(i) for k, i in v["__d"]}
        return {k: dec(i) for k, i in v.items()}
    return v


def _plain(obj, skip=()):
    """The attributes of obj that are plain data. Returns (saved, skipped
    names): anything unsaveable is named, never silently lost."""
    saved, skipped = {}, []
    for k, v in vars(obj).items():
        if k in skip or k.startswith("_"):
            continue
        try:
            saved[k] = enc(v)
        except TypeError:
            skipped.append(k)
    return saved, skipped


# ---------------------------------------------------------------- talks

def _speakers():
    import story
    return {(s.name, s.side): s for s in vars(story).values()
            if isinstance(s, tui.Speaker)}


def _enc_convo(convo):
    return {"heard": convo.heard,
            "lines": [[sp.name, sp.side, text] for sp, text in convo.lines]}


def _dec_convo(data, convo=None):
    import story
    known = _speakers()
    lines = []
    for name, side, text in data["lines"]:
        sp = known.get((name, side)) or (
            tui.NARRATOR if name is None else tui.Speaker(name, side))
        lines.append((sp, story.OLD_LINES.get(text, text)))
    convo = convo or tui.Conversation([])
    convo.lines = lines
    convo.heard = data["heard"]
    return convo


def _enc_quests(log):
    out = {"quests": {}, "talks": []}
    for qid, q in log.quests.items():
        out["quests"][qid] = {
            "state": q.state, "step": q.step,
            "mods_on": [m.name for m in log._all_mods(q) if m.on],
            "convo": _enc_convo(q.convo)}
    owner = {id(q.convo): qid for qid, q in log.quests.items()}
    for title, convo in log.talks:
        out["talks"].append({"title": title, "quest": owner.get(id(convo)),
                             "convo": _enc_convo(convo)})
    return out


def _dec_quests(game, data):
    import quests
    import story
    log = quests.QuestLog(story.QUESTS)
    for qid, s in data["quests"].items():
        q = log.quests.get(qid)
        if q is None:                       # a quest that no longer exists
            continue
        q.state, q.step = s["state"], s["step"]
        if s["state"] != "locked":          # (else nothing is said yet: as the game has it now)
            _dec_convo(s["convo"], q.convo)
        if q.state == "active":
            q.game = game
        # only mods that can be on right now: the quest's own and the
        # current step's. (Steps may share a mod name, e.g. two steps with
        # "lotus locked"; matching by name alone would also switch on the
        # mods of steps already passed, and nothing would ever end them.)
        live = list(q.mods)
        if q.state == "active" and q.current:
            live += q.current.mods
        for m in live:
            if m.name in s["mods_on"]:
                log._mods_on(game, q, [m])
    for t in data["talks"]:
        q = log.quests.get(t["quest"]) if t["quest"] else None
        convo = q.convo if q else _dec_convo(t["convo"])
        log.talks.append((t["title"], convo))
    return log


# ---------------------------------------------------------------- fighters

def _enc_fighter(f):
    saved, _ = _plain(f, skip={"game", "name", "role"})
    saved["_speed_version"] = 1
    return saved


def _dec_fighter(f, data):
    from combat import SPEED_SCALE
    for k, v in data.items():
        if k == "_speed_version":
            continue
        if not data.get("_speed_version") and k in ("spd", "speed_threshold") and v is not None:
            v *= SPEED_SCALE
        if hasattr(f, "attrs") and k in ("evasion", "accuracy_rating", "skill_points", "spd", "atk", "defense", "resistance"):
            continue  # legacy stored values; Clest derives these now
        setattr(f, k, dec(v))
    # Old saves used every learned spell in battle, so preserve that order
    # within the new slot limit. An explicitly empty loadout stays empty.
    if f.role == "Keeper" and "spell_loadout" not in data:
        f.spell_loadout = list(f.spells)
        f.spell_loadout = f.equipped_spells()


# ---------------------------------------------------------------- save

def save(game):
    """Write run.json and progress.json. Returns the names of any game
    attributes that couldn't be saved (should always be empty)."""
    plain, skipped = _plain(game, skip=SPECIAL)
    run = {"version": VERSION, "world": game.world.config()}
    progress = {
        "version": VERSION,
        "world": game.world.progress(),
        "game": plain,
        "steel_knife_reward": True,
        "bag": {"items": game.bag.items, "ever": sorted(game.bag.ever),
                "capacity": game.bag.capacity},
        "clest": _enc_fighter(game.clest),
        "pine": _enc_fighter(game.pine),
        "quests": _enc_quests(game.quests),
        "rng": enc(game.rng.getstate()),
        "clock": game.clock.now(),
    }
    os.makedirs(DIR, exist_ok=True)
    _write(RUN, run)
    _write(PROGRESS, progress)
    return skipped


def _write(path, data):
    fd, tmp = tempfile.mkstemp(dir=DIR, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            # dumps() takes json's fast C path; dump() to a file never does
            f.write(json.dumps(data, indent=1))
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


# ---------------------------------------------------------------- load

def exists():
    return os.path.exists(RUN) and os.path.exists(PROGRESS)


def load_audio():
    try:
        with open(os.path.join(DIR, "audio.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: data[key] for key in ("music", "sfx", "ambience")
            if isinstance(data.get(key), (int, float)) and 0 <= data[key] <= 1}


def save_audio(levels):
    os.makedirs(DIR, exist_ok=True)
    _write(os.path.join(DIR, "audio.json"), levels)


def load_rtb():
    """RTB loadouts are independent of campaign slots."""
    try:
        with open(os.path.join(DIR, "rtb.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_rtb(settings):
    os.makedirs(DIR, exist_ok=True)
    _write(os.path.join(DIR, "rtb.json"), settings)


def load_demo():
    """What was picked in the window's main menu, whatever the slot."""
    try:
        with open(os.path.join(DIR, "demo.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_demo(**picked):
    os.makedirs(DIR, exist_ok=True)
    _write(os.path.join(DIR, "demo.json"), {**load_demo(), **picked})


def renamed_weapons(prog):
    """Daggers became Dual Blades and staves became Spears (2026-12-26): an
    old save's names for them, in place. Enchanted copies keep their enchants;
    one whose new name is taken gets a number, like any other copy."""
    from items.weapons import RENAMED
    enchanted = prog["game"].get("enchanted", {})
    names = dict(RENAMED)                       # old name -> new one
    taken = set(enchanted) - {n for n in enchanted if enchanted[n]["base"] in RENAMED}
    for old, data in enchanted.items():
        if data["base"] in RENAMED:
            label = f"{RENAMED[data['base']]} +{sum(map(bool, data['slots']))}"
            new, copy = label, 1
            while new in taken:
                copy += 1
                new = f"{label} ({copy})"
            taken.add(new)
            names[old] = new

    def swap(v):
        if isinstance(v, str):
            return names.get(v, v)
        if isinstance(v, list):
            return [swap(i) for i in v]
        if isinstance(v, dict):
            out = {}
            for k, i in v.items():
                k, i = names.get(k, k), swap(i)
                both = k in out and isinstance(i, int) and isinstance(out[k], int)
                out[k] = out[k] + i if both else i      # (a Dagger and Dual Blades in one bag)
            return out
        return v
    prog["game"], prog["bag"] = swap(prog["game"]), swap(prog["bag"])


def erase():
    for p in (RUN, PROGRESS):
        if os.path.exists(p):
            os.remove(p)


def _place_in_city(game, old_map):
    """Stand on a real patch of the city: saves from before the cities were
    spread out hold a spot on the old map."""
    from testcontent import old_cities, world
    spec = world.city_spec(game.city)
    world.use_city(game.city)
    pos = getattr(game, "city_pos", None)
    if pos is not None and old_map:
        pos = old_cities.move(game.city, pos, spec)
    x, y = pos or spec["gate"]
    kinds = spec["kinds"]
    if not (0 <= y < len(kinds) and 0 <= x < len(kinds[y]) and kinds[y][x]):
        x, y = spec["gate"]
    game.city_pos = x, y
    game.city_layout = old_cities.CITY_LAYOUT


def load():
    """A Game with the saved run and progress. Raises if the files are
    missing or from another version."""
    import game as g
    with open(RUN, encoding="utf-8") as f:
        run = json.load(f)
    with open(PROGRESS, encoding="utf-8") as f:
        prog = json.load(f)
    if run.get("version") != VERSION or prog.get("version") != VERSION:
        raise ValueError("this save is from another version of the game")
    renamed_weapons(prog)

    migration = None
    if "Saltwind Coast" in g.RULES:
        from testcontent import world as expansion
        migration = expansion.prepare_saved_world(run["world"], prog["world"], g.RULES)
    world = g.worldmap.World.restore(
        g.RULES, g.PATCH_COLORS, run["world"], prog["world"],
        populate=g.populate)
    game = g.Game(world=world)
    for k, v in prog["game"].items():
        setattr(game, k, dec(v))
    import enchanting
    game.bag.items = dict(prog["bag"]["items"])
    # never smaller than today's default, so old saves get the bigger bag
    game.bag.capacity = max(prog["bag"].get("capacity", game.bag.DEFAULT_CAPACITY),
                            game.bag.DEFAULT_CAPACITY)
    game.bag.ever = set(prog["bag"]["ever"]) | set(game.bag.items)
    enchanting.restore(game)  # migrate old gear names after restoring the bag
    if not prog.get("steel_knife_reward"):
        old = "Bandit's Knife"
        if old in game.bag.items:
            game.bag.items[g.story.KNIFE] = game.bag.items.pop(old)
            game.bag.ever.discard(old)
            game.bag.ever.add(g.story.KNIFE)
    # Chain Boots were retired. Preserve their original purchase value
    # rather than silently losing the player's money in an old save.
    retired = game.bag.items.pop("Chain Boots", 0)
    game.bag.ever.discard("Chain Boots")
    for gear in game.equipment.values():
        for slot, item in list(gear.items()):
            if item == "Chain Boots":
                del gear[slot]
                retired += 1
    game.copper += 35 * retired
    game.discover_recipes(notify=False)
    _dec_fighter(game.clest, prog["clest"])
    _dec_fighter(game.pine, prog["pine"])
    # Older Active Web screens dropped learned rune skills but kept their ranks.
    ranks = getattr(game, "fat", {}).get("runes", {})
    if ranks:
        from testcontent.fatten import RUNE_SKILLS
        game.clest.active_skills.update(k for k in RUNE_SKILLS if ranks.get(k, 0) > 0)
    game.rng.setstate(dec(prog["rng"]))
    game.quests = _dec_quests(game, prog["quests"])
    if "hp" in getattr(game, "mire", {}):
        from quests import mire
        game.mire["hp"] = min(game.mire["hp"], mire.HP)
    if game.bag.count(g.story.KNIFE) and game.quests["steel"].state == "done":
        g.story.steel_finish(game)
    if game.quests["steel"].state == "done" and "mire" not in prog["quests"]["quests"]:
        game.quests.start("mire", game)
    game.clock.set(prog["clock"])
    game.clock.paused = True
    game.resting = False  # actions do not resume mid-wait after a reload
    if "last_city" not in prog["game"] and game.city:
        game.last_city = game.city
        game.last_city_exit = game.spot
    # Older saves stored only a set of camp locations, with no lifetime.
    if isinstance(game.camps, set):
        game.camps = {spot: game.clock.now() + g.CAMP_LIFE for spot in game.camps}
    if game.city:
        _place_in_city(game, old_map="city_layout" not in prog["game"])
    game.expire_camps()
    game.reveal_bet_pond()
    # The original pearl quest incorrectly paid cash instead of crediting
    # the outstanding loan. Convert only its recorded sales, once.
    if "trader_repayment_version" not in prog["game"]:
        q = game.quests["silver_worth"]
        baseline = getattr(game, "pearl_sales_start", game.trader_material_sales)
        credit = min(game.trader_debt, max(0, game.trader_material_sales - baseline))
        if credit and q.state in ("active", "done"):
            game.copper = max(0, game.copper - credit)
            game.debts["Merchandise Trader"] = game.trader_debt - credit
            if q.state == "done" and game.trader_debt == 0:
                # Replace the old cash-sale ending and let the normal
                # quest completion play the corrected trader dialogue.
                if [line for _, line in q.convo.lines[-2:]] == ["That's a whole silver!", "Finally."]:
                    del q.convo.lines[-2:]
                q.convo.heard = min(q.convo.heard, len(q.convo.lines))
                q.convo.add(g.story.PEARL_TRADE)
                game.pearl_trade_greeted = True
                q.state, q.step, q.game = "active", 1, game
    if migration is not None:
        expansion.finish_saved_world(game, migration)
    game.ensure_lush_layout()
    if "Saltwind Coast" in g.RULES:      # test build: renamed enemies
        from testcontent import world as expansion
        expansion.rename_enemies(game)
    from items import edits
    from testcontent.world import TUTORIAL_AREA, TUTORIAL_RESOURCES
    edits.refresh_world(game.world, lambda area, item: area != TUTORIAL_AREA
                        or item in TUTORIAL_RESOURCES)
    game.clest.refresh()
    # Older builds could persist a fallen Keeper without ending the fight.
    # Treat any fallen party member as an unresolved defeat on resume.
    if not game.clest.alive or not game.pine.alive:
        game.recover_defeat()
    return game
