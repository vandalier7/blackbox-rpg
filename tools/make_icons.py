"""Placeholder 16x16 city icons. Run: python make_icons.py <outdir>"""
import math, struct, sys, zlib, os

PAL = {"k": (42, 42, 54), "w": (242, 242, 242), "s": (184, 196, 208),
       "n": (139, 90, 43), "N": (101, 62, 28), "y": (242, 194, 48),
       "r": (212, 65, 59), "b": (74, 123, 208), "g": (76, 175, 80),
       "p": (224, 122, 168), "o": (232, 144, 58), "t": (62, 199, 199),
       "v": (138, 92, 194), "d": (90, 90, 100), "l": (150, 150, 160),
       "G": (40, 110, 50)}

class C:
    def __init__(s): s.p = [[None] * 16 for _ in range(16)]
    def px(s, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < 16 and 0 <= y < 16: s.p[y][x] = PAL[c]
    def rect(s, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1): s.px(x, y, c)
    def line(s, x0, y0, x1, y1, c, w=1):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n; y = y0 + (y1 - y0) * i / n
            for dx in range(w):
                for dy in range(w): s.px(x + dx, y + dy, c)
    def ell(s, cx, cy, rx, ry, c, ang=0.0):
        ca, sa = math.cos(ang), math.sin(ang)
        for y in range(16):
            for x in range(16):
                dx, dy = x - cx, y - cy
                u, v = dx * ca + dy * sa, -dx * sa + dy * ca
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1: s.px(x, y, c)
    def outline(s, c="k"):
        src = [row[:] for row in s.p]
        for y in range(16):
            for x in range(16):
                if src[y][x] is None:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        xx, yy = x + dx, y + dy
                        if 0 <= xx < 16 and 0 <= yy < 16 and src[yy][xx] is not None:
                            s.p[y][x] = PAL[c]; break
    def write(s, path):
        raw = b"".join(b"\x00" + b"".join(bytes(px + (255,)) if px else b"\0\0\0\0"
                                          for px in row) for row in s.p)
        def chunk(t, d):
            c = struct.pack(">I", len(d)) + t + d
            return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
        open(path, "wb").write(png)

def weaponsmith():
    c = C(); c.line(4, 11, 12, 3, "s", 2); c.line(3, 7, 8, 12, "y", 1)
    c.line(5, 12, 3, 14, "n", 2); c.px(2, 15, "y"); c.line(13, 2, 13, 2, "w"); c.outline(); return c
def armorsmith():
    c = C()
    for y in range(1, 15):
        hw = 6 if y < 8 else max(0, 6 - (y - 7))
        c.rect(8 - hw, y, 7 + hw, y, "b")
    c.line(8, 3, 8, 12, "w"); c.line(4, 6, 11, 6, "w"); c.px(3, 2, "l"); c.outline(); return c
def goldsmith():
    c = C(); c.ell(7.5, 10.5, 5, 4.5, "y"); c.ell(7.5, 10.5, 3, 2.5, "k")
    c.ell(7.5, 10.5, 3, 2.5, "k"); c.rect(6, 3, 9, 6, "t"); c.rect(7, 2, 8, 2, "w"); c.px(7, 4, "w"); c.outline(); return c
def exotic():
    c = C(); c.ell(7.5, 10, 5.5, 5, "n"); c.rect(6, 3, 9, 6, "n"); c.rect(5, 5, 10, 6, "r")
    for (x, y) in [(6, 8), (7, 7), (8, 7), (9, 8), (8, 9), (7, 10), (7, 12)]: c.px(x, y, "w")
    c.outline(); return c
def apothecary():
    c = C(); c.rect(6, 2, 9, 3, "n"); c.rect(7, 4, 8, 6, "w"); c.ell(7.5, 10.5, 5, 4.5, "w")
    c.ell(7.5, 11, 4, 3.5, "g"); c.rect(5, 8, 10, 9, "g"); c.px(6, 10, "w"); c.px(9, 12, "w"); c.outline(); return c
def informant():
    c = C()
    for x in range(1, 15):
        t = math.sqrt(max(0, 1 - ((x - 7.5) / 7) ** 2)) * 5
        for y in range(16):
            if abs(y - 8) <= t: c.px(x, y, "w")
    c.ell(7.5, 8, 3.2, 3.2, "v"); c.ell(7.5, 8, 1.4, 1.4, "k"); c.px(6, 7, "w"); c.outline(); return c
def trader():
    c = C()
    for i, y in enumerate((11, 8, 5)):
        c.rect(3 + (i % 2), y, 11 + (i % 2), y + 2, "y"); c.line(3 + (i % 2), y + 1, 11 + (i % 2), y + 1, "o")
    c.ell(8, 3, 3, 1.5, "y"); c.outline(); return c
def guild():
    c = C(); c.rect(2, 14, 3, 15, "n"); c.rect(12, 14, 13, 15, "n"); c.rect(1, 2, 14, 13, "n")
    c.rect(2, 3, 13, 12, "N"); c.rect(3, 4, 6, 8, "w"); c.rect(8, 4, 12, 7, "w"); c.rect(4, 9, 10, 12, "w")
    for y in (5, 7): c.line(4, y, 5, y, "d")
    c.line(9, 5, 11, 5, "d"); c.line(5, 10, 9, 10, "d"); c.px(11, 10, "r"); c.px(11, 11, "r"); c.outline(); return c
def cookshop():
    c = C(); c.rect(3, 8, 12, 13, "d"); c.rect(2, 7, 13, 8, "l"); c.rect(1, 9, 2, 10, "l"); c.rect(13, 9, 14, 10, "l")
    for x, y in ((6, 2), (7, 3), (6, 4), (9, 1), (10, 2), (9, 3)): c.px(x, y, "w")
    c.rect(4, 14, 5, 15, "r"); c.rect(7, 14, 8, 15, "o"); c.rect(10, 14, 11, 15, "r"); c.outline(); return c
def inn():
    c = C(); c.rect(1, 6, 2, 14, "N"); c.rect(13, 8, 14, 14, "N"); c.rect(1, 11, 14, 12, "n")
    c.rect(3, 8, 12, 10, "w"); c.rect(3, 8, 6, 9, "s"); c.rect(7, 9, 12, 11, "b"); c.outline(); return c
def lotus():
    c = C(); c.ell(8, 12.5, 6.5, 1.8, "G")
    c.ell(4.5, 8.5, 2, 4.5, "p", -0.7); c.ell(11.5, 8.5, 2, 4.5, "p", 0.7)
    c.ell(8, 8, 2.2, 5, "p"); c.ell(8, 8, 1, 3.5, "w"); c.px(8, 12, "y"); c.outline(); return c
def gate():
    c = C(); c.rect(1, 4, 14, 15, "l"); c.rect(5, 8, 10, 15, "k"); c.ell(7.5, 8, 3, 3, "k")
    c.rect(0, 2, 3, 3, "d"); c.rect(12, 2, 15, 3, "d"); c.rect(0, 4, 0, 15, "d"); c.rect(15, 4, 15, 15, "d")
    c.line(7, 9, 7, 15, "n"); c.line(9, 9, 9, 15, "n"); c.outline(); return c

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for name, fn in dict(weaponsmith=weaponsmith, armorsmith=armorsmith, goldsmith=goldsmith,
        exotic=exotic, apothecary=apothecary, informant=informant, trader=trader,
        guild=guild, cookshop=cookshop, inn=inn, lotus=lotus, gate=gate).items():
        fn().write(os.path.join(out, name + ".png"))
    print("ok")
