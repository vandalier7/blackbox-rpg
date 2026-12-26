"""The world map: every area you know as small tilted blocks, fitted together.

An item: {"kind": "world", "key": changes when the cells do,
  "cells": {(x, y): (patch kind or None for rock, explored 0..1, place, lotus)},
  "selected": place, "places": {name: [cells]}, "you": (x, y) or None}
"""
import math
import random

import pygame

from .land import GROUND, LEGEND_H, PICK, Pixels, TINT, dim, mix
from .loading import Shelf
from .places import small
from .text import PAPER

HALF_W, HALF_H, DEPTH = 5, 3, 4
RISE = {"trees": 1, "thicket": 1, "crag": 2, "pond": -1, "tidepool": -1, "bog": -1, "magma": -1}
ROCK = (92, 90, 90)
OTHERS = .7                  # how bright the areas are that aren't picked
ROOM = 6                     # rows above a block for what stands on it
AIM = 7                      # how fast the view goes to the picked area

TREE = small((".g.", "ggd", "ggd", ".t."), {"g": (62, 124, 70), "d": (40, 88, 50), "t": (92, 66, 48)})
HUT = small((".r.", "rrr", "wwd"), {"r": (176, 86, 62), "w": (190, 158, 114), "d": (128, 104, 76)})
SPIKE = small((".l.", ".ld", "lld"), {"l": (158, 154, 148), "d": (96, 92, 90)})
THINGS = {"trees": TREE, "village": HUT, "house": HUT, "stilts": HUT, "crag": SPIKE,
          "thicket": small((".g.", "ggd"), {"g": (92, 122, 56), "d": (56, 76, 36)}),
          "mushroom": small((".p.", "ppp", ".s."), {"p": (184, 104, 190), "s": (212, 196, 200)}),
          "obsidian": small(("l..", "ld.", "ldl"), {"l": (134, 112, 176), "d": (58, 46, 78)}),
          "stones": small(("a.a", "a.a"), {"a": (196, 192, 212)}),
          "magma": small(("oy.", ".oy"), {"o": (240, 112, 40), "y": (255, 204, 96)}),
          "vent": small(("yyy", "ydy"), {"y": (228, 210, 108), "d": (84, 70, 38)}),
          "ash": small(("k", "k"), {"k": (40, 34, 34)}),
          "reeds": small(("r.r", "g.g"), {"r": (132, 92, 56), "g": (166, 168, 86)}),
          "meadow": small(("w..", "..p"), {"w": (232, 226, 206), "p": (222, 150, 162)}),
          "glade": small(("w..", "..w"), {"w": (246, 244, 226)}),
          "heath": small(("h.h",), {"h": (206, 140, 184)}),
          "pond": small(("ww.", ".ww"), {"w": (104, 158, 214)}),
          "tidepool": small(("ww.", ".ww"), {"w": (82, 178, 172)}),
          "dunes": small((".ll", "l.."), {"l": (236, 212, 148)})}


class Atlas:
    def __init__(self, painter):
        self.painter, self.made = painter, Shelf(12)
        self.blocks = {}

    @staticmethod
    def top(x, y):
        return (x-y)*HALF_W, (x+y)*HALF_H

    def block(self, p, x, y, kind, light, rich, cell=(0, 0)):
        """One patch. (x, y): the far corner of its top. Alike ones are drawn
        once, in a few variants, so that a big world is quick to show."""
        key = kind, round(light, 1), round(rich, 1), (cell[0]*7 + cell[1]*3) % 5
        s = self.blocks.get(key)
        if s is None:
            tile = Pixels(HALF_W*2 + 1, ROOM + HALF_H*2 + DEPTH + 3, True)
            self.draw_block(tile, HALF_W, ROOM, *key)
            s = self.blocks[key] = tile.s
        p.s.blit(s, (x - HALF_W, y - ROOM))

    def draw_block(self, p, x, y, kind, light, rich, seed):
        rng = random.Random(f"{kind} {seed}")
        base = GROUND.get(kind, ROCK)

        def put(a, b, c):
            grey = sum(c) / 3
            p.put(a, b, dim(mix((grey,)*3, c, rich), light))
        for a in range(-HALF_W, HALF_W + 1):
            e = round(HALF_H * (1 - abs(a)/HALF_W))
            for q in range(DEPTH + 2):
                put(x+a, y+HALF_H+e+q, dim((96, 72, 52) if q > 1 else base, .5 if a < 0 else .72))
            for q in range(-e, e+1):
                put(x+a, y+HALF_H+q, dim(base, 1.12 if q == -e else rng.choice((.94, 1, 1, 1.05))))
        if kind in THINGS:
            THINGS[kind](put, x, y + HALF_H + 1, rng)

    def build(self, item, look):
        """The whole known world on one surface."""
        cells, picked = item["cells"], item["selected"]
        spots = [self.top(*cell) for cell in cells]
        left, up = min(s[0] for s in spots) - HALF_W - 3, min(s[1] for s in spots) - 14
        w = max(s[0] for s in spots) + HALF_W + 4 - left
        h = max(s[1] for s in spots) + HALF_H*2 + DEPTH + 8 - up
        p, mine = Pixels(w, h, True), Pixels(w, h, True)
        for cell in sorted(cells, key=lambda c: (c[0]+c[1], c[0])):
            kind, explored, place, _ = cells[cell]
            x, y = self.top(*cell)
            x, y = x-left, y-up - RISE.get(kind, 0) - (2 if place == picked else 0)
            if place is None:
                self.block(p, x, y+2, None, .3, .3, cell)
                continue
            light = (.62 + .38*explored) * (1 if place == picked else OTHERS)
            self.block(p, x, y, kind, light, .5 + .5*explored, cell)
            if place == picked:
                self.block(mine, x, y, kind, 1, 1, cell)
        tint = tuple(round(255*(k + 1)/2) for k in TINT[look]) + (255,)     # the hour, but gently
        p.s.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
        shape = pygame.mask.from_surface(mine.s)
        ring = pygame.mask.Mask((w, h))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ring.draw(shape, (dx, dy))
        ring.erase(shape, (0, 0))
        ring.to_surface(p.s, setcolor=(*PICK, 255), unsetcolor=None)
        return p.s, left, up

    def sign(self, item, size=None):
        return "world", item["key"], item["selected"], item["look"]

    def whole(self, item):
        key = self.sign(item)
        return self.made.get(key) or self.made.put(key, self.build(item, item["look"]))

    def prepare(self, item, size):
        self.whole(item)
        yield

    def draw(self, target, area, item, now, dt):
        from .land import Land
        painter = self.painter
        px, ch = max(1, painter.grid.cw // 2), painter.grid.ch
        below = pygame.Rect(area.x, area.bottom - LEGEND_H*ch, area.w, LEGEND_H*ch)
        area = pygame.Rect(area.x, area.y, area.w, area.h - below.h)
        if painter.lands is None:
            painter.lands = Land(painter)
        s, left, up = self.whole(item)
        w, h = area.w // px, area.h // px
        p = Pixels(w + 1, h + 1)
        p.s.fill(PAPER)
        spots = [self.top(*cell) for cell in item["places"].get(item["selected"]) or item["cells"]]
        aim = []
        for size, whole, start, values in ((w, s.get_width(), left, [a for a, _ in spots]),
                                           (h, s.get_height(), up, [b for _, b in spots])):
            if whole <= size:
                aim.append((size - whole)/2 - start)
            else:                            # follow the pick, but stay on the map
                middle = (min(values) + max(values))/2
                aim.append(min(-start + 4, max(size - whole - start - 4, size/2 - middle)))
        ox, oy = (round(painter.ease(("atlas", item["who"], axis), v, dt, AIM)) for axis, v in zip("xy", aim))
        p.s.blit(s, (ox + left, oy + up))
        lands = painter.lands
        for cell, (_, _, place, lotus) in item["cells"].items():
            if lotus:
                x, y = self.top(*cell)
                lands.lotus(p, ox+x, oy+y + HALF_H - (2 if place == item["selected"] else 0), now)
        if item["you"]:
            x, y = self.top(*item["you"])
            self.arrow(p, ox+x, oy+y - 3 + round(math.sin(now*3)))
        target.blit(pygame.transform.scale(p.s, (p.w*px, p.h*px)), area, (0, 0, *area.size))
        self.names(target, area, item, ox, oy, px)
        p = Pixels(below.w // px + 1, below.h // px + 1)
        p.s.fill(PAPER)
        my = below.h // px // 2
        rows = [("You", lambda x: self.arrow(p, x, my+2))] if item["you"] else []
        if any(cell[3] for cell in item["cells"].values()):
            rows.append(("Lotus", lambda x: lands.lotus(p, x, my+2, 0)))
        if any(cell[2] is None for cell in item["cells"].values()):
            rows.append(("Solid rock", lambda x: self.block(p, x-2, my-4, None, .6, .3)))
        lands.strip(target, below, p, px, rows, 10)

    def arrow(self, p, x, y):
        """You are here."""
        for j in range(5):
            for i in range(-j-1, j+2):
                p.put(x+i, y-j, (18, 18, 24))
        for j in range(4):
            for i in range(-j, j+1):
                p.put(x+i, y-j, (246, 246, 246))

    def names(self, target, area, item, ox, oy, px):
        """The picked place's name over it, the others' on them. One that would
        cover another is left out."""
        placed = []
        order = sorted(item["places"], key=lambda name: name != item["selected"])
        for name in order:
            spots = [self.top(*cell) for cell in item["places"][name]]
            mine = name == item["selected"]
            s = self.painter.words(name, PICK if mine else (206, 206, 212), 1, shadow=True)
            x = area.x + (ox + sum(a for a, _ in spots)/len(spots))*px - s.get_width()/2
            high = area.y + (oy + min(b for _, b in spots) - 6)*px - s.get_height()
            low = area.y + (oy + max(b for _, b in spots) + HALF_H*2 + DEPTH + 3)*px
            middle = area.y + (oy + sum(b for _, b in spots)/len(spots) + HALF_H)*px - s.get_height()/2
            for y in (high, low) if mine else (middle, high, low):
                box = pygame.Rect(x, y, *s.get_size())
                if mine:
                    box.clamp_ip(area)
                if area.contains(box) and box.inflate(6, 2).collidelist(placed) < 0:
                    placed.append(box)
                    target.blit(s, box)
                    break
