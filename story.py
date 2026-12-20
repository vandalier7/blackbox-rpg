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

# (personalize() swaps in the weapon picked at New Game)
OPENING_BUY = "Pine buys a dagger anyway. The cheapest one on the stall."

# Voices (owner's story, 2026-12-18; see lore-voices in project notes):
# Clest - blunt and guarded with strangers, proud, quick-tempered, never
#   shows fear; with Pine she teases and gets dramatic. Lonely
#   underneath. Knows the wilds: hunting, fire, tracks.
# Pine - easygoing, dry and deadpan, plays dumb ("Was I?"), bluffs
#   being tough. Soft underneath, and quietly devoted to her.
# DRAFT dialogue pass (owner-approved direction 2026-12-18): they talk
#   past each other, cut in with And/But/Hey, trail off in ellipses.
#   Condensed 2026-12-18 at the owner's request.
OPENING = tui.Conversation([
    "An adventurer pair walks down the city streets, the sunset turning "
    "everything orange.",
    (PINE, "Shithead. We don't have money."),
    (CLEST, "Huh? You've got coins. I heard 'em."),
    (PINE, "Those are for your weapon. Since you lost your dagger--"),
    (CLEST, "I didn't lose it. It's...\u00a5 stuck in a boar."),
    (PINE, "...In a boar."),
    (CLEST, "It ran. Fast, for something with a knife in it."),
    "Pine, an extremely rare male Keeper. Clest, an extremely rare female "
    "Seeker.",
    (PINE, "So you lost it."),
    (CLEST, "No. The boar has it."),
    OPENING_BUY,
    (CLEST, "...It's balanced wrong."),
    (PINE, "It's the cheapest one."),
    (CLEST, "I know. But it's still...\u00a5 wrong."),
    (PINE, "Was that a thank you?"),
    (CLEST, "What? No. That was an assessment."),
    (PINE, "Mhm. Five copper left. We camp in the meadow tonight. I'll "
           "cook."),
    (CLEST, "...Cook what?"),
    (PINE, "Something. You'll like it.\u00a5 Probably."),
    (CLEST, "\"Probably.\" ...I pick the fire spot. Yours always smokes."),
    (PINE, "Yes, boss."),
    "They leave the city behind, into the meadow.",
    (CLEST, "Trees have more wood. Don't bother looking in ponds."),
])

# ---- the first weapon (picked at New Game)

# how each starting weapon is named in running text, and how she carries it
WEAPON_TEXT = {
    "Dagger": ("a dagger", "a basic Dagger sheathed by her waist"),
    "Sword": ("a sword", "a basic Sword sheathed at her hip"),
    "Dual Blades": ("a pair of dual blades",
                    "a pair of basic Dual Blades sheathed at her hips"),
    "Greatsword": ("a greatsword", "a basic Greatsword strapped across her back"),
    "Axe": ("an axe", "a basic Axe hanging from her belt"),
    "Hammer": ("a hammer", "a basic Hammer hanging from her belt"),
    "Spear": ("a spear", "a basic Spear resting on her shoulder"),
    "Staff": ("a staff", "a basic Staff in hand"),
    "Bow": ("a bow", "a basic Bow slung over her shoulder"),
}


def weapon_of(g):
    return getattr(g, "starting_weapon", "Dagger")


def weapon_text(weapon):
    return WEAPON_TEXT.get(weapon, (f"a {weapon.lower()}",
                                    f"a basic {weapon} at her side"))


def personalize(log, weapon):
    """A new game's quest log: the opening buys the weapon picked at New
    Game instead of a dagger. (Saved talks keep their own lines.)"""
    if weapon == "Dagger":
        return
    convo = log["opening"].convo
    a_weapon = weapon_text(weapon)[0]
    convo.lines = [(sp, f"Pine buys {a_weapon} anyway. The cheapest one on the stall.")
                   if text == OPENING_BUY else (sp, text)
                   for sp, text in convo.lines]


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
    (CLEST, "...My mouth still tastes like radish."),
    (PINE, "It was radish."),
    (CLEST, "It was a bulb. ...Shut up. I want something sweet."),
    (PINE, "Sweet...¥ Muddle residue. Boil it down, it gets thick and "
           "sweet. Like cake."),
    (CLEST, "...The sludge? From the mud sprites?"),
    (PINE, "Muddle sprites."),
    (CLEST, "Same thing."),
    (PINE, "It is not-- ...okay, it's a little the same."),
    (CLEST, "And that's cake."),
    (PINE, "...Cake-ish."),
    (CLEST, "Cake-ish."),
    (PINE, "You've eaten worse. There's a pond right next to us. Come on."),
    (CLEST, "...Fine."),
])


def bet_pond(g):
    """Meeting Kroy and Mia; Mia notices Clest's weapon."""
    return [line.replace("a basic Dagger sheathed by her waist",
                         weapon_text(weapon_of(g))[1])
            if isinstance(line, str) else line for line in BET_POND]


BET_POND = [
    "Someone's already crouched by the water: a Seeker with a sword on his "
    "back, and a Keeper beside him with a pack so tidy it looks ironed.",
    (KROY, "Oh, hey! Didn't think anyone else came out this way."),
    (CLEST, "...Who's asking?"),
    "Mia steps right past Pine, like he isn't there, and leans in toward "
    "Clest, who has a basic Dagger sheathed by her waist.",
    (MIA, "...Is that your Keeper? Him?"),
    (PINE_R, "Unfortunately for everyone, yes."),
    (MIA, "Huh. I didn't know they let boys do that."),
    (CLEST, "Nobody let him. He just won't stop."),
    (PINE_R, "Thanks, Clest. Really helpful."),
    (KROY, "Keeping's more of a girl thing, right? You need the qualities."),
    (MIA, "Patience. Memory. Taking care of someone properly."),
    (PINE_R, "Funny. I've been practicing all three on her for years."),
    (MIA, "Then prove it. By four this afternoon, whoever knows this place "
          "better wins. If we win, you say it out loud: \"A woman makes "
          "the better Keeper.\""),
    (PINE_R, "...Sure. And if we win, one silver. You look like you've got "
             "tons of it."),
    (MIA, "We do. ...What are YOU gambling?"),
    (PINE_R, "Her dessert."),
    (CLEST, "My WHAT?"),
    (PINE_R, "The mud cake we haven't made yet."),
    (CLEST, "Pine. That's MY dessert. You can't bet my--"),
    (PINE_R, "Then I'd explore fast, if I were you."),
    (MIA, "One silver against a measly Mud Cake? What kind of--"),
    (PINE_R, "I'm the inferior Keeper, aren't I? Nobody bets on the losing "
             "horse unless it pays more. Those are the odds."),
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
        "The two groups return to the pond. Kroy and Mia look very pleased "
        "with themselves.",
        (KROY, "You ready? Because this patch right here? We know "
               "EVERYTHING about it. Every sprite, every root, how deep "
               "the pond goes..."),
        (MIA, "Down to the last shell."),
        (CLEST, "...This patch. One patch."),
        (KROY, "The best patch!"),
        (PINE_R, went),
        _pine_report(g),
        (MIA, "...But you barely know anything about any of them."),
        (PINE_R, "And you don't know where any of them are."),
        "Neither side has much to say to that.",
        (KROY, "So... who won?"),
        (MIA, "...Nobody, Kroy. It's a draw."),
    ]
    if did_well:
        lines += [
            (MIA, "You covered more ground than I thought you would. "
                  "...For a man."),
            (PINE_R, "I'll take it."),
            (KROY, "She never says stuff like that. You NEVER say stuff "
                   "like that."),
            (MIA, "Be quiet, Kroy."),
        ]
    else:
        lines += [
            (KROY, "Ha! So we won."),
            (MIA, "It's a draw, Kroy. ...Barely."),
            "Pine says nothing. Clest steps up beside him.",
            (CLEST, "Hmph. Barely still counts."),
        ]
    lines += [
        (MIA, "Keep your dessert, little Seeker. You earned it."),
        (CLEST, "I was going to."),
        (MIA, "And keep him around. He's less useless than he looks."),
        (PINE_R, "Wow. Nicest thing I've heard all week."),
        "Kroy waves as the pair leave. Mia doesn't look back once.",
        (CLEST, "...Hey. What she said about you."),
        (PINE, "Hm? What?"),
        (CLEST, "...Never mind."),
        (PINE, "Okay. Now, about that Muddle Residue."),
    ]
    return lines


BET_COOKED = [
    "Back at camp, Pine boils the Muddle Residue for a long while. It "
    "thickens into something dark and sticky that smells almost like "
    "caramel.",
    (PINE, "See? Mud cake."),
    (CLEST, "...Cake-ish."),
    (PINE, "Cake-ish. Taste it before you judge it."),
]

BET_EATEN = [
    (CLEST, "...Oh. It's actually sweet."),
    (PINE, "Told you."),
    (CLEST, "You still bet my dessert."),
    (PINE, "And we kept it, didn't we?"),
    (CLEST, "...Don't let it go to your head."),
    (PINE, "Too late."),
    (CLEST, "...Here. Half."),
    (PINE, "It's yours."),
    (CLEST, "Half."),
]

# ------------------------------------------------ A Silver in Debt
TRADER = tui.Speaker("Trader", side="left", color="yellow")


def silver_start(g):
    import lotus
    q = g.quests["silver_debt"]
    q.convo.add([
        "Clest finishes the last of her mud cake.",
        (CLEST, "Pine. How much money do we have now?"),
        (PINE, lotus.money(g.copper) + "."),
        (CLEST, "..."),
        (CLEST, "Still?!" if g.copper == 5 else
                 "That's it?!" if g.copper < 5 else
                 "Oh. That's more than I thought."),
        (PINE, "We've been busy. Not rich-busy, but busy."
               if g.copper <= 5 else "Don't spend it all in your head just yet."),
        (CLEST, "I've been risking my life out here!"),
        (PINE, "You have. I'm very grateful."),
        (CLEST, "...You're making fun of me."),
        (PINE, "A little."),
        (PINE, "Which is why we should get stronger before you risk it on "
               "something bigger."),
        (CLEST, "Finally. Are you buying me a better weapon?"),
        (PINE, "Sorry. We're getting me a Lotus."),
        (CLEST, "...Why do YOU get something?"),
        (PINE, "Do you know what a Lotus does?"),
        (CLEST, "...Keepers build huts on them. That's it. I never had one, "
                "remember?"),
        (PINE, "...Right. Come on, we're going back to the city. I'll show "
               "you."),
    ])


def silver_arrival(g):
    import lotus
    lines = [
        (CLEST, "How much is a Lotus, anyway?"),
        (PINE, f"{lotus.money(lotus.price(g)).capitalize()} for a day."),
        (CLEST, f"And we have {lotus.money(g.copper)}."),
        (PINE, "...Yeah."),
    ]
    if g.copper < lotus.price(g):
        lines += [
            (CLEST, "...Then how are we paying for it?"),
            (PINE, "We borrow."),
            (CLEST, "Borrow from WHO?"),
        ]
    else:
        lines += [
            (CLEST, "So we can pay for it."),
            (PINE, "We could. But I'd like to keep our money for supplies, "
                   "so we borrow the rent."),
            (CLEST, "...Borrow from who?"),
        ]
    lines.append((PINE, "Someone with money. And hopefully a soft heart. "
                        "Come on."))
    return lines


SILVER_TRADER = [
    (TRADER, "Welcome! Buying or selling?"),
    (PINE_R, "Neither, actually. We were hoping to borrow a silver."),
    (TRADER, "...You're adventurers?"),
    (PINE_R, "We are."),
    (TRADER, "Thought so. You've got the arms for it. Hunt much?"),
    (PINE_R, "Oh, constantly."),
    (CLEST, "He's the Keeper. I'm the Seeker."),
    "The trader looks at Clest, then at Pine.",
    (TRADER, "...Huh."),
    (PINE_R, "Anyway. About the silver?"),
    (TRADER, "I don't lend to strangers, you know."),
    (PINE_R, "Of course. We'd be very grateful, though."),
    (TRADER, "...Tell you what. Bring me whatever you find out there. I buy "
             "anything of decent value."),
    (PINE_R, "And you'll lend us the silver?"),
    (TRADER, "Sure. Just don't make me regret it."),
    (CLEST, "You won't."),
    (PINE_R, "That's her thank you. It's the best one she has."),
    (CLEST, "...I'm standing right here."),
    (TRADER, "Just make sure you pay me back."),
    (CLEST, "We will. I don't owe people."),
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
    return bool(g.city == "The City" and lotus.active(g) and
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
    "Clest looks around the little round hut while Pine sets down their "
    "things.",
    (CLEST, "So... what now?"),
    (PINE, "Hand me some of what we've gathered."),
    (CLEST, "What for?"),
    (PINE, "I'm going to consume it."),
    (CLEST, "...You're going to eat a piece of WOOD?"),
    (PINE, "Consume. Not eat."),
    (CLEST, "What's the difference?"),
    (PINE, "Quite a lot, actually. Materials help Keepers grow. Things I "
           "haven't consumed before work best."),
    (CLEST, "So we pile up wood and give you all of it?"),
    (PINE, "Not quite. The more I consume of one thing, the less it gives "
           "me. Eventually, nothing."),
    (CLEST, "Ohhh. So we need different things."),
    (PINE, "Look at you. Learning."),
    (CLEST, "...I'm going to hit you."),
    (PINE, "Proud of you, though."),
    (CLEST, "...Shut up."),
]


SILVER_LEVEL = [
    (PINE, "There we go."),
    (CLEST, "Do you feel stronger?"),
    (PINE, "A bit. And so do you. Come here."),
    (CLEST, "Wait. I'm getting something?"),
    (PINE, "Yes."),
    (CLEST, "...I can feel it. That's...\u00a5 new. ...Finally."),
    (PINE, "There are four things we can work on for you. Brutality, "
           "Dexterity--"),
    (CLEST, "Brutality."),
    (PINE, "I haven't explained them yet."),
    (CLEST, "I like that one."),
    (PINE, "Of course you do."),
    (PINE, "Brutality is force. Dexterity is precision and speed. Vitality "
           "lets you take more punishment, and Tenacity lets you keep "
           "fighting longer."),
    (CLEST, "So which one do I pick?"),
    (PINE, "Whichever fits how you fight. It's your call."),
    (CLEST, "Mine?"),
    (PINE, "Yours. Choose well."),
]


def silver_skills(g):
    """After her first attribute points: her first skill. The objective
    says where; the talk stays in their world."""
    return [
        (CLEST, "Done. Is that it?"),
        (PINE, "Not yet. When I grow, you get to learn something new too."),
        (CLEST, "A new move?"),
        (PINE, "Exactly. Pick one."),
        (CLEST, "Just one?"),
        (PINE, "For now."),
    ]


def first_skill_learned(g):
    return bool(g.clest.active_skills)


def silver_celebration(g):
    """Her first skill is the last step of the quest: the celebration, and
    the closing talk about the silver they owe."""
    import active_skills
    names = [f"[{active_skills.SKILLS[k].name}]" for k in sorted(g.clest.active_skills)
             if k in active_skills.SKILLS]
    return [
        (CLEST, f"Got it. {names[0]}!" if names else "Got it!"),
        (PINE, "Look at you."),
        (CLEST, "...I've never had one. A real one."),
        (PINE, "You do now."),
        (CLEST, "Hehehe."),
        (PINE, "What?"),
        (CLEST, "If you get stronger, I get stronger?"),
        (PINE, "That's the idea."),
        (CLEST, "Then we're making you consume EVERYTHING."),
        (PINE, "Within reason."),
        (CLEST, "EVERYTHING, Pine."),
        (PINE, "...Wonderful."),
        (CLEST, "...Hey."),
        (PINE, "Hm?"),
        (CLEST, "...\u00a5Thanks."),
        (PINE, "...Was that a thank you?"),
        (CLEST, "Yeah. Don't make it weird."),
        (PINE, "Wouldn't dream of it. Now, about that silver we owe..."),
    ]


PEARL_START = tui.Conversation([
    (CLEST, "So. The silver."),
    (PINE, "Right. We owe it. Preferably before the trader remembers our "
           "faces."),
    (CLEST, "He'll remember. I told him we don't owe people."),
    (PINE, "I heard. Which is why we're hunting pearls."),
    (CLEST, "Pearls?"),
    (PINE, "Ponds have them. Small, cloudy, and the trader pays well."),
    (CLEST, "...Can you consume those?"),
    (PINE, "We're not consuming our rent."),
    (CLEST, "Fine. Pond. Let's go."),
])

PEARL_TRADE = [
    (TRADER, "Back already? Found something worth selling?"),
    (PINE_R, "Maybe. Put it toward what we owe you."),
    (CLEST, "All of it. We don't owe people."),
    (TRADER, "...Right. Once you're square, I'll pay you for anything else."),
    (PINE_R, "Fair."),
]

PEARL_REPAID = [
    (TRADER, "That's a full silver. We're square."),
    (CLEST, "Good. I hate owing people."),
    (PINE_R, "You've mentioned."),
    (CLEST, "...So we worked all day to end up exactly as broke as before."),
    (PINE_R, "Not exactly. You've got your first skill now."),
    (CLEST, "...Yeah. I do."),
]


def material_sales_goal(g):
    import lotus
    repaid = max(0, min(lotus.SILVER, lotus.SILVER - g.trader_debt))
    return f"Repay the Merchandise Trader with goods ({repaid}/{lotus.SILVER} copper)."


def material_sales_complete(g):
    return g.trader_debt == 0


def material_sales_start(g):
    g.pearl_trade_greeted = False



GUILD = tui.Speaker("Guild Receptionist", side="left", color="yellow")
HONEST_PAY = 300  # copper (3 silver)

HONEST_0 = [
    "Clest and Pine leave the Merchandise Trader.",
    (CLEST, "Hey. Pine."),
    (PINE, "Mm?"),
    (CLEST, "The Guild pays people to fight, right? And we--"),
    (PINE, "Fight. Occasionally. On a good day."),
    (CLEST, "I'm saying it's a plan."),
    (PINE, "You have a plan?"),
    (CLEST, "Don't sound so shocked. Come on."),
    (PINE, "I'm not shocked. I'm...\u00a5 pleasantly surprised."),
    (CLEST, "That's worse."),
]
HONEST_1 = [
    "Clest makes a beeline for the quest board.",
    (CLEST, "Oh. Oh, that one. Three silver."),
    (PINE_R, "And what does it say?"),
    (CLEST, "Three silver."),
    (PINE_R, "Clest."),
    (CLEST, "...Fine. Overgrown Flower Sprite, Lush Expanse. Bring back a "
            "Ley Vine. Happy?"),
    (PINE_R, "And the star beside its name?"),
    (CLEST, "I saw it. I'm choosing to look at the three silver."),
    (PINE_R, "That's a strange way to read a board."),
    (CLEST, "It's working, isn't it? And hey, we can be careful. We're "
            "good at careful."),
    (PINE_R, "Are we."),
    (CLEST, "...We're getting there."),
    (PINE_R, "...Fine. We'll take it."),
]
HONEST_2 = [
    (GUILD, "Ah, the Flower Overgrowth. Careful with that one. Its thorns "
            "cover the whole battlefield. You'll bleed just standing there."),
    (CLEST, "...Great."),
    (PINE_R, "Hm. Well. I'm due a new spell anyway."),
    (CLEST, "A spell? That means a Lotus. And a Lotus means silver, "
            "and we--"),
    (PINE_R, "Don't have any. Yes."),
    (CLEST, "So we need money to earn money."),
    (PINE_R, "Welcome to adventuring. Materials first. We'll sort the fee "
             "out later."),
    (CLEST, "\"Later.\" You say that like it's a place."),
    (PINE_R, "It is. We'll get there eventually."),
]
HONEST_3 = [
    "Clest stops mid-step, squinting at the rocks.",
    (CLEST, "Pine. Pine, Pine. Is that--"),
    (PINE, "Hm? ...Oh."),
    (CLEST, "That's a Lotus. That's a Lotus!"),
    (PINE, "It is. Calm down. We don't know if anyone's home."),
    (CLEST, "Then we find out. Come on!"),
]
HONEST_4 = [
    "Clest and Pine approach the Lotus.",
    (CLEST, "So if it's empty, it's ours? No rent?"),
    (PINE, "If it's empty. Wild Lotuses sometimes have inhabitants. Or "
           "someone else's Shelter."),
    (CLEST, "Then stay behind me."),
    (PINE, "...Alright."),
    "Clest goes first, low and quiet, and circles the bloom.",
    (CLEST, "No tracks. No ashes. Nobody's slept here in weeks."),
    (PINE, "So we're lucky."),
    (CLEST, "For once. I'm not complaining."),
    (PINE, "Right. Now, materials. We're making <Ward>. A barrier against "
           "those thorns."),
    (CLEST, "Okay. And what do I hunt?"),
    (PINE, "Rock Sprites."),
    (CLEST, "There was a nest on the way up. I'll lead."),
    (PINE, "Lead on."),
]
HONEST_5 = [
    (PINE, "Okay. That should be everything. Back to the Lotus."),
    (CLEST, "Finally. I want to sit on something that isn't a rock."),
]
HONEST_6 = [
    "Pine finishes creating the spell.",
    (PINE, "There. <Ward>."),
    (CLEST, "So...\u00a5 I'm invincible now?"),
    (PINE, "No."),
    (CLEST, "Hard to hurt?"),
    (PINE, "Yes. But don't get comfortable."),
    (CLEST, "Fine. ...Let's go get our three silver."),
]
HONEST_7 = [
    "Clest and Pine spot an enormous mass of tangled vines and flowers. "
    "Its thorns have spread across the surrounding ground.",
    (CLEST, "..."),
    (PINE, "Still worth three silver?"),
    (CLEST, "...Ask me again in a second."),
    (PINE, "It hasn't noticed us. We don't have to fight it yet."),
    (CLEST, "Good. I'll tell you when. And Pine, stay out of the thorns."),
    (PINE, "Wasn't planning on it."),
]
HONEST_8 = [
    (CLEST, "HA! We did it!"),
    (PINE, "Phew...\u00a5 we did. We actually did."),
    "Clest raises a hand for a high five. Pine looks at it for a second, "
    "then smiles and slaps it.",
    (CLEST, "Yeah!"),
    (PINE, "Stay here. I'll get the Vine."),
    (CLEST, "Pine. Nice work, by the way."),
    (PINE, "...Was that a compliment?"),
    (CLEST, "It was an assessment."),
    "Pine retrieves the Ley Vine.",
]
HONEST_9 = [
    (GUILD, "Ah, you're back! Did you get the vine?"),
    "Clest drops the Ley Vine on the counter. The receptionist inspects it "
    "and places three silver coins down. Clest takes them and admires them.",
    (CLEST, "...Three silver. Pine. Look at it."),
    (PINE_R, "I'm looking."),
    (CLEST, "We're rich!"),
    (PINE_R, "...Relatively."),
    (CLEST, "And I'm buying bread. Right now. All of it."),
    (PINE_R, "Some of it."),
    (CLEST, "...Fine. Most of it."),
]

def honest_start(g):
    g.honest_guild_visit = g.city_visits.get("guild", 0)

def honest_ingredients(g):
    return (g.rock_quest_kills >= 4 and g.bag.count("Rock Essence") >= 3
            and g.bag.count("Lesser Golem Core") >= 1)

def honest_goal(g):
    return f"Hunt Rock Sprites ({min(g.rock_quest_kills, 4)}/4). Ingredients: Rock Essence {min(g.bag.count('Rock Essence'), 3)}/3, Core {min(g.bag.count('Lesser Golem Core'), 1)}/1."


# ------------------------------------------------ Into the Looming Forest
# Teaches crafting: a woodcutter lost her lantern under the trees, so Pine
# shows Clest how to make a Resin Torch.
WREN = tui.Speaker("Wren", side="left", color="green")    # a woodcutter
TORCH = "Resin Torch"
TORCH_WOOD, TORCH_RESIN = 2, 1
WREN_PAY = 50                       # copper. PLACEHOLDER

LOOMING_0 = [
    "Clest tears into a loaf of bread on the Guild Hall steps.",
    (CLEST, "...Oh. I forgot bread could taste like this."),
    (PINE, "It's just bread."),
    (CLEST, "It's good bread. And I'm allowed an opinion with my mouth "
            "full."),
    (PINE, "Technically, no."),
    (CLEST, "Technically, I don't care. So what now? Another commission?"),
    (PINE, "The board's empty. I was thinking the Looming Forest."),
    (CLEST, "The dark one? Half the city won't go near it."),
    (PINE, "Scared?"),
    (CLEST, "Of trees? Please. I'm asking why you want to."),
    (PINE, "Better materials. They sell for more."),
    (CLEST, "...Now you're speaking my language."),
]
LOOMING_1 = [
    "Under the first trees, a woodcutter sits on a stump, glaring into the "
    "dark.",
    (WREN, "Turn back, if you've got any sense."),
    (CLEST, "Why? They're trees."),
    (WREN, "Trees that eat the light. I dropped my lantern in there and "
           "lost my way."),
    (PINE_R, "But you found your way out. That's something."),
    (WREN, "My axe didn't. It's still in there."),
    (CLEST, "So go get it."),
    (WREN, "Blind? No, thank you."),
    (PINE_R, "A torch would do, actually. Some wood, a bit of amber resin."),
    (WREN, "You'd make one for me?"),
    (CLEST, "For pay."),
    (PINE_R, "Clest--"),
    (CLEST, "What? Nobody out here does anything for free."),
    (WREN, "Ha. Fair enough. Bring me a torch, and I'll pay."),
]
LOOMING_2 = [
    (PINE, "That should do it."),
    (CLEST, "So you make it here?"),
    (PINE, "Not here. I need somewhere to sit and work. A campfire, or a "
           "Lotus."),
]
LOOMING_3 = [
    "Pine presses the resin into a split at the end of the wood and twists "
    "it tight.",
    (CLEST, "That's it?"),
    (PINE, "Disappointed?"),
    (CLEST, "Neat. Mildly. Don't let it go to your head."),
    (PINE, "Too late. Let's go get paid."),
]
LOOMING_4 = [
    "Wren turns the torch over in her hands.",
    (WREN, "Not bad."),
    (CLEST, "I found the resin."),
    (PINE_R, "She did. It took her a while to get it off her hands."),
    (CLEST, "It was a minute."),
    "Wren lights the torch. The trees ahead flicker orange.",
    (WREN, "There's my path. Here, for your trouble."),
    "Wren presses fifty copper into Clest's hand.",      # WREN_PAY
    (CLEST, "Fifty."),
    (PINE_R, "Not rich."),
    (CLEST, "Not yet."),
    (WREN, "Watch yourselves in there. The forest doesn't like visitors."),
    (CLEST, "Neither do I."),
]


def looming_goal_gather(g):
    wood = min(g.bag.count("Wood"), TORCH_WOOD)
    resin = min(g.bag.count("Amber Resin"), TORCH_RESIN)
    return (f"Gather Wood ({wood}/{TORCH_WOOD}) and Amber Resin "
            f"({resin}/{TORCH_RESIN}) from the trees (Forage: Material).")


def looming_gathered(g):
    return (g.bag.count("Wood") >= TORCH_WOOD
            and g.bag.count("Amber Resin") >= TORCH_RESIN)


def in_looming_forest(g):
    return not g.city and g.world.area.name == "Looming Forest"


def met_wren(g):
    g.wren_spot = tuple(g.spot)


def torch_crafted(g):
    return g.crafted.get(TORCH, 0) > 0


def torch_delivered(g):
    return g.wren_paid or (g.at_wren() and g.bag.count(TORCH) > 0)


def pay_for_torch(g):
    if not g.wren_paid and g.bag.take(TORCH):
        g.copper += WREN_PAY
        g.wren_paid = True


# ------------------------------------------------ Strangers on the Road
# The first human fight (owner 2026-12-18: a story moment, so players learn
# that humans strike first). The trader's cart was robbed on the road near
# Fernhold, the Looming Forest's village. After the bandit at the cart,
# humans turn up at random (Game.humans_unlocked, humans.py).
HOLLIS = tui.Speaker("Hollis", side="left", color="yellow")   # Fernhold's headwoman
BANDIT = tui.Speaker("Bandit", side="left", color="red")
SATCHEL = "Trader's Satchel"
HOLLIS_PAY = 60                     # copper. PLACEHOLDER
HUMANS_QUEST = "strangers"
HUMANS_QUEST_STEP = 2               # the cart fight; humans roam after it
CART_BANDIT_LEVELS = (2, 2)         # the first one goes easy. PLACEHOLDER


def _compass(dx, dy):
    """(dx, dy) as a compass direction: north, south-east..."""
    ns = "north" if dy < 0 else "south" if dy > 0 else ""
    ew = "east" if dx > 0 else "west" if dx < 0 else ""
    if ns and ew and abs(abs(dx) - abs(dy)) > 1:
        ns = ns if abs(dy) > abs(dx) else ""
        ew = ew if abs(dx) >= abs(dy) else ""
    return "-".join(d for d in (ns, ew) if d) or "here"


def fernhold(g):
    """Fernhold's spot (area, x, y), making sure it exists."""
    area = "Looming Forest"
    g.world.get(area)
    spot = g.village_spot(area)
    if spot is None:
        g.ensure_villages()
        spot = g.village_spot(area)
    return spot


def _way_to(g, spot):
    """Which way a spot is from where the party stands."""
    if g.city or g.world.area.name != spot[0]:
        return None
    return _compass(spot[1] - g.world.x, spot[2] - g.world.y)


def strangers_goal_village(g):
    way = _way_to(g, fernhold(g))
    if way == "here":
        return "Walk into Fernhold."
    where = f", {way} of here" if way else ""
    return f"Follow the smoke to Fernhold, the village in the Looming Forest{where}."


def at_fernhold(g):
    return not g.city and tuple(g.spot) == tuple(fernhold(g))


def place_cart(g):
    """The robbed cart sits on a wild patch next to Fernhold."""
    import random as _random
    import humans
    if g.cart_spot is not None:
        return g.cart_spot
    name, vx, vy = fernhold(g)
    area = g.world.get(name)
    exits = {(x, y) for x, y, _ in area.exits}
    near = [(vx + dx, vy + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                             (1, 1), (-1, -1), (1, -1), (-1, 1))]
    near = [c for c in near if area.inside(*c)
            and area.patch(*c).kind != humans.VILLAGE]
    best = [c for c in near if c not in exits and not area.patch(*c).lotus
            and not area.patch(*c).star] or near
    if not best:                          # a lone village: any wild patch
        best = [c for c in area.cells() if area.patch(*c).kind != humans.VILLAGE]
    x, y = _random.Random(f"{g.world.seed}:cart").choice(sorted(best))
    g.cart_spot = (name, x, y)
    return g.cart_spot


def cart_way(g):
    _, vx, vy = fernhold(g)
    _, cx, cy = place_cart(g)
    return _compass(cx - vx, cy - vy)


def strangers_goal_cart(g):
    return f"Look for the overturned cart, one patch {cart_way(g)} of Fernhold."


def at_cart(g):
    return (not g.city and g.cart_spot is not None
            and tuple(g.spot) == tuple(g.cart_spot))


def beat_cart_bandit(g):
    """The bandit at the cart is beaten: it drops the trader's satchel."""
    if not g.cart_bandit_beaten:
        g.cart_bandit_beaten = True
        g.bag.add(SATCHEL, 1, force=True)


def story_fight(g):
    """(enemy, fight kwargs, on win fn) for a fight the story starts by
    itself right now, or None. GameScreen.story_fight runs it."""
    q = g.quests.quests.get(HUMANS_QUEST)
    if (q and q.state == "active" and q.step == HUMANS_QUEST_STEP
            and not g.cart_bandit_beaten and at_cart(g)):
        return ("Bandit", {"can_run": False, "ambush": True,
                           "levels": CART_BANDIT_LEVELS}, beat_cart_bandit)
    return None


def satchel_delivered(g):
    return g.satchel_returned or (at_fernhold(g) and g.bag.count(SATCHEL) > 0)


def pay_for_satchel(g):
    if not g.satchel_returned and g.bag.take(SATCHEL):
        g.copper += HOLLIS_PAY
        g.satchel_returned = True


STRANGERS_0 = [
    "A thin line of smoke rises over the trees.",
    (WREN, "That's Fernhold. The village past the old road."),
    (CLEST, "Smoke. Cookfires, or trouble?"),
    (WREN, "Cookfires. Probably."),
    (CLEST, "\"Probably.\" Now Pine's rubbing off on people."),
    (PINE_R, "I'm a good influence."),
    (WREN, "The trader's cart was due there yesterday. Never came back "
           "through."),
    (CLEST, "Our trader? From the City?"),
    (WREN, "Same one. Ask Hollis in Fernhold. She'll know more."),
    (PINE_R, "Is there pay?"),
    (WREN, "With Hollis there's always pay. If you ask nicely."),
    (PINE_R, "I'll do the asking."),
    (CLEST, "I can be nice."),
    (PINE_R, "You can be quiet. That's close enough."),
]


def strangers_1(g):
    return [
        "Fernhold is a handful of houses around a big stone hearth. The "
        "fire in it roars.",
        (HOLLIS, "Oh, travelers! Come in, get warm. Mind the soot."),
        "Clest edges toward the fire without a word.",
        (PINE_R, "Hello. Wren sent us, about the trader's cart?"),
        (HOLLIS, "Oh, thank goodness. Yes. It tipped over on the road and "
                 "someone went through the crates. Smashed them open, took "
                 "what they could carry."),
        (CLEST, "Sprites?"),
        (HOLLIS, "Not unless sprites have started carrying purses."),
        (PINE_R, "People, then."),
        (HOLLIS, f"I'd say so. The cart's still out there, just "
                 f"{cart_way(g)} of here. If you can bring back whatever "
                 "they left behind, I'll see you're paid for it."),
        (HOLLIS, "And be careful, will you? Whoever it was might still be "
                 "around."),
    ]


STRANGERS_2 = [
    "The cart lies on its side. Crates split open, straw everywhere.",
    (PINE_R, "They took their time."),
    (CLEST, "Hm. Boots. Heavy, and fresh."),
    (PINE_R, "How fresh?"),
    (CLEST, "Fresh enough that--"),
    "A twig snaps behind them.",
    (BANDIT, "Should've kept walking."),
]
STRANGERS_3 = [
    "The bandit bolts into the trees, leaving a heavy satchel in the straw.",
    (CLEST, "He got the first hit. On ME."),
    (PINE, "People don't wait their turn."),
    (CLEST, "I didn't hear him at all. Sprites make a racket. He didn't "
            "make a sound."),
    (PINE, "Next time you will."),
    (CLEST, "Next time I will."),
    (PINE, "I know. Pick up the satchel. And let me see that arm."),
    (CLEST, "It's fine."),
    (PINE, "Then it won't hurt when I look."),
]
STRANGERS_4 = [
    "Hollis empties the satchel onto a bench. Coin, ledgers, a broken lock.",
    (HOLLIS, "Oh, those are the trader's ledgers. He'll be gladder of "
             "these than the coin, honestly."),
    (HOLLIS, "Here. Sixty copper for your trouble. Thank you, both of "
             "you."),        # HOLLIS_PAY
    (CLEST, "Sixty."),
    (PINE_R, "Still not rich."),
    (CLEST, "I didn't say it."),
    (PINE_R, "You were about to."),
    (HOLLIS, "I'm afraid that bandit won't be the last. We've had more "
             "lately: deserters from the hills, poachers out of the swamp."),
    (HOLLIS, "If you're passing through, the hearth's yours. Every village "
             "keeps one lit. Rest as long as you like, no wood needed."),
    (PINE_R, "Free fire. Finally, some good news."),
    (CLEST, "And bandits to watch for. I'll be listening."),
    (PINE_R, "...That I'm glad about."),
]


# ================================================= skipping (F8)
# Each Step's skip=fn(g) does what the player would have done for it, so a
# skipped quest leaves the game as a played one would (quests.QuestLog.skip).
# Choices stay the player's: attribute and Skill Points are left unspent.
# Things a step makes and a later step uses up (wood for the camp, bulbs
# for cooking, the rune for <Ward>) are made and used up the same way.

def _have(g, item, n):
    """Make sure the bag holds n of item (as if gathered)."""
    short = n - g.bag.count(item)
    if short > 0:
        g.bag.add(item, short, force=True)


def _cook(g, food, n=1):
    """Cook n of a food at camp, using up its ingredients."""
    import game as gm
    for _ in range(n):
        for item, k in gm.RECIPES[food]["needs"].items():
            _have(g, item, k)
            g.bag.take(item, k)
        g.bag.add(food, 1, force=True)
        g.cooked[food] = g.cooked.get(food, 0) + 1


def _feed(g, who, food):
    _have(g, food, 1)
    g.feed(who, food)


def skip_wood(g):
    _have(g, "Wood", g.CAMP_WOOD)


def skip_camp(g):
    skip_wood(g)
    if g.city:
        g.go_to_patch(*g.last_city_exit)
    g.build_camp()


def skip_equip(g):
    weapon = weapon_of(g)
    gear = g.equipment["Clest"]
    if gear.get("Weapon") == weapon:
        return
    _have(g, weapon, 1)
    g.bag.take(weapon)
    if gear.get("Weapon"):
        g.bag.add(gear["Weapon"], force=True)
    gear["Weapon"] = weapon


def skip_bulbs(g):
    g.met.add("Grass Sprite")
    g.event("encounter", enemy="Grass Sprite")
    _have(g, "Grass Sprite Bulb", 3)


def skip_cook_bulbs(g):
    # all three bulbs ("three slightly charred green chunks")
    _cook(g, "Toasted Radish", max(1, min(3, g.bag.count("Grass Sprite Bulb"))))


def skip_feed_radish(g):
    _feed(g, "Clest", "Toasted Radish")


def skip_to_pond(g):
    g.go_to_patch(*g.pond)


def skip_bet(g):
    """Wait at the pond until 4 PM, when the bet ends."""
    if g.bet and g.clock.now() < g.bet["end"]:
        g.spend((g.bet["end"] - g.clock.now()) / 60)
    if g.city:
        g.go_to_patch(*g.pond)


def skip_mud_cake(g):
    _cook(g, "Mud Cake")


def skip_feed_mud_cake(g):
    _feed(g, "Clest", "Mud Cake")


def skip_to_city(g):
    g.go_to_city("The City")


def skip_trader(g):
    skip_to_city(g)
    g.city_visits["trader"] = g.city_visits.get("trader", 0) + 1


def skip_rent(g):
    """Pay the tutorial rent (the rental waits until the tutorial ends)."""
    import lotus
    skip_to_city(g)
    if not lotus.active(g):
        g.copper -= lotus.price(g)
        s = lotus.state(g)
        s["until"] = max(s["until"], g.clock.now()) + lotus.duration(g) * 60
        if g.mods.apply("lotus.pause_on_rent", False, {}):
            lotus.pause_rental(g)
    s = lotus.state(g)
    s["visits"] = s.get("visits", 0) + 1


def skip_pine_level(g):
    import lotus
    while g.pine.level < 2:
        lotus.grant_xp(g, lotus.xp_to_next(g.pine.level) - lotus.state(g)["xp"])


def skip_repay(g):
    """Sell the trader a silver's worth of goods."""
    skip_to_city(g)
    owed = g.trader_debt
    g.debts["Merchandise Trader"] = 0
    g.trader_material_sales += owed
    g.city_visits["trader"] = g.city_visits.get("trader", 0) + 1


def skip_guild(g):
    skip_to_city(g)
    g.city_visits["guild"] = g.city_visits.get("guild", 0) + 1


def skip_commission(g):
    skip_to_city(g)
    g.honest_accepted = True


def _wild_lotus(g):
    area = g.world.get("Lush Expanse")
    for x, y in area.cells():
        if area.patch(x, y).lotus:
            return area.name, x, y
    return None


def skip_find_lotus(g):
    spot = _wild_lotus(g)
    if spot:
        g.go_to_patch(*spot)
        g.world.here.seen = True


def skip_claim_lotus(g):
    skip_find_lotus(g)
    here = g.world.here
    if here.lotus_inhabitant:              # beaten, as in the real claim
        g.met.add(here.lotus_inhabitant)
        here.lotus_inhabitant = None
    g.claim_lotus()


def skip_ingredients(g):
    g.met.add("Rock Sprite")
    g.rock_quest_kills = max(g.rock_quest_kills, 4)
    _have(g, "Rock Essence", 3)
    _have(g, "Lesser Golem Core", 1)


def skip_ward(g):
    """Fuse the Ward Rune at the claimed Lotus, then teach Pine <Ward>."""
    import lotus
    skip_claim_lotus(g)
    if not g.bag.count("Ward Rune"):
        for item, n in lotus.RUNE_RECIPES["Ward Rune"].items():
            _have(g, item, n)
            g.bag.take(item, n)
        g.bag.add("Ward Rune", force=True)
    if not g.learn_rune("Ward Rune") and "Ward" not in g.pine.spells:
        g.bag.take("Ward Rune")
        g.pine.spells.append("Ward")


def _star(g):
    for area in g.world.areas.values():
        for x, y in area.cells():
            p = area.patch(x, y)
            if p.star == "Flower Overgrowth":
                return area, x, y, p
    return None


def skip_find_star(g):
    found = _star(g)
    if found:
        area, x, y, p = found
        g.go_to_patch(area.name, x, y)
        p.seen = p.star_known = True


def skip_beat_star(g):
    """Win the fight: the star dies and drops what it always drops."""
    import combat
    skip_find_star(g)
    found = _star(g)
    if found:
        found[3].star_dead = True
    g.met.add("Flower Overgrowth")
    drops = combat.ENEMIES.get("Flower Overgrowth", {}).get("drops", {})
    for item, (chance, n) in drops.items():
        if chance >= 1.0:
            g.bag.add(item, n, force=True)
    _have(g, "Ley Vine", 1)


def skip_deliver(g):
    import lotus
    skip_to_city(g)
    g.city_visits["guild"] = g.city_visits.get("guild", 0) + 1
    _have(g, "Ley Vine", 1)
    g.bag.take("Ley Vine")
    g.copper += HONEST_PAY
    g.honest_paid = True


def skip_to_forest(g):
    """Walk in from the Lush Expanse, as the road there does."""
    if in_looming_forest(g):
        return
    forest = g.world.get("Looming Forest")
    g.go_to_patch(forest.name, *forest.entry_from("Lush Expanse"))


def skip_torch_materials(g):
    _have(g, "Wood", TORCH_WOOD)
    _have(g, "Amber Resin", TORCH_RESIN)


def skip_craft_torch(g):
    skip_torch_materials(g)
    g.discover_recipes(notify=False)
    g.craft(TORCH)


def skip_give_torch(g):
    if g.wren_spot is None:
        skip_to_forest(g)
        met_wren(g)
    g.go_to_patch(*g.wren_spot)
    if not g.wren_paid:
        _have(g, TORCH, 1)


def skip_to_fernhold(g):
    g.go_to_patch(*fernhold(g))


def skip_to_cart(g):
    g.go_to_patch(*place_cart(g))


def skip_satchel(g):
    g.go_to_patch(*fernhold(g))
    if not g.satchel_returned:
        _have(g, SATCHEL, 1)


QUESTS = [
    Quest("opening", "Starting Out", OPENING, next="bet",
          desc="A new weapon, five copper, and nothing to eat.",
          mods=[SURE_SPRITE, SURE_BULBS, block("travel")],
          steps=[
              Step("Gather wood for a camp (Forage: Material).",
                   lambda g: g.bag.count("Wood") >= g.CAMP_WOOD, [
                       (PINE, "That's enough wood."),
                       (CLEST, "Half of it's damp. You press it. If it's "
                               "cold, it's wet."),
                       (PINE, "...Noted."),
                   ], mods=WOOD, skip=skip_wood),
              # (the camp step: everything but Build Camp is greyed out)
              Step("Set up camp.",
                   lambda g: bool(g.camps), [
                       (PINE, "Phew. That took forever."),
                       (CLEST, "Because you built it in the wind."),
                       (PINE, "You said you'd pick the spot."),
                       (CLEST, "I did. You moved it."),
                       (PINE, "...It looked better over there."),
                       "Smoke drifts straight into Pine's face. He coughs.",
                       (PINE, "Grass sprites out here grow bulbs. Go get us "
                              "some."),
                       (CLEST, "...Sprites. For dinner."),
                       (PINE, "Go. I'll mind the fire."),
                   ], mods=[only("camp")], skip=skip_camp),
              Step(lambda g: f"Equip the {weapon_of(g).lower()} (Status: Clest).",
                   lambda g: g.equipment["Clest"].get("Weapon") == weapon_of(g),
                   [
                       (PINE, "Looks good on you."),
                       (CLEST, "...It's balanced wrong."),
                       (PINE, "You've said."),
                   ], mods=[only("status", "status.clest")], skip=skip_equip),
              Step("Get 3 Grass Sprite Bulbs (Hunt).",
                   lambda g: g.bag.count("Grass Sprite Bulb") >= 3, [
                       (CLEST, "Three. Happy?"),
                       (PINE, "Wow. You actually got them."),
                       (CLEST, "Before you, I ate these raw. They taste like "
                               "dirt...\u00a5 and regret."),
                       (PINE, "That's the saddest review of a vegetable "
                              "I've ever heard."),
                       (CLEST, "It's accurate."),
                       (PINE, "Give me those. I'll make them taste like "
                              "something."),
                       (CLEST, "...If I get sick, I'm blaming you."),
                       (PINE, "You always blame me."),
                       (CLEST, "You're always there."),
                   ], mods=[only("hunt")], skip=skip_bulbs),
              Step("Cook the bulbs at camp.",
                   lambda g: g.cooked.get("Toasted Radish", 0) >= 1, [
                       (PINE, "Here. Toasted radish."),
                       (CLEST, "...That's a burnt bulb."),
                       (PINE, "It's golden. In places. Eat it, it's good "
                              "for you."),
                       (CLEST, "You said that about the mushroom. I was in "
                               "bed for a day."),
                       (PINE, "That was a different mushroom!"),
                       (CLEST, "It was the SAME mushroom!"),
                       (PINE, "...A very similar mushroom."),
                   ], mods=[only("camp")], skip=skip_cook_bulbs),
              Step("Feed Clest a Toasted Radish (Inventory).",
                   lambda g: g.ate("Clest", "Toasted Radish") > 0, [
                       "Reluctantly, she eats.",
                       (CLEST, "...It tastes like radish."),
                       (PINE, "Told you."),
                       (CLEST, "You did NOT tell me. You said it was called "
                               "radish. ...Fine. It's good."),
                       (PINE, "Say it again."),
                       (CLEST, "...It's better than dirt and regret."),
                       (PINE, "I'll take it."),
                       (CLEST, "...Hey. Cook me another one."),
                       (PINE, "You're welcome."),
                       (CLEST, "I didn't say thanks!"),
                       (PINE, "Mhm."),
                   ], mods=[only("inventory")], skip=skip_feed_radish),
          ]),
    # ------------------------------------------------ A Bet in the Lush Expanse
    Quest("bet", "The Bet", BET_START, next="silver_debt",
          desc="Mud cake, and a bet with Kroy and Mia.",
          steps=[
              Step("Travel to the pond next door.",
                   lambda g: (g.world.area.name, g.world.x, g.world.y)
                   == g.pond and not g.city,
                   bet_pond, on_done=lambda g: g.start_bet(),
                   mods=[POND_ONLY], skip=skip_to_pond),
              Step(lambda g: f"Discover {g.BET_GOAL} features about the "
                             f"Lush Expanse before 4 PM "
                             f"({len(g.features())}/{g.BET_GOAL}).",
                   lambda g: g.bet_over() and not g.city, bet_ending,
                   # 4 PM: both groups meet back at the pond
                   on_done=lambda g: g.finish_bet(), skip=skip_bet),
              Step("Gather some Muddle Residue, then cook it at camp.",
                   lambda g: g.cooked.get("Mud Cake", 0) > 0, BET_COOKED,
                   skip=skip_mud_cake),
              Step("Feed Clest the Mud Cake (Inventory).",
                   lambda g: g.ate("Clest", "Mud Cake") > 0, BET_EATEN,
                   skip=skip_feed_mud_cake),
          ]),
    Quest("silver_debt", "A Silver in Debt", tui.Conversation([]), next="silver_worth",
          desc="Borrow a silver and learn how to grow stronger together.",
          on_start=silver_start, on_finish=silver_finish,
          mods=[QuestMod("tutorial rental pause", "lotus.pause_on_rent",
                         fn=lambda value, ctx: True)],
          steps=[
              Step("Return to the City.", lambda g: g.city == "The City",
                   silver_arrival, mods=[no_lotus()], skip=skip_to_city),
              Step("Visit the Merchandise Trader to borrow 1 silver.",
                   lambda g: g.city_visits.get("trader", 0) > g.silver_trader_visits,
                   SILVER_TRADER, mods=[no_lotus()], on_start=silver_visit_start,
                   on_done=silver_loan, skip=skip_trader),
              Step("Rent a Lotus in the city.", silver_rented, SILVER_INSIDE,
                   on_start=silver_pause, mods=[lotus_only("Consume", "Leave")],
                   skip=skip_rent),
              Step("Consume materials until Pine reaches Level 2.",
                   lambda g: g.pine.level >= 2, SILVER_LEVEL,
                   mods=[lotus_only("Consume", "Leave")], skip=skip_pine_level),
              Step("Allocate Clest's first 3 attribute points (Lotus: Attributes).",
                   spent_first_points, silver_skills,
                   mods=[lotus_only("Attributes", "Leave")]),
              Step("Spend Clest's first Skill Point (Lotus: Skills).",
                   first_skill_learned, silver_celebration,
                   mods=[lotus_only("Skills", "Leave")]),
          ]),
    Quest("silver_worth", "A Silver's Worth", PEARL_START, next="honest_living",
          desc="Look for pearls and repay the trader's silver with goods.",
          steps=[
              Step("Travel to a pond to look for pearls.",
                   lambda g: not g.city and g.world.here.kind == "pond", [
                       "Clest crouches at the edge of the water and squints.",
                       (CLEST, "I don't see any pearls."),
                       (PINE, "They're not floating on top. We forage for "
                              "them."),
                       (CLEST, "...And if we don't find enough?"),
                       (PINE, "Then we sell whatever else we dig up. "
                              "Materials count too. We just need to cover "
                              "the silver."),
                       (CLEST, "Easy."),
                       (PINE, "You haven't found anything yet."),
                       (CLEST, "Yet."),
                   ], skip=skip_to_pond),
              Step(material_sales_goal, material_sales_complete, PEARL_REPAID,
                   on_start=material_sales_start, skip=skip_repay),
          ]),
    Quest("honest_living", "An Honest Living", tui.Conversation(HONEST_0),
          next="looming",
          desc="Claim a Wild Lotus, learn <Ward>, and hunt the Flower Overgrowth.",
          on_start=honest_start,
          steps=[
              Step("Visit the Guild Hall.", lambda g: g.city_visits.get("guild", 0) > g.honest_guild_visit, HONEST_1, skip=skip_guild),
              Step("Acquire the Flower Overgrowth commission.", lambda g: g.honest_accepted, HONEST_2, skip=skip_commission),
              Step("Go to the rocky patch to begin gathering materials.", lambda g: g.lotus_approached(), HONEST_3, skip=skip_find_lotus),
              Step("Claim the Wild Lotus in the rocky patch of Lush Expanse.", lambda g: g.lotus_claimed(), HONEST_4, skip=skip_claim_lotus),
              Step(honest_goal, honest_ingredients, HONEST_5, skip=skip_ingredients),
              Step("Fuse the Ward Rune at the claimed Lotus and learn <Ward>.", lambda g: "Ward" in g.pine.spells, HONEST_6, skip=skip_ward),
              Step("Discover the ★ Flower Overgrowth.", lambda g: g.star_discovered(), HONEST_7, skip=skip_find_star),
              Step("Hunt and defeat the ★ Flower Overgrowth.", lambda g: g.star_defeated(), HONEST_8, skip=skip_beat_star),
              Step("Deliver the Ley Vine to the Guild Hall.", lambda g: g.honest_paid, HONEST_9, skip=skip_deliver, reward_copper=HONEST_PAY),
          ]),
    Quest("looming", "Into the Looming Forest", tui.Conversation(LOOMING_0),
          next=HUMANS_QUEST,
          desc="Help a stranded woodcutter and learn to craft.",
          steps=[
              Step("Travel east through the Lush Expanse to the Looming Forest.",
                   in_looming_forest, LOOMING_1, on_done=met_wren,
                   skip=skip_to_forest),
              Step(looming_goal_gather, looming_gathered, LOOMING_2,
                   skip=skip_torch_materials),
              Step(f"Craft a {TORCH} at a camp or a Lotus (Camp or Lotus: Craft).",
                   torch_crafted, LOOMING_3, skip=skip_craft_torch,
                   on_start=lambda g: g.discover_recipes()),   # unlocks crafting
              Step(f"Bring the {TORCH} to Wren, where you met her at the "
                   "forest's edge.",
                   torch_delivered, LOOMING_4, on_done=pay_for_torch,
                   skip=skip_give_torch, reward_copper=WREN_PAY),
          ]),
    Quest(HUMANS_QUEST, "Strangers on the Road", tui.Conversation(STRANGERS_0),
          desc="Find the trader's lost cart, and whoever robbed it.",
          steps=[
              Step(strangers_goal_village, at_fernhold, strangers_1,
                   on_done=place_cart, skip=skip_to_fernhold),
              Step(strangers_goal_cart, at_cart, STRANGERS_2,
                   skip=skip_to_cart),
              Step("Fight off the bandit at the cart.",
                   lambda g: g.cart_bandit_beaten, STRANGERS_3,
                   skip=beat_cart_bandit),
              Step(f"Bring the satchel back to Hollis in Fernhold.",
                   satchel_delivered, STRANGERS_4, on_done=pay_for_satchel,
                   skip=skip_satchel, reward_copper=HOLLIS_PAY),
          ]),
]

FIRST_QUEST = "opening"     # starts on a fresh game
