"""skill_panel.py - Clest's equipped skills under her battle menu.

Each skill is a small pixel square in its skill web colors (two-branch
hybrids split on the same diagonal as the web), its name, and a row of
cooldown marks: one per turn of cooldown, "●" for a turn that has passed
and "·" for one still to go. A ready skill's square and marks are in its
colors; a skill cooling down (or a once-per-battle skill already used) is
grey, name included. A ready skill Clest can't use right now (not enough
SP, wrong weapon, HP condition) keeps its colors and shows its name in red.

Size: 3x3-pixel squares with the marks on a second row when seven skills
fit that way; otherwise 2x2 squares on one row, where a skill cooling
down shows its marks in place of its name (the selected row always shows
its name). The panel is always shown in battle; picking Skill moves the
cursor into it.
"""

import active_skills
import battle_skills
import skillweb
import tui

GREY = "#6b6f76"
ROWS_FOR = 7                 # size the squares so seven skills fit
HELP = "1-9/0: seek  Enter: use  Esc: back"

_tree = None


def _web():
    global _tree
    if _tree is None:
        _tree = skillweb.demo_tree()
    return _tree


def colors(key):
    """(first color, second color) of a skill: equal for one branch."""
    tree = _web()
    branches = tree.branches(key) or tree.roots[:1]
    return skillweb.STAT_HEX[branches[0]], skillweb.STAT_HEX[branches[-1]]


def square(key, size, grey=False):
    """{(px, py): color} for a size x size pixel square."""
    tree = _web()
    a, b = colors(key)
    branches = tree.branches(key) or tree.roots[:1]
    ax, ay = tree.nodes[branches[0]][1:3]
    bx, by = tree.nodes[branches[-1]][1:3]
    vx, vy = bx - ax, by - ay
    mid = (size - 1) / 2
    out = {}
    for py in range(size):
        for px in range(size):
            if grey:
                out[px, py] = GREY
                continue
            side = (px - mid) * vx + (py - mid) * vy
            out[px, py] = a if side < 0 else b if side > 0 else skillweb.mix(a, b)
    return out


def marks(total, left):
    """Cooldown marks: passed turns then turns to go."""
    return "●" * (total - left) + "·" * left


class SkillPanel(tui.Panel):
    """The skill list. layout gives (x, y, w, h) for the free space."""

    def __init__(self, screen, battle, layout, info=None, bg=None):
        self.b = battle
        self.info = info
        self.index = 0
        self.focused = False
        self._problem = None
        super().__init__(screen, 0, 0, 1, 1, border=None, bg=bg, layout=layout,
                         on_draw=lambda p: self.draw())
        self.draw()

    # ---- state
    def keys(self):
        return self.b.clest.equipped()

    def problem(self, key):
        return (self._problem or self.b.skill_problem)(key)

    def big(self):
        """3x3 squares on two rows each, when seven fit."""
        return self.ih >= 1 + ROWS_FOR * 2

    def state(self, key):
        """(ready, usable now, total marks, turns left). Ready means off
        cooldown (and not a spent once-per-battle skill)."""
        b = self.b
        sk = active_skills.SKILLS[key]
        total = battle_skills.cooldown(b, sk)
        left = min(total, b.cooldowns.get(key, 0))
        used = sk.once_per_battle and key in b.used_once
        ready = left == 0 and not used
        usable = ready and self.problem(key) is None   # SP, weapon, HP gate
        return ready, usable, total, left

    # ---- drawing
    def _pixels(self, x, y, pixels, size):
        """Pack square pixels into half-block cells at panel cell (x, y)."""
        bg = self.bg
        for col in range(size):
            for row in range((size + 1) // 2):
                top = pixels.get((col, row * 2))
                bottom = pixels.get((col, row * 2 + 1))
                if top and bottom and top == bottom:
                    self.put(x + col, y + row, " ", None, top)
                elif top and bottom:
                    self.put(x + col, y + row, "\u2580", top, bottom)
                elif top:
                    self.put(x + col, y + row, "\u2580", top, bg)
                elif bottom:
                    self.put(x + col, y + row, "\u2584", bottom, bg)

    def draw(self):
        if self.iw <= 0 or self.ih <= 0:
            return
        self.clear_content()
        keys = self.keys()
        slots = self.b.clest.skill_slots()
        self.write(0, f"Skills {len(keys)}/{slots}", fg="gray", align="center")
        if not keys:
            self.write(2, "None equipped.", fg="gray")
            self.write(3, "Equip skills at", fg="gray")
            self.write(4, "a Lotus.", fg="gray")
            return
        self.index = min(self.index, len(keys) - 1)
        big = self.big()
        size, step, text_x = (3, 2, 4) if big else (2, 1, 3)
        for i, key in enumerate(keys):
            y = 1 + i * step
            if y + step - 1 >= self.ih:
                break
            sk = active_skills.SKILLS[key]
            ready, usable, total, left = self.state(key)
            a, b = colors(key)
            self._pixels(0, y, square(key, size, grey=not ready), size)
            name_fg = GREY if not ready else ("red" if not usable else None)
            selected = self.focused and i == self.index
            text = marks(total, left)
            if big:
                self._name(y, text_x, f"{(i+1)%10} {sk.name}", name_fg, selected)
                self._marks(y + 1, text_x, text, ready, a, b)
            elif ready or selected or not total:
                self._name(y, text_x, f"{(i+1)%10} {sk.name}", name_fg, selected)
            else:
                self.write(y, f"{(i+1)%10} ", fg=GREY, col=text_x)
                self._marks(y, text_x + 2, text, ready, a, b)

    def _name(self, row, col, name, fg, selected):
        if selected:
            width = self.iw - col
            self.write(row, name[:width].ljust(width), fg="black" if fg is None else
                       ("gray" if fg == GREY else fg), bg="yellow", col=col)
        else:
            self.write(row, name, fg=fg, col=col)

    def _marks(self, row, col, text, ready, a, b):
        for i, ch in enumerate(text):
            color = GREY if not ready else (a if i % 2 == 0 else b)
            self.write(row, ch, fg=color, col=col + i)

    def describe(self):
        """Show the selected skill in the Info panel."""
        keys = self.keys()
        if not self.info or not keys:
            return
        key = keys[self.index]
        sk = active_skills.SKILLS[key]
        ready, usable, total, left = self.state(key)
        problem = self.problem(key)
        cost = battle_skills.sp_cost(self.b, sk)
        head = f"[{sk.name}]  {cost} SP"
        if left:
            head += f"\nReady in {left} turn{'s' if left > 1 else ''}."
        elif problem:
            head += "\n" + problem
        self.info.show(head, sk.details(summary=True) + "\n\n" + HELP)

    # ---- input
    def run(self, start=None, problem=None, on_fast=None):
        """Pick a skill, optionally seeking to a hotkey first. Enter confirms."""
        keys = self.keys()
        if not keys:
            tui.sfx("error")
            return None
        self.focused = True
        old_problem = self._problem
        self._problem = problem
        if start is not None:
            self.index = max(0, min(len(keys)-1, start))
        try:
            while True:
                with self.screen.lock:
                    self.draw()
                    self.describe()
                    self.screen.render()
                k = tui.read_key()
                k = k.lower() if len(k) == 1 else k
                if k in "1234567890" and len(k) == 1:
                    index = (int(k)-1) % 10
                    if index < len(keys):
                        self.index = index
                        tui.sfx("move")
                elif k == "f" and on_fast is not None:
                    on_fast()
                elif k in ("up", "w"):
                    self.index = (self.index - 1) % len(keys)
                    tui.sfx("move")
                elif k in ("down", "s"):
                    self.index = (self.index + 1) % len(keys)
                    tui.sfx("move")
                elif k in ("enter", " "):
                    key = keys[self.index]
                    if self.problem(key):
                        tui.sfx("error")
                        continue
                    tui.sfx("select")
                    return key
                elif k in ("esc", "q"):
                    tui.sfx("back")
                    return None
        finally:
            self._problem = old_problem
            self.focused = False
            with self.screen.lock:
                self.draw()
