"""Inventory actions and Pine's loadout for the test build."""
import combat
import tui
from . import fatten as fat, squads


def menu(gs, title, options, width=26, offset=0):
    def layout(c, r):
        x, y, w, h = gs._cols(c, r)["left"]
        mw, mh = min(width, w), min(len(options)+2, h)
        return x + min(w-mw, (w-mw)//2 + offset), y+(h-mh)//2, mw, mh
    return tui.Menu(gs.scr, 0, 0, 1, 1, options, title=title, layout=layout,
                    border_color="cyan", desc_panel=gs.info).run()


def recoveries(name, who):
    effect = squads.item_effect(name)
    gains = {}
    for key, stat in (("heal", "HP"), ("sp", "SP"), ("mp", "MP")):
        if stat in who.stats and effect.get(key):
            amount = min(effect[key], who.most(stat) - who.now(stat))
            if amount > 0:
                gains[stat] = amount
    return gains


def recover(g, name, who):
    gains = recoveries(name, who)
    if not gains or not g.bag.take(name):
        return None
    for stat, amount in gains.items():
        who.change(stat, amount)
    return who.name + "  " + ", ".join(f"+{n} {stat}" for stat, n in gains.items())


def equip_gear(g, name, slot):
    gear = g.equipment["Clest"]
    if not g.bag.take(name):
        return None
    if gear.get(slot):
        g.bag.add(gear[slot], force=True)
    gear[slot] = name
    g.clest.refresh()
    return f"Clest equipped {name}."


def use(gs, name, verb, slot=None):
    g = gs.game
    changed = False

    def finish(line):
        nonlocal changed
        if line:
            changed = True
            g.save_now()
            gs.refresh()
            tui.toast(gs.scr, line, title=name)
            return -1

    def act():
        nonlocal changed
        if name in fat.BAGS:
            if gs.member_window(g.pine, "cyan", preferred=name) == -1:
                changed = True
                return -1
            return
        if slot:
            return finish(equip_gear(g, name, slot))
        if name in fat.OILS:
            if fat.oil_line(g) and not tui.confirm(gs.scr, "Replace the current oil?", default_no=True):
                return
            return finish(fat.apply_oil(g, name))
        if name in fat.REPELLENTS:
            state = fat._fat(g)
            effect = fat.REPELLENTS[name][2]
            if "rest" in effect and state["smudge"] <= effect["rest"]:
                tui.notify(gs.scr, "The next rest is already protected.")
                return
            if "travel" in effect and state["travel"][1] > g.clock.now():
                if not tui.confirm(gs.scr, "Replace the travel repellent?", default_no=True):
                    return
            return finish(fat.light(g, name))
        choices = []
        for who in (g.clest, g.pine):
            gains = recoveries(name, who)
            preview = ", ".join(f"+{n} {k}" for k, n in gains.items())
            choices.append(tui.Option(who.name, lambda w=who: finish(recover(g, name, w)),
                                      enabled=bool(gains), desc=preview or "Nothing to restore.",
                                      details="\n".join(f"{k} {who.now(k)}/{who.most(k)}"
                                                        for k in who.stats)))
        menu(gs, "Give to", choices, 18, 9)
        return -1 if changed else None

    allowed = True
    reason = ""
    if slot or name in fat.BAGS:
        allowed = gs.allowed("status") and gs.allowed("status.clest" if slot else "status.pine")
        reason = "Equipment is unavailable during this objective."
    elif name in combat.BATTLE_ITEMS:
        allowed = any(recoveries(name, who) for who in (g.clest, g.pine))
        reason = "Nothing to restore."
    menu(gs, name, [tui.Option(verb, act, enabled=allowed, desc=name if allowed else reason,
                                details=description(g, name)),
                    tui.Option("Back", lambda: -1, desc="Return to Inventory.")],
         max(22, len(name)+8))
    return -1 if changed else None


def description(g, name):
    if name in fat.BAGS:
        return f"Status > Pine\n+{fat.BAGS[name][2]} slots\nCarrying {len(fat.bags_on(g))}/{fat.MAX_BAGS}"
    if name in fat.OILS:
        return fat.oil_line(g) or "No active oil."
    if name in fat.REPELLENTS:
        return "\n".join(fat.repellent_lines(g)) or "No active repellent."
    if name in combat.BATTLE_ITEMS:
        e = squads.item_effect(name)
        gains = [f"+{e[k]} {label}" for k, label in (("heal", "HP"), ("sp", "SP"), ("mp", "MP")) if e.get(k)]
        if not gains:
            return "Battle only. Open Inventory on Pine's turn."
        if e.keys() - {"heal", "sp", "mp"}:
            gains.append("Other effects apply only in battle.")
        return "\n".join(gains)
    return fat._gm["module"].ITEMS[name][2]


def effect_label(name):
    if name in fat.FOOD_NOW:
        stat, n = fat.FOOD_NOW[name]
        return f"+{n}{stat}"
    if name in fat.BAGS:
        return f"+{fat.BAGS[name][2]} slots"
    e = squads.item_effect(name)
    if not e and combat.BATTLE_ITEMS.get(name):
        e = {"heal": combat.BATTLE_ITEMS[name]}
    gains = [f"+{e[k]}{stat}" for k, stat in (("heal","HP"), ("sp","SP"), ("mp","MP")) if e.get(k)]
    if gains:
        return " ".join(gains)
    if name in fat.REPELLENTS:
        return "Repel"
    if name in fat.OILS:
        return "Oil"
    return " ".join(k.title() for k in e)


def decorate(gs, option):
    name = getattr(option, "name", None)
    if not name:
        return
    effect = effect_label(name)
    if effect:
        option.kind = effect
    slot = fat._gm["module"].EQUIP.get(name)
    if slot or name in fat.BAGS:
        verb = "Equip"
    elif name in fat.REPELLENTS:
        verb = "Light"
    elif name in fat.OILS:
        verb = "Apply"
    elif name in combat.BATTLE_ITEMS:
        if not squads.item_effect(name).keys() & {"heal", "sp", "mp"}:
            option.details = description(gs.game, name)
            def explain():
                tui.notify(gs.scr, option.details, title=name)
            option.fn = explain
            return
        verb = "Use"
    elif name in fat.BANES or name in fat.CAMP_GEAR or name == "Resin Torch":
        option.details = "Active while carried."
        return
    else:
        return  # food, quest items and runes keep their own handlers
    option.fn = lambda: use(gs, name, verb, slot)
    extra = option.details if slot else description(gs.game, name)
    option.details = f"Enter: {verb}\n{extra}"


def change_bag(g, index, incoming):
    """A swap returns the old bag to the slot freed by the new one."""
    worn = fat.bags_on(g)
    if incoming is not None and incoming not in fat.BAGS:
        return None
    if index == len(worn) and incoming:
        return fat.equip_bag(g, incoming)
    if not 0 <= index < len(worn):
        return None
    old = worn[index]
    if not incoming:
        if g.bag.used_slots + 1 > g.bag.capacity - fat.BAGS[old][2]:
            return None
        worn.pop(index)
        g.bag.capacity -= fat.BAGS[old][2]
    else:
        delta = fat.BAGS[incoming][2] - fat.BAGS[old][2]
        if incoming == old or g.bag.used_slots > g.bag.capacity + delta or not g.bag.take(incoming):
            return None
        worn[index] = incoming
        g.bag.capacity += delta
    g.bag.add(old, force=True)
    return f"Pine equipped {incoming}." if incoming else f"Removed {old}."


def battle_items(b):
    from quests import mire
    return [opt for opt in b.game.bag.options(stacked=False)
            if (mire.can_stake(b) if opt.name == "Resin Stake" else opt.name in combat.BATTLE_ITEMS)]


def battle_inventory(view, targeted):
    options = battle_items(view.b)
    if not options:
        return
    for opt in options:
        if opt.name == "Resin Stake":
            opt.kind = "Pierce"
            opt.fade = True
            opt.desc = "Uses Clest's turn. Removes Regrowth."
            opt.details = "Burns up to 200 HP. Cannot kill. Once per attempt."
            opt.fn = targeted("item", opt.name)
            continue
        opt.kind = effect_label(opt.name)
        opt.fn = targeted("item", opt.name, squads.item_for_ally(opt.name),
                          bool(squads.FOE_EFFECTS.intersection(squads.item_effect(opt.name))))
    options.sort(key=lambda opt: opt.name != "Resin Stake")
    options.append(tui.Option("Back", lambda: -1))
    height = len(options)+2
    from .turnflow import DeclarationMenu
    DeclarationMenu(view, view.scr, 6, 9, 32, height, options, title="Inventory", border_color="cyan", fade=True,
             layout=view._popup(6, 9, 32, height), desc_panel=view._info()).run()
