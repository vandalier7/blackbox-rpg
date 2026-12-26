"""What the item editor (item_editor.py) saved, laid over the catalogs.

The editor never rewrites the .py catalogs. It keeps its changes in
item_edits.json beside this file, and the game applies them last, after
testcontent and the balance pass. Deleting an entry there brings the
original back.

    {"materials": {
        "Kelp": {"desc": "...", "sell": 4},              only what changed
        "Moon Moss": {"new": true, "rarity": "Rare", "desc": "...",
                      "art": "leaf_01a", "sell": null,
                      "regrow": [24, 72],                game hours: shortest, longest
                      "found": {"glade": [1, 4]},        patch kind: least, most
                      "drops": {"Glade Wisp": [0.2, 1]}}}}    chance, most

sell or regrow null: the usual for the rarity. regrow [0, 0]: never grows
back. "gone": true is a made
material that was deleted while a save still had it: the game still knows it,
but nothing gives it any more.
"""
import copy
import json
import os
import random

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "item_edits.json")
FIELDS = ("rarity", "desc", "art", "sell", "regrow", "found", "drops")
RARITIES = ("Trash", "Common", "Uncommon", "Rare", "Epic", "Legendary")

_tables = {}                 # the game's tables, once apply() has run
_originals = {}              # material -> its record before any edit
_edits = {}                  # material -> its entry in the file
problem = ""                 # why the file couldn't be read, if it couldn't


# ---------------------------------------------------------------- the file
def _read():
    global problem
    problem = ""
    try:
        with open(PATH, encoding="utf-8") as f:
            data = json.load(f)
        return {name: _clean(entry) for name, entry in data.get("materials", {}).items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError, AttributeError) as e:
        problem = f"{os.path.basename(PATH)} can't be read: {e}"
        return {}


def _clean(entry):
    """An entry as the game needs it, whatever a hand edit left in it."""
    out = {k: entry[k] for k in ("new", "gone", *FIELDS) if k in entry}
    if out.get("rarity", "Common") not in RARITIES:
        raise ValueError(f"unknown rarity {out['rarity']!r}")
    if out.get("sell") is not None:
        out["sell"] = max(0, int(out["sell"]))
    if out.get("regrow") is not None:
        lo, hi = (max(0, int(n)) for n in out["regrow"])
        out["regrow"] = (min(lo, hi), max(lo, hi))
    if "found" in out:
        out["found"] = {kind: (max(0, int(lo)), max(0, int(lo), int(hi)))
                        for kind, (lo, hi) in out["found"].items()}
    if "drops" in out:
        out["drops"] = {enemy: (min(1.0, max(0.0, float(chance))), max(1, int(most)))
                        for enemy, (chance, most) in out["drops"].items()}
    return out


def _write():
    if problem:
        raise OSError(problem)          # never write over a file we couldn't read
    text = json.dumps({"materials": dict(sorted(_edits.items()))}, indent=1, ensure_ascii=False)
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        f.write(text + "\n")
    os.replace(PATH + ".tmp", PATH)


# ---------------------------------------------------------------- the game's tables
def apply(ns):
    """ns: game.py's globals(). Runs once, after everything else is merged."""
    import city
    import combat
    import icons
    import rules
    _tables.update(items=ns["ITEMS"], patches=ns["PATCH_CONTENT"],
                   enemies=combat.ENEMIES, sell=city.SELL_ITEM, art=icons.ITEM_ART,
                   regrow=rules.REGROW_ITEMS)
    _originals.clear()
    _originals.update({name: _live(name) for name, data in ns["ITEMS"].items()
                       if data[0] == "Material"})
    _edits.clear()
    _edits.update(_read())
    for name in list(_edits):
        _show(name)


def _live(name):
    """A material's record as the game's tables have it now."""
    _, rarity, desc = _tables["items"][name]
    return {"rarity": rarity, "desc": desc, "art": _tables["art"].get(name),
            "sell": _tables["sell"].get(name), "regrow": _tables["regrow"].get(name),
            "found": {kind: tuple(data["resources"][name])
                      for kind, data in _tables["patches"].items()
                      if name in data.get("resources", {})},
            "drops": {enemy: tuple(data["drops"][name])
                      for enemy, data in _tables["enemies"].items()
                      if name in data.get("drops", {})}}


def blank():
    return {"rarity": "Common", "desc": "", "art": None, "sell": None,
            "regrow": None,
            "found": {}, "drops": {}}


def record(name):
    """A material with its edits: a copy to change and give to save()."""
    out = copy.deepcopy(_originals.get(name) or blank())
    entry = _edits.get(name, {})
    out.update(copy.deepcopy({k: entry[k] for k in FIELDS if k in entry}))
    return out


def _show(name):
    """Put a material's record into the game's tables."""
    entry = _edits.get(name, {})
    if name not in _originals and not entry:
        _tables["items"].pop(name, None)
        rec = blank()
    elif name not in _originals and not entry.get("new"):
        return                          # an edit of something the game no longer has
    else:
        rec = record(name)
        if entry.get("gone"):
            rec["found"], rec["drops"] = {}, {}
        _tables["items"][name] = ("Material", rec["rarity"], rec["desc"])
    for table, value in ((_tables["sell"], rec["sell"]), (_tables["art"], rec["art"]),
                         (_tables["regrow"], rec["regrow"])):
        if value is None:
            table.pop(name, None)
        else:
            table[name] = value
    for owner, key, values in ((_tables["patches"], "resources", rec["found"]),
                               (_tables["enemies"], "drops", rec["drops"])):
        for who, data in owner.items():
            if who in values:
                data.setdefault(key, {})[name] = values[who]
            else:
                data.get(key, {}).pop(name, None)


# ---------------------------------------------------------------- for the editor
def names():
    return [name for name in {**_originals, **_edits}
            if not _edits.get(name, {}).get("gone")
            and (name in _originals or _edits[name].get("new"))]


def is_new(name):
    return name not in _originals


def changed(name):
    """"new", "edited" or ""."""
    return "" if name not in _edits else "new" if is_new(name) else "edited"


def save(records):
    """Store {name: record} and show them in the running game's tables."""
    before = dict(_edits)
    for name, rec in records.items():
        if name in _originals:
            entry = {k: rec[k] for k in FIELDS if rec[k] != _originals[name][k]}
        else:
            entry = {"new": True, **{k: rec[k] for k in FIELDS}}
        if entry:
            _edits[name] = copy.deepcopy(entry)
        else:
            _edits.pop(name, None)
    _store(before, records)


def revert(names_):
    """Bring back the originals of materials the game came with."""
    before = dict(_edits)
    for name in names_:
        if name in _originals:
            _edits.pop(name, None)
    _store(before, names_)


def delete(name, keep=False):
    """Remove a made material. keep: a save still has some of it."""
    if name in _originals:
        raise ValueError(f"{name} is part of the game")
    before = dict(_edits)
    if keep:
        _edits[name] = {**_edits[name], "gone": True}
    else:
        _edits.pop(name, None)
    _store(before, [name])


def _store(before, touched):
    try:
        _write()
    except OSError:
        _edits.clear()
        _edits.update(before)
        raise
    for name in touched:
        _show(name)


# ---------------------------------------------------------------- worlds already made
def refresh_world(world, allowed=lambda area, item: True):
    """A saved world keeps the resources its patches got when they were made.
    Give them what the editor changed since: new places, removed ones, and
    amounts outside the new range. The same save always gets the same rolls,
    and patches the edits don't mention are left alone."""
    edited = [name for name, entry in _edits.items()
              if ("found" in entry or entry.get("gone")) and name in _tables["items"]]
    if not edited:
        return
    for area in world.areas.values():
        for row in area.grid:
            for patch in row:
                ranges = _tables["patches"].get(patch.kind, {}).get("resources", {})
                for name in edited:
                    _refresh_patch(patch, name, ranges.get(name) if allowed(area.name, name) else None)


def _refresh_patch(patch, name, range_):
    if range_ is None:
        patch.resources.pop(name, None)
        patch.max_resources.pop(name, None)
        patch.known_resources.discard(name)
        return
    lo, hi = range_
    had = patch.max_resources.get(name, 0)
    if had and lo <= had <= hi:
        return
    most = random.Random(f"{patch.seed}:{name}:{lo}:{hi}").randint(lo, hi)
    if not most:
        patch.resources.pop(name, None)
        patch.max_resources.pop(name, None)
        return
    left = patch.resources.get(name, 0)
    patch.max_resources[name] = most
    patch.resources[name] = min(left, most) if had else most
