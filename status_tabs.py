"""
status_tabs.py - the status screens: one ring of tabs each for Clest and
Pine (owner, 2026-12-24).

    status_tabs.StatusScreen(gs, who, color, preferred=None).run()

    Clest   Gear, Stats, Skills, Passives
    Pine    Bags, Stats, Spells, Growth

Arrows move freely between the spots of a tab. Right at the rightmost
column opens the next tab and left at the leftmost the previous one; the
ring wraps around. The Info panel explains the spot under the cursor.

A tab is a list of Columns of Spots, rebuilt on every draw so it is never
stale. Gear is drawn its own way (slots around the body); every other tab
is plain columns, which scroll when they are longer than the screen.
"""

import random

import combat
import lotus
import screen_sizes
import tui
import weapons
from items import armor

MUTED = "gray"
RULE = tui.EDGE
TOP = 2                     # rows the tab bar and its rule take
COL_W, GAP = 32, 3          # widest column, and the space between two
RATINGS_W, FIGURE_W = 18, 30    # Gear in the window: the slimmest Combat column, and the room Clest needs
STAT_COLORS = {"HP": "green", "SP": "yellow", "MP": "cyan"}


class Spot:
    """One place the cursor can stand on."""

    def __init__(self, label, value="", title=None, details="", fg=None,
                 value_fg="white", bar=None, action=None):
        self.label, self.value = label, str(value)
        self.title, self.details = title or label, details
        self.fg, self.value_fg = fg, value_fg
        self.bar = bar                  # (now, most, colour) drawn under it
        self.action = action

    @property
    def height(self):
        return 2 if self.bar else 1


class Column:
    def __init__(self, title, spots, notes=()):
        self.title, self.spots, self.notes = title, spots, notes

    def tops(self):
        """The row of each spot, counted from the column's first spot."""
        out, row = [], 0
        for spot in self.spots:
            out.append(row)
            row += spot.height
        return out


def _number(value):
    return f"{round(value, 1):g}" if isinstance(value, float) else str(value)


def _percent(value):
    return f"{round(value * 100, 1):g}%"


class StatusScreen:
    def __init__(self, gs, who, color, preferred=None):
        self.gs, self.game, self.screen = gs, gs.game, gs.scr
        self.who, self.color = who, color
        self.preferred = preferred      # a bag to equip, sent by the bag menu
        self.changed = False
        self.clest = who is self.game.clest
        if self.clest:
            self.tabs = [("Gear", self.gear), ("Stats", self.stats),
                         ("Skills", self.skills), ("Passives", self.passives)]
            # Fixed reference opponent, independent of the world's RNG.
            self.target = combat.make_enemy("Grass Sprite", random.Random(0), levels=(1, 1))
            self.preview = combat.Battle(self.game, self.target)
            self.tab, self.col, self.row = 0, 0, 1        # on the weapon
        else:
            self.tabs = [("Bags", self.bags), ("Stats", self.stats),
                         ("Spells", self.spells), ("Growth", self.growth)]
            self.tab, self.col, self.row = 0, 0, 0
            if preferred:
                from testcontent import fatten
                self.row = min(len(fatten.bags_on(self.game)), fatten.MAX_BAGS - 1)

    # ------------------------------------------------------------ layout
    def geom(self, cols, rows):
        x, y, w, h = screen_sizes.frame(cols, rows)
        iw, ih = w - 2, h - 2
        avail, body_w, body_h = ih - TOP, self.body_w, self.body_h
        group = self.gs.SLOT_W * 2 + 2 + body_w
        side = left = max(20, min(round(iw * 0.24), (iw - group - 2) // 2))
        if self.pictured:                        # she takes all there is between the slots
            left = max(RATINGS_W, min(side, iw - side - 2 - self.gs.SLOT_W * 2 - 2 - FIGURE_W))
            body_w, body_h = iw - left - side - 2 - self.gs.SLOT_W * 2 - 2, avail
            group = self.gs.SLOT_W * 2 + 2 + body_w
        area = iw - left - side - 2              # between the two side columns
        sh = max(4, min(self.gs.SLOT_H, avail // 4))
        lx = left + 1 + max(0, (area - group) // 2)
        ry = TOP + max(0, (avail - 4 * sh) // 2)
        return {"x": x + 1, "y": y + 1, "iw": iw, "ih": ih, "side": side, "left": left,
                "content": iw - side - 1, "sh": sh, "lx": lx,
                "bx": lx + self.gs.SLOT_W + 1,
                "rx": lx + self.gs.SLOT_W + 1 + body_w + 1, "body": (body_w, body_h),
                "ry": ry, "ly": ry + sh // 2,
                "by": TOP + max(0, (avail - body_h) // 2)}

    def _body_box(self, c, r):
        gm = self.geom(c, r)
        w, h = gm["body"]
        return (gm["x"] + gm["bx"], gm["y"] + gm["by"], w, max(1, min(h, gm["ih"] - gm["by"])))

    def _info_box(self, c, r):
        gm = self.geom(c, r)
        return (gm["x"] + gm["iw"] - gm["side"], gm["y"] + TOP, gm["side"],
                gm["ih"] - TOP)

    # ------------------------------------------------------------ tabs
    def gear(self):
        gear = self.game.equipment.setdefault(self.who.name, {})
        return [Column(None, [self._slot(s, gear.get(s)) for s in names])
                for names in self.gs.SLOTS]

    def _slot(self, slot, item):
        if not item:
            return Spot(slot, title=f"{slot}: empty",
                        details="Nothing on here.\nEnter: equip something",
                        action=lambda: self.slot_menu(slot))
        kind, rarity, desc = self._items().get(item, ("", "", ""))
        stats = armor.ARMOR[item].stats() + "\n\n" if item in armor.ARMOR else ""
        return Spot(slot, item, item, f"Slot: {slot}\nClass: {kind}\n"
                    f"Rarity: {rarity}\n\n{stats}{desc}",
                    action=lambda: self.slot_menu(slot))

    def _ratings(self):
        who = self.who
        return (("ATK", _number(who.atk), "Attack", "The base damage of an attack."),
                ("DEF", _number(who.defense), "Defense", "Taken off every hit that lands."),
                ("RES", f"{who.resistance:g}%", "Resistance",
                 "Cuts the damage left after DEF by this much."),
                ("SPD", _number(who.spd), "Speed", "Faster fighters act first."),
                ("ACC", _number(who.accuracy_rating), "Accuracy",
                 "Compared with the target's EVA to see if an attack lands."),
                ("EVA", _number(who.evasion), "Evasion",
                 "Compared with the attacker's ACC to see if an attack misses."))

    def stats(self):
        who, g = self.who, self.game
        vitals = []
        for stat, (now, most) in who.stats.items():
            color = STAT_COLORS.get(stat, "white")
            vitals.append(Spot(stat, f"{now:g}/{most:g}", {
                "HP": "Health", "SP": "Stamina", "MP": "Mana"}.get(stat, stat),
                {"HP": f"{who.name} falls at 0.", "SP": "Spent on attacks and skills.",
                 "MP": "Spent on spells."}.get(stat, ""), fg=color,
                bar=(now, most, color)))
        ratings = [Spot(key, value, name, text) for key, value, name, text in self._ratings()]
        now = self._buffs()
        if not self.clest:
            return [Column("Vitals", vitals), Column("Combat", ratings),
                    Column("Buffs", now)]
        from attributes import TEXT
        for key, value in who.attrs.items():
            vitals.append(Spot(key, value, TEXT[key][0], TEXT[key][1],
                               fg=weapons.ATTR_COLORS[key],
                               value_fg=weapons.ATTR_COLORS[key]))
        vitals.append(Spot("Points to spend", who.points, "Attribute Points",
                           "Spend them at a Lotus (Lotus: Attributes).",
                           value_fg="yellow" if who.points else MUTED))
        b, foe = self.preview, self.target
        versus = "Against a level 1 Grass Sprite."
        ratings += [
            Spot("Crit Rate", _percent(b.crit_chance(who, foe)), details="How often a hit is critical."),
            Spot("Crit Damage", _percent(b.crit_multiplier(who, foe)),
                 details="How hard a critical hit lands compared with a normal one."),
            Spot("Hit Chance", _percent(b.hit_chance(who, foe)), details=versus),
            Spot("Evade Chance", _percent(1 - b.hit_chance(foe, who)), details=versus)]
        now.append(Spot("Weapon", who.weapon.name, who.weapon.name, "Change it in the Gear tab."))
        now.append(Spot("Funds", lotus.money(g.copper, compact=True),
                        details="What Clest and Pine carry.", value_fg="yellow"))
        return [Column("Vitals", vitals), Column("Combat", ratings), Column("Now", now)]

    def _buffs(self):
        from items.foods import BUFFS
        g, out = self.game, []
        for buff, stacks in g.buffs.get(self.who.name, {}).items():
            if not stacks:
                continue
            b = BUFFS[buff]
            left = max(0, round((max(stacks) - g.clock.now()) / 60))
            out.append(Spot(b["label"], f"x{len(stacks)}" if b["max"] > 1 else "", buff,
                            f"+{b['amount'] * len(stacks)} {b['stat']} every {b['every']} min\n"
                            f"Fades in {left // 60} h {left % 60} min", fg="green"))
        return out or [Spot("No buffs", details="Food can give some.", fg=MUTED)]

    def skills(self):
        import active_skills
        who = self.who

        def spot(key, label):
            sk = active_skills.SKILLS[key]
            return Spot(label, title=sk.name, details=sk.details(), fg="yellow"
                        if key in equipped else None)
        equipped = who.equipped()
        n = who.skill_slots()
        slots = [spot(equipped[i], f"{i + 1}. {active_skills.SKILLS[equipped[i]].name}")
                 if i < len(equipped) else
                 Spot(f"{i + 1}. (empty)", title="Empty slot",
                      details="Equip a skill at a Lotus (Lotus: Loadout).", fg=MUTED)
                 for i in range(n)]
        rest = [spot(k, sk.name) for k, sk in active_skills.SKILLS.items()
                if k in who.active_skills and k not in equipped]
        out = [Column(f"Equipped {len(equipped)}/{n}", slots)]
        if rest:
            out.append(Column("Also learned", rest))
        out[0].notes = [f"Skill Points: {who.skill_points}"]
        return out

    def passives(self):
        from passive_skills import PASSIVE_NODES, PASSIVE_RUNES
        from testcontent import fatten
        g = self.game
        web = [Spot(PASSIVE_NODES[k][0], details=PASSIVE_NODES[k][3])
               for k in PASSIVE_NODES if k.startswith("p_") and fatten.has_passive(g, k)]
        runes = [Spot(name, details=effect)
                 for k, (name, _areas, effect, _needs) in PASSIVE_RUNES.items()
                 if fatten.has_passive(g, k)]
        none = "None yet"
        return [Column("Passives", web or [Spot(none, title="Passives", fg=MUTED,
                       details="Always on once learned. Learn them at a Lotus (Lotus: Skills).")]),
                Column("Passive runes", runes or [Spot(none, title="Passive runes", fg=MUTED,
                       details="Always on once learned from a rune.")])]

    def bags(self):
        from testcontent import fatten
        g, worn = self.game, fatten.bags_on(self.game)
        spots = []
        for i in range(fatten.MAX_BAGS):
            edit = lambda i=min(i, len(worn)): self.bag_menu(i)
            if i < len(worn):
                spots.append(Spot(f"{i + 1}. {worn[i]}", f"+{fatten.BAGS[worn[i]][2]}",
                                  worn[i], f"+{fatten.BAGS[worn[i]][2]} bag slots\n"
                                  "Enter: replace or unequip", action=edit))
            else:
                spots.append(Spot(f"{i + 1}. (empty)", title="Empty",
                                  details=f"Pine can carry {fatten.MAX_BAGS} bags.\n"
                                  "Enter: equip a bag", fg=MUTED, action=edit))
        notes = [f"Slots   {g.bag.used_slots}/{g.bag.capacity}"]
        if self.preferred:
            notes.append(f"Equip {self.preferred}")
        return [Column(f"Bags {len(worn)}/{fatten.MAX_BAGS}", spots, notes)]

    def spells(self):
        who = self.who

        def spot(name, label, fg=None):
            data = combat.SPELLS[name]
            return Spot(label, f"{data['mp']} MP", name, data["desc"], fg=fg, value_fg="cyan")
        equipped, n = who.equipped_spells(), who.spell_slots()
        slots = [spot(equipped[i], f"{i + 1}. {equipped[i]}", "cyan") if i < len(equipped) else
                 Spot(f"{i + 1}. (empty)", title="Empty slot",
                      details="Equip a spell at a Lotus (Lotus: Loadout).", fg=MUTED)
                 for i in range(n)]
        rest = [spot(name, name) for name in dict.fromkeys(who.spells)
                if name in combat.SPELLS and name not in equipped]
        return [Column(f"Equipped {len(equipped)}/{n}", slots)] + \
            ([Column("Also learned", rest)] if rest else [])

    def growth(self):
        from testcontent import feel
        g, who = self.game, self.who
        s, need = lotus.state(g), lotus.xp_to_next(lotus.level(g))
        gains = " and ".join(f"+{n} {k}" for k, n in lotus.LEVEL_GAIN.items())
        spots = [
            Spot("Lotus Level", lotus.level(g), details=f"Each level gives Pine {gains}, and gives Clest "
                 f"{weapons.POINTS_PER_LEVEL} Attribute Points and "
                 f"{weapons.SKILL_POINTS_PER_LEVEL} Skill Point. Every {lotus.BONUS_EVERY}th level adds "
                 f"{lotus.BONUS_POINTS} Attribute Points."),
            Spot("XP", f"{s['xp']:g}/{need}", details="The Lotus gains XP by consuming "
                 "materials in its Hearth.", bar=(s["xp"], need, "magenta"))]
        ahead = feel.next_unlock(lotus.level(g))
        if ahead:
            spots.append(Spot(f"At level {ahead[0]}", ahead[1], "Next unlock",
                              f"Level {ahead[0]}: {ahead[1]}", value_fg="magenta"))
        eaten = []
        for item, times in sorted(s["consumed"].items()):
            _kind, rarity, desc = self._items().get(item, ("", "Common", ""))
            xp = lotus.xp_for(g, item, rarity, times)
            eaten.append(Spot(item, f"x{times}", details=f"The next one gives {xp:g} XP.\n\n{desc}",
                              fg=tui.rarity_color(rarity)))
        return [Column("Growth", spots), Column("Consumed", eaten or [
            Spot("Nothing yet", title="Consumed", fg=MUTED,
                 details="New materials give the most XP.")])]

    @staticmethod
    def _items():
        import game
        return game.ITEMS

    # ------------------------------------------------------------ drawing
    def draw(self):
        from testcontent import ui
        p, gm = self.frame, self.geom(*self.screen.size())
        columns = self.columns = self.tabs[self.tab][1]()
        self.col = min(self.col, len(columns) - 1)
        self.row = min(self.row, len(columns[self.col].spots) - 1)
        p.clear_content()
        p.bars = []
        self._draw_tabs(p)
        for r in range(TOP, p.ih):
            p.write(r, "│", fg=RULE, col=gm["content"])
        on_gear = self.tabs[self.tab][0] == "Gear"
        self.body.visible = on_gear
        if on_gear:
            self._draw_gear(p, gm)
        else:
            self._draw_columns(p, gm)
        spot = self.spot
        self.info.show(spot.title, spot.details)
        verb = "Enter " + ("equip" if on_gear else "change") + "   " if spot.action else ""
        ui._show_text(self.screen, f"Arrows move   Right edge: next tab   {verb}Esc back")

    @property
    def spot(self):
        return self.columns[self.col].spots[self.row]

    def _draw_tabs(self, p):
        """The ring, rolled so the open tab always stands in the same place:
        the one before it on its left, the next ones on its right."""
        n = len(self.tabs)
        cell = min(14, (p.iw - 6) // n)
        x = (p.iw - cell * n) // 2
        p.write(0, "<", fg=self.color, col=x - 2)
        p.write(0, ">", fg=self.color, col=x + cell * n + 1)
        for i in range(n):
            name = self.tabs[(self.tab - 1 + i) % n][0]
            here = i == 1
            p.write(0, name.center(cell), col=x + i * cell, bold=here,
                    fg="black" if here else MUTED, bg=self.color if here else None)
        p.write(1, "─" * p.iw, fg=RULE)

    def _draw_columns(self, p, gm):
        columns = self.columns
        n = len(columns)
        width = min(COL_W, (gm["content"] - 2 - GAP * (n - 1)) // n)
        x = max(1, (gm["content"] - width * n - GAP * (n - 1)) // 2)
        first, room = TOP + 3, p.ih - TOP - 3
        for ci, column in enumerate(columns):
            left = x + ci * (width + GAP)
            p.write(TOP + 1, column.title[:width], fg=self.color, bold=True, col=left)
            p.write(TOP + 2, "─" * width, fg=RULE, col=left)
            tops = column.tops()
            total = tops[-1] + column.spots[-1].height
            shown, offset = room, 0
            if total > room:                    # scroll: last row says so
                shown = room - 1
                at = tops[self.row] if ci == self.col else 0
                offset = max(0, min(at - shown // 2, total - shown))
                more = " ".join(t for t, on in (("▲", offset), ("▼", offset < total - shown)) if on)
                p.write(first + shown, f"{more} more", fg=MUTED, col=left)
            for ri, (spot, top) in enumerate(zip(column.spots, tops)):
                row = top - offset
                if row < 0 or row + spot.height > shown:
                    continue
                self._draw_spot(p, first + row, left, width, spot,
                                (ci, ri) == (self.col, self.row))
            for i, note in enumerate(column.notes):
                if total + 1 + i < room:
                    p.write(first + total + 1 + i, note[:width], fg="yellow", col=left)

    def _draw_spot(self, p, row, x, width, spot, here):
        value = spot.value[:width]
        room = width - len(value) - (1 if value else 0)
        label = spot.label if len(spot.label) <= room else spot.label[:max(0, room - 1)] + "…"
        if here:
            p.write(row, label.ljust(width - len(value)) + value,
                    fg="black", bg=self.color, col=x)
        else:
            p.write(row, label, fg=spot.fg, col=x)
            p.write(row, value, fg=spot.value_fg, col=x + width - len(value))
        if spot.bar:
            now, most, color = spot.bar
            p.bar(row + 1, min(now, most), most, fg=color, show_value=False,
                  width=width, col=x, style="slim")

    def _draw_gear(self, p, gm):
        w = gm["left"]
        if self.pictured:                        # with what she has on now
            import icons
            self.body.art = [{"kind": "paper"}, {"kind": "figure", "cells": icons.portrait(["clest"])}]
        p.write(TOP + 1, "Combat", fg=self.color, bold=True, col=1)
        for i, (key, value, *_text) in enumerate(self._ratings()):
            p.write(TOP + 3 + i, key, fg="gray", col=1)
            p.write(TOP + 3 + i, value, col=w - 1 - len(value))
        for r in range(TOP, p.ih):
            p.write(r, "│", fg=RULE, col=w)
        for ci, column in enumerate(self.columns):
            for ri, spot in enumerate(column.spots):
                self._slot_box(p, gm["rx"] if ci else gm["lx"], self._slot_top(gm, ci, ri),
                               gm["sh"], spot, (ci, ri) == (self.col, self.row))

    @staticmethod
    def _slot_top(gm, ci, ri):
        return (gm["ry"] if ci else gm["ly"]) + ri * gm["sh"]

    def _slot_box(self, p, x, y, h, spot, here):
        w, item = self.gs.SLOT_W, spot.value
        edge = "yellow" if here else tui.EDGE
        p.write(y, "╭" + "─" * (w - 2) + "╮", fg=edge, col=x)
        # selected: the item's name instead of the slot's
        name = f" {item if here and item else spot.label} "[:w - 2]
        p.write(y, name, fg="black" if here else "gray", bg="yellow" if here else None,
                col=x + (w - len(name)) // 2)
        for r in range(1, h - 1):
            p.write(y + r, "│" + " " * (w - 2) + "│", fg=edge, col=x)
        p.write(y + h - 1, "╰" + "─" * (w - 2) + "╯", fg=edge, col=x)
        if not item:
            return
        inside = h - 2
        cells = self.gs._item_cells(item)
        if cells:
            # a box shorter than the picture trims it evenly top and bottom
            cut = max(0, len(cells) - inside) // 2
            left, top = p.ix + x + 1, p.ix + y + 1
            p.blit(left, top, cells[cut:cut + inside],
                   clip=(left, top, left + w - 2, top + inside))
        else:
            fg = tui.letter_style(item) or tui.rarity_color(
                self._items().get(item, ("", None, ""))[1])
            p.write(y + 1 + inside // 2, item[:w - 2].center(w - 2), fg=fg, col=x + 1)

    # ------------------------------------------------------------ moving
    def _heights(self, ci):
        """Where each spot of a column is on screen, top to bottom."""
        if self.tabs[self.tab][0] == "Gear":
            gm = self.geom(*self.screen.size())
            return [self._slot_top(gm, ci, ri) + gm["sh"] // 2
                    for ri in range(len(self.columns[ci].spots))]
        return [TOP + 3 + top for top in self.columns[ci].tops()]

    def move(self, key):
        if key in ("up", "down"):
            step = 1 if key == "down" else -1
            self.row = (self.row + step) % len(self.columns[self.col].spots)
            return
        at = self._heights(self.col)[self.row]
        step = 1 if key == "right" else -1
        self.col += step
        if not 0 <= self.col < len(self.columns):
            self.tab = (self.tab + step) % len(self.tabs)
            self.columns = self.tabs[self.tab][1]()
            self.col = 0 if step > 0 else len(self.columns) - 1
        rows = self._heights(self.col)          # land level with the old spot
        self.row = min(range(len(rows)), key=lambda i: abs(rows[i] - at))

    # ------------------------------------------------------------ changing
    def popup(self, title, options, width, below=0):
        width = max(width, len(title) + 6)
        height = len(options) + 2

        def layout(c, r):
            h = min(height, r - 2)
            y = min(r - h, (r - h) // 2 + below)
            return (c - width) // 2, y, width, h
        return tui.Menu(self.screen, 0, 0, 1, 1, options, title=title, layout=layout,
                        border_color=self.color, desc_panel=self.info).run()

    def slot_menu(self, slot):
        g, bag = self.game, self.game.bag
        gear = g.equipment[self.who.name]
        items = self._items()

        def put_on(item):
            old = gear.get(slot)
            if not bag.take(item):
                return None
            if old:
                bag.add(old, force=True)
            gear[slot] = item
            self.who.refresh()              # enchants can change max HP/SP
            g.save_now()
            tui.sfx("select")
            return -1

        def take_off():
            item = gear.get(slot)
            if not bag.room_for(item):
                tui.notify(self.screen, "Bag is full. Cannot unequip.")
                return None
            bag.add(item)
            gear.pop(slot)
            self.who.refresh()
            g.save_now()
            tui.sfx("back")
            return -1

        def equip():
            import game
            # equipped items aren't in the bag, so they're never listed
            fits = [i for i in sorted(bag.items) if game.EQUIP.get(i) == slot]
            options = [tui.ItemOption(
                i, items[i][0], bag.count(i), fn=lambda i=i: put_on(i),
                rarity=items[i][1], desc=items[i][2],
                details=armor.ARMOR[i].stats() if i in armor.ARMOR else "")
                for i in fits] or [tui.Option("(nothing that fits)", enabled=False)]
            old = gear.get(slot)
            self.popup(f"Equip: {slot}", options,
                       max(32, max((len(i) for i in fits), default=0) + 22), 2)
            return -1 if gear.get(slot) != old else None

        self.popup(slot, [tui.Option("Equip", equip),
                          tui.Option("Unequip", take_off, enabled=bool(gear.get(slot)))], 16)

    def bag_menu(self, index):
        from testcontent import fatten, inventory
        g, bag = self.game, self.game.bag
        worn = fatten.bags_on(g)
        old = worn[index] if index < len(worn) else None
        size = lambda name: fatten.BAGS[name][2] if name else 0

        def pick(item):
            if not inventory.change_bag(g, index, item):
                tui.notify(self.screen, "Not enough room. Free some inventory slots first.")
                return None
            self.preferred, self.changed = None, True
            g.save_now()
            tui.sfx("select")
            return -1

        def option(label, name, used, details=""):
            capacity = bag.capacity + size(name) - size(old)
            ok = used <= capacity
            return tui.Option(label, lambda: pick(name), enabled=ok, details=details,
                              desc=f"Capacity {bag.capacity} -> {capacity}" if ok
                              else "Free more slots first.")

        options = [option(name, name, bag.used_slots - int(not old),
                          f"Replace {old}" if old else "Equip on Pine")
                   for name in sorted(fatten.BAGS, key=lambda n: n != self.preferred)
                   if bag.count(name) and name != old]
        if old:
            options.append(option("Unequip", None, bag.used_slots + 1))
        if not options:
            options.append(tui.Option("No spare bags", enabled=False, desc="Craft a bag first."))
        options.append(tui.Option("Back", lambda: -1))
        self.popup("Change bag", options, 28)

    # ------------------------------------------------------------ running
    def run(self):
        """Returns None if a bag was sent here and nothing changed, else -1."""
        sent = self.preferred
        scr = self.screen
        # In the window: Clest as she is everywhere else, holding and wearing
        # what is equipped. The terminal has no room for that and keeps the
        # full-body line art (GameScreen.BODIES).
        self.pictured = self.clest and tui.core.backend is not None
        frames = None if self.pictured else self.gs._body_frames(self.who.name)
        self.body_w = max((len(r) for r in frames[0]), default=0) if frames else 24
        self.body_h = len(frames[0]) if frames else 1
        with scr.lock:
            self.frame = tui.Panel(scr, 0, 0, 1, 1, title=self.who.name, border="double",
                                   border_color=self.color, layout=screen_sizes.frame)
            self.body = tui.Panel(scr, 0, 0, 1, 1, border=None, layout=self._body_box)
            self.info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Info",
                                      footer=self.game.main_quest_info, layout=self._info_box)
            if frames:
                self.body.play(frames, 100)
            elif not self.pictured:
                self.body.write(0, "(no full-body art yet)", fg="gray")
        keys = {"w": "up", "s": "down", "a": "left", "d": "right"}
        try:
            while True:
                with scr.lock:
                    self.draw()
                scr.render()
                key = tui.read_key()
                key = key.lower() if len(key) == 1 else key
                key = keys.get(key, key)
                if key in ("up", "down", "left", "right"):
                    self.move(key)
                    tui.sfx("move")
                elif key in ("enter", " ") and self.spot.action:
                    self.spot.action()
                elif key in ("esc", "q"):
                    break
            tui.sfx("back")
        finally:
            for panel in (self.info, self.body, self.frame):
                panel.close()
            scr.invalidate()
            self.gs.refresh()
        return -1 if self.changed or not sent else None
