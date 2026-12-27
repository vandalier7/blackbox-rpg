"""The screens around the main menu in the game's own window (demo.py).

The main menu itself is mainmenu.py. Travel, Map, Bag, Journal and the camp
keep this layout: the screen on the left and in the middle, Info and Quests on
the right. The panels for the actions, Clest, Pine and the patch are still
drawn but not shown. The terminal keeps the layout in game.py: setup() swaps
the drawing of one GameScreen, nothing else.
"""
import time

import tui
import icons
import screen_sizes
from testcontent.battlehud import HP, HP_EMPTY, POWER
from window import campfire

TEXT, MUTED = "#d8d8de", "#9a9aa4"
FOUND, FOUND_EMPTY = "#7f8aa0", "#2a2d36"     # how much of the patch is explored
ACTIONS_H = 15               # the usual list of actions, with its border
FACE_W, FACE_H = 8, 4        # a half size portrait
PICTURE_H, PICTURE_MIN = 9, 5
PICTURE_LIGHT = .85          # the picture of the patch
QUESTS_H = 19                # gives way when Info has more to say
LOOKS = {"Night": "night", "Dawn": "dawn", "Dusk": "dusk"}


def on():
    return tui.core.backend is not None


# ---------------------------------------------------------------- layout
def cols(gs, c, r):
    """The same names as GameScreen._cols, for every screen that asks."""
    fx, fy, fw, fh = screen_sizes.frame(c, r)
    x, y, h = fx + 2, fy + 1, fh - 2
    left = max(30, min(36, round(fw * .28)))
    info = max(28, min(36, round(fw * .265)))
    info_x = fx + fw - info - 2
    mid_x = x + left + 1
    mid_w = info_x - 1 - mid_x
    quests = gs.hud["quests_h"]
    over = (x, y, info_x - 1 - x, h)          # a map or a list, over the left and middle
    return {
        "frame": (fx, fy, fw, fh),
        "actions": (x, y, left, h),
        "party": (x, y + gs.hud["actions_h"], left, h - gs.hud["actions_h"]),
        "patch": (mid_x, y, mid_w, h),
        "header": (mid_x + 1, y + 1, mid_w - 2, gs.hud["picture_h"]),
        "info": (info_x, y, info, h - quests),
        "quests": (info_x, y + h - quests, info, quests),
        "map": over,
        "left": over,
    }


def action_layout(gs, count):
    """Clest and Pine make room when a patch offers more actions."""
    rows = max(ACTIONS_H, count + 2)
    if gs.hud["actions_h"] != rows:
        with gs.scr.lock:
            gs.hud["actions_h"] = rows
            place(gs, *gs.members)
            for p, who in zip(gs.members, (gs.game.clest, gs.game.pine)):
                draw_member(gs, p, who)

    def layout(c, r):
        x, y, w, h = gs._cols(c, r)["actions"]
        return x, y, w, min(h, count + 2)
    return layout


def member_box(gs, c, r, i):
    x, y, w, h = gs._cols(c, r)["party"]
    top = h // 2
    return (x, y, w, top) if i == 0 else (x, y + top, w, h - top)


def popup_layout(gs, x, y, w, h):
    """Small menus open beside the button they came from, not over it."""
    def layout(c, r):
        fx, fy, fw, fh = gs._cols(c, r)["frame"]
        if gs.home.shown:
            from testcontent import mainmenu as menu
            _, row, _, _ = gs.home.places.get(gs.hud.get("button"), (0, 6, 0, 0))
            return (min(int(menu.LEFT + menu.BOTH) + 2 + max(0, x-6), max(1, c - w - 1)),
                    max(1, min(round(row) + max(0, y-7), r - h - 4)), w, h)
        beside = 0 if gs.fighting else 12           # (a battle has its own places)
        return (fx + min(x + beside, max(1, fw - w - 1)),
                fy + min(y, max(1, fh - h - 1)), w, h)
    return layout


def place(gs, *panels):
    size = gs.scr.size()
    for p in panels:
        box = p.layout(*size)
        if box != (p.x, p.y, p.w, p.h):
            p.resize(*box)
            p.redraw_frame()


def setup(gs):
    """Make a GameScreen draw itself this way."""
    from window import wield                  # (it needs pygame, which a terminal may not have)
    wield.game = gs.game                      # (whose weapon the window draws)
    gs.hud = {"quests_h": QUESTS_H, "picture_h": PICTURE_H,
              "actions_h": ACTIONS_H, "faces": {}}
    gs._cols = lambda c, r: cols(gs, c, r)
    gs._member_box = lambda c, r, i: member_box(gs, c, r, i)
    gs.action_layout = lambda count: action_layout(gs, count)
    gs.popup_layout = lambda x, y, w, h: popup_layout(gs, x, y, w, h)
    gs.draw_header = lambda p: draw_picture(gs, p)
    gs.draw_member = lambda p, who: draw_member(gs, p, who)
    gs.draw_patch = lambda p: draw_patch(gs, p)
    gs.quests = tui.Panel(
        gs.scr, 0, 0, 1, 1, title="Quests", border="round",
        border_color=tui.soft("yellow"), title_color="yellow",
        layout=lambda c, r: gs._cols(c, r)["quests"],
        on_draw=lambda p: draw_quests(gs, p))
    # The header is the patch's picture now: it lies on the patch panel.
    gs.scr.add(gs.header)
    gs.header.glass = 0
    gs.header.add_ticker(lambda now: tick_picture(gs))
    gs.patch.title_color = "yellow"
    gs._camp_frames = campfire.cells()
    gs.info.footer = None                     # (the quests have their own panel)
    show, refresh, run_map = gs.info.show, gs.refresh, gs.run_map

    def info_show(summary="", details=""):
        gs.info.summary, gs.info.details = summary or "", details or ""
        if gs.home.shown:                          # (a small menu on the main menu: its help line)
            words = details if isinstance(details, str) else "\n".join(line.text for line in details)
            gs.home.say(" ".join(f"{summary or ''}\n{words or ''}".split()))
        picture = gs.hud.pop("preview", None)      # (isomap.tell asks for one)
        gs.info.art = [picture] if picture else None
        gs.info.headroom = picture["rows"] + 1 if picture else 0
        fit_info(gs)
        show(summary, details)

    def refresh_all():
        with gs.scr.lock:
            gs.hud["wide_info"] = False
            gs.home.sync()
            gs.home.renew()
            draw_quests(gs, gs.quests)
            refresh()
            from testcontent import ahead
            ahead.main_screen(gs)

    def map_with_time(panel):
        clock = time_label(gs, panel)
        gs.hud["wide_info"] = True            # don't jump about under the cursor
        try:
            return run_map(panel)
        finally:
            with gs.scr.lock:
                gs.hud["wide_info"] = False
                clock.close()

    gs.info.show, gs.refresh, gs.run_map = info_show, refresh_all, map_with_time
    size = gs.scr.size()
    for p in (gs.bg, gs.info, gs.patch, gs.header, gs.quests, *gs.members):
        p.apply_layout(*size)
        p.redraw_frame()
    from testcontent import mainmenu
    mainmenu.setup(gs)


# ---------------------------------------------------------------- info, quests
def quest_rows(gs, width):
    """[(text, color, bold, is a heading)] of the main and the side quest."""
    found = gs.game.main_quest_info()
    rows = []
    for heading, body in [found] if isinstance(found, tuple) else found:
        side = heading.startswith("Side")
        if rows:
            rows.append(("", None, False, False))
        rows.append((heading.replace(" Quest", ""), "#9fb4d8" if side else "yellow", True, True))
        title, _, rest = body.partition("\n")
        rows += [(line, "white" if rest else MUTED, bool(rest), False)
                 for line in tui.wrap(title, width)]
        rows += [(line, MUTED, False, False) for line in tui.wrap(rest, width) if rest]
    return rows


def draw_quests(gs, p):
    p.clear_content()
    n = p.iw
    rows = quest_rows(gs, n - 2)
    if len(rows) > p.ih:
        text, *look = rows[p.ih - 1]
        rows = rows[:p.ih - 1] + [(text[:n - 3] + "…", *look)]
    for y, (text, fg, bold, heading) in enumerate(rows):
        if heading:
            rule(p, y, text, fg)
        else:
            p.write(y, text, fg=fg, bold=bold, col=1)


def fit_info(gs):
    """Quests give Info their empty rows when it has more to say."""
    info = gs.info
    width = info.iw - 2
    details = info.details
    rows = len(tui.wrap(info.summary, width)) if info.summary else 0
    if details:
        rows += bool(info.summary) + (
            len(tui.wrap(details, width)) if isinstance(details, str)
            else sum(len(line.wrap(width)) for line in details))
    rows += info.headroom
    h = gs._cols(*gs.scr.size())["frame"][3] - 2
    least = len(quest_rows(gs, width)) + 2
    quests = min(max(QUESTS_H, least), h - 12)
    if gs.hud.get("wide_info") or rows > h - quests - 2:
        quests = min(least, quests)
    if quests != gs.hud["quests_h"]:
        gs.hud["quests_h"] = quests
        place(gs, gs.info, gs.quests)
        draw_quests(gs, gs.quests)


def rule(p, row, text, fg, col=1, right=1):
    """A heading with a thin line after it."""
    p.write(row, text, fg=fg, bold=True, col=col)
    start = col + len(text) + 1
    p.write(row, "─" * max(0, p.iw - right - start), fg=tui.EDGE, col=start)


def time_label(gs, panel):
    """The time on a map's bottom border: the map covers the picture."""
    def text():
        return f" {gs.game.time_text()} "

    def layout(c, r):
        x, y, w, h = gs._cols(c, r)["map"]
        n = min(len(text()), w - 4)
        return x + w - n - 2, y + h - 1, n, 1

    def draw(p):
        p.write(0, text(), fg=MUTED)

    def tick(now):
        if text() == label.shown:
            return False
        label.shown = text()
        label.apply_layout(*gs.scr.size())
        draw(label)
        return True

    with gs.scr.lock:
        label = tui.Panel(gs.scr, 0, 0, 1, 1, border=None, layout=layout, on_draw=draw)
        label.shown = None
        label.add_ticker(tick)
        tick(0)
    return label


# ---------------------------------------------------------------- Clest and Pine
def face(gs, who):
    faces = gs.hud["faces"]                   # (kept: the window knows a picture by its cells)
    if who.name not in faces:
        faces[who.name] = icons.portrait([who.name.lower()])
    return faces[who.name]


def hp_color(who):
    now, most = who.stats["HP"]
    return "red" if now <= most / 4 else "yellow" if now <= most / 2 else HP


def draw_member(gs, p, who):
    """Portrait, weapon or level, the bars, and what waits to be spent."""
    import lotus
    g, n = gs.game, p.iw
    clest = who is g.clest
    p.clear_content()
    p.bars = []
    art = [{"kind": "paper"}]
    col = FACE_W + 3
    room = n - 1 - col
    if clest:
        top = g.equipment.get("Clest", {}).get("Weapon") or "Bare hands"
    else:
        top = f"Lotus Lv {lotus.level(g)}"
    gauges = [(stat, now, most, hp_color(who) if stat == "HP" else POWER[stat][0],
               HP_EMPTY if stat == "HP" else POWER[stat][1])
              for stat, (now, most) in who.stats.items()]
    notes = []
    if clest:
        for count, name in ((getattr(who, "skill_points", 0), "skill point"),
                            (who.points, "attribute point")):
            if count:
                notes.append((f"{count} {name}{'s' if count != 1 else ''}", "yellow"))
    tags = g.buff_tags(who.name)
    lines = 1 + len(gauges) + len(notes)
    spare = p.ih - max(FACE_H, lines)
    tag_rows = tui.wrap("  ".join(tags), n - 2)[:max(0, spare - 1)] if tags else []
    y = max(0, (p.ih - max(FACE_H, lines) - (len(tag_rows) + 1 if tag_rows else 0)) // 2)
    art.append({"kind": "portrait", "cells": face(gs, who), "x": 1.5, "y": y, "weapon": "rest"})
    p.write(y, top if len(top) <= room else top[:room - 1] + "…", fg=TEXT if clest else MUTED,
            col=col)
    for i, (stat, now, most, fg, empty) in enumerate(gauges, 1):
        text = f"{now:g}/{most:g}"
        p.write(y + i, stat, fg=fg, bold=True, col=col)
        p.write(y + i, text, fg=fg, bold=True, col=n - 1 - len(text))
        art.append({"kind": "bar", "key": (who.name, stat, "main"), "x": col + 3, "y": y + i,
                    "w": room - 12, "value": min(1, now / max(1, most)), "fg": fg, "empty": empty})
    for i, (text, fg) in enumerate(notes, 1 + len(gauges)):
        p.write(y + i, text[:room], fg=fg, col=col)
    for i, text in enumerate(tag_rows, max(FACE_H, lines) + 1):
        p.write(y + i, text, fg="green", col=1)
    p.art = art


# ---------------------------------------------------------------- the patch
def draw_picture(gs, p):
    """The place at this time of day, with the time written on it."""
    g = gs.game
    gs.hud["time"] = g.time_text()
    p.clear_content()
    look, kind = LOOKS.get(g.stage(), "day"), g.world.area.patch(g.world.x, g.world.y).kind
    from window import land
    if land.knows(kind) and not g.city:      # the same scenery as on the map
        p.art = [{"kind": "scene", "patch": kind, "look": look, "light": PICTURE_LIGHT}]
    else:
        p.art = [{"kind": "field", "look": look, "bright": True, "horizon": p.ih * .56}]
    p.write(p.ih - 1, g.time_text(), fg="white", bold=True, align="center")
    if g.bet and not g.bet.get("done"):
        p.write(p.ih - 2, "Bet: " + g.bet_tally(), fg="white", align="center")


def tick_picture(gs):
    """Time passes while they explore or rest: show it."""
    if gs.hud.get("time") == gs.game.time_text():
        return False
    draw_picture(gs, gs.header)
    return True


def sections(lines):
    """describe_patch's lines, sorted: (first lines, tracks, the rest)."""
    first, tracks, rest = [], [], []
    into = first
    for line in lines:
        kind = type(line).__name__
        if line.text == "Tracks:":
            into = tracks
        elif into is tracks and not line.text and kind != "TrackArrow":
            into = rest
        elif into is tracks:
            if kind == "TrackArrow":
                tracks[-1] = (tracks[-1][0], line)
            else:
                tracks.append((line.text, None))
        else:
            if line.bold and line.text in ("Resources", "Enemies"):
                into = rest
            into.append(line)
    trim(first)
    trim(rest)
    return first, tracks, rest


def trim(lines):
    while lines and is_blank(lines[0]):
        lines.pop(0)
    while lines and is_blank(lines[-1]):
        lines.pop()


def is_blank(line):
    return not line.text and not line.value


def draw_patch(gs, p):
    import game
    g, w = gs.game, gs.game.world
    here = w.here
    p.clear_content()
    p.bars = []
    p.art = [{"kind": "paper"}]
    gs._vulnerability_draw = gs._vulnerability_stamp = None
    gs._patch_focus = {}
    gs._camp_height = 0
    title = f"{w.area.name} · {here.kind.capitalize()} patch"
    if g.city or w.area.civilized:
        title = g.city or w.area.name
    if len(title) > p.w - 6:
        title = f"{here.kind.capitalize()} patch"
    p.set_title(title)
    n, width = p.iw, p.iw - 2
    if g.city:
        lay_picture(gs, PICTURE_H)
        p.write(PICTURE_H + 1, "Streets, stalls and people.", fg="gray", align="center")
        return
    _, lines = game.describe_patch(g, w.area, w.x, w.y, styled=True, show_explored=False)
    lotus = g.at_wild_lotus()
    first, tracks, rest = sections([line for line in lines if not (lotus and line.text == "Lotus")])
    exits = [line for line in rest if line.text.startswith("Exit ")]
    rest = [line for line in rest if line not in exits]
    trim(rest)

    rows = []                                # (what, line): one for each row
    if not w.area.civilized:
        rows.append(("explored", None))
        if first and first[0].center:
            rows.append(("gap", None))
    rows += [("line", part) for line in first for part in line.wrap(width)]
    if rest:
        rows.append(("gap", None))
    rows += [("gap" if is_blank(part) and type(part) is tui.DetailLine else
              "head" if part.bold and not part.center else "line", part)
             for line in rest for part in line.wrap(width)]
    if tracks:
        rows += [("gap", None), ("head", tui.DetailLine("Tracks", "yellow", bold=True))]
        for text, arrow in tracks:
            cells = [part.cells for part in arrow.wrap(width)] if arrow else []
            words = tui.wrap(text, width - 8)
            for i in range(max(len(words), len(cells))):
                rows.append(("track", (words[i] if i < len(words) else "",
                                       cells[i] if i < len(cells) else None)))
    if exits:
        rows.append(("gap", None))
        rows += [("line", part) for line in exits for part in line.wrap(width)]

    # The picture gives way first, then the empty rows, then the campfire.
    fire = 1 + len(gs.camp_frames()[0]) if g.camped and not lotus else 0
    flower = len(gs.lotus_cells(n, p.ih)) + 1 if lotus else 0
    need = len(rows) + 1 + fire + flower
    picture = max(PICTURE_MIN, min(PICTURE_H, p.ih - need))
    lay_picture(gs, picture)
    top = picture + (picture + need <= p.ih)
    extra = top + len(rows) + min(fire, 1) + min(flower, 1) - p.ih
    if extra > 0:
        kept = []
        for row in rows:
            if row[0] == "gap" and extra > 0:
                extra -= 1
            else:
                kept.append(row)
        rows = kept
    left = p.ih - top - len(rows)
    if lotus:
        lily = gs.lotus_cells(n, max(0, left - 1))
    else:
        gs._camp_height = gs.camp_height(p, left)

    limit, found = p.ih - (1 if lotus else min(gs._camp_height, 1)), None
    for y, (what, line) in enumerate(rows, top):
        if y >= limit:
            break
        if what == "explored":
            draw_explored(gs, p, y, here.explored)
        elif what == "head":
            rule(p, y, line.text, line.fg)
            if line.text == "Resources":
                found = y
            elif line.text == "Tracks":
                found = None
        elif what == "track":
            text, cells = line
            p.write(y, text, fg=MUTED, col=1)
            if cells:
                p.image([cells], row=y, col=n - 1 - len(cells))
        elif what == "line":
            if isinstance(line, game.VulnerabilityLine):
                now = time.monotonic()
                line.draw_at(p, y, 1, width, now)
                gs._vulnerability_draw = (line, y, 1, width)
                gs._vulnerability_stamp = line.stamp(now)
            else:
                line.draw(p, y, "center" if line.center else "left", 1, width)
            if line in exits:
                found = None
        if found is not None and what != "gap":
            gs._patch_focus["findings"] = (1, found, width, y - found + 1)
    if lotus:
        gs.draw_lotus(p, lily)
    elif gs._camp_height:
        gs.draw_camp(p, time.monotonic())


def draw_explored(gs, p, row, explored):
    import rules
    n = p.iw
    text = f"{rules.exploration_percent(explored)}%"
    p.write(row, "Explored", fg="gray", col=1)
    p.write(row, text, fg="white", col=n - 1 - len(text))
    p.art.append({"kind": "bar", "key": ("explored", gs.game.spot), "x": 10, "y": row, "w": n - 16,
                  "value": min(1, max(0, explored)), "fg": FOUND, "empty": FOUND_EMPTY})
    gs._patch_focus["exploration"] = (1, row, n - 2, 1)


def lay_picture(gs, rows):
    if gs.hud["picture_h"] != rows:
        gs.hud["picture_h"] = rows
        place(gs, gs.header)
    draw_picture(gs, gs.header)
