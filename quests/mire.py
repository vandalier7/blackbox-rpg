"""A Child in the Mire. Quest state is saved with the party."""
import tui
from . import Quest, Step
from . import mire_lines as lines
from .story import PINE, CLEST, at_own_lotus

AREA = "Mucky Swamp"
BOSS = "Mire Parasite"
HP = 800
LOSSES = [lines.LOSS_0, lines.LOSS_1, lines.LOSS_2, lines.LOSS_3,
          lines.LOSS_4, lines.LOSS_5]


def stage(g):
    q = g.quests.quests.get("mire")
    return q.step if q and q.state == "active" else -1


def trapped(g):
    return stage(g) == 5 and not g.mire.get("dead")


def swamp(g):
    return not g.city and g.world.area.name == AREA


def boss_active(g):
    return swamp(g) and trapped(g)


def position(g):
    return g.world.x, g.world.y


def seal(g):
    if not swamp(g):  # Chapter skip
        return
    g.mire.update(boss=position(g), hp=HP, losses=0, weak=0)


def retreat_patch(g):
    x, y = g.mire["boss"]
    routes = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for step in range(1, 4):
            dest = x + dx * step, y + dy * step
            if not g.world.area.inside(*dest):
                break
            routes.append((step, dest))
    longest = max((step for step, _ in routes), default=0)
    return g.rng.choice([dest for step, dest in routes if step == longest]) if routes else (x, y)


def persistent_statuses(g):
    # Saves from before Regrowth stored only whether the stake was crafted.
    return g.mire.setdefault("statuses", {} if g.mire.get("stake") else {"Regrowth": 100})


def leave_fight(g, enemy):
    m = g.mire
    left = max(1, enemy.now("HP"))
    if getattr(enemy, "opening_hp", m["hp"]) - left < 200:
        m["weak"] = m.get("weak", 0) + 1
    m["hp"] = left
    return left


def victory(g):
    persistent_statuses(g).clear()
    g.mire.update(dead=True, hp=0)
    g.bag.take("Resin Stake")
    g.bag.add("Unusual Seed")


def guild(g):
    if g.city == "The City":
        if stage(g) == 1:
            g.mire["accepted"] = True


def at_city_gate(g):
    area = g.world.area
    return (not g.city and area.name == "Lush Expanse"
            and position(g) == area.entry_from("The City"))


def return_ori(g):
    g.mire["returned"] = True
    g.bag.take("Ori's Boot")


def needs_stake(g):
    return (trapped(g) and (g.mire.get("help") or g.mire.get("stake"))
            and not g.bag.count("Resin Stake"))


def goal(g):
    m = g.mire
    if needs_stake(g):
        return (f"Craft Resin Stake. Wood {g.bag.count('Wood')}/2, "
                f"Amber Resin {g.bag.count('Amber Resin')}/1. Gather in trees.")
    x, y = m["boss"]
    dx, dy = x - g.world.x, y - g.world.y
    route = " ".join(filter(None, [
        f"{abs(dy)} {'south' if dy > 0 else 'north'}" if dy else "",
        f"{abs(dx)} {'east' if dx > 0 else 'west'}" if dx else ""]))
    return f"Kill the parasite ({m['hp']} HP). {route or 'Fight here.'}"


QUEST = Quest("mire", "A Child in the Mire", tui.Conversation([]),
    desc="Spend a quiet day together at the Wild Lotus.",
    on_start=lambda g: setattr(g, "mire", {}),
    steps=[
        Step("Outside your Wild Lotus, choose Actions > Rest until morning. "
             "Ordinary rest doesn't count.",
             lambda g: g.mire.get("rested"), lines.MORNING),
        Step("Visit the Guild in The City.", lambda g: g.mire.get("accepted"), lines.GUILD),
        Step("Look for Ori in the Mucky Swamp.", swamp, lines.PRINTS),
        Step("Follow the prints to a tree patch in the swamp.",
             lambda g: swamp(g) and g.world.here.kind == "trees", lines.BOOT,
             on_done=lambda g: g.bag.add("Ori's Boot")),
        Step("Follow the tracks to a swamp pond.",
             lambda g: swamp(g) and g.world.here.kind == "pond",
             lines.FOUND + ["The water heaves. Thick cords of flesh knot across every way out."],
             on_done=seal),
        Step(goal, lambda g: g.mire.get("dead"), lines.AFTER, skip=victory),
        Step("Bring Ori to the city gate in the Lush Expanse.",
             at_city_gate, lines.RETURN, on_done=return_ori),
        Step("Return to your Wild Lotus.", at_own_lotus, lines.ROAD),
    ])


def talk(screen, dialogue):
    q = screen.game.quests["mire"]
    q.convo.add(dialogue)
    screen.play_convo(q.title, q.convo)


def rest(screen):
    g = screen.game
    talk(screen, lines.REST)
    minutes = 1440 - int(g.clock.now() // 60) % 1440 + 10 * 60

    def wake():
        restore(g)
        g.mire.update(rested=True)

    screen.timed("resting", minutes, 3, then=wake)


def restore(g):
    for who in (g.clest, g.pine):
        for stat in ("HP", "SP", "MP"):
            if stat in who.stats:
                who.stats[stat][0] = who.most(stat)


def recover(screen, enemy):
    g = screen.game
    m = g.mire
    w = g.world
    w.x, w.y = retreat_patch(g)
    w.area.reveal(w.x, w.y, w.sight)
    g.resting = False
    g.spend(60)
    restore(g)
    g.rest_gain.clear()
    g.healed.clear()
    screen.refresh()
    screen.scr.fade_from_black()
    tui._flush_input()
    if enemy.name != BOSS:
        return
    leave_fight(g, enemy)
    m.pop("stake_used", None)
    m["losses"] += 1
    dialogue = ([(PINE, "Clest. Can you hear me?"),
                 (CLEST, "It was moving under his skin, Pine."),
                 "Clest clamps a hand over her mouth. Pine waits.",
                 (CLEST, "I went to hit it and I could see his little face."),
                 (CLEST, "¥...How the hell am I supposed to fight that?"),
                 (PINE, "¥...I don't know."),
                 "He sits down beside her."] if m["losses"] == 1
                else LOSSES[(m["losses"] - 2) % len(LOSSES)])
    talk(screen, dialogue + stake_reveal(g))


def retreat(screen, enemy):
    leave_fight(screen.game, enemy)
    dialogue = stake_reveal(screen.game)
    if dialogue:
        talk(screen, dialogue)


def stake_reveal(g):
    m = g.mire
    if m["weak"] >= 2 and not m.get("help"):
        m["help"] = True
        return [
            "Pine peels a strand of black flesh off Clest's sleeve.",
            (PINE, "Look. Where it touched the sap, it's still curled up."),
            (CLEST, "¥...Give me that."),
            "She presses the strand into the resin. It shrivels.",
            (CLEST, "I can drive a stake through the part it drags behind it."),
            (PINE, "I'll coat it. We need two pieces of wood and some amber resin."),
        ]
    return []


def replenish(g):
    """Keep a source available if the player used the last resin elsewhere."""
    if not needs_stake(g):
        return
    a = g.world.area
    trees = [a.patch(*c) for c in a.cells() if a.patch(*c).kind == "trees"]
    for item, need in (("Wood", 2), ("Amber Resin", 1)):
        if g.bag.count(item) + sum(p.resources.get(item, 0) for p in trees) < need:
            for p in trees:
                p.resources[item] = need
                p.max_resources[item] = max(p.max_resources.get(item, 0), need)


def craft(screen):
    g = screen.game
    if g.bag.count("Resin Stake") or not trapped(g):
        return
    if g.bag.count("Wood") < 2 or not g.bag.count("Amber Resin"):
        tui.notify(screen.scr, "Gather 2 Wood and 1 Amber Resin in a tree patch.")
        return
    g.bag.take("Wood", 2)
    g.bag.take("Amber Resin")
    g.bag.add("Resin Stake")
    persistent_statuses(g)
    g.mire["stake"] = True
    screen.timed("sharpening", 10, 1)
    tui.notify(screen.scr, "Use the Resin Stake in Pine's Inventory. It costs Clest her turn.")


def options(screen):
    g = screen.game
    if stage(g) == 0 and at_own_lotus(g):
        return [tui.Option("Rest until morning", lambda: rest(screen), desc="Spend the day with Pine.",
                           details="Rest together until tomorrow morning. Ordinary rest doesn't count.")]
    if not trapped(g):
        return []
    m = g.mire
    actions = []
    if position(g) == tuple(m["boss"]):
        actions.append(tui.Option("Fight Parasite", lambda: fight(screen), desc=goal(g)))
    if needs_stake(g):
        actions.append(tui.Option("Craft Resin Stake", lambda: craft(screen), desc="2 Wood and 1 Amber Resin."))
    return actions


def can_stake(b):
    return (b.enemy.name == BOSS and b.enemy.alive and b.game.bag.count("Resin Stake")
            and trapped(b.game) and not b.game.mire.get("stake_used"))


def use_stake(b):
    if not can_stake(b):
        return
    g, foe = b.game, b.enemy
    g.mire["stake_used"] = True
    b._piercing = True
    try:
        b.impact(foe)
        status = b.statuses.get(foe, "Regrowth")
        if status:
            b.statuses.remove(status)
        persistent_statuses(g).pop("Regrowth", None)
        burn = min(200, foe.now("HP") - 1)
        if burn:
            foe.change("HP", -burn)
            b.changed(foe, -burn)
        b.say(f"Resin Stake!\n{foe.name} -{burn} HP", "attack", "yellow")
    finally:
        b._piercing = False
    if status:
        b.say("Regrowth removed!\nThe parasite no longer heals at the start of battle.", "alert", "yellow")
        effect = getattr(getattr(b, "fx", None), "on_status", None)
        if effect:
            effect(foe, "Regrowth removed")


def fight(screen):
    g = screen.game
    m = g.mire
    hp = m["hp"]
    opening = "The parasite surges out of the water."
    g.met.add(BOSS)
    screen.fight(BOSS, can_run=True, opening=opening, enemy_start={"HP": hp})
