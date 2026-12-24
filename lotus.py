"""
lotus.py - the Lotus: a (rented) nomadic base where Pine levels up.

In a city you pay to use a lotus for a while (1 silver for 24 game hours).
Out in the wilds Pine will build one for free; that comes later, and it
will call the same run() below.

Inside, Pine can:
    Consume   pick materials one at a time into a window (up to 5), then
              Consume them all at once (or Clear), 1 minute each. New materials are worth
              the most, repeats give less and less
    Cook      handed in by the caller (the game screen has the real
              cooking screen); greyed out when there's none
    Craft     the same: the game screen hands in its crafting screen
    ...and Upgrade Seeker / Store, greyed out for now.

Game time keeps burning while you're inside: every minute Pine spends
(consuming, cooking, sleeping) counts against the rental.

State lives in game.lotus (made on first use):
    until     game second when the rental ends (0 = never rented)
    paused    optional: expiry is suspended until the rental resumes
    visits    number of times the Lotus was entered
    xp        Pine's XP toward the next level
    consumed  material -> how many times Pine has eaten it

Mod keys used (see mods.py / README section 4):
    lotus.rent       price in copper
    lotus.duration   rental length in game minutes
    keeper.xp        XP one consumed material gives (ctx: item, rarity,
                     times)

Everything marked PLACEHOLDER is a number waiting for real values.
Entry points:
    enter(scr, game, cook=None)   rent if needed, then go inside
    blocked(game)                 why the Lotus can't be entered, or None
"""

import os
import tui
import screen_sizes
import station
import weapons

from items.runes import RUNE_RECIPES

GOLD = 10000                     # copper per gold
SILVER = 100                      # copper per silver

RENT = {
    "price": 1 * SILVER,          # copper (1 silver)
    "minutes": 24 * 60,           # 24 game hours
}

MAX_SLOTS = 5                     # materials the Consume window holds

CONSUME = {
    "minutes": 1,                 # PLACEHOLDER: game time per material
    "step": 1,                    # each time the same item is eaten, it is
                                  # worth this much less (down to 0; an item
                                  # worth 0 is no longer listed)
    # XP a material is worth the first time, by rarity. PLACEHOLDER
    "value": {"trash": 1, "common": 3, "uncommon": 7, "rare": 12,
              "epic": 30, "legendary": 80},
}

# What a level-up gives Pine. PLACEHOLDER; later this should be stat mods
# (README section 9, gap 1) instead of editing his pools directly.
LEVEL_GAIN = {"HP": 5, "MP": 3}


def xp_to_next(level):
    """XP needed to go from `level` to the next. PLACEHOLDER curve."""
    return 10 * level


# ------------------------------------------------------------------ state

def state(game):
    s = getattr(game, "lotus", None)
    if s is None:
        s = game.lotus = {"until": 0, "xp": 0, "consumed": {}}
    return s


def money(copper, compact=False):
    """100 copper = 1 silver; 100 silver = 1 gold."""
    gold, remainder = divmod(abs(int(copper)), GOLD)
    silver, coins = divmod(remainder, SILVER)
    units = [(gold, "gold", "g"), (silver, "silver", "s"),
             (coins, "copper", "c")]
    parts = [f"{n}{short}" if compact else f"{n} {name}"
             for n, name, short in units if n]
    return ("-" if copper < 0 else "") + (" ".join(parts) or
                                          ("0c" if compact else "0 copper"))


def price(game):
    return max(0, round(game.mods.apply("lotus.rent", RENT["price"], {})))


def duration(game):
    """Rental length in game minutes."""
    return max(1, round(game.mods.apply("lotus.duration",
                                        RENT["minutes"], {})))


def expiry_paused(game):
    return bool(state(game).get("paused", False))


def pause_rental(game):
    """Freeze a currently active rental (or leave an unrented Lotus alone)."""
    if time_left(game) > 0:
        state(game)["paused"] = True


def resume_rental(game):
    """Resume with a full rental period after a special paused rental."""
    s = state(game)
    if s.pop("paused", False):
        s["until"] = game.clock.now() + duration(game) * 60


def time_left(game):
    if expiry_paused(game):
        return duration(game) * 60
    return max(0, state(game)["until"] - game.clock.now())


def active(game):
    return time_left(game) > 0


def left_text(game):
    if expiry_paused(game):
        return "Expiry paused"
    mins = int(time_left(game) // 60)
    h, m = divmod(mins, 60)
    return f"{h}h {m:02d}m"


def blocked(game):
    """Why the Lotus can't be entered right now, or None if it can."""
    if active(game) or game.copper >= price(game):
        return None
    hours = duration(game) / 60
    hours = int(hours) if hours == int(hours) else round(hours, 1)
    return (f"{money(price(game))} for {hours} hours. You have "
            f"{money(game.copper)}.")


# ------------------------------------------------------------------ renting

def rent(scr, game):
    """Pay for another stretch. If a rental is still running the new time
    is added after it (nothing is wasted). Returns True if it was paid."""
    cost, minutes = price(game), duration(game)
    if game.copper < cost:
        tui.sfx("error")
        tui.notify(scr, f"Renting a lotus costs {money(cost)}. "
                        f"You have {money(game.copper)}.", title="Lotus")
        return False
    hours = minutes / 60
    shown = f"{hours:g}" if hours != int(hours) else f"{int(hours)}"
    paused = game.mods.apply("lotus.pause_on_rent", False, {})
    prompt = (f"Rent a lotus for {money(cost)}? The rental will not expire until your tutorial ends."
              if paused else f"Rent a lotus for {shown} hours? It costs {money(cost)}.")
    if not tui.confirm(scr, prompt, width=40):
        return False
    game.copper -= cost
    s = state(game)
    s["until"] = max(s["until"], game.clock.now()) + minutes * 60
    if paused:
        pause_rental(game)
    game.save_now()
    tui.sfx("coin")
    return True


# ------------------------------------------------------------------ levelling

def consumable(item):
    """Pine can eat any item that isn't gear and wasn't crafted or cooked
    (so raw materials, valuables like a Pond Pearl, uncooked bulbs...)."""
    import game as g
    return (item in g.ITEMS and g.ITEMS[item][0] != "Quest" and item not in g.EQUIP
            and item not in g.RECIPES and item not in getattr(g, "CRAFT_RECIPES", {}))


def xp_for(game, item, rarity, times):
    """XP the next `item` is worth, having eaten it `times` times."""
    base = CONSUME["value"].get(str(rarity).lower(), 1)
    xp = max(0, base - CONSUME["step"] * times)
    xp = game.mods.apply("keeper.xp", xp, {"item": item, "rarity": rarity,
                                          "times": times})
    return max(0, round(xp, 2))


def consume(game, item, rarity):
    """Pine eats one material. Returns (xp gained, levels gained)."""
    s = state(game)
    times = s["consumed"].get(item, 0)
    gained = xp_for(game, item, rarity, times)
    s["consumed"][item] = times + 1
    return gained, grant_xp(game, gained)


def grant_xp(game, xp):
    """Give Pine XP; level him up as consuming would. Returns levels."""
    s = state(game)
    s["xp"] += xp
    levels = 0
    pine = game.pine
    while s["xp"] >= xp_to_next(pine.level):
        s["xp"] -= xp_to_next(pine.level)
        pine.level += 1
        levels += 1
        game.clest.gain_points()          # Pine's levels give Clest her points
        for stat, n in LEVEL_GAIN.items():
            if stat in pine.stats:
                pine.stats[stat][0] += n
                pine.stats[stat][1] += n
    s["xp"] = round(s["xp"], 2)
    return levels


# ------------------------------------------------------------------ screens

class _Done(Exception):
    """Closes the Consume screen from inside a key handler."""


class _MatOption(tui.ItemOption):
    """A material row with its tag (Untried) pushed right, next to the
    amount, instead of sitting right after the name."""

    def segments(self, width, name_w, amount_w=0):
        amount = "" if self.amount is None else str(self.amount).rjust(amount_w)
        amount_x = width - len(amount)
        out = [(0, self.name[:max(0, amount_x - 1)], self.rarity_fg)]
        if self.kind:
            kind_x = max(len(self.name) + 1, amount_x - len(self.kind) - 2)
            out.append((kind_x, self.kind, self.kind_fg))
        if amount:
            out.append((amount_x, amount, None))
        return out


def can_fuse(game, rune):
    q = game.quests["honest_living"]
    if rune == "Ward Rune" and q.state == "active" and q.step == 5:
        if not (game.at_wild_lotus() and game.world.area.name == "Lush Expanse" and
                game.world.here.lotus_claimed):
            return False
    return (rune in RUNE_RECIPES and rune in game.known_recipes and not game.bag.count(rune)
            and "Ward" not in game.pine.spells
            and all(game.bag.count(i) >= n for i,n in RUNE_RECIPES[rune].items()))

def fuse(game, rune, wild=False):
    if wild:
        if not game.at_wild_lotus() or not game.world.here.lotus_claimed:
            return False
    elif not game.city or not active(game):
        return False
    q = game.quests["honest_living"]
    if q.state == "locked" or (q.state == "active" and q.step < 5):
        return False
    if not can_fuse(game,rune):
        return False
    for i,n in RUNE_RECIPES[rune].items():
        game.bag.take(i,n)
    game.bag.add(rune)
    return True

def run(scr, game, cook=None, on_progress=None, wild=False, craft=None, party_screen=None):
    """Inside the Lotus. cook: optional fn() that opens the cooking screen
    (the game screen passes its own); without it Cook is greyed out.
    craft: the same for the crafting screen and Craft."""
    pine = game.pine

    # Layout like the camp cooking screen: a double frame, a left and a
    # right column of the same width, and the middle gets the rest.
    #   left:   status, services     middle: the Consume panels
    #   right:  Info
    BTN_W = 14
    service_height = 16 if party_screen is not None else 14

    def geom(c, r):
        x, y, w, h = screen_sizes.frame(c, r)
        side = max(23, min(30, (w - 2) // 4))
        mid_w = w - 2 - 2 * side
        list_w = mid_w - 1 - BTN_W
        mx = x + 1 + side
        return {"frame": (x, y, w, h),
                "status": (x + 1, y + 1, side, 9),
                "services": (x + 1, y + 10, side, max(6, min(service_height, h - 11))),
                "info": (x + w - 1 - side, y + 1, side, h - 2),
                "list": (mx, y + 1, list_w, 12),
                "buttons": (mx + list_w + 1, y + 1, BTN_W, 6),
                "window": (mx, y + 13, mid_w, 9)}

    def at(name):
        return lambda c, r: geom(c, r)[name]

    frame = tui.Panel(scr, 0, 0, 1, 1, title="Lotus", border="double",
                      border_color="magenta", layout=at("frame"))
    status = tui.Panel(scr, 0, 0, 1, 1, title="Pine", border="round",
                       border_color="magenta", layout=at("status"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                         footer=game.main_quest_info, layout=at("info"))

    def draw_status():
        s = state(game)
        status.clear_content()
        status.write(0, f"Level {pine.level}", fg="cyan", bold=True)
        need = xp_to_next(pine.level)
        filled = round(12 * min(1.0, s["xp"] / need))
        status.write(1, "█" * filled + "░" * (12 - filled), fg="cyan")
        status.write(1, f"{s['xp']:g}/{need} XP", fg="gray", align="right")
        status.write(3, "Lotus" if wild else "Rental", fg="gray")
        status.write(3, "Free" if wild else left_text(game) + ("" if expiry_paused(game) else " left"), align="right",
                     fg="green" if wild or time_left(game) > 3600 else "yellow")
        status.write(4, game.time_text(), fg="gray")
        status.write(5, f"Spells equipped: {len(pine.equipped_spells())}/{pine.spell_slots()}", fg="cyan")
        status.write(6, "Funds", fg="gray")
        status.write(6, money(game.copper, compact=True), fg="yellow", align="right")

    def spend_bar(word, minutes):
        """Game time passing, with a progress bar (not instant)."""
        game.spend(minutes)
        tui.wait(scr, word, seconds=min(3.0, 0.8 + 0.25 * minutes),
                 slots=3, hold=0,
                 status=lambda k: f"+{round(minutes * k)} min")

    def sleep():
        hours = game.rng.randint(*game.REST_HOURS)
        game.resting = True
        try:
            spend_bar("sleeping", hours * 60)
        finally:
            game.resting = False
        tui.report(scr, tui.report_groups(
            ("Recovery", game.rest_lines() + game.heal_lines() or
                         ["No recovery needed."]),
            ("Time", [tui.ReportLine("Time spent", "gray", value=f"{hours}h"),
                      tui.ReportLine("Now", "gray", value=game.clock_text())])),
                   title="Sleep")
        return None

    def expired():
        tui.sfx("error")
        tui.report(scr, ["The Lotus folds its petals shut.",
                         "The rental has run out."], title="Lotus",
                   border_color="yellow")

    def guard(fn):
        """Run a service, then refresh and see if the rental ran out."""
        def wrapped():
            result = fn()
            if on_progress:
                on_progress()
            refresh_services()
            game.save_now()
            draw_status()
            if not wild and not active(game):
                expired()
                return -1
            return result
        return wrapped

    def consume_screen():
        """Compact service popup: materials, consumption queue and details.
        Pressing a material puts ONE into
        the window (up to MAX_SLOTS). Consume eats everything in the queue;
        Cancel exits without spending the queued items."""
        owned = [o for o in game.bag.options(stacked=False) if consumable(o.name)]
        # an item eaten until it's worth nothing is no longer listed
        mats = [_MatOption(o.name, "", o.amount, rarity=o.rarity)
                for o in owned
                if xp_for(game, o.name, o.rarity,
                          state(game)["consumed"].get(o.name, 0)) > 0]
        if not mats:
            tui.notify(scr, "You have nothing to consume." if not owned
                       else "Nothing you carry has anything left to give.",
                       title="Consume")
            return
        by_name = {o.name: o for o in mats}
        queue = []                       # names waiting in the window
        def service_at(name):
            return station.at(name, service=True)
        popup = tui.Panel(scr, 0, 0, 1, 1, title="Consume", border="double",
                          border_color="cyan", layout=service_at("frame"))
        popup.dim_below = True
        material_info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                                      center_headings=True, layout=service_at("info"))
        win = tui.Panel(scr, 0, 0, 1, 1, title="Consumption",
                        border="round", border_color="cyan",
                        layout=service_at("mid"))

        def times_eaten(name, extra=0):
            return state(game)["consumed"].get(name, 0) + extra

        def batch_xp():
            """XP the window is worth, counting the decay within it."""
            total, seen = 0, {}
            for name in queue:
                total += xp_for(game, name, by_name[name].rarity,
                                times_eaten(name, seen.get(name, 0)))
                seen[name] = seen.get(name, 0) + 1
            return round(total, 2)

        def draw_window():
            win.clear_content()
            for i in range(MAX_SLOTS):
                if i < len(queue):
                    o = by_name[queue[i]]
                    win.write(i, f"{i + 1}. {queue[i]}",
                              fg=tui.rarity_color(o.rarity))
                else:
                    win.write(i, f"{i + 1}. ·", fg="gray")
            win.write(5, "─" * win.iw, fg="gray")
            win.write(6, "Total XP", fg="cyan")
            win.write(6, f"{batch_xp():g}", fg="cyan", align="right")
            win.write(7, "Time", fg="gray")
            win.write(7, f"{len(queue) * CONSUME['minutes']} min",
                      fg="gray", align="right")
        def refresh():
            for o in menu.options:
                if isinstance(o, tui.ItemOption):
                    queued = queue.count(o.name)
                    left = game.bag.count(o.name) - queued
                    o.amount, o.enabled = left, left > 0
                    n = times_eaten(o.name)
                    o.kind = ""  # consumption history belongs in the info card
                    worth = xp_for(game, o.name, o.rarity,
                                   times_eaten(o.name, queued))
                    seen = ("Never eaten before." if not n else
                            f"Eaten {n} time{'s' if n != 1 else ''} before.")
                    from game import ITEMS
                    rarity = o.rarity
                    o.details = [
                        tui.DetailLine(o.name, fg=tui.rarity_color(rarity),
                                       value=rarity, value_fg=tui.rarity_color(rarity)),
                        station.Divider(),
                        tui.DetailLine("Available", value=str(left)),
                        tui.DetailLine("Queued", value=str(queued)),
                        station.Divider(),
                        tui.DetailLine("Next XP", value=f"{worth:g}", value_fg="cyan"),
                        tui.DetailLine(seen),
                        tui.DetailLine(f"{CONSUME['minutes']} min each"),
                        station.Divider(),
                        tui.DetailLine(ITEMS[o.name][2], fg="gray"),
                    ]
            consume_option.enabled = bool(queue)
            draw_window()

        def add(name):
            def fn():
                if len(queue) >= MAX_SLOTS:
                    tui.sfx("error")
                    tui.toast(scr, f"The window holds {MAX_SLOTS}.",
                              border_color="yellow")
                    return None
                if xp_for(game, name, by_name[name].rarity,
                          times_eaten(name, queue.count(name))) <= 0:
                    tui.sfx("error")
                    tui.toast(scr, "That has nothing left to give.",
                              border_color="yellow")
                    return None
                queue.append(name)
                refresh()
                return None
            return fn

        def do_consume():
            if not queue:
                tui.sfx("error")
                return
            gained, levels, n = 0, 0, len(queue)
            for name in queue:
                if game.bag.take(name):
                    g, lv = consume(game, name, by_name[name].rarity)
                    gained, levels = gained + g, levels + lv
            queue.clear()
            spend_bar("consuming", CONSUME["minutes"] * n)
            game.save_now()
            for i in reversed(range(len(menu.options))):
                o = menu.options[i]
                if isinstance(o, tui.ItemOption) and not game.bag.count(o.name):
                    menu.remove_option(i)
            refresh()
            draw_status()
            tui.sfx("heal")
            tui.toast(scr, f"Consumed {n}: +{gained:g} XP",
                      border_color="cyan")
            if levels:
                tui.sfx("quest")
                gain = ", ".join(f"{stat} +{v * levels}"
                                 for stat, v in LEVEL_GAIN.items()
                                 if stat in pine.stats)
                pts = levels * weapons.POINTS_PER_LEVEL
                sk = levels * weapons.SKILL_POINTS_PER_LEVEL
                tui.report(scr, [f"Pine reached level {pine.level}!",
                                 gain + "  (PLACEHOLDER)",
                                 f"Clest gets {pts} attribute points",
                                 f"and {sk} Skill Point{'s' if sk != 1 else ''}."],
                           title="Level up", border_color="cyan")
                draw_status()
            # Let a quest advance immediately at the point of consumption;
            # return to the services list if its permissions changed.
            moved = on_progress() if on_progress else False
            if moved or (not wild and not active(game)):
                menu._close()
                raise _Done()

        for o in mats:
            o.fn = add(o.name)
            o.desc = ""
            o.kind_fg = "yellow"
        consume_option = tui.Option("Consume", do_consume, enabled=False,
                                    desc="Consume all queued materials.")
        menu = tui.Menu(scr, 0, 0, 1, 1, layout=service_at("list"),
                        options=mats + [tui.Separator(), consume_option,
                                        tui.Option("Cancel", lambda: -1,
                                                   desc="Leave without consuming queued materials.")],
                        title="Materials", border_color="cyan",
                        desc_panel=material_info)
        refresh()
        win.on_draw = lambda p: draw_window()
        try:
            menu.run()
        except _Done:
            pass
        finally:
            for panel in (win, material_info, popup):
                panel.close()
            scr.invalidate()
            scr.render()

    def cook_option():
        if cook is None:
            return tui.Option("Cook", enabled=False,
                              desc="Pine cooks with what you have.",
                              details="Open the Lotus from the game to use "
                                      "the cooking screen.")
        return tui.Option("Cook", guard(lambda: (cook(), None)[1]),
                          desc="Pine cooks with what you have.",
                          details="Cook freely at the Lotus; no campfire needed." if wild else
                                  "Raw things in, food out. Cooking time counts against the rental.")

    def craft_option():
        if craft is None or not game.crafting_unlocked():
            return tui.Option("Craft", enabled=False,
                              desc="Make things from materials.",
                              details="Not yet.")
        return tui.Option("Craft", guard(lambda: (craft(), None)[1]),
                          desc="Make things from materials.",
                          details="Materials in, tools and gear out." if wild else
                                  "Materials in, tools and gear out. Crafting time "
                                  "counts against the rental.")

    def enchant_option():
        import enchanting
        if not enchanting.unlocked(game):
            return tui.Option("Enchant", enabled=False,
                              desc="Feed materials to gear.", details="Not yet.")
        return tui.Option("Enchant", guard(lambda: (enchanting.screen(scr, game, wild), None)[1]),
                          desc="Feed materials to gear.",
                          details="Sacrifice a material to see its roll. "
                                  "Commit to fill one slot permanently or discard "
                                  "the roll to keep the slot open.")

    def attributes_option():
        import attributes
        return tui.Option(
            "Attributes", guard(lambda: (attributes.spend_screen(scr, game),
                                         None)[1]),
            desc="Clest spends her attribute points.",
            details="Pine's level-ups give Clest points. Spend them here, "
                    "and only here.")

    def skills_option():
        import skillweb
        return tui.Option(
            "Skills", guard(lambda: (skillweb.open_for(scr, game), None)[1]),
            desc="Clest learns active skills.",
            details="Pine's level-ups give Clest 1 Skill Point each. Learn a "
                    "skill to reveal the ones beyond it.")

    def loadout_option():
        return tui.Option(
            "Loadout", guard(lambda: (choose_loadout(scr, game), None)[1]),
            desc="Equip Clest's skills or Pine's spells.",
            details="Only equipped abilities appear in battle. Both start "
                    "with 2 slots and gain more as Pine levels up.")

    def crucible():
        q = game.quests["honest_living"]
        frame = tui.Panel(scr, 0, 0, 1, 1, title="Rune Crucible", border="double",
                          border_color="magenta", layout=station.at("frame"))
        frame.dim_below = True
        recipe_info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Recipe", center_headings=True,
                                    layout=station.at("info"))
        art = tui.Panel(scr, 0, 0, 1, 1, border=None, layout=station.at("mid"))
        try:
            cells = tui.load_frames(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                 "images", "crucible.png"), 1, "color")[0]
            # A single-frame native-size animation redraws correctly on resize.
            art.play([cells], 1000, align="bottom")
        except (OSError, ValueError):
            art.write(art.ih//2, "Rune Crucible", fg="magenta", align="center")

        def make(rune):
            def synthesize():
                if fuse(game, rune, wild=wild):
                    tui.report(scr, [f"{rune} acquired.", "Use it from Inventory to learn its spell."], title="Rune Crucible",
                               place=lambda c,r,w,h: ((c-w)//2,(r-h)//2))
                    return -1
            return synthesize
        options = []
        for rune, needs in RUNE_RECIPES.items():
            if rune not in game.known_recipes:
                continue
            from game import ITEMS
            from combat import SPELLS
            spell = rune.removesuffix(" Rune")
            data = SPELLS[spell]
            effects = [f"Learn <{spell}>", f"Cost: {data['mp']} MP", data["desc"]]
            details = station.recipe_details(rune, needs, game.bag, ITEMS, effects)
            options.append(tui.ItemOption(rune, "", None, fn=make(rune), rarity=ITEMS[rune][1],
                           enabled=can_fuse(game,rune) and q.state!="locked" and not (q.state=="active" and q.step<5),
                           details=details))
        if not options:
            options.append(tui.Option("No recipes yet", enabled=False,
                                      desc="Acquire one of each ingredient to discover recipes."))
        options.append(tui.Option("Back",lambda:-1))
        try:
            tui.Menu(scr, 0, 0, 1, 1, options, title="Recipes", border_color="magenta",
                     layout=station.at("list"), desc_panel=recipe_info).run()
        finally:
            for panel in (art, recipe_info, frame):
                panel.close()
            scr.invalidate()
            scr.render()

    def soon(label, desc):
        return tui.Option(label, enabled=False, desc=desc,
                          details="Coming later.")

    options = [
        tui.Option("Consume", guard(consume_screen),
                   desc="Pine eats items to level up.",
                   details="Anything that isn't gear or cooked or crafted works. New ones give the most XP. Eating the same "
                           "one again gives 1 less each time, down to nothing. Only Pine "
                           "consumes."),
        attributes_option(),
        skills_option(),
        loadout_option(),
        tui.Option("Rune Crucible", guard(crucible), desc="Fuse materials into spell runes."),
        cook_option(),
        craft_option(),
        enchant_option(),
        tui.Option("Sleep", guard(sleep),
                   desc="Rest in the Lotus.",
                   details="Takes 3 to 5 hours, and the rental keeps "
                           "running. Both of you recover 5% of every bar "
                           "per hour."),
        soon("Store", "Leave things you don't want to carry."),
        tui.Separator(),
        tui.Option("Leave", lambda: -1, desc="Step out." if wild else "Step out. The rental keeps running.", details="Return for free any time." if wild else "You can come back until it ends."),
    ]
    if party_screen is not None:
        options[-2:-2] = [
            tui.Option("Status", guard(lambda: party_screen.status(desc_panel=info)),
                       desc="Check Clest and Pine's stats and equipment."),
            tui.Option("Inventory", guard(party_screen.inventory),
                       desc="Check the bag and use items."),
        ]
    native_enabled = {o: o.enabled for o in options}
    native_details = {o: getattr(o, "details", "") for o in options}

    def refresh_services():
        for o in options:
            if not o.selectable:
                continue
            allowed = o.label == "Cook" or game.mods.apply("lotus.service.allowed", True,
                                      {"service": o.label})
            o.enabled = native_enabled[o] and allowed
            o.details = native_details[o] if allowed else "Not now. Check your current objective."
            if o.label == "Leave" and expiry_paused(game):
                o.details = "You can gather more materials and return without paying again while expiry is paused."

    refresh_services()
    menu = tui.Menu(scr, 0, 0, 1, 1, options=options, title="Services",
                    border_color="magenta", desc_panel=info,
                    layout=at("services"))
    try:
        draw_status()
        menu.run()
    finally:
        for p in (status, info, frame):
            p.close()
        scr.invalidate()
        scr.render()


def enter(scr, game, cook=None, on_progress=None, craft=None, party_screen=None):
    """The Lotus option: pay if there's no rental running, then go in."""
    if not active(game) and not rent(scr, game):
        return
    s = state(game)
    s["visits"] = s.get("visits", 0) + 1
    if on_progress:
        on_progress()
    game.save_now()
    run(scr, game, cook, on_progress=on_progress, craft=craft, party_screen=party_screen)


def choose_loadout(scr, game):
    """Pick the party member whose loadout to edit inside the Lotus."""
    def layout(c, r):
        w, h = 28, 5
        return (c-w)//2, (r-h)//2, w, h
    tui.Menu(scr, 0, 0, 1, 1, [
        tui.Option("Clest", lambda: loadout_screen(scr, game), desc="Equip skills."),
        tui.Option("Pine", lambda: spell_loadout_screen(scr, game), desc="Equip spells."),
        tui.Option("Back", lambda: -1),
    ], title="Loadout", border_color="magenta", layout=layout).run()


def spell_loadout_screen(scr, game):
    """Toggle learned spells and change battle hotkey order at the Lotus."""
    import combat
    from testcontent.turnflow import key_for
    pine = game.pine
    frame = tui.Panel(scr, 0, 0, 1, 1, title="Pine - Loadout", border="double",
                      border_color="magenta", layout=station.at("frame"))
    frame.dim_below = True
    slots = tui.Panel(scr, 0, 0, 1, 1, title="Spell Slots", border="round",
                      border_color="cyan", layout=station.at("mid"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Spell", center_headings=True,
                         layout=station.at("info"))
    learned = [n for n in dict.fromkeys(pine.spells) if n in combat.SPELLS]
    options = []

    def draw_slots():
        slots.clear_content()
        equipped = pine.equipped_spells()
        for i in range(pine.spell_slots()):
            name = equipped[i] if i < len(equipped) else None
            slots.write(i * 2, f"{key_for(i)}. {name or '(empty)'}",
                        fg="cyan" if name else "gray")

    def refresh():
        equipped = pine.equipped_spells()
        for name, option in zip(learned, options):
            on = name in equipped
            data = combat.SPELLS[name]
            option.fg = "cyan" if on else None
            option.desc = f"Equipped: {key_for(equipped.index(name))}" if on else "Learned"
            option.details = (f"{data['mp']} MP\n{data['desc']}\n\n" +
                              ("Enter: unequip\nLeft/Right: reorder" if on else "Enter: equip"))
        draw_slots()

    def toggle(name, option):
        if name in pine.equipped_spells():
            pine.unequip_spell(name)
            tui.sfx("back")
        elif not pine.equip_spell(name):
            tui.sfx("error")
            option.details = "All spell slots are full. Unequip a spell first."
            return
        refresh()

    for name in learned:
        opt = tui.Option(name)
        opt.fn = lambda n=name, o=opt: toggle(n, o)
        options.append(opt)
    if not options:
        options.append(tui.Option("No spells learned", enabled=False))
    options.append(tui.Option("Back", lambda: -1))
    class SpellLoadout(tui.Menu):
        ui_hints = ["Left/Right reorder"]
        def handle_key(self, key):
            if key not in ("left", "right", "a", "d"):
                return super().handle_key(key)
            equipped = pine.equipped_spells()
            if self.index < len(learned) and learned[self.index] in equipped:
                i = equipped.index(learned[self.index])
                j = i + (-1 if key in ("left", "a") else 1)
                if 0 <= j < len(equipped):
                    equipped[i], equipped[j] = equipped[j], equipped[i]
                    pine.spell_loadout = equipped
                    refresh()
                    tui.sfx("move")
            return True
    slots.on_draw = lambda panel: draw_slots()
    try:
        refresh()
        SpellLoadout(scr, 0, 0, 1, 1, options, title="Learned",
                     border_color="cyan", layout=station.at("list"), desc_panel=info).run()
    finally:
        for panel in (info, slots, frame):
            panel.close()
        scr.invalidate()
        scr.render()


def loadout_screen(scr, game):
    """Equip and unequip Clest's learned active skills (Enter toggles)."""
    import active_skills
    seeker = game.clest
    game.loadout_visits = getattr(game, "loadout_visits", 0) + 1   # (tutorial)
    frame = tui.Panel(scr, 0, 0, 1, 1, title="Loadout", border="double",
                      border_color="magenta", layout=station.at("frame"))
    frame.dim_below = True
    slots = tui.Panel(scr, 0, 0, 1, 1, title="Slots", border="round",
                      border_color="gray", layout=station.at("mid"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Skill", center_headings=True,
                         layout=station.at("info"))

    def draw_slots():
        slots.clear_content()
        equipped = seeker.equipped()
        for i in range(seeker.skill_slots()):
            key = equipped[i] if i < len(equipped) else None
            name = f"[{active_skills.SKILLS[key].name}]" if key else "(empty)"
            slots.write(i * 2, f"{i + 1}. {name}"[:slots.iw],
                        fg="yellow" if key else "gray")

    def mark(option, key):
        """Equipped skills are drawn yellow; the info says which slot."""
        sk = active_skills.SKILLS[key]
        on = key in seeker.equipped()
        option.fg = "yellow" if on else None
        option.desc = ("Equipped. " if on else "") + sk.summary
        option.details = ("Enter: unequip" if on else "Enter: equip") + "\n\n" + \
            sk.details(summary=False)

    def toggle(key, option):
        def run():
            if key in seeker.equipped():
                seeker.unequip(key)
                tui.sfx("back")
            elif not seeker.equip(key):
                tui.sfx("error")
                option.details = ("All slots are full. Unequip a skill first.\n\n"
                                  + active_skills.SKILLS[key].details(summary=False))
                return None
            mark(option, key)
            draw_slots()
            return None
        return run

    learned = [k for k in active_skills.SKILLS if k in seeker.active_skills]
    options = []
    for key in learned:
        sk = active_skills.SKILLS[key]
        opt = tui.Option(sk.name)
        opt.fn = toggle(key, opt)
        mark(opt, key)
        options.append(opt)
    if not options:
        options.append(tui.Option("No skills learned", enabled=False,
                                  desc="Learn skills first (Lotus: Skills)."))
    options.append(tui.Option("Back", lambda: -1, desc="Done."))
    slots.on_draw = lambda panel: draw_slots()
    try:
        draw_slots()
        tui.Menu(scr, 0, 0, 1, 1, options, title="Learned", border_color="magenta",
                 layout=station.at("list"), desc_panel=info).run()
    finally:
        for panel in (info, slots, frame):
            panel.close()
        scr.invalidate()
        scr.render()
