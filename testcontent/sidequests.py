"""
testcontent/sidequests.py - side quests for the TEST BUILD (testing.py).

One small quest in each area past the tutorial and a few in the new
cities. They use what's already in the game: existing enemies and the
new areas' minibosses (★), materials, cooking and crafting recipes, and
Wren from the Looming Forest. Lush Expanse gets none, so the tutorial
stays focused (owner rule).

How they work
    Area quests: the first time you're in the area (once the Looming
        Forest quest is done) someone is there, and "Talk to <name>"
        shows in the actions on that patch. Talking starts the quest.
        Coming back to that patch with what they asked for hands it in.
    City quests: visiting the place (fishmonger, herbalist) starts it and
        hands it in. Guild Hall commissions are taken and handed in at
        the Guild Hall's board in Gullhaven and Cairnmoor.
    F8 finishes the side quest of the area or city you're standing in;
        anywhere else it does what it always did (the main quest).
        Each step's skip does what the player would have done, so a
        skipped quest ends the way a played one does.

State lives in Game.side_quests (plain data, so saving.py keeps it):
    spots   quest id -> (area, x, y) where its giver stands
    kills   quest id -> kills counted for its hunt step
    paid    quest ids whose reward was handed over
    handed  quest ids handed in at a city place
    hinted  quest ids whose "someone is here" note was shown

The quests are appended to story.QUESTS, so QuestLog and saving.py pick
them up. The new speakers are set on the story module too, so a saved
conversation loads back with its colors. All rewards are PLACEHOLDER.

The classes this needs (Game, GameScreen) are defined in testing.py after
the content loads, so they're patched the first time a QuestLog is made
(every Game makes one), see _patch_classes.
"""

import math
import sys
import time

import quests as questlib
import story
import tui
from quests import Quest, Step

PINE, PINE_R, CLEST = story.PINE, story.PINE_R, story.CLEST
SILVER = 100                       # copper (lotus.SILVER)

# ================================================================ speakers

WREN = story.WREN
MOSK = tui.Speaker("Mosk", side="left", color="green")        # eel fisher
DACE = tui.Speaker("Dace", side="left", color="red")          # charcoal burner
MARO = tui.Speaker("Maro", side="left", color="blue")         # beachcomber
FENNICK = tui.Speaker("Fennick", side="left", color="magenta")  # forager
SEDGE = tui.Speaker("Sedge", side="left", color="green")      # peat cutter
CALLUM = tui.Speaker("Callum", side="left", color="cyan")     # runewright's boy
TARN = tui.Speaker("Tarn", side="left", color="red")          # smith
ASHKA = tui.Speaker("Ashka", side="left", color="white")      # fire-watcher
PERLA = tui.Speaker("Perla", side="left", color="blue")       # fishmonger
NAN = tui.Speaker("Nan Rook", side="left", color="magenta")   # herbalist
CLERK = tui.Speaker("Guild Clerk", side="left", color="yellow")
HOBB = tui.Speaker("Hobb", side="left", color="yellow")       # peddler
JUNO = tui.Speaker("Juno", side="left", color="green")        # eel trapper
INES = tui.Speaker("Ines", side="left", color="white")        # pilgrim
WICK = tui.Speaker("Wick", side="left", color="cyan")         # fisher's boy
BANDIT = tui.Speaker("Bandit", side="left", color="red")      # human enemies
HEDGE = tui.Speaker("Hedge Mage", side="left", color="red")
DESERTER = tui.Speaker("Deserter", side="left", color="red")
POACHER = tui.Speaker("Poacher", side="left", color="red")

NPCS = {"MOSK": MOSK, "DACE": DACE, "MARO": MARO, "FENNICK": FENNICK,
        "SEDGE": SEDGE, "CALLUM": CALLUM, "TARN": TARN, "ASHKA": ASHKA,
        "PERLA": PERLA, "NAN": NAN, "GUILD_CLERK": CLERK, "HOBB": HOBB,
        "JUNO": JUNO, "INES": INES, "WICK": WICK, "BANDIT": BANDIT,
        "HEDGE_MAGE": HEDGE, "DESERTER": DESERTER, "POACHER": POACHER}


# ================================================================ state

def st(g):
    """The side-quest state on a Game (made on first use; old saves)."""
    s = getattr(g, "side_quests", None)
    if not isinstance(s, dict):
        s = g.side_quests = {}
    s.setdefault("spots", {})
    s.setdefault("kills", {})
    s.setdefault("paid", [])
    s.setdefault("handed", [])
    s.setdefault("hinted", [])
    s.setdefault("rescued", [])
    return s


def ready(g):
    """Side quests open once the Looming Forest quest is done (crafting is
    unlocked by then, and Wren's own scene is over)."""
    try:
        return g.quests["looming"].state == "done"
    except KeyError:
        return True


def _have(g, item, n):
    short = n - g.bag.count(item)
    if short > 0:
        g.bag.add(item, short, force=True)


def _item_ok(name):
    return not _namespaces or any(name in ns["ITEMS"] for ns in _namespaces)


def _reward(g, copper=0, items=None):
    g.copper += copper
    for item, n in (items or {}).items():
        if not _item_ok(item):
            continue
        acquire = getattr(g, "acquire", None)
        got = acquire(item, n, source="reward") if acquire else 0
        if got < n:
            g.bag.add(item, n - got, force=True)


def _in(g, area):
    return not g.city and g.world.area.name == area


# ================================================================ steps

class HuntStep(Step):
    """Win n fights with enemy in area (counted in st(g)["kills"])."""

    def __init__(self, qid, enemy, n, area, where, lines=(), **kw):
        self.qid, self.enemy, self.n, self.area = qid, enemy, n, area
        plural = enemy if enemy.endswith("s") else enemy + "s"
        super().__init__(
            lambda g: f"Hunt {plural} in {where} "
                      f"({min(st(g)['kills'].get(qid, 0), n)}/{n}).",
            lambda g: st(g)["kills"].get(qid, 0) >= n, lines,
            skip=lambda g: st(g)["kills"].__setitem__(
                qid, max(n, st(g)["kills"].get(qid, 0))), **kw)


def gather(item, n, text, lines=(), plural=None):
    """Have n of item in the bag. text: '...{k}...' where to look."""
    name = plural or (item if n == 1 else item + "s")
    return Step(lambda g: text.format(n=n, name=name,
                                      k=min(g.bag.count(item), n)),
                lambda g: g.bag.count(item) >= n, lines,
                skip=lambda g: _have(g, item, n))


def cook(food, n, text, lines=()):
    """Cook n of food at a camp or a Lotus (in the bag)."""
    def skip(g):
        short = n - g.bag.count(food)
        if short > 0:
            story._cook(g, food, short)
    return Step(lambda g: text.format(n=n, k=min(g.bag.count(food), n)),
                lambda g: g.bag.count(food) >= n, lines, skip=skip)


def craft(item, n, text, lines=()):
    """Craft n of item at a camp or a Lotus (in the bag)."""
    def skip(g):
        gm = sys.modules["game"]
        short = n - g.bag.count(item)
        if short <= 0:
            return
        for ingredient, k in gm.CRAFT_RECIPES[item]["needs"].items():
            _have(g, ingredient, k * short)
        g.discover_recipes(notify=False)
        if not g.craft(item, short):            # (shouldn't happen)
            for ingredient, k in gm.CRAFT_RECIPES[item]["needs"].items():
                g.bag.take(ingredient, k * short)
            g.crafted[item] = g.crafted.get(item, 0) + short
            g.bag.add(item, short, force=True)
    return Step(lambda g: text.format(n=n, k=min(g.bag.count(item), n)),
                lambda g: g.bag.count(item) >= n, lines, skip=skip)


def reach(area, kind, goal, lines=()):
    """Stand on a patch of kind in area."""
    def skip(g):
        if _in(g, area) and g.world.here.kind == kind:
            return
        a = g.world.get(area)
        cells = [c for c in a.cells() if a.patch(*c).kind == kind]
        if cells:
            g.go_to_patch(area, *cells[0])
    return Step(goal, lambda g: _in(g, area) and g.world.here.kind == kind,
                lines, skip=skip)


def _star_patch(g, area, boss):
    a = g.world.get(area)
    for x, y in a.cells():
        p = a.patch(x, y)
        if p.star == boss:
            return x, y, p
    return None


def star_found(area, boss, goal, lines=()):
    def check(g):
        found = _star_patch(g, area, boss) if area in g.world.areas else None
        return bool(found and (found[2].star_known or found[2].star_dead))

    def skip(g):
        found = _star_patch(g, area, boss)
        if found:
            x, y, p = found
            g.go_to_patch(area, x, y)
            p.seen = p.star_known = True
    return Step(goal, check, lines, skip=skip)


def star_beaten(area, boss, goal, lines=()):
    """Defeat the miniboss. Skipping wins the fight: it drops what it
    always drops (the sure drops)."""
    def check(g):
        found = _star_patch(g, area, boss) if area in g.world.areas else None
        return bool(found and found[2].star_dead)

    def skip(g):
        import combat
        found = _star_patch(g, area, boss)
        if found:
            x, y, p = found
            g.go_to_patch(area, x, y)
            p.seen = p.star_known = p.star_dead = True
        g.met.add(boss)
        for item, (chance, most) in combat.ENEMIES.get(boss, {}).get(
                "drops", {}).items():
            if chance >= 1.0 and _item_ok(item):
                g.bag.add(item, most, force=True)
    return Step(goal, check, lines, skip=skip)


def back_to_giver(qid, goal, lines, items=None, copper=0, reward=None):
    """Walk back to where the giver stands; what they asked for changes
    hands there (like Wren's torch)."""
    items = items or {}

    def at(g):
        spot = spot_of(g, qid)
        return (spot is not None and not g.city
                and tuple(g.spot) == tuple(spot))

    def check(g):
        return qid in st(g)["paid"] or (
            at(g) and all(g.bag.count(i) >= n for i, n in items.items()))

    def pay(g):
        s = st(g)
        if qid in s["paid"]:
            return
        for i, n in items.items():
            g.bag.take(i, n)
        _reward(g, copper, reward)
        s["paid"].append(qid)

    def skip(g):
        spot = spot_of(g, qid)
        if spot:
            g.go_to_patch(*spot)
        for i, n in items.items():
            _have(g, i, n)
    return Step(goal, check, lines, on_done=pay, skip=skip,
                reward_copper=copper, reward_items=reward)


class DeliverStep(Step):
    """Hand something in at a city place (the visit does it, or the
    Guild Hall's board)."""

    def __init__(self, qid, city, place, goal, lines, items=None, copper=0,
                 reward=None):
        self.qid, self.city, self.place = qid, city, place
        self.items = dict(items or {})
        self.copper, self.reward = copper, reward

        def pay(g):
            s = st(g)
            if qid in s["paid"]:
                return
            for i, n in self.items.items():
                g.bag.take(i, n)
            _reward(g, copper, reward)
            s["paid"].append(qid)

        def skip(g):
            if g.city != city:
                g.go_to_city(city)
            for i, n in self.items.items():
                _have(g, i, n)
            if qid not in st(g)["handed"]:
                st(g)["handed"].append(qid)
        super().__init__(goal, lambda g: qid in st(g)["handed"], lines,
                         on_done=pay, skip=skip, reward_copper=copper,
                         reward_items=reward)

    def can_hand_in(self, g):
        return all(g.bag.count(i) >= n for i, n in self.items.items())


# ================================================================ the quests
# Each SIDE entry: where the quest lives and who gives it.
#   area quests:  area, giver (speaker), hint (toast when you arrive),
#                 fixed (fn(g) -> spot) if the giver already has a spot
#   city quests:  city, place (the city place key), board (Guild Hall
#                 line) for commissions

SIDE = {}
SIDE_QUESTS = []


def _side(quest, **where):
    SIDE[quest.id] = where
    SIDE_QUESTS.append(quest)
    return quest


# ---------------------------------------------------------- Looming Forest
WREN_0 = [
    "Wren is back on her stump, an axe across her knees.",
    (WREN, "You two again. Good."),
    (CLEST, "You found your axe."),
    (WREN, "Found it. Can't use it. Bark Sprites have taken my felling ground."),
    (PINE_R, "Could you... fell somewhere else?"),
    (WREN, "They follow the wood. Grab at the logs, root your boots to the dirt."),
    (CLEST, "Bark Sprites go down if you cut low. How many?"),
    (WREN, "Four should scare off the rest. I'll pay in ironbark."),
    (PINE_R, "Not copper?"),
    (WREN, "Ironbark sells better. Trust me."),
]
WREN_1 = [
    (CLEST, "That's four. The rest are running."),
    (PINE, "Then so are we. Back to Wren."),
]
# Wren also hands over a weapon that suits Clest's highest attribute
# (ties go in this order). In the test build the Hammer scales with BRU and
# VIT (balance.py). DRAFT line, see wren_2.
STAT_WEAPON = {"BRU": "Axe", "DEX": "Spear", "TEN": "Staff", "VIT": "Hammer"}


def stat_weapon(g):
    attrs = g.clest.attrs
    best = max(STAT_WEAPON, key=lambda a: (attrs.get(a, 0), -list(STAT_WEAPON).index(a)))
    return STAT_WEAPON[best]


def wren_2(g):
    return [
        "Wren listens. The trees are quiet.",
        (WREN, "Huh. That'll do."),
        "She drops three slabs of ironbark at Clest's feet.",
        (CLEST, "Heavy. Good."),
        (PINE_R, "That's the point of ironbark."),
        f"Wren lifts a {stat_weapon(g)} off the cart. A rune hangs from its grip.",
        (WREN, "Keep the [Sweeping Blow] rune too. Sprites never come alone."),  # DRAFT
        (WREN, "Come by again. There's always something wrong in these woods."),
    ]


def _wren_weapon(step):
    """Wrap the hand-in: also give the weapon (once)."""
    pay = step.on_done

    def on_done(g):
        s = st(g)
        first = "side_wren" not in s["paid"]
        pay(g)
        if first:
            _reward(g, items={stat_weapon(g): 1})
    step.on_done = on_done
    return step

_side(Quest(
    "side_wren", "Rooted Logs", tui.Conversation(WREN_0),
    desc="Wren can't cut wood with Bark Sprites in the way.",
    steps=[
        HuntStep("side_wren", "Bark Sprite", 4, "Looming Forest",
                 "the Looming Forest's trees", WREN_1),
        _wren_weapon(back_to_giver(
            "side_wren", "Go back to Wren's stump at the forest's edge.",
            wren_2, copper=40, reward={"Ironbark": 3, "Sweeping Blow Rune": 1})),
    ]),
    area="Looming Forest", giver=WREN,
    fixed=lambda g: getattr(g, "wren_spot", None),
    hint="Wren is back on her stump.")


# ---------------------------------------------------------- Mucky Swamp
MOSK_0 = [
    "An old man sits in the mud up to his knees, and doesn't seem to mind.",
    (MOSK, "Don't step there. That's my spot."),
    (CLEST, "You're stuck."),
    (MOSK, "Resting. For two days."),
    (PINE_R, "Sounds restful."),
    (MOSK, "My knees went. I came out for swamp lilies. The white ones, under the ponds."),
    (MOSK, "Reedhollow pays well for them. Bring me four and I'll split it."),
    (CLEST, "And you sit in the mud till then?"),
    (MOSK, "Lilies first."),
    (PINE_R, "Of course."),
]
MOSK_1 = [
    (CLEST, "Four lilies! They smell like... wet."),
    (PINE, "Everything here smells wet. Back to the old man."),
]
MOSK_2 = [
    (MOSK, "Ah, good ones. Here's your half."),
    "Mosk counts out copper with muddy fingers.",
    (CLEST, "Now hold still."),
    "They heave. The mud lets go with a long, rude noise.",
    (MOSK, "...I could've done that."),
    (PINE_R, "You're welcome."),
]

_side(Quest(
    "side_mosk", "Lilies for Mosk", tui.Conversation(MOSK_0),
    desc="An old eel fisher, stuck in the mud, wants swamp lilies.",
    steps=[
        gather("Swamp Lily", 4, "Gather {n} Swamp Lilies from the Mucky "
               "Swamp's ponds ({k}/{n}).", MOSK_1, plural="Swamp Lilies"),
        back_to_giver("side_mosk", "Bring the lilies to Mosk, in the mud "
                      "where you found him.", MOSK_2,
                      items={"Swamp Lily": 4}, copper=120),
    ]),
    area="Mucky Swamp", giver=MOSK,
    hint="Someone is sitting in the mud here.")


# ---------------------------------------------------------- Charred Hillside
DACE_0 = [
    "A soot-black woman is beating out little fires with a wet sack.",
    (DACE, "Stand back! Or help. Either."),
    (CLEST, "What's on fire?"),
    (DACE, "Everything I own. Ember Sprites get into the charcoal and it all goes up."),
    (PINE_R, "Have you tried... not making charcoal next to them?"),
    (DACE, "They came AFTER the kilns!"),
    (CLEST, "How many?"),
    (DACE, "Three, that I've seen. Put them out and I'll make it worth your while."),
    (PINE_R, "In money?"),
    (DACE, "In money."),
]
DACE_1 = [
    (CLEST, "One of them singed my hair."),
    (PINE, "You cut it yourself. Nobody will notice. Back to the kilns."),
    (CLEST, "...I'm going to hit you."),
]
DACE_2 = [
    (DACE, "No more smoke. You did it."),
    "Dace hands over a purse and a corked flask, warm to the touch.",
    (DACE, "Ember Flask. Throw it, don't drink it."),
    (CLEST, "Why would I drink it?"),
    (PINE_R, "You'd find a reason."),
]

_side(Quest(
    "side_dace", "Fire in the Kilns", tui.Conversation(DACE_0),
    desc="Ember Sprites keep setting Dace's charcoal alight.",
    steps=[
        HuntStep("side_dace", "Ember Sprite", 3, "Charred Hillside",
                 "the Charred Hillside's ash", DACE_1),
        back_to_giver("side_dace", "Go back to Dace at her kilns, where you "
                      "met her on the hillside.", DACE_2, copper=150,
                      reward={"Ember Flask": 1}),
    ]),
    area="Charred Hillside", giver=DACE,
    hint="Someone is beating out fires here.")


# ---------------------------------------------------------- Saltwind Coast
MARO_0 = [
    "A man in a sailcloth coat is turning over pebbles, one at a time.",
    (MARO, "Not that one. Not that one either."),
    (CLEST, "What are you looking for?"),
    (MARO, "Sea glass. Green. I promised my daughter a string of it, and I'm three short."),
    (PINE_R, "And you want us to look."),
    (MARO, "My back wants you to look. I'll pay what it's worth to me."),
    (CLEST, "I can find anything on a beach."),
    (PINE_R, "She can. It's a little unsettling."),
]
MARO_1 = [
    (CLEST, "Got them! They're... green-ish."),
    (PINE, "Close enough."),
]
MARO_2 = [
    (MARO, "Green-ish. She won't notice."),
    "Maro threads them on a string and pays more than they'd sell for.",
    (CLEST, "Pine, he paid MORE!"),
    (PINE_R, "Don't tell him."),
    (MARO, "I can hear you."),
]

_side(Quest(
    "side_maro", "Green Glass", tui.Conversation(MARO_0),
    desc="A beachcomber needs three more pieces of sea glass.",
    steps=[
        gather("Sea Glass", 3, "Find {n} Sea Glass on the Saltwind Coast's "
               "sand and tidepools ({k}/{n}).", MARO_1, plural="Sea Glass"),
        back_to_giver("side_maro", "Bring the sea glass to Maro, on the beach "
                      "where you met him.", MARO_2,
                      items={"Sea Glass": 3}, copper=180),
    ]),
    area="Saltwind Coast", giver=MARO,
    hint="Someone is combing the beach here.")


# ---------------------------------------------------------- Hollowroot Weald
FENNICK_0 = [
    "A thin man with a basket of mushrooms stares at them like they might bite.",
    (FENNICK, "Do these look poisonous to you?"),
    (CLEST, "They're caps. I've eaten worse off a dead log."),
    (FENNICK, "I pick them. I sell them. I've never eaten one."),
    (PINE_R, "Why not?"),
    (FENNICK, "Because I'm afraid of them!"),
    (FENNICK, "Grill me three caps. If you live, I'll eat too. And I'll pay."),
    (PINE_R, "So we're the tasters."),
    (CLEST, "I'm the taster. You're the cook."),
    (PINE_R, "Wonderful. Teamwork."),
]
FENNICK_1 = [
    (PINE, "That's three caps. Now we cook them."),
    (CLEST, "Can I eat one?"),
    (PINE, "After they're cooked. Then no."),
]
FENNICK_2 = [
    (CLEST, "They smell SO good."),
    (PINE, "They're his. Walk."),
]
FENNICK_3 = [
    "Fennick hands one back to Clest.",
    (FENNICK, "You first."),
    "Clest eats it in one bite. Fennick waits. And waits.",
    (CLEST, "See. Alive."),
    "Fennick takes a tiny bite. Then a big one.",
    (FENNICK, "Oh. OH. Years. I've wasted YEARS."),
    (PINE_R, "Pay first. Cry later."),
]

_side(Quest(
    "side_fennick", "Fennick's Supper", tui.Conversation(FENNICK_0),
    desc="A mushroom forager who's never dared eat one.",
    steps=[
        gather("Cap Mushroom", 3, "Gather {n} Cap Mushrooms in the Hollowroot "
               "Weald ({k}/{n}).", FENNICK_1),
        cook("Grilled Cap", 3, "Grill the caps at a camp or a Lotus "
             "({k}/{n}).", FENNICK_2),
        back_to_giver("side_fennick", "Bring the Grilled Caps to Fennick, "
                      "where you met him in the Weald.", FENNICK_3,
                      items={"Grilled Cap": 3}, copper=100,
                      reward={"Glade Dew": 2}),
    ]),
    area="Hollowroot Weald", giver=FENNICK,
    hint="Someone with a basket of mushrooms is here.")


# ---------------------------------------------------------- Sunken Fen
SEDGE_0 = [
    "A peat cutter leans on her spade beside a trench full of croaking.",
    (SEDGE, "Listen to them. All day. All night."),
    (CLEST, "Frogs."),
    (SEDGE, "Toads. Mire Toads. They spit, and the peat they sit in won't burn."),
    (PINE_R, "And you want them gone."),
    (SEDGE, "Four would do. The rest will get the message."),
    (CLEST, "Four. Done before dark."),
    (PINE_R, "We'll be as quick as we are."),
]
SEDGE_1 = [
    (CLEST, "Ugh. It spat in my HAIR."),
    (PINE, "It's an improvement. Back to the trench."),
]
SEDGE_2 = [
    (SEDGE, "Quiet. Finally."),
    "Sedge pays, then tosses Pine a little pouch of salts.",
    (SEDGE, "For the spit. Trust me."),
    (PINE_R, "...Thank you."),
    (CLEST, "Pine said THANK YOU!"),
    (PINE_R, "Don't make it a thing."),
]

_side(Quest(
    "side_sedge", "Toads in the Peat", tui.Conversation(SEDGE_0),
    desc="Mire Toads are spoiling Sedge's peat.",
    steps=[
        HuntStep("side_sedge", "Mire Toad", 4, "Sunken Fen",
                 "the Sunken Fen's bogs", SEDGE_1),
        back_to_giver("side_sedge", "Go back to Sedge at her peat trench, "
                      "where you met her in the fen.", SEDGE_2, copper=200,
                      reward={"Antidote Salts": 1}),
    ]),
    area="Sunken Fen", giver=SEDGE,
    hint="Someone is cutting peat here.")


# ---------------------------------------------------------- Windworn Highlands
CALLUM_0 = [
    "A young man in a too-big coat is sketching a rock. Badly.",
    (CALLUM, "Oh! People! Are you from Cairnmoor?"),
    (CLEST, "Who's asking?"),
    (PINE_R, "Ignore her. We're from nowhere. What are you doing?"),
    (CALLUM, "My master wants chips off the standing stones. Rune Shards. I can't find the stones."),
    (PINE_R, "They're big rocks. Standing up."),
    (CALLUM, "Everything up here is a big rock!"),
    (CALLUM, "Bring me two shards and you can have my pay for the week."),
    (CLEST, "Deal."),
]
CALLUM_1 = [
    (CLEST, "THOSE are the standing stones? They're just big rocks."),
    (PINE, "Standing up."),
]
CALLUM_2 = [
    (PINE, "Two shards. Back to the boy."),
]
CALLUM_3 = [
    (CALLUM, "You found them! What did the stones look like?"),
    (PINE_R, "Big rocks."),
    (CALLUM, "Standing up?"),
    (PINE_R, "Standing up."),
    "Callum hands over a week's pay without counting it.",
    (CLEST, "Pine, I think he's worse at this than we are."),
]

_side(Quest(
    "side_callum", "Chips off the Stones", tui.Conversation(CALLUM_0),
    desc="A runewright's apprentice can't find the standing stones.",
    steps=[
        reach("Windworn Highlands", "stones", "Find the standing stones in "
              "the Windworn Highlands.", CALLUM_1),
        gather("Rune Shard", 2, "Gather {n} Rune Shards from the standing "
               "stones ({k}/{n}).", CALLUM_2),
        back_to_giver("side_callum", "Bring the Rune Shards to Callum, where "
                      "you found him in the Highlands.", CALLUM_3,
                      items={"Rune Shard": 2}, copper=250),
    ]),
    area="Windworn Highlands", giver=CALLUM,
    hint="Someone is sketching a rock here.")


# ---------------------------------------------------------- Ember Ridge
TARN_0 = [
    "A big woman with a hammer on her belt is staring up the ridge.",
    (TARN, "Don't go up there."),
    (CLEST, "Why not."),
    (TARN, "There's a sprite up by the vents the size of a house. Sets the whole slope alight."),
    (TARN, "It carries a coal that never goes out. I'd forge with it the rest of my life."),
    (PINE_R, "And you want us to get it."),
    (TARN, "I want someone to get it. You're here."),
    (CLEST, "Then it's ours."),
    (PINE_R, "We'll look. Then we'll decide."),
]
TARN_1 = [
    (CLEST, "That's... a lot of fire."),
    (PINE, "Still deciding."),
]
TARN_2 = [
    (CLEST, "WE WON!"),
    (PINE, "Barely. Get the coal and go."),
]
TARN_3 = [
    "Tarn holds the cinder in her bare hand. It glows brighter.",
    (TARN, "Still burning. Ha!"),
    "She pays in silver, and lots of it.",
    (TARN, "Come to Cairnmoor when you need steel. I'll remember you."),
    (CLEST, "We're RICH!"),
    (PINE_R, "We're less poor."),
]

_side(Quest(
    "side_tarn", "A Coal That Won't Die", tui.Conversation(TARN_0),
    desc="A smith wants the Cinder Matron's undying coal.",
    steps=[
        star_found("Ember Ridge", "Cinder Matron", "Search Ember Ridge's vents "
                   "for the ★ Cinder Matron.", TARN_1),
        star_beaten("Ember Ridge", "Cinder Matron", "Hunt and defeat the ★ "
                    "Cinder Matron.", TARN_2),
        back_to_giver("side_tarn", "Bring the Matron Cinder to Tarn, where "
                      "you met her on the ridge.", TARN_3,
                      items={"Matron Cinder": 1}, copper=4 * SILVER),
    ]),
    area="Ember Ridge", giver=TARN,
    hint="Someone with a hammer is watching the ridge.")


# ---------------------------------------------------------- Cinder Caldera
ASHKA_0 = [
    "An old woman sits on a cooled lava shelf, wrapped in a grey blanket.",
    (ASHKA, "You're a long way from anywhere."),
    (CLEST, "So are you."),
    (ASHKA, "I watch the caldera. If it wakes, I light a signal and the towns run."),
    (PINE_R, "And?"),
    (ASHKA, "And the imps keep stealing my kindling. Three of them. Little thieves."),
    (ASHKA, "Deal with them, and bring me a magma core. The signal needs one."),
    (PINE_R, "Anything else? A drink? A song?"),
    (ASHKA, "A song would be nice."),
    (CLEST, "Pine sings."),
    (PINE_R, "Pine does not sing."),
]
ASHKA_1 = [
    (CLEST, "Got the last thief!"),
    (PINE, "Now the core. Look in the magma."),
]
ASHKA_2 = [
    (CLEST, "It's HOT!"),
    (PINE, "So don't drop it."),
]
ASHKA_3 = [
    "Ashka sets the core in a ring of black stones. It hums.",
    (ASHKA, "Now if it wakes, they'll see it three towns over."),
    (CLEST, "Do we get a song now?"),
    (ASHKA, "You get paid. I'll do the singing."),
    "She hums something old and slow while she counts out the coins.",
    (PINE_R, "...That was nice."),
    (CLEST, "Pine LIKED it!"),
]

_side(Quest(
    "side_ashka", "The Watcher's Signal", tui.Conversation(ASHKA_0),
    desc="A fire-watcher needs her signal fire fixed.",
    steps=[
        HuntStep("side_ashka", "Vent Imp", 3, "Cinder Caldera",
                 "the Cinder Caldera's vents", ASHKA_1),
        gather("Magma Core", 1, "Gather a Magma Core from the Cinder "
               "Caldera's magma ({k}/{n}).", ASHKA_2),
        back_to_giver("side_ashka", "Bring the Magma Core to Ashka, on the "
                      "lava shelf where you met her.", ASHKA_3,
                      items={"Magma Core": 1}, copper=5 * SILVER),
    ]),
    area="Cinder Caldera", giver=ASHKA,
    hint="Someone is sitting on a lava shelf here.")


# ---------------------------------------------------------- Gullhaven
PERLA_0 = [
    "The fishmonger is shouting prices at nobody.",
    (PERLA, "Fresh fish! Fresh-ish fish! You two. Buying?"),
    (CLEST, "No."),
    (PERLA, "That's what everyone says. They want a snack, not a whole fish."),
    (PERLA, "Kelp crisps. Kelp and salt, roasted till they snap. Make me two to try."),
    (PINE_R, "Why don't you make them?"),
    (PERLA, "I'm busy shouting."),
    (PINE_R, "Fair enough. We'll make you two."),
]
PERLA_1 = [
    (CLEST, "They SNAP!"),
    (PINE, "That's what crisps do. Back to the fishmonger."),
]
PERLA_2 = [
    "Perla crunches one. Then she shouts.",
    (PERLA, "KELP CRISPS! Two copper a bag!"),
    "A crowd gathers. Perla pays them out of the first sales.",
    (PINE_R, "Two copper a bag. She'll be rich by sundown."),
    (CLEST, "We should sell crisps!"),
    (PINE_R, "No."),
]

_side(Quest(
    "side_perla", "Something to Snack On", tui.Conversation(PERLA_0),
    desc="Gullhaven's fishmonger wants a snack that sells.",
    steps=[
        cook("Kelp Crisps", 2, "Roast {n} Kelp Crisps at a camp or a Lotus "
             "({k}/{n}). Kelp and salt wash up on the Saltwind Coast.",
             PERLA_1),
        DeliverStep("side_perla", "Gullhaven", "fishmonger", "Bring the Kelp "
                    "Crisps to Perla, at the Gullhaven fishmonger.", PERLA_2,
                    items={"Kelp Crisps": 2}, copper=120),
    ]),
    city="Gullhaven", place="fishmonger", giver=PERLA)

HERMIT_0 = [
    "A note on the board is weighed down with a shell.",
    (CLERK, "That one's from the harbor. A crab's wearing an old fishing boat out on the coast."),
    (CLEST, "WEARING it?!"),
    (CLERK, "Like a shell. It snaps at anyone near the tidepools."),
    (PINE_R, "What's it pay?"),
    (CLERK, "Two silver. Bring the conch it lives in, for proof."),
    (PINE_R, "We'll take it."),
]
HERMIT_1 = [
    (CLEST, "It IS wearing a boat!"),
    (PINE, "So it is."),
]
HERMIT_2 = [
    (CLEST, "Ha! Get the conch!"),
    (PINE, "Got it. Back to Gullhaven."),
]
HERMIT_3 = [
    (CLERK, "That's the one. The harbor will be glad."),
    "The clerk pays two silver out of a locked box.",
    (CLEST, "TWO SILVER!"),
    (PINE_R, "Don't spend it on bread."),
]

_side(Quest(
    "side_hermit", "The Crab in the Wreck", tui.Conversation(HERMIT_0),
    desc="A Gullhaven commission: the Saltwind Hermit.",
    steps=[
        star_found("Saltwind Coast", "Saltwind Hermit", "Search the Saltwind "
                   "Coast's tidepools for the ★ Saltwind Hermit.", HERMIT_1),
        star_beaten("Saltwind Coast", "Saltwind Hermit", "Hunt and defeat the "
                    "★ Saltwind Hermit.", HERMIT_2),
        DeliverStep("side_hermit", "Gullhaven", "guild", "Bring the Hermit "
                    "Conch to the Gullhaven Guild Hall.", HERMIT_3,
                    items={"Hermit Conch": 1}, copper=2 * SILVER),
    ]),
    city="Gullhaven", place="guild", giver=CLERK,
    board="★ Saltwind Hermit - 2 silver",
    board_desc="Bring back the Hermit Conch. Reward: 2 silver.")


# ---------------------------------------------------------- Reedhollow
NAN_0 = [
    "The herbalist's hut smells like ten kinds of tea at once.",
    (NAN, "Cut? Burn? Rash? Something you ate?"),
    (CLEST, "We're fine."),
    (NAN, "Then you can work. My hands shake too much for poultices now."),
    (NAN, "Two sap poultices. Amber resin from the trees, reed fiber from the fen. Press them together."),
    (PINE_R, "We're not apothecaries."),
    (NAN, "Today you are."),
    (CLEST, "I like her."),
    (PINE_R, "Of course you do."),
]
NAN_1 = [
    (CLEST, "My fingers are stuck together."),
    (PINE, "That's resin. Back to the herbalist."),
]
NAN_2 = [
    (NAN, "Lumpy. They'll stick."),
    "Nan pays, then wraps Clest's fingers in something cool.",
    (NAN, "For the resin. Don't lick it."),
    (CLEST, "...Thanks."),
    (PINE_R, "Can we go before she finds more work?"),
    (NAN, "There's always more work."),
]

_side(Quest(
    "side_nan", "Sticky Fingers", tui.Conversation(NAN_0),
    desc="Reedhollow's herbalist needs poultices made.",
    steps=[
        craft("Sap Poultice", 2, "Make {n} Sap Poultices at a camp or a Lotus "
              "({k}/{n}). Amber Resin grows on trees, Reed Fiber in the "
              "Sunken Fen's reeds.", NAN_1),
        DeliverStep("side_nan", "Reedhollow", "herbalist", "Bring the Sap "
                    "Poultices to Nan Rook, at the Reedhollow herbalist.",
                    NAN_2, items={"Sap Poultice": 2}, copper=150,
                    reward={"Lily Draught": 1}),
    ]),
    city="Reedhollow", place="herbalist", giver=NAN)


# ---------------------------------------------------------- Cairnmoor
ROC_0 = [
    "A shepherd's note is pinned to the board with a long grey feather.",
    (CLERK, "The Roc on the crags took sheep all summer. Now it's taking hats."),
    (CLEST, "Just the HATS?"),
    (CLERK, "Just the hats, for now. Three silver to whoever brings it down."),
    (PINE_R, "Proof?"),
    (CLERK, "A plume. You'll know it when you see it."),
    (PINE_R, "Fine."),
]
ROC_1 = [
    (CLEST, "It's ENORMOUS!"),
    (PINE, "It's mostly feathers."),
]
ROC_2 = [
    (CLEST, "The hats are SAVED!"),
    (PINE, "Get the plume. Back to Cairnmoor."),
]
ROC_3 = [
    (CLERK, "That'll do. The shepherds owe you."),
    "Three silver, counted out slowly.",
    (CLEST, "Can I keep a feather?"),
    (PINE_R, "You already took six."),
]

_side(Quest(
    "side_roc", "Hats Off", tui.Conversation(ROC_0),
    desc="A Cairnmoor commission: the Windworn Roc.",
    steps=[
        star_found("Windworn Highlands", "Windworn Roc", "Search the Windworn "
                   "Highlands' crags for the ★ Windworn Roc.", ROC_1),
        star_beaten("Windworn Highlands", "Windworn Roc", "Hunt and defeat the "
                    "★ Windworn Roc.", ROC_2),
        DeliverStep("side_roc", "Cairnmoor", "guild", "Bring the Roc Plume to "
                    "the Cairnmoor Guild Hall.", ROC_3,
                    items={"Roc Plume": 1}, copper=3 * SILVER),
    ]),
    city="Cairnmoor", place="guild", giver=CLERK,
    board="★ Windworn Roc - 3 silver",
    board_desc="Bring back a Roc Plume. Reward: 3 silver.")


# ================================================================ rescues
# Humans (rpg/humans.py, from the human encounters thread) attacking
# someone else: you step in, fight, and they thank you. Open once side
# quests are open AND the main story has had its first human fight
# (Game.humans_unlocked()); until humans.py lands they never show up.
# The fight is GameScreen.fight(enemy, ambush=False, opening=...): the
# human is busy with someone else, so no free first hit.

def rescue_step(qid, goal, lines, copper=0, reward=None):
    enemy = SIDE_RESCUE[qid]["enemy"]

    def pay(g):
        s = st(g)
        if qid not in s["paid"]:
            _reward(g, copper, reward)
            s["paid"].append(qid)

    def skip(g):
        """Win the fight: they're driven off, and you're where it was."""
        spot = spot_of(g, qid)
        if spot and tuple(g.spot) != tuple(spot):
            g.go_to_patch(*spot)
        g.met.add(enemy)
        if qid not in st(g)["rescued"]:
            st(g)["rescued"].append(qid)
    return Step(goal, lambda g: qid in st(g)["rescued"], lines,
                on_done=pay, skip=skip, reward_copper=copper,
                reward_items=reward)


SIDE_RESCUE = {
    "side_hobb": dict(enemy="Bandit", opening="The bandit turns from the peddler!"),
    "side_juno": dict(enemy="Hedge Mage", opening="The hedge mage turns his hex on Clest!"),
    "side_ines": dict(enemy="Deserter", opening="The deserter raises his shield!"),
    "side_wick": dict(enemy="Poacher", opening="The poacher swings the bow toward Clest!"),
}

# ---------------------------------------------------------- Looming Forest
HOBB_0 = [
    "A peddler's cart lies on its side. A bandit has the peddler by the collar.",
    (BANDIT, "Purse. Now. Or I take the mule too."),
    (HOBB, "There's no mule! It's a cart!"),
    (BANDIT, "Then I take the cart."),
    (CLEST, "HEY! Let him go!"),
    (PINE_R, "Here we go."),
    "The bandit drops the peddler and turns, knife out.",
]
HOBB_1 = [
    (HOBB, "Is he gone? Is he really gone?"),
    (CLEST, "He RAN!"),
    (HOBB, "Bless you both. Take something. Anything. Not the cart."),
    "Hobb presses a potion and a handful of copper on them.",
    (PINE_R, "We'll take the copper."),
    (CLEST, "And the potion!"),
]

_side(Quest(
    "side_hobb", "Trouble on the Road", tui.Conversation(HOBB_0),
    desc="A bandit is robbing a peddler in the Looming Forest.",
    steps=[rescue_step("side_hobb", "Drive off the bandit robbing Hobb, in "
                       "the Looming Forest.", HOBB_1, copper=60,
                       reward={"Health Potion": 1})]),
    area="Looming Forest", giver=HOBB, rescue=True,
    hint="Someone is shouting for help here.")

# ---------------------------------------------------------- Mucky Swamp
JUNO_0 = [
    "A woman kneels in the mud, clutching her head. A man in a patched robe stands over her, muttering.",
    (HEDGE, "...and your traps are mine, and your eels are mine..."),
    (JUNO, "Get OUT of my head!"),
    (CLEST, "What is he DOING to her?"),
    (PINE_R, "A hedge mage. Cheap hexes, cheaper manners."),
    (HEDGE, "Walk on, Seeker. And take your little Keeper with you."),
    (CLEST, "Wrong way round."),
    (PINE_R, "And no."),
]
JUNO_1 = [
    (JUNO, "My head's my own again. Ugh. It's ringing."),
    (CLEST, "He won't come back!"),
    (PINE_R, "He'll come back. Just not here."),
    (JUNO, "Then take these, and come by Reedhollow. I owe you eels."),
    "Juno hands over a pouch of copper and a jar of something green.",
    (CLEST, "Pine, it's GREEN."),
    (PINE_R, "It's medicine. Probably."),
]

_side(Quest(
    "side_juno", "Hexed", tui.Conversation(JUNO_0),
    desc="A hedge mage is hexing an eel trapper in the Mucky Swamp.",
    steps=[rescue_step("side_juno", "Drive off the hedge mage hexing Juno, "
                       "in the Mucky Swamp.", JUNO_1, copper=80,
                       reward={"Lily Draught": 1})]),
    area="Mucky Swamp", giver=JUNO, rescue=True,
    hint="Someone is screaming here.")

# ---------------------------------------------------------- Charred Hillside
INES_0 = [
    "A man in a dented breastplate has planted himself in the path. A pilgrim stands in front of him, empty-handed.",
    (DESERTER, "Road tax. The army stopped paying me, so you're paying me."),
    (INES, "I gave you everything already!"),
    (DESERTER, "Then give me the shoes."),
    (CLEST, "That is SO low."),
    (PINE_R, "He's a deserter. Low is the job."),
    (DESERTER, "You two can pay too."),
    (PINE_R, "We'll pass."),
]
INES_1 = [
    (INES, "My shoes! I still have my shoes."),
    "The deserter's purse lies in the ash. Ines takes back her own coins and pushes the rest at Clest.",
    (INES, "The rest was his. He won't be back for it."),
    (PINE_R, "Should we give it back to someone?"),
    (CLEST, "Who? He's gone. We keep it."),
]

_side(Quest(
    "side_ines", "Road Tax", tui.Conversation(INES_0),
    desc="A deserter is shaking down a pilgrim on the Charred Hillside.",
    steps=[rescue_step("side_ines", "Drive off the deserter robbing Ines, on "
                       "the Charred Hillside.", INES_1, copper=120,
                       reward={"Smoke Pellet": 1})]),
    area="Charred Hillside", giver=INES, rescue=True,
    hint="Someone is arguing loudly here.")

# ---------------------------------------------------------- Saltwind Coast
WICK_0 = [
    "A boy holds a net of fish behind his back. A poacher has an arrow on the string.",
    (POACHER, "The net. Slowly."),
    (WICK, "It's my mum's catch!"),
    (POACHER, "It's my catch now."),
    (CLEST, "Put the bow DOWN!"),
    (PINE_R, "Or don't. Then we do it for you."),
]
WICK_1 = [
    (WICK, "You saved the fish!"),
    (CLEST, "We saved YOU!"),
    (WICK, "Yeah. And the fish."),
    "Wick digs some coppers and a smooth green stone out of his pocket.",
    (PINE_R, "That's sea glass."),
    (CLEST, "It's TREASURE."),
]

_side(Quest(
    "side_wick", "The Fisher's Boy", tui.Conversation(WICK_0),
    desc="A poacher is robbing a boy on the Saltwind Coast.",
    steps=[rescue_step("side_wick", "Drive off the poacher robbing Wick, on "
                       "the Saltwind Coast.", WICK_1, copper=50,
                       reward={"Sea Glass": 1})]),
    area="Saltwind Coast", giver=WICK, rescue=True,
    hint="Someone is shouting for help here.")


# ================================================================ lookups

def side_quests(log):
    """The side quests in a QuestLog, in order."""
    return [log.quests[q.id] for q in SIDE_QUESTS if q.id in log.quests]


def spot_of(g, qid):
    """Where an area quest's giver stands (None until they've shown up)."""
    where = SIDE[qid]
    fixed = where.get("fixed")
    if fixed:
        spot = fixed(g)
        if spot is not None:
            st(g)["spots"][qid] = tuple(spot)
    return st(g)["spots"].get(qid)


def humans_ready(g, qid):
    """Rescues need their human enemy and the story's first human fight."""
    import combat
    enemy = SIDE_RESCUE[qid]["enemy"]
    unlocked = getattr(g, "humans_unlocked", None)
    return bool(enemy in combat.ENEMIES and unlocked and unlocked())


def available(g, qid):
    if SIDE[qid].get("rescue") and not humans_ready(g, qid):
        return False
    return g.quests[qid].state == "locked" and ready(g)


def givers_here(g):
    """Area quests whose giver stands on this patch."""
    if g.city:
        return []
    here = tuple(g.spot)
    return [q for q in side_quests(g.quests)
            if SIDE[q.id].get("area") == here[0]
            and spot_of(g, q.id) is not None
            and tuple(spot_of(g, q.id)) == here]


def place_quests(g, place):
    """City quests given at this place of the city you're in."""
    return [q for q in side_quests(g.quests)
            if SIDE[q.id].get("city") == g.city
            and SIDE[q.id].get("place") == place]


def local_active(g):
    """The active side quest of the area or city you're in, if any."""
    for q in side_quests(g.quests):
        if q.state != "active":
            continue
        where = SIDE[q.id]
        if g.city and where.get("city") == g.city:
            return q
        if not g.city and where.get("area") == g.world.area.name:
            return q
    return None


def notice_givers(g):
    """Tells you about quests in the area every time you arrive: the
    giver's hint when you step on their patch, a general nudge when you
    enter an area that has a quest somewhere else (once side quests are
    open). Returns the texts to show; asking again on the same patch gives
    nothing."""
    if g.city or not ready(g):
        return []
    s = st(g)
    here = tuple(g.spot)
    last = s.get("seen_at")
    if last is not None and tuple(last) == here:
        return []
    s["seen_at"] = here
    new_area = last is None or tuple(last)[0] != here[0]
    hints, elsewhere = [], False
    for q in side_quests(g.quests):
        where = SIDE[q.id]
        if where.get("area") != g.world.area.name:
            continue
        if not (available(g, q.id) or q.state == "active"):
            continue
        if where.get("rescue") and q.id in s["rescued"]:
            continue
        if where.get("rescue") and q.id not in s["spots"] and here in {
                tuple(v) for k, v in s["spots"].items() if k != q.id}:
            continue                # a rescue happens on a patch of its own
        if where.get("fixed"):
            spot = spot_of(g, q.id)
            if spot is None:
                continue
        elif q.id not in s["spots"]:
            s["spots"][q.id] = here
            spot = here
        else:
            spot = s["spots"][q.id]
        if tuple(spot) == here:
            hints.append(where.get("hint") or "Someone is here.")
        else:
            elsewhere = True
    if not hints and elsewhere and new_area:
        hints.append("Someone in this area needs you.")
    return hints


# Map marks: a dot on the patch where an area quest's giver stands (also
# where it is handed in), and a tint on the exit toward an area that has one.
MARK_WAITING = "#ffd23f"           # someone is waiting to talk (gold...
MARK_WAITING_ALT = "#ff4a3d"       # ...and red, taking turns as it fades)
MARK_ACTIVE = "#2fe0b0"            # in progress: hand it in here (green-blue)
FADE_SECONDS = 2.4                 # one fade in + out; the color swaps after
FADE_MIN = 0.12                    # dimmest the fading dot gets


def waiting_color(now):
    """The fading gold/red of a quest-begins dot at time `now` (seconds)."""
    cycle, phase = divmod(now / FADE_SECONDS, 1.0)
    light = FADE_MIN + (1 - FADE_MIN) * (0.5 - 0.5 * math.cos(2 * math.pi * phase))
    base = MARK_WAITING if int(cycle) % 2 == 0 else MARK_WAITING_ALT
    r, g, b = (int(base[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (round(r * light), round(g * light), round(b * light))


def quest_state_here(g, qid):
    """'waiting', 'active' or None for an area quest."""
    q = g.quests[qid]
    if q.state == "active":
        return "active"
    if q.state == "locked" and available(g, qid):
        return "waiting"
    return None


def map_marks(g, area, now=None):
    """(patch marks, exit colors) for the map of `area`. Patch marks are
    {(x, y): (count, color)}; exit colors {(x, y, side): color}. Cities
    are not on this map; city quests aren't marked. A waiting quest's dot
    fades gold/red with the clock (`now`, seconds); active ones are steady."""
    if now is None:
        now = time.monotonic()
    fade = waiting_color(now)
    patches = {}
    for q in side_quests(g.quests):
        where = SIDE[q.id]
        if where.get("area") != area.name:
            continue
        state = quest_state_here(g, q.id)
        spot = spot_of(g, q.id)
        if state is None or spot is None or tuple(spot)[0] != area.name:
            continue
        x, y = tuple(spot)[1:3]
        if not area.patch(x, y).seen:
            continue
        n, color = patches.get((x, y), (0, MARK_ACTIVE))
        patches[(x, y)] = (n + 1, fade if state == "waiting" or
                           color == fade else MARK_ACTIVE)
    marks = {pos: (min(n, 5), color) for pos, (n, color) in patches.items()}
    exits = {}
    for key, target in area.exits.items():
        states = {quest_state_here(g, q.id) for q in side_quests(g.quests)
                  if SIDE[q.id].get("area") == target}
        states.discard(None)
        if states:
            exits[key] = MARK_WAITING if "waiting" in states else MARK_ACTIVE
    return marks, exits


def note_viewed(g, qid):
    """Remember the side quest you last got or looked at in the journal;
    the Info panel's footer shows it."""
    if qid in SIDE and st(g).get("recent") != qid:
        st(g)["recent"] = qid


def footer_section(g):
    """(heading, body) for the Info footer's side quest, or None."""
    qid = st(g).get("recent")
    if qid not in SIDE:
        return None
    q = g.quests[qid]
    if q.state != "active":
        return None                 # nothing in progress: no side quest part
    return "Side Quest", "\n".join(filter(None, (q.title, q.now)))


def count_kill(g, enemy):
    """A won fight: hunt steps of active side quests count it."""
    for q in side_quests(g.quests):
        s = q.current
        if (q.state == "active" and isinstance(s, HuntStep)
                and s.enemy == enemy and _in(g, s.area)):
            kills = st(g)["kills"]
            kills[q.id] = kills.get(q.id, 0) + 1


# ================================================================ install

_namespaces = []
_ui = {"screen": None}



# ================================================================ gates
# Gate quests: a boss blocks the way into the next area, and the way stays
# shut until it is beaten. A hard stat check, aimed at ~65% for a ready
# party (Pine lv 3, points spent, armor) still on its starting weapon
# (owner's 100-bot run: 42% at HP 300, so HP is now 250). For now the quest's
# details are told in narration, not dialogue. DRAFT text.

GATE_BOSS = "Bandit Chief"
GATE_AREA, GATE_TO = "Lush Expanse", "Looming Forest"

GATE_ENEMY = {     # a human (coin, ambush warning) and a starred boss
    "accuracy": 92, "level": (4, 4), "hp": 250, "atk": 21, "defense": 4,
    "spd": 8, "evasion": 6, "sp": 50, "role": "BRU", "human": True,
    "starred": True, "rarity": "Uncommon", "skill": "Toll Collector",
    "kit": ["ambush", "enrage"], "coin": (60, 80),
    "drops": {"Old Coin": (1.0, 2)}, "gear": {"Sword": 0.5, "Leather Vest": 0.5},
    "desc": "BOSS. Runs the toll on the east road. Opens with a heavy blow; "
            "fights harder when hurt.",
}

EAST_ROAD_0 = [
    "Word at the Guild: the east road into the Looming Forest is shut.",
    "Bandits have turned a wagon across it and call it a toll gate. "
    "Their chief takes a silver a head, and the price goes up every time "
    "someone pays.",
    "Two men guard the chief. He opens with a heavy blow and "
    "fights harder once he's hurt.",
    "Go in ready: Pine levelled, Clest's points spent, a skill learned, "
    "something better than cloth on her back.",
]
EAST_ROAD_1 = [
    "The wagon is right where the Guild said, wheels in the air.",
    "The chief sits on the axle, counting someone else's coins. He looks "
    "up, then past them, at the road behind.",
    "Two men step out from behind the wagon. The chief stands.",
]
EAST_ROAD_2 = [
    "The chief goes down hard. His men scatter into the brush.",
    "The wagon gets dragged off the road. East, the trees close in: the "
    "Looming Forest.",
]


def at_east_road(g):
    """On the Lush Expanse's exit into the Looming Forest."""
    if g.city or g.world.area.name != GATE_AREA:
        return False
    here = (g.world.x, g.world.y)
    return any((x, y) == here for (x, y, _), to in g.world.area.exits.items()
               if to == GATE_TO)


def _skip_to_road(g):
    if at_east_road(g):
        return
    area = g.world.get(GATE_AREA)
    x, y = next((x, y) for (x, y, _), to in area.exits.items() if to == GATE_TO)
    g.go_to_patch(GATE_AREA, x, y)


def _skip_boss(g):
    g.east_road_beaten = True


EAST_ROAD = Quest(
    "east_road", "The East Road", tui.Conversation(EAST_ROAD_0),
    desc="Bandits hold the road to the Looming Forest. Beat their chief.",
    next="looming",
    steps=[
        Step("Go to the east road (the way from the Lush Expanse into the "
             "Looming Forest).", at_east_road, EAST_ROAD_1, skip=_skip_to_road),
        Step(f"Defeat the \u2605 {GATE_BOSS} on the east road.",
             lambda g: getattr(g, "east_road_beaten", False), EAST_ROAD_2,
             skip=_skip_boss),
    ])


def gate_open(g):
    """The Looming Forest is open once the chief is beaten, or for saves
    that were past this point before the gate existed."""
    q = g.quests
    if getattr(g, "east_road_beaten", False):
        return True
    try:
        return q["looming"].state != "locked" and q["east_road"].state != "active"
    except KeyError:
        return True


def _install_gate():
    import combat
    import humans
    combat.ENEMIES[GATE_BOSS] = dict(GATE_ENEMY)
    humans.WARNINGS[GATE_BOSS] = "The chief's men fan out around you..."
    have = {q.id for q in story.QUESTS}
    if EAST_ROAD.id not in have:
        story.QUESTS.append(EAST_ROAD)
    for q in story.QUESTS:
        if q.id == "honest_living":
            q.next = EAST_ROAD.id


def gate_fight(screen):
    """The boss fight on the east road (no free first hit: they see him)."""
    import inspect
    g = screen.game
    params = inspect.signature(screen.fight).parameters
    kw = {k: v for k, v in (("ambush", False),
                            ("opening", f"The {GATE_BOSS} blocks the road."))
          if k in params}
    result = screen.fight(GATE_BOSS, can_run=True, **kw)
    result = result[0] if isinstance(result, tuple) else result
    if result == "win":
        g.east_road_beaten = True
    return result

def install(game_module=None):
    """Add the quests to story.QUESTS and the speakers to story (once)."""
    have = {q.id for q in story.QUESTS}
    for q in SIDE_QUESTS:
        if q.id not in have:
            story.QUESTS.append(q)
    for name, sp in NPCS.items():
        setattr(story, f"SIDE_{name}", sp)
    if not getattr(questlib.QuestLog.__init__, "_side_wrapped", False):
        orig = questlib.QuestLog.__init__

        def __init__(self, *a, **kw):
            _patch_all()
            orig(self, *a, **kw)
        __init__._side_wrapped = True
        questlib.QuestLog.__init__ = __init__
    _install_city()
    _install_gate()
    from testcontent import worldfit
    worldfit.hook_worlds()


def apply(ns):
    if ns not in _namespaces:
        _namespaces.append(ns)


def _patch_all():
    for ns in _namespaces:
        if "Game" in ns and "GameScreen" in ns:
            _patch_classes(ns)


def _patch_classes(ns):
    Game, Screen = ns["Game"], ns["GameScreen"]
    if getattr(Game, "_side_patched", False):
        return
    Game._side_patched = True
    REBUILD = ns["REBUILD"]

    # ---- Game: the state, and kills for hunt steps
    g_init = Game.__init__

    def init(self, *a, **kw):
        self.east_road_beaten = False      # the gate before the Looming Forest
        g_init(self, *a, **kw)
        st(self)
        self.mods.add("travel.allowed", source="gate:east_road",
                      fn=lambda ok, ctx, g=self: ok and (
                          ctx.get("to") != GATE_TO or gate_open(g)))
        from testcontent import worldfit
        worldfit.install(self.world)     # areas fit together on the map
        from testcontent import world as test_world
        test_world.retune_world(self.world)   # progression enemy pools
    Game.__init__ = init

    g_victory = Game.register_victory

    def register_victory(self, enemy, drops):
        if getattr(drops, "credited", False):
            return
        result = g_victory(self, enemy, drops)
        count_kill(self, enemy)
        return result
    Game.register_victory = register_victory

    # ---- GameScreen: Talk, hints, F8
    s_menu = Screen.menu_options

    def menu_options(self):
        opts = s_menu(self)
        g = self.game
        if g.city or g.world.area.civilized:
            return opts
        talk = []
        road = g.quests["east_road"] if "east_road" in g.quests.quests else None
        if road is not None and road.state == "active" and road.step == 1 \
                and at_east_road(g):
            talk.append(self.gate(tui.Option(
                f"Fight the {GATE_BOSS}", lambda: _gate(self),
                desc=f"The {GATE_BOSS} blocks the road east.",
                details=GATE_ENEMY["desc"]), "talk"))
        for q in givers_here(g):
            who = SIDE[q.id]["giver"].name
            if SIDE[q.id].get("rescue"):
                if (q.state == "locked" and available(g, q.id)) or (
                        q.state == "active"
                        and q.id not in st(g)["rescued"]):
                    talk.append(self.gate(tui.Option(
                        "Step in", lambda q=q: _rescue(self, q.id),
                        desc=f"{who} needs help.",
                        details=q.desc), "talk"))
                continue
            if q.state == "locked" and available(g, q.id):
                talk.append(self.gate(tui.Option(
                    f"Talk to {who}", lambda q=q: _start(self, q.id),
                    desc=f"{who} wants a word.",
                    details=q.desc), "talk"))
            elif q.state == "active":
                talk.append(tui.Option(
                    f"Talk to {who}",
                    lambda q=q: self.play_convo(q.title, q.convo),
                    desc=f"Hear {who} out again.",
                    details=f"Current Objective\n\n{q.now}"))
        for o in talk:
            o.fade = True           # only the quest actions fade
        return talk + [tui.Separator()] + opts if talk else opts

    def _gate(screen):
        gate_fight(screen)
        return REBUILD

    def _start(screen, qid):
        screen.start_quest(qid)
        return REBUILD

    def _rescue(screen, qid):
        g = screen.game
        if g.quests[qid].state == "locked":
            screen.start_quest(qid)
        if rescue_fight(screen, qid) == "win":
            if qid not in st(g)["rescued"]:
                st(g)["rescued"].append(qid)
        return REBUILD
    Screen.menu_options = menu_options

    s_check = Screen.check_quests

    def check_quests(self):
        moved = s_check(self)
        for hint in notice_givers(self.game):
            tui.toast(self.scr, hint, border_color="yellow")
        return moved
    Screen.check_quests = check_quests

    s_skip = Screen.skip_quest

    def skip_quest(self):
        """F8: finish the side quest of the area or city you're in, as if
        it were played; anywhere else, the usual skip."""
        q = local_active(self.game)
        if q is None:
            return s_skip(self)
        q = self.game.quests.skip(q.id, self.game)
        self.game.quests.heard(q.title, q.convo)
        self.show_recipe_discoveries()
        tui.sfx("quest")
        tui.toast(self.scr, q.completion_message(skipped=True),
                  border_color="green")
        self.autosave()
        return True
    Screen.skip_quest = skip_quest

    s_walk = Screen.walk_city

    def walk_city(self):
        _ui["screen"] = self
        try:
            return s_walk(self)
        finally:
            _ui["screen"] = None
    Screen.walk_city = walk_city


def rescue_fight(screen, qid):
    """The rescue's fight. The human is busy with someone else, so it
    gets no free first hit. Returns "win", "lose", "run"..."""
    import inspect
    spec = SIDE_RESCUE[qid]
    params = inspect.signature(screen.fight).parameters
    kw = {k: v for k, v in (("ambush", False), ("opening", spec["opening"]))
          if k in params}
    result = screen.fight(spec["enemy"], can_run=True, **kw)
    return result[0] if isinstance(result, tuple) else result


# ---------------------------------------------------------------- cities

def _install_city():
    """Wrap city.run (on top of world.py's wrap): the places that give
    quests start and take them in, and the Guild Hall's board lists the
    city's commissions."""
    import city
    if getattr(city.run, "_side_wrapped", False):
        return
    orig_run = city.run

    def run(scr, game, *a, **kw):
        on_visit = kw.get("on_visit")
        places = dict(kw.get("places") or {})
        guild = places.get("guild")

        def visit(key):
            if on_visit and on_visit(key):
                return True
            if key == "guild":
                return False            # the board does it (below)
            return _visit_place(scr, game, key)

        def guild_place(s, g, key):
            if _guild_board(s, g, key):
                return
            if guild:
                guild(s, g, key)
            else:                       # no Guild Hall screen given
                tui.sfx("open")
                city.shop_screen(s, g, key, on_progress=kw.get("on_progress"))
        kw["on_visit"] = visit
        if guild is not None or any(
                SIDE[q.id].get("place") == "guild" for q in SIDE_QUESTS):
            places["guild"] = guild_place
        kw["places"] = places
        return orig_run(scr, game, *a, **kw)
    run._side_wrapped = True
    run._world_wrapped = getattr(orig_run, "_world_wrapped", False)
    city.run = run


def _screen():
    return _ui["screen"]


def _hand_in(g, q):
    s = q.current
    if (q.state == "active" and isinstance(s, DeliverStep)
            and s.city == g.city and s.can_hand_in(g)):
        if q.id not in st(g)["handed"]:
            st(g)["handed"].append(q.id)
        screen = _screen()
        if screen:
            screen.check_quests()
        else:
            g.quests.check(g)
        return True
    return False


def _visit_place(scr, g, key):
    """A place that gives a quest: start it, or hand it in. True if the
    visit was the quest's (the shop doesn't open)."""
    for q in place_quests(g, key):
        if q.state == "locked" and available(g, q.id):
            screen = _screen()
            if screen:
                screen.start_quest(q.id)
            else:
                g.quests.start(q.id, g)
            return True
        if _hand_in(g, q):
            return True
    return False


def _guild_board(scr, g, key):
    """The Guild Hall's board in a city with commissions. False if this
    city has none to show (the original board runs)."""
    mine = place_quests(g, "guild")
    if not mine:
        return False
    for q in mine:
        if _hand_in(g, q):
            return True
    offers = [q for q in mine if q.state == "locked" and available(g, q.id)]
    if not offers:
        return False
    opts = [tui.Option(SIDE[q.id]["board"], lambda i=i: -10 - i,
                       desc=SIDE[q.id]["board_desc"])
            for i, q in enumerate(offers)]
    opts.append(tui.Option("Back", lambda: -2))
    pick = tui.Menu(scr, 4, 4, 44, len(opts) + 2, opts, title="Quest Board",
                    border_color="yellow", escape_returns=-2,
                    desc_panel=None).run()
    if isinstance(pick, int) and 0 <= -10 - pick < len(offers):
        qid = offers[-10 - pick].id
        screen = _screen()
        if screen:
            screen.start_quest(qid)
        else:
            g.quests.start(qid, g)
    return True
