"""Road gates and boss encounters."""
import story
import tui
from .engine import Quest, Step
from .story import CLEST, GUILD, PINE, PINE_R

# ================================================================ gates
# Gate quests: a boss blocks the way into the next area, and the way stays
# shut until it is beaten. A hard stat check, aimed at ~65% for a ready
# party (Pine lv 3, points spent, armor) still on its starting weapon
# (owner's 100-bot run: 42% at HP 300, so HP is now 250).

from enemies.catalog import GATE_BOSS, GATE_ENEMY

GATE_AREA, GATE_TO = "Lush Expanse", "Looming Forest"

CHIEF = tui.Speaker("Bandit Chief", side="left", color="red")

EAST_ROAD_0 = [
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
    "The receptionist comes out with a notice and a hammer.",
    (GUILD, "The Looming Forest? Not by the east road, you're not."),
    (CLEST, "Why not?"),
    (GUILD, "Bandits. They turned a wagon across it and they're calling it "
            "a toll gate."),
    (PINE_R, "How much?"),
    (GUILD, "Five silver a head. And it goes up every time somebody pays."),
    (PINE_R, "Who'd pay that?"),
    (GUILD, "Nobody yet."),
    (CLEST, "Five silver. EACH."),
    (PINE_R, "So, ten."),
    (CLEST, "I can COUNT, Pine."),
    (PINE_R, "Is anyone doing something about it?"),
    (GUILD, "I'm putting up a notice."),
    "She nails it to the door. It says the road is closed.",
    (CLEST, "...That's it?"),
    (GUILD, "The last ones who argued came back without their boots. Their "
            "chief swings first, and he swings hard. And he only gets worse "
            "once he's bleeding."),
    (PINE, "No."),
    (CLEST, "I didn't say anything."),
    (PINE, "You stopped chewing."),
    (CLEST, "I've been rich for ONE loaf of bread, Pine."),
    (PINE, "I know. So we get ready first. I like my boots."),
    (CLEST, "\"Ready.\" Is that near \"later\"?"),
    (PINE, "Same road."),
    (CLEST, "...Fine. Ready. THEN I hit him."),
]
EAST_ROAD_1 = [
    "The wagon lies across the road, wheels in the air.",
    (CLEST, "Three. Two behind the wagon, one on top."),
    (PINE, "I only see the one."),
    (CLEST, "The other two are breathing. Walk in front of me."),
    (PINE, "Why?"),
    (CLEST, "You're the Seeker."),
    (PINE, "...Again?"),
    (CLEST, "Stand wide. And don't smile."),
    (PINE, "Was I smiling?"),
    "The chief sits on the axle, counting someone else's coins.",
    (CHIEF, "That's far enough. Six silver a head."),
    (PINE_R, "We heard five."),
    (CHIEF, "Somebody paid."),
    "He looks Pine up and down.",
    (CHIEF, "Big lad. You the Seeker?"),
    (PINE_R, "People keep asking me that."),
    (CHIEF, "Then pay for your Keeper and walk on. Twelve silver."),
    (PINE_R, "And if we don't have it?"),
    (CHIEF, "Boots."),
    (PINE_R, "...These are my good ones."),
    (CHIEF, "Hers too. Where'd she go?"),
    "There is nobody behind Pine.",
    (CLEST, "Here."),
    (CHIEF, "...Your Keeper's armed."),
    (PINE_R, "About that."),
    (CLEST, "He's the Keeper."),
    (CHIEF, "HA! Seven a head, then. One for the joke."),
    (CLEST, "Pine. It went up again."),
    (PINE_R, "I heard."),
    (CLEST, "Can I?"),
    (PINE_R, "Mind the first swing."),
    "Two men step out from behind the wagon. The chief stands. There is a "
    "lot of him.",
]
EAST_ROAD_2 = [
    "The chief goes down hard. His men scatter into the brush.",
    (CLEST, "ROAD'S OPEN!"),
    (PINE_R, "I think they know."),
    (PINE_R, "You were right behind him, you know."),
    (CLEST, "So?"),
    (PINE_R, "So you could've just hit him. You said \"here.\""),
    (CLEST, "...He called me the Keeper."),
    (PINE_R, "And?"),
    (CLEST, "And I wanted him LOOKING."),
    (PINE_R, "Mhm. ...What are you doing?"),
    (CLEST, "Boots."),
    (PINE_R, "They won't fit either of us."),
    (CLEST, "That's not why."),
    (CHIEF, "...Those are my good ones."),
    (PINE_R, "That's what I said."),
    (CLEST, "Push!"),
    (PINE, "I am pushing."),
    (CLEST, "You're LEANING."),
    "The wagon scrapes off the road. East, the trees close in.",
    (CLEST, "...It really is dark in there."),
    (PINE, "Scared?"),
    (CLEST, "Walk."),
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
