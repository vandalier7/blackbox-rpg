"""Test build. Journal records and short, non-blocking travel notices.
New dialogue and road events are DRAFT.
"""
import combat
import worldmap
import tui
import quests
from . import fatten as fat


def progress(area):
    patches = [area.patch(x, y) for x, y in area.cells()]
    done = sum(p.explored >= 1 for p in patches)
    percent = int(100 * sum(p.explored for p in patches) / max(1, len(patches)))
    return min(percent, 100 if done == len(patches) else 99), done, len(patches)


def creature(name):
    data = combat.ENEMIES.get(name, {})
    counters = [k for k, v in fat.BANES.items() if name in v[2]]
    counters += [k for k, v in fat.OILS.items()
                 if name in fat.FAMILIES.get(v[2].get("family"), ())]
    lines = []
    if name in fat.SIGNATURES:
        lines.append(fat.SIGNATURES[name])
    if counters:
        lines.append("Counters\n" + ", ".join(counters))
    if all(k in data for k in ("hp", "atk", "defense", "spd")):
        lines.append("Base stats\nHP {hp}   ATK {atk}\nDEF {defense}   SPD {spd}".format(**data))
    return "\n\n".join(lines) or "No known counters."


def record(screen, label, title, details):
    def read():
        tui.report(screen, details.splitlines(), title=title, border_color="cyan")
    return tui.Option(label, read, desc=title, details=details)


def field_tabs(g, screen):
    beasts = [record(screen, name, name, creature(name)) for name in sorted(g.met)]
    areas = []
    for area in g.world.areas.values():
        if area.civilized or not any(area.patch(*xy).seen for xy in area.cells()):
            continue
        pct, done, count = progress(area)
        text = f"Mapped   {pct}%\nFull patches   {done}/{count}"
        met = sorted(set(area.known_enemies) & g.met)
        if met:
            text += "\n\nEncountered\n" + "\n".join(met)
        areas.append(record(screen, f"{area.name}   {pct}%", area.name, text))
    return [tui.Tab("Bestiary", beasts or [tui.Option("(no encounters)", enabled=False)]),
            tui.Tab("Areas", areas or [tui.Option("(no areas)", enabled=False)])]


def arrival(g, before, stage):
    if g.city or g.spot == before:
        return None
    # Roll only on an uninterrupted trip beyond the tutorial. No extra fights.
    if g.world.area.name != "Lush Expanse" and g.rng.random() < .08:
        if g.rng.random() < .5 and g.bag.room_for("Wood"):
            g.bag.add("Wood")
            return "Clest", "Dry wood under that ledge. (+1 Wood)"
        g.copper += 3
        return "Pine", "Someone dropped a few coins. (+3 copper)"
    if g.stage() != stage and g.stage() == "Night":
        return "Pine", "It's dark. Check the ground before we sleep."
    if before[0] != g.world.area.name:
        return "Clest", f"{g.world.area.name}. Let's see what's out here."


def patch_screen(S):
    journal, timed, activity = S.journal, S.timed, S.activity

    def show_journal(self):
        self.info.field_game = self
        try:
            return journal(self)
        finally:
            del self.info.field_game

    def travel(self, word, minutes, seconds=1., start=0, stop=None,
               report=None, then=None, place=None, show=None):
        if word == "traveling" and then and not start and stop is None:
            move, g = then, self.game
            before, stage = g.spot, g.stage()

            def then():
                move()
                notice = arrival(g, before, stage)
                if notice:
                    tui.toast(self.scr, notice[1], title=notice[0], border_color="cyan")
        return timed(self, word, minutes, seconds, start, stop, report, then, place, show)

    def act(self, *a, **kw):
        g = self.game
        area = g.world.area
        old = progress(area)[0]
        free = g.bag.free_slots
        result = activity(self, *a, **kw)
        if not g.city and not self._defeat_arrival:
            if old < 100 and progress(area)[0] == 100:
                tui.toast(self.scr, f"Every patch in {area.name} mapped.", title="Clest")
            elif free and not g.bag.free_slots:
                tui.toast(self.scr, "No more room for new stacks.", title="Pine")
        return result

    S.journal, S.timed, S.activity = show_journal, travel, act

    def practice(original, source):
        def details(self, item):
            rows = original(self, item)
            if fat._gm["module"].ITEMS[item][0] in fat.PRACTICED_KINDS:
                made = getattr(self.game, source).get(item, 0)
                remaining = fat.PRACTICED_AT - made
                label = "Next batch x2" if remaining <= 1 else f"Double yield in {remaining}"
                rows.insert(1, tui.DetailLine(label, fg="cyan"))
            return rows
        return details
    S.recipe_info = practice(S.recipe_info, "cooked")
    S.craft_info = practice(S.craft_info, "crafted")


def install(game_module):
    draw = worldmap.MapBrowser.draw_map

    def map_progress(self):
        draw(self)
        area = self.world.area
        if not area.civilized:
            pct, done, count = progress(area)
            line = f"Mapped {pct}%   Full {done}/{count}"
            if len(line) > self.iw:
                line = f"Mapped {pct}%"
            self.write(self.ih - 1, line.center(self.iw), fg="cyan")
    worldmap.MapBrowser.draw_map = map_progress
    init = tui.TabbedMenu.__init__

    def with_notes(self, screen, x, y, w, h, tabs, *a, **kw):
        game_screen = getattr(kw.get("desc_panel"), "field_game", None)
        if game_screen and kw.get("title") == "Journal":
            tabs = list(tabs) + field_tabs(game_screen.game, screen)
            # Cover the party and patch cards fully, including after a resize.
            x, y, w, h = game_screen._cols(*screen.size())["left"]
            kw["layout"] = lambda c, r: game_screen._cols(c, r)["left"]
        return init(self, screen, x, y, w, h, tabs, *a, **kw)
    tui.TabbedMenu.__init__ = with_notes
    original = quests.QuestLog.__init__

    def setup(self, *a, **kw):
        original(self, *a, **kw)
        S = getattr(game_module, "GameScreen", None)
        if S and not getattr(S, "_fieldnotes", False):
            S._fieldnotes = True
            patch_screen(S)
    quests.QuestLog.__init__ = setup
