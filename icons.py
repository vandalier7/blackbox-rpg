"""
icons.py - small tinted pixel icons and a log that shows them.

Icons are PNGs in images/icons/<name>.png (8x8 is the intended size, but
any size works). Draw them in black and greys: the game tints them, so
one attack.png serves both sides (green for you, red for them).
Like the 'grey' pixel-art mode, it's inverted for dark terminals:
black becomes the full tint colour, greys become darker shades of it,
white fades out, transparent stays transparent.

Lookup tries each name in turn, then a built-in placeholder, so
    icon(["spark", "spell"], "green")
uses spark.png if you drew one, else spell.png, else the placeholder.
"""

import os

import tui

try:
    import pixelart
except ImportError:          # icons are optional; the log still works
    pixelart = None

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(HERE, "images", "icons")
PORTRAIT_DIR = os.path.join(HERE, "images", "portraits")
ITEM_DIR = os.path.join(HERE, "images", "items")

# Art whose file name isn't the in-game name (the owner's portrait and
# item packs, mapped 2026-12-18). A file named after the thing itself
# (images/portraits/<enemy>.png, images/items/<item>.png) still wins, so
# to change a pick, rename a file or edit a line here.
# who has somebody's picture -> images/portraits/<file>.png
PEOPLE_ART = {"Trader": "genericMan1", "Guild Receptionist": "genericYoungWoman1", "Hollis": "genericWoman1", "Nessa": "genericWoman2"}

ENEMY_ART = {                       # enemy -> images/portraits/<file>.png
    # base game
    "Grass Sprite": "grassSprite",
    "Flower Sprite": "flowerSprite",
    "Rock Sprite": "rockSprite",
    "Flower Overgrowth": "flower",
    "Muddle Sprite": "poisonMuck",
    # humans (humans.py), spare portraits until they get their own
    "Bandit": "goblin",
    "Bandit Chief": "humanBoss",
    "Poacher": "shadowEntity",
    "Deserter": "enemy",
    "Hedge Mage": "enemy",
    # test build (testcontent/enemies.py)
    "Thistle Bee": "bee",
    "Bark Sprite": "barkSprite",
    "Dust Sprite": "potatoSprite",
    "Ember Sprite": "fireDragon2",
    "Sand Skitter": "desertLizard",
    "Tidepool Snapper": "turtle",
    "Saltwind Hermit": "crab",
    "Spore Puff": "blueMushroom",
    "Glade Wisp": "eyeLantern",
    "Thicket Lurker": "babyLynx",
    "Old Bramblehide": "treant",
    "Mire Toad": "thinFrog",
    "Reed Stalker": "poisonStalk",
    "Mire Queen": "frog2",
    "Crag Hawk": "bird",
    "Stone Warden": "ancientScarab",
    "Windworn Roc": "bird",
    "Obsidian Crawler": "blackAnt2",
    "Cinder Matron": "fireAnt",
    "Magma Centipede": "fireCentiped",
    "Vent Imp": "imp",
    "Caldera Drake": "fireDragon",
}
ITEM_ART = {                        # item -> images/items/<file>.png
    "Sword": "sword_01c",
    "Bow": "bow_01a",
    # test build (testcontent/items.py)
    "Bog Iron Sword": "sword_02a",
    "Thornbrand": "sword_03a",
    "Heartwood Longbow": "bow_02a",
    "Magma Cleaver": "sword_02e",
}
CLASS_ART = {                       # weapon class -> its fallback picture
    "Sword": "sword_01c",
    "Bow": "bow_01a",
}

# tint colours for named colours (tui's names -> rgb)
TINTS = {
    "green": (95, 215, 95), "red": (255, 95, 95), "yellow": (255, 215, 95),
    "cyan": (95, 215, 255), "white": (230, 230, 230),
    "gray": (128, 128, 128), "grey": (128, 128, 128),
}

# PLACEHOLDER art until the real icons exist. # = black (full tint),
# + = grey (half).
BUILTIN = {
    "attack": ["      ##",
               "     ###",
               "    ### ",
               "+  ###  ",
               " +###   ",
               "  ++    ",
               " + ++   ",
               "+       "],
    "defend": [" ###### ",
               "########",
               "##++++##",
               "##++++##",
               " #++++# ",
               " ##++## ",
               "  ####  ",
               "   ##   "],
    "miss":   ["        ",
               "  ++++  ",
               " +    + ",
               "+  ##  +",
               "   ##   ",
               "        ",
               "   ##   ",
               "        "],
    "spell":  ["   #    ",
               "   #    ",
               " #+#+#  ",
               "###+### ",
               " #+#+#  ",
               "   #   +",
               "   #  +#",
               "       +"],
    "heal":   ["        ",
               "   ##   ",
               "   ##   ",
               " ###### ",
               " ###### ",
               "   ##   ",
               "   ##   ",
               "        "],
    "item":   ["   ##   ",
               "   ++   ",
               "  #  #  ",
               " #    # ",
               " #++++# ",
               " ###### ",
               "  ####  ",
               "        "],
    "run":    ["    ##  ",
               "   ##   ",
               "+ ###   ",
               "   ##+  ",
               "  ## ## ",
               " ##   ##",
               "+       ",
               "        "],
    "wait":   ["        ",
               "        ",
               "        ",
               " #  #  #",
               " #  #  #",
               "        ",
               "        ",
               "        "],
    "alert":  ["  ####  ",
               "  ####  ",
               "  ####  ",
               "   ##   ",
               "   ##   ",
               "        ",
               "   ##   ",
               "   ##   "],
    "win":    ["        ",
               "#  ##  #",
               "## ## ##",
               "########",
               "########",
               "#+#++#+#",
               "########",
               "        "],
    "lose":   [" ###### ",
               "########",
               "#  ##  #",
               "#  ##  #",
               "########",
               " ##++## ",
               " # ## # ",
               "        "],
}
FALLBACK = "wait"

_images = {}     # name -> PixelImage or None
_cells = {}      # (names, color, dim) -> cell grid


def _builtin(name):
    art = BUILTIN.get(name)
    if art is None or pixelart is None:
        return None
    px = {"#": (0, 0, 0, 255), "+": (125, 125, 125, 255)}
    rows = [[px.get(ch, (0, 0, 0, 0)) for ch in line.ljust(8)]
            for line in art]
    return pixelart.PixelImage(8, len(rows), rows)


def _image(name):
    if name not in _images:
        img = None
        path = os.path.join(ICON_DIR, name.lower() + ".png")
        if pixelart is not None and os.path.exists(path):
            try:
                img = pixelart.load_animation(path).frames[0]
            except Exception:
                img = None
        _images[name] = img
    return _images[name]


def find(names):
    """First icon that exists among names (files first, then built-ins)."""
    if isinstance(names, str):
        names = [names]
    for n in names:
        img = _image(n)
        if img is not None:
            return img
    for n in list(names) + [FALLBACK]:
        img = _builtin(n)
        if img is not None:
            return img
    return None


def tint(img, color, dim=1.0):
    """Recolour an image: darkness of each pixel times the tint
    (inverted like pixelart's grey mode: black = full colour)."""
    if isinstance(color, str) and color.startswith("#"):
        rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    else:
        rgb = TINTS.get(color, TINTS["white"])
    rows = []
    for row in img.pixels:
        out = []
        for r, g, b, a in row:
            k = (1 - (0.299 * r + 0.587 * g + 0.114 * b) / 255) * dim
            out.append((round(rgb[0] * k), round(rgb[1] * k),
                        round(rgb[2] * k), a))
        rows.append(out)
    return pixelart.PixelImage(img.width, img.height, rows)


def icon(names, color="white", dim=1.0):
    """Cell grid for an icon, tinted. Cached. None if nothing to draw."""
    key = (tuple([names] if isinstance(names, str) else names), color, dim)
    if key not in _cells:
        img = find(key[0])
        _cells[key] = None if img is None else pixelart.to_cells(
            tint(img, color, dim), "color", transparent_bg=tui.INHERIT)
    return _cells[key]


def slug(name):
    return str(name).strip().lower().replace(" ", "_")


def shrink(img):
    """Half size, keeping every other pixel (for small screens)."""
    rows = [row[::2] for row in img.pixels[::2]]
    return pixelart.PixelImage(len(rows[0]) if rows else 0, len(rows), rows)


def fit(img, size=16):
    """Shrink a picture bigger than size x size by a whole factor (32x32
    -> 16x16). Each block becomes its most common solid colour (ties go to
    the darker one, so outlines survive), or transparent if the block is
    mostly see-through. Keeps pixel art crisp, unlike averaging."""
    f = max(1, -(-max(img.width, img.height) // size))     # ceil
    if f == 1:
        return img
    w, h = img.width // f, img.height // f
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            block = [img.pixels[y * f + j][x * f + i]
                     for j in range(f) for i in range(f)]
            solid = [p for p in block if p is not None and p[3] >= 128]
            if len(solid) * 2 < len(block):
                row.append((0, 0, 0, 0))
                continue
            counts = {}
            for p in solid:
                counts[p] = counts.get(p, 0) + 1
            row.append(max(counts, key=lambda p: (counts[p], -sum(p[:3]))))
        rows.append(row)
    return pixelart.PixelImage(w, h, rows)


def portrait_paths(name):
    """Files that could be this name's portrait, best first: one named
    after it, then its ENEMY_ART pick."""
    key = slug(name)
    out = [os.path.join(PORTRAIT_DIR, key + ".png")]
    from enemies.catalog import ENEMIES
    boss = ENEMIES.get(name, {}).get("boss_portrait")
    if boss:
        out.insert(0, os.path.join(HERE, "images", "bossPortraits", boss + ".png"))
    for who, art in {**PEOPLE_ART, **ENEMY_ART}.items():
        if slug(who) == key:
            out.append(os.path.join(PORTRAIT_DIR, art + ".png"))
    return out


def item_art_paths(item, kind=""):
    """Pack pictures for an item: its ITEM_ART pick, then its class's
    CLASS_ART pick (after the game's own <item>.png / generic<Class>.png)."""
    out = []
    if item in ITEM_ART:
        out.append(os.path.join(ITEM_DIR, ITEM_ART[item] + ".png"))
    if kind in CLASS_ART:
        out.append(os.path.join(ITEM_DIR, CLASS_ART[kind] + ".png"))
    return out


def is_grey(img):
    """True if every solid pixel is a grey (r == g == b): art drawn to be
    tinted, as opposed to full-colour art."""
    return all(p is None or p[3] == 0 or p[0] == p[1] == p[2]
               for row in img.pixels for p in row)


_portraits = {}
# whose picture is another one in the game's own window (a terminal has no
# room for what they hold beside them: there they keep the one that has it)
WINDOW = {"clest": os.path.join(HERE, "images", "clest", "stand.png")}
worn = None            # window/hats.py: fn() -> the folder of the headgear Clest has on, or None
_hers = {}             # id(cells) of her pictures in the window -> how they were asked for


def as_now(cells):
    """A picture of Clest that somebody kept, with the headgear she has on now.
    Any other picture comes back as it is."""
    how = _hers.get(id(cells)) if tui.core.backend is not None else None
    return portrait(["clest"], *how[:3], size=how[3]) if how else cells


def portrait(names, half=False, dim=1.0, flip=False, *, size=16):
    """Cell grid for a portrait in full colour: the first of
    images/portraits/<name>.png that exists (or its ENEMY_ART pick).
    Bigger pictures are shrunk to 16x16; half=True shrinks that to half
    size (8x8) for small screens. dim < 1 darkens it.
    Portraits are drawn facing right; flip=True mirrors one to face left
    (for whoever stands on the right). None if none exists."""
    if isinstance(names, str):
        names = [names]
    window = tui.core.backend is not None
    hat = worn() if worn and window and "clest" in names else None
    key = (tuple(names), half, dim, flip, size, window and any(n in WINDOW for n in names), hat)
    if key not in _portraits:
        cells = None
        paths = [os.path.join(HERE, "images", "clest", hat, "stand.png")] if hat else []
        paths += [p for n in names for p in ([WINDOW[n]] if window and n in WINDOW else []) + portrait_paths(n)]
        for path in paths:
            if pixelart is not None and os.path.exists(path):
                try:
                    img = pixelart.load_animation(path).frames[0]
                except Exception:
                    continue
                img = fit(img, size)
                if half:
                    img = shrink(img)
                if flip:
                    img = pixelart.PixelImage(img.width, img.height,
                                              [row[::-1] for row in img.pixels])
                if dim != 1.0:
                    img = pixelart.PixelImage(img.width, img.height, [
                        [(round(r * dim), round(g * dim), round(b * dim), a)
                         for r, g, b, a in row] for row in img.pixels])
                cells = pixelart.to_cells(img, "color",
                                          transparent_bg=tui.INHERIT)
                break
        _portraits[key] = cells
        if window and names == ["clest"] and cells:
            _hers[id(cells)] = half, dim, flip, size
    return _portraits[key]


def clear_cache():
    """Forget loaded icons (e.g. after you redraw a PNG while testing)."""
    _images.clear()
    _cells.clear()
    _portraits.clear()
    _hers.clear()


class IconLog:
    """A log of (icon, colour, text) entries drawn inside part of a panel.
    Newest at the bottom; older ones are dimmed. Each entry is the icon on
    the left with its text beside it: the first line in the entry's colour,
    the rest plain. Use '\\n' in text to break lines yourself.

        log = IconLog()
        log.add("Clest strikes!\\nGrass Sprite -7 HP", "attack", "green")
        log.draw(panel, top=4, rows=8)
    """

    GAP = 1          # blank rows between entries
    OLD_DIM = 0.45   # how bright older icons are

    def __init__(self, limit=50):
        self.entries = []
        self.limit = limit
        self.shown = None        # chars of the newest entry shown (None = all)
        self.fresh_total = 0     # its full length, set when drawn

    def add(self, text, icon_names="wait", color="gray"):
        self.entries.append((icon_names, color, text))
        del self.entries[:-self.limit]

    def _block(self, entry, width, fresh):
        names, color, text = entry
        cells = icon(names, color, 1.0 if fresh else self.OLD_DIM)
        iw = max((len(r) for r in cells), default=0) if cells else 0
        tw = max(4, width - iw - (1 if iw else 0))
        lines = []
        for part in str(text).split("\n"):
            lines += tui.wrap(part, tw) or [""]
        h = max(len(cells) if cells else 0, len(lines))
        if fresh:
            # typing out: reveal across the wrapped lines (a line break
            # counts as one character), the layout stays put
            self.fresh_total = sum(len(l) + 1 for l in lines) - 1
            if self.shown is not None:
                left, cut = self.shown, []
                for line in lines:
                    cut.append(line[:max(0, left)])
                    left -= len(line) + 1
                lines = cut
        return cells, iw, lines, h, color

    def draw(self, panel, top, rows, col=1, width=None):
        width = width or panel.iw - col - 1
        for r in range(rows):
            panel.write(top + r, " " * panel.iw)
        # fit as many whole entries as possible, newest first
        blocks, used = [], 0
        for i in range(len(self.entries) - 1, -1, -1):
            fresh = i == len(self.entries) - 1
            b = self._block(self.entries[i], width, fresh)
            need = b[3] + (self.GAP if blocks else 0)
            if used + need > rows:
                if not blocks:      # too tall even alone: cut it
                    blocks.append((b, fresh))
                break
            blocks.append((b, fresh))
            used += need
        row = top + rows - min(used, rows)
        for (cells, iw, lines, h, color), fresh in reversed(blocks):
            if cells:
                panel.blit(panel.ix + col, panel.ix + row,
                           cells[: max(0, top + rows - row)],
                           clip=(panel.ix, panel.ix + top,
                                 panel.ix + panel.iw, panel.ix + top + rows))
            tcol = col + iw + (1 if iw else 0)
            # centre the text block against the icon
            off = max(0, (h - len(lines)) // 2)
            for i, line in enumerate(lines):
                r = row + off + i
                if r >= top + rows:
                    break
                fg = "gray" if not fresh else color if i == 0 else None
                panel.write(r, line, col=tcol, fg=fg,
                            bold=fresh and i == 0)
            row += h + self.GAP
