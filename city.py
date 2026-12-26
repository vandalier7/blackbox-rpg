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
- Going somewhere walks there: 3 minutes per straight step (no diagonals)
  from the patch you're standing on, with a wait bar. Same patch: no
  time passes. Then the place's screen opens (or "Closed.").
- Each icon shows when its place closes.
- Esc leaves the screen (in the game, leaving goes through the gate).

Everything marked PLACEHOLDER is waiting for real content. Places are
data (PLACES); add one there, and put it on a patch in LAYOUT.
"""

import math
import armor
import os

import pixelart          # noqa: F401  (tui.load_frames needs it importable)
import screen_sizes
import tui
import worldmap

# What the trader pays for one item (copper), by rarity. He buys ANY item
# except Trash, which he won't touch. Rare and up are PLACEHOLDER guesses.
SELL = {"common": 1, "uncommon": 5, "rare": 20, "epic": 60, "legendary": 200}
# Cooked food is worth a little more than its raw ingredient. PLACEHOLDER.
SELL_ITEM = {"Toasted Radish": 2, "Mud Cake": 3}
# Valuables fetch this many times their rarity's price. PLACEHOLDER.
SELL_CLASS = {"Valuable": 4}

STEP_MIN = 3                      # minutes per straight step between patches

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
        desc="The Lotus levels up here. Cook, craft, sleep and store too.",
        offers=["Consume", "Cook", "Craft", "Sleep", "Store",
                "Upgrade Seeker"]),
    "gate": dict(
        name="West Gate", hours=None,
        desc="The way out to the Lush Expanse.",
        offers=["Leave the city"]),
}

# The map (PLACEHOLDER layout), same every run. None = not part of the city,
# so the map doesn't have to be a full rectangle. One place per patch, with
# streets between them. This one is mirrored in play, so the window shows
# x + y from right to left: up to seven of those lines fit beside each other.
# Every patch can be walked on, the gardens and water between places too.
N, R, H, G = None, "road", "house", "garden"
KINDS = [
    [N, N, N, H, G, H, G],
    [N, N, H, R, R, R, H],
    [N, H, G, R, H, G, G],
    [R, R, R, R, R, R, H],
    [G, H, G, R, G, H, N],
    [H, R, R, R, H, N, N],
]
# (x, y) -> the places on that patch, in the order the icons show
LAYOUT = {
    (0, 3): ["gate"],
    (3, 0): ["guild"],
    (5, 0): ["goldsmith"],
    (2, 1): ["armorsmith"],
    (6, 1): ["exotic"],
    (1, 2): ["cookshop"],
    (4, 2): ["weaponsmith"],
    (6, 3): ["informant"],
    (1, 4): ["trader"],
    (5, 4): ["apothecary"],
    (0, 5): ["inn"],
    (4, 5): ["lotus"],
}
INN = next(pos for pos, keys in LAYOUT.items() if "inn" in keys)
GATE = (0, 3)                      # you arrive here, and leave from here

COLORS = {
    "grass": ["#5cb048", "#4fa03e", "#67bd52"],
    "dirt":  ["#a07a4a", "#8f6b3f", "#b08a58"],
    "road":  ["#8a8a8a", "#7a7a7a", "#9a9a9a"],
    "house": ["#c0603a", "#a8502f", "#d0704a"],
    "garden": ["#3f7a38", "#376c31", "#478640"],
    "water": ["#3c6a94", "#345e84", "#4476a2"],
}


OPEN_GROUND = {"garden": "Garden", "water": "Footbridge"}      # kinds with no place: their names


class CityArea:
    """Quacks like worldmap.Area, so worldmap.MapPainter can draw it."""

    def __init__(self, name="The City", spec=None):
        self.name = name
        kinds = KINDS if spec is None else spec["kinds"]
        self.h = len(kinds)
        self.w = len(kinds[0])
        self.grid = [[worldmap.Patch(kind or "grass", 1000 + y * 10 + x)
                      for x, kind in enumerate(row)]
                     for y, row in enumerate(kinds)]
        for y, row in enumerate(kinds):
            for x, kind in enumerate(row):
                # a city is known by heart; holes stay unseen (not drawn)
                self.grid[y][x].seen = kind is not None
                self.grid[y][x].explored = 1.0   # always full bright
        self.holes = {(x, y) for y, row in enumerate(kinds)
                      for x, kind in enumerate(row) if kind is None}
        if spec is None:
            self.exits = {(*GATE, "west"): "Lush Expanse"}
        else:
            self.exits = {(*spec["gate"], spec["gate_side"]): spec["gate_to"]}

    def patch(self, x, y):
        return self.grid[y][x]

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and (x, y) not in self.holes

    def exit_at(self, x, y, side):
        return self.exits.get((x, y, side))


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
    if keys:
        return " & ".join(PLACES[k]["name"] for k in keys)
    x, y = patch
    return OPEN_GROUND.get(KINDS[y][x], "Street")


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

def _look():
    """testcontent/cityhud.py in the game's own window, None in a terminal."""
    if tui.core.backend is None:
        return None
    from testcontent import cityhud
    return cityhud


HERE_H = 13                        # the Here panel; Actions sits under it


def geom(c, r):
    """Like the cooking screen and the Lotus: frame, equal side columns,
    the middle gets the rest."""
    if _look():
        return _look().geom(c, r)
    x, y, w, h = screen_sizes.frame(c, r)
    side = max(23, min(30, (w - 2) // 4))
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
            ("Bow", 300, "Quiet, and kind to the shoulders."),
        ],
    },
    "armorsmith": {
        tab: [(name, item.price, item.desc) for name, item in armor.ARMOR.items()
              if item.slot == slot]
        for tab, slot in (("Headgear", "Headgear"), ("Chestplates", "Chestplate"),
                          ("Leg plates", "Leg Plates"), ("Boots", "Boots"))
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


def _stats_line(name, clest):
    """Equipment stats using Clest's current attributes."""
    import weapons
    if name in armor.ARMOR:
        piece = armor.ARMOR[name]
        return piece.stats()
    w = weapons.WEAPONS.get(name)
    if not w:
        return ""
    d = clest.derived(weapon=w)
    return "ATK {ATK:g}\nSPD {SPD:g}\nACC {ACC:g}".format(**d)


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
        self.real_item = item or name
        self.body = desc
        self.stats = ""
        self.category = ""
        self.price_label = "Price"

    def segments(self, width, name_w, amount_w=0):
        price = tui_money(self.price)
        if len(self.label) + 1 + len(price) > width:
            price = tui_money(self.price, compact=True)
        return [(0, self.label[:max(0, width - len(price) - 1)],
                 tui.letter_style(self.name) or self.rarity_fg),
                (max(0, width - len(price)), price,
                 "yellow")]


class _ArtLine(tui.DetailLine):
    """One native pixel-art row, centered like the item title."""
    def __init__(self, cells):
        super().__init__("")
        self.cells = cells

    def wrap(self, width):
        return [self]

    def draw(self, panel, row, align="left", col=0, width=None):
        width = panel.iw if width is None else width
        panel.image([self.cells], row=row,
                    col=col + max(0, (width - len(self.cells)) // 2))


class _ShopInfo(tui.InfoPanel):
    """Selected merchandise, with the quest footer kept separate."""
    def __init__(self, *args, **kwargs):
        self.option = None
        self.art_cache = {}
        super().__init__(*args, center_headings=True, **kwargs)

    def _draw_info(self):
        opt = self.option
        if not isinstance(opt, _GoodsOption) or not self.iw or not self.ih:
            return super()._draw_info()
        import game as g
        self.padding = 1 if self.iw >= 25 else 0
        w = self.iw - 2 * self.padding
        heading, body = self.footer() if self.footer else ("", "")
        footer_rows = (len(tui.wrap(heading, w)) +
                       (len(tui.wrap(body, w)) if body else 0) + 1
                       if self.footer else 0)
        limit = max(0, self.ih - footer_rows)
        name = tui.DetailLine(opt.real_item, tui.rarity_color(_rarity(opt.real_item)),
                              bold=True)
        stats = [tui.DetailLine(label, value=value, value_fg=None)
                 for label, value in (line.split(" ", 1)
                     for line in opt.stats.splitlines())]
        price = tui.DetailLine(opt.price_label, value=tui_money(opt.price),
                               value_fg="yellow")
        core = [name] + stats + [price]
        if opt.price_label == "Sell price":
            core.append(tui.DetailLine(opt.body, "gray"))
        category = [tui.DetailLine(opt.category, "gray", bold=True)] if opt.category else []
        # On a short terminal keep every stat and the price above the quest.
        count = lambda rows: sum(len(line.wrap(w)) for line in rows)
        art_space = max(0, limit - count(core))
        if category and art_space >= 9:
            core[1:1] = category
            art_space -= count(category)
        item = opt.real_item
        max_rows = min(8, art_space, w // 2)
        cells = None
        if item in g.ITEMS and max_rows >= 2:
            cache_key = (item, max_rows)
            if cache_key not in self.art_cache:
                self.art_cache[cache_key] = g.GameScreen._item_cells(
                    item, max_rows=max_rows)
            cells = self.art_cache[cache_key]
        rows = [_ArtLine(row) for row in (cells or [])]
        if count(rows + core) + 1 <= limit and cells:
            rows.append(tui.DetailLine(""))
        rows += core
        if category and category[0] not in rows and count(rows + category) <= limit:
            rows[rows.index(name)+1:rows.index(name)+1] = category
        if opt.body and opt.price_label != "Sell price" and count(rows) + 2 <= limit:
            rows.extend([tui.DetailLine("─" * w, tui.EDGE),
                         tui.DetailLine(opt.body, "gray")])
        old_summary, old_details = self.summary, self.details
        self.summary, self.details = "", rows
        try:
            super()._draw_info()
        finally:
            self.summary, self.details = old_summary, old_details


def shop_geom(c, r):
    """Same frame as the city screen: equal side columns, middle gets the
    rest."""
    x, y, w, h = screen_sizes.frame(c, r)
    side = max(23, min(30, (w - 2) // 4))
    mw = w - 2 - 2 * side
    return {"frame": (x, y, w, h),
            "left": (x + 1, y + 1, side, h - 2),
            "menu": (x + 1 + side, y + 1, mw, h - 2),
            "info": (x + w - 1 - side, y + 1, side, h - 2)}


def shop_screen(scr, game, key, on_progress=None, on_ready=None):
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
    info = _ShopInfo(scr, 0, 0, 1, 1, title="Info",
                     footer=game.main_quest_info, layout=at("info"))

    def buy(name, price):
        def go():
            cost = round(game.mods.apply("shop.buy", price,
                                         {"place": key, "item": name}))
            import game as g              # the real items (late: no cycle)
            if name not in g.ITEMS or not hasattr(game, "bag"):
                tui.sfx("error")
                tui.toast(scr, f"PLACEHOLDER: buying isn't built yet "
                          f"({name}, {tui_money(cost)}).",
                          border_color="yellow")
                return
            if game.copper < cost:
                tui.sfx("error")
                tui.toast(scr, f"Not enough money ({tui_money(cost)} needed).",
                          border_color="red")
                return
            if not game.bag.room_for(name):
                tui.sfx("error")
                tui.toast(scr, "Bag is full.", border_color="red")
                return
            game.copper -= cost
            game.bag.add(name, 1)
            getattr(game, "save_now", lambda: None)()
            tui.sfx("purchase")
            tui.toast(scr, f"Bought {name} for {tui_money(cost)}.",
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
            if kind == "Quest":
                continue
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
            repayment = min(cost, game.trader_debt)
            payment = (f"Reduces debt by {tui_money(repayment)}." if repayment
                       else f"Pays {tui_money(cost)} each.")
            if repayment and cost > repayment:
                payment += f" Change: {tui_money(cost - repayment)}."
            opt = _GoodsOption(f"{name} x{n}", cost, "You have "
                               f"{n}. Sells one at a time.",
                               f"Sell one {name}.\nYou have {n}.\n" + payment,
                               item=name)
            opt.body = f"You have {n}. " + payment
            opt.stats = _stats_line(name, game.clest)
            opt.price_label = "Sell price"
            opt.fn = sell(name, cost)
            rows.append(opt)
        return rows or [tui.Option(
            "(nothing to sell)", enabled=False, desc="",
            details="He buys anything but Trash.")]

    def sell(name, cost):
        def go():
            if not game.sell_to_trader(name, cost):
                return
            getattr(game, "save_now", lambda: None)()
            tui.sfx("purchase")
            tab = sell_tab[0]
            tab.options[:] = sell_rows()
            menu.index = min(menu.index, len(tab.options) - 1)
            left_dirty.append(1)
            if on_progress:
                on_progress()
        return go

    sell_tab = []
    left_dirty = []
    tabs = []
    stock = STOCK.get(key, {})
    for tab in (stock or {o: [] for o in p["offers"]}):
        rows = []
        for name, price, desc, *more in stock.get(tab, []):
            stats = _stats_line(name, game.clest)
            cost = round(game.mods.apply("shop.buy", price,
                                        {"place": key, "item": name}))
            body = desc + ("\n" + more[0] if more else "")
            opt = _GoodsOption(name, cost, body,
                               f"{body}\n\n{stats}\nPrice: {tui_money(cost)}")
            opt.stats = stats
            if name in armor.ARMOR:
                piece = armor.ARMOR[name]
                opt.category = f"{piece.kind} / {piece.slot}"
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
        cells = icon_cells(key)
        if cells:
            w = max(len(r) for r in cells)
            left.image(cells, row=0, col=max(0, (left.iw - w) // 2))
        row = 9
        left.write(row, p["name"], fg="yellow", bold=True, align="center")
        left.write(row + 1, hours_line(key), fg="gray", align="center")
        text, color = status(key, game.clock.now())
        left.write(row + 2, text, fg=color, align="center")
        row += 4
        bottom = left.ih - (4 if key == "trader" and game.trader_debt else 3)
        for i, line in enumerate(tui.wrap(p["desc"], left.iw)[:max(0, bottom-row)]):
            left.write(row+i, line)
        left.write(left.ih - 3, "Funds", fg="gray")
        left.write(left.ih - 3, tui_money(game.copper, compact=True), fg="yellow",
                   align="right")
        if key == "trader" and game.trader_debt:
            left.write(left.ih - 4, "Debt", fg="gray")
            left.write(left.ih - 4, tui_money(game.trader_debt, compact=True), fg="yellow", align="right")
        left.write(left.ih - 1, "left/right: tab   esc: back", fg="gray")

    # run the tabbed menu; the left panel is redrawn on every key
    orig_draw = menu.draw

    def draw_both():
        draw_left()
        info.option = menu.selected
        orig_draw()
    menu.draw = draw_both
    if on_ready:
        menu.draw()
        on_ready()
    menu.run()
    for panel in (menu, info, left, frame):
        panel.close()
    scr.invalidate()


def tui_money(copper, compact=False):
    import lotus
    return lotus.money(copper, compact=compact)


class _MapPanel(tui.Panel):
    """The city map: your patch blinks, a yellow ring is the cursor."""

    def __init__(self, scr, area, game, view_spec=None, orient=tuple, **kw):
        self.area, self.game = area, game
        self.orient = orient
        self.view_layout = LAYOUT if view_spec is None else view_spec["layout"]
        self.cursor = pos(game)
        self.painter = worldmap.MapPainter(COLORS, patch_px=5, gap_px=1)
        self._blink_on, self._blink_at = True, 0.0
        self.show_cursor = True            # False while the keys are elsewhere
        self.look = None                   # draws it in the game's own window
        kw.setdefault("border", "round")
        kw.setdefault("border_color", "gray")
        super().__init__(scr, 0, 0, 1, 1, title="Map",
                         on_draw=lambda p: p.refresh(), **kw)
        self.add_ticker(self._tick)

    def refresh(self):
        if self.look:
            self.look.draw()
            return
        self.redraw_frame()
        # a gold dot per place, on every patch you're not standing on
        here = self.orient(pos(self.game))
        marks = {p: (len(keys), "#f2c230") for p, keys in self.view_layout.items()
                 if p != here}
        img = self.painter.paint(self.area, here,
                                 self.orient(self.cursor) if self.show_cursor else None,
                                 self._blink_on, marks=marks)
        self.image(tui.load_frames(img, mode="color")[0], align="center",
                   row=0)

    def _tick(self, now):
        if self.look:
            return self.look.tick()
        if now - self._blink_at < 0.45:
            return False
        self._blink_at = now
        self._blink_on = not self._blink_on
        self.refresh()
        return True


def run(scr, game, on_leave=None, hotkeys=None, places=None,
        actions=None, stop=None, on_visit=None, on_progress=None, on_arrival=None,
        view_spec=None, orient=tuple):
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
    area = CityArea(spec=view_spec)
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
    look = _look()
    icons = None if look else tui.Panel(scr, 0, 0, 1, 1, border="round", border_color="cyan",
                                        layout=at("icons"))
    mp = _MapPanel(scr, area, game, view_spec=view_spec, orient=orient, layout=at("map"))
    ui = {"focus": "map", "icon": 0, "left": False}
    if look:
        look = look.CityLook(game, area, mp, info, mp.view_layout, orient)
        look.ui, mp.look = ui, look

    def places_here():
        return LAYOUT.get(tuple(mp.cursor), [])

    def empty_text():
        return "Nothing here." if tuple(mp.cursor) == tuple(pos(game)) else "Enter: walk here."

    def draw_icons():
        if look:                         # (a strip of the map, drawn with it)
            return
        now = game.clock.now()
        keys = places_here()
        icons.title = patch_label(mp.cursor)
        icons.redraw_frame()
        icons.clear_content()
        if not keys:
            icons.write(icons.ih // 2, empty_text(), fg="gray",
                        align="center")
            return
        cw = min(24, max(1, icons.iw // len(keys)))
        x0 = max(0, (icons.iw - cw * len(keys)) // 2)
        for i, key in enumerate(keys):
            col = x0 + i * cw
            cells = icon_cells(key)
            if cells:
                iw = max(len(row) for row in cells)
                if iw > cw:
                    start = (iw - cw) // 2
                    cells = [row[start:start+cw] for row in cells]
                    iw = cw
                icons.image(cells, row=1, col=col + (cw - iw) // 2)
            on = ui["focus"] == "icons" and ui["icon"] == i
            labels = tui.wrap(PLACES[key]["name"], max(1, cw - 2))
            for row, name in enumerate(labels[-2:], 11 - min(2, len(labels))):
                label = f" {name} "[:cw]
                icons.write(row, label, col=col + (cw - len(label)) // 2,
                            fg="black" if on else None,
                            bg="yellow" if on else None)
            text, color = status(key, now)
            icons.write(11, text.center(cw)[:cw], col=col, fg=color)

    def draw_left():
        left.clear_content()
        when = game.time_text()
        if look:                         # a narrower panel: the time of day below
            when, _, stage = when.rpartition("·")
            left.write(1, stage.strip(), fg="gray")
            when = when.rstrip()
        left.write(0, when, fg="gray")
        here = tuple(pos(game))
        top = 3 if look else 2
        left.write(top, "You are at", fg="gray")
        left.text(patch_label(here), start_row=top + 1, fg="cyan")
        try:
            import lotus
            left.write(top + 3, "Funds", fg="gray")
            left.write(top + 3, lotus.money(game.copper, compact=True), fg="yellow",
                       align="right")
        except Exception:
            pass
        help_rows = ["arrows: pick a patch", "enter: go there"] + \
            (["left edge: actions"] if menu else ["esc: leave"]) + \
            [(fn.__doc__ or k).strip() for k, fn in hotkeys.items()
             if not (k.lower().startswith("f") and k[1:].isdigit())]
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
            info.show(patch_label(mp.cursor), "You're here." if not steps else walk)

    def redraw():
        draw_left()
        draw_icons()
        draw_info()
        if menu:
            menu.draw()
        mp.refresh()

    def walk_to(patch):
        """Walk to any patch of the city; the time goes by on the way."""
        steps = steps_to(game, patch)
        if steps:
            minutes = steps * STEP_MIN
            seconds = 0.5 + 0.2 * (steps - 1)
            game.spend(minutes)
            if look:                     # (she is seen walking, with the time below)
                look.go(look.path(pos(game), patch), minutes, seconds)
            else:
                tui.wait(scr, "walking", seconds=seconds, slots=3, hold=0,
                         status=lambda k: f"+{round(minutes * k)} min")
            game.city_pos = patch
            if look:
                look.walk = None
            getattr(game, "save_now", lambda: None)()

    def go(key):
        walk_to(tuple(mp.cursor))
        # A multi-service patch retains its icon selection across a visit,
        # including when a shop is closed. Single-service patches go back
        # to normal map navigation.
        ui["focus"] = "icons" if len(places_here()) > 1 else "map"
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
            shop_screen(scr, game, key, on_progress=on_progress)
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
        x, y = orient(mp.cursor)
        nx, ny = x + dx, y + dy
        if not area.inside(nx, ny):
            if menu and dx < 0:
                focus_menu()
                if stop and stop():
                    ended.append(1)
            return
        mp.cursor = orient((nx, ny))
        ui["icon"] = 0
        tui.sfx("move")

    if on_arrival:
        with scr.lock:
            redraw()
        on_arrival()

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
            if stop and stop():             # e.g. a skipped quest moved them
                ended.append(1)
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
                    if tuple(mp.cursor) == tuple(pos(game)):
                        tui.sfx("error")
                    else:
                        walk_to(tuple(mp.cursor))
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

    for panel in filter(None, (mp, icons, info, left, frame) + ((menu,) if menu else ())):
        panel.close()
    scr.invalidate()
