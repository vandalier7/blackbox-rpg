"""Draws a grid of terminal cells. A cell is cw x 2*cw, so mini pixels (half
a cell) are exact squares."""

import pygame

from tui import core

PAPER = (12, 12, 12)
CLEAR = (0, 0, 0, 0)          # no background: art shows through
INK = (204, 204, 204)
FONTS = ("cascadiamono", "consolas", "dejavusansmono", "menlo", "couriernew")

# Box drawing: thickness of the arm going left, right, up, down.
# 1 thin, 2 thick, 3 double.
LINES = {
    "─": (1, 1, 0, 0), "━": (2, 2, 0, 0), "│": (0, 0, 1, 1), "┃": (0, 0, 2, 2),
    "┌": (0, 1, 0, 1), "┏": (0, 2, 0, 2), "┐": (1, 0, 0, 1), "┓": (2, 0, 0, 2),
    "└": (0, 1, 1, 0), "┗": (0, 2, 2, 0), "┘": (1, 0, 1, 0), "┛": (2, 0, 2, 0),
    "├": (0, 1, 1, 1), "┠": (0, 1, 2, 2), "┤": (1, 0, 1, 1), "┨": (1, 0, 2, 2),
    "═": (3, 3, 0, 0), "║": (0, 0, 3, 3), "╔": (0, 3, 0, 3), "╗": (3, 0, 0, 3),
    "╚": (0, 3, 3, 0), "╝": (3, 0, 3, 0), "╟": (0, 1, 3, 3), "╢": (1, 0, 3, 3),
}
ROUND = {"╭": (1, 1), "╮": (-1, 1), "╰": (1, -1), "╯": (-1, -1)}


def rgb(color, background=False, _known={}):
    key = color, background
    found = _known.get(key)
    if found is None:
        if color in (None, core.INHERIT):
            found = PAPER if background else INK
        elif color == "black":
            found = PAPER
        else:
            value = core._dim_color(color, background, factor=1)
            found = tuple(int(value[i:i+2], 16) for i in (1, 3, 5))
        _known[key] = found
    return found


class Grid:
    """The character grid as a picture. draw(cells) repaints what changed."""

    def __init__(self, cw):
        self.cw, self.ch = cw, cw * 2
        self.glyphs = {}
        self.fonts = {}
        self.cells = []
        self.surface = None

    def font(self, bold=False, scale=1.0):
        key = bold, scale
        if key not in self.fonts:
            owned = set(pygame.font.get_fonts())     # (match_font also guesses)
            name = next((n for n in FONTS if n in owned), None)
            path = name and pygame.font.match_font(name, bold=bold)
            size = max(6, round(self.ch * scale))
            font = pygame.font.Font(path, size)
            while size > 6 and (font.size("M")[0] > self.cw * scale or
                                font.get_height() > self.ch * scale * 1.1):
                size -= 1
                font = pygame.font.Font(path, size)
            self.fonts[key] = font
        return self.fonts[key]

    def _line(self, s, ch, color):
        cw, h = self.cw, self.ch
        thin = max(1, round(cw / 9))
        mx, my = cw // 2, h // 2
        gap = max(1, round(cw / 6))
        for i, weight in enumerate(LINES[ch]):
            if not weight:
                continue
            t = thin * 2 if weight == 2 else thin
            for off in ((-gap, gap) if weight == 3 else (0,)):
                # A double line's two halves stop at each other's corner.
                if i < 2:
                    y = my + off
                    x0, x1 = (0, mx + gap + t) if i == 0 else (mx - gap, cw)
                    if weight != 3:
                        x0, x1 = (0, mx + t) if i == 0 else (mx, cw)
                    elif LINES[ch][2] or LINES[ch][3]:
                        inner = (off > 0) == bool(LINES[ch][3])
                        edge = gap if inner else -gap
                        x0, x1 = (0, mx - edge + t) if i == 0 else (mx + edge, cw)
                    pygame.draw.rect(s, color, (x0, y, x1 - x0, t))
                else:
                    x = mx + off
                    y0, y1 = (0, my + t) if i == 2 else (my, h)
                    if weight == 3 and (LINES[ch][0] == 3 or LINES[ch][1] == 3):
                        inner = (off > 0) == bool(LINES[ch][1])
                        edge = gap if inner else -gap
                        y0, y1 = (0, my - edge + t) if i == 2 else (my + edge, h)
                    pygame.draw.rect(s, color, (x, y0, t, y1 - y0))

    def _round(self, s, ch, color):
        cw, h = self.cw, self.ch
        dx, dy = ROUND[ch]
        t = max(1, round(cw / 9))
        mx, my = cw // 2, h // 2
        r = max(2, cw // 2)
        big = pygame.Surface((cw * 4, h * 4), pygame.SRCALPHA)
        cx, cy = (mx + dx * r) * 4 + 2 * t, (my + dy * r) * 4 + 2 * t
        pygame.draw.circle(big, color, (cx, cy), r * 4 + 2 * t, 4 * t,
                           draw_bottom_left=(dx, dy) == (1, -1), draw_bottom_right=(dx, dy) == (-1, -1),
                           draw_top_left=(dx, dy) == (1, 1), draw_top_right=(dx, dy) == (-1, 1))
        s.blit(pygame.transform.smoothscale(big, (cw, h)), (0, 0))
        y0, y1 = (my + r, h) if dy > 0 else (0, my - r + 1)
        pygame.draw.rect(s, color, (mx, y0, t, max(0, y1 - y0)))

    def glyph(self, ch, color, bold=False):
        key = ch, color, bold
        s = self.glyphs.get(key)
        if s is not None:
            return s
        cw, h = self.cw, self.ch
        s = pygame.Surface((cw, h), pygame.SRCALPHA)
        if ch in ("█", "▀", "▄"):
            s.fill(color, (0, cw if ch == "▄" else 0, cw, h if ch == "█" else cw))
        elif ch == "░":
            s.fill((*color, 70))
        elif ch in LINES:
            self._line(s, ch, color)
        elif ch in ROUND:
            self._round(s, ch, color)
        elif ch in "▲▼►◄◆●★":
            self._shape(s, ch, color)
        else:
            drawn = self.font(bold).render(ch, True, color)
            s.blit(drawn, ((cw - drawn.get_width()) // 2, (h - drawn.get_height()) // 2))
        if len(self.glyphs) > 6000:      # glowing text makes many colors
            self.glyphs.clear()
        self.glyphs[key] = s
        return s

    def _shape(self, s, ch, color):
        import math
        n, cw = 4, self.cw
        big = pygame.Surface((cw * n, cw * 2 * n), pygame.SRCALPHA)
        w, mid = cw * n, cw * n
        r = w * .48
        c = w / 2
        shapes = {"▲": ((c, mid-r), (w-1, mid+r*.8), (0, mid+r*.8)),
                  "▼": ((c, mid+r), (w-1, mid-r*.8), (0, mid-r*.8)),
                  "►": ((c+r, mid), (c-r*.8, mid-r), (c-r*.8, mid+r)),
                  "◄": ((c-r, mid), (c+r*.8, mid-r), (c+r*.8, mid+r)),
                  "◆": ((c, mid-r), (c+r, mid), (c, mid+r), (c-r, mid)),
                  "★": tuple((c + math.sin(i*math.pi/5)*r*(1 if i % 2 == 0 else .45),
                              mid - math.cos(i*math.pi/5)*r*(1 if i % 2 == 0 else .45))
                             for i in range(10))}
        if ch == "●":
            pygame.draw.circle(big, color, (c, mid), r * .85)
        else:
            pygame.draw.polygon(big, color, shapes[ch])
        s.blit(pygame.transform.smoothscale(big, (cw, cw * 2)), (0, 0))

    def put(self, target):
        """Lay the text over a picture."""
        cw, h = self.cw, self.ch
        for y, span in enumerate(self.spans):
            if span:
                target.blit(self.surface, (span[0]*cw, y*h),
                            (span[0]*cw, y*h, (span[1]-span[0])*cw, h))

    def draw(self, cells):
        """Repaint changed cells; True if there were any."""
        size = len(cells[0]) * self.cw, len(cells) * self.ch
        if self.surface is None or self.surface.get_size() != size:
            self.surface = pygame.Surface(size, pygame.SRCALPHA).convert_alpha()
            self.cells = [None] * len(cells)
            self.spans = [None] * len(cells)     # (first, end) of what isn't clear
        changed = False
        cw, h, surface = self.cw, self.ch, self.surface
        for y, row in enumerate(cells):
            old = self.cells[y]
            if old is row or old == row:
                continue
            changed = True
            for x, cell in enumerate(row):
                if old is not None and old[x] == cell:
                    continue
                ch, style = cell
                back = CLEAR if style[1] in (None, core.INHERIT) else rgb(style[1], True)
                surface.fill(back, (x*cw, y*h, cw, h))
                if ch != " ":
                    surface.blit(self.glyph(ch, rgb(style[0]), bool(style[2])), (x*cw, y*h))
                if len(style) > 3 and style[3]:
                    surface.fill(rgb(style[0]), (x*cw, y*h + h - max(2, h//9), cw, max(1, cw//9)))
            self.cells[y] = row
            seen = [x for x, (ch, style) in enumerate(row)
                    if ch != " " or style[1] not in (None, core.INHERIT) or len(style) > 3]
            self.spans[y] = (seen[0], seen[-1] + 1) if seen else None
        return changed
