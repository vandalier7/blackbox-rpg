"""The camp menu in the game's own window (demo.py): the camp as a place.

Clest and Pine by their fire on the patch they camp on, at the hour it is, and
one card with a picture for each thing to do. The options themselves come from
fatten.camp_screen, which also keeps the plain list for the terminal.
"""
import tui
import icons
from testcontent import mainhud
from testcontent.battlehud import BEHIND, HP_EMPTY, POWER, patch_ground

# Pictures from images/skills, by option.
PICTURES = {"Cook": "Simmer", "Craft": "Forge", "Rest": "Camp at Night",
            "Extend Fire": "Light Campfire"}
CARD_H = 9
FIRE_TEXT = "#f0b45a"
SCENE_LIGHT = .85            # 1: the place picture as bright as on the main screen
FIRE_LIGHT = {"day": .22}    # how much light the fire gives; .5 at any other time
PLACE_LIGHT = 1.4            # the same two for the patch they are on
PLACE_FIRE = {"day": .4, "dawn": .8, "dusk": .8}


class CampMenu(tui.HMenu):
    """A row of cards under the scene, over the left and middle panels."""

    def __init__(self, gs, options):
        self.gs = gs
        self.scene, self.cards = None, []
        self.shown = None
        self.cells = {"clest": icons.portrait(["clest"]),
                      "pine": icons.portrait(["pine"], flip=True)}
        self.box = lambda c, r: gs._cols(c, r)["map"]
        super().__init__(gs.scr, 0, 0, 1, 1, options, border="round", border_color="yellow",
                         title="Camp · " + gs.patch.title.split(" · ")[-1],
                         desc_panel=gs.info, layout=self.box)
        self.scene = tui.Panel(gs.scr, 0, 0, 1, 1, border=None, layout=self.scene_box,
                               on_draw=self.draw_scene)
        self.scene.glass = 0
        self.cards = [tui.Panel(gs.scr, 0, 0, 1, 1, border="round",
                                layout=lambda c, r, i=i: self.card_box(c, r, i))
                      for i in range(len(self.options))]
        self.index = min(gs.hud.get("camp_choice", 0), len(self.options) - 1)
        self.scene.add_ticker(self.tick)
        self.draw()

    # ---- where things go
    def scene_box(self, c, r):
        x, y, w, h = self.box(c, r)
        return x + 1, y + 1, w - 2, h - 2 - CARD_H

    def card_box(self, c, r, i):
        x, y, w, h = self.box(c, r)
        n = len(self.options)
        each = (w - 3) // n                  # (with the gap after it)
        left = x + 1 + (w - 2 - (each * n - 1)) // 2
        return left + i * each, y + h - 1 - CARD_H, each - 1, CARD_H

    def above(self, c, r, w, h):
        """Small boxes (how much wood, resting) go in the sky, not on a face."""
        x, y, sw, sh = self.scene_box(c, r)
        return x + max(0, (sw - w) // 2), y + max(1, (sh - 10 - h) // 2)

    def run(self):
        gs = self.gs
        gs.place_center = self.above
        try:
            return super().run()
        finally:
            del gs.place_center               # (the usual place again)

    # ---- drawing
    def draw_list(self):
        if self.cards:
            self.gs.hud["camp_choice"] = self.index
        for i, (card, option) in enumerate(zip(self.cards, self.options)):
            picked = i == self.index
            card.border = "heavy" if picked else "round"
            card.border_color = self.hl_bg if picked and option.enabled else tui.EDGE
            card.redraw_frame()
            row = card.ih - 1
            fg, bg = mainhud.TEXT if option.enabled else tui.DISABLED, None
            if picked:
                fg, bg = (self.hl_fg, self.hl_bg) if option.enabled else ("#a4a4ae", "#34343c")
                card.write(row, " " * card.iw, bg=bg)
            card.write(row, option.label, fg=fg, bg=bg, bold=picked, align="center")
            card.art = [{"kind": "paper"},
                        {"kind": "icon_at", "picture": "../skills/" + PICTURES[option.label],
                         "x": 0, "y": 0, "w": card.iw, "h": row, "off": not option.enabled}]

    def stamp(self):
        g = self.gs.game
        return g.time_text(), g.camp_time(), [list(who.stats.values()) for who in (g.clest, g.pine)]

    def draw_scene(self, p):
        g, gs = self.gs.game, self.gs
        self.shown = self.stamp()
        p.clear_content()
        look = mainhud.LOOKS.get(g.stage(), "day")
        fire = gs.camp_frames()[0]
        ground = p.ih - 3.2                  # the row their feet are on
        middle = (p.iw - len(fire[0])) / 2
        place = patch_ground(g)
        if place:                            # the patch they camp on
            back = {"kind": "arena", "patch": place, "look": look, "light": PLACE_LIGHT, "top": 0, "rows": p.ih,
                    "horizon": min(p.ih * .55, ground - BEHIND),
                    "fire": (p.iw / 2, ground - .5, PLACE_FIRE.get(look, 1))}
        else:
            back = {"kind": "field", "look": look, "bright": SCENE_LIGHT, "horizon": p.ih * .5,
                    "fire": (p.iw / 2, ground - 1.5, FIRE_LIGHT.get(look, .5))}
        art = [back,
               {"kind": "sprite", "who": "campfire", "cells": fire, "x": middle,
                "y": ground - len(fire) + .4, "phase": 0, "still": True}]
        for who, x, phase in ((g.clest, middle - 19, 0), (g.pine, middle + len(fire[0]) + 3, 2)):
            name = who.name.lower()
            art.append({"kind": "sprite", "who": name, "cells": self.cells[name],
                        "x": x, "y": ground - 8, "phase": phase, "weapon": "rest"})
            bars = [(stat, now / max(1, most), mainhud.hp_color(who) if stat == "HP" else POWER[stat][0],
                     HP_EMPTY if stat == "HP" else POWER[stat][1])
                    for stat, (now, most) in who.stats.items()]
            art.append({"kind": "meter", "who": name + " at camp", "x": x + 3, "y": ground + .3,
                        "w": 10, "bars": bars})
        p.art = art
        p.write(0, g.time_text(), fg="white", bold=True, align="center")
        p.write(p.ih - 1, f"Fire: {g.camp_time()}", fg=FIRE_TEXT, bold=True, align="center")

    def tick(self, now):
        """The fire burns; the sky and the bars follow a rest."""
        changed = self.shown != self.stamp()
        if changed:
            self.draw_scene(self.scene)
        frames = self.gs.camp_frames()
        fire = self.scene.art[1]
        cells = frames[int(now * 10) % len(frames)]
        if fire["cells"] is not cells:
            fire["cells"] = cells
            changed = True
        return changed

    def close(self):
        for p in (self.scene, *self.cards):
            p.close()
        super().close()
