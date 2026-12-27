"""The Lotus's own menus, each on the full screen (owner, 2026-12-24).

Choice      a few big cards side by side: Skills (Active or Passive) and the
            Hearth (Consume or Seed)
BloomPanel  the Bloom: the Lotus's levels on a plant that lights up downward.
            What every level gives sits on the stem, what only one gives hangs
            left (Clest, the room) or right (Pine, the garden)
bloom_geom  where everything goes on the Bloom's page (lotus.consume_screen)

What a level gives is asked of lotus.rewards(); nothing is decided here.
"""
import math
import time

import icons
import screen_sizes
import tui
from skillweb import SkillWebView, mix

PICTURES = {"Active": "Vacuum Blade", "Passive": "Regeneration", "Consume": "Level Up", "Seed": "Sprout", "Unusual Seed": "Sprout"}

BG = SkillWebView.BG
PINK, GOLD = "#e87fb0", "#f5d56c"
DIM, SOFT, INK = "#6c6c78", "#c8c8d0", "#2a1420"
EDGE, BUD_RING, BUD = "#484c52", "#62666d", "#25292f"            # what isn't reached yet, as on the skill web
KINDS = (("skill slot", "#f1785c"), ("spell slot", "#5aa0f0"), ("Room", "#4fd6a0"), ("Garden", "#8fd65a"),
         ("Heartroot", "#c58af0"))
# reward -> its icon in images/skills, and what the Info panel says of it
GIFTS = {
    "Clest": ("Training Complete", "Spent on her attributes and her skills."),
    "Pine": ("Restore Mana", "His points are saved up. Nothing to spend them on yet."),
    "points": ("Combo Points", "On top of what every level gives."),
    "skill slot": ("Unlock Skill", "Clest can take one more skill into battle."),
    "spell slot": ("Shared Mana", "Pine can take one more spell into battle."),
    "Room": ("Reveal Door", "The room inside the Lotus grows by a tile on every side."),
    "Garden": ("Water Crops", "The garden around the hut grows by a tile on every side."),
    "Heartroot": ("Propagate", "Upgrades Craft, Rune Crucible, Enchant or Alchemy. The first unlocks Rare and the "
                               "second Epic, each making it a tile longer. The third unlocks Legendary and gives "
                               "it a new look. (Not usable yet.)"),
}


def rgb(color):
    return tuple(int(color[i:i+2], 16) for i in (1, 3, 5))


def inner(cols, rows):
    """Inside the frame that every one of these pages has."""
    x, y, w, h = screen_sizes.full(cols, rows)
    return x+1, y+1, w-2, h-2


class Choice(tui.HMenu):
    """Big cards over the whole screen. An option's label picks its picture;
    its desc and details are written on the card."""

    def __init__(self, scr, options, title, border_color="magenta", **kw):
        self.cards = []
        super().__init__(scr, 0, 0, 1, 1, options, title=title, border="double", border_color=border_color,
                         layout=screen_sizes.full, **kw)
        self.cards = [tui.Panel(scr, 0, 0, 1, 1, border="round", layout=lambda c, r, i=i: self.card_box(c, r, i))
                      for i in range(len(options))]
        self.draw()

    def card_box(self, c, r, i):
        x, y, w, h = inner(c, r)
        n = len(self.options)
        each = (w - 4 - 2*(n-1)) // n
        left = x + (w - n*each - 2*(n-1)) // 2
        return left + i*(each+2), y + 1, each, h - 2

    def draw_list(self):
        self.clear_content()
        for i, (card, option) in enumerate(zip(self.cards, self.options)):
            picked, on = i == self.index, option.enabled
            card.border = "heavy" if picked else "round"
            card.border_color = self.hl_bg if picked and on else tui.EDGE
            card.redraw_frame()
            card.clear_content()
            high = min(16, card.ih - 10)             # rows for the picture
            top = max(0, (card.ih - high - 8) // 2)
            card.art = [{"kind": "paper"}, self.picture(option, card.iw, top, high)]
            fg, bg = ((self.hl_fg, self.hl_bg) if on else ("#a4a4ae", "#34343c")) if picked else (
                None if on else tui.DISABLED, None)
            card.write(top+high+1, option.label.center(min(28, card.iw//2)), fg=fg, bg=bg, bold=True, align="center")
            row = top+high+3
            for text, color in ((option.desc, SOFT), (option.details, "gray")):
                for line in tui.wrap(text, min(44, card.iw-4)) if text else ():
                    if row < card.ih:
                        card.write(row, line, fg=color, align="center")
                    row += 1

    @staticmethod
    def picture(option, wide, top, high):
        if option.label in ("Clest", "Pine"):
            cells = icons.portrait([option.label.lower()], flip=option.label == "Pine")
            return {"kind": "portrait", "cells": cells, "big": True, "weapon": "bare",     # (two cells a pixel, one row high)
                    "x": (wide - 2*len(cells[0]))/2, "y": top + (high - 2*len(cells))/2}
        return {"kind": "icon_at", "picture": "../skills/" + PICTURES.get(option.label, option.label),
                "x": 0, "y": top, "w": wide, "h": high, "off": not option.enabled}

    def close(self):
        for card in self.cards:
            card.close()
        super().close()


def skills(scr, game, active, passive):
    """Active or Passive; either web comes back here."""
    Choice(scr, [
        tui.Option("Active", lambda: (active(), None)[1], desc="Skills she uses in battle.",
                   details="They go in her loadout."),
        tui.Option("Passive", lambda: (passive(), None)[1], desc="Always on once learned.",
                   details="They share the same Skill Points."),
    ], "Skills", border_color="yellow").run()


# ------------------------------------------------------------------ the Bloom

def bloom_geom(cols, rows):
    x, y, w, h = inner(cols, rows)
    side = max(24, min(28, w // 4))
    fed = min(11, h // 2)
    return {"frame": screen_sizes.full(cols, rows), "list": (x, y, side, h),
            "bloom": (x+side, y, w-2*side, h),
            "info": (x+w-side, y, side, h-fed), "queue": (x+w-side, y+h-fed, side, fed)}


class BloomPanel(tui.Panel):
    """progress(): (level, XP in it, XP queued). The game's own window draws
    it as a plant with icons (window/bloom.py), the terminal in the pixels of
    the skill web. run() walks along the rewards; selected is (level, place),
    where -1 and 1 are Clest's and Pine's usual ones next to the stem and
    what only that level has lies further out."""

    LEVEL = 16                               # pixels between two levels (a row of text is two)
    HEAD = 3                                 # rows above the plant
    ANCHOR = .36                             # how far down the page the Lotus's own level is
    FRAME = 1/15
    SLOWEST = .5                             # levels a second the stem grows at the least
    FLOWER = (".##...##.", "####.####", "###***###", ".#*****#.", "###***###", "####.####", ".##...##.")
    PETALS = 9                               # drifting by

    def __init__(self, scr, progress, need, rewards, points, **kw):
        self.progress, self.need, self.rewards, self.points = progress, need, rewards, points
        self.shown = None
        self.focus, self.selected, self.told = False, None, None
        self.view = 0.                       # the level in the middle, for the terminal
        self.known = {}                      # level -> its rewards
        self.drawn, self.opened = 0., None   # when; (level, when) of the flower that opened last
        self.pictured = tui.core.backend is not None
        super().__init__(scr, 0, 0, 1, 1, border=None, bg=None if self.pictured else BG, **kw)
        self.on_draw = lambda p: self.draw()
        self.shown, self.fed = self.where()
        self.view = self.shown
        if self.pictured:
            self.art, self.glass = [{"kind": "bloom", "live": self}], 0
        self.add_ticker(self.tick)
        self.draw()

    def where(self):
        """(how far the Lotus is, how far the queue would take it), in levels."""
        level, xp, more = self.progress()
        at, xp = level + xp/self.need(level), xp + more
        while xp >= self.need(level):
            xp -= self.need(level)
            level += 1
        return at, level + xp/self.need(level)

    def looking(self):
        """The level in the middle of the page."""
        return self.selected[0] if self.focus else self.shown

    def step(self, dt, now):
        """The stem runs after what the Lotus was fed. The window calls this
        for every picture. The level up sounds here, with the flower of the
        last level it reaches."""
        goal, self.fed = self.where()
        was, gap = self.shown, goal - self.shown
        self.shown = goal if gap <= dt*self.SLOWEST else min(goal, was + max(
            gap*(1 - math.exp(-dt*2.6)), dt*self.SLOWEST))
        if int(self.shown) > int(was):
            self.opened = int(self.shown), now
            if int(self.shown) == int(goal):
                tui.sfx("quest")

    def age(self, lv, now):
        """Seconds since this level's flower opened."""
        return now - self.opened[1] if self.opened and self.opened[0] == lv else 99.

    def grow(self, longest=4.):
        """Wait until the stem has come as far as the Lotus has, and a moment
        more for the flower."""
        end = time.monotonic() + longest
        while self.shown != self.where()[0] and time.monotonic() < end:
            time.sleep(self.FRAME)
        time.sleep(.9)

    def tick(self, now):
        if now - self.drawn < self.FRAME:
            return False
        if self.pictured:                    # (only the words on top are left to do)
            if self.told == self.progress():
                return False
        else:
            self.step(now - self.drawn, now)
            self.view += (self.looking() - self.view)*.3
        self.draw(now)
        return True

    # ---- the rewards and walking along them
    def gifts(self, lv):
        """{place: {name, icon, tone, lines, about}} of a level, left to right."""
        if lv not in self.known:
            gives, out = self.rewards(lv), {}
            for (who, what), place in zip(gives["usual"], (-1, 1)):
                icon, about = GIFTS[who]
                out[place] = {"name": who, "icon": icon, "tone": rgb(PINK), "lines": what.split(" · "), "about": about}
            for side, way, who in (("left", -1, "Clest"), ("right", 1, "Pine")):
                for i, line in enumerate(gives[side]):
                    kind = next((k for k in GIFTS if k in line), "points")
                    icon, about = GIFTS[kind]
                    out[way*(i+2)] = {"name": f"{who} {line}" if kind == "points" else line, "icon": icon,
                                      "tone": rgb(dict(KINDS).get(kind, GOLD)), "lines": [line], "about": about}
            self.known[lv] = dict(sorted(out.items()))
        return self.known[lv]

    def move(self, key):
        """False when there's nothing that way."""
        lv, place = self.selected
        if key in ("up", "w", "down", "s"):
            lv += 1 if key in ("down", "s") else -1
            there = self.gifts(lv) if lv > 0 else {}
            if not there:
                return False
            self.selected = lv, min(there, key=lambda p: (abs(p - place), abs(p)))
        else:
            row = list(self.gifts(lv))
            i = row.index(place) + (1 if key in ("right", "d") else -1)
            if not 0 <= i < len(row):
                return False
            self.selected = lv, row[i]
        return True

    def run(self, info):
        """Walk along the rewards until Esc, or Left at the far left."""
        self.selected = self.selected or (max(2, int(self.shown)), -1)
        self.focus = True
        try:
            while True:
                lv, place = self.selected
                gift, reached = self.gifts(lv)[place], self.shown >= lv
                with self.screen.lock:
                    info.show(gift["name"], [
                        tui.DetailLine(f"Level {lv}", value="Reached" if reached else "Not yet",
                                       value_fg=GOLD if reached else "gray"),
                        tui.DetailLine("")] + [tui.DetailLine(line) for line in gift["lines"]] + [
                        tui.DetailLine(""), tui.DetailLine(gift["about"], fg="gray")])
                    self.draw()
                    self.screen.render()
                key = tui.read_key().lower()
                if key in ("esc", "q"):
                    tui.sfx("back")
                    return
                if key in ("up", "down", "left", "right", "w", "a", "s", "d"):
                    if self.move(key):
                        tui.sfx("move")
                    elif key in ("left", "a"):
                        tui.sfx("back")
                        return
        finally:
            self.focus = False

    # ---- drawing
    def draw(self, now=None):
        if self.shown is None or self.iw < 40:
            return
        self.drawn = now = time.monotonic() if now is None else now
        self.told = self.progress()
        self.clear_content()
        if self.pictured:
            self.head()
            return
        w, high = self.iw, self.ih*2
        mid = w // 2
        top, words, dots = self.HEAD*2, [], {}
        # The page moves by whole rows, so that pixels and words keep together.
        camera = 2*round((max(1.6, self.view)*self.LEVEL - (high-top)*self.ANCHOR - top) / 2)

        def shade(y):
            """It fades out at both ends of the page."""
            return max(0., min(1., (y - top + 3)/6, (high - y)/9))

        def dot(x, y, color, k=1.):
            k *= shade(y)
            if k > .02 and 0 <= x < w and top <= y < high:
                dots[x, y] = mix(BG, color, k)

        for i in range(self.PETALS):         # petals drifting down, behind it all
            fall = now*(1.6 + i % 3) + i*37
            dot(round((i*29 + 7) % w + 3*math.sin(now*.7 + i*2)), top + int(fall) % (high-top), PINK, .22 + .06*(i % 3))

        fed = self.fed
        first = max(1, (camera + top)//self.LEVEL - 1)
        for lv in range(first, (camera + high)//self.LEVEL + 2):
            y = lv*self.LEVEL - camera
            self.stem(dot, mid, y, lv, fed, now)
            gives, reached = self.rewards(lv), self.shown >= lv
            for lines, way in ((gives["left"], -1), (gives["right"], 1)):
                if lines:
                    self.twig(dot, words, mid, y, lines, way, reached, now + lv)
            self.flower(dot, mid, y, lv, now)
            if self.focus and self.selected[0] == lv:
                place = self.selected[1]     # the corners the skill web marks its pick with
                x, r = (mid, 5) if abs(place) == 1 else (mid + (15 if place > 0 else -15), 3)
                for sx in (-r, r):
                    for sy in (-min(r, 4), min(r, 4)):
                        dot(x+sx, y+sy, "#ffffff")
            words.append((y//2, f"{lv}", mid - len(f"{lv}")//2, INK if reached else SOFT, True, y))
            for i, (who, what) in enumerate(gives["usual"]):
                left = mid - (len(what) + 6)//2
                words.append((y//2 + 2 + i, who, left, "#ffffff" if reached else "#8a8a94", True, y+4))
                words.append((y//2 + 2 + i, what, left + 6, SOFT if reached else DIM, False, y+4))
        self.burst(dot, mid, camera, now)
        self.paint(dots)
        for row, text, col, color, bold, y in words:
            if self.HEAD <= row < self.ih and shade(y) > .15:
                under = dots.get((col, row*2)) if text.isdigit() else None
                self.write(row, text, fg=mix(under or BG, color, shade(y)), bg=under or BG, bold=bold, col=col)
        self.head()

    def head(self):
        level, xp, _ = self.progress()
        self.write(0, f"The Bloom · Level {level}", fg=PINK, bold=True, align="center")
        self.write(1, f"{xp:g}/{self.need(level)} XP", fg="gray", align="center")
        side = 16
        for name, points, col in (("Clest", self.points()[0], 0), ("Pine", self.points()[1], self.iw-side)):
            self.write(0, name.center(side), bold=True, col=col)
            self.write(1, points.center(side), fg="gray", col=col)

    def stem(self, dot, mid, y, lv, fed, now):
        """From one flower's words to the next flower: light where the Lotus
        has been, a slow blink where the queue would take it, dots beyond."""
        start, end = (8 if self.rewards(lv)["usual"] else 4), self.LEVEL - 3
        for i in range(start, end):
            at = lv + (i - start + .5)/(end - start)
            if at <= self.shown:
                run = (now*22 - (lv*self.LEVEL + i)) % 64            # a light runs down it
                dot(mid, y+i, mix(PINK, "#ffffff", max(0., 1 - run/7)*.8))
            elif at <= fed:
                dot(mid, y+i, PINK, .45 + .25*math.sin(now*4))
            elif (i - start) % 2 == 0:
                dot(mid, y+i, EDGE)

    def flower(self, dot, mid, y, lv, now):
        """A bud, or open once its level is reached."""
        if self.shown < lv:
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    dot(mid+dx, y+dy, BUD_RING if max(abs(dx), abs(dy)) == 2 else BUD)
            return
        petal, heart = (GOLD, "#ffb3d2") if lv % 5 == 0 else (PINK, "#ffe3a6")
        age = now - self.opened[1] if self.opened and self.opened[0] == lv else 9
        glow = .5 + .5*math.sin(now*1.8 - lv*.9)                     # they breathe one after another
        glow = max(glow*.3, 1 - age)
        for dy, line in enumerate(self.FLOWER, -3):
            for dx, mark in enumerate(line, -4):
                if mark != "." and max(abs(dx), abs(dy)) <= 1 + age*8:
                    color = mix(petal, BG, .1*max(0, abs(dx) + abs(dy) - 3)) if mark == "#" else heart
                    dot(mid+dx, y+dy, mix(color, "#ffffff", glow*.5))

    def twig(self, dot, words, mid, y, lines, way, reached, now):
        colors = [next((c for word, c in KINDS if word in line), GOLD) for line in lines]
        for i, dx in enumerate((6, 8, 10, 12)):
            lit = max(0., 1 - ((now*1.2 - i*.22) % 3)*2)
            dot(mid + way*dx, y - (1 < i + 1 < 4), mix(GOLD, "#ffffff", lit*.7) if reached else EDGE)
        x = mid + way*15
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):            # two gifts share it, split like the web's hybrids
                color = colors[-1 if dx + dy > 0 else 0]
                if not reached:
                    color = mix(color, BG, .55 if dx or dy else .8)
                elif not (dx or dy):
                    color = mix(color, "#ffffff", .55)
                dot(x+dx, y+dy, color)
        for i, (line, color) in enumerate(zip(lines, colors)):
            col = x + 3 if way > 0 else x - 2 - len(line)
            words.append((y//2 - (len(lines) - 1) + i, line, col, color if reached else mix(color, BG, .45), False, y))

    def burst(self, dot, mid, camera, now):
        """Petals fly off a flower that has just opened."""
        if not self.opened or now - self.opened[1] > 1.2:
            return
        lv, t = self.opened[0], now - self.opened[1]
        for i in range(16):
            turn, far = i*math.tau/16 + lv, (5 + 9*t*(1 + i % 3/2))
            dot(round(mid + math.cos(turn)*far*1.3), round(lv*self.LEVEL - camera + math.sin(turn)*far + 5*t*t),
                "#ffd0e4" if i % 2 else GOLD, 1 - t/1.2)

    def paint(self, dots):
        """Two square pixels to a cell, as the skill web packs them."""
        for x, row in {(x, y//2) for x, y in dots}:
            above, below = dots.get((x, row*2), BG), dots.get((x, row*2+1), BG)
            if above == below:
                self.put(self.ix + x, self.ix + row, " ", bg=above)
            elif above == BG:
                self.put(self.ix + x, self.ix + row, "\u2584", fg=below, bg=above)
            else:
                self.put(self.ix + x, self.ix + row, "\u2580", fg=above, bg=below)
