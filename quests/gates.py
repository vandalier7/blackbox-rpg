"""Road gates and boss encounters."""
import story
import tui
from .engine import Quest, Step

# ================================================================ gates
# Gate quests: a boss blocks the way into the next area, and the way stays
# shut until it is beaten. A hard stat check, aimed at ~65% for a ready
# party (Pine lv 3, points spent, armor) still on its starting weapon
# (owner's 100-bot run: 42% at HP 300, so HP is now 250). For now the quest's
# details are told in narration, not dialogue. DRAFT text.

from enemies.catalog import GATE_BOSS, GATE_ENEMY

GATE_AREA, GATE_TO = "Lush Expanse", "Looming Forest"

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
