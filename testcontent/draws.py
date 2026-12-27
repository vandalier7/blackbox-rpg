"""Explore as a card draw: what can be drawn, how likely, how many of it, and
what a card does. The screen is explorehud.py, the picture window/cards.py.

Every number to tune is in the first part of this file. Only the game's own
window plays this way: the terminal keeps the old Explore and Forage (rules.py).

The run remembers draws in game.draws (saved with everything else):
    pity     rarity -> draws since the last card of that rarity
    luck     draws left that a Four-Leaf Clover improves
    sharp    fights left with a whetted weapon
    legends  the named weapons found so far
    pages    Seeker's Pages read: a skill point each
    found    (area, x, y) -> which of the patch's hidden finds were drawn
"""
import random

import combat
import rules

# ================================================================ the numbers
CARDS = 4
SP = 10                          # a draw
MINUTES = 60
TIRED = "Common"                 # the best a draw can hold when the SP don't pay for it
GAIN = .22, .28                  # how much of the patch a draw explores
FOCUS_ODDS = 3                   # a banner: its own kind turns up this much more
FOCUS_GAIN = rules.FOCUS["explore_share"]     # ...and it explores a third as much

RARITIES = ("Trash", "Common", "Uncommon", "Rare", "Epic", "Legendary")
ODDS = {"Trash": 60, "Common": 30, "Uncommon": 8, "Rare": 1.6, "Epic": .5, "Legendary": .12}
PITY = {"Uncommon": 3, "Rare": 10, "Epic": 25, "Legendary": 60}     # at the latest in this many draws
DOTS = ("Rare", "Epic", "Legendary")

# How many of it one card holds, by rarity. AMOUNTS goes first.
AMOUNT = {"Trash": (2, 5), "Common": (1, 4), "Uncommon": (1, 1), "Rare": (1, 1), "Epic": (1, 1), "Legendary": (1, 1)}
AMOUNTS = {"Wood": (3, 6), "Dry Kindling": (1, 3), "Dropped Coins": (3, 9), "Traveler's Pouch": (15, 30)}
EXTRA = .15                      # the chance that an uncommon card holds two...
OWN_EXTRA = .45                  # ...and one of the patch's own things
OWN = 6                          # the patch's own things: how likely next to one that can be anywhere (2)
QUEST_ODDS = .5                  # the chance that one card is what a quest wants from this patch

ENEMY_ROLLS = 3                  # each adds an enemy, with the patch's own rates
MOST_ENEMIES = {"Lush Expanse": 1}       # else 3
INFO_ODDS = .06                  # a card tells something instead (x3 for Secrets)

# Where the rare finds hide: the chance that a patch has one, rolled once for each.
HIDDEN = {"Rare": .4, "Epic": .18, "Legendary": .08}
NOTHING_HIDDEN = {"Lush Expanse"}
SHOWN_AT = {"Rare": .5, "Epic": .7, "Legendary": .9}     # how explored it is when its square gets its color

BANNERS = ("Any", "Materials", "Food", "Treasure", "Gear", "Secrets")
# Any and Materials are everywhere, and two more by the kind of patch.
MORE_BANNERS = {
    "grass": ("Food", "Secrets"), "meadow": ("Food", "Treasure"), "trees": ("Food", "Gear"),
    "pond": ("Treasure", "Secrets"), "dirt": ("Gear", "Treasure"), "ash": ("Gear", "Secrets"),
    "sand": ("Treasure", "Secrets"), "dunes": ("Gear", "Secrets"), "tidepool": ("Food", "Treasure"),
    "mushroom": ("Food", "Secrets"), "glade": ("Food", "Treasure"), "thicket": ("Food", "Gear"),
    "bog": ("Treasure", "Secrets"), "reeds": ("Food", "Secrets"), "heath": ("Food", "Secrets"),
    "crag": ("Gear", "Treasure"), "stones": ("Treasure", "Secrets"), "obsidian": ("Gear", "Treasure"),
    "vent": ("Gear", "Secrets"), "magma": ("Gear", "Treasure"),
}

WHETSTONE_CRIT = .30             # more critical hits in the next fight
EMBER_XP = .35                   # of Pine's next level

# ================================================================ the things
# Trash: useless alone, but a few of them make something (at Craft).
TRASH = {
    "Snapped Twigs": ("Materials", "Too thin to burn, too many to ignore.", 5, "Wood"),
    "Chipped Pebbles": ("Materials", "Bits of something that used to glow.", 5, "Rock Essence"),
    "Squashed Berries": ("Food", "Somebody sat on these.", 4, "Wild Berries"),
    "Frayed Cloth": ("Gear", "A corner of someone's sleeve.", 4, "Bandage"),
    "Rusty Bits": ("Gear", "Nails, mostly. Mind your fingers.", 5, "Caltrops"),
}
CRAFT_MINUTES = 5
ENCHANTS = {                     # what trash can put on gear, like any material (enchanting.POOLS)
    "Snapped Twigs": ["VIT", "DEF", "BRU", "HP", "DEX"],
    "Chipped Pebbles": ["DEF", "VIT", "BRU", "HP", "ACC"],
    "Squashed Berries": ["HP", "SP", "TEN", "VIT", "RES"],
    "Frayed Cloth": ["EVA", "DEX", "SP", "HP", "RES"],
    "Rusty Bits": ["BRU", "ACC", "DEX", "CRIT", "DEF"],
}
ITEMS = {
    **{name: ("Material", "Trash", f"{text}\n{n} make {made}.") for name, (_, text, n, made) in TRASH.items()},
    "Wild Berries": ("Food", "Common", "Small, sour and gone in one bite."),
}

# Finds that can turn up in any patch: name -> (rarity, banner, words on the card)
ANYWHERE = {
    **{name: ("Trash", kind, f"{n} make|{made}") for name, (kind, _, n, made) in TRASH.items()},
    "Wild Berries": ("Common", "Food", "5 SP each"),
    "Dry Kindling": ("Common", "Materials", "2 Wood each"),
    "Dropped Coins": ("Common", "Treasure", "Copper"),
    "Second Wind Petal": ("Uncommon", "Food", "10 SP back"),
    "Wrapped Lunch": ("Uncommon", "Food", "30 HP back|for both"),
    "Four-Leaf Clover": ("Uncommon", "Secrets", "Next draw is|luckier"),
    "Torn Map": ("Uncommon", "Secrets", "15% explored"),
    "Whetstone": ("Uncommon", "Gear", "More crits in|the next fight"),
    "Traveler's Pouch": ("Uncommon", "Treasure", "Copper"),
}
# The rare ones hide in some patches only.
RARE_FINDS = {
    "Lost Gear": ("Rare", "Gear", "Enchanted"),
    "Seeker's Page": ("Epic", "Secrets", "1 skill point"),
    "Keeper's Ember": ("Epic", "Treasure", "XP for Pine"),
}
KIND = {"Material": "Materials", "Food": "Food", "Valuable": "Treasure", "Consumable": "Food", "Tool": "Gear"}
_gm = {}


def install(game_module):
    """The named weapons, what trash makes, and the whetted weapon."""
    import enchanting
    from items.weapons import LEGENDS
    m = _gm["game"] = game_module
    enchanting.POOLS.update(ENCHANTS)
    for weapon, desc in LEGENDS:
        m.ITEMS[weapon.name] = (weapon.cls, "Legendary", desc)
        m.EQUIP[weapon.name] = "Weapon"
    for name, (_, _, n, made) in TRASH.items():
        if made not in m.CRAFT_RECIPES:              # (Bandage and Caltrops are in items/consumables.py)
            m.CRAFT_RECIPES[made] = {"needs": {name: n}, "rarity": "Common", "minutes": CRAFT_MINUTES}
    if getattr(combat.Battle, "_whetted", False):
        return
    combat.Battle._whetted = True
    init, finish = combat.Battle.__init__, combat.Battle.finish

    def begin(self, game, *a, **kw):
        init(self, game, *a, **kw)
        if state(game)["sharp"]:
            game.mods.add("stat.crit_chance", source="draws:whetstone",
                          fn=lambda v, ctx: v + WHETSTONE_CRIT if ctx.get("who") == "Clest" else v)

    def end(self):
        finish(self)
        self.game.mods.remove_source("draws:whetstone")
        state(self.game)["sharp"] = max(0, state(self.game)["sharp"] - 1)
    combat.Battle.__init__, combat.Battle.finish = begin, end


# ================================================================ what the run remembers
def state(g):
    s = getattr(g, "draws", None)
    if s is None:
        s = g.draws = {}
    for key, value in (("pity", {}), ("luck", 0), ("sharp", 0), ("legends", set()), ("found", {})):
        s.setdefault(key, value)
    return s


def hidden(g, spot=None):
    """[(name, rarity)] of the rare finds in a patch. Always the same ones."""
    from items.weapons import LEGENDS
    area, x, y = spot or g.spot
    patch = g.world.areas[area].patch(x, y)
    if area in NOTHING_HIDDEN or patch.kind not in MORE_BANNERS:
        return []
    rng = random.Random(f"{patch.seed}:hidden finds")
    out = []
    for rarity, chance in HIDDEN.items():
        roll, pick = rng.random(), rng.random()      # (always both, so that changing one chance moves nothing else)
        if roll < chance:
            names = [w.name for w, _ in LEGENDS] if rarity == "Legendary" else \
                [n for n, (r, *_) in RARE_FINDS.items() if r == rarity]
            out.append((names[int(pick*len(names))], rarity))
    s = state(g)
    here = s["found"].get((area, x, y), ())
    return [(n, r) for n, r in out if n not in s["legends"] or n in here]


# ================================================================ what is here
def kind_of(name):
    """The banner that looks for it."""
    for table in (ANYWHERE, RARE_FINDS):
        if name in table:
            return table[name][1]
    m = _gm["game"]
    if name in m.EQUIP:
        return "Gear"
    return KIND.get(m.ITEMS[name][0], "Treasure")


def rarity_of(name):
    for table in (ANYWHERE, RARE_FINDS):
        if name in table:
            return table[name][0]
    return _gm["game"].ITEMS[name][1]


def banners(patch):
    return ("Any", "Materials") + MORE_BANNERS.get(patch.kind, ("Food", "Treasure"))


def pool(g, allow=None):
    """name -> how likely among its own rarity: everything a card can hold now.
    allow: what a quest lets you gather of the patch's own things."""
    patch, out = g.world.here, {}
    allow = allow or (lambda name: True)
    for name, n in patch.resources.items():
        if n > 0 and allow(name):
            out[name] = OWN if rarity_of(name) != "Trash" else 2
    for name, (rarity, kind, _) in ANYWHERE.items():
        if kind != "Materials" or rarity == "Trash" or allow(name):
            out[name] = out.get(name, 0) + (1 if rarity == "Trash" else 2)
    s = state(g)
    for name, _ in hidden(g):
        if name not in s["legends"]:
            out[name] = 2
    return out


def squares(g):
    """What "Found here" shows: [{"name", "rarity", "have", "shown", "foe", "left"}].
    have: found; shown: its color is known, so there is a pity dot for it;
    left: how much there is now, 0..5 (an enemy: how common), None = not known."""
    m, patch = _gm["game"], g.world.here
    out = []
    for name, most in patch.max_resources.items():
        rarity = rarity_of(name)
        have = name in patch.known_resources
        out.append({"name": name, "rarity": rarity, "have": have, "foe": False,
                    "shown": have or patch.explored >= SHOWN_AT.get(rarity, 2)
                    or rules.revealed(rules.resource_stars(most), patch.explored, g.mods)})
        out[-1]["left"] = rules.resource_stars(patch.resources.get(name, 0)) if out[-1]["shown"] else None
    here = state(g)["found"].get(g.spot, ())
    for name, rarity in hidden(g):
        have = name in here
        out.append({"name": name, "rarity": rarity, "have": have, "foe": False,
                    "shown": have or patch.explored >= SHOWN_AT[rarity]})
        out[-1]["left"] = (0 if name in state(g)["legends"] else 1) if out[-1]["shown"] else None
    out.sort(key=lambda s: RARITIES.index(s["rarity"]))
    out.sort(key=lambda s: 0 if s["have"] else 1 if s["shown"] else 2)
    foes = [{"name": name, "rarity": None, "have": name in patch.known_enemies, "shown": False, "foe": True}
            for name in patch.enemies if name not in rules.HUMANS or name in patch.known_enemies]
    for one in foes:
        n = rules.enemy_stars(patch.enemies[one["name"]])
        one["left"] = n if one["have"] or rules.revealed(n, patch.explored, g.mods) else None
    foes.sort(key=lambda s: not s["have"])
    return out + foes


def about(g, square):
    """What the panel tells of one square: {"name", "sub", "rarity", "text", "bag", "gone"}.
    Of something they haven't found, only what the patch has shown already."""
    m, name, rarity = _gm["game"], square["name"], square["rarity"]
    out = {"name": "Not found yet", "sub": "", "rarity": None, "text": "", "bag": None, "foe": square["foe"],
           "gone": square["left"] == 0}
    if square["foe"]:
        if not square["have"]:
            return dict(out, name="Not met yet", text="Something else lives here.")
        foe = combat.ENEMIES[name]
        lines = foe.get("desc", ""), "Drops " + ", ".join(foe["drops"]) + "." if foe.get("drops") else ""
        return dict(out, name=name, sub="Enemy", text="\n".join(line for line in lines if line))
    if square["shown"]:
        out.update(sub=rarity, rarity=rarity)
    if not square["have"]:
        return dict(out, text="Keep exploring here to find it.")
    out["name"] = name
    if name in RARE_FINDS:                           # (used or changed the moment it is found)
        return dict(out, text="A piece of gear, already enchanted." if name == "Lost Gear" else RARE_FINDS[name][2].replace("|", " "))
    kind, _, text = m.ITEMS[name][:3]
    return dict(out, sub=f"{rarity} {kind.lower()}", text=text.replace("PLACEHOLDER. ", ""), bag=g.bag.count(name))


def dots(g):
    """[(rarity, 0..1)]: how near each pity is. Only for what this patch is known to have."""
    seen = {s["rarity"] for s in squares(g) if s["shown"]}
    pity = state(g)["pity"]
    return [(r, min(1, pity.get(r, 0) / (PITY[r]-1))) for r in DOTS if r in seen]


# ================================================================ the price
def price_minutes(g, banner="Any"):
    """How long a draw takes."""
    return max(10, round(g.mods.apply("explore.time", MINUTES, context(g, banner))))


def price(g, banner="Any"):
    """(minutes, SP, whether they are tired: they pay what is left, and find
    no more than TIRED)."""
    sp = max(0, round(g.mods.apply("explore.sp", SP, context(g, banner))))
    minutes = price_minutes(g, banner)
    left = g.clest.now("SP")
    return minutes, min(sp, left), left < sp


def context(g, banner):
    focus = banner != "Any"
    ctx = g.context()
    ctx.update(activity="forage" if focus else "explore", quest=bool(g.quests.active()),
               target="Material" if banner == "Materials" else banner if focus else None,
               enemies=list(g.world.here.enemies))
    return ctx


# ================================================================ a draw
class Card:
    """kind: "item", "info" or "enemy". item: what it is (Lost Gear: the
    piece of gear itself); name, sub: what is written on it."""

    def __init__(self, kind, rarity, name, sub="", item=None, amount=1, level=None):
        self.kind, self.rarity, self.name, self.sub = kind, rarity, name, sub
        self.item, self.amount, self.level = item or name, amount, level
        self.new, self.tell = False, None

    def __repr__(self):
        return f"{self.kind} {self.rarity} {self.name} x{self.amount}"

    @property
    def plain(self):
        return self.kind != "enemy" and RARITIES.index(self.rarity) <= 1


class Draw:
    def __init__(self, cards, gain, minutes, sp):
        self.cards, self.gain, self.minutes, self.sp = cards, gain, minutes, sp


def draw(g, banner="Any", rng=None):
    """Pay for a draw, let its time pass and deal it. Nothing on the cards is
    theirs yet: take() gives them one, when it lies open."""
    rng = rng or g.rng
    patch, ctx, s = g.world.here, context(g, banner), state(g)
    g.regrow(patch)
    minutes, sp, tired = price(g, banner)
    g.clest.change("SP", -sp)
    g.spend(minutes)
    gain = g.mods.apply("explore.coverage", rng.uniform(*GAIN), ctx)
    if banner != "Any":
        gain *= g.mods.apply("side.explore", FOCUS_GAIN, ctx)
    gain = max(0, min(1 - patch.explored, g.mods.apply("explore.gain", gain, ctx)))
    foes = enemies(g, ctx, rng)
    allow = lambda name: True
    if banner == "Materials":
        allow = g.mods.apply("forage.allow", allow, ctx)
    cards = finds(g, banner, CARDS - len(foes), allow, rng, tired)
    cards += foes
    rng.shuffle(cards)
    if not tired:
        tracks(g, gain, cards)
    return Draw(cards, gain, minutes, sp)


def enemies(g, ctx, rng):
    """The enemy cards, by the patch's own rates."""
    from testcontent import squads
    patch, area = g.world.here, g.world.area.name
    every = max(1, rules.ENCOUNTER["every"])
    names = [n for _, n in rules.encounter_points(patch, every*ENEMY_ROLLS, g.mods, rng, ctx)]
    names = names[:MOST_ENEMIES.get(area, 3)]
    alone = next((n for n in names if squads.solo_only(n) or n in squads.ADDS or squads.pair_keeper(n)), None)
    m, out = _gm["game"], []
    for name in [alone] if alone else names:
        import humans
        lo, hi = combat.ENEMIES[name]["level"]
        band = humans.levels_for(area, m.AREA_LEVELS) if humans.is_human(name) else m.AREA_LEVELS.get(area)
        level = rng.randint(lo, hi)
        if band:
            level = max(band[0], min(level, band[1]))
        out.append(Card("enemy", "Common", combat.enemy_label(name), item=name, level=level))
    return out


def finds(g, banner, count, allow, rng, tired=False):
    """`count` cards that are no enemies. Counts this draw for the pities,
    unless they are tired: that leaves pity and clover as they are."""
    s, patch = state(g), g.world.here
    things = pool(g, allow)
    if tired:
        things = {n: w for n, w in things.items() if RARITIES.index(rarity_of(n)) <= RARITIES.index(TIRED)}
    by = {r: {n: w for n, w in things.items() if rarity_of(n) == r} for r in RARITIES}
    odds = {}
    for rarity, names in by.items():
        for name, w in names.items():
            odds[name] = ODDS[rarity] * w / sum(names.values()) * \
                (FOCUS_ODDS if banner != "Any" and kind_of(name) == banner else 1)
    for rarity in PITY:                              # a patch without it doesn't count towards it
        if by[rarity] and not tired:
            s["pity"][rarity] = s["pity"].get(rarity, 0) + 1

    left = dict(patch.resources)

    def pick(names):
        """One of them; the rare ones not twice in a draw."""
        names = [n for n in names if n in odds and (n not in left or left[n] > 0)]
        if not names:
            return None
        name = rng.choices(names, [odds[n] for n in names])[0]
        if RARITIES.index(rarity_of(name)) >= 2:
            odds.pop(name)
        return name

    chosen = []
    if banner == "Materials" and count:              # always something to burn
        chosen.append("Wood" if left.get("Wood", 0) > 0 and allow("Wood") else "Dry Kindling")
    for rarity in reversed(RARITIES):                # what is due comes first, the best of it before the others
        if rarity in PITY and not tired and s["pity"].get(rarity, 0) >= PITY[rarity] and len(chosen) < count:
            name = pick(by[rarity])
            if name:
                chosen.append(name)
    asked = [name for name in wanted(g) if allow(name) and name in things and name not in chosen]
    if asked and len(chosen) < count and rng.random() < QUEST_ODDS:
        chosen.append(rng.choice(asked))
    told = facts(g)
    while len(chosen) < count:
        chance = INFO_ODDS * (FOCUS_ODDS if banner == "Secrets" else 1)
        if told and rng.random() < chance:
            chosen.append(told.pop(rng.randrange(len(told))))
            continue
        chosen.append(pick(things) or pick(TRASH) or "Snapped Twigs")
    if s["luck"] and chosen and not tired:
        s["luck"] -= 1
        lucky(chosen, by, pick)
    cards = []
    for one in chosen:
        if isinstance(one, Card):
            cards.append(one)
            continue
        n = amount(one, rng)
        if n == 1 and one in left and rarity_of(one) == "Uncommon":
            n += rng.random() < OWN_EXTRA
        if one in left:
            n = min(n, left[one])
            left[one] -= n
        if n > 0:
            cards.append(find(g, one, n, rng))
        else:                                        # (another card has the last of it)
            cards.append(find(g, "Snapped Twigs", amount("Snapped Twigs", rng), rng))
    return cards


def wanted(g):
    """The patch's own things that an active quest names in its goal."""
    goals = " ".join(q.now or "" for q in g.quests.active())
    return [name for name, n in g.world.here.resources.items()
            if n > 0 and (name in goals or len(name) > 8 and name[:-1] in goals)]      # (Swamp Lilies)


def lucky(chosen, by, pick):
    """The clover: the best card gets one step rarer, if the patch has that."""
    names = [i for i, one in enumerate(chosen) if not isinstance(one, Card) and one not in ("Wood", "Dry Kindling")]
    if not names:
        return
    best = max(names, key=lambda i: RARITIES.index(rarity_of(chosen[i])))
    for rarity in RARITIES[RARITIES.index(rarity_of(chosen[best]))+1:]:
        better = pick(by[rarity])
        if better:
            chosen[best] = better
            return


def amount(name, rng):
    if name in AMOUNTS:
        return rng.randint(*AMOUNTS[name])
    rarity = rarity_of(name)
    n = rng.randint(*AMOUNT[rarity])
    return n + (rarity == "Uncommon" and rng.random() < EXTRA)


def find(g, name, n, rng):
    """The card of a find."""
    m, rarity = _gm["game"], rarity_of(name)
    known = name in ANYWHERE or name in RARE_FINDS
    words = (ANYWHERE.get(name) or RARE_FINDS.get(name))[2] if known else m.ITEMS[name][0]
    card = Card("item", rarity, name, words, amount=n)
    if name == "Lost Gear":
        import enchanting
        base = lost_gear(g, rng)
        card.item = enchanting.pre_enchant(g, base, rng, rarity="Rare") or base
        card.name = base
    elif rarity == "Legendary":
        card.sub = f"{m.ITEMS[name][0]}|Found only once"
    s = state(g)
    if name in m.ITEMS:
        card.new = name not in g.bag.ever
    else:
        card.new = name not in s.setdefault("seen", set())
    return card


def lost_gear(g, rng):
    """A piece of gear someone lost: half of the weapons are Clest's kind."""
    m = _gm["game"]
    names = [n for n in m.EQUIP if n in m.ITEMS and n not in getattr(g, "enchanted", {})
             and m.ITEMS[n][1] in ("Common", "Uncommon")]
    mine = [n for n in names if m.ITEMS[n][0] == g.clest.weapon.cls]
    return rng.choice(sorted(mine if mine and rng.random() < .5 else names))


# ---------------------------------------------------------------- cards that tell something
def facts(g):
    """What an info card can say about this patch now."""
    patch = g.world.here
    return [Card("info", "Common", name, "Grows here")
            for name in patch.max_resources if name not in patch.known_resources
            and not rules.revealed(rules.resource_stars(patch.max_resources[name]), patch.explored, g.mods)]


def tracks(g, gain, cards):
    """Tracks this draw uncovers get a card, instead of the plainest one."""
    patch, area = g.world.here, g.world.area
    m = _gm["game"]
    was = patch.explored
    old = {hint[:2] for hint in m.star_tracks(area, g.world.x, g.world.y)}
    patch.explored = min(1, was + gain)
    new = [hint for hint in m.star_tracks(area, g.world.x, g.world.y) if hint[:2] not in old]
    patch.explored = was
    spots = [i for i, c in enumerate(cards) if c.plain and c.name not in ("Wood", "Dry Kindling")]
    if new and spots:
        spot = min(spots, key=lambda i: RARITIES.index(cards[i].rarity))
        label, _, message = new[0]
        way = message.rsplit(" ", 1)[-1].rstrip(".")
        cards[spot] = Card("info", "Uncommon", "Tracks", f"Something big went|{way}", item="Tracks")
        cards[spot].tell = message


# ================================================================ what a card gives
def take(g, card):
    """Give them what an open card holds. Returns [(words, rarity)] for the
    line under the cards."""
    s, patch = state(g), g.world.here
    if card.kind == "enemy":
        return []
    if card.rarity in s["pity"]:
        s["pity"][card.rarity] = 0
    if card.kind == "info":
        if card.item in patch.max_resources:
            patch.known_resources.add(card.item)
            g.noticed.add(card.item)
        return [(card.tell or f"{card.name} grows here", card.rarity)]
    name, n = card.name, card.amount
    s.setdefault("seen", set()).add(name)
    if name == "Lost Gear" or card.item != name:
        name = "Lost Gear"
    if name in dict(hidden(g)):
        s["found"].setdefault(g.spot, set()).add(name)
    done = INSTANT.get(name)
    if done:
        return [(done(g, n), card.rarity)]
    if card.rarity == "Legendary" and card.item in _legends():
        s["legends"].add(card.item)
    got = g.acquire(card.item, n, source="found")
    if name in patch.resources:
        patch.resources[name] = max(0, patch.resources[name] - got)
        patch.known_resources.add(name)
        g.regrow(patch)                              # what was taken starts growing back
    g.noticed.add(name if name in _gm["game"].ITEMS else card.item)
    out = [(f"+{got} {card.item}", card.rarity)] if got else []
    if got < n:
        out.append((f"{card.item} x{n-got} left behind", card.rarity))
    return out


def _legends():
    from items.weapons import LEGENDS
    return {w.name for w, _ in LEGENDS}


def _restore(g, stat, n):
    out = []
    for who in (g.clest, g.pine) if stat == "HP" else (g.clest,):
        if who.alive and stat in who.stats:
            before = who.now(stat)
            who.change(stat, n)
            if who.now(stat) > before:
                out.append(f"{who.name} +{who.now(stat)-before} {stat}")
    return ", ".join(out) or f"{stat} already full"


def _kindling(g, n):
    got = g.acquire("Wood", 2*n, source="found")
    return f"+{got} Wood" if got else "The Wood is left behind"


def _coins(g, n):
    g.copper += n
    return f"+{n} copper"


def _count(key, words):
    def do(g, n):
        state(g)[key] += n
        return words
    return do


def _map(g, n):
    patch = g.world.here
    before = patch.explored
    patch.explored = min(1, before + .15*n)
    return f"+{round((patch.explored-before)*100)}% explored"


def _page(g, n):
    s = state(g)
    s["pages"] = s.get("pages", 0) + n               # (combat.Seeker.skill_points counts them)
    return f"+{n} skill point"


def _ember(g, n):
    import lotus
    lotus.grant_xp(g, EMBER_XP * n * lotus.xp_to_next(lotus.level(g)))
    return "XP for Pine"


INSTANT = {
    "Dry Kindling": _kindling, "Dropped Coins": _coins, "Traveler's Pouch": _coins,
    "Second Wind Petal": lambda g, n: _restore(g, "SP", 10*n),
    "Wrapped Lunch": lambda g, n: _restore(g, "HP", 30*n),
    "Four-Leaf Clover": _count("luck", "The next draw is luckier"),
    "Whetstone": _count("sharp", "More crits in the next fight"),
    "Torn Map": _map, "Seeker's Page": _page, "Keeper's Ember": _ember,
}


def finish(g, dealt):
    """The draw is over: the patch is that much more explored. Returns the
    miniboss they noticed, if any."""
    patch = g.world.here
    patch.explored = min(1, patch.explored + dealt.gain)
    patch.explores += 1
    return g.discover_star(patch)
