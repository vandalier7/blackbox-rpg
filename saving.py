"""
saving.py - saves and loads a game. Two files in saves/ next to the game:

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
import tempfile

import tui

VERSION = 1
HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "saves")
RUN = os.path.join(DIR, "run.json")
PROGRESS = os.path.join(DIR, "progress.json")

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
    known = _speakers()
    lines = []
    for name, side, text in data["lines"]:
        sp = known.get((name, side)) or (
            tui.NARRATOR if name is None else tui.Speaker(name, side))
        lines.append((sp, text))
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
        _dec_convo(s["convo"], q.convo)
        if q.state == "active":
            q.game = game
        for m in log._all_mods(q):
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
    return saved


def _dec_fighter(f, data):
    for k, v in data.items():
        setattr(f, k, dec(v))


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
        "bag": {"items": game.bag.items, "ever": sorted(game.bag.ever)},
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
            json.dump(data, f, indent=1)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


# ---------------------------------------------------------------- load

def exists():
    return os.path.exists(RUN) and os.path.exists(PROGRESS)


def erase():
    for p in (RUN, PROGRESS):
        if os.path.exists(p):
            os.remove(p)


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

    world = g.worldmap.World.restore(
        g.RULES, g.PATCH_COLORS, run["world"], prog["world"],
        populate=g.populate)
    game = g.Game(world=world)
    for k, v in prog["game"].items():
        setattr(game, k, dec(v))
    game.bag.items = dict(prog["bag"]["items"])
    game.bag.ever = set(prog["bag"]["ever"])
    _dec_fighter(game.clest, prog["clest"])
    _dec_fighter(game.pine, prog["pine"])
    game.rng.setstate(dec(prog["rng"]))
    game.quests = _dec_quests(game, prog["quests"])
    game.clock.set(prog["clock"])
    game.clock.paused = True
    return game
