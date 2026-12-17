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
    regrow.per_day       share of a resource's starting amount back per day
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
}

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

REGROW = {
    "per_day": 0.2,         # PLACEHOLDER share of the starting amount
}

# Patch details list an entry once the patch is explored enough for its
# stars: 5 stars right away, 4 at 40%, 3 at 60%, 2 at 75%, 1 at 95%.
# Its name stays "???" until the player has ever met/acquired it.
REVEAL = {5: 0.0, 4: 0.40, 3: 0.60, 2: 0.75, 1: 0.95}


def revealed(stars, explored, mods=None, ctx=None):
    """Is an entry with this many stars listed at this exploration?"""
    need = REVEAL[max(1, min(5, stars))]
    if mods is not None:
        need = mods.apply("reveal.need", need, dict(ctx or {}, stars=stars))
    return explored + 1e-9 >= need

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
        names = [n for n in patch.enemies if only is None or n in only]
        rng.shuffle(names)
        for name in names:
            rate = (patch.enemies[name] * ENCOUNTER["scale"]
                    * ctx.get("danger", 1.0) * focus)
            if ctx.get("night"):
                rate *= ENCOUNTER["night"]
            ctx["enemy"] = name
            rate = mods.apply("encounter.chance", rate, ctx)
            if rng.random() < rate:
                points.append((int(t), name))
                break
        t += every
    return points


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


def regrow(patch, now, mods, ctx=None):
    """Bring resources back toward their starting amount over game time."""
    days = (now - patch.regrown_at) / 86400
    if days <= 0:
        return
    rate = mods.apply("regrow.per_day", REGROW["per_day"], ctx or {})
    for item, most in patch.max_resources.items():
        left = patch.resources.get(item, 0)
        back = int(most * rate * days)
        if back and left < most:
            patch.resources[item] = min(most, left + back)
    if any(int(m * rate * days) for m in patch.max_resources.values()):
        patch.regrown_at = now
