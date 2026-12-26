"""Quests and scenes made in the quest editor (quest_editor.py).

The editor keeps them in quest_edits.json beside this file and never touches
the .py files. The game reads it when it starts, last of all: apply().

quest_adds.json has quests that come with the game, in the same form. read()
puts them among the owner's own, once: from the first time the editor saves,
they are in quest_edits.json like any other ("added" says which came from
there), and what is changed or deleted in the editor stays that way.
A newer version of one only replaces a copy nobody has changed: "was" has the
fingerprints of the versions before it, {id: [fingerprint]}.

    {"people": {"Old Tam": {"art": "genericMan1", "color": "green"}},
     "scenes": {"s1": {"name", "place", "look", "patch", "cast", "things", "lines"}},     (window/planned.py)
     "quests": [{"id": "made_1", "title", "desc", "kind": "side" or "main",
                 "after": quest it comes after (main), or that has to be done first (side; null: the Looming Forest quest),
                 "area", "giver", "hint"          a side quest somebody gives out in the wilds
                 "city", "place", "giver"         or at a place in a city
                 "scene": what is said as it starts, or null,
                 "steps": [{"kind": one of STEPS, ..., "goal": null for the usual words,
                            "scene": what is said once it is done, "copper": 0, "items": {},
                            "plant": an item that is planted in the bloom of their Lotus then}]}]}

A quest that can't be built (an item that is gone, say) is left out and
named in `problems`; the rest of the game is as always.
"""
import hashlib
import json
import os
import tempfile

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quest_edits.json")
ADDS = "quest_adds.json"                     # beside it
problem = ""                                 # why the file couldn't be read, if it couldn't
problems = []                                # [(quest, what is wrong with it)]
built = {}                                   # quest id -> its entry, once the game has it


def empty():
    return {"people": {}, "scenes": {}, "quests": []}


def read(path=None):
    global problem
    problem = ""
    try:
        with open(path or PATH, encoding="utf-8") as f:
            data = json.load(f)
        if not (isinstance(data.get("people", {}), dict) and isinstance(data.get("scenes", {}), dict) and isinstance(data.get("quests", []), list)):
            raise ValueError("not what the quest editor writes")
        return with_adds({**empty(), **data}, path or PATH)
    except FileNotFoundError:
        return with_adds(empty(), path or PATH)
    except (OSError, ValueError, AttributeError) as e:
        problem = f"{os.path.basename(PATH)} can't be read: {e}"
        return empty()


def fingerprint(entry):
    return hashlib.sha1(json.dumps(entry, sort_keys=True).encode()).hexdigest()


def with_adds(data, path):
    """The owner's, and what came with the game since (never over anything of theirs)."""
    try:
        with open(os.path.join(os.path.dirname(path), ADDS), encoding="utf-8") as f:
            adds = json.load(f)
        quests = {q["id"]: q for q in adds["quests"]}
        more = [*quests, *adds["scenes"], *adds["people"]]
    except (OSError, ValueError, KeyError, TypeError):
        return data
    had = data.get("added", [])
    was = adds.get("was", {})

    def newest(id, entry, new):
        return new if new and fingerprint(entry) in was.get(id, ()) else entry
    data = {**data, "scenes": {id: newest(id, scene, adds["scenes"].get(id)) for id, scene in data["scenes"].items()},
            "quests": [newest(q.get("id"), q, quests.get(q.get("id"))) if isinstance(q, dict) else q for q in data["quests"]]}
    has = {*had, *data["scenes"], *data["people"], *(q.get("id") for q in data["quests"] if isinstance(q, dict))}
    new = [id for id in more if id not in has]
    if not new:
        return data
    return {**data, "added": [*had, *new],
            "people": {**data["people"], **{id: how for id, how in adds["people"].items() if id in new}},
            "scenes": {**data["scenes"], **{id: scene for id, scene in adds["scenes"].items() if id in new}},
            "quests": [*(q for id, q in quests.items() if id in new), *data["quests"]]}


def write(data, path=None):
    """All of it or nothing: a crash halfway leaves the old file."""
    path = path or PATH
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=1, ensure_ascii=False))
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


# ---------------------------------------------------------------- who talks
def speakers():
    """name -> Speaker, of everybody the game has a voice line of."""
    import story
    import tui
    return {s.name: s for s in reversed(list(vars(story).values())) if isinstance(s, tui.Speaker) and s.name}


def speaker(name, among=(), people=None):
    """As everywhere: Clest on the right, and Pine too once they talk to somebody else."""
    import story
    import tui
    if name == "Clest":
        return story.CLEST
    if name == "Pine":
        return story.PINE_R if any(who not in (None, "Clest", "Pine") for who in among) else story.PINE
    made = (people or {}).get(name)
    known = speakers().get(name)
    return known if known and not made else tui.Speaker(name, side="left", color=(made or {}).get("color", "red"))


def said(scene, people=None):
    """What a scene says, as a quest has it: narration is a plain string."""
    among = {line.get("who") for line in scene["lines"]}
    return [(speaker(line["who"], among, people), line.get("text", "")) if line.get("who") else line.get("text", "")
            for line in scene["lines"]]


def key(scene_id):
    """Its name among the acts (window/cutscene.py, ACTS)."""
    return f"made:{scene_id}"


# ---------------------------------------------------------------- the steps
def hunt(q, n, s):
    from . import side
    return side.HuntStep(f"{q['id']}#{n}", s["enemy"], s["n"], s["area"], s["area"])


def owned(s, words):
    """Have that many of it in the bag."""
    return words, lambda g: g.bag.count(s["item"]) >= s["n"], lambda g: f" ({min(g.bag.count(s['item']), s['n'])}/{s['n']})"


def gather(q, n, s):
    from . import side
    return counted(side.gather(s["item"], s["n"], ""), *owned(s, f"Get {s['n']} {s['item']}"))


def cook(q, n, s):
    from . import side
    return counted(side.cook(s["item"], s["n"], ""), *owned(s, f"Cook {s['n']} {s['item']} at a camp or a Lotus"))


def craft(q, n, s):
    from . import side
    return counted(side.craft(s["item"], s["n"], ""), *owned(s, f"Craft {s['n']} {s['item']} at a camp or a Lotus"))


def counted(step, words, check, count):
    step.goal, step.check = lambda g: words + count(g) + ".", check
    step.count = count                       # (goes after words of one's own too)
    return step


def reach(q, n, s):
    from . import side
    kind = s.get("patch")
    if kind:
        return side.reach(s["area"], kind, f"Go to a {kind} patch in {s['area']}.")

    def skip(g):
        if g.city or g.world.area.name != s["area"]:
            area = g.world.get(s["area"])
            g.go_to_patch(s["area"], *next(iter(area.cells())))
    return side.Step(f"Go to {s['area']}.", lambda g: side._in(g, s["area"]), skip=skip)


def star(q, n, s):
    from . import side
    return side.star_beaten(s["area"], s["enemy"], f"Defeat the \u2605 {s['enemy']} in {s['area']}.")


def visit(q, n, s):
    """A city, or a place in it; hands things over there."""
    import city
    from . import side
    place, items = s.get("place"), s.get("give") or {}
    mark = f"{q['id']}#{n}"

    def visits(g):
        return g.city_visits.get(place, 0)

    def begin(g):
        side.st(g)["kills"][mark] = visits(g)

    def check(g):
        return g.city == s["city"] and (not place or visits(g) > side.st(g)["kills"].get(mark, 0)) and \
            all(g.bag.count(item) >= n for item, n in items.items())

    def skip(g):
        if g.city != s["city"]:
            g.go_to_city(s["city"])
        for item, n in items.items():
            side._have(g, item, n)
        if place:
            g.city_visits[place] = side.st(g)["kills"].get(mark, 0) + 1

    def done(g):
        for item, n in items.items():
            g.bag.take(item, n)
    where = f"the {city.PLACES[place]['name']} in {s['city']}" if place else s["city"]
    words = f"Bring {listed(items)} to {where}." if items else f"Go to {where}."
    return side.Step(words, check, on_start=begin, on_done=done, skip=skip)


def listed(items):
    each = [f"{n} {item}" for item, n in items.items()]
    return " and ".join(filter(None, (", ".join(each[:-1]), each[-1])))


def back(q, n, s):
    """To whoever gave a side quest."""
    from . import side
    items = s.get("give") or {}
    words = f"Bring {listed(items)} to {q['giver']}." if items else f"Go back to {q['giver']}."
    if q.get("city"):
        return side.DeliverStep(q["id"], q["city"], q["place"], words, (), items, s.get("copper", 0), s.get("items"))
    return side.back_to_giver(q["id"], words, (), items, s.get("copper", 0), s.get("items"))


def home(q, n, s):
    """Through the door of their own Lotus."""
    from . import side
    from .skips import skip_to_own_lotus
    from .story import at_own_lotus

    def inside(g):                           # (GameScreen.wild_lotus says so)
        return bool(getattr(g, "_in_lotus", False)) and at_own_lotus(g)

    def came_in(g):                          # once per visit
        g._in_lotus = False

    def skip(g):
        skip_to_own_lotus(g)
        g._in_lotus = True
    return side.Step("Go inside your Wild Lotus.", inside, on_done=came_in, skip=skip)


def look(q, n, s):
    """At what is planted in the bloom."""
    import lotus
    from . import side

    def skip(g):
        if lotus.planted(g):
            lotus.planted(g)["seen"] = True
    return side.Step("Look at the seed in your Lotus (Hearth: Seed).", lambda g: bool((lotus.planted(g) or {}).get("seen")), skip=skip)


def talk(q, n, s):
    """Nothing to do: its scene comes right after the one before."""
    from . import side
    return side.Step("...", lambda g: True)


# kind -> (name in the editor, how it is built, what it needs)
STEPS = {
    "hunt": ("Hunt", hunt, ("enemy", "n", "area")),
    "gather": ("Gather", gather, ("item", "n")),
    "cook": ("Cook", cook, ("item", "n")),
    "craft": ("Craft", craft, ("item", "n")),
    "reach": ("Go to an area", reach, ("area",)),
    "star": ("Beat a miniboss", star, ("enemy", "area")),
    "visit": ("Go to a city", visit, ("city",)),
    "home": ("Enter your Lotus", home, ()),
    "look": ("Look at the seed", look, ()),
    "back": ("Return to the giver", back, ()),
    "talk": ("Just the scene", talk, ()),
}


def missing(q, tables=None):
    """What a quest still lacks before the game can have it: [words]."""
    out = []
    if not q.get("title"):
        out.append("It has no title.")
    if q["kind"] == "side":
        if not q.get("giver"):
            out.append("Nobody gives it.")
        if not (q.get("area") or q.get("city") and q.get("place")):
            out.append("Pick where it starts.")
    if not q["steps"]:
        out.append("It has no steps.")
    for n, s in enumerate(q["steps"], 1):
        name, _, needs = STEPS[s["kind"]]
        for need in needs:
            if not s.get(need):
                out.append(f"Step {n} ({name}) has no {dict(n='number').get(need, need)}.")
        if s["kind"] == "back" and q["kind"] != "side":
            out.append(f"Step {n}: a main quest has nobody to return to.")
        for what, table in (tables or {}).items():
            for name in ([s[what]] if s.get(what) else []) if what != "item" else [*filter(None, [s.get("item")]), *(s.get("give") or {}), *(s.get("items") or {}), *filter(None, [s.get("plant")])]:
                if name not in table:
                    out.append(f"Step {n}: the game has no {name}.")
        if s["kind"] in ("cook", "craft") and tables and s.get("item") and s["item"] not in tables[s["kind"]]:
            out.append(f"Step {n}: there is no recipe for {s['item']}.")
    return out


# ---------------------------------------------------------------- into the game
def build(q, data):
    """A Quest, out of its entry."""
    import tui
    from .engine import Quest

    def lines(id):
        return said(data["scenes"][id], data["people"]) if id in data["scenes"] else []
    steps = []
    for n, s in enumerate(q["steps"]):
        step = STEPS[s["kind"]][1](q, n, s)
        step.lines = lines(s.get("scene"))
        if s.get("goal"):
            count = getattr(step, "count", None)
            step.goal = (lambda g, words=s["goal"], count=count: words.rstrip(".") + count(g) + ".") if count else s["goal"]
        copper, items = s.get("copper", 0), dict(s.get("items") or {})
        if s["kind"] != "back" and (copper or items):         # (that one pays by itself)
            step.on_done = paid(step.on_done, copper, items)
            step.reward_copper, step.reward_items = copper, items
        if s.get("plant"):
            step.on_done = plants(step.on_done, s["plant"])
        steps.append(step)
    return Quest(q["id"], q["title"], tui.Conversation(lines(q.get("scene"))), desc=q.get("desc", ""), steps=steps)


def fit(quest):
    """A save from when it had more steps goes on with its last one, or it would never end."""
    paused = quest.paused

    def check(g):
        now = g.quests[quest.id]
        now.step = min(now.step, len(now.steps)-1)
        return bool(paused and paused(g))
    quest.paused = check


def paid(before, copper, items):
    def done(g):
        from . import side
        if before:
            before(g)
        side._reward(g, copper, items)
    return done


def plants(before, seed):
    """The bloom of their Lotus has it from then on (the Hearth's Seed)."""
    def done(g):
        import lotus
        if before:
            before(g)
        lotus.plant(g, seed)
    return done


def scenes_of(q, data):
    """What cutscenes.SCENES has for it: {which talk: (acting, name in the list, time of day)}."""
    talks = {0: q.get("scene"), **{n: s.get("scene") for n, s in enumerate(q["steps"], 1)}}
    return {n: (key(id), data["scenes"][id].get("name") or "Scene", data["scenes"][id].get("look", "day"))
            for n, id in talks.items() if id in data["scenes"] and data["scenes"][id]["lines"]}


def apply(ns):
    """ns: game.py's globals(). Called once, after everything else is there."""
    import cutscenes
    import icons
    import story
    from . import side
    data = read()
    problems[:] = [(None, problem)] if problem else []
    for name, how in data["people"].items():
        if how.get("art"):
            icons.PEOPLE_ART[name] = how["art"]
        setattr(story, f"MADE_{icons.slug(name).upper()}", speaker(name, (), data["people"]))
    tables = {"item": ns["ITEMS"], "enemy": __import__("combat").ENEMIES, "area": ns["RULES"], "city": ns["CITIES"],
              "cook": ns["RECIPES"], "craft": ns["CRAFT_RECIPES"]}
    for q in data["quests"]:
        try:
            lacks = missing(q, tables)
            if lacks:
                raise ValueError(" ".join(lacks))
            if any(q["id"] == other.id for other in story.QUESTS):
                raise ValueError("The game has a quest of that name already.")
            quest = build(q, data)
            if q["kind"] == "main":
                before = next(other for other in story.QUESTS if other.id == (q.get("after") or last(story.QUESTS)))
                before.next, quest.next = quest.id, before.next
            else:
                where = {k: q[k] for k in ("city", "place") if q.get(k)} if q.get("city") else {"area": q["area"], "hint": q.get("hint") or f"{q['giver']} is here."}
                where.update(giver=speaker(q["giver"], (), data["people"]), board=q["title"], board_desc=q.get("desc", ""))
                side._side(quest, **where)
            fit(quest)
            story.QUESTS.append(quest)
            built[quest.id] = q
            scenes = scenes_of(q, data)
            if scenes:
                cutscenes.SCENES[quest.id] = scenes
        except Exception as e:               # (whatever a hand edit left in it: the game has to start)
            problems.append((q.get("title") if isinstance(q, dict) else None, str(e) or repr(e)))
    if built:
        hook(side)


def last(quests):
    """The end of the main story."""
    by_id, at = {q.id: q for q in quests}, "opening"
    while by_id[at].next in by_id:
        at = by_id[at].next
    return at


def hook(side):
    """Side quests that wait for another one; hunts with their own count."""
    available, count_kill = side.available, side.count_kill

    def open_yet(g, qid):
        after = built.get(qid, {}).get("after")
        if after and (after not in g.quests.quests or g.quests[after].state != "done"):
            return False
        return available(g, qid)

    def count(g, enemy):
        count_kill(g, enemy)
        for id in built:
            q = g.quests.quests.get(id)
            s = q and q.current
            if q and q.state == "active" and isinstance(s, side.HuntStep) and s.enemy == enemy and side._in(g, s.area):
                kills = side.st(g)["kills"]
                kills[s.qid] = kills.get(s.qid, 0) + 1
    side.available, side.count_kill = open_yet, count
