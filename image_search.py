"""Image searcher: find any picture in the images folder. Run python image_search.py

A tool for making the game, not a part of playing it, used with the mouse like
the quest editor. It searches by name, by folder and by color, and only ever
reads the pictures: it never changes, moves or deletes a file.
    python image_search.py "C:\\some other folder"     searches that one instead
"""
import colorsys
import difflib
import os
import re
import subprocess
import sys
import time

try:
    import pygame
except ImportError:
    sys.exit("The image searcher needs pygame. Install it once with:\n\n"
             f"    \"{sys.executable}\" -m pip install pygame\n")

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "images")
SHOWN = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tga")
SOURCES = (".ase", ".aseprite", ".psd", ".xcf", ".kra")     # pygame can't draw these; found by name only
FPS = 60
SIZES = (32, 48, 64, 96, 128, 192)
BACKS = {"Dark": (12, 12, 12), "Gray": (112, 112, 118), "Light": (232, 230, 222)}

# A color to look for -> the swatch that stands for it.
COLORS = {
    "red": (220, 60, 56), "orange": (238, 140, 50), "yellow": (244, 212, 74), "green": (92, 186, 82),
    "cyan": (76, 208, 214), "blue": (72, 116, 226), "purple": (154, 88, 214), "pink": (238, 130, 184),
    "brown": (138, 90, 54), "white": (236, 236, 236), "gray": (134, 134, 140), "black": (34, 34, 38),
}
ENOUGH = .2         # this much of a picture has to be of a color to be found by it

# Words that find each other. What has the word itself in its name comes first.
RELATED = [line.split() for line in """
heal health cure mend regeneration recovery restore aid bandage heart revive
poison venom toxic toxin infection disease parasite muck
fire flame burn burning burnt ember ignition fireball blaze heat lava magma campfire
ice frost freeze cold snow frozen iced icicle hypothermia shiver
lightning thunder bolt shock spark electric voltage overvoltage thundercloud
water wave tidal rain flood aqua drink drop
wind air gale tornado updraft tailwind breeze
earth rock stone quake boulder pebbles cobblestones
light glow sun star starlight illuminate shine holo
dark darkness shadow night void black
blood bleed bleeding wound
sword blade slash cut cleave dagger knife
bow arrow quiver shot shoot
staff wand rod
shield guard block defend defense barrier ward protective parry
armor chestplate mail shoulder shingles
helmet hat cap headgear hood crown circlet tiara
boots shoes laces legging feet
gloves glove bracer hands
potion elixir philter tonic flask bottle phial vial ampoule
book tome spellbook grimoire codex notebook journal ledger
scroll map letter note paper parchment
gem crystal jewel emerald sapphire amethyst topaz garnet ruby diamond opal peridot aquamarine onyx jade shard
gold coin money doubloon silver treasure cash currency
wood log plank branch driftwood timber twig stick
metal ingot ore iron steel copper bronze brass
herb leaf plant sprig root flower weed grass
flower rose tulip lotus orchid bouquet blossom petal
mushroom fungi shiitake enoki truffles puffball spore glowcap
meat steak beef ham pork chicken ribs sausage meatballs
bread loaf baguette bagel bun toast roll
sweet sweets candy cake cookie chocolate dessert lollipop
fish eel salmon squid shrimp crab lobster clam
fruit apple banana grape mango melon watermelon berry cherry
cloth fabric textiles silk cotton burlap velvet yarn thread
leather pelt fur hide skin
bone skull skeleton undead death dead
speed haste quick fast swift rush sprint dash run
slow snail fatigue tired sleep
strength power attack damage might
stealth hidden invisible hide camouflage sneak
fear scare terror threat
stun daze confuse confusion
eye sight vision see look watch
lock key unlock chest
trap snare
music song lute harp drum flute horn rhythm tune
craft crafting forge smith tools hammer
time clock countdown hourglass delay
frog toad
dragon drake wyvern
bug insect ant bee beetle spider cicada
""".strip().splitlines()]


# ================================================================ the folder
def words_of(name):
    """'evenBabierLynx_01c' -> ['even', 'babier', 'lynx', '01c']"""
    name = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z]{2})(?=\d)", " ", name)
    return [w for w in re.split(r"[\W_]+", name.lower()) if w]


def folder_words(part):
    """How a folder is written in the list: '03_Food_Drink' -> 'Food Drink'"""
    return re.sub(r"^\d+[_ ]+", "", part).replace("_", " ") or part


PACKS = re.compile(r"^(food|potions|materials|gems|quest)_(?=[a-z])")     # these start every name of an item pack


class Picture:
    def __init__(self, root, path, size, changed):
        self.path, self.size, self.changed = path, size, changed
        self.rel = os.path.relpath(path, root).replace(os.sep, "/")
        folder, _, self.file = self.rel.rpartition("/")
        self.name, self.ext = os.path.splitext(self.file)
        parts = [p for p in folder.split("/") if p]
        if len(parts) > 1 and parts[-1].lower() == "icons":
            parts.pop()                      # (the icons of a sheet, beside it)
        self.folder = "/".join(parts)
        self.short = PACKS.sub("", self.name).replace("_", " ")
        self.words = words_of(self.name)
        self.plain = " ".join(self.words)
        self.around = " ".join(w for p in parts for w in words_of(p))
        self.image = self.colors = None      # once it is read
        self.broken = self.ext.lower() not in SHOWN

    def read(self):
        """Its picture as it is in the file, and its colors. Once."""
        if self.image is None and not self.broken:
            try:
                self.image = pygame.image.load(self.path)
                if pygame.display.get_surface():
                    self.image = self.image.convert_alpha()
                self.colors = colors_of(self.image)
            except (pygame.error, OSError, ValueError):
                self.broken = True
                self.image = None
        return self.image


def color_name(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
    h *= 360
    if v < .2:
        return "black"
    if s < .16:
        return "white" if v > .82 else "gray"
    if h < 15 or h >= 345:
        return "pink" if s < .5 and v > .75 else "red" if v > .4 or s > .7 else "brown"
    if h < 45:
        return "brown" if v < .68 or s < .45 else "orange"
    if h < 68:
        return "brown" if v < .45 else "yellow"
    if h < 165:
        return "green"
    if h < 198:
        return "cyan"
    if h < 255:
        return "blue"
    if h < 292:
        return "purple"
    return "pink" if v > .6 else "purple"


def colors_of(image):
    """{color: how much of the picture has it, 0 to 1}. Black counts for little: it is mostly outlines."""
    w, h = image.get_size()
    step = max(1, -(-max(w, h)//24))
    counts = {}
    for y in range(step//2, h, step):
        for x in range(step//2, w, step):
            r, g, b, a = image.get_at((x, y))
            if a >= 128:
                name = color_name(r, g, b)
                counts[name] = counts.get(name, 0) + (.3 if name == "black" else 1)
    whole = sum(counts.values())
    return {name: n/whole for name, n in counts.items()} if whole else {}


class Library:
    """Every picture in the folder, and the searching."""

    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.pictures = []
        self.scan()

    def scan(self):
        """Reads the folder again. What didn't change keeps what was read. True if anything did."""
        old = {p.path: p for p in self.pictures}
        new = []
        for folder, inside, files in os.walk(self.root):
            inside.sort(key=str.lower)
            for file in files:
                if os.path.splitext(file)[1].lower() not in SHOWN + SOURCES:
                    continue
                path = os.path.join(folder, file)
                try:
                    about = os.stat(path)
                except OSError:
                    continue
                known = old.get(path)
                if known and (known.size, known.changed) == (about.st_size, about.st_mtime):
                    new.append(known)
                else:
                    new.append(Picture(self.root, path, about.st_size, about.st_mtime))
        new.sort(key=lambda p: (p.folder.lower(), p.name.lower()))
        differs = [id(p) for p in new] != [id(p) for p in self.pictures]
        self.pictures = new
        self.unread = [p for p in reversed(new) if p.image is None and not p.broken]
        self.vocabulary = sorted({w for p in new for w in (*p.words, *p.around.split()) if len(w) > 2 and w.isalpha()})
        return differs

    def read_some(self, seconds):
        """Reads pictures for that long, so that the window never waits for them."""
        until = time.perf_counter() + seconds
        while self.unread and time.perf_counter() < until:
            self.unread.pop().read()

    def spelled(self, word):
        """The word, or the closest one that is in the folder if nothing has it."""
        if len(word) < 4 or any(word in p.plain or word in p.around for p in self.pictures):
            return word
        if related(word):
            return word
        close = difflib.get_close_matches(word, self.vocabulary, 1, .72)
        return close[0] if close else word

    def search(self, text="", folder=None, color=None):
        """(what was found, best first; the words as they were understood)"""
        words = [self.spelled(w) for w in words_of(text)]
        kin = {w: related(w) for w in words}
        found = []
        for n, p in enumerate(self.pictures):
            if folder is not None and not (p.folder == folder or p.folder.startswith(folder + "/") or folder == ""):
                continue
            share = 0
            if color:
                share = (p.colors or {}).get(color, 0)
                if share < ENOUGH:
                    continue
            score = 0
            for w in words:
                s = self.score(p, w, kin[w])
                if not s:
                    break
                score += s
            else:
                if words and p.plain == " ".join(words):
                    score += 10
                found.append((-score, -round(share, 1), n, p))
        found.sort(key=lambda f: f[:3])
        return [f[3] for f in found], words

    @staticmethod
    def score(p, word, kin):
        if word in p.words:
            return 6
        if any(w.startswith(word) for w in p.words):
            return 5
        if len(word) > 1 and word in p.plain.replace(" ", ""):
            return 4
        if any(w.startswith(word) for w in p.around.split()):
            return 3
        if any(w in kin for w in p.words):
            return 1
        return 0


def related(word):
    """The words that mean about the same, without the word itself."""
    forms = {word, word[:-1] if word.endswith("s") else word + "s"}
    return {w for group in RELATED if forms & set(group) for w in group} - {word}


# ================================================================ getting it out of here
def copy(text):
    """To the clipboard. True if that worked."""
    if os.name == "nt":
        try:
            quiet = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            coded = text.encode("ascii") if text.isascii() else text.encode("utf-16")
            subprocess.run(["clip"], input=coded, check=True, creationflags=quiet, timeout=5)
            return True
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        pygame.scrap.put(pygame.SCRAP_TEXT, text.encode())
        return True
    except Exception:                        # (no clipboard here)
        return False


def show_in_folder(path):
    try:
        if os.name == "nt":
            subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')
        else:
            subprocess.Popen(["open", "-R", path] if sys.platform == "darwin" else ["xdg-open", os.path.dirname(path)])
        return True
    except OSError:
        return False


def fitted(image, size):
    """As big as fits in size x size, without the empty edges: whole steps up, so pixels stay square."""
    drawn = image.get_bounding_rect()
    if drawn.w and drawn.h:
        image = image.subsurface(drawn)
    w, h = image.get_size()
    k = min(size/w, size/h)
    if k >= 1:
        return pygame.transform.scale(image, (w*int(k), h*int(k)))
    return pygame.transform.smoothscale(image, (max(1, round(w*k)), max(1, round(h*k))))


# ================================================================ the window
class Searcher:
    def __init__(self, display, root=IMAGES):
        from window.desk import Desk
        self.desk = Desk(display)
        self.library = Library(root)
        self.text, self.folder, self.color = "", None, None
        self.size, self.back = 64, "Dark"
        self.chosen = None
        self.closed = False
        self.said, self.said_at = "", -9
        self.small, self.found, self.asked = {}, [], None
        self.long = {}                       # how long each scrolled list was the last time
        self.across, self.last_press = 1, (0, None)

    def say(self, text):
        self.said, self.said_at = text, time.monotonic()

    def frame(self, events):
        d = self.desk
        for e in events:
            if e.type == pygame.QUIT:
                self.closed = True
            elif e.type == pygame.VIDEORESIZE:
                d.fit(pygame.display.get_surface())
                self.small.clear()
            elif e.type == pygame.WINDOWFOCUSGAINED and self.library.scan():
                self.small.clear()           # (files came or went while they were elsewhere)
                self.asked = None
        self.library.read_some(.006)
        d.begin(events)
        self.keys()
        d.display.set_clip(None)
        d.display.fill((12, 12, 12))
        w, h = d.display.get_size()
        top, foot = round(d.r*3.1), round(d.r*1.2)
        left, right = 32*d.u, 36*d.u
        self.search_row(w)
        self.look()
        self.folders(pygame.Rect(0, top, left, h-top-foot))
        self.grid(pygame.Rect(left+d.u, top, w-left-right-2*d.u, h-top-foot))
        self.about(pygame.Rect(w-right, top, right, h-top-foot))
        self.foot(pygame.Rect(0, h-foot, w, foot))
        d.end()
        d.focus = "search"                   # typing always searches

    def keys(self):
        """The keys that aren't typing. The rest goes to the search field."""
        d, rest = self.desk, []
        moves = {pygame.K_LEFT: -1, pygame.K_RIGHT: 1, pygame.K_UP: -self.across, pygame.K_DOWN: self.across}
        for key, mod in d.keys:
            ctrl = mod & pygame.KMOD_CTRL
            if key in moves and self.found:
                at = self.found.index(self.chosen) if self.chosen in self.found else None
                self.chosen = self.found[0 if at is None else max(0, min(len(self.found)-1, at + moves[key]))]
                self.follow = True
            elif key == pygame.K_ESCAPE:
                self.text, self.folder, self.color = "", None, None
                d.caret = 0
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER) or ctrl and key == pygame.K_c:
                self.copy_path()
            elif key != pygame.K_TAB:
                rest.append((key, mod))
        d.keys = rest
        if pygame.key.get_mods() & pygame.KMOD_CTRL and d.wheel:
            self.resize(1 if d.wheel > 0 else -1)
            d.wheel = 0

    follow = False

    def resize(self, by):
        self.size = SIZES[max(0, min(len(SIZES)-1, SIZES.index(self.size)+by))]
        self.follow = True

    def copy_path(self):
        if self.chosen:
            self.copied("images/" + self.chosen.rel if self.library.root == IMAGES else self.chosen.path)

    def copied(self, text):
        self.say(f"Copied: {text}" if copy(text) else "The clipboard couldn't be reached.")

    # ---- the rows on top
    def search_row(self, w):
        from window.desk import FAINT, GOLD, LINE, SOFT
        d = self.desk
        u, r = d.u, d.r
        d.pane((0, 0, w, round(r*2.8)))
        y = r//4
        self.text = d.field("search", (u, y, w - 40*u, r), self.text)
        if not self.text:
            d.write(2*u + u//2, y + (r-d.ch)//2, "Type to search: a name, a folder, or what it is about", FAINT)
        x = w - 38*u
        if d.button((x, y, 10*u, r), "Clear", enabled=bool(self.text or self.color or self.folder is not None), tip="Esc"):
            self.text, self.folder, self.color = "", None, None
            d.caret = 0
        d.write(x+12*u, y+r//6, "size", SOFT)
        step = d.button((x+17*u, y, 4*u, r), "-", enabled=self.size > SIZES[0], tip="Smaller pictures (Ctrl and the wheel)")*-1 + \
            d.button((x+22*u, y, 4*u, r), "+", enabled=self.size < SIZES[-1], tip="Bigger pictures (Ctrl and the wheel)")
        if step:
            self.resize(step)
        if d.button((x+27*u, y, 10*u, r), self.back, tip="What is behind the pictures"):
            names = list(BACKS)
            self.back = names[(names.index(self.back)+1) % len(names)]
        y += round(r*1.3)
        d.write(u, y+r//6, "color", SOFT)
        x = 8*u
        for name, color in COLORS.items():
            box = pygame.Rect(x, y, 4*u, r)
            over = d.inside(box)
            d.pane(box, color, GOLD if self.color == name else SOFT if over else LINE)
            if self.color == name:
                pygame.draw.rect(d.display, GOLD, box.inflate(u//2, u//2), max(2, u//4))
            if over:
                d.tip = f"Pictures with a lot of {name}"
            if d.hit(box):
                self.color = None if self.color == name else name
            x += 5*u
        if self.color and self.library.unread:
            d.write(x+u, y+r//6, "still reading the colors...", FAINT)

    def look(self):
        """Searches again if anything about the search is different."""
        lib = self.library
        ask = self.text, self.folder, self.color, id(lib.pictures), self.color and len(lib.unread)//100
        if ask == self.asked:
            return
        if self.asked is None or ask[:3] != self.asked[:3]:
            self.desk.scrolls["grid"] = 0
        self.asked = ask
        self.found, self.words = lib.search(self.text, self.folder, self.color)
        everywhere = self.found if self.folder is None else lib.search(self.text, None, self.color)[0]
        self.everywhere = len(everywhere)
        self.counts = {}
        for p in everywhere:
            parts = p.folder.split("/") if p.folder else []
            for n in range(1, len(parts)+1):
                key = "/".join(parts[:n])
                self.counts[key] = self.counts.get(key, 0) + 1
        if self.chosen not in self.found:
            self.chosen = self.found[0] if self.found else None

    # ---- the folders
    def folders(self, rect):
        from window.desk import FAINT, GOLD, HOVER, INK, SOFT
        d = self.desk
        u, r = d.u, d.r
        d.pane(rect)
        d.display.set_clip(rect)
        rows = [(None, 0, "Everything", self.everywhere)]
        shown = dict(self.counts)
        if self.folder:
            shown.setdefault(self.folder, 0)     # (the one that is open stays, so it can be left)
        for key in sorted(shown, key=lambda k: k.lower().split("/")):
            rows.append((key, key.count("/")+1, folder_words(key.rpartition("/")[2]), shown[key]))
        y = rect.y + r//4 - d.scroll("folders", rect, self.long.get("folders", 0))
        start = y
        for key, deep, name, count in rows:
            box = pygame.Rect(rect.x, y, rect.w-u, r)
            on = key == self.folder
            if on or d.inside(box):
                d.pane(box, (74, 62, 26) if on else HOVER)
            d.write(box.x + u + 2*u*max(0, deep-1), y+r//6, name, GOLD if on else INK if deep < 2 else SOFT, box.w - 8*u - 2*u*deep)
            d.write(box.x, y+r//6, count, FAINT, box.w-u, right=True)
            if d.hit(box):
                self.folder = None if on else key
            y += r
        self.long["folders"] = y-start + r//2
        d.display.set_clip(None)

    # ---- the pictures
    def thumb(self, p, size):
        key = p.path, p.changed, size
        s = self.small.get(key)
        if s is None and p.read():
            if len(self.small) > 3000:
                self.small.clear()
            s = self.small[key] = fitted(p.image, size)
        return s

    def grid(self, rect):
        from window.desk import FAINT, GOLD, HOVER, LINE, SOFT
        d = self.desk
        u, r = d.u, d.r
        if not self.found:
            d.write(rect.x+u, rect.y+r, "Nothing found.", SOFT)
            d.write(rect.x+u, rect.y+2*r, "Try fewer words, another color, or Esc for everything.", FAINT, rect.w-2*u)
            return
        px = round(self.size*max(1, u/8))
        cell = max(px + 2*u, 12*u)
        self.across = max(1, (rect.w-2*u)//cell)
        wide = (rect.w-2*u)//self.across
        tall = px + 2*d.ch + u + u//2
        long = -(-len(self.found)//self.across)*tall
        if self.follow and self.chosen in self.found:
            y = self.found.index(self.chosen)//self.across*tall
            d.scrolls["grid"] = max(y+tall-rect.h, min(y, d.scrolls.get("grid", 0)))
        self.follow = False
        d.display.set_clip(rect)
        at = d.scroll("grid", rect, long)
        first = at//tall*self.across
        for n in range(first, min(len(self.found), first + (rect.h//tall+2)*self.across)):
            p = self.found[n]
            box = pygame.Rect(rect.x + n % self.across*wide, rect.y + n//self.across*tall - at, wide-u//2, tall-u//2)
            over, on = d.inside(box), p is self.chosen
            d.pane(box, (74, 62, 26) if on else HOVER if over else (22, 21, 26))
            seat = pygame.Rect(box.x + (box.w-px)//2, box.y+u//2, px, px)
            d.pane(seat, BACKS[self.back])
            s = self.thumb(p, px)
            if s:
                d.display.blit(s, s.get_rect(center=seat.center))
            else:
                d.write(seat.x, seat.centery-d.ch//2, p.ext, FAINT, seat.w, center=True)
            rows = [row.strip() for _, row in d.rows(p.short, box.w-u)]
            if len(rows) > 2:
                rows = [rows[0], rows[1][:-3] + "..."]
            for k, row in enumerate(rows):
                d.write(box.x+u//2, seat.bottom+u//4 + k*d.ch, row, GOLD if on else SOFT, box.w-u, center=True)
            pygame.draw.rect(d.display, GOLD if on else LINE, box, 1)
            if over:
                d.tip = p.rel
            if d.hit(box):
                now = time.monotonic()
                if self.last_press[1] is p and now-self.last_press[0] < .4:
                    self.copy_path()
                self.last_press = now, p
                self.chosen = p
        d.display.set_clip(None)

    # ---- the one that is chosen
    def about(self, rect):
        from window.desk import FAINT, GOLD, LINE, SOFT
        d, p = self.desk, self.chosen
        u, r = d.u, d.r
        d.pane(rect)
        if not p:
            return
        side = min(rect.w-2*u, rect.h//2)
        seat = pygame.Rect(rect.x+u + (rect.w-2*u-side)//2, rect.y+u, side, side)
        d.pane(seat, BACKS[self.back], LINE)
        s = self.thumb(p, side-u)
        if s:
            d.display.blit(s, s.get_rect(center=seat.center))
        else:
            d.write(seat.x, seat.centery-d.ch//2, f"{p.ext} can't be shown here", FAINT, seat.w, center=True)
        x, w = rect.x+u, rect.w-2*u
        y = d.note(x, seat.bottom+r//2, p.name, w, GOLD)
        about = f"{p.image.get_width()} x {p.image.get_height()} pixels" if p.image else p.ext[1:] + " file"
        y = d.note(x, y+r//4, about, w)
        y = d.note(x, y, "images/" + p.rel.rpartition("/")[0] if self.library.root == IMAGES else os.path.dirname(p.path), w, FAINT)
        y += r//2
        if d.button((x, y, w, r), "Copy name", tip=f"Copies {p.name}"):
            self.copied(p.name)
        y += round(1.2*r)
        if d.button((x, y, w, r), "Copy path", tip="Enter, or click a picture twice"):
            self.copy_path()
        y += round(1.2*r)
        if d.button((x, y, w, r), "Show in its folder", tip="Opens the folder with this file picked"):
            self.say("Opening its folder..." if show_in_folder(p.path) else "The folder couldn't be opened.")

    def foot(self, rect):
        from window.desk import FAINT, GOLD, GREEN, SOFT
        d = self.desk
        d.pane(rect)
        y = rect.y + (rect.h-d.ch)//2
        count = f"{len(self.found)} of {len(self.library.pictures)} pictures"
        asked = words_of(self.text)
        if self.words != asked:
            count += f", for \"{' '.join(self.words)}\""
        w = d.write(d.u, y, count, GOLD if self.words != asked else SOFT)
        fresh = time.monotonic()-self.said_at < 3
        d.write(w+4*d.u, y, self.said if fresh else d.tip, GREEN if fresh else FAINT, rect.w-w-6*d.u, right=True)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else IMAGES
    if not os.path.isdir(root):
        sys.exit(f"There is no folder {root}")
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption("Image searcher")
    w, h = pygame.display.get_desktop_sizes()[0]
    display = pygame.display.set_mode((round(w*.92), round(h*.86)), pygame.RESIZABLE)
    pygame.key.set_repeat(350, 40)
    searcher = Searcher(display, root)
    pygame.key.start_text_input()
    clock = pygame.time.Clock()
    while not searcher.closed:
        clock.tick(FPS)
        searcher.frame(pygame.event.get())
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
