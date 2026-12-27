"""Explore in the game's own window: pick a banner, pay with SP and time, and
four cards are dealt face down. This file runs the draw: when each card opens,
the fight when enemies are among them, and what they get. What is on the cards
is decided in draws.py, how it looks in window/cards.py. The terminal keeps
the old Explore and Forage (GameScreen.activity).
"""
import copy
import threading
import time

import combat
import rules
import tui
from testcontent import draws, fieldnotes, mainhud, squads
from testcontent.battlehud import POWER
from window import cards as look

# When things happen in a draw, in seconds. The looks are in window/cards.py.
DEAL, BETWEEN = .24, .05                     # the first card, and between two
OPEN = .2                                    # from the last card dealt to the first one opened
QUICK, FAST = .15, .05                       # between two plain cards, and once they press Enter
CHARGE = {"Uncommon": .1, "Rare": .32, "Epic": .62, "Legendary": 1.2}
HOLD = {"Uncommon": .35, "Rare": .55, "Epic": .9, "Legendary": 1.9}      # the show after it, before the next one
END = {"Uncommon": .3, "Rare": .5, "Epic": .8, "Legendary": 2.4}         # ...and before the banners come back
OTHERS = .42                                 # from the first enemy to the others
CALM = .4                                    # from the slam to the cut
SOUND = {"Trash": "move", "Common": "tab", "Uncommon": "coin", "Rare": "heal", "Epic": "quest_step", "Legendary": "quest"}
NEVER = 1e12


class Show:
    """What window/cards.py paints. Times are time.monotonic(); it only reads
    (and says in across how many squares it puts in a row)."""

    def __init__(self):
        self.lock = threading.RLock()
        self.banners, self.at, self.info = [], 0, {}
        self.flashes = {}                    # rarity -> when its pity dot flashed
        self.look, self.across = None, 5     # which square of "Found here" they look at
        self.warn = None                     # low on SP: which answer is picked, 0 = draw anyway
        self.busy, self.since = False, 0     # a draw is running; since when (or since when not)
        self.clear()

    def clear(self):
        with self.lock:
            self.cards, self.land, self.flip, self.charge, self.order = [], [], [], [], []
            self.alarm = self.slide = self.slam = self.slash = self.won = None
            self.beaten = self.done = False      # they won the fight; the draw is over and waits for Clear
            self.gone, self.lost = None, ()      # when Clear was pressed; the cards they never saw
            self.said = []

    def deal(self, cards, now):
        n = len(cards)
        with self.lock:
            self.clear()
            self.land = [now + DEAL + i*BETWEEN + look.LAND for i in range(n)]
            self.flip, self.charge, self.order = [None]*n, [0]*n, list(range(n))
            self.cards = cards

    def now(self):
        """As it is at this moment, for one frame: the game's thread may deal
        or clear while the window's thread paints."""
        with self.lock:
            return copy.copy(self)

    def hit(self, i):
        """When card i lies open."""
        return self.flip[i] + look.FLIP/2 if self.flip[i] else NEVER

    def charging(self, i, now):
        flip, charge = self.flip[i], self.charge[i]
        return max(0, min(1, (now-flip+charge)/charge)) if flip and charge and now < flip else 0


class Explore:
    def __init__(self, gs):
        self.gs, self.g = gs, gs.game
        self.show = Show()
        self.fast = False
        self.pictures = {}
        self.show.banners = [(name, True) for name in draws.banners(self.g.world.here)]
        names = [name for name, _ in self.show.banners]
        last = gs.hud.get("banner", "Any")
        self.show.at = names.index(last) if last in names else 0
        if not self.allowed(names[self.show.at]):
            self.show.at = next((i for i, name in enumerate(names) if self.allowed(name)), 0)
        with gs.scr.lock:
            self.panel = tui.Panel(gs.scr, 0, 0, 1, 1, border=None, layout=lambda c, r: (0, 0, c, r),
                                   on_draw=lambda p: self.draw())
            self.renew()
            self.draw()

    # ---- the picture
    def draw(self):
        if not hasattr(self, "panel"):
            return
        p = self.panel
        with self.gs.scr.lock:
            p.clear_content()
            scene = dict(self.gs.home.scene())
            scene.pop("front", None)
            scene["cards"] = self.show       # (it paints its light into the scenery)
            p.art = [scene, {"kind": "cards", "show": self.show, "scene": scene, "size": (p.w, p.h)}]

    def cells(self, name, foe=False):
        """The picture of a thing, or None: then it gets the pouch."""
        if name not in self.pictures:
            import icons
            if foe:
                found = icons.portrait([name])
            else:
                item = getattr(self.g, "enchanted", {}).get(name, {}).get("base", name)
                found = self.gs._item_cells(item)
            self.pictures[name] = found
        return self.pictures[name]

    def allowed(self, name):
        """Quests can lock Explore, Forage or one kind of forage."""
        gs = self.gs
        if name == "Any":
            return gs.allowed("explore")
        kind = "material" if name == "Materials" else name.lower()
        return gs.allowed("forage") and gs.allowed("forage." + kind)

    def renew(self):
        """The panel on the right, and which banners they can pick."""
        g, show = self.g, self.show
        patch, names = g.world.here, [name for name, _ in show.banners]
        show.banners = [(name, self.allowed(name)) for name in names]
        name = names[show.at]
        g.regrow(patch)                      # (the dots show what is there now)
        minutes, sp, tired = draws.price(g, name)
        clock = f"{minutes//60} h" if minutes % 60 == 0 else f"{minutes} min"
        rows = [("Cards", str(draws.CARDS), None), ("Cost", f"{clock}, {sp} SP", "#e85c50" if tired else None),
                ("Bar", "a third" if name != "Any" else "normal", None)]
        if name != "Any":
            rows.append((name, f"{draws.FOCUS_ODDS}x as likely", None))
        s = draws.state(g)
        if s["luck"]:
            rows.append(("Clover", "luckier", "#5fe15f"))
        if s["sharp"]:
            rows.append(("Whetstone", "next fight", "#5fe15f"))
        if not self.allowed(name):
            rows.append(("Not now", "quest", "#e85c50"))
        elif tired:
            rows.append(("Tired", "commons at most", "#e85c50"))
        found = [(one, self.cells(one["name"], one["foe"]) if one["have"] else None) for one in draws.squares(g)]
        look = show.look
        show.info = {"about": draws.about(g, found[look][0]) if look is not None and look < len(found) else None,
                     "spot": g.spot, "explored": min(1, patch.explored), "percent": f"{rules.exploration_percent(patch.explored)}%",
                     "found": found, "dots": draws.dots(g), "banner": name, "rows": rows,
                     "sp": f"{g.clest.now('SP'):g}/{g.clest.most('SP'):g}", "time": g.clock_text()}

    # ---- time
    def wait(self, until, hurry=None):
        """Let the picture run. Enter calls hurry() once: it returns the new end."""
        while time.monotonic() < until:
            backend = tui.core.backend
            if backend.key_ready():
                key = backend.next_key()
                if key in ("enter", " ") and not self.fast and hurry:
                    self.fast = True
                    until = hurry()
            time.sleep(.005)

    def open(self, group, start):
        """Open these cards one after the other, then give them what is on them."""
        show = self.show
        t = start
        for i in group:
            card = show.cards[i]
            if card.plain or card.kind == "enemy":
                show.charge[i], show.flip[i] = 0, t
                t += FAST if self.fast else QUICK
            elif self.fast and card.rarity != "Legendary":
                show.charge[i], show.flip[i] = 0, t
            else:
                show.charge[i] = CHARGE[card.rarity]
                show.flip[i] = t + show.charge[i]
                t = show.flip[i] + HOLD[card.rarity]
        told = set()

        def hurry():
            """Everything opens now. Only a legendary still takes its time."""
            now = t = time.monotonic()
            for i in group:
                if show.hit(i) > now:
                    if show.cards[i].rarity == "Legendary":
                        if not show.charging(i, now):
                            show.flip[i] = t + show.charge[i]
                    elif show.flip[i] > now:
                        show.charge[i], show.flip[i] = 0, t
                        t += FAST
            return now
        while len(told) < len(group):
            now = time.monotonic()
            loud = None
            for i in group:
                if i not in told and now >= show.hit(i):
                    told.add(i)
                    card = show.cards[i]
                    if card.kind == "enemy":
                        loud = "encounter"
                    elif loud != "encounter" and (loud is None or look.ORDER.index(card.rarity) > look.ORDER.index(loud)):
                        loud = card.rarity
                    if card.rarity in draws.DOTS and card.kind != "enemy":
                        show.flashes[card.rarity] = now
            if loud:
                tui.sfx(SOUND.get(loud, loud))
            self.wait(now + .01, hurry)
        last = max(show.hit(i) for i in group)
        if show.cards[group[-1]].kind != "enemy":
            self.wait(last + .12)
        self.last = last + END.get(show.cards[group[-1]].rarity, .12)
        for i in group:
            for words in draws.take(self.g, show.cards[i]):
                show.said = show.said + [words]
        return last

    # ---- a draw
    def go(self, banner):
        """One whole draw. Returns what the menu behind this has to know."""
        gs, g, show = self.gs, self.g, self.show
        area, free = g.world.area, g.bag.free_slots
        mapped = fieldnotes.progress(area)[0]
        self.fast, self.last = False, 0
        show.since, show.busy = time.monotonic(), True
        show.said = []
        dealt = draws.draw(g, banner)
        for card in dealt.cards:
            card.cells = self.cells(card.item, card.kind == "enemy") if card.kind != "info" else None
        show.info = dict(show.info, sp=f"{g.clest.now('SP'):g}/{g.clest.most('SP'):g}")
        show.deal(dealt.cards, time.monotonic())
        for t in show.land:
            self.wait(t, lambda: time.monotonic())
            tui.sfx("type")
        start = max(time.monotonic(), show.land[-1] + (0 if self.fast else OPEN))
        kinds = [card.kind for card in dealt.cards]
        lost = False
        if "enemy" in kinds:
            first = kinds.index("enemy")
            self.open(list(range(first+1)), start)
            outcome = self.fight(first)
            if outcome == "lose":
                return "lose"
            rest = [i for i in sorted(range(len(kinds)), key=lambda i: show.order[i]) if not show.flip[i]]
            if outcome != "win":                 # they ran: what still lay face down is lost
                lost = bool(rest)
                show.lost = tuple(rest)
                if lost:
                    show.said = show.said + [("The other cards are lost", "Trash")]
            elif rest:
                self.open(rest, time.monotonic() + .35)
        else:
            self.open(list(range(len(kinds))), start)
        star = draws.finish(g, dealt)
        self.wait(self.last)                     # (let a rare one shine)
        self.renew()
        self.draw()                              # (the light may have changed)
        show.done = True
        show.since, show.busy = time.monotonic(), False
        gs.autosave()
        if star:
            tui.toast(gs.scr, f"{combat.enemy_label(star)} lives here.", title="Pine", border_color="yellow")
        if mapped < 100 and fieldnotes.progress(area)[0] == 100:
            tui.toast(gs.scr, f"Every patch in {area.name} mapped.", title="Clest")
        elif free and not g.bag.free_slots:
            tui.toast(gs.scr, "No more room for new stacks.", title="Pine")
        if any(q.current and not (q.paused and q.paused(g)) and q.current.check(g) for q in g.quests.active()):
            return "quest"                       # (what it says comes with the main menu)

    def fight(self, first):
        """Card `first` is an enemy: open the others, bring them together, fight."""
        gs, g, show = self.gs, self.g, self.show
        show.alarm = show.hit(first)
        foes = [i for i, card in enumerate(show.cards) if card.kind == "enemy"]
        skip = lambda: time.monotonic()
        if len(foes) > 1:
            self.wait(show.alarm + OTHERS, skip)
            for i in foes[1:]:
                show.flip[i] = time.monotonic()
                self.wait(show.hit(i))
                tui.sfx("encounter")
                self.wait(show.flip[i] + QUICK)
            self.wait(time.monotonic() + .2, skip)
            others = [i for i in range(first+1, len(show.cards)) if i not in foes]
            for slot, i in enumerate(list(range(first)) + foes + others):
                show.order[i] = slot
            show.slide = time.monotonic()
            self.wait(show.slide + look.SLIDE)
            tui.sfx("hit")
            self.wait(show.slide + look.SLIDE + .4, skip)
        else:
            self.wait(show.alarm + .45, skip)
        show.slam = time.monotonic() + look.HEAVE        # they rear up and come down
        self.wait(show.slam)
        tui.sfx("slam")
        self.wait(show.slam + look.HOLD + CALM)
        show.slash = time.monotonic()
        tui.sfx("hit")
        self.wait(show.slash + look.SLASH)
        patch, names = g.world.here, [show.cards[i].item for i in foes]
        for name in names:
            patch.known_enemies.add(name)
            g.met.add(name)
            if name not in g.world.area.known_enemies:
                g.world.area.known_enemies.append(name)
            g.event("encounter", enemy=name)
        outcome, drops = squads.fight_dealt(gs, [(show.cards[i].item, show.cards[i].level) for i in foes])
        self.fast = False
        if outcome == "lose":
            return outcome
        show.slam = show.slash = None
        show.beaten, show.won = outcome == "win", time.monotonic()
        with gs.scr.lock:
            self.renew()
            self.draw()
            gs.scr.render()
        tui.core.backend.flush_keys()
        if outcome == "win":
            import game
            for item, n in drops.items():
                words = f"+{n} copper" if item not in game.ITEMS else f"+{n} {item}"
                show.said = show.said + [(words, game.ITEMS[item][1] if item in game.ITEMS else "Common")]
        return outcome

    # ---- the keys
    def clear(self):
        """The table is cleared: now the next banner can be picked."""
        show = self.show
        show.gone = show.since = time.monotonic()
        show.done = False
        tui.sfx("back")
        time.sleep(look.SWEEP)                   # (keys pressed meanwhile still count)
        show.clear()

    def look(self, k):
        """The keys while they look through "Found here", which lies to the
        right of the last banner. Nothing wraps. True: it was for this."""
        show, count = self.show, len(self.show.info["found"])
        left, right = k in ("left", "a"), k in ("right", "d", "tab")
        at, across = show.look, show.across
        if at is None:
            if not right or not count or show.warn is not None or not (show.done or show.at == len(show.banners)-1):
                return False
            at = 0
        elif k in ("esc", "q", "backspace", "enter", " ") or left and at % across == 0:
            show.look = None
            tui.sfx("move" if left else "back")
            return True
        elif left:
            at -= 1
        elif right and at % across < across-1 and at < count-1:
            at += 1
        elif k in ("up", "w") and at >= across:
            at -= across
        elif k in ("down", "s") and at//across < (count-1)//across:
            at = min(count-1, at + across)
        if at != show.look:
            tui.sfx("move")
        show.look = at
        return True

    def run(self):
        import game
        gs, show = self.gs, self.show
        result = None
        try:
            while True:
                with gs.scr.lock:
                    self.renew()
                    gs.scr.render()
                key = tui.read_key()
                k = key.lower() if len(key) == 1 else key
                if self.look(k):
                    continue
                if show.done and k in ("enter", " "):
                    self.clear()
                    if result:                       # (a quest has something to say)
                        return game.REBUILD
                elif show.done and k not in ("esc", "q", "backspace"):
                    continue
                elif show.warn is not None:
                    if k in ("left", "a", "right", "d", "tab"):
                        at = 0 if k in ("left", "a") else 1
                        if at != show.warn:
                            tui.sfx("move")
                        show.warn = at
                    elif k in ("enter", " ", "esc", "q", "backspace"):
                        go, show.warn = k in ("enter", " ") and show.warn == 0, None
                        tui.sfx("select" if go else "back")
                        if go:
                            result = self.go(show.banners[show.at][0])
                            if result == "lose":
                                return game.REBUILD
                            tui.core.backend.flush_keys()
                elif k in ("left", "a", "right", "d", "tab"):
                    at = max(0, min(len(show.banners)-1, show.at + (-1 if k in ("left", "a") else 1)))
                    if at == show.at:
                        continue
                    show.at = at
                    gs.hud["banner"] = show.banners[show.at][0]
                    tui.sfx("move")
                elif k in ("enter", " "):
                    name, on = show.banners[show.at]
                    if not on:
                        tui.sfx("error")
                        continue
                    if draws.price(self.g, name)[2]:
                        show.warn = 0
                        tui.sfx("error")
                        continue
                    tui.sfx("select")
                    result = self.go(name)
                    if result == "lose":
                        return game.REBUILD
                    tui.core.backend.flush_keys()
                elif k in ("esc", "q", "backspace"):
                    tui.sfx("back")
                    return game.REBUILD
        finally:
            with gs.scr.lock:
                self.panel.close()


def run(gs):
    return Explore(gs).run()
