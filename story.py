"""
story.py - the story's content: speakers, conversations and quests.

Writing rules for conversations (see tui.Conversation):
    a plain string          narration, centered
    (speaker, "text")       someone talking (Pine left, Clest right)
    "¥" in text             a pause (not shown)

A quest's steps add lines to its conversation as they get done, so the
talk picks up where it left off. Add a quest to QUESTS and start it from
game code with game_screen.start_quest("id").
"""

import tui
from quests import Quest, QuestMod, Step

PINE = tui.Speaker("Pine", side="left", color="cyan")      # Keeper
CLEST = tui.Speaker("Clest", side="right", color="yellow")  # Seeker

OPENING = tui.Conversation([
    "An adventurer pair walks down the city streets, the sunset casting "
    "a warm orange on everything.",
    (PINE, "Shithead, I'm saying, we don't have money!"),
    "This is Pine, an extremely rare male Keeper.",
    (CLEST, "We DO have money! I saw it! You still have a few coins in there!"),
    "And this is Clest, another extremely rare creature: a female Seeker.",
    (PINE, "That's the last few coins we have! We need to buy you a weapon "
           "because you lost your previous dagger!"),
    (CLEST, "And that's MY fault? You're supposed to be keeping it! "
            "You're the KEEPER here!"),
    (PINE, "Good point.¥"),
    (PINE, "And since I'm the keeper, I get to choose what I do with our money."),
    (CLEST, "NOOOOO I WANNA EAT FOOD¥"),
    # DRAFT from here on - rewrite freely
    # Pine: deadpan, goes out of his way to be sarcastic. His praise is
    # sometimes real, sometimes not - it should be hard to tell which.
    "Pine buys a dagger anyway. The cheapest one on the stall.",
    (PINE, "There. Five copper left. We're rich."),
    (CLEST, "Five copper doesn't even buy BREAD.¥"),
    (PINE, "Then it's a good thing we're not buying bread."),
    (PINE, "We camp in the meadow tonight. I'll cook."),
    (CLEST, "Cook WHAT?"),
    (PINE, "Something. You'll love it.¥ Probably."),
    "They leave the city behind, into the meadow.",
])

# ---- quest modifiers

def _wood_only(allow, ctx):
    """Foraging for Materials turns up only Wood."""
    if ctx.get("activity") == "forage" and ctx.get("target") == "Material":
        return lambda item: item == "Wood"
    return allow


def _never_empty(share, ctx):
    """...and never comes back with nothing."""
    if ctx.get("activity") == "forage" and ctx.get("target") == "Material":
        return 0.0
    return share


def _wood_sure(chance, ctx):
    return 1.0 if ctx.get("item") == "Wood" and \
        ctx.get("activity") == "forage" else chance


def _first_hunt(value, ctx):
    """Hunting where Grass Sprites live: a Grass Sprite, guaranteed."""
    if ctx.get("activity") != "hunt" or \
            "Grass Sprite" not in ctx.get("enemies", ()):
        return value
    return 1.0 if ctx.get("enemy") == "Grass Sprite" else 0.0


def _three_bulbs(drops, ctx):
    """A beaten Grass Sprite drops at least 3 bulbs."""
    if ctx.get("enemy") != "Grass Sprite":
        return drops
    return dict(drops, **{"Grass Sprite Bulb":
                          max(3, drops.get("Grass Sprite Bulb", 0))})


def block(*actions):
    """Grey out actions (explore, forage, hunt) while this step is on."""
    return QuestMod("block " + "/".join(actions), "action.allowed",
                    fn=lambda ok, ctx: False if ctx.get("action") in actions
                    else ok)


def only(*actions):
    """Grey out everything except these actions while this step is on.
    Actions: explore forage hunt travel camp map inventory status
    status.clest status.pine, and forage.<class> for each Forage choice
    (forage.material, forage.food...). The Journal always stays open."""
    keep = set(actions) | {"journal"}
    return QuestMod("only " + "/".join(actions), "action.allowed",
                    fn=lambda ok, ctx: ok if ctx.get("action") in keep
                    else False)


def _no_fights_foraging(chance, ctx):
    return 0.0 if ctx.get("activity") == "forage" else chance


# while gathering wood (step mods: off once the step is done)
WOOD = [QuestMod("wood only", "forage.allow", fn=_wood_only),
        QuestMod("wood never empty", "find.nothing", fn=_never_empty),
        QuestMod("wood sure", "find.chance", fn=_wood_sure),
        QuestMod("wood in peace", "encounter.chance",
                 fn=_no_fights_foraging),
        only("forage", "forage.material")]

SURE_SPRITE = QuestMod(
    "sure sprite", "encounter.chance", fn=_first_hunt,
    # gone at the first Grass Sprite met, hunting or not
    ends=lambda kind, d: kind == "encounter" and d["enemy"] == "Grass Sprite")

SURE_BULBS = QuestMod(
    "sure bulbs", "combat.drops", fn=_three_bulbs,
    ends=lambda kind, d: kind == "drop" and d["enemy"] == "Grass Sprite"
    and d["drops"].get("Grass Sprite Bulb", 0) > 0)

# ================================================= The Bet

# on the way to the pond: every other patch can be picked on the map, but
# not travelled to
POND_ONLY = QuestMod(
    "pond only", "travel.allowed",
    fn=lambda ok, ctx: ok and ctx.get("to") == ctx.get("pond"))
# In talks with NPCs, Clest and Pine both sit on the right, NPCs on the left.
PINE_R = tui.Speaker("Pine", side="right", color="cyan")
KROY = tui.Speaker("Kroy", side="left", color="red")       # a Seeker
MIA = tui.Speaker("Mia", side="left", color="magenta")     # his Keeper

BET_START = tui.Conversation([
    (CLEST, "Pine... my mouth still tastes like radish."),
    (PINE, "Mm. Good, right?"),
    (CLEST, "I want something sweet. Anything. Please."),
    (PINE, "Well, you can boil muddle residue. The water cooks off and it "
           "gets all thick and sweet."),
    (CLEST, "...The brown sludge? The stuff the mud sprites leave in the "
            "ponds?"),
    (PINE, "Muddle. And yeah, basically cake once it's done."),
    "Clest ignores the Muddle overcorrection. It was close enough.",
    (CLEST, "\"Basically\" is doing a LOT of work there."),
    (PINE, "It IS doing all the work. You literally just have to let it "
           "boil a while. I swear..."),
    (CLEST, "...Fine. Where do we get it?"),
    (PINE, "There's a pond right next to us. Come on."),
])

BET_POND = [
    "Someone's already crouched by the water: a Seeker with a sword slung "
    "over his back, and a Keeper beside him with a pack so tidy it looks "
    "ironed.",
    (KROY, "Oh, hey! Didn't think anyone else came out this way."),
    (MIA, "Kroy, wait. Look at them."),
    "Mia steps right past Pine, like he isn't there, and leans in toward "
    "Clest, who has a basic Dagger sheathed by her waist.",
    (MIA, "...Is that your Keeper? Him?"),
    (PINE_R, "Unfortunately for everyone, yes."),
    (MIA, "Oh, that's... huh. I didn't know they let boys do that."),
    (CLEST, "Trust me, nobody let him. He just won't stop doing it."),
    (PINE_R, "Thanks, Clest. That really helps."),
    "Clest didn't quite understand why Pine became sarcastic. She was "
    "defending him.",
    (KROY, "Haha, no need to be embarrassed. It's just, you know. Keeping's "
           "more of a girl thing, right? You need specific qualities for it."),
    (MIA, "Patience. Memory. Taking care of someone properly."),
    (PINE_R, "Funny, I've been practicing all three on her for years."),
    (MIA, "Then let's see it. You two are here to poke around, aren't you? "
          "Same as us."),
    (MIA, "By four this afternoon, whoever knows this place better wins."),
    (KROY, "Oh, I like that. Mia, I like that a lot."),
    (MIA, "If we win, YOU say it out loud. \"A woman makes the better "
          "Keeper.\""),
    (PINE_R, "...Sure. And if we win, 1 silver. You look like you have tons "
             "of silver."),
    "Kroy flashes a nervous look at Mia.",
    (KROY, "Uh..."),
    (MIA, "We do."),
    (MIA, "And what are you gambling away, exactly?"),
    (PINE_R, "Her dessert."),
    (CLEST, "My WHAT?"),
    (PINE_R, "The mud cake we haven't made yet. She's been looking forward "
             "to it all morning."),
    (CLEST, "PINE. THAT'S MY DESSERT. YOU CAN'T BET MY DESSERT."),
    (PINE_R, "Then I'd explore pretty fast, if I were you."),
    (MIA, "Wait, I offer 1 silver for a measly Mud Cake? What kind of--"),
    (PINE_R, "What? I'm the inferior Keeper, aren't I? Nobody bets on the "
             "losing horse unless it pays more. Those are the odds."),
]

_NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven",
            "eight", "nine", "ten", "eleven", "twelve"]


def _say_number(n):
    return _NUMBERS[n] if n < len(_NUMBERS) else str(n)


def _direction(dx, dy):
    """Where (dx, dy) is from the pond, in words."""
    ns = "north" if dy < 0 else "south" if dy > 0 else ""
    ew = "east" if dx > 0 else "west" if dx < 0 else ""
    if not ns and not ew:
        return "right here"
    if ns and ew and abs(abs(dx) - abs(dy)) > 1:
        ns = ns if abs(dy) > abs(dx) else ""
        ew = ew if abs(dx) >= abs(dy) else ""
    return "up " + ns + ew if ns == "north" else \
        "down " + ns + ew if ns == "south" else "out " + ew


def _pine_report(g):
    """Pine's line about what they found: a few things and where."""
    feats = g.features()
    _, px, py = g.pond
    patches = {xy for xy, _ in feats}
    seen, bits = set(), []
    # the far-off finds first; the pond itself only if there's nothing else
    for (x, y), thing in sorted(feats, key=lambda f: (
            abs(f[0][0] - px) + abs(f[0][1] - py)), reverse=True):
        if (x, y) == (px, py) and len(bits) and len(patches) > 1:
            continue
        if thing in seen:
            continue
        seen.add(thing)
        bits.append(f"{thing} {_direction(x - px, y - py)}")
        if len(bits) == 3:
            break
    if not bits:
        return (PINE_R, "There's... stuff. Around. Somewhere.")
    listed = bits[0] if len(bits) == 1 else \
        ", ".join(bits[:-1]) + ", and " + bits[-1]
    return (PINE_R, f"There's {listed}, across the "
                    f"{_say_number(len(patches))} patches surrounding "
                    f"this one.")


def bet_ending(g):
    """The 4 PM talk: always a draw; the middle depends on how they did."""
    area = g.world.get("Lush Expanse")
    explored = sum(1 for row in area.grid for p in row if p.explores)
    went = (f"We went through {_say_number(explored)}." if explored
            else "We went through... none, actually.")
    did_well = len(g.features()) >= g.BET_GOAL
    lines = [
        "The two groups return to the pond. Kroy and Mia seem quite pleased "
        "with themselves.",
        (KROY, "Alright, alright! You ready? Because this patch right here? "
               "We know EVERYTHING about it. Every sprite, every root, how "
               "deep the pond goes..."),
        (MIA, "All of it. Down to the last shell."),
        (CLEST, "...This patch. As in, one patch?"),
        (KROY, "The best patch!"),
        (PINE_R, went),
        _pine_report(g),
        (MIA, "But you barely know anything about any of them."),
        (PINE_R, "And you don't know where any of them are."),
        "Neither side has much to say to that.",
        (KROY, "So... wait. Who won?"),
        (MIA, "Sigh. ...Nobody, Kroy. It's a draw."),
    ]
    if did_well:
        lines += [
            (MIA, "You covered a lot more ground than I thought you would."),
            (MIA, "For a man."),
            (PINE_R, "I'll take that."),
            (KROY, "She never says stuff like that. Mia, you NEVER say stuff "
                   "like that."),
            (MIA, "Be quiet, Kroy."),
        ]
    else:
        lines += [
            (KROY, "Ha! That's basically a win for us, then."),
            (MIA, "It's a draw, Kroy."),
            (MIA, "...Barely, but it's a draw."),
            "Pine remains silent. Clest notices and moves to stand beside "
            "him.",
            (CLEST, "Hmph. Barely still counts."),
        ]
    lines += [
        (MIA, "Keep your dessert, little Seeker. You earned it."),
        (CLEST, "I WAS GOING TO."),
        (MIA, "And keep him around. He's... less useless than he looks."),
        (PINE_R, "Wow. Nicest thing I've heard all week."),
        "Kroy waves as the pair leave. Mia doesn't look back once.",
        "...",
        "After they're gone...",
        (PINE, "Okay, now, on to that Muddle Residue of yours."),
    ]
    return lines


BET_COOKED = [
    "Back at camp, Pine puts the Muddle Residue over the fire. He lets it "
    "boil for a long while, occasionally stirring it as the water slowly "
    "cooks away. Eventually, it thickens into a dark, sticky mixture that "
    "smells almost like caramel.",
    (PINE, "See? Told you. Mud cake."),
]

BET_EATEN = [
    (CLEST, "...Oh. Oh, it's actually sweet."),
    "Pine smirks a little.",
    (PINE, "I told you so."),
    (CLEST, "You almost gambled this away, though."),
    (PINE, "And we kept it, didn't we?"),
    (CLEST, "...Well, you're right."),
]

# ------------------------------------------------ A Silver in Debt
TRADER = tui.Speaker("Trader", side="left", color="yellow")


def silver_start(g):
    import lotus
    q = g.quests["silver_debt"]
    q.convo.add([
        "Clest finishes the last of her mud cake.",
        (CLEST, "Pine."), (PINE, "Mm?"),
        (CLEST, "How much money do we have now?"),
        (PINE, lotus.money(g.copper) + "."),
        (CLEST, "..."),
        (CLEST, "STILL?!" if g.copper == 5 else
                 "THAT'S IT?!" if g.copper < 5 else
                 "Oh. That's more than I thought."),
        (PINE, "What exactly have we done that would have made us richer?"
               if g.copper <= 5 else "Don't spend it all in your head just yet."),
        (CLEST, "I've been risking my life out here!"),
        (PINE, "Very charitable of you."), (CLEST, "UGH."),
        (PINE, "Speaking of which, we should probably get stronger before you start risking it against something bigger."),
        (CLEST, "Oh! Finally! Are you getting me a better weapon?"),
        (PINE, "No. We're getting me a Lotus."),
        (CLEST, "...How come YOU get something?"),
        (PINE, "Do you even know what a Lotus is?"),
        (CLEST, "..."), (PINE, "Right. Let's head back to the city."),
    ])


def silver_arrival(g):
    import lotus
    return [
        (CLEST, "So how much does a Lotus cost?"),
        (PINE, f"{lotus.money(lotus.price(g)).capitalize()} for a day."),
        (CLEST, f"And we have {lotus.money(g.copper)}."),
        (PINE, "Very good."),
        (CLEST, "Pine, seriously. How are we going to afford that?"
                if g.copper < lotus.price(g) else "So we can afford that."),
        (PINE, "We'll borrow some. Come on." if g.copper < lotus.price(g)
               else "I'd rather keep our own money for supplies. Let's borrow the rent."),
    ]


SILVER_TRADER = [
    (TRADER, "Welcome! Buying or selling?"),
    (PINE_R, "Neither, actually. We were hoping to borrow a silver."),
    (TRADER, "..."), (TRADER, "You're adventurers?"), (PINE_R, "Yes."),
    "The trader looks at Clest, then at Pine.",
    (TRADER, "And she's the Seeker?"), (CLEST, "Yup!"),
    (TRADER, "...Huh."), (PINE_R, "Anyway. The silver?"),
    (TRADER, "Tell you what. Bring me whatever you find out there. I'll buy anything of decent value."),
    (PINE_R, "And you'll lend us the silver?"),
    (TRADER, "Sure. Just don't make me regret it."),
    (CLEST, "THANK YOU!"),
    (PINE_R, "You're thanking him like he gave it to us."),
    (TRADER, "I don't normally lend money to strangers, you know."),
    (PINE_R, "Ah. Then your generosity is greatly appreciated."),
    "The trader looks at Pine for a moment, unsure whether he's being sarcastic.",
    (TRADER, "...Just make sure you pay me back."),
    (CLEST, "WE WILL!"),
]


def silver_visit_start(g):
    g.silver_trader_visits = g.city_visits.get("trader", 0)


def silver_loan(g):
    import lotus
    g.copper += lotus.SILVER
    g.debts["Merchandise Trader"] = g.debts.get("Merchandise Trader", 0) + lotus.SILVER


def silver_pause(g):
    import lotus
    lotus.pause_rental(g)
    g.silver_lotus_visits = lotus.state(g).get("visits", 0)


def silver_rented(g):
    import lotus
    return bool(g.city and lotus.active(g) and
                lotus.state(g).get("visits", 0) > g.silver_lotus_visits)


def silver_finish(g):
    import lotus
    lotus.resume_rental(g)


def lotus_only(*services):
    return QuestMod("lotus only " + "/".join(services), "lotus.service.allowed",
                    fn=lambda ok, ctx: ok and ctx.get("service") in services)


def no_lotus():
    return QuestMod("lotus locked", "city.place.allowed",
                    fn=lambda ok, ctx: ok and ctx.get("place") != "lotus")


def spent_first_points(g):
    import weapons
    return sum(g.clest.attrs.values()) >= (len(weapons.ATTRS) * weapons.START_ATTR
                                         + weapons.POINTS_PER_LEVEL)


SILVER_INSIDE = [
    "Clest looks around while Pine sets down their belongings.",
    (CLEST, "So... what now?"), (PINE, "Hand me some of the things we've gathered."),
    (CLEST, "What for?"), (PINE, "I'm going to consume them."),
    (CLEST, "..."), (CLEST, "You're going to eat a piece of WOOD?"),
    (PINE, "Consume. Not eat."), (CLEST, "What's the difference?"),
    (PINE, "Quite a lot, actually."),
    (PINE, "Materials help Keepers grow stronger. The ones I haven't consumed before are particularly useful."),
    (CLEST, "So we just gather a bunch of wood and give it all to you?"),
    (PINE, "No. The more I consume of the same thing, the less I get out of it."),
    (PINE, "Eventually, it won't help me at all."),
    (CLEST, "Ohhh. So we need to find different things."),
    (PINE, "Look at you. Learning."), (CLEST, "I am going to hit you."),
]


SILVER_LEVEL = [
    (PINE, "There we go."), (CLEST, "Do you feel stronger?"),
    (PINE, "A bit."), (CLEST, "Good for you."), (PINE, "And you."),
    (CLEST, "Huh?"), (PINE, "Come here."),
    (CLEST, "Am I getting something?"), (PINE, "Yes."), (CLEST, "FINALLY."),
    (PINE, "There are four things we can work on for you. Brutality, Dexterity--"),
    (CLEST, "Brutality."), (PINE, "I haven't explained them all yet."),
    (CLEST, "I like that one."), (PINE, "Of course you do."),
    (PINE, "Anyway, Brutality is force. Dexterity is precision and quickness. Vitality lets you take more punishment, and Tenacity lets you keep fighting longer."),
    (PINE, "What we develop should depend on how you want to fight."),
    (CLEST, "So I get to choose?"), (PINE, "Unfortunately, yes."),
]


SILVER_END = [
    (CLEST, "Hehehe."), (PINE, "What?"),
    (CLEST, "So if YOU get stronger, I get stronger?"),
    (PINE, "That's the idea."),
    (CLEST, "Then we're going to make you consume EVERYTHING."),
    (PINE, "Within reason."), (CLEST, "EVERYTHING, PINE."),
    (PINE, "Wonderful."), (PINE, "Now, about that silver we owe..."),
]


QUESTS = [
    Quest("opening", "Starting Out", OPENING, next="bet",
          desc="A new dagger, five copper, and nothing to eat.",
          mods=[SURE_SPRITE, SURE_BULBS, block("travel")],
          steps=[
              Step("Gather wood for a camp (Forage: Material).",
                   lambda g: g.bag.count("Wood") >= g.CAMP_WOOD, [
                       (PINE, "Alright! That's enough wood."),
                       (CLEST, "Ugh"),
                       (PINE, "What, don't complain. It was you that lost "
                              "your dagger earlier--"),
                       (CLEST, "Shut up. I know."),
                   ], mods=WOOD),
              # (the camp step: everything but Build Camp is greyed out)
              Step("Set up camp.",
                   lambda g: bool(g.camps), [
                       (PINE, "Phew. Well, that took unnecessarily long. "
                              "Hungry yet?"),
                       (CLEST, "...I hate you. You have no idea."),
                       (PINE, "I do have an idea, you think you're the only "
                              "one starving?"),
                       (PINE, "Let's go. We hunt grass sprites now."),
                       (CLEST, "What."),
                       (PINE, "Yes. Let's just go, oh my heavens."),
                   ], mods=[only("camp")]),
              Step("Equip the dagger (Status: Clest).",
                   lambda g: g.equipment["Clest"].get("Weapon") == "Dagger",
                   [], mods=[only("status", "status.clest")]),
              Step("Get 3 Grass Sprite Bulbs (Hunt).",
                   lambda g: g.bag.count("Grass Sprite Bulb") >= 3, [
                       (CLEST, "Ugh... is this really edible?"),
                       (PINE, "What, you've never eaten these before?"),
                       (CLEST, "..."),
                       (PINE, "I assure you, it is not that bad."),
                   ], mods=[only("hunt")]),
              Step("Cook the bulbs at camp.",
                   lambda g: g.cooked.get("Toasted Radish", 0) >= 1, [
                       (PINE, "Here. I like to call it toasted radish."),
                       "Clest looks dubiously at Pine and the three "
                       "slightly charred green chunks.",
                   ], mods=[only("camp")]),
              Step("Feed Clest a Toasted Radish (Inventory).",
                   lambda g: g.ate("Clest", "Toasted Radish") > 0, [
                       "Reluctantly, she eats.",
                       (CLEST, "I hate... that it really tastes like radish."),
                       (PINE, "Heh, you're welcome."),
                   ], mods=[only("inventory")]),
          ]),
    # ------------------------------------------------ A Bet in the Lush Expanse
    Quest("bet", "The Bet", BET_START, next="silver_debt",
          desc="Mud cake, and a bet with Kroy and Mia.",
          steps=[
              Step("Travel to the pond next door.",
                   lambda g: (g.world.area.name, g.world.x, g.world.y)
                   == g.pond and not g.city,
                   BET_POND, on_done=lambda g: g.start_bet(),
                   mods=[POND_ONLY]),
              Step(lambda g: f"Discover {g.BET_GOAL} features about the "
                             f"Lush Expanse before 4 PM "
                             f"({len(g.features())}/{g.BET_GOAL}).",
                   lambda g: g.bet_over(), bet_ending,
                   # 4 PM: both groups meet back at the pond
                   on_done=lambda g: (g.bet.update(done=True),
                                      g.to_pond())),
              Step("Gather some Muddle Residue, then cook it at camp.",
                   lambda g: g.cooked.get("Mud Cake", 0) > 0, BET_COOKED),
              Step("Feed Clest the Mud Cake (Inventory).",
                   lambda g: g.ate("Clest", "Mud Cake") > 0, BET_EATEN),
          ]),
    Quest("silver_debt", "A Silver in Debt", tui.Conversation([]),
          desc="Borrow a silver and learn how to grow stronger together.",
          on_start=silver_start, on_finish=silver_finish,
          mods=[QuestMod("tutorial rental pause", "lotus.pause_on_rent",
                         fn=lambda value, ctx: True)],
          steps=[
              Step("Return to the City.", lambda g: g.city == "The City",
                   silver_arrival, mods=[no_lotus()]),
              Step("Visit the Merchandise Trader to borrow 1 silver.",
                   lambda g: g.city_visits.get("trader", 0) > g.silver_trader_visits,
                   SILVER_TRADER, mods=[no_lotus()], on_start=silver_visit_start,
                   on_done=silver_loan),
              Step("Rent a Lotus.", silver_rented, SILVER_INSIDE,
                   on_start=silver_pause, mods=[lotus_only("Consume", "Leave")]),
              Step("Consume materials until Pine reaches Level 2.",
                   lambda g: g.pine.level >= 2, SILVER_LEVEL,
                   mods=[lotus_only("Consume", "Leave")]),
              Step("Allocate Clest's first 3 attribute points (Lotus: Attributes).",
                   spent_first_points, SILVER_END,
                   mods=[lotus_only("Attributes", "Leave")]),
          ]),
]

FIRST_QUEST = "opening"     # starts on a fresh game
