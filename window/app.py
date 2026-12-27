"""The window itself: frames, keys and sizes.

Windows only delivers keys to the thread that made the window, so the window
keeps the main thread and the game runs in a second one."""

import os
import queue
import sys
import threading
import time

import pygame

from tui import core
from . import art
from .loading import Loader
from .text import Grid, PAPER

MIN_COLS, MIN_ROWS = 120, 40        # the smallest grid the game is drawn for
FPS = 60
TITLE = "Clest & Pine"
FADE = .5                           # seconds to go dark, and again to come back
SIGN_AFTER = .15                    # dark for longer than this: show the lotus
PATIENCE = 3                        # never wait longer than this for a picture
HOLD, FILL = .4, 1.2                 # Esc is held this long before the bar appears, and until it is full
LOADING = 20                        # the same while a game starts: nothing half built is shown

NAMES = {pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left",
         pygame.K_RIGHT: "right", pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter",
         pygame.K_BACKSPACE: "backspace", pygame.K_TAB: "tab", pygame.K_ESCAPE: "esc",
         pygame.K_HOME: "home", pygame.K_END: "end", pygame.K_DELETE: "delete",
         **{getattr(pygame, f"K_F{i}"): f"f{i}" for i in range(1, 13)}}

WAYS = {pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
        pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right"}


def key_name(event):
    """What tui.read_key calls this key; "" for one it doesn't know."""
    if event.key in NAMES:
        name = NAMES[event.key]
        return "" if core.BUILT and name in core.FUNCTION_KEYS else name
    typed = getattr(event, "unicode", "")
    return typed if typed.isprintable() else ""


def roomy_size():
    """A size for the plain window that leaves the taskbar and title bar visible."""
    w, h = pygame.display.get_desktop_sizes()[0]
    return round(w * .88), round(h * .85)


class Window:
    """Opens in full screen, or as a plain window of `size`. Alt+Enter switches."""

    def __init__(self, size=None):
        if os.name == "nt":             # else Windows scales it up, blurred
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption(TITLE)
        self.windowed = size or roomy_size()
        if size:
            self.display = pygame.display.set_mode(size, pygame.RESIZABLE)
        else:
            self.display = self.whole_screen()
        pygame.key.set_repeat(350, 40)
        self.keys = queue.Queue()
        self.held = set()               # the keys of WAYS that are down
        self.pulse = None               # fn(seconds, ways) before each picture, for free walking
        self.skippable = False          # a talk runs: Esc has to be held, and then comes as "skip"
        self.esc = self.esc_since = None     # Esc is down (True, or "used" once it has skipped); since when it counts
        self.closed = False
        self.frames = 0
        self._lock = threading.Lock()
        self._latest = None             # (cells, scene) from the game
        self.shown = None               # the one on the screen
        self.waiting = None             # since when the newest one isn't ready
        self.loader = None              # makes pictures ahead of time (run() starts it)
        self.change = None              # a fade to another place: {"part", "at", ...}
        self.fit()

    # ---- what tui asks of it (from the game's thread)
    def size(self):
        return self.cols, self.rows

    def present(self, screen, cells):
        scene = art.Scene(screen)
        with self._lock:
            self._latest = cells, scene
            if self.change:
                self.change["new"] = True

    def prepare(self, who, items):
        """Pictures that may be next: [(art item, (columns, rows))]. A new list
        replaces the last one from the same `who`."""
        if self.loader:
            self.loader.prepare(who, items)

    def new_place(self, loading=False):
        """The game is about to show another place: go dark first. It comes
        back once the game waits for a key there and its pictures are made.
        `loading`: a whole game is being built, so give it more time."""
        if self.loader is None:
            return
        now = time.monotonic()
        with self._lock:
            was = self.change
            if was and was["part"] == "in":      # turn around where it is
                now -= FADE - min(FADE, now - (was["at"] or now))
            if was is None or was["part"] == "in":
                self.change = {"part": "out", "at": now}
            self.change.update(new=False, settled=False, patience=LOADING if loading else PATIENCE)
        self.flush_keys()

    def start_dark(self):
        """Open with the lotus, until the first menu is there."""
        self.new_place(loading=True)
        self.change["part"] = "dark"

    def _settle(self):
        change = self.change
        if change and change["new"]:
            change["settled"] = True

    def key_ready(self):
        self._settle()
        return self.closed or not self.keys.empty()

    def next_key(self):
        self._settle()
        if self.closed:
            raise SystemExit
        return self.keys.get()

    def take_keys(self, first):
        """Empty the queue. Returns the keys from the first one in `first` on."""
        out = []
        while not self.keys.empty():
            key = self.keys.get_nowait()
            if out or key.lower() in first:
                out.append(key)
        return out

    def flush_keys(self):
        while not self.keys.empty():
            self.keys.get_nowait()

    # ---- the window's side (main thread)
    def fit(self):
        """The biggest letters that still give the game its smallest grid."""
        self.fitted = w, h = self.display.get_size()
        cw = max(5, min(w // MIN_COLS, h // (2*MIN_ROWS)))
        self.cols, self.rows = max(MIN_COLS, w // cw), max(MIN_ROWS, h // (2*cw))
        self.grid = Grid(cw)
        self.painter = art.Painter(self.grid)
        if self.loader:
            self.loader.close()
            self.loader = Loader(self.painter)
        self.left = max(0, (w - self.cols*cw) // 2)
        self.top = max(0, (h - self.rows*2*cw) // 2)
        self._latest = self.shown = self.waiting = None
        self._stale = True

    def whole_screen(self):
        """Full screen at the screen's own size, so nothing gets scaled."""
        return pygame.display.set_mode(pygame.display.get_desktop_sizes()[0], pygame.FULLSCREEN)

    def toggle_fullscreen(self):
        if self.display.get_flags() & pygame.FULLSCREEN:
            self.display = pygame.display.set_mode(self.windowed, pygame.RESIZABLE)
        else:
            self.windowed = self.display.get_size()
            self.display = self.whole_screen()
        self.fit()

    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.closed = True
            elif event.type == pygame.VIDEORESIZE:
                self.display = pygame.display.get_surface()
                if self.display.get_size() != self.fitted:   # (the game only draws again at a new size)
                    self.fit()
                self._stale = True
            elif event.type == pygame.KEYUP:
                self.held.discard(event.key)
                if event.key == pygame.K_ESCAPE:
                    self.esc = self.esc_since = None
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.held.clear()            # (it won't hear that they were let go)
                self.esc = self.esc_since = None
            elif event.type == pygame.KEYDOWN:
                if event.key in WAYS:
                    self.held.add(event.key)
                if event.key == pygame.K_RETURN and event.mod & pygame.KMOD_ALT:
                    self.toggle_fullscreen()
                    continue
                if event.key == pygame.K_ESCAPE and self.hold_esc():
                    continue
                name = key_name(event)
                if name and not self.change:     # (not meant for what comes next)
                    self.keys.put(name)

    def hold_esc(self):
        """Esc went down, or repeats. True: it is no key press for the game."""
        fresh, used = self.esc is None, self.esc == "used"
        self.esc = self.esc or True
        if fresh and self.skippable:
            self.esc_since = time.monotonic()
        return used or self.skippable

    def skipping(self):
        """How full the skip bar is, 0..1; None while there is none."""
        if self.esc_since is None or not self.skippable:
            return None
        held = time.monotonic() - self.esc_since - HOLD
        if held < 0:
            return None
        if held >= FILL:                     # (the next screen won't hear of it until they let go)
            self.esc, self.esc_since = "used", None
            self.keys.put("skip")
        return min(1, held/FILL)

    def beat(self, dt):
        """Move whoever is walking (homehud.py). Not while the picture fades."""
        pulse = self.pulse
        if pulse:
            pulse(min(.05, dt), set() if self.change else {WAYS[key] for key in self.held})

    def newest(self, now):
        """Take what the game showed last, once its pictures are made. Until
        then the one before it stays, and keeps moving."""
        with self._lock:
            latest = self._latest
        if latest is self.shown or latest is None:
            return
        if self.loader and not self.loader.ready(latest[1]):
            self.waiting = self.waiting or now
            if now - self.waiting < (self.change or {}).get("patience", PATIENCE):
                return
        self.shown, self.waiting = latest, None

    def fade(self, now):
        """How bright the picture is while the place changes: 0..1."""
        change = self.change
        if change["at"] is None:                 # (the first picture was drawn in the dark)
            change["at"] = now
        since = now - change["at"]
        if change["part"] == "out":
            if since < FADE:
                return 1 - max(0, since)/FADE
            change.update(part="dark", at=now)
            return 0
        if change["part"] == "dark":
            if change["settled"] or change["new"] and since > change["patience"]:
                self.newest(now)
                if self.waiting is None:
                    change.update(part="in", at=None)
            return 0
        if since >= FADE:
            with self._lock:
                if self.change is change:
                    self.change = None
            return 1
        self.newest(now)
        return since/FADE

    def dark(self, now):
        """Nothing to show yet: a small lotus, so that it doesn't look stuck."""
        self.display.fill(PAPER)
        since = now - self.change["at"] - SIGN_AFTER
        if since > 0:
            self.painter.sign_of_life(self.display, since)
        pygame.display.flip()
        self._stale = True

    def frame(self, now=None):
        """Draw the latest picture. Skipped when nothing moves."""
        now = time.monotonic() if now is None else now
        light = 1
        with self._lock:
            changing = self.change
        if changing:
            light = self.fade(now)
            if changing["part"] == "dark":
                self.dark(now)
                return True
            self._stale = True                   # (every frame is a bit darker or lighter)
        else:
            self.newest(now)
        if self.shown is None:
            return False
        cells, scene = self.shown
        # A frame made for the size before a resize is not worth showing.
        if len(cells) != self.rows or len(cells[0]) != self.cols:
            return False
        skip = self.skipping()
        if skip is not None:
            self._stale = True
        changed = self.grid.draw(cells)
        if not (changed or scene.hosts or self._stale):
            return False
        if self._stale or not scene.hosts:       # (a scene fills all of its grid)
            self.display.fill(PAPER)
        self._stale = False
        spot = pygame.Rect(self.left, self.top, *self.grid.surface.get_size())
        canvas = self.display.subsurface(spot.clip(self.display.get_rect()))
        if scene.hosts:
            self.painter.draw(canvas, scene, now)
        else:
            self.grid.put(canvas)
        if skip is not None:
            self.painter.skip_bar(canvas, skip)
            self._stale = True                   # (it has to go away again)
        if self.painter.shaken(self.display, now):
            self._stale = True                   # (and back to its place)
        if light < 1:
            self.display.fill((round(255*light),)*3, special_flags=pygame.BLEND_RGB_MULT)
            self.display.fill([round(v*(1-light)) for v in PAPER], special_flags=pygame.BLEND_RGB_ADD)
        pygame.display.flip()
        self.frames += 1
        return True


def run(play, size=None):
    """Open the window and run play() in it until either one ends."""
    window = Window(size)
    window.loader = Loader(window.painter)
    window.start_dark()
    turns = sys.getswitchinterval()
    sys.setswitchinterval(.001)                  # the loader gives way to the screen sooner
    core.backend = window
    failure = []

    def work():
        try:
            play()
        except SystemExit:
            pass
        except BaseException:           # shown once the window is gone
            failure.append(sys.exc_info())

    thread = threading.Thread(target=work, name="game", daemon=True)
    thread.start()
    clock = pygame.time.Clock()
    try:
        while thread.is_alive() and not window.closed:
            window.events()
            window.beat(clock.get_time() / 1000)
            window.frame()
            clock.tick(FPS)
    finally:
        window.closed = True                     # the game ends at its next key, its save finished
        thread.join(timeout=5)
        if not thread.is_alive():                # (else it would draw on in the terminal)
            core.backend = None
        window.loader.close()
        sys.setswitchinterval(turns)
        pygame.quit()
    if failure:
        _, error, trace = failure[0]
        raise error.with_traceback(trace)
