"""Quest editor: make quests, plan their scenes and play them. Run python quest_editor.py

A tool for making the game, not a part of playing it. It opens a window of its
own and is used with the mouse. What it saves goes to quests/quest_edits.json,
after every change; the game adds it to its own quests the next time it starts
(quests/made.py). A scene is drawn by the game's own stage (window/cutscene.py),
so what plays here is what the game shows.
"""
import copy
import json
import os
import re
import sys
import time

try:
    import pygame
except ImportError:
    sys.exit("The quest editor needs pygame. Install it once with:\n\n"
             f"    \"{sys.executable}\" -m pip install pygame\n")

HERE = os.path.dirname(os.path.abspath(__file__))
HERE = {"meadow": "current patch", "camp": "current camp"}      # places that look like wherever the player is
LOOKS = ("dawn", "day", "afternoon", "dusk", "night")
COLORS = ("green", "red", "blue", "magenta", "yellow", "cyan", "white")
PEOPLE = ((242, 200, 75), (104, 200, 224), (236, 124, 104), (206, 134, 226), (134, 212, 122), (240, 160, 96), (150, 168, 250), (226, 226, 226))
FPS = 60


# ================================================================ what is being made
class Book:
    """The quests and scenes, saved after every change, with undo."""

    def __init__(self, path=None):
        from quests import made
        self.made, self.path = made, path or made.PATH
        self.data = made.read(self.path)
        self.locked = made.problem           # (a file that can't be read is never written over)
        self.now = json.dumps(self.data)
        self.undone, self.redo = [], []
        self.saved_at = None

    def changed(self):
        """Called once nothing is being dragged. Saves, and remembers how it was."""
        new = json.dumps(self.data)
        if new == self.now:
            return False
        self.undone.append(self.now)
        del self.undone[:-200]
        self.redo.clear()
        self.now = new
        self.save()
        return True

    def save(self):
        if not self.locked:
            try:
                self.made.write(self.data, self.path)
                self.saved_at, self.problem = time.time(), ""
            except OSError as e:
                self.problem = f"Couldn't save: {e}"

    problem = ""

    def back(self, forward=False):
        """Undo, or redo."""
        a, b = (self.redo, self.undone) if forward else (self.undone, self.redo)
        if not a:
            return False
        b.append(self.now)
        self.now = a.pop()
        self.data = json.loads(self.now)
        self.save()
        return True

    # ---- new ones
    def fresh(self, taken, start):
        n = 1
        while f"{start}{n}" in taken:
            n += 1
        return f"{start}{n}"

    def scene(self, name="New scene", like=None):
        id = self.fresh(self.data["scenes"], "s")
        self.data["scenes"][id] = like or {
            "name": name, "place": "meadow", "look": "day", "patch": None,
            "cast": [{"who": "Pine", "x": -11, "left": False}, {"who": "Clest", "x": 11, "left": True}],
            "things": [], "lines": [line("Pine")]}
        return id

    def quest(self):
        ids = {q["id"] for q in self.data["quests"]}
        q = {"id": self.fresh(ids, "made_"), "title": "", "desc": "", "kind": "side", "after": None, "area": None, "city": None, "place": None,
             "giver": None, "hint": "", "scene": None, "steps": []}
        self.data["quests"].append(q)
        return q

    def uses(self, id):
        """Titles of the quests a scene is in."""
        return [q["title"] or "(no title)" for q in self.data["quests"] if id in (q.get("scene"), *(s.get("scene") for s in q["steps"]))]


def line(who=None, text=""):
    return {"who": who, "text": text, "place": None, "stand": {}, "roll": False, "looks": {}, "do": []}


# ================================================================ what the game has
class World:
    """Names to pick from, as the game knows them."""

    def __init__(self):
        import city
        import combat
        import cutscenes
        import game
        import icons
        import story
        from quests import made
        from testcontent.world import city_spec
        from window import arena, planned, stage
        self.game, self.icons, self.story, self.cutscenes, self.planned, self.stage = game, icons, story, cutscenes, planned, stage
        self.made = made
        self.tables = {"item": game.ITEMS, "enemy": combat.ENEMIES, "area": game.RULES, "city": game.CITIES, "cook": game.RECIPES, "craft": game.CRAFT_RECIPES}
        self.items = sorted(game.ITEMS)
        self.enemies = sorted(combat.ENEMIES)
        self.areas = [a for a, rule in game.RULES.items() if not rule.civilized]
        self.kinds = {a: sorted({**game.RULES[a].patches, **game.RULES[a].requires}) for a in game.RULES}
        self.patches = list(arena.ARENAS)
        self.cities = list(game.CITIES)
        self.places = {}
        for name in self.cities:
            spec = city_spec(name) or {}
            keys = {k for keys in spec.get("layout", {}).values() for k in keys}
            self.places[name] = [(k, city.PLACES[k]["name"]) for k in city.PLACES if k in keys and k != "gate"]
        self.place_names = {k: p["name"] for k, p in city.PLACES.items()}
        self.known = made.speakers()
        self.art = sorted(f[:-4] for f in os.listdir(icons.PORTRAIT_DIR) if f.endswith(".png"))
        self.quests = [(q.id, q.title) for q in story.QUESTS if q.id not in made.built]
        ids, at = {q.id: q for q in story.QUESTS}, "opening"
        self.main = []
        while at in ids and at not in self.main:
            self.main.append(at)
            at = ids[at].next
        self.main = [id for id in self.main if id not in made.built]
        self._stars = None

    @property
    def stars(self):
        """miniboss -> its area, from a world made for this."""
        if self._stars is None:
            world = self.game.Game(1).world
            self._stars = {p.star: a.name for a in world.areas.values() for row in a.grid for p in row if p and p.star}
        return self._stars

    def picture(self, path):
        """A pixel picture as it is in its file, or None."""
        try:
            s = pygame.image.load(path)
            box = s.get_bounding_rect()
            return s.subsurface(box if box.w else s.get_rect())
        except (OSError, pygame.error):
            return None

    def face(self, name):
        for path in self.icons.portrait_paths(name):
            if os.path.exists(path):
                return self.picture(path)
        return None

    def show_people(self, people):
        """Pictures of made people, from now on."""
        for name, how in people.items():
            if how.get("art") and self.icons.PEOPLE_ART.get(name) != how["art"]:
                self.icons.PEOPLE_ART[name] = how["art"]
                self.icons._portraits.clear()
        self.planned.faces(people)


# ================================================================ the stage, in a part of the window
class Nothing:
    """Doesn't draw the words, or doesn't hear."""

    def draw(self, *a):
        pass

    def listen(self, *a):
        pass


class Theatre:
    """Shows one moment of an act. Playing, it is drawn as in the game: they walk by themselves."""

    BARS = 3                                 # rows of black below the stage, for those who aren't to be seen

    def __init__(self, desk, small=False):
        self.desk, self.small, self.cw = desk, small, None
        self.play = None

    def fit(self, area, bars):
        from window.art import Painter
        from window.text import Grid
        cw = max(2, area.w//(120 if self.small else 128))
        if cw != self.cw:
            self.cw, self.painter = cw, Painter(Grid(cw))
            self.painter.open()
            if self.small:
                self.painter.stages.words = Nothing()
        ch = 2*cw
        self.rows = max(4, area.h//ch - 2*bars if bars else (area.h - (0 if self.small else self.BARS*ch))//ch)
        self.area, self.top = pygame.Rect(area), bars

    def measure(self):
        """(an art pixel, x of the middle, y of the ground)"""
        px, _, h = self.painter.stages.measure({"rows": self.rows}, (self.area.w//self.cw, 0))
        from window.cutscene import FEET
        return px, self.area.centerx, self.area.y + self.top*2*self.cw + (h-FEET)*px

    def draw(self, area, play, now, dt, faces, at=None, place=None, bars=0):
        """at: {who: x} puts everybody there, silently; else they go on from where they are."""
        self.fit(area, bars)
        stages = self.painter.stages
        if play is not stages.play:
            stages.begin(play)
        if at is not None:
            stages.set, stages.leaving, stages.shut = place, None, 0.
            stages.at, stages.speed, dt = {who.lower(): x for who, x in at.items()}, 0., 0.
            ear, stages.ear = stages.ear, Nothing()
        item = {"kind": "stage", "rows": self.rows, "top": self.top, "faces": faces, "live": play}
        clip = self.desk.display.get_clip()
        self.desk.display.set_clip(self.area.clip(clip))
        try:
            stages.draw(self.desk.display, self.area, item, now, dt)
        finally:
            self.desk.display.set_clip(clip)
            if at is not None:
                stages.ear = ear


class Show:
    """A scene, ready to be played: rebuilt whenever the scene changes."""

    def __init__(self, world, scene, id, people, weapon):
        from window import spoken
        from window.cutscene import ACTS
        self.scene, self.world = scene, world
        self.key = world.made.key(id)
        ACTS[self.key] = world.planned.act(scene)
        spoken.WORDS[self.key] = world.planned.looks(scene)
        self.states = world.planned.states(scene)
        self.lines = __import__("tui").Conversation(world.made.said(scene, people)).lines
        self.play = world.cutscenes.Play(self.lines, weapon, self.key, scene["look"])
        self.faces = {who: world.icons.portrait(who, False) for who in ACTS[self.key].cast}

    def moment(self, n, t):
        self.play.line, self.play.began, self.play.done = n, 0., False
        return self.world.planned.where(self.scene, n, t, self.states)

    def place(self, n):
        return self.states[n].place


class Watched:
    """One of the game's own cutscenes, to look at."""

    def __init__(self, world, quest, talk, weapon):
        from window.cutscene import ACTS
        cs = world.cutscenes
        self.key, self.name, look = cs.SCENES[quest.id][talk]
        self.lines = world.story.with_weapon(cs.talk(quest, talk, weapon), weapon)
        self.play = cs.Play(self.lines, weapon, self.key, look)
        self.faces = {who: world.icons.portrait(who, False) for who in ACTS[self.key].cast}
        self.look = look

    def long(self, n):
        return self.play.timed[n][3] + 1.6


# ================================================================ the window
class Editor:
    def __init__(self, display, path=None):
        from window.desk import Desk
        self.desk = Desk(display)
        self.book, self.world = Book(path), World()
        self.theatre, self.big, self.thumbs = Theatre(self.desk), Theatre(self.desk), Theatre(self.desk, small=True)
        self.view = "quests"
        self.quest = self.book.data["quests"][0]["id"] if self.book.data["quests"] else None
        self.scene = next(iter(self.book.data["scenes"]), None)
        self.from_quest = None
        self.line, self.t = 0, 0.
        self.chosen = None                   # ("person", name), ("do", n) or ("thing", n); None: the line itself
        self.playing = self.full = False
        self.queue = []                      # scenes that play after this one
        self.watch = None                    # one of the game's own scenes
        self.plan, self.board = True, False
        self.shows, self.small = {}, {}
        self.began = 0.
        self.typed = 0
        self.closed = False
        self.asked = None                    # what is about to be deleted
        self.said = ""
        self.opened = set()
        self.world.show_people(self.book.data["people"])

    # ---- short ways
    @property
    def data(self):
        return self.book.data

    @property
    def s(self):
        return self.data["scenes"].get(self.scene)

    @property
    def q(self):
        return next((q for q in self.data["quests"] if q["id"] == self.quest), None)

    def show(self):
        weapon = self.world.cutscenes.weapon()
        sign = json.dumps([self.s, self.data["people"]]), weapon
        old = self.shows.get(self.scene)
        if not old or old[0] != sign:
            was = old[1].play if old else None
            new = Show(self.world, self.s, self.scene, self.data["people"], weapon)
            self.shows[self.scene] = old = sign, new
            if was and self.playing:
                self.stop()
        return old[1]

    def color(self, who):
        names = [c["who"] for c in self.s["cast"]]
        fixed = {"Clest": 0, "Pine": 1, "Kroy": 2, "Mia": 3}
        if who in fixed:
            return PEOPLE[fixed[who]]
        rest = [n for n in names if n not in fixed]
        return PEOPLE[4 + rest.index(who) % 4] if who in rest else (150, 146, 142)

    def everybody(self):
        """To pick from: [(name, words, color, picture)]"""
        from window.desk import FAINT, GOLD
        names = ["Clest", "Pine", *self.data["people"], *sorted(n for n in self.world.known if n not in ("Clest", "Pine") and n not in self.data["people"])]
        out = [(None, "+ Somebody new", GOLD, None)]
        for name in names:
            face = self.world.face(name)
            out.append((name, name if face else f"{name} (no picture)", None if face else FAINT, face))
        return out + [(name, name, FAINT, lambda name=name: self.world.face(name)) for name in self.world.enemies if name not in names]

    def somebody(self, rect, done):
        """Pick a person, or make one: name first, then a picture."""
        def picked(name):
            if name is not None:
                return done(name)
            self.desk.pick(rect, [], named, "What is their name? Type it, then Enter", free=True)

        def named(name):
            name = re.sub(r"\s+", " ", name).strip()[:24]
            if not name:
                return
            if name in self.world.known or name in self.data["people"] or name in self.world.enemies:
                return done(name)

            def drawn(art):
                n = len(self.data["people"])
                self.data["people"][name] = {"art": art, "color": COLORS[n % len(COLORS)]}
                self.world.show_people(self.data["people"])
                done(name)
            self.pictures(rect, drawn, f"A picture for {name}")
        self.desk.pick(rect, self.everybody(), picked, "Who?")

    def pictures(self, rect, done, title="A picture"):
        folder = self.world.icons.PORTRAIT_DIR
        self.desk.pick(rect, [(None, "None: only heard", None, None)] + [(a, a, None, self.world.picture(os.path.join(folder, a+".png"))) for a in self.world.art], done, title)

    # ================================================================ a frame
    def frame(self, events, now, dt):
        d = self.desk
        for e in events:
            if e.type == pygame.QUIT:
                self.closed = True
            elif e.type == pygame.VIDEORESIZE:
                d.fit(pygame.display.get_surface())
        d.begin(events)
        d.display.set_clip(None)
        d.display.fill((12, 12, 12))
        if self.full:
            self.full_size(now, dt)
        else:
            self.top()
            area = pygame.Rect(0, round(d.r*1.6), d.display.get_width(), d.display.get_height() - round(d.r*2.7))
            if self.view == "quests":
                self.quests(area)
            elif self.watch:
                self.watching(area, now, dt)
            elif self.s:
                self.scenes(area, now, dt)
            else:
                self.no_scene(area)
            d.display.set_clip(None)
            self.foot()
            self.shortcuts()
        d.end()
        if not d.down and not d.popup:
            self.book.changed()
            self.world.show_people(self.data["people"])

    def top(self):
        d = self.desk
        u, r, w = d.u, d.r, d.display.get_width()
        d.pane((0, 0, w, round(r*1.4)))
        y = r//5
        if d.button((u, y, 11*u, r), "Quests", self.view == "quests"):
            self.go("quests")
        if d.button((13*u, y, 11*u, r), "Scenes", self.view == "scenes"):
            self.go("scenes")
        if self.book.locked:
            d.write(27*u, y + r//6, self.book.locked + ". Nothing is saved until that is put right.", (236, 108, 92), w - 60*u)
        elif self.book.problem:
            d.write(27*u, y + r//6, self.book.problem, (236, 108, 92), w - 60*u)
        x = w - 42*u
        if d.button((x, y, 8*u, r), "Undo", enabled=bool(self.book.undone), tip="Ctrl+Z") or d.key(pygame.K_z, ctrl=True):
            self.undo()
        if d.button((x+9*u, y, 8*u, r), "Redo", enabled=bool(self.book.redo), tip="Ctrl+Y") or d.key(pygame.K_y, ctrl=True):
            self.undo(True)
        d.write(x+18*u, y + r//6, "Saves by itself" if not self.book.saved_at else time.strftime("Saved %H:%M:%S", time.localtime(self.book.saved_at)), (104, 101, 102), 23*u, right=True)

    def undo(self, forward=False):
        self.stop()
        self.desk.focus = None
        if self.book.back(forward):
            self.chosen = None
            if self.s is None:
                self.scene = next(iter(self.data["scenes"]), None)
            if self.s:
                self.line = min(self.line, max(0, len(self.s["lines"])-1))
            if self.q is None:
                self.quest = self.data["quests"][0]["id"] if self.data["quests"] else None

    def go(self, view):
        self.stop()
        self.view, self.watch, self.desk.focus, self.asked = view, None, None, None

    def foot(self):
        d = self.desk
        y = d.display.get_height() - d.r
        d.write(d.u, y, d.tip or self.said, (158, 154, 150), d.display.get_width()-2*d.u)

    def sure(self, what, rect, text="Delete"):
        """A button that asks once more. True on the second click."""
        d = self.desk
        asked = self.asked == what
        if d.button(rect, "Sure?" if asked else text, asked, color=(236, 108, 92)):
            self.asked = None if asked else what
            return asked
        if asked and d.press:
            self.asked = None
        return False

    def shortcuts(self):
        d = self.desk
        if self.view != "scenes" or d.focus or d.over:
            return
        if d.key(pygame.K_SPACE) and (self.s or self.watch):
            self.stop() if self.playing else self.start(self.line if not self.watch else 0)
        if not self.s or self.watch:
            return
        if d.key(pygame.K_f):
            self.start(self.line, full=True)
        if d.key(pygame.K_UP, pygame.K_DOWN):
            self.to_line(self.line + (1 if d.key(pygame.K_DOWN) else -1))
        if d.key(pygame.K_DELETE, pygame.K_BACKSPACE):
            self.remove_chosen()
        if d.key(pygame.K_ESCAPE):
            self.stop()
            self.chosen = None

    # ================================================================ playing
    def start(self, n=0, full=False, then=()):
        if self.s and not self.s["lines"] and not self.watch:
            return
        self.playing, self.full, self.queue = True, full, list(then)
        self.line, self.t = n, 0.
        self.began, self.typed, self.fresh = time.monotonic(), 0, True
        self.desk.focus = None

    def stop(self):
        if self.playing:
            import voices
            voices.hush()
        self.playing = self.full = False
        self.queue = []

    def live(self, area, theatre, now, dt, bars=0):
        """One frame of what is playing."""
        import tui
        show = self.watch or self.show()
        play = show.play
        if self.fresh:                       # everybody to where they begin
            self.fresh = False
            play.line, play.done, play.began = self.line, False, now
            if self.watch:
                theatre.fit(area, bars)
                theatre.painter.stages.begin(play)
            else:
                theatre.draw(area, play, now, 0, show.faces, self.world.planned.where(self.s, self.line, 0, show.states), show.place(self.line), bars)
            self.typed = 0
        enter = self.desk.key(pygame.K_RETURN, pygame.K_KP_ENTER) or self.full and self.desk.press
        self.t = now - play.began
        long = show.long(play.line) if self.watch else show.states[play.line].long
        if enter and play.shown(now) < len(play.timed[play.line][1]):
            play.done = True
        elif enter or self.t >= long:
            if play.line+1 < len(show.lines):
                play.start(play.line+1)
                play.began = now
                self.line, self.typed, self.t = play.line, 0, 0.
            else:
                return self.over()
        n = play.shown(now)
        if n > self.typed and n % 2 and not play.done and not play.timed[play.line][1][n-1].isspace():
            tui.sfx("talk")
        self.typed = n
        theatre.draw(area, play, now, dt, show.faces, bars=bars)

    def over(self):
        """It is over: the next one, or the editor again."""
        queue, full = self.queue, self.full
        if queue:
            self.scene, self.fresh = queue[0], True
            self.start(0, full, queue[1:])
            return
        back = full and self.view == "quests"
        self.stop()
        if self.s and not self.watch and not back:
            self.line = min(self.line, len(self.s["lines"])-1)
            self.t = 0.

    def full_size(self, now, dt):
        """As the game shows it."""
        d = self.desk
        if d.key(pygame.K_ESCAPE):
            return self.stop()
        self.live(d.display.get_rect(), self.big, now, dt, bars=5)

    # ================================================================ scenes
    def to_line(self, n):
        self.stop()
        self.line, self.t = max(0, min(len(self.s["lines"])-1, n)), 0.
        if self.chosen and self.chosen[0] == "do":
            self.chosen = None
        self.follow = True

    def open_scene(self, id, quest=None):
        self.go("scenes")
        self.scene, self.line, self.t, self.chosen, self.from_quest, self.board = id, 0, 0., None, quest, False

    def places(self):
        """Where a scene can be; first what looks like the patch the player is on."""
        return [(place, f"{words} (changes with where you are)", (242, 200, 75)) for place, words in HERE.items()] + [p for p in self.world.stage.SETS if p not in HERE]

    def new_scene(self, quest=None, name="New scene"):
        self.open_scene(self.book.scene(name), quest)
        area = next((q["area"] for q in self.data["quests"] if q["id"] == quest), None)
        common = self.world.game.RULES[area].patches if area in self.world.game.RULES else {}
        if common:                           # shown on what that area has most of
            self.s["patch"] = next((kind for kind in sorted(common, key=common.get, reverse=True) if kind in self.world.patches), None)
        return self.scene

    def scene_list(self):
        """Every scene there is, to pick one."""
        from window.desk import FAINT, GOLD
        out = [("new", "+ New scene", GOLD)]
        for id, scene in self.data["scenes"].items():
            uses = self.book.uses(id)
            out.append((id, scene["name"] + (f"  ({uses[0]})" if uses else "")))
        for q in self.world.story.QUESTS:
            if q.id not in self.world.made.built:
                for talk, (_, name, _) in self.world.cutscenes.SCENES.get(q.id, {}).items():
                    out.append(((q.id, talk), f"{q.title}: {name}", FAINT))
        return out

    def scene_picked(self, what):
        if what == "new":
            self.new_scene()
        elif isinstance(what, tuple):
            self.go("scenes")
            quest = next(q for q in self.world.story.QUESTS if q.id == what[0])
            self.watch, self.watched = Watched(self.world, quest, what[1], self.world.cutscenes.weapon()), what
            self.start(0)
        else:
            self.open_scene(what)

    def no_scene(self, area):
        d = self.desk
        x, y = area.centerx - 30*d.u, area.y + 6*d.r
        d.write(x, y, "Plan a scene: who is in it, where they walk, what they do and say.", (222, 219, 211))
        if d.button((x, y+2*d.r, 20*d.u, d.r), "+ New scene", color=(242, 200, 75)):
            self.new_scene()
        d.choice((x+22*d.u, y+2*d.r, 30*d.u, d.r), "Look at one of the game's", self.scene_list, self.scene_picked, wide=56)

    def watching(self, area, now, dt):
        """One of the game's own: it can be played, and its words and cast copied."""
        d = self.desk
        u, r = d.u, d.r
        d.choice((u, area.y, 44*u, r), self.watch.name, self.scene_list, self.scene_picked, wide=56)
        if d.button((46*u, area.y, 10*u, r), "Stop" if self.playing else "Play"):
            self.stop() if self.playing else self.start(0)
        if self.playing and d.button((57*u, area.y, 8*u, r), "Next"):
            self.desk.keys.append((pygame.K_RETURN, 0))
        if d.button((66*u, area.y, 30*u, r), "Copy as a scene of my own", tip="Copies the place, who is in it, where they stand and what they say. What they do is written in code and can't be copied."):
            return self.copy_watched()
        place = pygame.Rect(u, area.y + round(1.5*r), area.w-2*u, area.h - 2*r)
        if self.playing:
            self.live(place, self.theatre, now, dt)
        else:
            d.pane(place)
            d.write(place.x, place.centery, "This one is part of the game and written in code. Play it again, or copy it.", (158, 154, 150), place.w, center=True)

    def copy_watched(self):
        from window.cutscene import ACTS
        act, names = ACTS[self.watch.key], {}
        for who, _ in self.watch.lines:
            if who.name:
                names[who.name.lower()] = who.name
        known = {name.lower(): name for name in [*self.world.known, *self.world.enemies]}
        scene = {"name": self.watch.name + " (copy)", "place": act.sets[0], "look": self.watch.look, "patch": act.patch or None,
                 "cast": [{"who": names.get(who) or known.get(who, who.title()), "x": x, "left": x > 0} for who, x in act.cast.items()],
                 "things": [], "lines": [line(who.name, text) for who, text in self.watch.lines]}
        self.open_scene(self.book.scene(like=scene))

    def scenes(self, area, now, dt):
        """The scene that is being planned."""
        d, s = self.desk, self.s
        u, r = d.u, d.r
        self.line = max(0, min(len(s["lines"])-1, self.line))
        side, right = round(area.w*.21), round(area.w*.235)
        self.script(pygame.Rect(u, area.y, side, area.h))
        middle = pygame.Rect(side+2*u, area.y, area.w-side-right-4*u, area.h)
        self.bar(pygame.Rect(middle.x, middle.y, middle.w, r))
        if self.board and not self.playing:
            self.storyboard(pygame.Rect(middle.x, middle.y + round(1.4*r), middle.w, middle.h - round(1.4*r)))
        else:
            tall = min(round(middle.w*.5), round(area.h*.53))
            stage = pygame.Rect(middle.x, middle.y + round(1.4*r), middle.w, tall)
            if self.playing:
                self.live(stage, self.theatre, now, dt)
            else:
                self.planning(stage, now)
            if self.s:
                self.saying(pygame.Rect(middle.x, stage.bottom + r//3, middle.w, round(3*r)))
                self.timeline(pygame.Rect(middle.x, stage.bottom + round(3.7*r), middle.w, area.bottom - stage.bottom - round(3.7*r)))
        if self.s:
            self.inspector(pygame.Rect(area.right-right-u, area.y, right, area.h))

    # ---------------------------------------------------------------- left: what is said
    def script(self, box):
        from window.desk import FAINT, GOLD, INK, SOFT
        d, s = self.desk, self.s
        u, r = d.u, d.r
        x, y, w = box.x, box.y, box.w
        if self.from_quest and any(q["id"] == self.from_quest for q in self.data["quests"]):
            if d.button((x, y, w, r), "\u2190 Back to the quest"):
                return self.go("quests")
            y += round(1.2*r)
        d.choice((x, y, w-8*u, r), s["name"], self.scene_list, self.scene_picked, wide=56, tip="Another scene, or one of the game's own to look at")
        if d.button((x+w-7*u, y, 7*u, r), "+ New", tip="A new scene"):
            return self.new_scene()
        y += round(1.3*r)
        s["name"] = d.field(("name", self.scene), (x, y, w-10*u, r), s["name"], "Its name")
        if self.sure(("scene", self.scene), (x+w-9*u, y, 9*u, r)):
            return self.delete_scene(self.scene)
        y += round(1.3*r)
        half = (w-u)//2
        d.choice((x, y, half, r), HERE.get(s["place"], s["place"]), self.places, lambda v: s.update(place=v), "Where are they?", wide=46, tip="Where it happens. A line can change it, in its own settings on the right.")
        d.choice((x+half+u, y, w-half-u, r), s["look"], LOOKS, lambda v: s.update(look=v), "What time of day is it?")
        y += round(1.2*r)
        if s["place"] in self.world.stage.OUTSIDE or any(l.get("place") in self.world.stage.OUTSIDE for l in s["lines"]):
            d.choice((x, y, w, r), f"shown here as: {s['patch'] or 'open land'}", [(None, "open land")] + self.world.patches, lambda v: s.update(patch=v), "Which patch is shown in the editor?",
                     tip="In the game the background is the patch the player is on. This is the one you see while you plan; try others.")
            y += round(1.2*r)
        y += r//4
        buttons = box.bottom - r
        view = pygame.Rect(x, y, w, buttons - y - r//2)
        d.pane(view)
        d.display.set_clip(view)
        tall = [max(1, len(d.rows(self.shown_text(l), w-5*u)))*d.ch + round(d.ch*1.5) for l in s["lines"]]
        at = d.scroll(("script", self.scene), view, sum(tall))
        if getattr(self, "follow", False) or self.playing:
            top = sum(tall[:self.line])
            at = d.scrolls["script", self.scene] = max(top + tall[self.line] - view.h, min(top, at)) if tall else 0
            self.follow = False
        ly = view.y - at
        for n, l in enumerate(s["lines"]):
            row = pygame.Rect(x, ly, w-u, tall[n])
            if row.bottom > view.y and row.y < view.bottom:
                mine = n == self.line
                if mine or d.inside(row):
                    d.pane(row, (46, 40, 24) if mine else (32, 31, 37))
                if mine:
                    pygame.draw.rect(d.display, GOLD, (row.x, row.y, max(2, u//4), row.h))
                who = l["who"] or ("Told" if l["text"] else "Beat")
                d.write(x+u, ly + d.ch//4, f"{n+1}  {who}", self.color(l["who"]) if l["who"] else SOFT, w-12*u)
                marks = ("cut " if l.get("place") and n else "") + (f"{len(l['do'])} acts" if len(l["do"]) > 1 else "1 act" if l["do"] else "")
                d.write(x, ly + d.ch//4, marks, FAINT, w-2*u, right=True)
                for k, (_, text) in enumerate(d.rows(self.shown_text(l), w-5*u)):
                    d.write(x+3*u, ly + round(d.ch*(1.25+k)), text.replace("\u00a5", ""), INK if l["text"] else FAINT)
                if d.hit(row):
                    self.to_line(n)
            ly += tall[n]
        d.display.set_clip(None)
        lines, n = s["lines"], self.line
        wide = (w - 4*(u//2))//5
        for k, (text, tip) in enumerate((("+ Line", "A new line after this one"), ("Copy", "This line once more, below it"), ("Up", "Earlier"), ("Down", "Later"), ("Delete", "Take this line out"))):
            if d.button((x + k*(wide+u//2), buttons, wide, r), text, enabled=k != 4 or len(lines) > 1, tip=tip):
                self.stop()
                if k == 0:
                    lines.insert(n+1, line(self.next_speaker(n)))
                    self.to_line(n+1)
                    d.focus, d.caret, d.unfocus = ("text", self.scene), 0, False
                elif k == 1:
                    lines.insert(n+1, copy.deepcopy(lines[n]))
                    self.to_line(n+1)
                elif k in (2, 3) and 0 <= n + (-1 if k == 2 else 1) < len(lines):
                    to = n + (-1 if k == 2 else 1)
                    lines[n], lines[to] = lines[to], lines[n]
                    self.to_line(to)
                elif k == 4:
                    self.cut_line(n)

    @staticmethod
    def shown_text(l):
        return l["text"] or "(nobody says anything)"

    def cut_line(self, n):
        """Things that are there from one line to another stay with the others."""
        self.s["lines"].pop(n)
        for thing in self.s["things"]:
            if thing.get("from", 0) > n:
                thing["from"] -= 1
            if thing.get("to") is not None and thing["to"] >= n:
                thing["to"] = max(thing["from"], thing["to"]-1)
        self.to_line(max(0, n-1) if n >= len(self.s["lines"]) else n)

    def next_speaker(self, n):
        """Whoever spoke before the one who speaks now."""
        now = self.s["lines"][n]["who"]
        for l in reversed(self.s["lines"][:n]):
            if l["who"] and l["who"] != now:
                return l["who"]
        return next((c["who"] for c in self.s["cast"] if c["who"] != now), now)

    def delete_scene(self, id):
        for q in self.data["quests"]:
            for of in (q, *q["steps"]):
                if of.get("scene") == id:
                    of["scene"] = None
        self.stop()
        del self.data["scenes"][id]
        self.scene, self.line, self.chosen = next(iter(self.data["scenes"]), None), 0, None

    # ---------------------------------------------------------------- the middle
    def bar(self, box):
        d = self.desk
        u, x = d.u, box.x
        for text, wide, on, tip in (("Stop" if self.playing else "Play", 9, self.playing, "Plays from this line on (Space). Enter goes on to the next line, as in the game."),
                                    ("From the top", 15, False, "Plays all of it"), ("Full size", 12, False, "Plays it as the game shows it (F). Esc comes back."),
                                    ("Next line", 12, False, "Goes on, like Enter")) if self.playing else \
                (("Play", 9, False, "Plays from this line on (Space)"), ("From the top", 15, False, "Plays all of it"),
                 ("Full size", 12, False, "Plays it as the game shows it (F). Esc comes back."), ("Marks", 9, self.plan, "Shows where everybody walks in this line, and what they do"),
                 ("Storyboard", 13, self.board, "All lines side by side")):
            if d.button((x, box.y, wide*u, box.h), text, on, tip=tip):
                if text in ("Play", "Stop"):
                    self.stop() if self.playing else self.start(self.line)
                elif text == "From the top":
                    self.start(0)
                elif text == "Full size":
                    self.start(self.line, full=True)
                elif text == "Next line":
                    d.keys.append((pygame.K_RETURN, 0))
                elif text == "Marks":
                    self.plan = not self.plan
                else:
                    self.board = not self.board
            x += (wide+1)*u
        if self.s["lines"] and not self.board:
            long = self.show().states[self.line].long
            d.write(box.x, box.y + (box.h-d.ch)//2, f"line {self.line+1}   {min(self.t, long):.1f} of {long:.1f} s", (158, 154, 150), box.w, right=True)

    def planning(self, area, now):
        """The stage at one moment of a line, with marks for where they go."""
        show, n = self.show(), self.line
        self.t = max(0., min(self.t, show.states[n].long))
        at = show.moment(n, self.t)
        self.theatre.draw(area, show.play, self.t, 0, show.faces, at, show.place(n))
        clip = self.desk.display.get_clip()
        self.desk.display.set_clip(area)
        if self.plan:
            self.marks(self.theatre, show, n, at)
        self.grab(show, n, at)
        self.desk.display.set_clip(clip)

    def spot(self, theatre, x):
        """x on the screen of a place on the stage; whoever is out of sight waits at the edge."""
        px, x0, y0 = theatre.measure()
        return max(theatre.area.x + 4*px, min(theatre.area.right - 4*px, x0 + round(x*px)))

    def marks(self, theatre, show, n, at, small=False):
        """Where everybody walks in a line: from a cross to a pale picture of them, and what else they do."""
        d, planned = self.desk, self.world.planned
        px, x0, y0 = theatre.measure()
        going = planned.trips(self.s["lines"][n], show.states[n])
        rows = {}
        for k, (who, start, end, a, b, pace) in enumerate(going):
            color = self.color(who)
            row = rows.setdefault(who, len(rows))
            y = y0 + (2 + 2*row)*px if not small else y0 + (2+row)*px
            xa, xb = self.spot(theatre, a), self.spot(theatre, b)
            way = 1 if b > a else -1
            for x in range(xa, xb, way*3*px):                # dots along the ground
                pygame.draw.rect(d.display, color, (x, y, max(2, px*3//2), max(2, px//2)))
            for i in range(3 if not small else 2):                               # and a point
                pygame.draw.rect(d.display, color, (xb - way*i*px - px//2, y - i*px + px//4 - px//2, px, (2*i+1)*px))
            for i in (-1, 0, 1):
                for j in (-1, 1) if i else (0,):
                    pygame.draw.rect(d.display, color, (xa + i*px//2, y + j*px//2, max(1, px//2), max(1, px//2)))
            face = show.faces.get(who.lower())
            if face and abs(b - at.get(who, b)) > 2 and abs(b) < planned.EDGE:
                s = theatre.painter.picture(face, 1)[0]
                s = pygame.transform.flip(s, b < a, False)
                s = pygame.transform.scale(s, (s.get_width()*px, s.get_height()*px))
                s.set_alpha(120 if not small else 150)
                d.display.blit(s, (xb - s.get_width()//2, y0 - 16*px))
                if not small and self.chosen_do() is not None and self.s["lines"][n]["do"][self.chosen[1]].get("who") == who:
                    pygame.draw.rect(d.display, color, (xb - 8*px, y0 - 16*px, 16*px, 16*px), 1)
            if not small and abs(b) >= planned.EDGE:
                d.write(xb - 6*d.u, y - 2*d.ch, "off", color, 12*d.u, center=True)
        if small:
            return
        for who, x in at.items():                             # what they do right now
            does = [planned.ACTIONS[a["do"]].label for a in map(planned.full, self.s["lines"][n]["do"])
                    if a["who"] == who and a["do"] != "walk" and planned.when(self.s["lines"][n], a) <= self.t+.01 <= planned.when(self.s["lines"][n], a) + max(.25, self.bar_long(a, show.states[n]))]
            sx = self.spot(theatre, x)
            picked = self.chosen == ("person", who)
            if picked:
                pygame.draw.rect(d.display, self.color(who), (sx - 8*px, y0 + px, 16*px, max(2, px//2)))
            for k, text in enumerate(does[:2]):
                d.write(sx - 12*d.u, y0 + 6*px + k*d.ch, text, self.color(who), 24*d.u, center=True)
            if abs(x) >= planned.EDGE - 14:
                d.write(sx - 10*d.u, y0 - 6*px, who, self.color(who), 20*d.u, center=True)

    def chosen_do(self):
        """The one thing that is picked in the timeline, or None."""
        if self.chosen and self.chosen[0] == "do" and self.chosen[1] < len(self.s["lines"][self.line]["do"]):
            return self.s["lines"][self.line]["do"][self.chosen[1]]
        return None

    def grab(self, show, n, at):
        """Drag people and things around on the stage."""
        d, s, planned = self.desk, self.s, self.world.planned
        px, x0, y0 = self.theatre.measure()
        mx, my = d.mouse
        l, state = s["lines"][n], show.states[n]
        there = round((mx-x0)/px)
        there = max(-planned.EDGE, min(planned.EDGE, there if abs(mx-x0) < self.theatre.area.w//2 - 2*px else planned.EDGE*(1 if mx > x0 else -1)))
        stands = (n == 0 or state.cut) and self.t < .05

        def near(x):
            return abs(mx - self.spot(self.theatre, x)) <= 7*px and y0 - 18*px <= my <= y0 + 2*px
        if d.press or d.press_right:
            pressed = d.press or d.press_right
            if self.theatre.area.collidepoint(pressed) and not d.over:
                goal = next(((k, a) for k, a in enumerate(l["do"]) if self.plan and a["do"] == "walk" and near(planned.full(a)["to"]) and abs(a["to"]-at.get(a["who"], 999)) > 2), None)
                who = min((name for name in at if near(at[name])), key=lambda name: abs(mx-self.spot(self.theatre, at[name])), default=None)
                thing = None
                for k, t in enumerate(s["things"]):
                    if t["from"] <= n and (t["to"] is None or n <= t["to"]):
                        w, h = self.size(t)
                        if abs(mx - x0 - t["x"]*px) <= max(4, w/2+1)*px and abs(my - y0 - self.middle(t)*px) <= max(3, h/2+1)*px:
                            thing = k
                if goal:
                    self.chosen, d.held = ("do", goal[0]), ("goal", goal[0])
                elif who:
                    self.chosen, d.held = ("person", who), ("person", who, there-at[who], stands and not d.press_right, d.mouse)
                elif thing is not None:
                    t = s["things"][thing]
                    self.chosen, d.held = ("thing", thing), ("thing", thing, (mx-x0)/px - t["x"], (my-y0)/px - t["y"])
                else:
                    self.chosen = None
        held = d.held
        if not isinstance(held, tuple):
            held = (None,)
        if held[0] == "goal" and held[1] < len(l["do"]):
            l["do"][held[1]]["to"] = there
        elif held[0] == "person" and held[1] in at:
            who, off, stand, begun = held[1:]
            if d.mouse != begun or len(held) > 5:
                if stand:
                    if n == 0:
                        next(c for c in s["cast"] if c["who"] == who)["x"] = there
                    else:
                        l.setdefault("stand", {})[who] = there
                elif abs(mx-begun[0]) > 3:
                    l["do"].append(planned.usual("walk", who, at=round(self.t, 1), to=there))
                    self.chosen = "do", len(l["do"])-1
                    d.held = "goal", len(l["do"])-1
        elif held[0] == "thing" and held[1] < len(s["things"]):
            t = s["things"][held[1]]
            t["x"], t["y"] = round((mx-x0)/px - held[2]), max(-45, min(8, round((my-y0)/px - held[3])))
        if self.theatre.area.collidepoint(d.mouse) and not d.over:
            who = next((name for name in at if near(at[name])), None)
            if who:
                d.tip = f"Drag: where {who} begins. Drag with the right button: where {who} walks." if stands else f"Drag {who}: a walk to there, starting at {self.t:.1f} s."
            else:
                d.tip = "Click somebody to give them something to do. Drag somebody to make them walk." if not stands else "Drag people to where they begin; drag them with the right button to make them walk."

    def size(self, thing):
        """Of a thing on the stage, in art pixels."""
        if thing["thing"] in self.world.planned.BIG:
            return 12, 12
        return self.world.stage.thing(thing["thing"]).get_size()

    def middle(self, thing):
        return thing["y"] - (6 if thing["thing"] == "fire" else 0)

    # ---------------------------------------------------------------- the words
    def saying(self, box):
        d, l = self.desk, self.s["lines"][self.line]
        u, r = d.u, d.r
        names = [(None, "Nobody (it is told)")] + [(c["who"], c["who"], self.color(c["who"])) for c in self.s["cast"]]
        for other in self.s["lines"]:
            if other["who"] and other["who"] not in [name for name, *_ in names]:
                names.append((other["who"], other["who"] + " (only heard)"))
        names.append(("?", "Somebody who is only heard..."))

        def said(who):
            if who == "?":
                self.somebody(box, lambda name: l.update(who=name))
            else:
                l["who"] = who
        d.choice((box.x, box.y, 20*u, r), l["who"] or "Told", names, said, "Who says it?", color=self.color(l["who"]) if l["who"] else None)
        if d.button((box.x, box.y + round(1.3*r), 20*u, r), "+ short pause", tip="Puts a pause where the cursor is. It is shown as a dot here, and not at all in the game. A line that ends in -- is cut off by the next one."):
            at = d.caret if d.focus == ("text", self.scene) else len(l["text"])
            l["text"] = l["text"][:at] + "\u00a5" + l["text"][at:]
            d.focus, d.caret, d.unfocus = ("text", self.scene), at+1, False
        if self.playing and d.focus:
            self.stop()
        l["text"] = d.field(("text", self.scene), (box.x+21*u, box.y, box.w-21*u, box.h - r//4), l["text"], "What is said. Empty: nobody says anything, they only act.", lines=3)

    # ---------------------------------------------------------------- the timeline
    def bar_long(self, a, state):
        """How long something is shown to take."""
        planned = self.world.planned
        if a["do"] == "walk":
            return next((end-start for who, start, end, _, to, _ in planned.trips(self.s["lines"][self.line], state) if who == a["who"] and to == a["to"]), .2)
        if a.get("keep"):
            return max(.2, state.long - planned.when(self.s["lines"][self.line], a))
        some = planned.lasts(a)
        return some or max(.2, state.long - planned.when(self.s["lines"][self.line], a))

    def timeline(self, box):
        from window.desk import BUTTON, FAINT, GOLD, HOVER, LINE, SOFT
        d, s, planned = self.desk, self.s, self.world.planned
        u, r, ch = d.u, d.r, d.ch
        l, state = s["lines"][self.line], self.show().states[self.line]
        d.pane(box)
        label = 14*u
        x0, wide = box.x+label, box.w-label-2*u
        long = max(3., state.long)
        scale = wide/long
        times = {n: t for n, t in self.word_times(l)}
        # the seconds, and the words where they are typed
        ruler = pygame.Rect(x0, box.y, wide, round(2.1*ch))
        for n in range(int(long)+1):
            pygame.draw.line(d.display, LINE, (x0+round(n*scale), box.y+ch), (x0+round(n*scale), box.bottom))
            d.write(x0+round(n*scale)+2, box.y, f"{n} s", FAINT)
        free = x0
        for word, t in self.word_times(l):
            x = x0 + round(t*scale)
            if x >= free:
                free = x + d.write(x, box.y+ch, word, SOFT, box.right-x) + u//2
        if d.hit(ruler):
            d.held = "head"
            self.stop()
        if d.held == "head":
            self.t = max(0., min(state.long, (d.mouse[0]-x0)/scale))
        rows = [c["who"] for c in s["cast"]] + [None]
        tall = round(1.25*ch)
        # everything in its row; what overlaps goes one lower
        view = pygame.Rect(box.x, ruler.bottom, box.w, box.bottom-ruler.bottom)
        clip = d.display.get_clip()
        d.display.set_clip(view)
        y = view.y - d.scroll("timeline", view, self.lengths_of_rows)
        begin = y
        moved = None
        for who in rows:
            mine = sorted(((planned.when(l, a), k, a) for k, a in enumerate(map(planned.full, l["do"])) if a["who"] == who), key=lambda each: each[:2])
            held = [d_ for d_, _, _ in state.held if d_["who"] == who]
            lanes = [-1.]
            placed = []
            for at, k, a in mine:
                end = at + self.bar_long(a, state)
                lane = next((i for i, free in enumerate(lanes) if free <= at+.001), None)
                if lane is None:
                    lanes.append(0.)
                    lane = len(lanes)-1
                lanes[lane] = max(end, at + (len(planned.ACTIONS[a["do"]].label)+1)*u/scale)
                placed.append((lane, at, end, k, a))
            high = tall*(len(lanes) + bool(held)) + ch//4
            row = pygame.Rect(box.x, y, box.w, high)
            picked = self.chosen == ("person", who)
            if picked:
                d.pane(row, (46, 40, 24))
            pygame.draw.line(d.display, LINE, (box.x, y+high-1), (box.right, y+high-1))
            color = self.color(who) if who else SOFT
            d.write(box.x+u, y+ch//6, who or "The stage", color, label-2*u)
            over = None
            for lane, at, end, k, a in placed:
                bar = pygame.Rect(x0+round(at*scale), y + lane*tall + 1, max(u, round((end-at)*scale)), tall-2)
                on = self.chosen == ("do", k)
                shade = tuple(v//(2 if on else 3) for v in color)
                d.pane(bar, shade, GOLD if on else color)
                text = planned.ACTIONS[a["do"]].label
                more = a.get("what") or a.get("thing") or a.get("name") or a.get("move") or (a.get("way") if a["do"] == "turn" else None)
                d.write(bar.x+u//2, bar.y + (bar.h-ch)//2, f"{text}{': '+str(more) if more else ''}{' >' if a.get('keep') else ''}")
                grip = pygame.Rect(bar.right-u, bar.y, 2*u, bar.h)
                if d.hit(grip) and a.get("long") is not None and planned.ACTIONS[a["do"]].long is not None:
                    self.chosen, d.held, over = ("do", k), ("long", k, at), k
                elif d.hit(bar):
                    self.stop()
                    self.chosen, d.held, over = ("do", k), ("bar", k, d.mouse[0]-bar.x, d.mouse), k
                if isinstance(d.held, tuple) and d.held[:2] == ("long", k):
                    moved = k, "long", max(.1, round((d.mouse[0]-x0)/scale - at, 1))
                elif isinstance(d.held, tuple) and d.held[:2] == ("bar", k) and abs(d.mouse[0]-d.held[3][0]) > 3:
                    moved = k, "at", max(0., (d.mouse[0]-d.held[2]-x0)/scale)
                if d.inside(bar):
                    d.tip = "Drag it to another moment; it catches on the start of a word. Drag its right end to make it longer. Delete takes it out."
            if held:
                d.write(x0, y + len(lanes)*tall, "still: " + ", ".join(planned.ACTIONS[h["do"]].label for h in held), FAINT, wide)
            if d.hit(row) and over is None:
                self.chosen = ("person", who) if who else None if self.chosen and self.chosen[0] != "stage" else ("stage", None)
                if d.press[0] >= x0:
                    self.t = max(0., min(state.long, (d.press[0]-x0)/scale))
                    d.held = "head"
            y += high
        self.lengths_of_rows = y-begin
        d.display.set_clip(clip)
        if moved:
            k, what, value = moved
            a = l["do"][k]
            if what == "long":
                a["long"] = value
            else:
                near = min(self.word_times(l), key=lambda each: abs(each[1]-value), default=None)
                if near and near[1] > 0 and abs(near[1]-value)*scale < u and l["text"].replace("\u00a5", "").find(near[0]) >= 0 and self.first(l, near):
                    a["word"], a["at"] = near[0], 0.
                else:
                    a["word"], a["at"] = None, round(value, 1)
        x = x0 + round(min(self.t, long)*scale)
        pygame.draw.line(d.display, GOLD, (x, box.y), (x, box.bottom-1), max(1, u//5))

    lengths_of_rows = 0

    def word_times(self, l):
        """[(word, the second its first letter is there)]"""
        from tui.talk import _typed, timeline
        chars, waits, fast = _typed(l["text"])
        times, _ = timeline(waits, fast, self.world.cutscenes.SPEED)
        return [(m.group().strip(".,!?;:\"'()-") or m.group(), times[m.start() + len(m.group()) - len(m.group().lstrip("\"'(.,-"))] if m.group().strip(".,!?;:\"'()-") else times[m.start()])
                for m in re.finditer(r"\S+", "".join(chars))]

    def first(self, l, near):
        """Whether that is the first place in the line where these letters are."""
        return abs(self.world.planned.when(l, {"at": 0., "word": near[0]}) - near[1]) < .01

    # ---------------------------------------------------------------- right: whatever is picked
    def inspector(self, box):
        d = self.desk
        d.pane(box)
        inner = box.inflate(-2*d.u, -d.r//2)
        d.display.set_clip(box)
        top = inner.y - d.scroll(("inspector", str(self.chosen)), box, self.lengths_of_inspector)
        kind = self.chosen[0] if self.chosen else None
        if kind == "do" and self.chosen_do() is not None:
            y = self.about_do(inner, top)
        elif kind == "person" and any(c["who"] == self.chosen[1] for c in self.s["cast"]):
            y = self.about_person(inner, top)
        elif kind == "thing" and self.chosen[1] < len(self.s["things"]):
            y = self.about_thing(inner, top)
        else:
            y = self.about_line(inner, top)
        self.lengths_of_inspector = (y or top) - top + 2*d.r
        d.display.set_clip(None)

    lengths_of_inspector = 0

    def title(self, box, y, text, color=None):
        self.desk.write(box.x, y, text, color or (242, 200, 75), box.w)
        return y + round(1.2*self.desk.r)

    def about_line(self, box, y):
        """Nothing is picked: who is in the scene, and what this line changes."""
        from window.desk import FAINT, SOFT
        d, s, n = self.desk, self.s, self.line
        u, r, l = d.u, d.r, s["lines"][n]
        y = self.title(box, y, "Who is in the scene")
        for c in list(s["cast"]):
            if d.button((box.x, y, box.w-5*u, r), c["who"], color=self.color(c["who"]), align="left", tip="Give them something to do"):
                self.chosen = "person", c["who"]
            if d.button((box.right-4*u, y, 4*u, r), "x", tip=f"Take {c['who']} and all they do out of the scene (undo brings them back)"):
                self.take_out(c["who"])
            y += round(1.1*r)
        if d.button((box.x, y, box.w, r), "+ Somebody"):
            self.somebody((box.x, y, box.w, r), self.add_person)
        y += round(1.7*r)
        y = self.title(box, y, "Things on the stage")
        for k, t in enumerate(s["things"]):
            here = t["from"] <= n and (t["to"] is None or n <= t["to"])
            if d.button((box.x, y, box.w-5*u, r), t["thing"] + ("" if here else "  (not in this line)"), color=None if here else FAINT, align="left"):
                self.chosen = "thing", k
            if d.button((box.right-4*u, y, 4*u, r), "x"):
                s["things"].pop(k)
                break
            y += round(1.1*r)
        d.choice((box.x, y, box.w, r), "+ A thing", self.things, self.add_thing, "What stands there?")
        y += round(1.7*r)
        y = self.title(box, y, f"Line {n+1}")
        if n:
            d.choice((box.x, y, box.w, r), f"place: {HERE.get(l['place'], l['place'] or 'the same')}", lambda: [(None, "the same as before")] + self.places(), lambda v: self.cut_to(l, v), "Where are they from here on?",
                     tip="Another place from this line on: it goes dark and light again. Then drag everybody to where they stand there.")
            y += round(1.2*r)
        if d.button((box.x, y, box.w, r), "They walk on and on", bool(l.get("roll")), tip="The land goes by while they walk, as on a road"):
            l["roll"] = not l.get("roll")
        y += round(1.2*r)
        d.choice((box.x, y, box.w, r), "+ Sound, light, dark", [(name, a.label) for name, a in self.world.planned.ACTIONS.items() if a.whose == (None,)], lambda name: self.add_do(name, None), tip=f"At {self.t:.1f} s: where the gold line is")
        y += round(1.7*r)
        y = self.title(box, y, "Words that stand out")
        for words, how in list((l.get("looks") or {}).items()):
            motion = next((h for h in how.split() if h in ("shake", "wave")), "still")
            color = next((h for h in how.split() if h not in ("shake", "wave")), "plain")
            d.write(box.x, y+r//6, words, self.look_color(color), box.w-5*u)
            if d.button((box.right-4*u, y, 4*u, r), "x"):
                l["looks"].pop(words)
                break
            y += r
            half = (box.w-u)//2
            d.choice((box.x, y, half, r), motion, ("still", "shake", "wave"), lambda v, words=words, color=color: self.set_look(l, words, v, color))
            d.choice((box.x+half+u, y, box.w-half-u, r), color, [("plain", "plain")] + [(c, c, self.look_color(c)) for c in self.looks_colors()], lambda v, words=words, motion=motion: self.set_look(l, words, motion, v))
            y += round(1.3*r)
        words = list(dict.fromkeys(word for word, _ in self.word_times(l)))
        d.choice((box.x, y, box.w, r), "+ Some words", words, lambda w: self.set_look(l, w, "wave", "gold") if w in l["text"].replace("\u00a5", "") else setattr(self, "said", f"\"{w}\" isn't said in this line."),
                 "Which words? Pick or type them as they are said", free=True, enabled=bool(l["text"]))
        y += round(1.3*r)
        return d.note(box.x, y, "Words in CAPITALS shake, [a skill] waves, and 5 copper or 1 silver have their color without this.", box.w, FAINT)

    def looks_colors(self):
        from window.spoken import COLORS as colors
        return list(colors)

    def look_color(self, name):
        from window.spoken import COLORS as colors
        return colors.get(name, (222, 219, 211))

    def set_look(self, l, words, motion, color):
        how = " ".join(h for h in (motion if motion != "still" else "", color if color != "plain" else "") if h)
        l.setdefault("looks", {})[words] = how or "still"

    def cut_to(self, l, place):
        l["place"] = place
        if not place:
            l["stand"] = {}
        self.t = 0.

    def add_person(self, name):
        if all(c["who"] != name for c in self.s["cast"]):
            taken = [c["x"] for c in self.s["cast"]]
            x = max((x for x in range(-44, 45, 2)), key=lambda x: (min([18, *(abs(x-t) for t in taken)]), -abs(x)))
            self.s["cast"].append({"who": name, "x": x, "left": x > 0})
        self.chosen = "person", name

    def take_out(self, name):
        self.s["cast"] = [c for c in self.s["cast"] if c["who"] != name]
        for l in self.s["lines"]:
            l["do"] = [a for a in l["do"] if a.get("who") != name]
            (l.get("stand") or {}).pop(name, None)
        self.chosen = None

    def things(self):
        stage, planned = self.world.stage, self.world.planned
        return [(name, name) for name in planned.BIG] + [(name, name, None, stage.thing(name)) for name in (*stage.THINGS, *stage.BUILT)]

    def add_thing(self, name):
        """On the ground, for as long as they are at this place."""
        states, n = self.show().states, self.line
        a = b = n
        while a and not states[a].cut:
            a -= 1
        while b+1 < len(self.s["lines"]) and not states[b+1].cut:
            b += 1
        t = {"thing": name, "x": 0, "y": -4, "front": False, "from": a, "to": None if b+1 >= len(self.s["lines"]) else b}
        if name not in self.world.planned.BIG:
            t["y"] = -(self.size(t)[1]//2) - 1
        elif name != "fire":
            t["y"] = -20
        self.s["things"].append(t)
        self.chosen = "thing", len(self.s["things"])-1

    def about_thing(self, box, y):
        d, s = self.desk, self.s
        u, r, t = d.u, d.r, s["things"][self.chosen[1]]
        y = self.title(box, y, t["thing"].capitalize())
        if d.button((box.x, y, box.w, r), "In front of them" if t["front"] else "Behind them", tip="Click to change"):
            t["front"] = not t["front"]
        y += round(1.4*r)
        for words, key, a, b in (("left, right", "x", -80, 80), ("up, down", "y", -45, 8)):
            d.write(box.x, y+r//6, words)
            t[key] = d.steps((box.x+14*u, y, box.w-14*u, r), t[key], a, b)
            y += round(1.2*r)
        last = len(s["lines"])
        d.write(box.x, y+r//6, "from line")
        t["from"] = d.steps((box.x+14*u, y, box.w-14*u, r), t["from"]+1, 1, last)-1
        y += round(1.2*r)
        d.write(box.x, y+r//6, "to line")
        to = d.steps((box.x+14*u, y, box.w-14*u, r), last if t["to"] is None else t["to"]+1, t["from"]+1, last)
        t["to"] = None if to >= last else to-1
        y += round(1.6*r)
        if d.button((box.x, y, box.w, r), "Take it away", color=(236, 108, 92)):
            s["things"].pop(self.chosen[1])
            self.chosen = None
        y += round(1.4*r)
        if d.button((box.x, y, box.w, r), "Back to the line"):
            self.chosen = None
        return y+r

    def add_do(self, name, who):
        planned, l = self.world.planned, self.s["lines"][self.line]
        self.stop()
        new = planned.usual(name, who, at=round(self.t, 1))
        if name == "walk":
            at = planned.where(self.s, self.line, self.t).get(who, 0)
            new["to"] = at + (-24 if at > 0 else 24)
        elif name == "turn":
            left = self.show().states[self.line].left.get(who)
            new["way"] = "right" if left else "left"
        elif name in ("spot", "swallow"):
            new["on"] = self.s["cast"][0]["who"] if self.s["cast"] else None
        if name in ("wakes", "swallow"):
            if not any(t["thing"].startswith("hearth") for t in self.s["things"]):
                self.add_thing("hearth")     # (the bloom itself)
                self.s["things"][-1]["x"] = 36
            if name == "swallow":
                new["keep"] = 40             # (it stays planted)
        l["do"].append(new)
        self.chosen = "do", len(l["do"])-1

    def about_person(self, box, y):
        """Everything they can do: a click adds it where the gold line is."""
        from window.desk import FAINT, SOFT
        d, s, who = self.desk, self.s, self.chosen[1]
        u, r = d.u, d.r
        if d.button((box.x, y, box.w, r), "Back to the line"):
            self.chosen = None
        y += round(1.4*r)
        y = self.title(box, y, who, self.color(who))
        made = self.data["people"].get(who)
        if made or not self.world.face(who):
            def drawn(art):
                known = self.world.known.get(who)
                self.data["people"].setdefault(who, {"color": known.color if known else "green"})["art"] = art
            if not self.world.face(who):
                y = d.note(box.x, y, "No picture: only heard.", box.w, FAINT)
            half = (box.w-u)//2
            d_rect = (box.x, y, half, r)
            if d.button(d_rect, "Picture..."):
                self.pictures(d_rect, drawn)
            if made:
                d.choice((box.x+half+u, y, box.w-half-u, r), made["color"], COLORS, lambda v: made.update(color=v), "The color of the name in talks")
            y += round(1.4*r)
        cast = next(c for c in s["cast"] if c["who"] == who)
        if self.line == 0:
            left = cast.get("left", cast["x"] > 0)
            d.write(box.x, y+r//6, "begins looking")
            if d.button((box.x+16*u, y, box.w-16*u, r), "left" if left else "right"):
                cast["left"] = not left
            y += round(1.3*r)
            away = abs(cast["x"]) >= self.world.planned.EDGE
            half = (box.w-u)//2
            for k, (text, x) in enumerate((("begins off left", -80), ("begins off right", 80))):
                if d.button((box.x + k*(half+u), y, half, r), text, cast["x"] == x, tip="Out of sight. Then give them a walk to come in."):
                    cast["x"], cast["left"] = x, x > 0
            y += round(1.4*r)
        d.write(box.x, y, f"Add at {self.t:.1f} s:", SOFT, box.w)
        y += round(1.2*d.ch)
        actions = self.world.planned.ACTIONS
        for kind in ("Move", "Head", "Hand", "Weapon", "Special"):
            of = [(name, a) for name, a in actions.items() if a.kind == kind and (a.whose is None or who in a.whose)]
            if not of:
                continue
            d.write(box.x, y, kind if kind != "Special" else "Only " + who, FAINT)
            y += d.ch
            x = box.x
            for name, a in of:
                wide = (len(a.label)+2)*u
                if x + wide > box.right and x > box.x:
                    x, y = box.x, y + round(1.1*r)
                if d.button((x, y, min(wide, box.w), r), a.label, tip=a.run.__doc__ or ""):
                    self.add_do(name, who)
                x += wide + u//2
            y += round(1.4*r)
        return y

    def about_do(self, box, y):
        """One thing somebody does: when, how long, and how."""
        from window.desk import FAINT, SOFT
        d, planned, l = self.desk, self.world.planned, self.s["lines"][self.line]
        u, r = d.u, d.r
        a = l["do"][self.chosen[1]]
        for key, value in planned.full(a).items():
            a.setdefault(key, value)
        how = planned.ACTIONS[a["do"]]
        if d.button((box.x, y, box.w, r), f"Back to {a['who'] or 'the line'}"):
            self.chosen = ("person", a["who"]) if a["who"] else None
            return y
        y += round(1.4*r)
        y = self.title(box, y, f"{a['who']}: {how.label}" if a["who"] else how.label, self.color(a["who"]) if a["who"] else None)
        half = 16*u

        def row(words):
            d.write(box.x, y+r//6, words, SOFT, half)
            return box.x+half, y, box.w-half, r
        a["at"] = d.steps(row("starts, seconds"), float(a["at"]), 0., 30., .1)
        y += round(1.2*r)
        words = list(dict.fromkeys(word for word, _ in self.word_times(l)))
        d.choice(row("after"), a["word"] or "the line begins", [(None, "the line begins")] + words, lambda v: a.update(word=v, at=0. if v else a["at"]), "After which word?", free=True,
                 tip="Then it stays with that word, even if the line changes")
        y += round(1.2*r)
        if a["word"] and a["word"] not in l["text"].replace("\u00a5", ""):
            y = d.note(box.x, y, f"\"{a['word']}\" isn't said in this line anymore: it starts with the line.", box.w, (236, 108, 92))
        if how.long is not None or a["long"] is not None:
            if a["long"] is None:
                if d.button(row("lasts"), "until the line is over", tip="Click for seconds"):
                    a["long"] = how.long or 1.
            else:
                a["long"] = d.steps(row("lasts, seconds"), float(a["long"]), .1, 30., .1)
                y += round(1.1*r)
                if d.button((box.x+half, y, box.w-half, r), "until the line is over"):
                    a["long"] = None
            y += round(1.2*r)
        elif a["do"] in ("lean", "down", "hold", "hand", "devastated", "blush"):
            if d.button(row("lasts"), "until the line is over", tip="Click for seconds"):
                a["long"] = 1.
            y += round(1.2*r)
        for name, label, what, _ in how.asks:
            if what[0] == "num":
                a[name] = d.steps(row(label), a[name], *what[1:])
            else:
                of = [c["who"] for c in self.s["cast"]] if what[1] == "cast" else planned.CHOICES[what[1]]
                if what[1] in ("small", "food"):
                    of = [(thing, thing, None, self.world.stage.thing(thing)) for thing in of]
                elif what[1] == "after":
                    of = [("ahead", "the way they walked"), ("back", "back where they came from")]
                shown = dict((o[:2] if isinstance(o, tuple) else (o, o)) for o in of).get(a[name], a[name])
                d.choice(row(label), shown, of, lambda v, name=name: a.update({name: v}))
                if name == "name" and d.key(pygame.K_RETURN):
                    __import__("sound").play(a[name], a["loud"])
            y += round(1.2*r)
        if a["do"] == "sound":
            if d.button((box.x, y, box.w, r), "Listen"):
                __import__("sound").play(a["name"], a["loud"])
            y += round(1.2*r)
        if a["do"] == "walk":
            third = (box.w-u)//2
            for k, (text, to) in enumerate((("off to the left", -planned.EDGE), ("off to the right", planned.EDGE))):
                if d.button((box.x + k*(third+u), y, third, r), text, a["to"] == to):
                    a["to"] = to
            y += round(1.2*r)
        if a["do"] not in ("walk", "turn", "draw", "stow", "sound"):
            a["keep"] = d.steps(row("and more lines"), a["keep"], 0, 40, tip="It goes on for so many of the lines after this one")
            y += round(1.2*r)
        y += r//2
        if d.button((box.x, y, box.w, r), "Take it out", color=(236, 108, 92), tip="Delete"):
            self.remove_chosen()
        return y+r

    def remove_chosen(self):
        if self.chosen_do() is not None:
            a = self.s["lines"][self.line]["do"].pop(self.chosen[1])
            self.chosen = ("person", a["who"]) if a.get("who") else None
        elif self.chosen and self.chosen[0] == "thing" and self.chosen[1] < len(self.s["things"]):
            self.s["things"].pop(self.chosen[1])
            self.chosen = None

    # ---------------------------------------------------------------- all lines side by side
    def storyboard(self, box):
        """How each line ends, with the walks in it. One new picture a frame."""
        d, s, show = self.desk, self.s, self.show()
        u, r, ch = d.u, d.r, d.ch
        across = 3
        w = (box.w - (across+1)*u)//across
        pic = pygame.Rect(0, 0, w, w*46//120)
        tall = pic.h + 4*ch
        view = pygame.Rect(box)
        d.pane(view)
        d.display.set_clip(view)
        top = d.scroll(("board", self.scene), view, -(-len(s["lines"])//across)*(tall+u) + u)
        made = False
        for n, l in enumerate(s["lines"]):
            cell = pygame.Rect(view.x + u + (n % across)*(w+u), view.y + u + n//across*(tall+u) - top, w, tall)
            if cell.bottom < view.y or cell.y > view.bottom:
                continue
            state = show.states[n]
            sign = json.dumps([s["place"], s["look"], s["patch"], s["things"], l, state.at, state.left, state.armed, state.place, [h[0] for h in state.held]]), w
            old = self.small.get((self.scene, n))
            if (not old or old[0] != sign) and not made and not d.down:
                made = True
                self.small[self.scene, n] = old = sign, self.thumb(show, n, pic.size)
            if old:
                d.display.blit(old[1], cell)
            else:
                d.pane((*cell.topleft, *pic.size), (30, 29, 34))
            on = n == self.line
            pygame.draw.rect(d.display, (242, 200, 75) if on else (62, 60, 70), cell, 1)
            d.write(cell.x + u//2, cell.y + pic.h + 2, f"{n+1}  {l['who'] or ('Told' if l['text'] else 'Beat')}", self.color(l["who"]) if l["who"] else (158, 154, 150), w-u)
            d.write(cell.x, cell.y + pic.h + 2, f"{state.long:.1f} s", (104, 101, 102), w-u//2, right=True)
            rows = d.rows(self.shown_text(l).replace("\u00a5", ""), w-u)
            for k, (_, text) in enumerate(rows[:2]):
                d.write(cell.x + u//2, cell.y + pic.h + (k+1)*ch + 2, text + ("..." if k == 1 and len(rows) > 2 else ""), (222, 219, 211), w-u//2)
            if d.hit(cell):
                self.to_line(n)
                self.board = False
        d.display.set_clip(None)

    def thumb(self, show, n, size):
        s, real = pygame.Surface(size), self.desk.display
        self.desk.display = s
        try:
            t = show.states[n].long*.6
            at = show.moment(n, t)
            self.thumbs.draw(s.get_rect(), show.play, t, 0, show.faces, at, show.place(n))
            self.marks(self.thumbs, show, n, at, small=True)
        finally:
            self.desk.display = real
        return s

    # ================================================================ quests
    def quests(self, area):
        from window.desk import FAINT, GOLD, INK, RED, SOFT
        d = self.desk
        u, r = d.u, d.r
        side = round(area.w*.24)
        x, y = u, area.y
        if d.button((x, y, side, r), "+ New quest", color=GOLD):
            self.quest = self.book.quest()["id"]
            d.focus, d.caret, d.unfocus = ("title", self.quest), 0, False
        y += round(1.5*r)
        quests = self.data["quests"]
        view = pygame.Rect(x, y, side, area.bottom-y)
        d.pane(view)
        d.display.set_clip(view)
        ly = view.y - d.scroll("quests", view, round(2.2*r)*len(quests) + round(1.1*r)*(len(self.world.quests)+2))
        for q in quests:
            row = pygame.Rect(x, ly, side-u, round(2.1*r))
            mine = q["id"] == self.quest
            if mine or d.inside(row):
                d.pane(row, (46, 40, 24) if mine else (32, 31, 37))
            lacks = self.world.made.missing(q, self.world.tables)
            d.write(x+u, ly + r//5, q["title"] or "(no title)", GOLD if mine else INK, side-3*u)
            d.write(x+u, ly + r//5 + d.ch, f"{q['kind']}, {len(q['steps'])} step{'s'*(len(q['steps']) != 1)}" + (", not finished" if lacks else ""), RED if lacks else FAINT, side-3*u)
            if d.hit(row):
                self.quest, self.asked = q["id"], None
            ly += round(2.2*r)
        ly += r//2
        d.write(x+u, ly, "In the game already", SOFT, side-2*u)
        ly += round(1.1*r)
        for id, title in self.world.quests:
            row = pygame.Rect(x, ly, side-u, round(1.1*r))
            scenes = self.world.cutscenes.SCENES.get(id, {})
            if d.inside(row) and scenes:
                d.pane(row, (32, 31, 37))
                d.tip = "Watch one of its cutscenes. The quests that are in the game are written in code and can't be changed here."
            d.write(x+u, ly + r//8, title, SOFT if scenes else FAINT, side-3*u)
            if d.hit(row) and scenes:
                d.pick(row, [((id, talk), name) for talk, (_, name, _) in scenes.items()], self.scene_picked, title)
            ly += round(1.1*r)
        d.display.set_clip(None)
        box = pygame.Rect(side+3*u, area.y, area.w-side-4*u, area.h)
        if self.q is None:
            y = box.y + 5*r
            for text in ("Make a quest: say who gives it, what there is to do, and what is said on the way.",
                         "Each talk is a scene that you plan on the stage and can play at any time.",
                         "Everything you make is in the game the next time it starts."):
                d.write(box.x, y, text, SOFT, box.w)
                y += r
            return
        self.a_quest(box)

    def label(self, x, y, text):
        self.desk.write(x, y + (self.desk.r-self.desk.ch)//2, text, (158, 154, 150))

    def a_quest(self, box):
        from window.desk import FAINT, GOLD, GREEN, RED, SOFT
        d, q, world = self.desk, self.q, self.world
        u, r = d.u, d.r
        d.display.set_clip(box)
        x, w, top = box.x, box.w-2*u, box.y - d.scroll(("quest", q["id"]), box, self.lengths_of_quest)
        y, tab = top, 15*u
        self.label(x, y, "Title")
        q["title"] = d.field(("title", q["id"]), (x+tab, y, w-tab-11*u, r), q["title"], "What is it called?")
        if self.sure(("quest", q["id"]), (x+w-10*u, y, 10*u, r)):
            self.data["quests"].remove(q)
            self.quest = self.data["quests"][0]["id"] if self.data["quests"] else None
            d.display.set_clip(None)
            return
        y += round(1.3*r)
        self.label(x, y, "About")
        q["desc"] = d.field(("desc", q["id"]), (x+tab, y, w-tab, 3*d.ch+u), q["desc"], "What the journal says about it", lines=3)
        y += 3*d.ch + u + round(.4*r)
        self.label(x, y, "Kind")
        for k, (kind, text, tip) in enumerate((("side", "Side quest", "Somebody gives it, in the wilds or in a city"), ("main", "Main quest", "Follows another main quest by itself"))):
            if d.button((x+tab+k*17*u, y, 16*u, r), text, q["kind"] == kind, tip=tip):
                q["kind"], q["after"] = kind, None
        y += round(1.3*r)
        titles = dict(world.quests) | {o["id"]: o["title"] or "(no title)" for o in self.data["quests"]}
        if q["kind"] == "main":
            self.label(x, y, "Comes after")
            of = [(None, "the last one there is")] + [(id, titles[id]) for id in world.main] + [(o["id"], titles[o["id"]]) for o in self.earlier(q, "main")]
            d.choice((x+tab, y, 50*u, r), titles.get(q["after"], "the last one there is"), of, lambda v: q.update(after=v), "After which main quest?")
            y += round(1.3*r)
        else:
            self.label(x, y, "Given by")
            if d.button((x+tab, y, 26*u, r), (q["giver"] or "pick one") + " \u25be", color=None if q["giver"] else FAINT, align="left"):
                self.somebody((x+tab, y, 26*u, r), lambda name: q.update(giver=name))
            self.label(x+tab+28*u, y, "in")
            where = [(("area", a), f"{a} (in the wilds)") for a in world.areas] + [(("city", c), f"{c} (a city)") for c in world.cities]

            def there(v):
                q["area"], q["city"] = (v[1], None) if v[0] == "area" else (None, v[1])
                q["place"] = next((k for k, _ in world.places[v[1]]), None) if v[0] == "city" else None
            d.choice((x+tab+31*u, y, 28*u, r), q["area"] or q["city"], where, there, "Where are they?", wide=46)
            if q["city"]:
                d.choice((x+tab+60*u, y, 24*u, r), world.place_names.get(q["place"]), world.places[q["city"]], lambda v: q.update(place=v), "At which place?")
            y += round(1.3*r)
            if q["area"]:
                self.label(x, y, "Seen as")
                q["hint"] = d.field(("hint", q["id"]), (x+tab, y, w-tab, r), q["hint"], f"What the patch says about them. Empty: \"{q['giver'] or 'Somebody'} is here.\"")
                y += round(1.3*r)
            self.label(x, y, "Opens after")
            of = [(None, "the usual (Into the Looming Forest)")] + [(id, t) for id, t in world.quests] + [(o["id"], titles[o["id"]]) for o in self.earlier(q)]
            d.choice((x+tab, y, 50*u, r), titles.get(q["after"], "the usual (Into the Looming Forest)"), of, lambda v: q.update(after=v), "Which quest has to be done first?", wide=50)
            y += round(1.3*r)
        self.label(x, y, "As it starts")
        self.slot(x+tab, y, w-tab, q, f"{q['title'] or 'New quest'}: start")
        y += round(1.7*r)
        for n, step in enumerate(list(q["steps"])):
            tall = self.a_step(pygame.Rect(x, y, w, 0), q, n, step)
            y += tall + r//2
        STEPS = world.made.STEPS
        kinds = [(k, name) for k, (name, _, _) in STEPS.items() if k != "back" or q["kind"] == "side"]
        d.choice((x, y, 30*u, r), "+ What to do next", kinds, lambda k: q["steps"].append(self.new_step(k)), "What is there to do?")
        scenes = [id for id in (q["scene"], *(s["scene"] for s in q["steps"])) if id in self.data["scenes"]]
        if d.button((x+32*u, y, 22*u, r), "Play all its scenes", enabled=bool(scenes), tip="One after the other, as the game shows them. Esc ends it."):
            self.scene = scenes[0]
            self.start(0, True, scenes[1:])
        y += round(1.7*r)
        lacks = world.made.missing(q, world.tables)
        if lacks:
            d.write(x, y, "Before it can be in the game:", RED)
            for text in lacks:
                y += d.ch
                d.write(x+2*u, y, text, SOFT, w)
        else:
            d.write(x, y, "It is ready: start the game again and it is there.", GREEN, w)
        y += 2*r
        self.lengths_of_quest = y-top
        d.display.set_clip(None)

    lengths_of_quest = 0

    def earlier(self, q, kind=None):
        """Quests made here that stand above this one (so that none waits for itself)."""
        quests = self.data["quests"]
        return [o for o in quests[:quests.index(q)] if kind in (None, o["kind"])]

    @staticmethod
    def new_step(kind):
        return {"kind": kind, "goal": None, "scene": None, "copper": 0, "items": {}, "n": 1, **({"give": {}} if kind in ("visit", "back") else {})}

    def slot(self, x, y, w, of, name):
        """Which scene is played there."""
        d = self.desk
        u, r = d.u, d.r
        scene = self.data["scenes"].get(of.get("scene"))

        def picked(v):
            if v == "new":
                of["scene"] = self.new_scene(self.quest, name)
            else:
                of["scene"] = v
        d.choice((x, y, 34*u, r), scene["name"] if scene else "no scene", [(None, "no scene"), ("new", "+ New scene", (242, 200, 75))] + [(id, s["name"]) for id, s in self.data["scenes"].items()], picked, "What is said?")
        if scene:
            if d.button((x+35*u, y, 8*u, r), "Edit", tip="Plan it on the stage"):
                self.open_scene(of["scene"], self.quest)
            if d.button((x+44*u, y, 8*u, r), "Play", tip="As the game shows it. Esc ends it."):
                self.scene = of["scene"]
                self.start(0, True)
        elif d.button((x+35*u, y, 17*u, r), "+ New scene"):
            picked("new")

    def a_step(self, box, q, n, s):
        """One thing to do. Returns how tall it was."""
        from window.desk import FAINT, GOLD, LINE, SOFT
        d, world = self.desk, self.world
        u, r = d.u, d.r
        rows = 5 + (s["kind"] in ("visit", "back"))
        tall = round((rows*1.2 + .4)*r)
        d.pane((box.x, box.y, box.w, tall), (22, 21, 26), LINE)
        x, y, w = box.x+u, box.y + r//4, box.w-2*u
        steps = q["steps"]
        d.write(x, y + r//6, f"{n+1}  {world.made.STEPS[s['kind']][0]}", GOLD)
        for k, (text, tip) in enumerate((("Up", "Earlier"), ("Down", "Later"), ("Delete", "Take this step out"))):
            if d.button((x+w-(3-k)*9*u, y, 8*u, r), text, tip=tip, enabled=k == 2 or 0 <= n + (1 if k else -1) < len(steps)):
                if k == 2:
                    steps.pop(n)
                else:
                    to = n + (1 if k else -1)
                    steps[n], steps[to] = steps[to], steps[n]
        # what
        at, kind = x+24*u, s["kind"]
        room = x+w-28*u

        def pick(key, options, wide, title, after=None):
            nonlocal at
            size = max(8*u, min(wide*u, room-at))
            d.choice((at, y, size, r), s.get(key), options, after or (lambda v: s.update({key: v})), title)
            at += size + u
        if kind in ("hunt", "gather", "cook", "craft"):
            s["n"] = d.steps((at, y, 12*u, r), s.get("n") or 1, 1, 99)
            at += 13*u
        if kind in ("gather", "cook", "craft"):
            pick("item", {"gather": world.items, "cook": sorted(world.tables["cook"]), "craft": sorted(world.tables["craft"])}[kind], 30, "What?")
        elif kind == "hunt":
            pick("enemy", world.enemies, 24, "What do they hunt?")
            pick("area", world.areas, 22, "Where?")
        elif kind == "star":
            pick("enemy", lambda: [(e, f"{e} ({a})") for e, a in sorted(world.stars.items())], 30, "Which one?", lambda v: s.update(enemy=v, area=world.stars[v]))
        elif kind == "reach":
            pick("area", list(world.kinds), 22, "Where to?", lambda v: s.update(area=v, patch=None))
            if s.get("area"):
                d.choice((at, y, max(8*u, min(24*u, room-at)), r), s.get("patch") or "any patch", [(None, "any patch")] + world.kinds.get(s["area"], []), lambda v: s.update(patch=v), "To what kind of patch?")
        elif kind == "visit":
            pick("city", world.cities, 20, "Which city?", lambda v: s.update(city=v, place=None))
            if s.get("city"):
                d.choice((at, y, max(8*u, min(24*u, room-at)), r), world.place_names.get(s.get("place")) or "anywhere", [(None, "anywhere in it")] + world.places.get(s["city"], []), lambda v: s.update(place=v), "Which place?")
        elif kind == "back":
            d.write(at, y + r//6, f"to {q['giver'] or 'whoever gives it'}", SOFT)
        elif kind == "home":
            d.write(at, y + r//6, "They walk into their own Lotus", SOFT, room-at)
        elif kind == "look":
            d.write(at, y + r//6, "In the Hearth. Something has to be planted before", SOFT, room-at)
        else:
            d.write(at, y + r//6, "Comes right after the step before it", SOFT, room-at)
        tab = 14*u
        y += round(1.2*r)
        self.label(x, y, "Its words")
        s["goal"] = d.field(("goal", q["id"], n), (x+tab, y, w-tab, r), s["goal"], "Empty: " + self.usual_words(q, n, s)) or None
        if kind in ("visit", "back"):
            y += round(1.2*r)
            self.label(x, y, "They bring")
            self.items(x+tab, y, w-tab, s.setdefault("give", {}))
        y += round(1.2*r)
        self.label(x, y, "They get")
        s["copper"] = d.steps((x+tab, y, 14*u, r), s["copper"], 0, 9999, 5)
        self.label(x+tab+15*u, y, "copper")
        self.items(x+tab+23*u, y, w-tab-23*u, s["items"])
        y += round(1.2*r)
        self.label(x, y, "Planted")
        seeds = [i for i in world.items if "Seed" in i]
        d.choice((x+tab, y, 34*u, r), s.get("plant") or "nothing", [(None, "nothing")] + seeds + [i for i in world.items if i not in seeds],
                 lambda v: s.update(plant=v), "What is in the bloom of their Lotus from then on?")
        y += round(1.2*r)
        self.label(x, y, "Then")
        self.slot(x+tab, y, w-tab, s, f"{q['title'] or 'New quest'}: {n+1}")
        return tall

    def usual_words(self, q, n, s):
        """What the game says there is to do, if nothing else is written."""
        made = self.world.made
        if any(not s.get(need) for need in made.STEPS[s["kind"]][2]):
            return "the usual words"
        if s["kind"] in ("back", "visit"):
            to = q["giver"] if s["kind"] == "back" else (f"the {self.world.place_names[s['place']]} in " if s.get("place") else "") + s["city"]
            return (f"Bring {made.listed(s['give'])} to {to}." if s.get("give") else f"Go {'back ' if s['kind'] == 'back' else ''}to {to}.")
        words = made.STEPS[s["kind"]][1](q, n, s).goal
        return words if isinstance(words, str) else {"hunt": f"Defeat {s['n']} {s.get('enemy')} in {s.get('area')}.", "gather": f"Get {s['n']} {s.get('item')}.",
                                                    "cook": f"Cook {s['n']} {s.get('item')} at a camp or a Lotus.", "craft": f"Craft {s['n']} {s.get('item')} at a camp or a Lotus."}[s["kind"]]

    def items(self, x, y, w, items):
        """{item: how many}, side by side."""
        d = self.desk
        u, r = d.u, d.r
        end = x + w
        for name, n in list(items.items()):
            size = min((len(name)+2)*u, 22*u)
            if x + size + 27*u > end:
                d.write(x, y + r//6, "...", (158, 154, 150))
                x += 4*u
                break
            d.write(x, y + r//6, name, wide=size)
            items[name] = d.steps((x+size, y, 11*u, r), n, 1, 99)
            if d.button((x+size+11*u, y, 3*u, r), "x"):
                del items[name]
            x += size + 16*u
        d.choice((x, y, 11*u, r), "+ Item", [i for i in self.world.items if i not in items], lambda v: items.update({v: 1}), "Which item?")


# ================================================================ opening it
def keep_backup(path):
    """The file as it was before today's work, beside it."""
    if os.path.exists(path):
        import shutil
        shutil.copy2(path, path + ".before")


class Silent:
    """Stands in for the game's window: some drawings ask whether there is one."""
    skippable = False


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption("Quest editor")
    w, h = pygame.display.get_desktop_sizes()[0]
    display = pygame.display.set_mode((round(w*.92), round(h*.86)), pygame.RESIZABLE)
    font = pygame.font.Font(None, 40)
    display.blit(font.render("Getting the game's things...", True, (158, 154, 150)), (40, 40))
    pygame.display.flip()
    pygame.key.set_repeat(350, 40)
    import sound
    import tui
    tui.core.backend = Silent()
    editor = Editor(display)
    if not editor.book.locked:
        keep_backup(editor.book.path)
    sound.init()
    sound.attach(tui)
    pygame.key.start_text_input()
    clock = pygame.time.Clock()
    while not editor.closed:
        dt = min(.1, clock.tick(FPS)/1000)
        editor.frame(pygame.event.get(), time.monotonic(), dt)
        pygame.display.flip()
    editor.book.changed()
    pygame.quit()


if __name__ == "__main__":
    main()
