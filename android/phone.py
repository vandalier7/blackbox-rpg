"""The game's window on a phone: keys to touch beside the picture.

Only the Android build uses this (main.py there puts Phone in place of
window.app.Window). The game gets a part of the screen as its display and
draws on it as on the PC; what is left of the screen, at both sides, holds the
keys. A touch becomes the same key event a keyboard sends."""

import cProfile
import io
import os
import pstats
import time

import pygame

from window import app, text

HERE = os.path.dirname(os.path.abspath(__file__))
TALLEST = 720                       # a sharper screen gets this many rows, scaled up: less to draw
LOOK_AT = 300, 2000                 # at these pictures, what takes the time goes into the log
LOOK = 40                           # that many pictures long
SIDE = .30                          # each side's share of the height, at least
REPEAT, EVERY = .35, .04            # a held key repeats, as on the PC
BACK, FACE, DOWN, INK = (12, 12, 12), (34, 34, 42), (78, 92, 140), (214, 214, 220)
EDGE, QUIET = (70, 70, 84), (120, 120, 132)

KEYS = {"up": pygame.K_UP, "down": pygame.K_DOWN, "left": pygame.K_LEFT, "right": pygame.K_RIGHT,
        "enter": pygame.K_RETURN, "esc": pygame.K_ESCAPE, "tab": pygame.K_TAB,
        "back": pygame.K_BACKSPACE, "space": pygame.K_SPACE}
WAYS = ("up", "down", "left", "right")
SHOWN = {"enter": "Enter", "esc": "Esc", "tab": "Tab", "back": "Del", "space": "Space",
         "abc": "ABC", "pad": "Arrows", "shift": "Aa"}
LETTERS = (("12345", "qwert", "asdfg", "zxcvb"), ("67890", "yuiop", "hjkl'", "nm,.?"))


def font(self, bold=False, scale=1.0):
    """text.Grid.font with the font that comes with the app."""
    key = bold, scale
    if key not in self.fonts:
        path = os.path.join(HERE, "fonts", f"CascadiaMono-{'Bold' if bold else 'Regular'}.ttf")
        size = max(6, round(self.ch * scale))
        made = pygame.font.Font(path, size)
        while size > 6 and (made.size("M")[0] > self.cw * scale or
                            made.get_height() > self.ch * scale * 1.1):
            size -= 1
            made = pygame.font.Font(path, size)
        self.fonts[key] = made
    return self.fonts[key]


text.Grid.font = font


class Phone(app.Window):
    def __init__(self, size=None):
        self.page = "pad"
        self.upper = False
        self.fingers = {}               # finger -> [key, when it repeats next]
        self.buttons = {}               # key -> its rect
        self.dirty = True
        self.fonts = {}
        self.speed = [time.monotonic(), 0, 0., 0.]     # since when; pictures, seconds spent, the slowest
        self.speed_text = ""
        self.pictures = 0
        self.watch = None               # the profiler, while it runs
        self.told = 0                   # when the speed went into the log last
        super().__init__(None)
        pygame.key.set_repeat(0)        # (held keys repeat here)

    # ---- the screen and its parts
    def whole_screen(self):
        w, h = pygame.display.get_desktop_sizes()[0]
        w, h = max(w, h), min(w, h)     # (it may not have turned yet)
        if h > TALLEST:
            w, h = round(w * TALLEST / h), TALLEST
        try:
            self.real = pygame.display.set_mode((w, h), pygame.FULLSCREEN | pygame.SCALED)
        except pygame.error:
            self.real = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            w, h = self.real.get_size()
        side = round(h * SIDE)
        cw = max(5, min((w - 2*side) // app.MIN_COLS, h // (2*app.MIN_ROWS)))
        wide = min(w - 2*side, max(app.MIN_COLS*cw, round(h * 1.5)))
        self.side = (w - wide) // 2
        self.lay_out()
        print(f"window {w}x{h}, game {wide}x{h}, {pygame.display.get_driver()}")
        return self.real.subsurface((self.side, 0, wide, h))

    def toggle_fullscreen(self):
        pass

    def lay_out(self):
        w, h = self.real.get_size()
        side, gap = self.side, 8
        lefts, rights = (0, side), (w - side, side)
        self.buttons = {}

        def put(name, part, x, y, wide, high):
            self.buttons[name] = pygame.Rect(round(part[0] + x + gap/2), round(y + gap/2),
                                             round(wide - gap), round(high - gap))
        if self.page == "pad":
            a = side / 3
            y = h - 3*a - h*.06
            put("up", lefts, a, y, a, a)
            put("left", lefts, 0, y + a, a, a)
            put("right", lefts, 2*a, y + a, a, a)
            put("down", lefts, a, y + 2*a, a, a)
            put("abc", lefts, 0, h*.10, side, h*.12)
            put("esc", rights, 0, h*.10, side, h*.16)
            put("tab", rights, 0, h*.30, side, h*.14)
            put("enter", rights, 0, h - side - h*.06, side, side)
        else:
            a, high = side / 5, h * .15
            for part, rows in zip((lefts, rights), LETTERS):
                for i, row in enumerate(rows):
                    for j, ch in enumerate(row):
                        put(ch, part, j*a, h*.08 + i*high, a, high)
            y = h*.08 + 4*high
            put("shift", lefts, 0, y, side, high)
            put("pad", lefts, 0, y + high, side, high)
            put("space", rights, 0, y, side*.6, high)
            put("back", rights, side*.6, y, side*.4, high)
            put("esc", rights, 0, y + high, side*.4, high)
            put("enter", rights, side*.4, y + high, side*.6, high)
        self.dirty = True

    def small(self, size):
        if size not in self.fonts:
            self.fonts[size] = pygame.font.Font(os.path.join(HERE, "fonts", "CascadiaMono-Regular.ttf"), size)
        return self.fonts[size]

    def draw_keys(self):
        w, h = self.real.get_size()
        self.real.fill(BACK, (0, 0, self.side, h))
        self.real.fill(BACK, (w - self.side, 0, self.side, h))
        held = {key for key, _ in self.fingers.values()}
        for name, rect in self.buttons.items():
            pygame.draw.rect(self.real, DOWN if name in held or name == "shift" and self.upper else FACE,
                             rect, border_radius=14)
            pygame.draw.rect(self.real, EDGE, rect, 2, border_radius=14)
            if name in WAYS:
                r = rect.w * .24
                x, y = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[name]
                cx, cy = rect.center
                pygame.draw.polygon(self.real, INK, ((cx + x*r, cy + y*r), (cx - x*r + y*r, cy - y*r + x*r),
                                                     (cx - x*r - y*r, cy - y*r - x*r)))
                continue
            words = SHOWN.get(name, name.upper() if self.upper and len(name) == 1 else name)
            size = min(round(h * .035), max(12, round(rect.w * 1.5 / max(2, len(words)))))
            face = self.small(size).render(words, True, INK)
            self.real.blit(face, face.get_rect(center=rect.center))
        if self.speed_text:
            face = self.small(max(12, round(h * .017))).render(self.speed_text, True, QUIET)
            self.real.blit(face, (10, round(h * .03)))

    # ---- touches
    def key_at(self, x, y):
        for name, rect in self.buttons.items():
            if rect.inflate(8, 8).collidepoint(x, y):
                return name
        if self.page == "pad":              # a thumb between two arrows means the nearer one
            cx, cy = self.buttons["up"].centerx, self.buttons["left"].centery
            dx, dy = x - cx, y - cy
            if max(abs(dx), abs(dy)) < self.side * .55 and max(abs(dx), abs(dy)) > 8:
                return ("right" if dx > 0 else "left") if abs(dx) > abs(dy) else ("down" if dy > 0 else "up")
        return None

    def send(self, name, down):
        if name in ("abc", "pad", "shift"):
            return
        typed = " " if name == "space" else name if len(name) == 1 else ""
        if self.upper:
            typed = typed.upper()
        key = KEYS.get(name) or ord(name)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP,
                                             key=key, unicode=typed, mod=0, scancode=0))

    def touch(self, finger, x, y):
        name = self.key_at(x, y)
        if name is None:
            return
        self.dirty = True
        if name in ("abc", "pad"):
            self.let_go()
            self.page = "abc" if name == "abc" else "pad"
            self.lay_out()
            return
        if name == "shift":
            self.upper = not self.upper
        self.fingers[finger] = [name, time.monotonic() + REPEAT]
        self.send(name, True)

    def slide(self, finger, x, y):
        """A thumb that moves to another arrow presses that one instead."""
        was = self.fingers.get(finger)
        if was and was[0] in WAYS and self.page == "pad":
            name = self.key_at(x, y)
            if name in WAYS and name != was[0]:
                self.lift(finger)
                self.touch(finger, x, y)

    def lift(self, finger):
        was = self.fingers.pop(finger, None)
        if was:
            self.dirty = True
            self.send(was[0], False)

    def let_go(self):
        for finger in list(self.fingers):
            self.lift(finger)

    def events(self):
        w, h = self.real.get_size()
        for event in pygame.event.get((pygame.FINGERDOWN, pygame.FINGERUP, pygame.FINGERMOTION,
                                       pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION,
                                       pygame.VIDEORESIZE)):
            if event.type == pygame.FINGERDOWN:
                self.touch(event.finger_id, event.x*w, event.y*h)
            elif event.type == pygame.FINGERMOTION:
                self.slide(event.finger_id, event.x*w, event.y*h)
            elif event.type == pygame.FINGERUP:
                self.lift(event.finger_id)
            elif event.type == pygame.VIDEORESIZE:
                self._stale = self.dirty = True
            elif getattr(event, "touch", False):
                pass                                # (the same touch again, as a mouse)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.touch("mouse", *event.pos)
            elif event.type == pygame.MOUSEMOTION and "mouse" in self.fingers:
                self.slide("mouse", *event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.lift("mouse")
        if pygame.event.peek(pygame.WINDOWFOCUSLOST):
            self.let_go()
        for event in pygame.event.get((pygame.KEYDOWN, pygame.KEYUP)):
            if event.key == pygame.K_AC_BACK:       # the phone's own back button is Esc
                event = pygame.event.Event(event.type, key=pygame.K_ESCAPE, unicode="", mod=0, scancode=0)
            pygame.event.post(event)
        now = time.monotonic()
        for held in self.fingers.values():
            if now >= held[1] and held[0] != "shift":
                held[1] = now + EVERY
                self.send(held[0], True)
        super().events()

    # ---- pictures
    def frame(self, now=None):
        dirty = self.dirty
        if dirty:
            self.dirty = False
            self.draw_keys()
            self._stale = True
        began = time.monotonic()
        if self.watch is None and self.pictures in LOOK_AT:
            self.watch = cProfile.Profile()
        if self.watch:
            self.watch.enable()
        try:
            drawn = super().frame(now)
        finally:
            if self.watch:
                self.watch.disable()
        ended = time.monotonic()
        if dirty and not drawn:
            pygame.display.flip()
        speed = self.speed
        if drawn:
            self.pictures += 1
            if self.watch and self.pictures - LOOK in LOOK_AT:
                self.report()
            speed[1] += 1
            speed[2] += ended - began
            speed[3] = max(speed[3], ended - began)
        if ended - speed[0] >= 1:
            if speed[1]:
                self.speed_text = (f"{speed[1]/(ended - speed[0]):.0f} fps "
                                   f"{1000*speed[2]/speed[1]:.0f}/{1000*speed[3]:.0f} ms")
                self.dirty = True
                if ended - self.told >= 10:
                    self.told = ended
                    self.note(f"speed: {self.speed_text}")
            self.speed = [ended, 0, 0., 0.]
        return drawn

    def report(self):
        words = io.StringIO()
        pstats.Stats(self.watch, stream=words).sort_stats("tottime").print_stats(25)
        self.watch = None
        self.note(f"what {LOOK} pictures took:\n{words.getvalue()}")

    @staticmethod
    def note(words):
        """Into the log file, if there is one (main.py's note, without needing main.py)."""
        try:
            with open(os.environ["CLEST_LOG"], "a", encoding="utf-8") as f:
                f.write(words + "\n")
        except (KeyError, OSError):
            pass


def choose(options):
    """Big buttons, one for each option. Returns the number of the one tapped, None for the back button."""
    pygame.display.init()
    pygame.font.init()
    w, h = pygame.display.get_desktop_sizes()[0]
    w, h = max(w, h), min(w, h)
    if h > TALLEST:
        w, h = round(w * TALLEST / h), TALLEST
    screen = pygame.display.set_mode((w, h), pygame.FULLSCREEN | pygame.SCALED)
    face = pygame.font.Font(os.path.join(HERE, "fonts", "CascadiaMono-Bold.ttf"), round(h * .045))
    wide, high, gap = round(w * .34), round(h * .28), round(w * .03)
    left = (w - len(options)*wide - (len(options)-1)*gap) // 2
    boxes = [pygame.Rect(left + i*(wide+gap), (h-high)//2, wide, high) for i in range(len(options))]
    pressed = None

    def draw():
        screen.fill(BACK)
        for i, (words, box) in enumerate(zip(options, boxes)):
            pygame.draw.rect(screen, DOWN if i == pressed else FACE, box, border_radius=round(h * .02))
            pygame.draw.rect(screen, EDGE, box, 2, border_radius=round(h * .02))
            pic = face.render(words, True, INK)
            screen.blit(pic, pic.get_rect(center=box.center))
        pygame.display.flip()

    draw()
    pygame.event.clear()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or event.type == pygame.KEYDOWN and event.key in (pygame.K_AC_BACK, pygame.K_ESCAPE):
                return None
            at = None
            if event.type in (pygame.FINGERDOWN, pygame.FINGERUP):
                at = event.x*w, event.y*h
            elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and not getattr(event, "touch", False):
                at = event.pos
            if at:
                there = next((i for i, box in enumerate(boxes) if box.collidepoint(at)), None)
                if event.type in (pygame.FINGERDOWN, pygame.MOUSEBUTTONDOWN):
                    pressed = there
                elif there is not None and there == pressed:
                    return there
                else:
                    pressed = None
            draw()
        pygame.time.wait(15)


def show_error(words):
    """The error on the screen, to take a screenshot of. A tap closes it."""
    pygame.display.init()
    pygame.font.init()
    w, h = pygame.display.get_desktop_sizes()[0]
    w, h = max(w, h), min(w, h)
    if h > TALLEST:
        w, h = round(w * TALLEST / h), TALLEST
    screen = pygame.display.set_mode((w, h), pygame.FULLSCREEN | pygame.SCALED)
    size = round(h * .028)
    face = pygame.font.Font(os.path.join(HERE, "fonts", "CascadiaMono-Regular.ttf"), size)
    fits = (w - 120) // face.size("M")[0]
    lines = []
    for line in words.rstrip().split("\n"):
        lines += [line[i:i + fits] for i in range(0, len(line), fits)] or [""]
    high = face.get_linesize()
    room = (h - 80) // high - 4
    lines = ["The game stopped because of this error. Please take a screenshot and send it.",
             "Your last save is safe. Tap to close.", ""] + lines[-room:]
    screen.fill(BACK)
    for i, line in enumerate(lines):
        screen.blit(face.render(line, True, (255, 190, 120) if i < 2 else INK), (60, 40 + i*high))
    pygame.display.flip()
    began = time.monotonic()
    pygame.event.clear()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type in (pygame.FINGERUP, pygame.MOUSEBUTTONUP, pygame.KEYUP) and time.monotonic() - began > 1.5:
                return
            if event.type in (pygame.VIDEORESIZE, pygame.WINDOWFOCUSGAINED):
                pygame.display.flip()
        pygame.time.wait(50)
