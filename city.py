"""
city.py - the city as an always-on map (EXPERIMENT: layout and feel).

    city.run(scr, game)            the city map screen
    city.shop_screen(scr, ...)     the full-screen view of one place

How it works
- The city is a small hand-made map (the same every run). Your patch
  blinks; a yellow ring is the cursor. The cursor moves freely over every
  patch. The places on the cursor's patch show as icons above the map.
- Enter on a patch with places: one place goes straight in, several move
  to the icon row (left/right to pick, enter to go, esc/down to go back).
- Going somewhere walks there: 5 minutes per straight step (no diagonals)
  from the patch you're standing on, with a wait bar. Same patch: no
  time passes. Then the place's screen opens (or "Closed.").
- Each icon shows when its place closes.
- Esc leaves the screen (in the game, leaving goes through the gate).

Everything marked PLACEHOLDER is waiting for real content. Places are
data (PLACES); add one there, and put it on a patch in LAYOUT.
"""

import math
import os

import pixelart          # noqa: F401  (tui.load_frames needs it importable)
import tui
import worldmap

# What the trader pays for one item (copper), by rarity. He buys ANY item
# except Trash, which he won't touch. Rare and up are PLACEHOLDER guesses.
SELL = {"common": 1, "uncommon": 5, "rare": 20, "epic": 60, "legendary": 200}
# Cooked food is worth a little more than its raw ingredient. PLACEHOLDER.
SELL_ITEM = {"Toasted Radish": 2, "Mud Cake": 3}
# Valuables fetch this many times their rarity's price. PLACEHOLDER.
SELL_CLASS = {"Valuable": 4}

STEP_MIN = 5                      # minutes per straight step between patches

# ---------------------------------------------------------------- data

# key -> what a place is. hours: (open, close) in 24h clock hours, or None
# for always open. All text and offers are PLACEHOLDER.
PLACES = {
    "weaponsmith": dict(
        name="Weaponsmith", hours=(5, 17),
        desc="Blades and bows for anyone with the coin.",
        offers=["Blades", "Heavy", "Reach"]),
    "armorsmith": dict(
        name="Armorsmith", hours=(5, 17),
        desc="Plates, mail and anything that stops a bite.",
        offers=["Headgear", "Chestplates", "Leg plates", "Boots"]),
    "goldsmith": dict(
        name="Goldsmith", hours=(5, 17),
        desc="Rings, charms and other small, shiny, expensive things.",
        offers=["Accessories"]),
    "exotic": dict(
        name="Exotic Goods", hours=(5, 17),
        desc="Odds and ends. The stock is different every day.",
        offers=["Whatever came in today"]),
    "apothecary": dict(
        name="Apothecary", hours=(5, 17),
        desc="Potions, tonics and things that smell worse than they work.",
        offers=["Health Potion"]),
    "informant": dict(
        name="Informant", hours=(5, 17),
        desc="Sells what he knows about patches of interest in the wilds.",
        offers=["Lush", "Forest", "Swamp", "Hillside"]),
    "trader": dict(
        name="Merchandise Trader", hours=(5, 17),
        desc="Buys and sells common goods.",
        offers=["Buy common goods", "Sell common goods"]),
    "guild": dict(
        name="Guild Hall", hours=(5, 17),
        desc="The board. Take quests here and hand them in for rewards.",
        offers=["Quest board", "Rewards"]),
    "cookshop": dict(
        name="Cookshop", hours=(5, 21),
        desc="Cooked food and ingredients. Cooking tools come much later.",
        offers=["Cooked food", "Ingredients"]),
    "inn": dict(
        name="Inn", hours=None,
        desc="Rest and craft, for less than a lotus costs.",
        offers=["Rest", "Craft"]),
    "lotus": dict(
        name="Lotus", hours=None,
        desc="Pine levels up here. Cook, craft, sleep and store too.",
        offers=["Consume", "Cook", "Craft", "Sleep", "Store",
                "Upgrade Seeker"]),
    "gate": dict(
        name="West Gate", hours=None,
        desc="The way out to the Lush Expanse.",
        offers=["Leave the city"]),
}

# The map (PLACEHOLDER layout), same every run. None = not part of the city,
# so the map doesn't have to be a full rectangle.
N = None
KINDS = [
    [N,       N,       "house", "house", "house", N],
    ["road",  "road",  "road",  "road",  "house", N],
    [N,       "house", "road",  "house", "road",  "house"],
    [N,       N,       "road",  N,       N,       N],
    [N,       N,       "house", N,       N,       N],
]
# (x, y) -> the places on that patch, in the order the icons show
LAYOUT = {
    (2, 0): ["guild"],
    (3, 0): ["weaponsmith", "armorsmith"],
    (4, 0): ["goldsmith"],
    (0, 1): ["gate"],
    (4, 1): ["exotic"],
    (1, 2): ["apothecary"],
    (2, 2): ["trader", "informant"],
    (3, 2): ["cookshop"],
    (5, 2): ["inn"],
    (2, 4): ["lotus"],
}
GATE = (0, 1)                      # you arrive here, and leave from here

COLORS = {
    "grass": ["#5cb048", "#4fa03e", "#67bd52"],
    "dirt":  ["#a07a4a", "#8f6b3f", "#b08a58"],
    "road":  ["#8a8a8a", "#7a7a7a", "#9a9a9a"],
    "house": ["#c0603a", "#a8502f", "#d0704a"],
}


class CityArea:
    """Quacks like worldmap.Area, so worldmap.MapPainter can draw it."""

    def __init__(self):
        self.name = "The City"
        self.h = len(KINDS)
        self.w = len(KINDS[0])
        self.grid = [[worldmap.Patch(kind or "grass", 1000 + y * 10 + x)
                      for x, kind in enumerate(row)]
                     for y, row in enumerate(KINDS)]
        for y, row in enumerate(KINDS):
            for x, kind in enumerate(row):
                # a city is known by heart; holes stay unseen (not drawn)
                self.grid[y][x].seen = kind is not None
        self.holes = {(x, y) for y, row in enumerate(KINDS)
                      for x, kind in enumerate(row) if kind is None}
        self.exits = {(GATE[0], GATE[1], "west"): "Lush Expanse"}

    def patch(self, x, y):
        return self.grid[y][x]

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and KINDS[y][x] is not None


# ---------------------------------------------------------------- hours

def hour_text(h):
    return f"{(h - 1) % 12 + 1} {'AM' if h < 12 or h == 24 else 'PM'}"


def is_open(key, now):
    hours = PLACES[key]["hours"]
    if hours is None:
        return True
    tod = now % 86400
    return hours[0] * 3600 <= tod < hours[1] * 3600


def status(key, now):
    """(text, color) for under an icon: when it closes, or that it's shut."""
    hours = PLACES[key]["hours"]
    if hours is None:
        return "Always open", "green"
    if not is_open(key, now):
        return f"Closed · {hour_text(hours[0])}", "red"
    mins = math.ceil((hours[1] * 3600 - now % 86400) / 60)
    text = (f"Closes in {mins} min" if mins < 120
            else f"Closes in {mins // 60}h {mins % 60:02d}m")
    return text, "yellow" if mins < 60 else "green"


def hours_line(key):
    hours = PLACES[key]["hours"]
    return "Open all the time" if hours is None else \
        f"Open {hour_text(hours[0])} to {hour_text(hours[1])}"


# ---------------------------------------------------------------- state

def pos(game):
    """Where you stand in the city (made on first use)."""
    if getattr(game, "city_pos", None) is None:
        game.city_pos = GATE
    return game.city_pos


def steps_to(game, patch):
    """Straight steps from where you stand to a patch, walking around the
    holes in the map (breadth-first search)."""
    start, goal = tuple(pos(game)), tuple(patch)
    seen, todo, d = {start}, [start], 0
    while todo:
        if goal in todo:
            return d
        nxt = []
        for x, y in todo:
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n not in seen and 0 <= n[1] < len(KINDS) \
                        and 0 <= n[0] < len(KINDS[0]) \
                        and KINDS[n[1]][n[0]] is not None:
                    seen.add(n)
                    nxt.append(n)
        todo, d = nxt, d + 1
    return 0


def patch_label(patch):
    keys = LAYOUT.get(tuple(patch), [])
    return " & ".join(PLACES[k]["name"] for k in keys) if keys else "Street"


# ---------------------------------------------------------------- icons

_HERE = os.path.dirname(os.path.abspath(__file__))
_icons = {}


def icon_cells(key, scale=1):
    """The place's picture (images/city/<key>.png), or a plain box."""
    if (key, scale) not in _icons:
        path = os.path.join(_HERE, "images", "city", key + ".png")
        try:
            _icons[(key, scale)] = tui.load_frames(path, scale, "color")[0]
        except Exception:
            _icons[(key, scale)] = None
    return _icons[(key, scale)]


# ---------------------------------------------------------------- screens

HERE_H = 13                        # the Here panel; Actions sits under it


def geom(c, r):
    """Like the cooking screen and the Lotus: frame, equal side columns,
    the middle gets the rest."""
    side = max(23, min(30, (c - 4) // 4))
    x, y, w, h = 1, 1, c - 2, r - 2
    mx, mw = x + 1 + side, w - 2 - 2 * side
    icons_h = 14
    return {"frame": (x, y, w, h),
            "left": (x + 1, y + 1, side, HERE_H),
            "actions": (x + 1, y + 1 + HERE_H, side, h - 2 - HERE_H),
            "info": (x + w - 1 - side, y + 1, side, h - 2),
            "icons": (mx, y + 1, mw, icons_h),
            "map": (mx, y + 1 + icons_h, mw, h - 2 - icons_h)}


# What the smiths sell. PLACEHOLDER: names, prices (copper) and text, and the
# stats (gear has none yet). Tab -> [(item, price, description)]. A place
# with no entry here shows its "offers" as empty tabs.
STOCK = {
    "weaponsmith": {
        # PLACEHOLDER prices and text. The items are the real weapon items
        # (game.ITEMS); their stats come from weapons.py.
        "Blades": [
            ("Dagger", 40, "The cheapest one on the stall."),
            ("Dual Blades", 400, "A matched pair, light and quick."),
            ("Sword", 250, "A plain, honest blade."),
            ("Greatsword", 600, "Slow, and it hits like a door."),
        ],
        "Heavy": [
            ("Axe", 300, "Meant for trees, works on other things."),
            ("Hammer", 350, "Heavy, blunt, and honest."),
        ],
        "Reach": [
            ("Spear", 280, "Reach is its own kind of armor."),
            ("Staff", 200, "A walking stick that means it."),
            ("Bow", 300, "Quiet, and kind to the shoulders."),
        ],
    },
    "armorsmith": {
        "Headgear": [
            ("Leather Cap", 60, "Keeps the sun off."),
            ("Iron Helm", 300, "Heavy, and it rings when hit."),
        ],
        "Chestplates": [
            ("Padded Vest", 150, "Layers of stitched cloth."),
            ("Mail Shirt", 500, "Rings of iron."),
        ],
        "Leg plates": [
            ("Leather Greaves", 100, "Light leg guards."),
            ("Iron Greaves", 380, "Strapped plates."),
        ],
        "Boots": [
            ("Worn Boots", 50, "Broken in already."),
            ("Studded Boots", 220, "Grip for wet ground."),
        ],
    },
    # The informant sells facts about specific patches of interest in an
    # area, one tab per area (Lush Expanse,
    # Looming Forest, Mucky Swamp, Charred Hillside, shortened to fit). PLACEHOLDER: names, prices and text. When
    # bought, the real version would mark that patch on the area's map and
    # list its resources and enemies. (item, price, description, reveals)
    "informant": {
        "Lush": [
            ("Amber Grove", 150,
             "A stand of trees weeping more sap than the rest.",
             "Marks the trees patch with the most Amber Resin."),
            ("Mossy Bank", 120,
             "Where the glowing moss grows thickest.",
             "Marks the grass or meadow patch with the most Glowing Moss."),
            ("Petal Field", 90,
             "A meadow that never runs out of petals.",
             "Marks the meadow patch with the most Flower Essence."),
            ("Sprite Hollow", 200,
             "Grass sprites gather here more than anywhere.",
             "Marks the patch with the highest Grass Sprite rate."),
        ],
        "Forest": [
            ("Old Growth", 250,
             "The oldest, widest trees in the forest.",
             "Marks the trees patch with the most Wood."),
            ("Pearl Pool", 300,
             "A hidden pool, small and cloudy.",
             "Marks the pond patch with the most Pond Pearl."),
        ],
        "Swamp": [
            ("Deep Muck", 180,
             "The thickest sludge in the swamp.",
             "Marks the pond patch with the most Muddle Residue."),
            ("Coin Bank", 220,
             "Someone buried things here. Not very well.",
             "Marks the dirt patch with the most Old Coin."),
        ],
        "Hillside": [
            ("Charcoal Seam", 260,
             "A vein of fine charcoal, still warm.",
             "Marks the ash patch with the most Charcoal Lump."),
        ],
    },
}


def _stats_line(name):
    """A weapon's numbers at the starting attributes (10 each); gear that
    has no stats yet says so."""
    import weapons
    w = weapons.WEAPONS.get(name)
    if not w:
        return "Stats: PLACEHOLDER"
    attrs = {a: weapons.START_ATTR for a in weapons.ATTRS}
    spd = f"{w.spd:+d}" if w.spd else "0"
    return (f"ATK {weapons.floor(w.atk(attrs))} · SPD {spd} · "
            f"Accuracy {w.accuracy(attrs, 0):g}%\n"
            "(at 10 in every attribute)")


def _rarity(item):
    """An item's rarity from the game's item table (None for things that
    aren't real items yet, like most placeholder stock)."""
    try:
        import game as g
        return g.ITEMS[item][1]
    except Exception:
        return None


class _GoodsOption(tui.ItemOption):
    """A row for sale: the name in its rarity colour (and the rarity dot
    when selected, like the inventory), the price pushed to the right.
    item: the real item's name, for the rarity (defaults to the label)."""

    def __init__(self, name, price, desc, details, item=None):
        super().__init__(name, "", None, desc=name, details=details,
                         rarity=_rarity(item or name))
        self.price = price

    def segments(self, width, name_w, amount_w=0):
        price = tui.money_text(self.price) if hasattr(tui, "money_text") \
            else f"{self.price} cp"
        return [(0, self.label[:max(0, width - len(price) - 1)],
                 self.rarity_fg),
                (max(len(self.label) + 1, width - len(price)), price,
                 "yellow")]


def shop_geom(c, r):
    """Same frame as the city screen: equal side columns, middle gets the
    rest."""
    side = max(23, min(30, (c - 4) // 4))
    x, y, w, h = 1, 1, c - 2, r - 2
    mw = w - 2 - 2 * side
    return {"frame": (x, y, w, h),
            "left": (x + 1, y + 1, side, h - 2),
            "menu": (x + 1 + side, y + 1, mw, h - 2),
            "info": (x + w - 1 - side, y + 1, side, h - 2)}


def shop_screen(scr, game, key):
    """The full-screen view of one place: its details on the left, a tabbed
    list of what it offers in the middle, info on the right. left/right
    switch tabs, up/down pick, esc goes back. PLACEHOLDER: buying isn't
    built yet."""
    p = PLACES[key]
    at = lambda name: (lambda c, r: shop_geom(c, r)[name])
    frame = tui.Panel(scr, 0, 0, 1, 1, title=p["name"], border="double",
                      border_color="yellow", layout=at("frame"))
    left = tui.Panel(scr, 0, 0, 1, 1, title="Shop", border="round",
                     border_color="gray", layout=at("left"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                         footer=game.main_quest_info, layout=at("info"))

    def buy(name, price):
        def go():
            cost = round(game.mods.apply("shop.buy", price,
                                         {"place": key, "item": name}))
            import game as g              # the real items (late: no cycle)
            if name not in g.ITEMS or not hasattr(game, "bag"):
                tui.sfx("error")
                tui.toast(scr, f"PLACEHOLDER: buying isn't built yet "
                          f"({name}, {cost} copper).",
                          border_color="yellow")
                return
            if game.copper < cost:
                tui.sfx("error")
                tui.toast(scr, f"Not enough copper ({cost} needed).",
                          border_color="red")
                return
            game.copper -= cost
            game.bag.add(name, 1)
            getattr(game, "save_now", lambda: None)()
            tui.sfx("coin")
            tui.toast(scr, f"Bought {name} for {cost} copper.",
                      border_color="green")
        return go

    def sellable():
        """What the trader will take: anything but Trash, gear included.
        [(name, count, price)]. PLACEHOLDER prices (SELL, SELL_ITEM)."""
        if not hasattr(game, "bag"):
            return []
        import game as g
        out = []
        for name, n in sorted(game.bag.items.items()):
            kind, rarity, _ = g.ITEMS.get(name, ("", "", ""))
            price = SELL_ITEM.get(name, SELL.get(str(rarity).lower()))
            if price and name not in SELL_ITEM:
                price *= SELL_CLASS.get(kind, 1)
            if price:
                out.append((name, n, price))
        return out

    def sell_rows():
        rows = []
        for name, n, price in sellable():
            cost = round(game.mods.apply("shop.sell", price,
                                         {"place": key, "item": name}))
            opt = _GoodsOption(f"{name} x{n}", cost, "You have "
                               f"{n}. Sells one at a time.",
                               f"Sell one {name}.\nYou have {n}.\n"
                               f"Pays {cost} copper each.", item=name)
            opt.fn = sell(name, cost)
            rows.append(opt)
        return rows or [tui.Option(
            "(nothing to sell)", enabled=False, desc="",
            details="He buys anything but Trash.")]

    def sell(name, cost):
        def go():
            if not game.bag.take(name, 1):
                return
            game.copper += cost
            getattr(game, "save_now", lambda: None)()
            tui.sfx("coin")
            tab = sell_tab[0]
            tab.options[:] = sell_rows()
            menu.index = min(menu.index, len(tab.options) - 1)
            left_dirty.append(1)
        return go

    sell_tab = []
    left_dirty = []
    tabs = []
    stock = STOCK.get(key, {})
    for tab in (stock or {o: [] for o in p["offers"]}):
        rows = []
        for name, price, desc, *more in stock.get(tab, []):
            # smiths sell gear (stats not made yet); the informant says
            # what the information reveals
            extra = more[0] if more else _stats_line(name)
            opt = _GoodsOption(
                name, price, desc,
                f"{desc}\n\n{extra}\nPrice: {price} copper")
            opt.fn = buy(name, price)
            rows.append(opt)
        if not rows:
            rows = [tui.Option("(nothing yet)", enabled=False,
                               desc="PLACEHOLDER",
                               details="This tab has nothing to sell yet.")]
        if key == "trader" and tab.startswith("Sell"):
            rows = sell_rows()
        tabs.append(tui.Tab(tab, rows))
        if key == "trader" and tab.startswith("Sell"):
            sell_tab.append(tabs[-1])
    menu = tui.TabbedMenu(scr, 0, 0, 1, 1, tabs, title="Offers",
                          border="round", border_color="cyan",
                          desc_panel=info, layout=at("menu"))

    def draw_left():
        left.clear_content()
        cells = icon_cells(key)                    # the small, tight icon
        if cells:
            w = max(len(r) for r in cells)
            left.image(cells, row=0, col=max(0, (left.iw - w) // 2))
        row = 9
        left.write(row, p["name"], fg="yellow", bold=True, align="center")
        left.write(row + 1, hours_line(key), fg="gray", align="center")
        text, color = status(key, game.clock.now())
        left.write(row + 2, text, fg=color, align="center")
        row += 4
        row += left.text(p["desc"], start_row=row)
        left.write(left.ih - 3, "Copper", fg="gray")
        left.write(left.ih - 3, tui_money(game.copper), fg="yellow",
                   align="right")
        left.write(left.ih - 1, "left/right: tab   esc: back", fg="gray")

    # run the tabbed menu; the left panel is redrawn on every key
    orig_draw = menu.draw

    def draw_both():
        draw_left()
        orig_draw()
    menu.draw = draw_both
    menu.run()
    for panel in (menu, info, left, frame):
        panel.close()
    scr.invalidate()


def tui_money(copper):
    try:
        import lotus
        return lotus.money(copper)
    except Exception:
        return f"{copper} copper"


class _MapPanel(tui.Panel):
    """The city map: your patch blinks, a yellow ring is the cursor."""

    def __init__(self, scr, area, game, **kw):
        self.area, self.game = area, game
        self.cursor = pos(game)
        self.painter = worldmap.MapPainter(COLORS, patch_px=5, gap_px=1)
        self._blink_on, self._blink_at = True, 0.0
        self.show_cursor = True            # False while the keys are elsewhere
        kw.setdefault("border", "round")
        kw.setdefault("border_color", "gray")
        super().__init__(scr, 0, 0, 1, 1, title="Map",
                         on_draw=lambda p: p.refresh(), **kw)
        self.add_ticker(self._tick)

    def refresh(self):
        self.redraw_frame()
        # a gold dot per place, on every patch you're not standing on
        here = tuple(pos(self.game))
        marks = {p: (len(keys), "#f2c230") for p, keys in LAYOUT.items()
                 if p != here}
        img = self.painter.paint(self.area, here,
                                 self.cursor if self.show_cursor else None,
                                 self._blink_on, marks=marks)
        self.image(tui.load_frames(img, mode="color")[0], align="center",
                   row=0)

    def _tick(self, now):
        if now - self._blink_at < 0.45:
            return False
        self._blink_at = now
        self._blink_on = not self._blink_on
        self.refresh()
        return True


def run(scr, game, on_leave=None, hotkeys=None, places=None,
        actions=None, stop=None, on_visit=None):
    """The city screen. Returns when you leave (esc, or the gate).
    on_leave(): called when you leave through the gate.
    hotkeys: {key: fn(game)} for testing (e.g. skip time).
    places: {place key: fn(scr, game, key)} for places that have a real
    screen of their own (the game's Lotus); the rest get shop_screen.
    actions: fn() -> [Option], the game's own actions (Inventory, Status..).
    They sit in a panel left of the map. Walk off the map's left edge to
    reach them; right or esc comes back. Nothing wraps past the leftmost.
    stop: fn() -> bool, checked after the Actions panel; True ends the screen.
    on_visit: fn(key) -> bool, called for an open place before its service.
    True means the visit was handled (such as a quest conversation)."""
    places = places or {}
    area = CityArea()
    hotkeys = hotkeys or {}
    at = lambda name: (lambda c, r: geom(c, r)[name])
    frame = tui.Panel(scr, 0, 0, 1, 1, title="The City", border="double",
                      border_color="yellow", layout=at("frame"))
    left = tui.Panel(scr, 0, 0, 1, 1, title="Here", border="round",
                     border_color="gray", layout=at("left"))
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                         footer=game.main_quest_info, layout=at("info"))
    menu = None
    if actions:
        opts = actions()
        menu = tui.Menu(scr, 0, 0, 1, 1, opts, title="Actions",
                        border_color="gray", escape_returns=None,
                        layout=at("actions"))
        menu.show_cursor = False         # lit only while you're in it
    icons = tui.Panel(scr, 0, 0, 1, 1, border="round", border_color="cyan",
                      layout=at("icons"))
    mp = _MapPanel(scr, area, game, layout=at("map"))
    ui = {"focus": "map", "icon": 0, "left": False}

    def places_here():
        return LAYOUT.get(tuple(mp.cursor), [])

    def draw_icons():
        now = game.clock.now()
        keys = places_here()
        icons.title = patch_label(mp.cursor) if keys else "Street"
        icons.redraw_frame()
        icons.clear_content()
        if not keys:
            icons.write(icons.ih // 2, "Nothing here.", fg="gray",
                        align="center")
            return
        cw = 24                                   # room for each place
        x0 = max(0, (icons.iw - cw * len(keys)) // 2)
        for i, key in enumerate(keys):
            col = x0 + i * cw
            cells = icon_cells(key)
            if cells:
                icons.image(cells, row=1, col=col + (cw - 16) // 2)
            on = ui["focus"] == "icons" and ui["icon"] == i
            label = f" {PLACES[key]['name']} "[:cw]
            icons.write(10, label, col=col + (cw - len(label)) // 2,
                        fg="white" if on else None,
                        bg="yellow" if on else None, bold=on)
            text, color = status(key, now)
            icons.write(11, text.center(cw)[:cw], col=col, fg=color)

    def draw_left():
        left.clear_content()
        left.write(0, game.time_text(), fg="gray")
        here = tuple(pos(game))
        left.write(2, "You are at", fg="gray")
        left.text(patch_label(here), start_row=3, fg="cyan")
        try:
            import lotus
            left.write(5, "Copper", fg="gray")
            left.write(5, lotus.money(game.copper), fg="yellow",
                       align="right")
        except Exception:
            pass
        help_rows = ["arrows: pick a patch", "enter: go in"] + \
            (["left edge: actions"] if menu else ["esc: leave"]) + \
            [(fn.__doc__ or k).strip() for k, fn in hotkeys.items()]
        for i, line in enumerate(help_rows):
            left.write(left.ih - len(help_rows) + i, line, fg="gray")

    def draw_info():
        keys = places_here()
        steps = steps_to(game, mp.cursor)
        walk = ("You're here. No time to go in." if not steps else
                f"{steps * STEP_MIN} min away.")
        if ui["focus"] == "icons" and keys:
            key = keys[ui["icon"]]
            p = PLACES[key]
            info.show(p["name"], f"{p['desc']}\n\n{hours_line(key)}\n"
                      f"{status(key, game.clock.now())[0]}\n{walk}")
        elif keys:
            lines = [f"{PLACES[k]['name']}: "
                     f"{status(k, game.clock.now())[0]}" for k in keys]
            info.show(patch_label(mp.cursor),
                      "\n".join(lines) + f"\n\n{walk}")
        else:
            info.show("Street", f"Nothing to do here.\n\n{walk}")

    def redraw():
        draw_left()
        draw_icons()
        draw_info()
        if menu:
            menu.draw()
        mp.refresh()

    def go(key):
        patch = tuple(mp.cursor)
        steps = steps_to(game, patch)
        if steps:
            minutes = steps * STEP_MIN
            game.spend(minutes)
            tui.wait(scr, "walking", seconds=0.5 + 0.2 * (steps - 1), slots=3,
                     hold=0, status=lambda k: f"+{round(minutes * k)} min")
            game.city_pos = patch
            getattr(game, "save_now", lambda: None)()
        ui["focus"] = "map"
        redraw()
        if key == "gate":
            if on_leave:
                on_leave()
            return True
        if not is_open(key, game.clock.now()):
            tui.sfx("error")
            tui.report(scr, ["Closed.",
                             f"Opens at {hour_text(PLACES[key]['hours'][0])}."],
                       title=PLACES[key]["name"], border_color="yellow")
            return False
        if not game.mods.apply("city.place.allowed", True, {"place": key}):
            tui.report(scr, ["Not now. Check your current objective."], title=PLACES[key]["name"])
            return False
        if on_visit and on_visit(key):
            getattr(game, "save_now", lambda: None)()
            return False
        if key in places:
            places[key](scr, game, key)
        else:
            tui.sfx("open")
            shop_screen(scr, game, key)
        getattr(game, "save_now", lambda: None)()
        return False

    ended = []

    class _Back(Exception):
        pass

    def focus_menu():
        """Hand the keys to the Actions panel until right/esc."""
        def keys(k):
            if k in ("right", "d", "esc", "q"):
                raise _Back
            return False
        menu.options = [_stay(o) for o in actions()]
        menu.index = min(menu.index, len(menu.options) - 1)
        menu.border_color = "yellow"
        menu.show_cursor = True
        mp.show_cursor = False
        mp.refresh()
        menu.desc_panel = info
        menu.handle_key = keys
        tui.sfx("tab")
        try:
            menu.run()
        except _Back:
            tui.sfx("back")
        menu.border_color = "gray"
        menu.show_cursor = False
        mp.show_cursor = True
        menu.desc_panel = None
        menu.redraw_frame()
        scr.invalidate()

    def _stay(o):
        """An action never closes the Actions panel."""
        fn = getattr(o, "fn", None)
        if fn:
            def run(fn=fn):
                fn()
                getattr(game, "save_now", lambda: None)()
                if stop and stop():
                    raise _Back
            o.fn = run
        return o

    def step(dx, dy):
        x, y = mp.cursor
        nx, ny = x + dx, y + dy
        if not area.inside(nx, ny):
            if menu and dx < 0:
                focus_menu()
                if stop and stop():
                    ended.append(1)
            return
        mp.cursor = (nx, ny)
        ui["icon"] = 0
        tui.sfx("move")

    done = False
    while not done and not ended:
        with scr.lock:
            redraw()
            scr.render()
        key = tui.read_key()
        k = key.lower() if len(key) == 1 else key
        if k == "resize":
            continue
        if k in hotkeys:
            hotkeys[k](game)
            continue
        keys = places_here()
        if ui["focus"] == "map":
            if k in ("up", "w"):
                step(0, -1)
            elif k in ("down", "s"):
                step(0, 1)
            elif k in ("left", "a"):
                step(-1, 0)
            elif k in ("right", "d"):
                step(1, 0)
            elif k in ("enter", " "):
                if not keys:
                    tui.sfx("error")
                elif len(keys) == 1:
                    done = go(keys[0])
                else:
                    ui["focus"], ui["icon"] = "icons", 0
                    tui.sfx("tab")
            elif k in ("esc", "q"):
                if menu:
                    focus_menu()
                    if stop and stop():
                        ended.append(1)
                else:
                    tui.sfx("back")
                    done = True
        else:                                     # on the icon row
            if k in ("left", "a"):
                ui["icon"] = (ui["icon"] - 1) % len(keys)
                tui.sfx("move")
            elif k in ("right", "d"):
                ui["icon"] = (ui["icon"] + 1) % len(keys)
                tui.sfx("move")
            elif k in ("enter", " "):
                done = go(keys[ui["icon"]])
            elif k in ("esc", "q", "down", "s"):
                ui["focus"] = "map"
                tui.sfx("back")

    for panel in (mp, icons, info, left, frame) + ((menu,) if menu else ()):
        panel.close()
    scr.invalidate()
