"""The main menu of the game's own window (demo.py): the scenery of the patch
over the whole screen, and big buttons on its dark side.

GameScreen still makes the list of actions, with its gates and side quests;
options() turns that list into buttons. Home holds the picture, which stays
between two menus, and HomeMenu the keys. window/front.py paints it.
The screens that open from here (Travel, Bag, ...) keep the layout in
mainhud.py: covered() fades the scenery to black first and back afterwards.
"""
import functools
import time

import tui
from testcontent import mainhud
from testcontent.battlehud import HP_EMPTY, POWER
from window.front import FADE

LEFT, WIDE, GAP = 3.6, 27, 1.33              # the two columns, in cells
DOWN = .67                                   # between two rows of buttons
PEOPLE_H, TILE_H, TILE_LEAST, CALL_H = 5.07, 4, 2.6, 3
BOTH = 2*WIDE + GAP
HELP_ROW = 1.1
KEYS_UP = 2.9                                # the keys: this far above the bottom
WORDS = 47                                   # letters in a line of the quest
HELP_WORDS = 57
SURE = ("Explore", "Hunt", "Travel", "Camp", "Map", "Bag", "Journal", "Settings")
ICON = {"Explore": "explore", "Hunt": "hunt", "Travel": "travel", "Camp": "camp", "Map": "map",
        "Bag": "bag", "Journal": "journal", "Settings": "settings"}
# Where the quests' own words send people, in the words on these buttons.
SAID = (("(Forage: Material)", "(Explore > Materials)"), ("(Forage: ", "(Explore > "), ("(Status: ", "("), ("(Inventory)", "(Bag)"), ("Actions > ", ""))
COVERED = ("travel", "look_map", "inventory", "journal", "member_window")     # screens of their own


# ---------------------------------------------------------------- the buttons
def button(option, role, icon=None, label=None, help=None, sub="", short=False, below=False):
    """An Option with what its button shows. role: what it is, whatever it is
    called at the moment (Camp, Build Camp and Lotus share one)."""
    option.role, option.icon = role, icon or ICON.get(role, "talk")
    option.label = label or option.label
    if not option.enabled:
        help = in_our_words(" ".join(filter(None, (option.details or option.desc).split("\n"))))
    option.help = help if help is not None else option.desc
    option.sub, option.short, option.below = sub, short, below
    return option


def in_our_words(text):
    for old, new in SAID:
        text = text.replace(old, new)
    return text


def choice(gs, title, options, color="yellow"):
    """A small menu that closes before what was picked in it starts."""
    def run():
        picked = []

        def take(option):
            option.pick = option.fn
            option.fn = lambda: picked.append(option)
            return option
        rows = [take(tui.Option(o.label, o.fn, o.desc, o.enabled, o.details)) for o in options]
        w, h = 18, len(rows) + 3
        menu = tui.Menu(gs.scr, 6, 6, w, h, rows + [tui.Option("Back", lambda: None, desc="Never mind.")],
                        title=title, border_color=color, desc_panel=gs.info, close_on_select=True,
                        layout=gs.popup_layout(6, 6, w, h))
        last = gs.hud.get("choice", {}).get(title, 0)
        menu.index = next((i for i in (last, *range(len(rows))) if rows[i].enabled), 0)
        menu.run()
        if picked:
            gs.hud.setdefault("choice", {})[title] = rows.index(picked[0])
            return picked[0].pick()
    return run


def explore(gs, search, forage):
    """Explore is a screen of its own: cards (explorehud.py). Forage is its banners."""
    from testcontent import draws, explorehud
    g = gs.game
    patch = g.world.here
    done = patch.explored >= 1
    minutes, sp, _ = draws.price(g)
    help = "Fully explored. You can still draw cards here." if done else \
        f"Draw {draws.CARDS} cards: finds, news or enemies. {minutes} minutes and {sp} SP."
    # A quest that allows only one of them leaves the reason on the other.
    opt = tui.Option("Explore", lambda: explorehud.run(gs), desc=search.desc,
                     enabled=search.enabled or forage.enabled, details=search.details)
    return button(opt, "Explore", help=help, sub="100%" if done else "")


def camp(gs, option):
    import game
    g = gs.game
    if g.at_wild_lotus():
        return button(option, "Camp", "lotus")
    if g.camped:
        always = g.at_village()
        return button(option, "Camp", help=option.desc, sub="" if always else g.camp_time())
    wood = g.bag.count("Wood")
    return button(option, "Camp", help=f"Takes {game.COST['build_camp']} minutes. The fire lasts {game.CAMP_LIFE // 3600} hours.",
                  sub=f"{wood}/{game.CAMP_WOOD} wood", short=wood < game.CAMP_WOOD, below=True)


def person(gs, who, color):
    g = gs.game
    opt = gs.gate(tui.Option(who.name, lambda: gs.member_window(who, color)), "status." + who.name.lower())
    if opt.enabled:
        opt = gs.gate(opt, "status")
    parts = []
    if who is g.clest:
        parts.append(g.equipment.get("Clest", {}).get("Weapon") or "Bare hands")
        for count, name in ((getattr(who, "skill_points", 0), "skill point"), (who.points, "attribute point")):
            if count:
                parts.append(f"{count} {name}{'s' if count != 1 else ''}")
    else:
        import lotus
        parts.append(f"Lotus Lv {lotus.level(g)}")
    parts += [f"{stat} {now:g}/{most:g}" for stat, (now, most) in who.stats.items()]
    return button(opt, who.name, "talk", help=" · ".join(parts + g.buff_tags(who.name)))


def options(gs, found):
    """The buttons for the actions GameScreen offers here, in their order."""
    import game
    g = gs.game
    by = {o.label: o for o in found if o.selectable}
    take = lambda *names: next((by.pop(n) for n in names if n in by), None)
    search, forage = take("Explore"), take("Forage")
    made = {"Hunt": take("Hunt"), "Travel": take("Travel"),
            "Map": take("Map"), "Journal": take("Journal")}
    tent = take("Camp", "Build Camp", "Lotus", "Claim Lotus")
    bag, help_, audio = take("Inventory"), take("Help"), take("Audio")
    take("Status")                           # (Clest's and Pine's own buttons)
    for role, option in list(made.items()):
        if option is None:
            del made[role]
    if "Hunt" in made:
        button(made["Hunt"], "Hunt", help="Pick something to hunt.")
    if "Travel" in made:
        button(made["Travel"], "Travel", help=f"Go somewhere else. {game.COST['travel']} minutes for each patch.")
    if "Map" in made:
        button(made["Map"], "Map", help="What you know about every patch you've seen.")
    if "Journal" in made:
        button(made["Journal"], "Journal")
    if search and forage:
        made["Explore"] = explore(gs, search, forage)
    if tent:
        made["Camp"] = camp(gs, tent)
    if bag:
        made["Bag"] = button(bag, "Bag", label="Bag", help="What you carry.",
                             sub=f"{g.bag.used_slots}/{g.bag.capacity}")
    made["Settings"] = button(tui.Option("Settings", choice(gs, "Settings", [o for o in (help_, audio) if o])),
                              "Settings", help="Help and sound.")
    calls = []                               # whoever waits here, and the village
    for option in by.values():
        if option.enabled or option.fade:
            icon = "village" if not option.fade else "camp" if option.label.startswith("Rest") else \
                "hunt" if option.label.startswith("Fight") else "talk"
            calls.append(button(option, option.label, icon))
    return calls + [person(gs, g.clest, "yellow"), person(gs, g.pine, "cyan")] + \
        [made[role] for role in SURE if role in made]


def lines_of(found):
    """[[index, ...]]: which buttons share a line."""
    calls = sum(o.role not in ICON and o.role not in ("Clest", "Pine") for o in found)
    out = [list(range(i, min(i+2, calls))) for i in range(0, calls, 2)]
    return out + [list(range(i, min(i+2, len(found)))) for i in range(calls, len(found), 2)]


# ---------------------------------------------------------------- the picture
class Home:
    """The whole picture. It stays while small menus and reports open on it."""

    def __init__(self, gs):
        self.gs = gs
        self.options, self.at = [], 0
        self.help, self.bad = "", False
        self.waiting = False                 # the menu itself has the keys
        self.under = 0                       # how many screens cover it
        self.fade = [None, None]
        self.places = {}                     # role -> its button, in cells
        self.stamp = None
        self.panel = tui.Panel(gs.scr, 0, 0, 1, 1, border=None,
                               layout=lambda c, r: (0, 0, c, r), on_draw=lambda p: self.draw())
        self.panel.add_ticker(self.tick)

    @property
    def shown(self):
        return self.panel.visible

    def sync(self):
        """Only this or the panels of mainhud.py are there, never both."""
        gs = self.gs
        on = not self.under and not gs.game.city
        self.panel.visible = on
        gs.scr.toast_room = 3 if on else 0       # small notices stay clear of the explored bar
        for p in (gs.bg, gs.info, gs.quests):
            p.visible = not on

    def renew(self):
        """What the buttons say, from the game as it is now."""
        if self.gs.game.city:
            return
        roles = [o.role for o in self.options]
        at = roles[self.at] if roles else self.gs.hud.get("button", "Explore")
        self.options = self.gs.menu_options()
        roles = [o.role for o in self.options]
        self.at = roles.index(at) if at in roles else roles.index("Clest")
        self.draw()

    def say(self, text):
        self.help = text
        self.draw()

    # ---- drawing
    def now(self):
        g = self.gs.game
        return g.time_text(), g.camp_time(), g.city, [list(who.stats.values()) for who in (g.clest, g.pine)]

    def tick(self, now):
        """Time passes while they explore or rest: show it."""
        if self.stamp == self.now():
            return False
        self.draw()
        return True

    def draw(self):
        p = getattr(self, "panel", None)
        if p is None or self.gs.game.city:
            return
        with self.gs.scr.lock:
            self.stamp = self.now()
            p.clear_content()
            p.art = self.items(p.w, p.h)

    def scene(self):
        """The scenery behind it all."""
        from window import land
        g = self.gs.game
        here = g.world.here
        look = mainhud.LOOKS.get(g.stage(), "day")
        if not land.knows(here.kind):
            return {"kind": "field", "look": look, "bright": .5, "horizon": self.panel.h * .4}
        return {"kind": "scene", "patch": here.kind, "look": look, "light": 1, "front": True,
                "fire": bool(g.camped), "lotus": bool(g.at_wild_lotus())}

    def quest(self, side=True):
        """[(line, look)] of the main and the side quest. side: with what to
        do for the side quest, not only its name."""
        found = self.gs.game.main_quest_info()
        rows = []
        for i, (heading, body) in enumerate([found] if isinstance(found, tuple) else found):
            title, _, rest = body.partition("\n")
            rows.append((title, "side" if i else "title"))
            wrapped = tui.wrap(in_our_words(rest), WORDS) if rest else []
            most = 3 if not i else 1 if side else 0
            if len(wrapped) > most > 0:
                wrapped = wrapped[:most-1] + [wrapped[most-1][:WORDS-1] + "…"]
            rows += [(line, "text") for line in wrapped[:most]]
        return rows

    def items(self, cols, rows):
        g = self.gs.game
        found = self.options
        lines = lines_of(found)
        calls = sum(1 for line in lines if found[line[0]].role not in ICON and found[line[0]].role != "Clest")
        tiles = max(1, len(lines) - calls - 1)
        step = 1.25
        top = 1.8 + max(0, rows-40) * .4
        # On a crowded day the side quest says less, then the keys leave.
        for side, keys in ((True, rows-KEYS_UP), (False, rows-KEYS_UP), (False, rows-1)):
            quest = self.quest(side)
            quest_h = max(4.4, len(quest)*step + 1)
            room = keys - top - calls*(CALL_H+DOWN) - (PEOPLE_H+DOWN) - quest_h - .8 - 2*HELP_ROW - .2
            tall = room/tiles - DOWN
            if tall >= TILE_LEAST:
                break
        tall = max(TILE_LEAST, min(TILE_H, tall))
        spots, y = {}, top
        for line in lines:
            role = found[line[0]].role
            h = PEOPLE_H if role == "Clest" else tall if role in ICON else CALL_H
            for i, index in enumerate(line):
                alone = len(line) == 1 and role not in ICON
                spots[index] = (LEFT + i*(WIDE+GAP), y, BOTH if alone else WIDE, h)
            y += h + DOWN
        self.places = {found[i].role: spot for i, spot in spots.items()}
        help_y = y + quest_h + .8
        help_rows = max(1, int((keys - help_y) / HELP_ROW))
        text = tui.wrap(self.help, HELP_WORDS) if self.help else []
        if len(text) > help_rows:
            text = text[:help_rows-1] + [text[help_rows-1][:HELP_WORDS-1] + "…"]
        buttons = []
        for i, o in enumerate(found):
            buttons.append({"box": spots[i], "label": o.label, "icon": o.icon, "sub": o.sub, "short": o.short,
                            "below": o.below, "on": o.enabled, "picked": i == self.at, "calls": o.fade,
                            "who": self.who(o.role)})
        art = [self.scene(), {
            "kind": "front", "tiles": buttons, "fade": self.fade,
            "quest": {"box": (LEFT, y, BOTH, quest_h), "rows": quest, "step": step, "pad": (quest_h - len(quest)*step)/2},
            "help": text, "help_at": (LEFT + .3, help_y, 1, 1), "keys_at": (LEFT + .3, keys, 1, 1),
            "keys": self.waiting and keys < rows-1, "place": self.place(), "place_at": (cols - 4, 2.1, 0, 0),
            "explored": self.explored(cols, rows)}]
        return art

    def who(self, role):
        g = self.gs.game
        if role not in ("Clest", "Pine"):
            return None
        who = g.member(role)
        clest = who is g.clest
        xp = None
        if not clest:
            import lotus
            xp = lotus.state(g)["xp"] / max(1, lotus.xp_to_next(lotus.level(g)))
        bars = [(stat, now, most, mainhud.hp_color(who) if stat == "HP" else POWER[stat][0],
                 HP_EMPTY if stat == "HP" else POWER[stat][1]) for stat, (now, most) in who.stats.items()]
        return {"name": who.name, "bars": bars, "xp": xp, "buffs": g.buff_tags(role),
                "points": getattr(who, "skill_points", 0) + who.points if clest else 0,
                "color": (242, 200, 74) if clest else (84, 184, 216),
                "edge": (120, 96, 40) if clest else (50, 100, 116)}

    def place(self):
        """[(words, color, size, rows down)] in the sky."""
        g = self.gs.game
        day, clock = [part.strip() for part in g.time_text().split("·")][:2]
        name = g.world.area.name
        rows = [(name if g.world.area.civilized else g.world.here.kind.capitalize(), "yellow", 2.1, 0),
                ("" if g.world.area.civilized else name, "white", 1.15, 2.4), (f"{day} · {clock}", "white", 1.15, 3.9)]
        if g.bet and not g.bet.get("done"):
            rows.append(("Bet: " + g.bet_tally(), "white", 1.15, 5.4))
        return [row for row in rows if row[0]]

    def explored(self, cols, rows):
        import rules
        g = self.gs.game
        if g.world.area.civilized:
            return None
        value = g.world.here.explored
        box = (max(LEFT + BOTH + 3, cols - 60.7), rows - 4.4, 0, 2.4)
        self.found_at = box = (box[0], box[1], cols - 4 - box[0], box[3])
        return {"box": box, "value": min(1, max(0, value)), "text": f"{rules.exploration_percent(value)}%",
                "key": ("explored", g.spot, "front")}


# ---------------------------------------------------------------- the keys
class HomeMenu(tui.Menu):
    """Moves over the buttons of Home. It shows nothing itself."""

    WAYS = {"up": (0, -1), "w": (0, -1), "down": (0, 1), "s": (0, 1),
            "left": (-1, 0), "a": (-1, 0), "right": (1, 0), "d": (1, 0)}

    def __init__(self, gs, found):
        self.gs, self.home = gs, gs.home
        last = gs.hud.get("button", "Explore")   # (making it already picks one)
        super().__init__(gs.scr, 0, 0, 1, 1, found, border=None)
        self.visible = False
        roles = [o.role for o in found]
        self.index = roles.index(last) if last in roles else roles.index("Clest")
        self.draw()

    def draw_list(self):
        home = self.home
        if self.options and hasattr(self.options[0], "role"):
            home.options, home.at = self.options, self.index
            self.gs.hud["button"] = self.selected.role
            home.say(self.selected.help)

    def draw_desc(self):
        pass

    def go(self, dx, dy):
        """The button that way; around the edge it comes in on the other side."""
        lines = lines_of(self.options)
        row = next(i for i, line in enumerate(lines) if self.index in line)
        col = lines[row].index(self.index)
        if dy:
            row = (row+dy) % len(lines)
            if len(lines[row]) > 1 or col == 0:
                self.col = col = getattr(self, "col", col) if len(lines[row]) > 1 else col
            self.index = lines[row][min(col, len(lines[row])-1)]
        else:
            self.col = (col+dx) % len(lines[row])
            self.index = lines[row][self.col]

    def run(self):
        import game
        while True:
            self.home.waiting = True
            with self.screen.lock:
                self.draw()
                self.screen.render()
            key = tui.read_key()
            k = key.lower() if len(key) == 1 else key
            if k == "resize":
                continue
            if k in self.WAYS:
                before = self.index
                self.go(*self.WAYS[k])
                if self.index != before:
                    tui.sfx("move")
                continue
            self.home.waiting = False
            if k in ("enter", " "):
                option = self.selected
                if not option.enabled:
                    tui.sfx("error")
                    continue
                tui.sfx("select")
                self.home.draw()             # (the keys leave with it)
                result = option.fn() if option.fn else None
                if isinstance(result, (int, float)) and result < 0:
                    self._close()
                    # A screen's -1 means "something changed". Here -1 is Esc: quit the game?
                    return game.REBUILD if result == -1 else result
            elif k in ("esc", "q"):
                tui.sfx("back")
                self._close()
                return self.escape_returns
            else:
                used = self.gs.hotkey(k, self)
                if not isinstance(used, bool) and isinstance(used, int) and used < 0:
                    self._close()
                    return used


# ---------------------------------------------------------------- screens over it
def covered(gs, fn, when=lambda *a: True):
    """fn is a screen of its own: the scenery goes black, and comes back after."""
    @functools.wraps(fn)
    def run(*args, **kw):
        home = gs.home
        if not home.shown or not when(*args):
            return fn(*args, **kw)
        home.fade[:] = "out", None
        gs.scr.render()
        time.sleep(FADE)
        home.under += 1
        with gs.scr.lock:
            home.sync()
        try:
            return fn(*args, **kw)
        finally:
            with gs.scr.lock:
                home.under -= 1
                home.fade[:] = "in", None
                home.sync()
                home.draw()
    return run


def setup(gs):
    """Called by mainhud.setup, once its panels are there."""
    gs.home, gs.fighting = Home(gs), False
    home = gs.home
    g = gs.game
    for name in COVERED:
        setattr(gs, name, covered(gs, getattr(gs, name)))
    gs.camp = covered(gs, gs.camp, lambda: g.camped)
    gs.wild_lotus = covered(gs, gs.wild_lotus, lambda: gs.at_home())
    listed, fight = gs.menu_options, gs.fight

    def menu_options():
        found = listed()
        return found if g.city else options(gs, found)

    def fight_over(*args, **kw):
        """A battle takes the frame and Info along, and hides the rest itself."""
        with gs.scr.lock:
            gs.bg.visible = gs.info.visible = gs.fighting = True
        try:
            return fight(*args, **kw)
        finally:
            with gs.scr.lock:
                gs.fighting = False
                home.sync()

    def patch_tour():
        """After the bet: what the explored bar is, and where the finds are."""
        def point(box, title, message):
            x, y, w, h = box
            spot = tui.Panel(gs.scr, 0, 0, 1, 1, border=None, layout=lambda c, r: (int(x), int(y), round(w)+1, round(h)+1))
            spot.visible = False
            try:
                tui.focuser(spot, title, message)
            finally:
                spot.close()
        gs.refresh()
        point(home.found_at, "Exploration",
              "This bar shows how much of the patch you've explored. The pond is at 100% because "
              "Kroy and Mia shared their findings with you.")
        point(home.places["Map"], "Resources and enemies",
              "Exploring reveals what you can gather and which enemies live here. The Map lists them. "
              "More filled dots mean more supplies or more frequent encounters.")

    gs.menu_options, gs.fight, gs.patch_tour = menu_options, fight_over, patch_tour
    gs.action_menu = lambda found, last: HomeMenu(gs, found)
    for p in (gs.header, gs.patch, *gs.members):     # (their places are taken)
        p.visible = False
    home.sync()
    home.renew()
