"""Cutscenes: a conversation acted out on a stage, in the window (window/cutscene.py).

SCENES says which talks have one. In the terminal, and
once it has been seen, a talk is the usual conversation. Enter finishes a line,
then goes on, and never waits for the acting; holding Esc skips it all."""

import time
from collections import defaultdict
from types import SimpleNamespace

import tui
import voices
from tui.censor import clean
from tui.talk import AUTO_DELAY, _cut_off, _typed, timeline

SPEED = 45                                   # characters per second, as in every talk
BAR = 5                                      # rows of black above the stage, and below it
# quest -> {which talk: (its acting in window/cutscene.py's ACTS, its name in the list, time of day there)};
# talk 0 is said as the quest starts, talk n once its nth step is done.
# (n, how): what is said there depends on the game, or the talk has more than one
# way to go; Anyone below knows them.
# "a word": said in the middle of a step; its lines are in quests/story.py or mire_lines.py, under that name
SCENES = {
    "opening": {0: ("boar", "The boar has it", "dusk"), 1: ("wood", "Damp wood", "dusk"),
                2: ("camp", "Built in the wind", "night"),
                4: ("bulbs", "Dirt and regret", "night"), 5: ("burnt", "A burnt bulb", "night"),
                6: ("dinner", "Told you", "night")},
    "bet": {0: ("cakeish", "Cake-ish", "dawn"), 1: ("rivals", "Those are the odds", "day"),
            (2, "well"): ("draw", "It's a draw", "afternoon"), (2, "barely"): ("barely", "It's a draw. Barely", "afternoon"),
            3: ("caramel", "Almost like caramel", "dusk"), 4: ("half", "Half", "dusk")},
    "silver_debt": {(0, "poor"): ("no money", "Still?!", "dusk"), (1, "poor"): ("rent", "We borrow", "day"),
                    2: ("a loan", "A soft heart", "day"), 3: ("consume", "Consume. Not eat", "day"), 4: ("grown", "Brutality", "day"),
                    5: ("a new move", "Just one", "day"), (6, "poor"): ("thanks", "EVERYTHING, Pine", "day")},
    "silver_worth": {0: ("owed", "Not our rent", "day"), 1: ("no pearls", "Yet", "day"),
                     "PEARL_TRADE": ("back already", "All of it", "day"), 2: ("square", "Exactly as broke", "day")},
    "honest_living": {0: ("a plan", "Pleasantly surprised", "day"), 1: ("the board", "The star beside its name", "day"),
                      2: ("due a spell", "Later", "day"), 3: ("is that", "Is that--", "day"), 4: ("anyone home", "No tracks, no ashes", "day"),
                      5: ("not a rock", "Something that isn't a rock", "afternoon"), 6: ("ward", "Hard to hurt", "dusk"),
                      7: ("a second", "Ask me again in a second", "dawn"), 8: ("high five", "High five", "day"),
                      9: ("all the bread", "Three silver", "afternoon")},
    "east_road": {0: ("one loaf", "Rich for one loaf", "dusk"), 1: ("the toll", "Six silver a head", "day"),
                  2: ("good boots", "My good ones", "day")},
    "looming": {1: ("turn back", "Trees that eat the light", "day"),
                2: ("sticky", "That should do it", "afternoon"), 3: ("a torch", "Neat. Mildly", "night"), 4: ("fifty", "Not yet", "dawn")},
    "strangers": {0: ("smoke", "Cookfires. Probably", "dawn"), 1: ("fernhold", "Mind the soot", "day"), 2: ("the cart", "Fresh enough that--", "day"),
                  3: ("first hit", "On ME", "day"), 4: ("free fire", "Still not rich", "dusk")},
    "steel": {0: ("a knife", "Fed", "dusk"), "STEEL_LOTUS": ("an open slot", "YOU walked ME", "night"),
              "STEEL_NO_MATERIAL": ("nothing", "Don't sit down", "night"), 2: ("okay", "Don't you dare", "night")},
    "mire": {"REST": ("day off", "Hoping you'd stay", "dusk"), 1: ("one blanket", "In a bit", "day"), 2: ("no request", "Over a boot", "day"),
             3: ("small feet", "Big ones, I stopped for", "afternoon"), 4: ("left boot", "He's not stopping anymore", "dusk"), 5: ("ori", "Ori?", "dusk"),
             "LOST": ("his little face", "His little face", "night"), "LOSS_0": ("again", "Again", "night"), "LOSS_1": ("didn't ask", "Didn't ask", "night"),
             "LOSS_2": ("a moment", "Give me a moment", "night"), "LOSS_3": ("almost", "I KNOW", "night"), "LOSS_4": ("sit", "Neither am I", "night"),
             "LOSS_5": ("her hand", "That's why I'm fixing it", "night"), "STAKE": ("a stake", "Give me that", "night"),
             6: ("his coat", "Get the boot", "night"), 7: ("at the gate", "Did you tell him?", "dawn"), 8: ("the long road", "Can we go sit?", "dusk")},
}


class Anyone:
    """Stands in for a game: what a talk may ask it for. how: how the bet went."""
    BET_GOAL = 8
    copper = 5
    clest = SimpleNamespace(active_skills=())
    mods = SimpleNamespace(apply=lambda name, value, about=None: value)
    pond = "Lush Expanse", 3, 3
    village, cart_spot = ("Looming Forest", 3, 3), ("Looming Forest", 4, 3)
    FOUND = (((5, 1), "Rock Sprite"), ((1, 5), "Muddle Sprite"), ((5, 4), "Glowing Moss"), ((3, 1), "Grass Sprite"), ((2, 3), "Wood"),
             ((4, 3), "Flower Sprite"), ((3, 4), "Muddle Sprite"), ((3, 3), "Pond Pearl"))

    def __init__(self, weapon, how="well"):
        self.starting_weapon = weapon
        self.quests = defaultdict(lambda: SimpleNamespace(convo=tui.Conversation([])))
        self.found = self.FOUND if how == "well" else self.FOUND[4:7]
        self.world = {"Lush Expanse": SimpleNamespace(grid=[[SimpleNamespace(explores=1) for _ in self.found]])}

    def features(self):
        return self.found

    def village_spot(self, area):
        return self.village


def talk(quest, n, weapon="Dual Blades"):
    """The lines of a quest's nth talk, with the weapon Clest has if there is no game yet."""
    if isinstance(n, str):
        from quests import mire_lines, story
        return tui.Conversation(getattr(story if hasattr(story, n) else mire_lines, n)).lines
    step, how = n if isinstance(n, tuple) else (n, None)
    if step == 0:
        if how:                              # (the quest says it as it starts)
            quest.on_start(game := Anyone(weapon, how))
            return game.quests[quest.id].convo.lines
        return quest.convo.lines[:]
    lines = quest.steps[step-1].lines
    game = Anyone(weapon, how) if how else quest.game or Anyone(weapon)
    return tui.Conversation(lines(game) if callable(lines) else lines).lines


def same(said, lines, how):
    """Whether that is what was said. A talk that can go more than one way tells
    about the game too: there it goes by who says something, and when, and by a
    third of the words."""
    said = said[:len(lines)]
    if not lines or not how:
        return bool(lines) and [text for _, text in said] == [text for _, text in lines]
    return [who for who, _ in said] == [who for who, _ in lines] and \
        3*sum(a == b for a, b in zip(said, lines)) >= len(lines)


def staged(quest):
    """The cutscenes that act out what is new in this quest's talk:
    [(acting, lines, time of day)]. Empty: show the usual conversation."""
    if quest.id not in SCENES or not hasattr(tui.core.backend, "skippable"):
        return []
    new = quest.convo.lines[quest.convo.heard:]
    if not new:
        return []
    if quest.convo.heard == 0 and quest.step == 0:
        scene, _, look = next(iter(SCENES[quest.id].values()))
        return [(scene, new, look)]
    out = []
    for n, (scene, _, look) in SCENES[quest.id].items():
        step = n[0] if isinstance(n, tuple) else n
        lines = talk(quest, n) if isinstance(n, str) or step and step <= quest.step else []
        if same(new, lines, step != n):
            out.append((scene, new[:len(lines)], look))
            new = new[len(lines):]
    return out if not new else []


class Play:
    """What the stage needs to know, read there on every frame."""

    def __init__(self, lines, weapon, scene="boar", look="dusk", patch=None):
        self.weapon, self.scene, self.look = weapon, scene, look
        self.patch = patch                   # the kind of patch they are on, in a game
        self.speakers = [speaker for speaker, _ in lines]
        self.timed = []                      # line -> [second at which each letter is there], its text
        for speaker, raw in lines:
            chars, waits, fast = _typed(raw)
            times, at = timeline(waits, fast, SPEED)
            self.timed.append((speaker.name and speaker.name.lower(), chars, times, at))
        self.said = []                       # here every word starts and ends (voices.Word), for those who can
        for name, chars, times, at in self.timed:
            plan = voices.plan_words if name and voices.words_of(name) else voices.plan
            self.said.append(plan(chars, times, at) if name else [])
        self.line, self.began, self.done = 0, time.monotonic(), False
        self.voice = None                    # the line being said out loud; None: it only types

    def start(self, line):
        self.began, self.done = time.monotonic(), False
        self.line = line

    def when(self, words):
        """The second at which the typing reaches these words."""
        _, chars, times, _ = self.timed[self.line]
        return times[max(0, chars.find(clean(words)))]

    def shown(self, now):
        """How many letters are there."""
        _, chars, times, _ = self.timed[self.line]
        return len(chars) if self.done else sum(at <= now-self.began for at in times)

    def mouth(self, now):
        """Who has their mouth open right now, or None."""
        talks = not self.done and voices.talking(self.said[self.line], now-self.began)
        return self.timed[self.line][0] if talks else None

    def talking(self, now):
        """Who is in the middle of their line, or None."""
        name, _, _, over = self.timed[self.line]
        return name if not self.done and now-self.began < over else None

    def speak(self):
        name, chars, times, at = self.timed[self.line]
        self.voice = voices.speak(name, chars, times, at, self.said[self.line])


class Cutscene(tui.Panel):
    """The stage, between two black bars. It draws the words too, over whoever
    says them, or in the lower bar (window/cutscene.py, Words)."""

    def __init__(self, scr, convo, faces, *how):
        self.convo, self.play = convo, Play(convo.lines, *how)
        self.count = 0
        from window.planned import BEATS
        self.beats = BEATS.get(self.play.scene, {})
        cols, rows = scr.size()
        super().__init__(scr, 0, 0, cols, rows, border=None, layout=lambda cols, rows: (0, 0, cols, rows))
        self.faces, self.glass = faces, 0
        self.stage()
        voices.prepare({s.name for s, _ in convo.lines if s.name}, words=True)
        self.play.start(0)
        self.play.speak()
        self.add_ticker(self.tick)

    def stage(self):
        self.art = [{"kind": "stage", "rows": self.screen.size()[1] - 2*BAR, "top": BAR, "faces": self.faces, "live": self.play}]

    def resize(self, *size):
        super().resize(*size)
        self.stage()

    # ---- the typing
    def tick(self, now):
        play = self.play
        n = play.shown(now)
        if n == self.count:
            beat = self.beats.get(play.line)     # (nobody says anything: it goes on by itself)
            if beat is not None and now >= play.began + beat and play.line+1 < len(play.timed):
                self.start(play.line+1)
                return True
            if n == len(play.timed[play.line][1]) and _cut_off(self.convo.lines[play.line][1]) \
                    and now >= play.began + play.timed[play.line][3] + AUTO_DELAY:
                self.start(play.line+1)
                return True
            return False
        if n > self.count and n % 2 and play.voice is None and not play.timed[play.line][1][n-1].isspace():
            tui.sfx("talk")
        self.count = n
        return True

    def start(self, line):
        self.play.start(line)
        self.play.speak()
        self.count = 0
        tui.sfx("move")

    # ---- keys
    def run(self):
        backend = tui.core.backend
        backend.skippable = True
        try:
            with self.screen.lock:
                self.screen.render()
            while True:
                key = tui.read_key()
                with self.screen.lock:
                    if key == "skip":
                        break
                    if key in ("enter", " "):
                        play, now = self.play, time.monotonic()
                        if play.shown(now) < len(play.timed[play.line][1]):
                            play.done = True
                            voices.hush()
                        elif play.line+1 < len(self.convo.lines):
                            self.start(play.line+1)
                        else:
                            break
                    self.screen.render()
        finally:
            backend.skippable = False
            voices.hush()
        self.convo.seen = True
        tui.sfx("back")
        tui.core.new_place()
        with self.screen.lock:
            self.close()


def weapon():
    """The one Clest has in the main menu's cutscenes: picked there, and
    remembered. (In a game she has her own.)"""
    import saving
    import story
    from items.weapons import RENAMED
    picked = saving.load_demo().get("cutscene_weapon")
    picked = RENAMED.get(picked, picked)
    return picked if picked in story.WEAPON_TEXT else "Dual Blades"


def chapters(q):
    """What the gallery has under a quest's title: [(label, [its talks])]."""
    scenes = SCENES[q.id]
    first = {n[0] if isinstance(n, tuple) else n: n for n in reversed(scenes)}
    once = [n for n in scenes if n in first.values()]     # (of a talk that can go two ways, the first)
    return [("Play all", once)]*(len(scenes) > 1) + [(name, [n]) for n, (_, name, _) in scenes.items()]


class Gallery(tui.Menu):
    """The quests' titles. Enter on one opens it, with its cutscenes below, and
    closes the one that was open; Enter on the open one closes it."""

    def __init__(self, scr, quests, opened=None, row=0):
        self.quests, self.opened, self.picked = quests, opened, None
        self.tallest = len(quests) + max(len(chapters(q)) for q in quests)
        super().__init__(scr, 0, 0, 0, 0, self.rows(), title="Cutscenes", border_color="yellow",
                         escape_returns=-1, layout=self.place)
        self.index = row
        self.reveal()

    def rows(self):
        rows = []
        for q in self.quests:
            rows.append(tui.Option(f"{'▼' if q is self.opened else '►'} {q.title}", lambda q=q: self.toggle(q)))
            if q is self.opened:
                rows += [tui.Option("    " + label, lambda talks=talks: self.pick(talks)) for label, talks in chapters(q)]
        return rows

    def place(self, cols, rows):
        """The top stays where it is, whichever quest is open."""
        w, tallest = min(cols, 38), min(rows, self.tallest+2)
        return (cols-w)//2, (rows-tallest)//2, w, min(tallest, len(self.options)+2)

    def toggle(self, q):
        self.opened = None if q is self.opened else q
        self.options, self.index = self.rows(), self.quests.index(q)
        self.resize(*self.place(*self.screen.size()))
        self.reveal()

    def reveal(self):
        """Scroll so far that all of the open quest is there, if it fits."""
        if self.opened:
            title = self.quests.index(self.opened)
            self.top = max(self.top, min(title, title + 1 + len(chapters(self.opened)) - self.ih))

    def pick(self, talks):
        self.picked = talks
        return -1


def gallery(scr):
    """The main menu's list of all cutscenes, by quest, in the order the
    quests come. Watching one here changes no save."""
    import story
    quests = sorted((q for q in story.QUESTS if q.id in SCENES), key=lambda q: list(SCENES).index(q.id))
    opened, row = None, 0
    while True:
        menu = Gallery(scr, quests, opened, row)
        menu.run()
        if not menu.picked:
            return
        opened, row = menu.opened, menu.index
        for n in menu.picked:
            scene, _, look = SCENES[opened.id][n]
            tui.core.new_place()
            hers = weapon()
            run(scr, story.with_weapon(talk(opened, n, hers), hers), hers, scene, look)


def run(scr, lines, weapon, scene, look, patch=None):
    """Her weapon, the acting (window/cutscene.py, ACTS), the time of day, the patch they are on."""
    import icons
    from window.cutscene import ACTS
    faces = {name: icons.portrait(name, False) for name in ACTS[scene].cast}
    Cutscene(scr, tui.Conversation(list(lines)), faces, weapon, scene, look, patch).run()
