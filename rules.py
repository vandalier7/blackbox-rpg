"""
rules.py - the numbers and formulas behind actions. Base values live in
the dicts at the top; formulas read them and pass every result through
the game's Mods (see mods.py), so skills and specs can change anything.

Keys you can modify (mods.add(key, ...)):
    explore.coverage     share of the unexplored part found per explore
    explore.spread       random +/- on coverage
    explore.min_gain     minimum gain, as a share of the whole patch
    explore.gain         the final gain
    explore.time         minutes for one explore
    encounter.every      minutes between encounter rolls
    encounter.chance     an enemy's chance per roll (ctx has "enemy")
    find.every           minutes between exploration find rolls
    find.nothing         size of the "nothing" slice (share of the range)
    find.chance          success chance after an item is picked
                         (ctx has "item" and "stars")
    regrow.time          hours until one gathered item is back (ctx: item)
    reveal.need          exploration needed to list an entry (ctx: stars)
    focus.find           chance multiplier when foraging for a class
    focus.encounter      rate multiplier for the enemy you're hunting
    side.explore         share of an explore's gain that forage/hunt give

Stars (what the player sees instead of exact numbers):
    enemies:    1 star per 12% encounter rate (30% -> 2), 1..5
    resources:  by amount left: 1-5 *, 6-15 **, 16-40 ***, 41-100 ****,
                over 100 *****. 0 = depleted.
"""

import random

EXPLORE = {
    "coverage": 0.35,       # of what's still unexplored
    "spread": 0.10,         # coverage is rolled within +/- this
    "min_gain": 0.03,       # of the whole patch
    "first_time": 60,       # minutes, first explore of a patch
    "time_step": 30,        # each later explore takes this much longer
    "max_time": 180,
    "time_jitter": 20,      # +/- minutes
}

ENCOUNTER = {
    "every": 30,            # one roll per this many minutes
    "night": 1.5,           # PLACEHOLDER multiplier at night
    "scale": 0.75,          # every roll uses 75% of the patch's rate
    "travel": 0.5,          # travel ambushes: half the usual rate (owner, 2026-12-18)
    "quest_forage": 0.5,    # foraging while a quest is active: half the rate
    # Unplanned fights (travel ambushes, foraging) get rarer as a patch is
    # explored: rate x (1 - explored_cut x explored). 0% explored: full
    # rate; 50%: 62.5%; 100%: 25% (owner, 2026-12-18).
    "explored_cut": 0.75,
}


def explored_factor(patch):
    return 1.0 - ENCOUNTER["explored_cut"] * min(1.0, max(0.0, patch.explored))

# One camp ambush roll per rest, and one interruption roll per journey.
# Base encounter rates are reused instead of generating a separate danger stat.
VULNERABILITY_REVEAL = 0.60
AMBUSH_TIMING_POWER = 3.0
NIGHT_START_HOUR, NIGHT_END_HOUR = 19, 4
# Independent per-patch rolls, with terrain-specific day/night profiles.
CAMP_VULNERABILITY = {
    "grass":  ((.08, .16), (.18, .28)),
    "meadow": ((.03, .07), (.15, .25)),
    "trees":  ((.10, .20), (.30, .50)),
    "dirt":   ((.15, .25), (.07, .13)),
    "pond":   ((.07, .13), (.20, .30)),
    "ash":    ((0, 0), (0, 0)),
}


def assign_vulnerability(patch, reset=False):
    """Seeded patch rolls keep old saves stable without rerolling the world."""
    if reset or patch.day_vulnerability is None or patch.night_vulnerability is None:
        day, night = CAMP_VULNERABILITY.get(patch.kind, ((0, 0), (0, 0)))
        rng = random.Random(f"{patch.seed}:{patch.kind}:camp-vulnerability")
        patch.day_vulnerability = round(rng.uniform(*day), 2)
        patch.night_vulnerability = round(rng.uniform(*night), 2)
    return patch.day_vulnerability, patch.night_vulnerability

FIND = {
    "every": 6,             # one find roll per this many minutes
    "nothing": 0.5,         # PLACEHOLDER: half the range finds nothing
    # success chance once an item is picked, by its stars (1..5)
    "chance": {1: 0.05, 2: 0.15, 3: 0.30, 4: 0.50, 5: 0.80},
    # only these rarities turn up while exploring (commons are ignored)
    "rarities": {"uncommon", "rare", "epic", "legendary"},
}

FOCUS = {
    "find": 3.0,            # foraging: x3 success for the chosen class
    "encounter": 3.0,       # hunting: x3 rate for the chosen enemy
    "explore_share": 1 / 3, # forage/hunt explore a third as much
}

# Every gathered item rolls its own time to grow back: game hours, shortest
# to longest. (0, 0): it never does. By rarity, unless REGROW_ITEMS has a
# range for the item (the item editor fills that in).
REGROW = {
    "Trash":     (1, 3),
    "Common":    (2, 6),
    "Uncommon":  (24, 48),
    "Rare":      (72, 168),
    "Epic":      (240, 240),
    "Legendary": (720, 720),
}
REGROW_ITEMS = {}
_regrow_rng = random.Random()       # its own, so looking at a patch never
                                    # changes what the game rolls next

# Patch details list an entry once the patch is explored enough for its
# stars: 5 stars right away, 4 at 40%, 3 at 60%, 2 at 75%, 1 at 95%.
# Its name stays "???" until identified or the patch is fully explored.
REVEAL = {5: 0.0, 4: 0.40, 3: 0.60, 2: 0.75, 1: 0.95}


def revealed(stars, explored, mods=None, ctx=None):
    """Is an entry with this many stars listed at this exploration?"""
    if explored >= 1.0:
        return True
    need = REVEAL[max(1, min(5, stars))]
    if mods is not None:
        need = mods.apply("reveal.need", need, dict(ctx or {}, stars=stars))
    return explored + 1e-9 >= need


def exploration_percent(explored):
    """Reserve the displayed 100% for a genuinely completed patch."""
    return 100 if explored >= 1.0 else min(99, round(explored * 100))

ENEMY_STAR = 0.12
RESOURCE_STARS = [(100, 5), (40, 4), (15, 3), (5, 2), (0, 1)]


def enemy_stars(rate):
    """12% per star, rounded down, at least 1, at most 5."""
    return max(1, min(5, int(rate / ENEMY_STAR + 1e-9)))


def resource_stars(count):
    """0 = depleted, then 1..5 by the amount left."""
    if count <= 0:
        return 0
    for above, stars in RESOURCE_STARS:
        if count > above:
            return stars
    return 1


def explore_gain(patch, mods, rng, ctx=None):
    """How much of the patch one full explore uncovers (0..1)."""
    ctx = ctx or {}
    cov = mods.apply("explore.coverage", EXPLORE["coverage"], ctx)
    spread = mods.apply("explore.spread", EXPLORE["spread"], ctx)
    cov = max(0.0, rng.uniform(cov - spread, cov + spread))
    unexplored = 1.0 - patch.explored
    floor = mods.apply("explore.min_gain", EXPLORE["min_gain"], ctx)
    gain = max(floor, cov * unexplored)
    gain = mods.apply("explore.gain", gain, ctx)
    return max(0.0, min(unexplored, gain))


def explore_time(patch, mods, rng, ctx=None):
    """Minutes for one explore. Grows with how often you've explored it."""
    ctx = ctx or {}
    base = min(EXPLORE["max_time"],
               EXPLORE["first_time"] + EXPLORE["time_step"] * patch.explores)
    j = EXPLORE["time_jitter"]
    minutes = base + rng.randint(-j, j)
    minutes = min(EXPLORE["max_time"], minutes)      # "up to three hours"
    minutes = mods.apply("explore.time", minutes, ctx)
    return max(10, round(minutes))


# Enemies that only come once the story lets them (humans.py fills it):
# skipped unless the context says ctx["humans"] (Game.context does).
HUMANS = set()


def _held_back(name, ctx):
    return ctx.get("encounters_disabled", False) or (name in HUMANS and not ctx.get("humans"))


def encounter_points(patch, minutes, mods, rng, ctx=None, only=None,
                     focus=1.0):
    """[(minute, enemy)] for an activity lasting `minutes`.
    One roll per `every` minutes; each roll checks the patch's enemies
    against their rates. The longer it takes, the more rolls.
    only: a set of enemies to consider (others are ignored), e.g. the one
    being hunted. focus: multiplies their rate (hunting = x3)."""
    ctx = dict(ctx or {})
    every = max(1, mods.apply("encounter.every", ENCOUNTER["every"], ctx))
    points = []
    t = every
    while t <= minutes:
        names = [n for n in patch.enemies if (only is None or n in only)
                 and not _held_back(n, ctx)]
        rng.shuffle(names)
        for name in names:
            rate = (patch.enemies[name] * ENCOUNTER["scale"]
                    * ctx.get("danger", 1.0) * focus)
            if ctx.get("night"):
                rate *= ENCOUNTER["night"]
            if ctx.get("activity") == "forage":
                rate *= explored_factor(patch)
                if ctx.get("quest"):
                    rate *= ENCOUNTER["quest_forage"]
            ctx["enemy"] = name
            rate = mods.apply("encounter.chance", rate, ctx)
            if rng.random() < rate:
                points.append((int(t), name))
                break
        t += every
    return points


def interruption_rates(patch, mods, ctx=None, minutes=None):
    """Per-enemy probabilities; only ordinary monsters initiate encounters."""
    ctx = dict(ctx or {})
    rates = {}
    for name, rate in patch.enemies.items():
        if name == patch.star or _held_back(name, ctx):
            continue
        rate *= ENCOUNTER["scale"] * ctx.get("danger", 1.0)
        if ctx.get("night") and minutes is not None:
            rate *= ENCOUNTER["night"]
        if ctx.get("activity") == "travel":
            rate *= ENCOUNTER["travel"] * explored_factor(patch)
        rate = mods.apply("encounter.chance", rate, dict(ctx, enemy=name))
        rate = min(1.0, max(0.0, rate))
        if minutes is not None:
            every = max(1, mods.apply("encounter.every", ENCOUNTER["every"], ctx))
            rate = 1 - (1 - rate) ** (minutes / every)
        if rate > 0:
            rates[name] = rate
    return rates


def combined_risk(rates):
    safe = 1.0
    for rate in rates.values():
        safe *= 1 - rate
    return 1 - safe


def vulnerability(patch, mods, ctx=None):
    """Effective risk over one rest entirely in the requested day/night phase."""
    ctx = dict(ctx or {}, activity="rest")
    day, night = assign_vulnerability(patch)
    if not interruption_rates(patch, mods, ctx):
        return 0.0
    base = (night if ctx.get("night") else day) * ctx.get("danger", 1.0)
    return min(1.0, max(0.0, mods.apply("rest.vulnerability", base, ctx)))


def rest_risk_segments(patch, minutes, mods, ctx=None):
    """(start minute, end minute, risk) for the rest's day/night intervals."""
    ctx = dict(ctx or {})
    if "start_time" not in ctx:
        return [(0.0, float(minutes), vulnerability(patch, mods, ctx))]
    now = ctx["start_time"]
    elapsed = 0.0
    segments = []
    while elapsed < minutes:
        tod = (now + elapsed * 60) % 86400
        dawn, nightfall = NIGHT_END_HOUR * 3600, NIGHT_START_HOUR * 3600
        is_night = tod < dawn or tod >= nightfall
        boundary = dawn if tod < dawn else nightfall if tod < nightfall else 86400 + dawn
        duration = (boundary - tod) / 60
        end = min(float(minutes), elapsed + duration)
        if end <= elapsed:
            break
        phase = dict(ctx, night=is_night, stage="Night" if is_night else "Day")
        segments.append((elapsed, end, vulnerability(patch, mods, phase)))
        elapsed = end
    return segments


def rest_vulnerability(patch, minutes, mods, ctx=None):
    """Single ambush roll uses a duration-weighted mean of patch risks."""
    if minutes <= 0:
        return 0.0
    return sum((end - start) * risk for start, end, risk
               in rest_risk_segments(patch, minutes, mods, ctx)) / minutes


def pick_attacker(rates, rng):
    roll = rng.random() * sum(rates.values())
    for enemy, weight in rates.items():
        roll -= weight
        if roll < 0:
            return enemy
    return next(reversed(rates))


def rest_ambush(patch, minutes, mods, rng, ctx=None):
    ctx = dict(ctx or {}, activity="rest")
    segments = rest_risk_segments(patch, minutes, mods, ctx)
    chance = sum((end - start) * risk for start, end, risk in segments) / minutes if minutes else 0
    if chance <= 0 or rng.random() >= chance:
        return None
    # The x^3 timing CDF remains late-biased, but zero-risk intervals
    # cannot contain an ambush and higher-risk intervals get more weight.
    power = AMBUSH_TIMING_POWER
    weighted = [(a, b, risk, risk * ((b/minutes)**power - (a/minutes)**power))
                for a, b, risk in segments if risk > 0]
    roll = rng.random() * sum(w for a, b, risk, w in weighted)
    for a, b, risk, mass in weighted:
        if roll < mass:
            when = minutes * ((a/minutes)**power + roll/risk)**(1/power)
            break
        roll -= mass
    else:
        when = weighted[-1][1]
    when = max(1, min(minutes - 1, int(when)))
    phase = dict(ctx)
    if "start_time" in phase:
        hour = ((phase["start_time"] + when * 60) % 86400) / 3600
        phase["night"] = hour < NIGHT_END_HOUR or hour >= NIGHT_START_HOUR
        phase["stage"] = "Night" if phase["night"] else "Day"
    rates = interruption_rates(patch, mods, phase)
    return (when, pick_attacker(rates, rng)) if rates else None


def travel_ambush(patch, minutes, mods, rng, ctx=None):
    ctx = dict(ctx or {}, activity="travel")
    rates = interruption_rates(patch, mods, ctx, minutes)
    if not rates or rng.random() >= combined_risk(rates):
        return None
    return rng.randint(1, minutes - 1), pick_attacker(rates, rng)


def finds(patch, minutes, allow, mods, rng, ctx=None, focus=1.0,
          take=None, noticed=None):
    """Items found over `minutes`; takes them out of the patch.

    Every `every` minutes: roll along a range made of the patch's items
    that pass allow(item) (slices sized by how many are left) plus a
    "nothing" slice. If it lands on an item, a second roll succeeds by
    that item's stars (5/15/30/50/80%), times `focus`.
    take(item): if given and False for an item, a success only notices
    it (added to the `noticed` set) instead of picking it up."""
    ctx = dict(ctx or {})
    every = max(1, mods.apply("find.every", FIND["every"], ctx))
    found = {}
    for _ in range(int(minutes // every)):
        pool = {i: n for i, n in patch.resources.items() if n > 0 and allow(i)}
        total = sum(pool.values())
        if not total:
            break
        share = mods.apply("find.nothing", FIND["nothing"], ctx)
        share = min(0.99, max(0.0, share))
        nothing = total * share / (1 - share)
        roll = rng.uniform(0, total + nothing)
        if roll >= total:
            continue                         # landed on nothing
        for item, n in pool.items():
            if roll < n:
                break
            roll -= n
        stars = resource_stars(patch.resources[item])
        ctx.update(item=item, stars=stars)
        chance = mods.apply("find.chance", FIND["chance"][stars] * focus, ctx)
        if rng.random() < chance:
            if take is not None and not take(item):
                if noticed is not None:
                    noticed.add(item)
                continue
            patch.resources[item] -= 1
            found[item] = found.get(item, 0) + 1
    return found


def explore_finds(patch, minutes, rarity_of, mods, rng, ctx=None,
                  noticed=None):
    """Exploring: every item is in the range, but only uncommon-or-better
    ones get picked up. A successful roll on a common one just notices it
    (it gets listed in the patch details) and leaves it there."""
    return finds(patch, minutes, lambda i: True, mods, rng, ctx,
                 take=lambda i: rarity_of(i).lower() in FIND["rarities"],
                 noticed=noticed)


def forage_finds(patch, minutes, kind_of, kind, mods, rng, ctx=None):
    """Foraging for one class of items: x3 success, other classes ignored."""
    focus = mods.apply("focus.find", FOCUS["find"], ctx or {})
    allow = lambda i: kind_of(i) == kind
    # fn mods can narrow it further (ctx: activity, target)
    allow = mods.apply("forage.allow", allow, ctx or {})
    return finds(patch, minutes, allow, mods, rng, ctx, focus)


def side_gain(patch, mods, rng, ctx=None):
    """Exploration from foraging/hunting: a third of an explore's gain."""
    share = mods.apply("side.explore", FOCUS["explore_share"], ctx or {})
    return explore_gain(patch, mods, rng, ctx) * share


def regrow_range(item, rarity):
    """(shortest, longest) game hours for one of these to grow back."""
    return REGROW_ITEMS.get(item) or REGROW.get(rarity, REGROW["Common"])


def regrow(patch, now, mods, range_of, ctx=None, rng=_regrow_rng):
    """Bring back what has had its time, and roll a time for every item
    missing since the last call (so call it right after gathering too).
    range_of(item): its (shortest, longest) hours."""
    # a save from before items had their own times: missing since regrown_at
    since = patch.regrown_at if patch.regrowing is None else now
    before, patch.regrowing = patch.regrowing or {}, {}
    for item, most in patch.max_resources.items():
        missing = most - patch.resources.get(item, 0)
        lo, hi = range_of(item)
        if missing <= 0 or hi <= 0:
            continue
        # a range made shorter since counts for what is already growing
        times = [min(at, now + hi * 3600) for at in before.get(item, ())][:missing]
        while len(times) < missing:
            hours = mods.apply("regrow.time", rng.uniform(lo, hi), {**(ctx or {}), "item": item})
            times.append(round(since + hours * 3600))
        times.sort()
        waiting = [at for at in times if at > now]
        patch.resources[item] = most - len(waiting)
        if waiting:
            patch.regrowing[item] = waiting
    patch.regrown_at = now
