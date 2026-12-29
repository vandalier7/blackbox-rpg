"""Pixel-art skill tiles shared by the combat bar and loadout menu."""
from functools import lru_cache
import math
from pathlib import Path

import pygame

from . import blade_barrier

ROOT = Path(__file__).resolve().parents[1] / "images" / "skills"
# Original sprite, shadow, midtone and highlight
ART = {
    "Blindside": ("Dust", "#2b1b20", "#c78539", "#ffe3a6"),
    "Eviscerate": ("Pierce", "#2e0b1a", "#db1c39", "#ff8779"),
    "Cross Assault": (None, "#0b1934", "#2585be", "#a4f6ff"),
    "Venom": ("Poison", "#13232a", "#48b425", "#c8ff69"),
    "Swordfall": (None, "#321429", "#ed8536", "#ffe97d"),
    "Blade Barrier": (None, "#17163e", "#365bde", "#84ffff"),
    "Riposte": ("Parry", "#101933", "#2878cb", "#9af6ff"),
    "Bloodrush": ("Vacuum Blade", "#310d21", "#d82042", "#ff9473"),
    "Perfect Guard": ("Guard", "#32200c", "#de830d", "#fff276"),
    "Blood Price": ("Flame Enchantment", "#290f23", "#d41c37", "#ffceac"),
    "Phantom Edge": (None, "#102241", "#18a4e4", "#98ffff"),
    "Ground Slam": ("Quake", "#301a22", "#b56537", "#fff1bc"),
    "Reprisal": ("Sweep", "#21162e", "#7466cc", "#ccf7ff"),
    "Stunning Lunge": ("Hammer Drop", "#251338", "#8747c8", "#edb6ff"),
    "Bloodbath": (None, "#35091d", "#e31934", "#ff8874"),
    "Reel In": (None, "#2b1511", "#c0532c", "#ffe0a0"),
    "Seismic Heart": (None, "#381218", "#ef7328", "#fff4ae"),
    "Fault Line": (None, "#2b1510", "#c46b32", "#ffefae"),
    "Home Run": (None, "#261720", "#db6524", "#fff4b0"),
    "Hoist": (None, "#0d1d30", "#4f86a8", "#eef8ff"),
    "Harpoon": (None, "#0d1d30", "#4f86a8", "#eef8ff"),
    "Aftermath": (None, "#0d1d30", "#3f7fb8", "#d9f4ff"),
    "Impale": ("../items/someMore/spear_02", "#2b1511", "#db5324", "#ffd075"),
    "Hunter's Mark": (None, "#320e16", "#df4236", "#ffe494"),
    "Arrow Rain": (None, "#141431", "#508fd8", "#fff7d4"),
    "Ricochet": (None, "#291126", "#ca7619", "#fff3a6"),
    "Deadeye": ("Steady Aim", "#092629", "#0c997d", "#96ffba"),
}


def mix(a, b, k):
    return tuple(round(v+(w-v)*k) for v, w in zip(a[:3], b[:3]))


@lru_cache(None)
def tile(name):
    source, dark, mid, light = ART.get(name, ("Quick Cast", "#20202a", "#637184", "#e3efff"))
    dark, mid, light = map(pygame.Color, (dark, mid, light))
    if name == "Cross Assault":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for sign in (-1, 1):
            for x in range(2, 31):
                y = 16+sign*(x-21)*(x-2)*.052
                width = 2.5*math.sin(math.pi*(x-2)/29)
                pygame.draw.line(art, "#999999", (x, round(y-width)), (x, round(y+width)))
                art.set_at((x, round(y)), "white")
        pygame.draw.line(art, "white", (21, 10), (21, 22))
    elif name == "Phantom Edge":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for x, y, ink in ((7, 19, "#999999"), (14, 26, "white")):
            pygame.draw.polygon(art, ink, [(x,y-3), (x+15,y-17), (x+14,y-12), (x+3,y)])
            pygame.draw.line(art, ink, (x-3,y-5), (x+5,y+3), 2)
            pygame.draw.line(art, ink, (x,y), (x-4,y+4), 2)
    elif name == "Swordfall":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for x, y in ((10, 20), (17, 27), (25, 18)):
            pygame.draw.line(art, "#aaa492", (x-6, 2), (x, y), 3)
            pygame.draw.line(art, "white", (x-6, 2), (x, y))
            pygame.draw.polygon(art, "white", [(x-6,y), (x-1,y-1), (x,y-6), (x+1,y-1),
                                               (x+6,y), (x+1,y+1), (x,y+4), (x-1,y+1)])
    elif name == "Blade Barrier":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for angle, center in ((27, (8, 17)), (-27, (24, 17)), (0, (16, 14))):
            blade = pygame.transform.rotate(blade_barrier.sword(), angle)
            art.blit(blade, blade.get_rect(center=center))
    elif name == "Seismic Heart":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.polygon(art, "#aaaaaa", [(3,8),(7,4),(12,4),(16,8),(20,4),(25,4),(29,8),
                                              (29,15),(16,28),(3,15)])
        pygame.draw.lines(art, "white", False, [(0,15),(10,15),(13,10),(17,21),(21,15),(31,15)], 2)
    elif name == "Hunter's Mark":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.polygon(art, "#bbbbbb", [(16,3), (29,16), (16,29), (3,16)], 3)
        for dx, dy in ((0,1), (0,-1), (1,0), (-1,0)):
            pygame.draw.line(art, "white", (16+8*dx,16+8*dy), (16+15*dx,16+15*dy), 2)
        pygame.draw.polygon(art, "white", [(16,11), (20,16), (16,21), (12,16)])
    elif name == "Arrow Rain":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for x, y in ((6, 17), (23, 21), (13, 29)):
            pygame.draw.line(art, "#aaaaaa", (x+4,y-16), (x,y-1), 2)
            pygame.draw.polygon(art, "white", [(x,y), (x-2,y-8), (x+1,y-6), (x+6,y-7)])
            pygame.draw.line(art, "white", (x+3,y-12), (x+6,y-15))
    elif name == "Ricochet":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.lines(art, "#bbbbbb", False, [(1,26), (10,9), (21,23), (28,6)], 3)
        for x, y in ((10,9), (21,23)):
            pygame.draw.polygon(art, "white", [(x,y-6), (x+2,y-1), (x+6,y), (x+1,y+1),
                                               (x,y+6), (x-1,y+1), (x-6,y), (x-1,y-1)])
        pygame.draw.polygon(art, "white", [(30,1), (21,8), (27,7), (30,12)])
    elif name == "Fault Line":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for x, y, tip in ((7, 12, 3), (16, 2, 18), (25, 9, 29)):
            pygame.draw.polygon(art, "#aaaaaa", [(x-4, 23), (tip, y), (x+4, 22)])
            pygame.draw.line(art, "white", (x-4, 22), (tip, y), 2)
        pygame.draw.lines(art, "white", False, [(1, 27), (9, 25), (13, 28), (20, 24), (25, 26), (31, 23)], 2)
    elif name == "Home Run":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for x, y in ((3, 7), (0, 11), (5, 15)):
            pygame.draw.line(art, "#999999", (x, y), (14, y-1), 2)
        pygame.draw.line(art, "#dddddd", (7, 28), (19, 12), 4)
        pygame.draw.polygon(art, "#aaaaaa", [(12, 10), (18, 3), (29, 12), (23, 20)])
        pygame.draw.line(art, "white", (18, 4), (28, 12), 2)
        pygame.draw.line(art, "white", (23, 19), (29, 12), 3)
        pygame.draw.lines(art, "white", False, [(18, 26), (25, 25), (30, 21)])
    elif name == "Hoist":
        # A mud sprite high on the spear, and the way it comes down.
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for i in range(60):
            a = math.radians(70-1.35*i)
            pygame.draw.circle(art, "#a8a8a8", (12+15*math.cos(a), 22-15*math.sin(a)), 2.4*math.sin(math.pi*i/60)+.4)
        pygame.draw.polygon(art, "white", [(30, 28), (22, 24), (31, 20)])
        pygame.draw.line(art, "#c4c4c4", (11, 5), (11, 31), 2)
        pygame.draw.polygon(art, "white", [(12, 0), (15, 5), (12, 8), (11, 8), (8, 5)])
        pygame.draw.polygon(art, "#6a6a6a", [(4, 21), (5, 14), (8, 11), (15, 11), (18, 14), (19, 21)])
        pygame.draw.lines(art, "#8c8c8c", False, [(5, 14), (8, 11), (15, 11)], 2)
        for x in (8, 13):
            pygame.draw.rect(art, "#1c1c1c", (x, 15, 2, 3))
    elif name == "Harpoon":
        # The spear on its way, nearly level, and hooked barbs that hold.
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for x, y, long in ((1, 17, 9), (3, 30, 12), (13, 6, 7)):
            pygame.draw.line(art, "#6d6d6d", (x, y), (x+long, y-round(long*.55)))
        pygame.draw.line(art, "#6a6258", (2, 27), (22, 13), 4)
        pygame.draw.line(art, "#c4c4c4", (2, 26), (21, 13), 2)
        pygame.draw.polygon(art, "white", [(31, 6), (24, 17), (22, 13), (19, 10)])
        pygame.draw.polygon(art, "#8c8c8c", [(31, 6), (24, 17), (22, 13)])
        pygame.draw.lines(art, "white", False, [(19, 10), (15, 10), (13, 13)], 2)
        pygame.draw.lines(art, "#d0d0d0", False, [(24, 17), (23, 21), (20, 22)], 2)
    elif name == "Aftermath":
        # The circle on the ground and the spear upright in the middle of it.
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        for i in range(200):
            a = math.tau*i/200
            thick = 1+1.6*abs(math.sin(a/2+.6))
            pygame.draw.circle(art, "#9a9a9a" if math.sin(a) > 0 else "#e0e0e0",
                               (16+12.5*math.cos(a), 22-6.5*math.sin(a)), thick)
        pygame.draw.line(art, "#7d7466", (16, 9), (16, 22), 2)
        pygame.draw.polygon(art, "white", [(16, 0), (20, 7), (17, 11), (15, 11), (12, 7)])
        for x, y in ((5, 13), (26, 12), (9, 9), (23, 8)):
            pygame.draw.rect(art, "#b9b9b9", (x, y, 2, 2))
    elif name == "Reel In":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        # Broad cutting edge with a short trail behind the head.
        pygame.draw.polygon(art, "#888888", [(2,21),(3,14),(6,9),(11,5),(16,4),(10,9),(6,14)])
        pygame.draw.lines(art, "white", False, [(3,15),(7,9),(12,6)])
        pygame.draw.line(art, "#666666", (5,27), (23,9), 4)
        pygame.draw.line(art, "#cccccc", (4,26), (22,8), 2)
        for x in (5,8,11):
            pygame.draw.line(art, "#484848", (x-1,30-x), (x+2,33-x))
        pygame.draw.polygon(art, "#989898", [(13,9),(19,3),(26,9),(30,8),(29,15),(26,20),(21,23),(16,24),(18,18),(19,15)])
        pygame.draw.polygon(art, "#555555", [(16,11),(22,6),(25,9),(20,15)])
        pygame.draw.polygon(art, "white", [(30,8),(29,15),(26,20),(21,23),(16,24),(21,20),(25,16)])
        pygame.draw.line(art, "white", (13,9), (19,3), 2)
        pygame.draw.line(art, "#cccccc", (19,3), (24,8))
        pygame.draw.circle(art, "white", (20,10), 1)
    elif name == "Bloodbath":
        art = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.polygon(art, "#888888", [(16,2),(19,9),(24,16),(25,21),(22,26),
                                             (18,28),(13,28),(8,25),(6,20),(8,15),(13,9)])
        pygame.draw.polygon(art, "#535353", [(16,5),(15,14),(18,20),(22,21),(24,19),
                                             (22,25),(17,27),(13,26),(10,22),(11,15)])
        pygame.draw.lines(art, "white", False, [(13,12),(9,18),(9,21),(11,23)], 2)
        pygame.draw.line(art, "#dddddd", (14,26), (18,26))
        for x,y in ((5,10),(25,6),(28,13)):
            pygame.draw.rect(art, "#cccccc", (x,y,2,3))
    else:
        art = pygame.image.load(str(ROOT / (source+".png"))).convert_alpha()
    if name == "Impale":
        art = pygame.transform.scale(pygame.transform.flip(art, True, False), (32, 32))
    # Palette-map the native pixels, retaining the sprite's original shading.
    for x in range(32):
        for y in range(32):
            r, g, b, a = art.get_at((x, y))
            if a:
                k = (.3*r+.55*g+.15*b)/255
                color = (mix(dark, mid, k/.46) if k < .46 else
                         mix(mid, light, (k-.46)/.28) if k < .74 else
                         mix(light, (255, 255, 255), (k-.74)/.26))
                art.set_at((x, y), (*color, a))

    face = pygame.Surface((32, 32))
    for x in range(32):
        for y in range(32):
            distance = math.hypot(x-16, y-18)
            glow = max(0, 1-distance/19)**2
            ray = .11 if (x+y*2) % 15 in (0, 1) else 0
            face.set_at((x, y), mix(dark, mid, .64*glow+ray))
    for x, y in ((4, 19), (25, 5), (27, 23), (9, 6), (19, 27)):
        face.set_at((x, y), light)
    if name == "Impale":
        # Thrust trails and a flash just behind the spear point.
        for start, end in (((1, 20), (13, 8)), ((11, 30), (24, 17)), ((3, 14), (8, 9))):
            pygame.draw.line(face, mid, start, end)
        for dx, dy in ((-8, 0), (8, 0), (0, -8), (0, 8)):
            pygame.draw.line(face, light, (23, 8), (23+dx, 8+dy))
        pygame.draw.circle(face, mid, (23, 8), 6, 1)
    mask = pygame.mask.from_surface(art)
    shadow = mask.to_surface(setcolor=(8, 6, 16), unsetcolor=(0, 0, 0, 0))
    for offset in ((0, 1), (-1, 0), (1, 0), (0, -1), (0, 2)):
        face.blit(shadow, offset)
    face.blit(art, (0, 0))

    out = pygame.Surface((38, 38), pygame.SRCALPHA)
    for i, (hi, lo) in enumerate((("#100e17", "#100e17"), ("#ffe09a", "#986032"),
                                  ("#a87947", "#503123"), ("#17121b", "#17121b"))):
        end, cut = 37-i, 4
        pygame.draw.polygon(out, lo, [(cut,i),(37-cut,i),(end,cut),(end,37-cut),
                                      (37-cut,end),(cut,end),(i,37-cut),(i,cut)])
        pygame.draw.lines(out, hi, False, [(i,37-cut),(i,cut),(cut,i),(37-cut,i),(end,cut)])
    out.blit(face, (3, 3))
    for x, y in ((3, 3), (34, 3), (3, 34), (34, 34)):
        pygame.draw.circle(out, "#ffe7a8", (x, y), 1)
        out.set_at((x, y), "#fff9dd")
    return out


@lru_cache(64)
def icon(name, side):
    return pygame.transform.scale(tile(name), (side, side))


def cooldown(d, rect, fraction):
    """Sweep clockwise from twelve, revealing the skill as it recharges."""
    side = rect.width
    cover = pygame.Surface(rect.size, pygame.SRCALPHA)
    center = side/2
    start = math.tau*(1-fraction)
    angles = [start] + [math.pi*i/4 for i in (1, 3, 5, 7, 8) if math.pi*i/4 > start]
    points = [(center+side*math.sin(a), center-side*math.cos(a)) for a in angles]
    if len(points) > 1:
        pygame.draw.polygon(cover, (5, 4, 15, 192), [(center, center), *points])
    d.blit(cover, rect)
