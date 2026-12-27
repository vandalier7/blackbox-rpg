"""The saves on the first menu, drawn: a card for each with the scenery of its
patch and Clest in it. testcontent/slotmenu.py says what is on them and where."""
import math

import pygame

import icons
from . import hats, moves, wield
from .front import DARK, EDGE, GOLD, INK, KEY, MUTED, OFF, OFF_EDGE, RING, Front
from .land import TINT, Pixels, drifting
from .text import PAPER

PINK = (246, 170, 206)
FOOT = 6.8                                   # rows of words under the picture
FEET = 6                                     # art pixels of ground under Clest
RESTING = .66                                # how bright a card is that isn't picked
TITLE = 2.6


class Slots:
    def __init__(self, painter):
        self.painter, self.grid = painter, painter.grid
        self.front = Front(painter)          # (its letters, icons and boxes)

    # ---- sizes
    def px(self):
        """Bigger pixels than in the game: she is what matters here."""
        return max(1, round(self.grid.cw * .7))

    def room(self, card):
        """The picture's size in its own pixels."""
        cw, px = self.grid.cw, self.px()
        _, _, w, h = card["box"]
        return -(-round(w*cw) // px), -(-round((h-FOOT)*2*cw) // px)

    # ---- ahead of time (loading.py)
    def sign(self, item, size):
        return ("slots", size, *((c["patch"], c["look"], c["city"], *self.room(c)) for c in item["cards"] if c["state"] == "saved"))

    def prepare(self, item, size):
        for card in item["cards"]:
            if card["state"] == "saved":
                self.scenery(card)
                yield

    def scenery(self, card):
        w, h = self.room(card)
        return self.painter.lands.scene(card["patch"], card, w, h, 1)

    # ---- one save
    def clest(self, p, card, x, y, now):
        """As that save left her, with her feet at (x, y)."""
        light = [(1+k)/2 for k in TINT[card["look"]]]
        with hats.wearing(card["hat"]):
            s = wield.body("Barehanded", self.painter.picture(icons.portrait(["clest"]), 1)[0])
        s.fill([round(255*k) for k in light] + [255], special_flags=pygame.BLEND_RGBA_MULT)
        body = s.get_bounding_rect()
        feet, w = body.bottom, s.get_width()
        shade = pygame.Surface((17, 7), pygame.SRCALPHA)
        pygame.draw.ellipse(shade, (0, 0, 0, 110), shade.get_rect())
        p.s.blit(shade, (x - w//2 + body.centerx - 8, y-5))
        x, y = x - w//2, y - feet
        name, shape = moves.rest(card["weapon"]) or (None, None)
        with wield.around(p.s, name, x, y, 1, False, light, shape=shape, room=moves.ROOM):
            up = math.sin(now*2.2 + card["slot"]) > .3       # breathing: only the head moves
            p.s.blit(s, (x, y-up), (0, 0, w, feet-3))
            p.s.blit(s, (x, y+feet-4), (0, feet-4, w, 4))

    def picture(self, target, box, card, now):
        p, px = Pixels(*self.room(card)), self.px()
        p.s.blit(self.scenery(card), (0, 0))
        drifting(p, card["patch"], card["look"], now)
        self.clest(p, card, p.w//2, p.h - FEET, now)
        target.blit(pygame.transform.scale(p.s, (p.w*px, p.h*px)), box, (0, 0, *box.size))

    def card(self, target, area, card, waiting, now, dt):
        cw, put = self.grid.cw, self.front.put
        box = self.front.box(area, card["box"])
        light = self.painter.ease(("slot", card["slot"]), 1 if card["picked"] else RESTING, dt, 12)
        pygame.draw.rect(target, DARK, box)
        middle = box.centerx
        if card["state"] == "saved":
            view = pygame.Rect(box.x, box.y, box.w, box.h - round(FOOT*2*cw))
            old = target.get_clip()
            target.set_clip(view.clip(old))
            self.picture(target, view, card, now)
            target.set_clip(old)
            y, room = view.bottom, box.w - 3*cw
            words, flower = self.front.text(f"Lotus Lv {card['lotus']}", PINK, 1.9), self.front.icon("lotus", PINK)
            x = middle - (flower.get_width() + cw + words.get_width())//2
            target.blit(flower, flower.get_rect(midleft=(x, y + round(3.4*cw))))
            target.blit(words, words.get_rect(midleft=(x + flower.get_width() + cw, y + round(3.4*cw))))
            put(target, f"{card['place']} · {card['time']}", INK, (middle, y + round(7.6*cw)), 1.05, side="center", fit=room)
            if waiting or not card["picked"]:    # (else its small menu lies there)
                put(target, f"Saved {card['saved']}", MUTED, (middle, y + round(10.9*cw)), .92, False, "center", room)
        else:
            empty = card["state"] == "empty"
            put(target, "Empty" if empty else "Incomplete save", MUTED, (middle, box.centery - cw), 1.5, side="center")
            put(target, "Start a new game here" if empty else "It can't be shown", OFF, (middle, box.centery + round(2*cw)), .97, False, "center")
        put(target, f"Slot {card['slot']}", INK, (box.x + round(1.2*cw), box.y + cw), 1.2, side="topleft", outline=True)
        if light < 1:
            self.painter.pane(target, tuple(box), 1-light)
        if card["picked"]:
            pygame.draw.rect(target, RING, box.inflate(cw, cw), max(2, round(cw/3)))
        pygame.draw.rect(target, GOLD if card["picked"] else EDGE if card["state"] == "saved" else OFF_EDGE, box, max(1, round(cw/5)))

    # ---- all of it
    def draw(self, target, area, item, now, dt):
        cw = self.grid.cw
        target.fill(PAPER, area)
        x, y, _, _ = self.front.box(area, (*item["title_at"], 0, 0))
        self.front.put(target, item["title"], GOLD, (x, y), TITLE, side="center")
        for card in item["cards"]:
            self.card(target, area, card, item["waiting"], now, dt)
        for button in item["buttons"]:
            box = self.front.box(area, button["box"])
            self.front.button(target, box, EDGE, button["picked"])
            self.front.put(target, button["label"], DARK if button["picked"] else INK, box.center, 1.05, side="center")
        if item["waiting"]:
            pieces = [(self.front.text(words, INK if key else MUTED, .92, key), key) for words, key in
                      (("Arrows", True), ("move", False), ("Enter", True), ("pick", False), ("Esc", True), ("quit", False))]
            x, y, _, _ = self.front.box(area, (*item["keys_at"], 0, 0))
            x -= (sum(s.get_width() for s, _ in pieces) + round((3*1.6 + 3*.8 + 2*2.2)*cw)) // 2
            for s, key in pieces:
                if key:
                    plate = pygame.Rect(x, y - round(1.15*cw), s.get_width() + round(1.6*cw), round(2.3*cw))
                    pygame.draw.rect(target, KEY, plate, border_radius=round(cw*.4))
                    target.blit(s, s.get_rect(center=plate.center))
                    x = plate.right + round(.8*cw)
                else:
                    target.blit(s, s.get_rect(midleft=(x, y)))
                    x += s.get_width() + round(2.2*cw)
