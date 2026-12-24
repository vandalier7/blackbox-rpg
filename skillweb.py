"""The active skill web: node states, the learn action and the pixel view.

A node is in one of three states:

- undiscovered: not drawn at all;
- unlocked: drawn grey, details shown, and it can be learned;
- learned: bought with skill points, drawn in its stat colors.

The four attribute roots start learned. A node is unlocked (discovered) as
soon as any node *before* it (a neighbor closer to the roots) is learned.
The view in this file is demo-only so far.
"""

import math
import time

import active_skills
import sound
import screen_sizes
import tui
import weapons


# Bright ANSI shades of weapons.ATTR_COLORS, as hex so pixels can mix them.
STAT_HEX = {"BRU": "#f14c4c", "DEX": "#f5f543", "VIT": "#23d18b", "TEN": "#3b8eea"}

LEARN_COST = 1


def learn_cost(key):
    skill = active_skills.SKILLS.get(key)
    return 2 if skill and skill.ring == 2 else LEARN_COST


def cost_label(key):
    cost = learn_cost(key)
    return f"{cost} Skill Point" + ("s" if cost != 1 else "")

UNDISCOVERED, UNLOCKED, LEARNED = "undiscovered", "unlocked", "learned"


class SkillTree:
    """Progress through a web of nodes. `points=None` means unlimited."""

    def __init__(self, nodes, edges, roots, learned=(), points=None,
                 attrs=None, requirements=None):
        self.nodes, self.edges, self.roots = nodes, tuple(edges), tuple(roots)
        self.learned = set(roots) | set(learned)
        self.points = points
        self.attrs = attrs                    # base attributes; None skips checks
        self.requirements = REQUIREMENTS if requirements is None else requirements
        self.neighbors = {key: [] for key in nodes}
        for a, b in self.edges:
            self.neighbors[a].append(b)
            self.neighbors[b].append(a)
        # Distance from the nearest root decides what comes "before" what.
        self.depth = {key: 0 for key in self.roots}
        frontier = list(self.roots)
        while frontier:
            nxt = []
            for key in frontier:
                for other in self.neighbors[key]:
                    if other not in self.depth:
                        self.depth[other] = self.depth[key] + 1
                        nxt.append(other)
            frontier = nxt
        self._branches = {}

    def before(self, key):
        """Neighbors one step closer to the roots."""
        d = self.depth.get(key)
        return [n for n in self.neighbors[key] if d is not None and self.depth.get(n, d) < d]

    def branches(self, key):
        """The roots a node descends from, in root order (two for a hybrid)."""
        if key not in self._branches:
            if key in self.roots:
                found = {key}
            else:
                found = set()
                for parent in self.before(key):
                    found.update(self.branches(parent))
            self._branches[key] = tuple(r for r in self.roots if r in found)
        return self._branches[key]

    def state(self, key):
        if key in self.learned:
            return LEARNED
        if any(p in self.learned for p in self.before(key)):
            return UNLOCKED
        return UNDISCOVERED

    def visible(self, key):
        return self.state(key) != UNDISCOVERED

    def affordable(self, cost):
        return self.points is None or self.points >= cost

    def spend(self, cost):
        if self.points is not None:
            self.points -= cost

    def why_not_learn(self, key):
        state = self.state(key)
        if state == LEARNED:
            return "Already learned."
        if state != UNLOCKED:
            return "Learn a skill before it first."
        missing = self.missing(key)
        if missing:
            return "Needs " + ", ".join(f"{a} {n}" for a, n in missing) + "."
        if not self.affordable(learn_cost(key)):
            return "Not enough Skill Points."
        return None

    def requires(self, key):
        """[(attribute, minimum base value)] to learn `key`."""
        return [(a, n) for a, n in self.requirements.get(key, {}).items()]

    def missing(self, key):
        """The requirements Clest's base attributes don't meet yet."""
        if self.attrs is None:
            return []
        return [(a, n) for a, n in self.requires(key) if self.attrs.get(a, 0) < n]

    def learn(self, key):
        if self.why_not_learn(key):
            return False
        self.spend(learn_cost(key))
        self.learned.add(key)
        return True


# ------------------------------------------------------------ sample web

# name, world pixel x/y, description. Keys and x/y are fixed (saves store
# learned keys); skill names and details come from active_skills.py below.
DEMO_NODES = {
    "BRU": ("Brutality", 0, -7, "Raises brute force damage."),
    "DEX": ("Dexterity", 7, 0, "Raises damage with finesse weapons."),
    "VIT": ("Vitality", 0, 7, "Raises health and defense."),
    "TEN": ("Tenacity", -7, 0, "Raises stamina and resistance."),
    "bash": ("Bash", 0, -19, "A heavy blow.\nSP: 6\nCooldown: 2 turns"),
    "precise": ("Precise Strike", 19, 0, "A high-critical strike.\nSP: 8\nCooldown: 2 turns"),
    "slam": ("Body Slam", 0, 19, "Stuns the target.\nSP: 10\nCooldown: 4 turns"),
    "roar": ("Roar", -19, 0, "Gain BRU as HP falls.\nSP: 5\nCooldown: 4 turns"),
    "crush": ("Crushing Blow", 0, -31, "Sample second-ring skill."),
    "lunge": ("Lunge", 22, -22, "Sample BRU / DEX hybrid."),
    "flurry": ("Flurry", 31, 0, "Sample second-ring skill."),
    "guard": ("Guarded Strike", 22, 22, "Sample DEX / VIT hybrid."),
    "bulwark": ("Bulwark", 0, 31, "Sample second-ring skill."),
    "resolve": ("Iron Resolve", -22, 22, "Sample VIT / TEN hybrid."),
    "defiance": ("Defiance", -31, 0, "Sample second-ring skill."),
    "fury": ("Fury", -22, -22, "Sample TEN / BRU hybrid."),
    # Level 3: each level-2 skill extends once, straight out. PLACEHOLDER names.
    "shatter": ("Shatter", 0, -43, "Sample third-ring skill."),
    "riposte": ("Riposte", 43, 0, "Sample third-ring skill."),
    "stonewall": ("Stonewall", 0, 43, "Sample third-ring skill."),
    "unbroken": ("Unbroken", -43, 0, "Sample third-ring skill."),
    "pounce": ("Pounce", 30, -30, "Sample BRU / DEX hybrid."),
    "counter": ("Counterguard", 30, 30, "Sample DEX / VIT hybrid."),
    "second_wind": ("Second Wind", -30, 30, "Sample VIT / TEN hybrid."),
    "rampage": ("Rampage", -30, -30, "Sample TEN / BRU hybrid."),
    # Level 4: each level-3 cardinal extends three ways, like level 1 does,
    # and neighbouring branches share the side skills. PLACEHOLDER names.
    "cataclysm": ("Cataclysm", 0, -55, "Sample fourth-ring skill."),
    "cuts": ("Thousand Cuts", 55, 0, "Sample fourth-ring skill."),
    "fortress": ("Fortress", 0, 55, "Sample fourth-ring skill."),
    "last_stand": ("Last Stand", -55, 0, "Sample fourth-ring skill."),
    "whirlwind": ("Whirlwind", 39, -39, "Sample BRU / DEX hybrid."),
    "deflect": ("Deflect", 39, 39, "Sample DEX / VIT hybrid."),
    "endure": ("Endure", -39, 39, "Sample VIT / TEN hybrid."),
    "berserk": ("Berserk", -39, -39, "Sample TEN / BRU hybrid."),
}
DEMO_EDGES = (
    ("BRU", "DEX"), ("DEX", "VIT"), ("VIT", "TEN"), ("TEN", "BRU"),
    ("BRU", "bash"), ("DEX", "precise"), ("VIT", "slam"), ("TEN", "roar"),
    ("bash", "crush"), ("precise", "flurry"), ("slam", "bulwark"), ("roar", "defiance"),
    ("bash", "lunge"), ("lunge", "precise"), ("precise", "guard"), ("guard", "slam"),
    ("slam", "resolve"), ("resolve", "roar"), ("roar", "fury"), ("fury", "bash"),
    # level 3
    ("crush", "shatter"), ("flurry", "riposte"), ("bulwark", "stonewall"),
    ("defiance", "unbroken"), ("lunge", "pounce"), ("guard", "counter"),
    ("resolve", "second_wind"), ("fury", "rampage"),
    # level 4
    ("shatter", "cataclysm"), ("riposte", "cuts"), ("stonewall", "fortress"),
    ("unbroken", "last_stand"),
    ("shatter", "whirlwind"), ("whirlwind", "riposte"), ("riposte", "deflect"),
    ("deflect", "stonewall"), ("stonewall", "endure"), ("endure", "unbroken"),
    ("unbroken", "berserk"), ("berserk", "shatter"),
)

DEMO_NODES = active_skills.web_nodes(DEMO_NODES)


# Base attribute (no gear) needed to learn a node. Level 1 skills need 10
# in their own stat. Ring 2 needs 20 in one stat or 15 in both.
REQUIREMENTS = {
    "bash": {"BRU": 10}, "precise": {"DEX": 10},
    "slam": {"VIT": 10}, "roar": {"TEN": 10},
    "crush": {"BRU": 20}, "flurry": {"DEX": 20},
    "bulwark": {"VIT": 20}, "defiance": {"TEN": 20},
    "lunge": {"BRU": 15, "DEX": 15}, "guard": {"DEX": 15, "VIT": 15},
    "resolve": {"VIT": 15, "TEN": 15}, "fury": {"TEN": 15, "BRU": 15},
}


def game_tree(seeker):
    """The active web for Clest, using her own skill points and attributes."""
    return SkillTree(DEMO_NODES, DEMO_EDGES, weapons.ATTRS,
                     learned=seeker.active_skills & set(DEMO_NODES),
                     points=seeker.skill_points, attrs=seeker.attrs)


def demo_tree():
    """A fresh sample web: roots learned, unlimited skill points."""
    return SkillTree(DEMO_NODES, DEMO_EDGES, weapons.ATTRS, points=None)


# ------------------------------------------------------------ colors

def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t=0.5):
    """Blend two #rrggbb colors; t=0 is a, t=1 is b."""
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


EDGE_OPEN = "#484c52"        # both ends visible, not both learned
EDGE_LEARNED = "#f5d56c"     # both ends learned: the path from the roots
UNLOCKED_RING, UNLOCKED_FILL = "#62666d", "#25292f"
SELECT = "#ffffff"


def edge_color(tree, a, b):
    """None when the connector should not be drawn."""
    sa, sb = tree.state(a), tree.state(b)
    if UNDISCOVERED in (sa, sb):
        return None
    if sa == sb == LEARNED:
        return EDGE_LEARNED
    return EDGE_OPEN


def node_pixels(tree, key, radius):
    """{(dx, dy): color} for one node, centered on (0, 0)."""
    state = tree.state(key)
    out = {}
    if state == UNDISCOVERED:
        return out
    branches = tree.branches(key) or tree.roots[:1]
    a = STAT_HEX[branches[0]]
    b = STAT_HEX[branches[-1]]
    # Hybrids are split on a diagonal: the line between the two roots'
    # positions points across it, so each half faces its own branch.
    ax, ay = tree.nodes[branches[0]][1:3]
    bx, by = tree.nodes[branches[-1]][1:3]
    vx, vy = bx - ax, by - ay
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            ring = max(abs(dx), abs(dy)) == radius
            if state == UNLOCKED:
                out[dx, dy] = UNLOCKED_RING if ring else UNLOCKED_FILL
                continue
            side = dx * vx + dy * vy
            out[dx, dy] = a if side < 0 else b if side > 0 else mix(a, b)
    if state == LEARNED and radius >= 2:
        out[0, 0] = mix(out[0, 0], "#ffffff", 0.55)
    return out


# ------------------------------------------------------------ the view

class SkillWebView:
    """A camera-driven pixel web over a SkillTree."""

    BG = "#101216"
    HELP = "Arrows/WASD: move   Enter: zoom, then learn   Esc: back"
    REVEAL_SECONDS = 1.0    # dots travel out to newly unlocked nodes

    def __init__(self, scr, tree):
        self.scr = scr
        self.tree = tree
        self.nodes = tree.nodes
        self.selected = tree.roots[0]
        self.zoomed = False
        _, x, y, _ = self.nodes[self.selected]
        self.camera = (float(x), float(y), 1.0)
        self.start = self.target = self.camera
        self.started = self.duration = 0.0
        self.message = None
        self.reveal = None      # (new node keys, start time) while dots travel
        self.frame = tui.Panel(scr, 0, 0, 1, 1, title="Skills",
                               border="double", border_color="yellow", bg=self.BG,
                               layout=screen_sizes.full)
        self.tip = tui.Panel(scr, 0, 0, 1, 1, border="round",
                             border_color="gray", bg=self.BG)
        self.info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info", bg=self.BG,
                                  center_headings=True, layout=self.info_layout)
        self.frame.on_draw = lambda p: self.draw()
        self.frame.add_ticker(self.tick)
        self.draw()

    @staticmethod
    def info_layout(cols, rows):
        width = min(32, max(18, cols // 3))
        return (max(1, cols - width - 2), 2, width, max(4, rows - 5))

    def transition(self, now):
        """Smoothstep from the current camera, even if interrupted mid-pan."""
        if not self.duration:
            return False
        t = min(1.0, max(0.0, (now - self.started) / self.duration))
        eased = t * t * (3 - 2 * t)
        self.camera = tuple(a + (b - a) * eased for a, b in zip(self.start, self.target))
        if t >= 1:
            self.camera = self.target
            self.duration = 0.0
        return True

    def focus(self, node, zoomed=None, now=None):
        now = time.monotonic() if now is None else now
        self.transition(now)
        self.selected = node
        if zoomed is not None:
            self.zoomed = zoomed
        _, x, y, _ = self.nodes[node]
        self.start = self.camera
        self.target = (float(x), float(y), 1.55 if self.zoomed else 1.0)
        self.started, self.duration = now, 0.30
        self.draw()

    def revealing(self, now=None):
        """How far the reveal has run (0..1), or None when there is none."""
        if self.reveal is None:
            return None
        now = time.monotonic() if now is None else now
        t = (now - self.reveal[1]) / self.REVEAL_SECONDS
        if t >= 1:
            self.reveal = None
            sound.play("open")
            return None
        return max(0.0, t)

    def tick(self, now):
        moving = self.transition(now)
        if moving or self.reveal is not None:
            self.revealing(now)
            self.draw()
            return True
        return False

    def move(self, dx, dy):
        _, x, y, _ = self.nodes[self.selected]
        candidates = []
        for key in self.tree.neighbors[self.selected]:
            if not self.tree.visible(key):
                continue
            _, nx, ny, _ = self.nodes[key]
            vx, vy = nx - x, ny - y
            distance = math.hypot(vx, vy)
            alignment = (vx * dx + vy * dy) / distance
            if alignment > 0.05:
                candidates.append((-alignment, distance, key))
        self.message = None
        if candidates:
            self.focus(min(candidates)[2])

    def ask_learn(self):
        """Enter while zoomed: confirm (No by default), then learn."""
        key = self.selected
        if self.tree.state(key) == LEARNED:
            with self.scr.lock:
                self.focus(key, False)
            return
        reason = self.tree.why_not_learn(key)
        if not reason:
            points = self.tree.points
            question = f"Learn [{self.nodes[key][0]}] for {cost_label(key)}?"
            note = "Remaining Skill Points: " + (
                "unlimited" if points is None else str(points))
            width = min(50, max(30, len(question) + 6, len(note) + 6))
            if not tui.confirm(self.scr, question, width=width,
                               default_no=True, note=note):
                return
        with self.scr.lock:
            self.learn()

    def learn(self):
        """Learn the selected node, or say why not."""
        key = self.selected
        reason = self.tree.why_not_learn(key)
        if reason:
            sound.play("error")
            self.message = (reason, "red")
        else:
            seen = {k for k in self.nodes if self.tree.visible(k)}
            self.tree.learn(key)
            sound.play("coin")
            new = {k for k in self.nodes if self.tree.visible(k)} - seen
            if new:
                self.reveal = (new, time.monotonic())
            self.message = (f"Learned [{self.nodes[key][0]}].", "yellow")
        self.draw()

    def describe(self, key):
        """(title, status line, status color, body) as the player may see it."""
        state = self.tree.state(key)
        name, _, _, details = self.nodes[key]
        needs = self.tree.requires(key)
        req = ""
        if needs:
            missing = dict(self.tree.missing(key))
            req = "\nRequires: " + ", ".join(
                f"{a} {n}" + (" (not met)" if a in missing else "") for a, n in needs)
        if state == UNLOCKED:
            return (name, "Unlocked", "gray",
                    f"{details}\n\nCost: {cost_label(key)}{req}\nEnter: learn")
        return name, "Learned", "yellow", details + ("\n" + req if req else "")

    def points_text(self):
        points = self.tree.points
        return "Skill Points: " + ("unlimited" if points is None else str(points))

    def draw(self):
        p = self.frame
        p.clear_content()
        w, h = p.iw, p.ih
        if w < 8 or h < 5:
            self.tip.visible = self.info.visible = False
            return
        # Each terminal cell holds two square pixels, one in each half.
        ph = (h - 1) * 2
        cx, cy = w // 2, ph // 2
        camx, camy, scale = self.camera
        # Snap the camera translation once, so every pixel shifts together.
        # Rounding each translated position separately makes dots crawl.
        ox, oy = cx - round(camx * scale), cy - round(camy * scale)

        def project(x, y):
            return ox + round(x * scale), oy + round(y * scale)

        tree = self.tree
        # Newly unlocked nodes wait until the dots have travelled out to them.
        progress = self.revealing()
        hidden = self.reveal[0] if progress is not None else set()
        visible = [key for key in self.nodes if tree.visible(key) and key not in hidden]
        centers = {key: project(*self.nodes[key][1:3]) for key in visible}
        pixels = {}

        def pixel(x, y, color):
            if 0 <= x < w and 0 <= y < ph:
                pixels[x, y] = color

        # Anchor the dots in world space rather than regenerating them from
        # rounded screen endpoints; they stay attached to the web as it pans.
        # Draw grey first so yellow connectors win shared dots.
        rank = {EDGE_OPEN: 0, EDGE_LEARNED: 1}
        edges = [(edge_color(tree, a, b), a, b) for a, b in tree.edges]
        edges = sorted((e for e in edges if e[0]), key=lambda e: rank[e[0]])
        for color, a, b in edges:
            if a in hidden and b in hidden:
                continue
            reach = 1.0
            if a in hidden:                  # always grow from the shown end
                a, b = b, a
            if b in hidden:
                reach = progress
            ax, ay = self.nodes[a][1:3]
            bx, by = self.nodes[b][1:3]
            length = math.hypot(bx - ax, by - ay)
            for step in range(0, math.ceil(length), 3):
                if step > reach * length:
                    break
                t = step / max(1, length)
                x, y = project(ax + (bx - ax) * t, ay + (by - ay) * t)
                pixel(x, y, color)

        # Precisely 3x3 or 5x5 logical pixels, not large character blocks.
        radius = 2 if scale >= 1.275 else 1
        for key, (x, y) in centers.items():
            for (dx, dy), color in node_pixels(tree, key, radius).items():
                pixel(x + dx, y + dy, color)
            if key == self.selected:       # corner ticks keep the colors readable
                r = radius + 1
                for sx in (-r, r):
                    for sy in (-r, r):
                        pixel(x + sx, y + sy, SELECT)

        # Pack the sparse pixel canvas straight into the TUI's cell grid.
        # The glyph always carries the lit pixel over the dark background:
        # a dark glyph edge on a lit cell shows as red/blue subpixel streaks
        # in Windows Terminal (ClearType), and a solid cell needs no glyph.
        for x, row in {(x, y // 2) for x, y in pixels}:
            top = pixels.get((x, row * 2), self.BG)
            bottom = pixels.get((x, row * 2 + 1), self.BG)
            if top == bottom:
                p.put(p.ix + x, p.ix + row, " ", bg=top)
            elif top == self.BG:
                p.put(p.ix + x, p.ix + row, "\u2584", fg=bottom, bg=top)
            else:
                p.put(p.ix + x, p.ix + row, "\u2580", fg=top, bg=bottom)

        title, status, status_fg, body = self.describe(self.selected)
        self.tip.visible = not self.zoomed
        self.info.visible = self.zoomed
        p.write(0, self.points_text(), fg="gray")
        if self.message:
            p.write(h - 2, self.message[0], fg=self.message[1], align="center")
        p.write(h - 1, self.HELP if len(self.HELP) <= w else
                "Move  Enter: zoom/learn  Esc", fg="gray", align="center")
        if self.zoomed:
            self.info.show(title, status + "\n\n" + body)
        else:
            x, y = centers[self.selected]
            tw = min(w, max(len(title), len(status)) + 4)
            tx = max(1, min(p.w - tw - 1, p.ix + x + radius + 2))
            ty = max(1, min(p.h - 6, p.ix + y // 2 - 4))
            self.tip.resize(tx, ty, tw, 4)
            self.tip.write(0, title, align="center")
            self.tip.write(1, status, fg=status_fg, align="center")

    def run(self):
        directions = {"up": (0, -1), "w": (0, -1), "down": (0, 1), "s": (0, 1),
                      "left": (-1, 0), "a": (-1, 0), "right": (1, 0), "d": (1, 0)}
        try:
            self.scr.render()
            while True:
                key = tui.read_key()
                if self.revealing() is not None:
                    continue                 # input waits for the reveal
                if key in ("enter", " ") and self.zoomed:
                    self.ask_learn()         # the prompt runs its own loop
                    with self.scr.lock:
                        self.scr.render()
                    continue
                with self.scr.lock:
                    if key in directions:
                        self.move(*directions[key])
                    elif key in ("enter", " "):
                        self.focus(self.selected, not self.zoomed)
                    elif key in ("esc", "q"):
                        if self.zoomed:
                            self.focus(self.selected, False)
                        else:
                            break
                    self.scr.render()
        finally:
            with self.scr.lock:
                for panel in (self.info, self.tip, self.frame):
                    panel.close()
                self.scr.render()


def open_for(scr, game):
    """Open Clest's active web in the game; learning spends her points."""
    seeker = game.clest
    tree = game_tree(seeker)
    before = set(seeker.active_skills)
    with scr.lock:
        view = SkillWebView(scr, tree)
    try:
        view.run()
    finally:
        # Rune skills are learned outside this web and must survive closing it.
        seeker.active_skills.update(tree.learned - set(tree.roots))
        for key in sorted(seeker.active_skills - before):   # fill free slots
            seeker.equip(key)
