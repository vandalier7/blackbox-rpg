"""PROTOTYPE: Clest and Pine walk freely on a flat 4x4 floor. Not part of the
game yet and touches no saves. Run it with _home_walk.bat or: python home_walk.py

The walking itself is window/walk.py; try other numbers at its top."""
import math
import os
import random
import sys

try:
    import pygame
except ImportError:
    sys.exit(f"This needs pygame. Install it once with:\n\n    \"{sys.executable}\" -m pip install pygame\n")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "window"))     # walk.py alone, without the game
from walk import Walker  # noqa: E402

TILES = 4
W, H = 12, 6                                          # half a tile, in art pixels
VIEW = 150, 100                                       # the picture, in art pixels
PAPER, LEAF, EDGE = (12, 12, 14), (100, 160, 86), (62, 110, 60)
WHITE, GRAY, YELLOW = (230, 230, 232), (150, 150, 156), (246, 204, 92)
WAYS = {pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
        pygame.K_UP: (0, -1), pygame.K_w: (0, -1), pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1)}
HINTS = (("Hold arrows", "walk"), ("Tab", "switch"), ("Esc", "close"))


def spot(a, b):
    """The art pixel of a place on the floor."""
    return VIEW[0]/2 + (a-b)*W, VIEW[1]/2 - TILES*H + 6 + (a+b)*H


def dim(color, k):
    return tuple(min(255, round(v*k)) for v in color)


def floor():
    s, rng = pygame.Surface(VIEW), random.Random(4)
    s.fill(PAPER)
    x0, y0 = spot(0, 0)
    for y in range(VIEW[1]):
        for x in range(VIEW[0]):
            u, v = (x + .5 - x0)/W, (y + .5 - y0)/H
            a, b = (u+v)/2, (v-u)/2
            if 0 <= a < TILES and 0 <= b < TILES:
                c = dim(LEAF, (1.03 if (int(a)+int(b)) % 2 else .95) * rng.uniform(.97, 1.03))
                s.set_at((x, y), dim(c, .85) if a % 1 < .08 or b % 1 < .08 else c)
            else:                                     # the thick edge of the leaf
                for z in range(1, 7):
                    v = (y + .5 - z - y0)/H
                    a, b = (u+v)/2, (v-u)/2
                    if 0 <= a < TILES and 0 <= b < TILES:
                        s.set_at((x, y), dim(EDGE, 1 if u > 0 else .78))
                        break
    return s


class Prototype:
    def __init__(self, size=(1000, 700)):
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("Clest & Pine: walking prototype")
        self.display = pygame.display.set_mode(size, pygame.RESIZABLE)
        self.floor = floor()
        self.art = {n: pygame.image.load(os.path.join(HERE, "images", "portraits", n + ".png")).convert_alpha()
                    for n in ("clest", "pine")}
        self.people = [Walker("clest", 2.6, 1.6), Walker("pine", 1.4, 2.6)]
        self.played, self.time, self.rng = 0, 0., random.Random()
        self.fonts = {}

    def switch(self):
        self.people[self.played].goal, self.people[self.played].rest = None, 2.
        self.played = 1 - self.played

    def update(self, dt, right, down):
        self.time += dt
        room = TILES, TILES
        me, other = self.people[self.played], self.people[1-self.played]
        me.move(dt, right, down, room, (other,))
        other.stroll(dt, self.rng, room, (me,))

    def font(self, size, bold=False):
        if (size, bold) not in self.fonts:
            self.fonts[size, bold] = pygame.font.SysFont("cascadiamono,consolas,dejavusansmono,monospace", size, bold)
        return self.fonts[size, bold]

    def draw(self):
        d = self.display
        d.fill(PAPER)
        w, h = d.get_size()
        k = max(1, min(w//VIEW[0], (h-60)//VIEW[1]))  # whole numbers only: every pixel stays as big
        left, top = (w - VIEW[0]*k)//2, max(0, (h - 60 - VIEW[1]*k)//2)
        d.blit(pygame.transform.scale(self.floor, (VIEW[0]*k, VIEW[1]*k)), (left, top))
        for i, who in sorted(enumerate(self.people), key=lambda p: p[1].a + p[1].b):
            x, y = spot(who.a, who.b)
            x, y = left + round(x*k), top + round(y*k)
            shade = pygame.Surface((15, 7), pygame.SRCALPHA)
            pygame.draw.ellipse(shade, (0, 0, 0, 100), shade.get_rect())
            d.blit(pygame.transform.scale(shade, (15*k, 7*k)), (x - 15*k//2, y - 7*k//2))
            art = pygame.transform.flip(self.art[who.name], who.left, False)
            feet = art.get_bounding_rect().bottom
            big = pygame.transform.scale(art, (16*k, 16*k))
            y -= (feet-1)*k + round(who.lift()*2*k)
            nod = k if not who.moving and math.sin(self.time*2.2 + i*2) > .3 else 0     # breathing
            d.blit(big, (x - 8*k, y - nod), (0, 0, 16*k, (feet-3)*k))
            if nod:
                d.blit(big, (x - 8*k, y + (feet-4)*k), (0, (feet-4)*k, 16*k, k))
            d.blit(big, (x - 8*k, y + (feet-3)*k), (0, (feet-3)*k, 16*k, 19*k))
            if i == self.played:                      # a small arrow over the one you play
                for row, wide in enumerate((5, 3, 1)):
                    pygame.draw.rect(d, YELLOW, (x - wide*k//2, y + (row-5)*k - nod, wide*k, k))
        x, y = 24, h - 44
        for key, what in HINTS:
            for text, font, color in ((key, self.font(18, True), WHITE), (what, self.font(18), GRAY)):
                pic = font.render(text, True, color)
                d.blit(pic, (x, y))
                x += pic.get_width() + (10 if color == WHITE else 32)
        name = self.font(18, True).render("You are " + self.people[self.played].name.capitalize(), True, YELLOW)
        d.blit(name, (w - name.get_width() - 24, y))

    def run(self):
        clock = pygame.time.Clock()
        while True:
            dt = min(.05, clock.tick(60)/1000)
            for event in pygame.event.get():
                if event.type == pygame.QUIT or event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                    self.switch()
            held = pygame.key.get_pressed()
            ways = {way for key, way in WAYS.items() if held[key]}
            self.update(dt, sum(x for x, _ in ways), sum(y for _, y in ways))
            self.draw()
            pygame.display.flip()


if __name__ == "__main__":
    if os.name == "nt":                               # else Windows scales it up, blurred
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    Prototype().run()
