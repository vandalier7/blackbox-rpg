"""
services.py - [TEST] every city place does something, and villages have
services (owner, 2026-12-19: "finalize placeholders and give services to
the empty stuff in cities. add a random set of services to villages (1 to
2), but each village always has the same services across world gens").

Shops that only sell use city.STOCK and the city's own shop screen
(trader's buy tab, cookshop, exotic goods, fishmonger, herbalist). Places
that do more than sell get service_screen (the same look): the inn, the
harbor, the saltworks, the peat cutter, the smeltery, the runewright, the
goldsmith and the informant.

Villages: VILLAGE_POOL, 1 or 2 per village, picked from a hash of the
village's name (not the world seed), so a village always has the same
ones. At a village, the main menu gets "<Village name>" with them.

Prices and text: DRAFT for the owner to tune.
"""

import hashlib
import random

import city
import tui

_gm = {"module": None, "screen": None}

# ================================================================ texts
# Final text for the places (replaces the PLACEHOLDER descriptions).
TEXT = {
    "cookshop": ("Hot food and the makings of it. The cook won't share recipes.",
                 ["Cooked food", "Ingredients"]),
    "exotic": ("Odds and ends from the caravans. Something new every day.",
               ["Today's goods"]),
    "goldsmith": ("Rings, charms and other small, shiny, expensive things. "
                  "Pays well for valuables.", ["Charms", "Sell valuables"]),
    "inn": ("A bed, a bench and a fire, for less than a lotus costs.",
            ["Rest", "Craft"]),
    "informant": ("Sells what he knows about patches worth finding in the wilds.",
                  None),
    "harbor": ("Fishing boats, nets and a skipper who'll take you out for a fee.",
               ["Fishing trip"]),
    "fishmonger": ("Today's catch, and yesterday's for less.", ["Catch", "Snacks"]),
    "saltworks": ("Pans of seawater drying in the sun. They buy kelp and driftwood.",
                  ["Buy", "Sell kelp and driftwood"]),
    "peatcutter": ("Stacks of drying peat, and a cutter who knows the fen.",
                   ["Fuel and fibre", "Fen guide"]),
    "herbalist": ("Fen herbs, swamp remedies, and advice nobody asked for.",
                  ["Remedies", "Herbs"]),
    "smeltery": ("Turns raw ore into usable iron, for a fee.", ["Smelt ore", "Metal"]),
    "runewright": ("Reads and carves rune shards from the standing stones.",
                   ["Read a shard", "Carved runes"]),
}

# ================================================================ stock (buy only)
SHOP_STOCK = {    # (not called STOCK: testcontent would merge that a second time)
    "trader": {"Buy common goods": [
        ("Wood", 4, "Dry and split. For camps and crafting."),
        ("Grass Essence", 3, "A green drop pressed from meadow grass."),
        ("Glowing Moss", 4, "Faintly lit. Herbalists like it."),
        ("Flower Essence", 4, "Sweet and sticky."),
        ("Amber Resin", 6, "Tree sap gone hard. Torches and salves."),
        ("Charcoal Lump", 6, "Burns hot and clean."),
        ("Reed Fiber", 5, "Strong, light, good for weaving."),
    ], "Sell common goods": []},       # filled by the trader's own sell rows
    "cookshop": {
        "Cooked food": [
            ("Toasted Radish", 8, "Crunchy. Warms you up."),
            ("Mud Cake", 10, "Better than it sounds."),
            ("Moss Broth", 12, "Green and soothing."),
            ("Amber Candy", 12, "Hard, sweet, keeps you going."),
            ("Grilled Cap", 14, "A whole mushroom cap, charred."),
            ("Kelp Crisps", 14, "Salty and light."),
            ("Lily Tea", 14, "Calming. Smells of the fen."),
        ],
        "Ingredients": [
            ("Cap Mushroom", 6, "For grilling."),
            ("Kelp", 4, "For crisps."),
            ("Swamp Lily", 8, "For tea."),
            ("Amber Resin", 6, "For candy."),
            ("Glowing Moss", 4, "For broth."),
            ("Grass Sprite Bulb", 5, "A radish, more or less."),
        ],
    },
    "fishmonger": {
        "Catch": [
            ("Kelp", 4, "Fresh from the nets."),
            ("Sea Salt", 4, "From the pans down the shore."),
            ("Driftwood", 3, "Washed up this morning."),
        ],
        "Snacks": [("Kelp Crisps", 13, "Salty and light. A bit cheaper here.")],
    },
    "herbalist": {
        "Remedies": [
            ("Herb Poultice", 15, "A small heal for little coin."),
            ("Bog Tonic", 30, "Heals and clears poison."),
            ("Antidote Salts", 25, "Clears what's eating you."),
            ("Fen Draught", 60, "A big heal that clears poison."),
            ("Peat Wrap", 35, "Slow, steady healing."),
        ],
        "Herbs": [
            ("Swamp Lily", 8, "For tea and draughts."),
            ("Glowing Moss", 4, "For drops and poultices."),
            ("Heather Sprig", 6, "For smoke and draughts."),
            ("Cap Mushroom", 6, "For salves."),
        ],
    },
}
EXOTIC_ITEMS = 5               # how many things exotic goods has each day
EXOTIC_MARKUP = 6              # x the trader's price for its rarity
EXOTIC_CLASSES = ("Material", "Consumable", "Tool", "Valuable")

# ================================================================ services (more than selling)
INN_REST = (20, 8)             # copper, hours: everyone back to full
FISHING = (15, 120, (2, 4))    # copper, minutes, how many catches
FISHING_CATCH = (("Kelp", 4), ("Driftwood", 3), ("Sea Salt", 3), ("Sea Glass", 1))
SALT_BUYS = {"Kelp": 3, "Driftwood": 2}
SMELT = (("Raw Iron Ore", 2), 15, "Bog Iron")      # needs, fee, makes
SHARD_READ = 50                 # copper, plus one Rune Shard: a random rune
CARVED_RUNES = 2                # rune items on sale each week
CARVED_PRICE = 300
GOLDSMITH_VALUABLES = 1.5       # x the trader's price
CHARM_PRICE = 120

# ================================================================ villages
# Picked at random, but only from places that make sense there (owner:
# "less confusion always"): any village can have the general ones, plus
# the ones that fit its land. Village traders are their own shop: no debt,
# nothing to do with the city trader's quest.
VILLAGE_GENERAL = ("village_trader", "cookshop", "apothecary", "inn")
VILLAGE_FIT = {
    "Looming Forest": ("herbalist", "informant"),
    "Hollowroot Weald": ("herbalist",),
    "Mossveil Grove": ("herbalist",),
    "Mucky Swamp": ("herbalist", "peatcutter", "informant"),
    "Sunken Fen": ("peatcutter", "herbalist"),
    "Reedwater Crossing": ("fishmonger", "peatcutter"),
    "Saltwind Coast": ("fishmonger",),
    "Charred Hillside": ("smeltery", "informant"),
    "Ember Ridge": ("smeltery",),
    "Cinder Caldera": ("smeltery", "goldsmith"),
    "Windworn Highlands": ("smeltery", "goldsmith"),
}
VILLAGE_POOL = VILLAGE_GENERAL + tuple(sorted({k for v in VILLAGE_FIT.values() for k in v}))


def village_area(name):
    import humans
    return next((a for a, n in humans.VILLAGES.items() if n == name), None)


def village_services(name):
    """1 or 2 places for a village, the same for that name in every world,
    and at least one of them fits its land when any does."""
    seed = int(hashlib.md5(f"village:{name}".encode()).hexdigest(), 16)
    rng = random.Random(seed)
    fit = list(VILLAGE_FIT.get(village_area(name), ()))
    if not fit:
        return rng.sample(VILLAGE_GENERAL, 1 + seed % 2)
    first = rng.choice(fit)
    if seed % 2 == 0:
        return [first]
    rest = [k for k in VILLAGE_GENERAL + tuple(fit) if k != first]
    return [first, rng.choice(rest)]


VILLAGE_TRADER = dict(name="Village Trader", hours=(6, 20),
                      desc="Buys most things and sells the basics. Owes the city nothing.",
                      offers=["Buy", "Sell"])


# ================================================================ helpers
def _game_items():
    return _gm["module"].ITEMS


def _price(item):
    """The trader's price for one (city.SELL by rarity, city.SELL_ITEM)."""
    kind, rarity, _ = _game_items().get(item, ("", "common", ""))
    p = city.SELL_ITEM.get(item, city.SELL.get(str(rarity).lower(), 1))
    return p * city.SELL_CLASS.get(kind, 1) if item not in city.SELL_ITEM else p


def exotic_stock(game):
    """Today's goods, the same all day."""
    day = int(game.clock.now() // (24 * 3600))
    rng = random.Random(f"exotic:{getattr(game.world, 'seed', 0)}:{day}")
    pool = sorted(n for n, (k, r, _d) in _game_items().items()
                  if k in EXOTIC_CLASSES and str(r).lower() in ("uncommon", "rare"))
    picks = rng.sample(pool, min(EXOTIC_ITEMS, len(pool)))
    return {"Today's goods": [(n, _price(n) * EXOTIC_MARKUP, _game_items()[n][2])
                              for n in picks]}


def _say(scr, lines, title, color="green"):
    tui.report(scr, lines if isinstance(lines, list) else [lines], title=title,
               border_color=color)


def _pay(game, scr, cost, title):
    if game.copper < cost:
        tui.sfx("error")
        _say(scr, f"Not enough money ({city.tui_money(cost)} needed).", title, "red")
        return False
    game.copper -= cost
    tui.sfx("coin")
    return True


def _give(game, item, n=1):
    try:
        return game.acquire(item, n)
    except Exception:
        return game.bag.add(item, n) or n


# ---- the informant's tips (they used to say "PLACEHOLDER: buying isn't built")
TIP_AREAS = {"Lush": "Lush Expanse", "Forest": "Looming Forest", "Swamp": "Mucky Swamp",
             "Hillside": "Charred Hillside", "Fen": "Sunken Fen"}
FEN_TIPS = [("Peat Bed", 120, "Where the peat runs deepest.",
             "Marks the bog patch with the most Peat."),
            ("Iron Seep", 220, "Rust-red water, and iron under it.",
             "Marks the bog patch with the most Bog Iron.")]


def _tip_target(game, area_key, detail):
    """(area, x, y, what) the tip points at, or None."""
    import re
    area_name = TIP_AREAS.get(area_key, area_key)
    try:
        area = game.world.get(area_name)
    except Exception:
        return None
    m = re.match(r"Marks the (.*?)\s*patch with the (?:most|highest) (.+?)(?: rate)?\.$",
                 detail)
    if not m:
        return None
    kinds = [k.strip() for k in m.group(1).replace("the", "").split(" or ") if k.strip()]
    what = m.group(2)
    best = None
    for x, y in area.cells():
        p = area.patch(x, y)
        if kinds and p.kind not in kinds:
            continue
        amount = p.max_resources.get(what, 0) or p.enemies.get(what, 0)
        if amount and (best is None or amount > best[0]):
            best = (amount, x, y, p)
    if best is None:
        return None
    _amount, x, y, p = best
    return area, x, y, p, what


def buy_tip(game, scr, area_key, name, price, detail):
    target = _tip_target(game, area_key, detail)
    if target is None:
        _say(scr, "He scratches his head. Nothing he can tell you about that yet.",
             name, "yellow")
        return
    if not _pay(game, scr, price, name):
        return
    area, x, y, p, what = target
    p.seen = True
    if what in p.max_resources:
        p.known_resources.add(what)
    else:
        p.known_enemies.add(what)
    tips = game.__dict__.setdefault("tips", [])
    tips.append([area.name, x, y, what])
    _say(scr, [f"{name}: {area.name}.", f"The {p.kind} patch at ({x}, {y}) has the most "
               f"{what}. It's on your map now."], name)


# ================================================================ the service screen
def service_screen(scr, game, key, on_progress=None, on_ready=None):
    """Like city.shop_screen: details left, tabbed offers in the middle,
    info right. Rows buy, sell or do something."""
    p = city.PLACES[key]
    at = lambda name: (lambda c, r: city.shop_geom(c, r)[name])
    frame = tui.Panel(scr, 0, 0, 1, 1, title=p["name"], border="double",
                      border_color="yellow", layout=at("frame"))
    left = tui.Panel(scr, 0, 0, 1, 1, title="Shop", border="round",
                     border_color="gray", layout=at("left"))
    info = city._ShopInfo(scr, 0, 0, 1, 1, title="Info", footer=game.main_quest_info,
                          layout=at("info"))
    state = {"menu": None}

    def row(label, price, body, fn, item=None, label_price="Price"):
        opt = city._GoodsOption(label, price, body,
                                f"{body}\n\n{label_price}: {city.tui_money(price)}",
                                item=item or label)
        opt.price_label = label_price
        opt.fn = fn
        return opt

    def buy(item, price):
        def go():
            if not game.bag.room_for(item):
                tui.sfx("error")
                _say(scr, "Bag is full.", p["name"], "red")
                return
            if _pay(game, scr, price, p["name"]):
                _give(game, item)
                getattr(game, "save_now", lambda: None)()
                tui.toast(scr, f"Bought {item} for {city.tui_money(price)}.",
                          border_color="green")
                rebuild()
        return go

    def sell(item, price):
        def go():
            if not game.bag.take(item, 1):
                return
            game.copper += price
            tui.sfx("coin")
            getattr(game, "save_now", lambda: None)()
            rebuild()
        return go

    def sell_rows(prices):
        rows = [row(f"{n} x{game.bag.count(n)}", c, f"You have {game.bag.count(n)}. "
                    "Sells one at a time.", sell(n, c), item=n, label_price="Sell price")
                for n, c in prices if game.bag.count(n)]
        return rows or [tui.Option("(nothing they want)", enabled=False,
                                   desc="Nothing in your bag they'll buy.",
                                   details=("They buy: " + ", ".join(n for n, _ in prices))
                                   if prices else "They buy most things. Your bag is empty.")]

    def do(fn):
        def go():
            fn()
            getattr(game, "save_now", lambda: None)()
            rebuild()
        return go

    def tabs_for():
        rows = {}
        if key == "inn":
            cost, hours = INN_REST
            rows["Rest"] = [row(f"A bed for {hours} hours", cost,
                                "Everyone wakes up with full HP, SP and MP.", do(lambda: inn_rest(cost, hours)),
                                item="Bedroll")]
            rows["Craft"] = [row("Use the workbench", 0, "Craft here, the same as at a camp.",
                                 lambda: open_craft(), item="Wood")]
        elif key == "harbor":
            cost, minutes, (lo, hi) = FISHING
            rows["Fishing trip"] = [row(f"Go out with the boats ({minutes // 60} h)", cost,
                                        f"Comes back with {lo} to {hi} catches: kelp, "
                                        "driftwood, salt, and now and then sea glass.",
                                        do(lambda: fishing(cost, minutes, lo, hi)), item="Kelp")]
        elif key == "saltworks":
            rows["Buy"] = [row("Sea Salt", 3, "From the pans.", buy("Sea Salt", 3)),
                           row("Brine Salve", 35, "A heal with a little Regen.", buy("Brine Salve", 35))]
            rows["Sell kelp and driftwood"] = sell_rows(sorted(SALT_BUYS.items()))
        elif key == "peatcutter":
            rows["Fuel and fibre"] = [row(n, c, d, buy(n, c)) for n, c, d in (
                ("Peat", 4, "Burns long and smoky."),
                ("Reed Fiber", 4, "Cut in the shallows."),
                ("Reed Smoke", 25, "Keeps things away while you travel."),
                ("Peat Wrap", 35, "Slow, steady healing."))]
            rows["Fen guide"] = [row(n, c, d, (lambda n=n, c=c, det=det: buy_tip(game, scr, "Fen", n, c, det)),
                                     item="Peat") for n, c, d, det in FEN_TIPS]
        elif key == "smeltery":
            (ore, n), fee, makes = SMELT
            have = game.bag.count(ore)
            rows["Smelt ore"] = [row(f"Smelt {n} {ore} into {makes}", fee,
                                     f"You have {have} {ore}.", do(lambda: smelt(ore, n, fee, makes)),
                                     item=makes)]
            rows["Metal"] = [row(n2, c, d, buy(n2, c)) for n2, c, d in (
                ("Raw Iron Ore", 20, "Straight from the hills."),
                ("Bog Iron", 45, "Already smelted."),
                ("Flint", 6, "For sparks and edges."),
                ("Charcoal Lump", 6, "For the forge, or yours."))]
        elif key == "runewright":
            have = game.bag.count("Rune Shard")
            rows["Read a shard"] = [row("Read a Rune Shard", SHARD_READ,
                                        f"Give one Rune Shard (you have {have}) and get the rune "
                                        "carved in it: one from somewhere you've been.",
                                        do(lambda: read_shard()), item="Rune Shard")]
            rows["Carved runes"] = [row(n2, CARVED_PRICE, "Carved here. A new pair every week.",
                                        buy(n2, CARVED_PRICE)) for n2 in carved_runes()]
        elif key == "goldsmith":
            import testcontent.fatten as FAT
            rows["Charms"] = [row(n2, CHARM_PRICE, v[1], buy(n2, CHARM_PRICE))
                              for n2, v in FAT.BANES.items()]
            vals = [(n2, round(_price(n2) * GOLDSMITH_VALUABLES))
                    for n2, (k, _r, _d) in sorted(_game_items().items()) if k == "Valuable"]
            rows["Sell valuables"] = sell_rows(vals)
        elif key == "village_trader":
            rows["Buy"] = [row(n2, c, d, buy(n2, c))
                           for n2, c, d in SHOP_STOCK["trader"]["Buy common goods"]]
            items = _game_items()
            rows["Sell"] = sell_rows([(n2, _price(n2)) for n2 in sorted(game.bag.items)
                                      if items.get(n2, ("Quest",))[0] not in ("Quest", "Trash")
                                      and str(items[n2][1]).lower() != "trash"])
        elif key == "informant":
            for tab, entries in city.STOCK.get("informant", {}).items():
                rows[tab] = [row(n2, c, d + ("\n" + more[0] if more else ""),
                                 (lambda tab=tab, n2=n2, c=c, det=(more[0] if more else ""):
                                  buy_tip(game, scr, tab, n2, c, det)), item="Old Coin")
                             for n2, c, d, *more in entries]
        return rows

    def inn_rest(cost, hours):
        if not _pay(game, scr, cost, p["name"]):
            return
        game.spend(hours * 60)
        for who in (game.clest, game.pine):
            for stat, v in who.stats.items():
                v[0] = v[1]
        tui.sfx("heal")
        _say(scr, [f"You sleep {hours} hours.", "Everyone is back to full."], p["name"])

    def open_craft():
        gs = _gm.get("screen")
        if gs is None:
            _say(scr, "The bench is busy.", p["name"], "yellow")
            return
        gs.craft()
        rebuild()

    def fishing(cost, minutes, lo, hi):
        if not _pay(game, scr, cost, p["name"]):
            return
        game.spend(minutes)
        rng = game.rng
        got = {}
        names, weights = zip(*FISHING_CATCH)
        for _ in range(rng.randint(lo, hi)):
            item = rng.choices(names, weights=weights)[0]
            got[item] = got.get(item, 0) + 1
        lines = [f"Out on the water for {minutes // 60} hours."]
        for item, n in got.items():
            kept = _give(game, item, n)
            lines.append(f"{item} x{n}" + ("" if kept else " (no room)"))
        _say(scr, lines, "Fishing trip")

    def smelt(ore, n, fee, makes):
        if game.bag.count(ore) < n:
            tui.sfx("error")
            _say(scr, f"You need {n} {ore}.", p["name"], "red")
            return
        if not _pay(game, scr, fee, p["name"]):
            return
        game.bag.take(ore, n)
        _give(game, makes)
        _say(scr, f"{n} {ore} in, one {makes} out.", p["name"])

    def read_shard():
        if not game.bag.count("Rune Shard"):
            tui.sfx("error")
            _say(scr, "You need a Rune Shard.", p["name"], "red")
            return
        pool = shard_runes()
        if not pool:
            _say(scr, "The shard is blank. Explore more before coming back.", p["name"], "yellow")
            return
        if not _pay(game, scr, SHARD_READ, p["name"]):
            return
        game.bag.take("Rune Shard", 1)
        rune = game.rng.choice(pool)
        _give(game, rune)
        _say(scr, ["The runewright squints, scrapes, and hands it back.", f"It's a {rune}."],
             p["name"])

    def shard_runes():
        import testcontent.fatten as FAT
        seen = {a.name for a in game.world.areas.values()} if hasattr(game.world, "areas") \
            else {game.world.area.name}
        out = []
        for k, v in FAT.RUNE_SKILLS.items():
            if v[1] in seen:
                out.append(f"{v[0]} Rune")
        for k, v in FAT.RUNE_SPELLS.items():
            if v[0] in seen:
                out.append(f"{k} Rune")
        return [r for r in out if r in _game_items()]

    def carved_runes():
        week = int(game.clock.now() // (7 * 24 * 3600))
        pool = sorted(n for n, (k, _r, _d) in _game_items().items() if k == "Rune")
        rng = random.Random(f"carved:{getattr(game.world, 'seed', 0)}:{week}")
        return rng.sample(pool, min(CARVED_RUNES, len(pool)))

    def rebuild():
        menu = state["menu"]
        if menu is None:
            return
        fresh = tabs_for()
        for tab in menu.tabs:
            if tab.name in fresh:
                tab.options[:] = fresh[tab.name] or tab.options
        menu.options = menu.current.options
        menu.index = min(menu.index, max(0, len(menu.options) - 1))

    tabs = [tui.Tab(name, opts or [tui.Option("(none)", enabled=False)])
            for name, opts in tabs_for().items()]
    menu = tui.TabbedMenu(scr, 0, 0, 1, 1, tabs, title="Offers", border="round",
                          border_color="cyan", desc_panel=info, layout=at("menu"))
    state["menu"] = menu

    def draw_left():
        left.clear_content()
        cells = city.icon_cells(key)
        if cells:
            w = max(len(r) for r in cells)
            left.image(cells, row=0, col=max(0, (left.iw - w) // 2))
        r0 = 9
        left.write(r0, p["name"], fg="yellow", bold=True, align="center")
        left.write(r0 + 1, city.hours_line(key), fg="gray", align="center")
        text, color = city.status(key, game.clock.now())
        left.write(r0 + 2, text, fg=color, align="center")
        r0 += 4
        for i, line in enumerate(tui.wrap(p["desc"], left.iw)[:max(0, left.ih - 3 - r0)]):
            left.write(r0 + i, line)
        left.write(left.ih - 3, "Funds", fg="gray")
        left.write(left.ih - 2, "Bag", fg="gray")
        left.write(left.ih - 2, f"{game.bag.used_slots}/{game.bag.capacity}",
                   fg="yellow" if game.bag.free_slots else "red", align="right")
        left.write(left.ih - 3, city.tui_money(game.copper, compact=True), fg="yellow",
                   align="right")

    orig_draw = menu.draw

    def draw_both():
        draw_left()
        info.option = menu.selected
        orig_draw()
    menu.draw = draw_both
    if on_ready:
        menu.draw()
        on_ready()
    else:
        tui.sfx("open")
    menu.run()
    for panel in (menu, info, left, frame):
        panel.close()
    scr.invalidate()


SERVICE_KEYS = ("inn", "harbor", "saltworks", "peatcutter", "smeltery", "runewright",
                "goldsmith", "informant", "village_trader")


def open_place(scr, game, key):
    """A village's place: its own screen, or the city's shop screen."""
    return city.shop_screen(scr, game, key)


# ================================================================ hooks
def _shop_screen(orig):
    """Every way into a place (the city map, the inn after a defeat, a
    village) gets its real service."""
    def shop_screen(scr, game, key, on_progress=None, on_ready=None):
        if key in SERVICE_KEYS:
            return service_screen(scr, game, key, on_progress, on_ready)
        if key == "exotic":
            city.STOCK["exotic"] = exotic_stock(game)
        return orig(scr, game, key, on_progress=on_progress, on_ready=on_ready)
    return shop_screen


def _village_menu(gs):
    g = gs.game
    area = g.world.area.name
    import humans
    name = humans.VILLAGES.get(area, "The village")
    keys = village_services(name)
    now = g.clock.now()

    def visit(key):
        def go():
            if not city.is_open(key, now):
                tui.sfx("error")
                _say(gs.scr, [f"{city.PLACES[key]['name']} is shut.",
                              f"Opens at {city.hour_text(city.PLACES[key]['hours'][0])}."],
                     name, "yellow")
                return None
            open_place(gs.scr, g, key)
            gs.refresh()
            return -1
        return go
    opts = []
    for key in keys:
        place = city.PLACES[key]
        text, _color = city.status(key, now)
        opts.append(tui.Option(place["name"], visit(key), enabled=city.is_open(key, now),
                               desc=place["desc"] if city.is_open(key, now)
                               else f"Shut. {city.hours_line(key)}.",
                               details=f"{city.hours_line(key)}. {text}."))
    opts.append(tui.Option("Back", lambda: -1, desc="Never mind."))
    h = len(opts) + 2
    tui.Menu(gs.scr, 6, 8, 28, h, opts, title=name, border="round", border_color="yellow",
             layout=gs.popup_layout(6, 8, 28, h), desc_panel=gs.info).run()


def _menu_options(orig):
    def menu_options(self):
        opts = orig(self)
        g = self.game
        if g.city or not g.at_village():
            return opts
        import humans
        name = humans.VILLAGES.get(g.world.area.name, "The village")
        names = ", ".join(city.PLACES[k]["name"] for k in village_services(name))
        opt = tui.Option(name, lambda: _village_menu(self), desc=f"Visit: {names}.",
                         details="The village's services. Always the same ones here.")
        # after the camp option, before the Map/Inventory group
        sep = next((i for i, o in enumerate(opts) if not o.selectable), len(opts))
        opts.insert(sep, opt)
        return opts
    return menu_options


_installed = False


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    _gm["module"] = game_module
    city.PLACES.setdefault("village_trader", VILLAGE_TRADER)
    for key, (desc, offers) in TEXT.items():
        if key in city.PLACES:
            city.PLACES[key]["desc"] = desc
            if offers:
                city.PLACES[key]["offers"] = offers
    for shop, tabs in SHOP_STOCK.items():
        city.STOCK[shop] = {**city.STOCK.get(shop, {}), **tabs}
    city.shop_screen = _shop_screen(city.shop_screen)
    if game_module is None:
        return
    import quests as questlib
    orig_ql = questlib.QuestLog.__init__

    def __init__(self, *a, **kw):
        S = getattr(game_module, "GameScreen", None)
        if S is not None and not S.__dict__.get("_services"):
            S._services = True
            S.menu_options = _menu_options(S.menu_options)
            orig_run = S.run

            def run(screen, *a2, **kw2):
                _gm["screen"] = screen
                return orig_run(screen, *a2, **kw2)
            S.run = run
        orig_ql(self, *a, **kw)
    questlib.QuestLog.__init__ = __init__

